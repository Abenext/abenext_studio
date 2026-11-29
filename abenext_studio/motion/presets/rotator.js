/* Word rotator: shows one [data-stu-item] at a time. Without JS or with reduced motion, the first word stays. */
StudioMotion.register("rotator", {
	setup: function (el, o, ctx) {
		var items = ctx.items(el);
		if (items.length < 2) {
			StudioMotion.reveal(el);
			return;
		}
		var index = 0;
		var timer = null;
		el.setAttribute("data-stu-transition", o.transition || "slide");
		el.classList.add("stu-rot-live");
		items.forEach(function (item, i) {
			item.classList.toggle("stu-rot-on", i === 0);
			if (i > 0) item.setAttribute("aria-hidden", "true");
		});
		StudioMotion.reveal(el);
		var next = function () {
			var prev = items[index];
			index = (index + 1) % items.length;
			prev.classList.remove("stu-rot-on");
			prev.setAttribute("aria-hidden", "true");
			items[index].classList.add("stu-rot-on");
			items[index].removeAttribute("aria-hidden");
		};
		ctx.loop({
			play: function () {
				if (!timer) timer = window.setInterval(next, Math.max(1500, o.interval || 2600));
			},
			pause: function () {
				window.clearInterval(timer);
				timer = null;
			},
		});
	},
});
