/* Reveal: fade/slide in on scroll. Groups stagger their [data-stu-item] children (capped at 4 steps). */
StudioMotion.register("reveal", {
	setup: function (el, o, ctx) {
		var items = el.hasAttribute("data-stu-group") ? ctx.items(el) : [el];
		el.setAttribute("data-stu-dir", o.direction || "up");
		el.setAttribute("data-stu-ease", o.easing || "entrance");
		items.forEach(function (item, i) {
			item.style.setProperty("--stu-m-dur", ctx.duration(o.duration || 450) + "ms");
			item.style.setProperty("--stu-m-delay", ctx.delay((o.delay || 0) + Math.min(i, 4) * (o.stagger || 0)) + "ms");
		});
		ctx.whenVisible(el, function () {
			StudioMotion.reveal(el);
		}, o.start);
	},
});
