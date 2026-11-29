/* Hover lift: the effect is CSS; this only applies the chosen options. */
StudioMotion.register("hover-lift", {
	setup: function (el, o, ctx) {
		el.style.setProperty("--stu-m-lift", "-" + (o.lift || 4) + "px");
		el.setAttribute("data-stu-shadow", o.shadow || "md");
		StudioMotion.reveal(el);
	},
});
