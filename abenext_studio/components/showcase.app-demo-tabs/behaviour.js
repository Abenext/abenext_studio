/* Product demos: accessible tabs (click, arrow keys, Home and End). Without this script every tab's
   content is shown one after another and the tab row stays hidden. A newly shown panel's demo gets a
   "stu:scene" event so it plays from the start. */
StudioComponents.register("showcase.app-demo-tabs", function (el) {
	var root = el.querySelector("[data-stu-tabs]");
	if (!root) return;
	var tabs = Array.prototype.slice.call(root.querySelectorAll('[role="tab"]'));
	var panels = Array.prototype.slice.call(root.querySelectorAll("[data-stu-panel]"));
	if (tabs.length < 2 || tabs.length !== panels.length) return;
	var current = 0;
	var demoOf = function (panel) {
		return panel.querySelector('[data-stu-anim="demo-sequence"]');
	};
	panels.forEach(function (p, i) {
		if (i > 0) p.hidden = true;
	});
	function select(i, focus) {
		if (i !== current) {
			var prevDemo = demoOf(panels[current]);
			panels[current].hidden = true;
			if (prevDemo) prevDemo.dispatchEvent(new CustomEvent("stu:scene-hide"));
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
			var demo = demoOf(panel);
			if (demo) demo.dispatchEvent(new CustomEvent("stu:scene"));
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
