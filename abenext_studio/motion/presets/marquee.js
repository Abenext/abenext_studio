/* Marquee: duplicates the items once (hidden from assistive tech) and scrolls the track with the
   Web Animations API. Without JS or with reduced motion, the items simply wrap. */
StudioMotion.register("marquee", {
	setup: function (el, o, ctx) {
		var items = ctx.items(el);
		if (!items.length || !el.animate) {
			StudioMotion.reveal(el);
			return;
		}
		var track = document.createElement("div");
		track.className = "stu-mq-track";
		/* The track sits between a list and its items: say so, or screen readers lose the list. */
		if (el.matches("ul, ol")) {
			track.setAttribute("role", "list");
			el.setAttribute("role", "group");
		}
		items.forEach(function (item) {
			track.appendChild(item);
		});
		items.forEach(function (item) {
			var copy = item.cloneNode(true);
			copy.setAttribute("aria-hidden", "true");
			copy.querySelectorAll("a, button, input, select, textarea, [tabindex]").forEach(function (f) {
				f.setAttribute("tabindex", "-1");
			});
			track.appendChild(copy);
		});
		el.appendChild(track);
		el.classList.add("stu-mq-live");
		StudioMotion.reveal(el);
		var width = track.scrollWidth / 2;
		var seconds = Math.max(4, width / Math.max(10, o.speed || 40));
		/* Right-to-left pages lay the words out from the right, so they move the other way. */
		var away = "translateX(" + (getComputedStyle(el).direction === "rtl" ? "" : "-") + width + "px)";
		var frames = o.direction === "right"
			? [{ transform: away }, { transform: "translateX(0)" }]
			: [{ transform: "translateX(0)" }, { transform: away }];
		var anim = track.animate(frames, { duration: seconds * 1000, iterations: Infinity, easing: "linear" });
		anim.pause();
		var hover = false;
		var wanted = false;
		if (o.pause_on_hover !== false) {
			el.addEventListener("mouseenter", function () { hover = true; anim.pause(); });
			el.addEventListener("mouseleave", function () { hover = false; if (wanted) anim.play(); });
		}
		ctx.loop({
			play: function () { wanted = true; if (!hover) anim.play(); },
			pause: function () { wanted = false; anim.pause(); },
		});
	},
});
