/* Scene cycle: selects the next [role="tab"] inside the element after each interval. The component's own
   tab script does the switching; this preset only clicks. A real click or key press on a tab stops it. */
StudioMotion.register("scene-cycle", {
	setup: function (el, o, ctx) {
		var tabs = Array.prototype.slice.call(el.querySelectorAll('[role="tab"]'));
		StudioMotion.reveal(el);
		if (tabs.length < 2) return;
		var interval = Math.max(4000, ctx.delay(o.interval || 7000));
		var limit = tabs.length * Math.max(1, o.rounds || 2) - 1;
		var steps = 0;
		var timer = null;
		var stopped = false;
		el.style.setProperty("--stu-sc-ms", interval + "ms");
		var current = function () {
			for (var i = 0; i < tabs.length; i++) if (tabs[i].getAttribute("aria-selected") === "true") return i;
			return 0;
		};
		var restartBar = function () {
			el.classList.remove("stu-sc-live");
			void el.offsetWidth; // restart the CSS progress animation
			if (!stopped) el.classList.add("stu-sc-live");
		};
		var stop = function () {
			stopped = true;
			window.clearTimeout(timer);
			timer = null;
			el.classList.remove("stu-sc-live", "stu-sc-paused");
			el.classList.add("stu-sc-done");
		};
		var tick = function () {
			timer = null;
			if (stopped) return;
			if (steps >= limit) {
				stop();
				return;
			}
			steps++;
			var from = current();
			var to = (from + 1) % tabs.length;
			tabs[to].click();
			if (current() === from) {
				// No tab script on the page: mark the selection ourselves so the progress bar moves on.
				tabs[from].setAttribute("aria-selected", "false");
				tabs[to].setAttribute("aria-selected", "true");
			}
			restartBar();
			schedule();
		};
		var schedule = function () {
			if (!stopped && !timer) timer = window.setTimeout(tick, interval);
		};
		tabs.forEach(function (t) {
			t.addEventListener("click", function (e) {
				if (e.isTrusted) stop();
			});
			t.addEventListener("keydown", function (e) {
				if (e.isTrusted) stop();
			});
		});
		ctx.loop({
			play: function () {
				if (stopped) return;
				el.classList.remove("stu-sc-paused");
				restartBar();
				schedule();
			},
			pause: function () {
				window.clearTimeout(timer);
				timer = null;
				if (!stopped) el.classList.add("stu-sc-paused");
			},
		});
	},
});
