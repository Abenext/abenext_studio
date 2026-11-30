StudioComponents.register("nav.header-mega", function (el) {
	var bar = el.querySelector("[data-stu-mega]");
	var menus = Array.prototype.slice.call(el.querySelectorAll(".stu-c-nav-header-mega__menu"));
	var sheet = el.querySelector(".stu-c-nav-header-mega__mobile");
	function closeAll(except) {
		menus.forEach(function (m) { if (m !== except) m.open = false; });
	}
	menus.forEach(function (m) {
		m.addEventListener("toggle", function () { if (m.open) closeAll(m); });
	});
	document.addEventListener("click", function (e) {
		if (!el.contains(e.target)) { closeAll(null); if (sheet) sheet.open = false; }
	});
	el.addEventListener("keydown", function (e) {
		if (e.key !== "Escape") return;
		var open = menus.filter(function (m) { return m.open; })[0];
		if (open) { open.open = false; open.querySelector("summary").focus(); }
		else if (sheet && sheet.open) { sheet.open = false; sheet.querySelector("summary").focus(); }
	});
	el.addEventListener("focusout", function (e) {
		menus.forEach(function (m) { if (m.open && !m.contains(e.relatedTarget)) m.open = false; });
	});
	if (bar && el.className.indexOf("--s-shadow-on-scroll") !== -1) {
		var onScroll = function () { bar.classList.toggle("is-scrolled", window.scrollY > 8); };
		window.addEventListener("scroll", onScroll, { passive: true });
		onScroll();
	}
});
