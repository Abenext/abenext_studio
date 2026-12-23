/*
 * Abenext Studio motion runtime (architecture §9).
 *
 * Guarantees:
 *  - Content is visible without JavaScript. Hidden-before-reveal styles apply only while <html> has
 *    .stu-motion-ready, which a tiny head script adds and removes again if this runtime never starts.
 *  - Nothing stays blank: elements reveal ~20% before they enter the viewport, and a sweep reveals
 *    anything near or above the viewport on load, scroll, resize and hash changes.
 *  - Reduced motion shows final states and never starts loops.
 *  - Loops get a pause control (WCAG 2.2.2) and pause when off-screen or in a background tab.
 *  - Presets are registered code. Options arrive as JSON data attributes and are never executed.
 */
(function () {
	"use strict";

	var root = document.documentElement;
	var meta = window.StudioMotionMeta || { presets: {}, speed: 1 };
	var presets = {};
	var components = {};
	var watchers = [];
	var observer = null;
	var loopsBySection = new Map();
	var reduceQuery = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;

	function isReduced() {
		return !!(reduceQuery && reduceQuery.matches) || root.hasAttribute("data-stu-reduced-motion");
	}
	function isMobile() {
		return window.innerWidth < 768;
	}
	function readOptions(el) {
		try {
			var o = JSON.parse(el.getAttribute("data-stu-opts") || "{}");
			return o && typeof o === "object" ? o : {};
		} catch (e) {
			return {};
		}
	}
	function presetMeta(id) {
		return (meta.presets && meta.presets[id]) || {};
	}

	function reveal(el) {
		el.classList.add("stu-in");
	}

	/* ---------------------------------------------------------------- visibility */

	function check(w) {
		if (w.done) return;
		var rect = w.el.getBoundingClientRect();
		var vh = window.innerHeight || root.clientHeight;
		if (rect.top < vh * (1.2 + w.start) && rect.bottom > -vh * 0.2) fire(w);
	}
	function fire(w) {
		if (w.done) return;
		w.done = true;
		if (observer) observer.unobserve(w.el);
		try {
			w.cb();
		} catch (e) {
			reveal(w.el);
		}
	}
	function sweep() {
		for (var i = 0; i < watchers.length; i++) check(watchers[i]);
	}
	function whenVisible(el, cb, start) {
		var w = { el: el, cb: cb, start: typeof start === "number" ? start : 0.2, done: false };
		watchers.push(w);
		if (observer) observer.observe(el);
		else fire(w);
		check(w);
	}

	/* ---------------------------------------------------------------- loops and pause control */

	var PAUSE_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor"/><rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor"/></svg>';
	var PLAY_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>';

	function makeIcon(markup) {
		var tpl = document.createElement("template");
		tpl.innerHTML = markup; // static markup defined above, never data
		return tpl.content.firstChild;
	}

	function word(text) { return (window.StudioWords || {})[text] || text; }

	function setControl(btn, paused) {
		btn.setAttribute("aria-pressed", paused ? "true" : "false");
		btn.setAttribute("aria-label", word(paused ? "Play animation" : "Pause animation"));
		btn.title = word(paused ? "Play animation" : "Pause animation");
		btn.replaceChildren(makeIcon(paused ? PLAY_ICON : PAUSE_ICON));
	}

	function registerLoop(el, loop) {
		var section = el.closest("[data-stu-section]") || document.body;
		var entry = loopsBySection.get(section);
		if (!entry) {
			entry = { loops: [], paused: false, btn: null };
			loopsBySection.set(section, entry);
			var btn = document.createElement("button");
			btn.type = "button";
			btn.className = "stu-pause";
			setControl(btn, false);
			btn.addEventListener("click", function () {
				entry.paused = !entry.paused;
				setControl(btn, entry.paused);
				entry.loops.forEach(function (l) {
					entry.paused ? l.pause() : l.play();
				});
			});
			entry.btn = btn;
			section.appendChild(btn);
		}
		entry.loops.push(loop);
		loop.section = entry;
		if (window.IntersectionObserver) {
			new IntersectionObserver(function (entries) {
				entries.forEach(function (e) {
					if (entry.paused) return;
					e.isIntersecting && !document.hidden ? loop.play() : loop.pause();
				});
			}).observe(el);
		} else {
			loop.play();
		}
	}

	document.addEventListener("visibilitychange", function () {
		loopsBySection.forEach(function (entry) {
			if (entry.paused) return;
			entry.loops.forEach(function (l) {
				document.hidden ? l.pause() : l.play();
			});
		});
	});

	/* ---------------------------------------------------------------- setup */

	function context(el, id) {
		var m = presetMeta(id);
		var factor = (isMobile() && m.mobile && m.mobile.duration_factor) || 1;
		var speed = meta.speed || 1;
		return {
			reduced: false,
			duration: function (ms) {
				return Math.round((ms * factor) / speed);
			},
			delay: function (ms) {
				return Math.round(ms / speed);
			},
			items: function (node) {
				var list = (node || el).querySelectorAll(":scope > [data-stu-item]");
				return list.length ? Array.prototype.slice.call(list) : [node || el];
			},
			whenVisible: function (node, cb, start) {
				whenVisible(node, cb, start);
			},
			loop: function (impl) {
				registerLoop(el, impl);
			},
		};
	}

	function setup(el) {
		if (el.hasAttribute("data-stu-bound")) return;
		el.setAttribute("data-stu-bound", "");
		var id = el.getAttribute("data-stu-anim");
		var impl = presets[id];
		var options = readOptions(el);
		var m = presetMeta(id);
		if (!impl || isReduced() || (m.mobile && m.mobile.disabled && isMobile())) {
			if (impl && impl.final) {
				try {
					impl.final(el, options);
				} catch (e) {}
			}
			reveal(el);
			return;
		}
		try {
			impl.setup(el, options, context(el, id));
		} catch (e) {
			reveal(el);
		}
	}

	/* Sections that arrive after the page has loaded (the editor's canvas). `still` shows final states. */
	function settle(el) {
		el.setAttribute("data-stu-bound", "");
		var impl = presets[el.getAttribute("data-stu-anim")];
		if (impl && impl.final) {
			try {
				impl.final(el, readOptions(el));
			} catch (e) {}
		}
		reveal(el);
	}
	function mount(section, still) {
		Array.prototype.forEach.call(section.querySelectorAll("[data-stu-anim]"), still ? settle : setup);
		var behaviour = components[section.getAttribute("data-stu-component")];
		if (behaviour) {
			try {
				behaviour(section);
			} catch (e) {}
		}
		sweep();
	}
	function dispose(section) {
		watchers = watchers.filter(function (w) {
			if (!section.contains(w.el)) return true;
			if (observer) observer.unobserve(w.el);
			return false;
		});
		var entry = loopsBySection.get(section);
		if (entry) {
			entry.paused = true;
			entry.loops.forEach(function (l) {
				l.pause();
			});
			loopsBySection.delete(section);
		}
	}

	function start() {
		if (window.StudioMotion.started) return;
		window.StudioMotion.started = true;
		if (isReduced()) root.classList.remove("stu-motion-ready");
		else root.classList.add("stu-motion-ready");
		if (window.IntersectionObserver) {
			observer = new IntersectionObserver(
				function (entries) {
					entries.forEach(function (e) {
						if (!e.isIntersecting) return;
						for (var i = 0; i < watchers.length; i++) if (watchers[i].el === e.target) fire(watchers[i]);
					});
				},
				{ rootMargin: "0px 0px 20% 0px" }
			);
		}
		Array.prototype.forEach.call(document.querySelectorAll("[data-stu-anim]"), setup);
		Object.keys(components).forEach(function (cid) {
			Array.prototype.forEach.call(document.querySelectorAll('[data-stu-component="' + cid + '"]'), function (el) {
				try {
					components[cid](el);
				} catch (e) {}
			});
		});
		["scroll", "resize", "hashchange", "load"].forEach(function (evt) {
			window.addEventListener(evt, sweep, { passive: true });
		});
		sweep();
	}

	window.StudioMotion = {
		started: false,
		register: function (id, impl) {
			presets[id] = impl;
		},
		start: start,
		reveal: reveal,
		mount: mount,
		dispose: dispose,
	};
	window.StudioComponents = {
		register: function (id, fn) {
			components[id] = fn;
		},
	};

	if (reduceQuery && reduceQuery.addEventListener) {
		reduceQuery.addEventListener("change", function () {
			if (isReduced()) {
				root.classList.remove("stu-motion-ready");
				Array.prototype.forEach.call(document.querySelectorAll("[data-stu-anim]"), reveal);
				loopsBySection.forEach(function (entry) {
					entry.paused = true;
					if (entry.btn) setControl(entry.btn, true);
					entry.loops.forEach(function (l) {
						l.pause();
					});
				});
			}
		});
	}
})();
