/* The client's review screen: pages in a frame, comments and approval. Everything a person wrote is added as text. */
(function () {
	var $ = function (id) { return document.getElementById(id); };
	var data = REVIEW, view = $("view"), current = data.pages[0] || null, approved = data.approved;
	var prefix = data.base + "/page/";

	function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
	function note(text, warn) { var n = $("note"); n.textContent = text; n.className = warn ? "note warn" : "note"; n.hidden = !text; }
	function show(page, hash) { current = page; view.src = prefix + page.name + (hash || ""); mark(); }
	function mark() { if (current) { $("page").value = current.name; $("about").textContent = "“" + current.title + "”"; } }
	function fail(id, text) { $(id).textContent = text || ""; $(id).hidden = !text; }

	function draw() {
		var list = $("list"); list.textContent = "";
		$("count").textContent = data.comments.length;
		if (!data.comments.length) list.appendChild(el("li", "meta", "No comments yet. Open a page and tell us what you think."));
		data.comments.forEach(function (c) {
			var li = el("li"), meta = el("div", "meta", c.author_name + " · " + (c.page_title || "Whole website") + " · " + c.creation);
			if (c.status === "Done") { meta.appendChild(document.createTextNode(" · ")); meta.appendChild(el("span", "done", "Done")); }
			li.appendChild(meta); li.appendChild(el("p", "msg", c.message));
			if (c.reply) li.appendChild(el("p", "reply", c.reply));
			list.appendChild(li);
		});
	}
	function state() {
		if (!approved) return note("");
		if (approved.same) { note("Approved by " + approved.by + " on " + approved.at + "."); $("approve").hidden = true; }
		else note("Approved by " + approved.by + " on " + approved.at + ". It has changed since, so please check it again.", true);
	}
	function send(method, body) {
		return fetch("/api/method/abenext_studio.api.forms.form_token", { headers: { Accept: "application/json" } })
			.then(function (r) { return r.json(); })
			.then(function (t) {
				return fetch("/api/method/abenext_studio.api.reviews." + method, {
					method: "POST",
					headers: { Accept: "application/json", "Content-Type": "application/json", "X-Frappe-CSRF-Token": (t.message && t.message.csrf) || "" },
					body: JSON.stringify(Object.assign({ token: data.token }, body))
				});
			})
			.then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; }); })
			.then(function (r) {
				if (r.ok) return r.j.message;
				var text = r.status === 429 ? "Too many messages in a short time. Please try again later." : "That didn't work. Please try again.";
				try { text = JSON.parse(JSON.parse(r.j._server_messages)[0]).message || text; } catch (e) { /* keep the general message */ }
				var d = document.createElement("textarea"); d.innerHTML = text; throw new Error(d.value);
			});
	}
	function remember(name) { $("name").value = $("name2").value = name; try { localStorage.setItem("studio-review-name", name); } catch (e) { /* private window */ } }
	function panel(open) { $("panel").hidden = !open; $("open").setAttribute("aria-expanded", String(open)); (open ? $("name").value ? $("text") : $("name") : $("open")).focus(); }

	data.pages.forEach(function (p) { var o = el("option", "", p.title); o.value = p.name; $("page").appendChild(o); });
	$("page").addEventListener("change", function () { var n = this.value; note(""); state(); show(data.pages.filter(function (p) { return p.name === n; })[0]); });
	view.addEventListener("load", function () {
		var where = null;
		try { where = view.contentWindow.location; } catch (e) { /* another website */ }
		if (where && where.pathname === "blank") return;
		if (where && where.pathname.indexOf(prefix) === 0) {
			var name = decodeURIComponent(where.pathname.slice(prefix.length)), hit = data.pages.filter(function (p) { return p.name === name; })[0];
			current = hit || current; mark(); return;
		}
		/* an address typed into a text: the published address of a page that is part of this review */
		var page = where && data.pages.filter(function (p) { return p.route === where.pathname; })[0];
		if (page) return show(page, where.hash);
		note("That link leaves the draft, so it isn't shown here.", true);
		if (current) show(current);
	});
	$("open").addEventListener("click", function () { panel($("panel").hidden); });
	$("close").addEventListener("click", function () { panel(false); });
	document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !$("panel").hidden && !$("dialog").open) panel(false); });
	$("form").addEventListener("submit", function (e) {
		e.preventDefault(); fail("err");
		var b = this.querySelector("button"); b.disabled = true;
		send("add_comment", { name: $("name").value, message: $("text").value, page: current && current.name })
			.then(function (r) { data.comments = r.comments; $("text").value = ""; remember($("name").value.trim()); draw(); $("list").scrollTop = 1e6; })
			.catch(function (x) { fail("err", x.message); }).then(function () { b.disabled = false; });
	});
	$("approve").addEventListener("click", function () { fail("err2"); $("dialog").showModal(); });
	$("no").addEventListener("click", function () { $("dialog").close(); });
	$("yes").addEventListener("submit", function (e) {
		e.preventDefault(); fail("err2");
		var b = this.querySelector("button.main"); b.disabled = true;
		send("approve", { name: $("name2").value, digest: data.digest })
			.then(function (r) { approved = r.approved; remember($("name2").value.trim()); $("dialog").close(); state(); })
			.catch(function (x) { fail("err2", x.message); }).then(function () { b.disabled = false; });
	});
	try { remember(localStorage.getItem("studio-review-name") || ""); } catch (e) { /* private window */ }
	draw(); state(); if (current) show(current);
})();
