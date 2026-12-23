/* Case study explorer: accessible tabs (click, arrow keys, Home and End). Without this script the list stays
   hidden and every project is shown one after another. A newly shown project's steps play their entrance
   again; with reduced motion they simply appear. */
StudioComponents.register("collection.case-study-explorer", function (el) {
	var root = el.querySelector("[data-stu-tabs]");
	if (!root) return;
	var tabs = Array.prototype.slice.call(root.querySelectorAll('[role="tab"]'));
	var panels = Array.prototype.slice.call(root.querySelectorAll("[data-stu-panel]"));
	if (tabs.length < 2 || tabs.length !== panels.length) return;
	var current = 0;
	panels.forEach(function (p, i) {
		if (i > 0) p.hidden = true;
	});
	function select(i, focus) {
		if (i !== current) {
			panels[current].hidden = true;
			tabs.forEach(function (t, k) {
				t.setAttribute("aria-selected", k === i ? "true" : "false");
				t.tabIndex = k === i ? 0 : -1;
			});
			var panel = panels[i];
			panel.hidden = false;
			panel.classList.remove("is-entering");
			void panel.offsetWidth;
			panel.classList.add("is-entering");
			current = i;
			if (tabs[i].scrollIntoView && root.scrollWidth > root.clientWidth) {
				tabs[i].scrollIntoView({ block: "nearest", inline: "nearest" });
			}
		}
		if (focus) tabs[i].focus();
	}
	tabs.forEach(function (t, i) {
		t.addEventListener("click", function () {
			select(i, false);
		});
		t.addEventListener("keydown", function (e) {
			var n = tabs.length;
			var next = (i + 1) % n, back = (i - 1 + n) % n, rtl = getComputedStyle(el).direction === "rtl";
			var map = { ArrowRight: rtl ? back : next, ArrowDown: next, ArrowLeft: rtl ? next : back, ArrowUp: (i - 1 + n) % n, Home: 0, End: n - 1 };
			if (!(e.key in map)) return;
			e.preventDefault();
			select(map[e.key], true);
		});
	});
	root.setAttribute("data-stu-tabs-ready", "");
});
