/* Product hero: accessible tabs for the scenes (click, arrow keys, Home and End). Without this script the
   first scene is shown and the tab row stays hidden. Each newly shown scene gets a "stu:scene" event so its
   demo can replay; the scene-cycle preset advances the tabs by clicking them. */
StudioComponents.register("hero.product-stage", function (el) {
	var root = el.querySelector("[data-stu-tabs]");
	if (!root) return;
	var tabs = Array.prototype.slice.call(root.querySelectorAll('[role="tab"]'));
	var panels = Array.prototype.slice.call(root.querySelectorAll("[data-stu-panel]"));
	if (tabs.length < 2 || tabs.length !== panels.length) return;
	var rail = Array.prototype.slice.call(root.querySelectorAll("[data-stu-rail]"));
	var crumb = root.querySelector("[data-stu-crumb]");
	var live = root.querySelector("[data-stu-live]");
	var callouts = Array.prototype.slice.call(root.querySelectorAll("[data-stu-for]"));
	var current = 0;
	panels.forEach(function (p, i) {
		if (i > 0) p.hidden = true;
	});
	function select(i, focus) {
		if (i === current) {
			if (focus) tabs[i].focus();
			return;
		}
		var prev = panels[current];
		prev.hidden = true;
		prev.dispatchEvent(new CustomEvent("stu:scene-hide"));
		tabs.forEach(function (t, k) {
			t.setAttribute("aria-selected", k === i ? "true" : "false");
			t.tabIndex = k === i ? 0 : -1;
		});
		rail.forEach(function (r, k) {
			r.classList.toggle("is-on", k === i);
		});
		callouts.forEach(function (c) {
			c.classList.toggle("is-later", c.getAttribute("data-stu-for") !== String(i));
		});
		var panel = panels[i];
		panel.hidden = false;
		panel.classList.remove("is-entering");
		void panel.offsetWidth;
		panel.classList.add("is-entering");
		if (crumb) crumb.textContent = panel.getAttribute("data-stu-name") || "";
		if (live) {
			var status = panel.getAttribute("data-stu-status") || "";
			live.textContent = status;
			live.hidden = !status;
			live.classList.toggle("is-soon", panel.getAttribute("data-stu-upcoming") === "1");
		}
		current = i;
		if (focus) tabs[i].focus();
		panel.dispatchEvent(new CustomEvent("stu:scene"));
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
