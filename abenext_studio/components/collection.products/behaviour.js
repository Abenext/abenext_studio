/* Products: shows one category at a time. Without this script every product is shown and the choices stay hidden. */
StudioComponents.register("collection.products", function (el) {
	function word(text) { return (window.StudioWords || {})[text] || text; }
	var filter = el.querySelector("[data-stu-filter]");
	if (!filter) return;
	var list = el.querySelector("ul"), count = filter.querySelector("[data-stu-count]");
	var buttons = Array.prototype.slice.call(filter.querySelectorAll("button"));
	var cards = Array.prototype.slice.call(list.children);
	buttons.forEach(function (b) {
		b.addEventListener("click", function () {
			var kind = b.getAttribute("data-kind"), shown = 0;
			buttons.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
			cards.forEach(function (c) {
				c.hidden = Boolean(kind) && c.getAttribute("data-kind") !== kind;
				if (!c.hidden) shown++;
			});
			list.classList.toggle("is-filtered", Boolean(kind));
			count.textContent = shown === 1 ? word("1 product shown") : word("{0} products shown").replace("{0}", shown);
		});
	});
	filter.hidden = false;
});
