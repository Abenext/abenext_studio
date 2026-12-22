/*
 * Visual editor canvas. Talks to Studio (the parent window) with a small closed set of messages.
 *   to Studio:   ready, hover, select, shortcut
 *   from Studio: update, select, hover, theme
 * Messages are accepted only from the parent window and only from this site.
 */
(function () {
	"use strict";
	var studio = window.parent;
	if (studio === window) return;
	var origin = window.location.origin;
	var hashes = window.StudioEditorHashes || {};
	var main = document.getElementById("main");
	var tail = document.createComment("sections end");
	var selected = null;
	var hovered = null;
	var labels = {};

	function send(type, data) {
		var msg = data || {};
		msg.studio = 1;
		msg.type = type;
		studio.postMessage(msg, origin);
	}
	function find(id) {
		return id ? document.querySelector('[data-stu-section="' + String(id).replace(/[^\w-]/g, "") + '"]') : null;
	}
	function idOf(el) {
		return el.getAttribute("data-stu-section");
	}

	/* ---------------------------------------------------------------- outlines */

	function makeBox(cls) {
		var box = document.createElement("div");
		box.className = "stu-ed-box " + cls;
		box.setAttribute("aria-hidden", "true");
		box.appendChild(document.createElement("span"));
		return box;
	}
	var hoverBox = makeBox("");
	var selectBox = makeBox("is-selected");

	function place(box, id) {
		var el = find(id);
		var r = el && el.getBoundingClientRect();
		var on = !!(r && r.height);
		box.classList.toggle("is-on", on);
		if (!on) return;
		box.style.left = r.left + "px";
		box.style.top = r.top + "px";
		box.style.width = r.width + "px";
		box.style.height = r.height + "px";
		box.firstChild.textContent = labels[id] || "Section";
	}
	var queued = false;
	function draw() {
		if (queued) return;
		queued = true;
		window.requestAnimationFrame(function () {
			queued = false;
			place(hoverBox, hovered === selected ? null : hovered);
			place(selectBox, selected);
		});
	}

	/* ---------------------------------------------------------------- updates */

	function build(html) {
		var tpl = document.createElement("template");
		tpl.innerHTML = html; // rendered by the server's page renderer
		return tpl.content.firstElementChild;
	}
	function update(msg) {
		var wanted = {};
		var lists = { before: [], main: [], after: [] };
		(msg.sections || []).forEach(function (s) {
			var el = find(s.id);
			if (typeof s.html === "string") {
				var next = build(s.html);
				if (!next) return;
				var still = msg.play !== s.id;
				if (el) {
					window.StudioMotion.dispose(el);
					el.replaceWith(next);
				} else main.appendChild(next);
				window.StudioMotion.mount(next, still);
				el = next;
				hashes[s.id] = s.hash;
			}
			if (!el) return;
			wanted[s.id] = true;
			(lists[s.place] || lists.main).push(el);
		});
		Array.prototype.forEach.call(document.querySelectorAll("[data-stu-section]"), function (el) {
			if (wanted[idOf(el)]) return;
			window.StudioMotion.dispose(el);
			el.remove();
			delete hashes[idOf(el)];
		});
		arrange(lists.before, document.body, main);
		arrange(lists.main, main, null);
		arrange(lists.after, document.body, tail);
		empty();
		draw();
	}
	/* Put `list` directly before `end`, moving only what is out of place. */
	function arrange(list, parent, end) {
		for (var i = list.length - 1; i >= 0; i--) {
			if (list[i].parentNode !== parent || list[i].nextSibling !== end) parent.insertBefore(list[i], end);
			end = list[i];
		}
	}
	function empty() {
		var note = main.querySelector(".stu-ed-empty");
		var has = main.querySelector("[data-stu-section]");
		if (has && note) note.remove();
		else if (!has && !note) {
			note = document.createElement("p");
			note.className = "stu-ed-empty";
			note.textContent = "This page has no content yet. Add a section from the panel on the left.";
			main.appendChild(note);
		}
	}

	/* ---------------------------------------------------------------- messages */

	var themeSheet = null;
	var handlers = {
		/* An unsaved theme: its variables and fonts replace the page's own. */
		theme: function (msg) {
			if (typeof msg.css !== "string" || !window.CSSStyleSheet) return;
			if (!themeSheet) {
				themeSheet = new CSSStyleSheet();
				document.adoptedStyleSheets = document.adoptedStyleSheets.concat(themeSheet);
			}
			themeSheet.replaceSync(msg.css);
			draw();
		},
		update: update,
		select: function (msg) {
			selected = msg.id || null;
			labels = msg.labels || labels;
			var el = find(selected);
			if (el && msg.scroll) {
				var r = el.getBoundingClientRect();
				if (r.top < 0 || r.top > window.innerHeight * 0.7) {
					var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
					window.scrollTo({ top: Math.max(0, window.scrollY + r.top - 80), behavior: calm ? "auto" : "smooth" });
				}
			}
			draw();
		},
		hover: function (msg) {
			hovered = msg.id || null;
			draw();
		},
	};
	window.addEventListener("message", function (e) {
		if (e.source !== studio || e.origin !== origin || !e.data || e.data.studio !== 1) return;
		if (Object.prototype.hasOwnProperty.call(handlers, e.data.type)) handlers[e.data.type](e.data);
	});

	/* ---------------------------------------------------------------- pointer and keyboard */

	document.addEventListener(
		"click",
		function (e) {
			var link = e.target.closest("a[href], area[href]");
			if (link) e.preventDefault(); // links would leave the page being edited
			var section = e.target.closest("[data-stu-section]");
			if (!section) return;
			var part = e.target.closest("h1,h2,h3,h4,h5,h6,p,li,a,button,b,strong,small,span,blockquote,figcaption,dt,dd,summary");
			send("select", {
				id: idOf(section),
				text: part && section.contains(part) ? (part.textContent || "").replace(/\s+/g, " ").trim().slice(0, 400) : "",
				image: e.target.tagName === "IMG",
			});
		},
		true
	);
	document.addEventListener(
		"submit",
		function (e) {
			e.preventDefault();
			e.stopImmediatePropagation();
		},
		true
	);
	document.addEventListener("mouseover", function (e) {
		var section = e.target.closest && e.target.closest("[data-stu-section]");
		var id = section ? idOf(section) : null;
		if (id === hovered) return;
		hovered = id;
		send("hover", { id: id });
		draw();
	});
	document.documentElement.addEventListener("mouseleave", function () {
		hovered = null;
		send("hover", { id: null });
		draw();
	});
	document.addEventListener("keydown", function (e) {
		if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
		var key = e.key.toLowerCase();
		var name = key === "s" ? "save" : key === "z" ? (e.shiftKey ? "redo" : "undo") : key === "y" ? "redo" : null;
		if (!name) return;
		e.preventDefault();
		send("shortcut", { name: name });
	});

	/* ---------------------------------------------------------------- start */

	var last = main;
	while (last.nextElementSibling && last.nextElementSibling.hasAttribute("data-stu-section")) last = last.nextElementSibling;
	last.after(tail);
	document.body.appendChild(hoverBox);
	document.body.appendChild(selectBox);
	window.addEventListener("scroll", draw, { passive: true });
	window.addEventListener("resize", draw);
	if (window.ResizeObserver) new ResizeObserver(draw).observe(document.body);
	empty();
	send("ready", { hashes: hashes });
})();
