/* Close-up: pointing at an explanation lights up its number in the picture, and the other way round. Only a visual
   help: every explanation is always readable. */
StudioComponents.register("showcase.close-up", function (el) {
	var marks = Array.prototype.slice.call(el.querySelectorAll("[data-stu-mark]"));
	var points = Array.prototype.slice.call(el.querySelectorAll("[data-stu-point]"));
	function light(i, on) {
		if (marks[i]) marks[i].classList.toggle("is-on", on);
		if (points[i]) points[i].classList.toggle("is-on", on);
	}
	[marks, points].forEach(function (list) {
		list.forEach(function (x, i) {
			x.addEventListener("pointerenter", function () { light(i, true); });
			x.addEventListener("pointerleave", function () { light(i, false); });
		});
	});
});
