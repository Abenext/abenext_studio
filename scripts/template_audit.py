"""Opens every page of the industry templates in a browser and writes what it finds to a JSON file.

  python scripts/template_audit.py <bench address> <user> <password> <axe.min.js> <out.json>

Per page: width overflow at 1440, 768 and 390, broken pictures, console errors, missing alt text, axe (WCAG 2 A and AA)
at 1440 and 390, tab order and visible focus, anything still moving or hidden with reduced motion, downloaded bytes.
Needs playwright and axe-core; neither is a dependency of Studio.
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE, USER, PWD, AXE, OUT = sys.argv[1:6]
ROOT = pathlib.Path(__file__).resolve().parents[1] / "abenext_studio/packages"
OWN_SUITES = {"elevate", "forge", "canvas", "stitch"}
ids = sorted({p.name for p in ROOT.iterdir() if (p / "manifest.json").exists()} - OWN_SUITES)
if len(sys.argv) > 6:
	ids = sys.argv[6].split(",")
axe = pathlib.Path(AXE).read_text()
SCROLL = "()=>new Promise(r=>{let y=0;const t=setInterval(()=>{scrollTo(0,y+=800);if(y>document.body.scrollHeight){clearInterval(t);scrollTo(0,0);r()}},30)})"
AXE_RUN = """async()=>{const r=await axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']});
return r.violations.map(v=>({id:v.id,impact:v.impact,n:v.nodes.length,at:v.nodes.slice(0,3).map(x=>x.target.join(' ')+' | '+(x.any[0]?.message||x.failureSummary||'').slice(0,160))}))}"""
FOCUS = """()=>{const e=document.activeElement;if(!e||e===document.body)return null;const s=getComputedStyle(e),b=e.getBoundingClientRect(),a=getComputedStyle(e,'::after'),
card=e.closest('article,li'),c=card?getComputedStyle(card):s,on=x=>x.outlineStyle!=='none'&&parseFloat(x.outlineWidth)>0;
return {t:(e.innerText||e.getAttribute('aria-label')||e.name||e.tagName).trim().slice(0,30),ring:on(s)||on(a)||on(c)||s.boxShadow!=='none',seen:b.width>0&&b.height>0}}"""
HIDDEN = """()=>({moving:document.getAnimations().filter(a=>a.playState==='running'&&(a.effect?.getComputedTiming().duration||0)>1).length,
hidden:[...document.querySelectorAll('main h1,main h2,main h3,main p,main img')].filter(e=>e.checkVisibility&&e.checkVisibility()&&!e.checkVisibility({opacityProperty:true})).length})"""

result = {}
with sync_playwright() as pw:
	browser = pw.chromium.launch(args=["--host-resolver-rules=MAP *.localhost 127.0.0.1", "--no-proxy-server"])
	login = browser.new_context()
	assert login.request.post(BASE + "/api/method/login", form={"usr": USER, "pwd": PWD}).ok
	state = login.storage_state()
	for template in ids:
		pages = json.loads((ROOT / template / "manifest.json").read_text())["pages"]
		for key in pages:
			row = result[f"{template}/{key}"] = {"problems": []}
			for width in (1440, 768, 390):
				context = browser.new_context(viewport={"width": width, "height": 900}, storage_state=state, reduced_motion="reduce" if width != 1440 else "no-preference")
				page = context.new_page()
				errors, size = [], {"image": 0, "font": 0, "other": 0}
				page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
				page.on("pageerror", lambda e: errors.append(str(e)[:200]))

				def count(r, size=size):
					try:
						kind = r.request.resource_type
						size[kind if kind in size else "other"] += r.request.sizes()["responseBodySize"]
					except Exception:
						pass

				page.on("requestfinished", lambda q: count(q.response()))
				answer = page.goto(f"{BASE}/studio-preview/template/{template}?page={key}", wait_until="load")
				if answer.status != 200:
					row["problems"].append(f"{width}: HTTP {answer.status}")
				page.evaluate(SCROLL)
				page.wait_for_timeout(900 if width == 1440 else 300)
				over = page.evaluate("document.documentElement.scrollWidth-innerWidth")
				if over > 0:
					row["problems"].append(f"{width}: {over}px too wide")
				for src in page.evaluate("[...document.images].filter(i=>i.complete&&!i.naturalWidth).map(i=>i.src)"):
					row["problems"].append(f"{width}: broken picture {src}")
				if errors:
					row["problems"].append(f"{width}: {errors[:2]}")
				if width == 1440:
					row["bytes"] = dict(size)
					row["links"] = page.evaluate("[...document.querySelectorAll('a[href]')].map(a=>a.getAttribute('href'))")
					row["noalt"] = page.evaluate("[...document.images].filter(i=>!i.hasAttribute('alt')).length")
				else:
					still = page.evaluate(HIDDEN)
					if still["moving"] or still["hidden"]:
						row["problems"].append(f"{width}: reduced motion {still}")
				if width != 768:
					page.evaluate(axe)
					for v in page.evaluate(AXE_RUN):
						row["problems"].append(f"{width}: axe {v['id']} ({v['impact']}, {v['n']}) {v['at']}")
				if width == 1440:
					seen = []
					for _ in range(14):
						page.keyboard.press("Tab")
						at = page.evaluate(FOCUS)
						if at:
							seen.append(at)
							if not at["ring"]:
								row["problems"].append(f"no visible focus: {at['t']}")
					row["tabs"] = [x["t"] for x in seen]
				context.close()
		bad = {k: v["problems"] for k, v in result.items() if k.startswith(template + "/") and v["problems"]}
		print(template, len(pages), "pages", "OK" if not bad else json.dumps(bad)[:700], flush=True)
		pathlib.Path(OUT).write_text(json.dumps(result))
