"""Development only: serve a test site with a stand-in for the AI services, which this workspace may not reach.

It answers in the formats of Google Gemini and Anthropic Claude and refuses the key "wrong". It doesn't write anything
sensible: it proves that Studio asks, shows, checks and applies correctly, not that an AI writes well.
Run from the bench's sites folder: ../env/bin/python ../apps/abenext_studio/e2e/serve_fake_ai.py <site> <port>
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

site, port = sys.argv[1], int(sys.argv[2])


def write(prompt: str) -> str:
	if '\n\n{"website"' not in prompt:
		return '{"texts": [], "missing": []}'
	data = json.loads(prompt[prompt.index('\n\n{"website"') :])
	texts = []
	for t in data["texts"]:
		what = t["what"].lower()
		if "Translate" in prompt.split("Rules:")[0]:
			new = f"ترجمة {t['id']}"
		elif t["format"] == "simple HTML":
			new = "<h2>What you get</h2><p>Shirts in your colours.</p><script>alert(1)</script>"
		elif "heading" in what:
			new = "Printed shirts, ready when you need them"
		elif "introduction" in what or "summary" in what:
			new = f"Trusted by 5000 teams. {data['notes']}".strip()
		elif "description" in what:
			new = "x" * (t["max_characters"] + 5)
		elif "title" in what:
			new = "Printed shirts for teams"
		else:
			continue
		texts.append({"id": t["id"], "text": new})
	return json.dumps({"texts": texts, "missing": ["How long delivery takes"]}, ensure_ascii=False)


class Service(BaseHTTPRequestHandler):
	def do_POST(self):
		body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
		claude = "messages" in body
		if (self.headers.get("x-api-key") or self.headers.get("x-goog-api-key")) == "wrong":
			return self.send(401 if claude else 400, {"error": {"message": "API key not valid."}})
		if claude:
			said = write(body["messages"][0]["content"])
			return self.send(200, {"content": [{"type": "text", "text": said}], "usage": {"input_tokens": 900, "output_tokens": 80}})
		said = write(body["contents"][0]["parts"][0]["text"])
		self.send(200, {"candidates": [{"content": {"parts": [{"text": said}]}}], "usageMetadata": {"promptTokenCount": 900, "candidatesTokenCount": 80}})

	def send(self, status, data):
		raw = json.dumps(data).encode()
		self.send_response(status)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(raw)))
		self.end_headers()
		self.wfile.write(raw)

	def log_message(self, *args):
		pass


service = ThreadingHTTPServer(("127.0.0.1", 0), Service)
threading.Thread(target=service.serve_forever, daemon=True).start()

from abenext_studio.engine import ai  # noqa: E402

ai.ENDPOINTS = {name: f"http://127.0.0.1:{service.server_port}/{{model}}" for name in ai.ENDPOINTS}

from frappe.app import serve  # noqa: E402

serve(port=port, no_reload=True, site=site, sites_path=".")
