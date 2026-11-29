/* Counter: animates the number already in the element's text; the original text is the final state. */
StudioMotion.register("counter", {
	setup: function (el, o, ctx) {
		var finalText = (el.textContent || "").trim();
		var match = finalText.match(/-?[\d,]*\.?\d+/);
		if (!match) {
			StudioMotion.reveal(el);
			return;
		}
		var raw = match[0];
		var target = parseFloat(raw.replace(/,/g, ""));
		var decimals = raw.indexOf(".") >= 0 ? raw.split(".")[1].length : 0;
		var grouped = raw.indexOf(",") >= 0;
		var format = function (n) {
			var s = n.toFixed(decimals);
			if (grouped) {
				var parts = s.split(".");
				parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
				s = parts.join(".");
			}
			return finalText.replace(raw, s);
		};
		el.setAttribute("aria-label", finalText);
		el.textContent = format(0);
		StudioMotion.reveal(el);
		ctx.whenVisible(el, function () {
			var duration = ctx.duration(o.duration || 1400);
			var t0 = null;
			var step = function (t) {
				if (t0 === null) t0 = t;
				var p = Math.min(1, (t - t0) / duration);
				var eased = 1 - Math.pow(1 - p, 3);
				el.textContent = p < 1 ? format(target * eased) : finalText;
				if (p < 1) window.requestAnimationFrame(step);
				else el.removeAttribute("aria-label");
			};
			window.requestAnimationFrame(step);
		}, o.start);
	},
});
