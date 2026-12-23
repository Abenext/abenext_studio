/* Product page: small pictures choose the large one. Without this script all pictures are shown below each other. */
StudioComponents.register("collection.product-detail", function (el) {
	var thumbs = el.querySelector("[data-stu-thumbs]");
	if (!thumbs) return;
	var pics = Array.prototype.slice.call(el.querySelectorAll("[data-stu-pic]"));
	var buttons = Array.prototype.slice.call(thumbs.querySelectorAll("button"));
	function show(i) {
		pics.forEach(function (p, k) { p.hidden = k !== i; });
		buttons.forEach(function (b, k) { b.setAttribute("aria-pressed", k === i ? "true" : "false"); });
	}
	buttons.forEach(function (b, i) { b.addEventListener("click", function () { show(i); }); });
	show(0);
	thumbs.hidden = false;
});
