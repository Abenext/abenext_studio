/* Path draw: strokes [data-stu-draw] paths (or every path) in order. The drawn lines are the final state,
   so without JS or with reduced motion the illustration is simply shown complete. */
StudioMotion.register("path-draw", {
	setup: function (el, o, ctx) {
		var paths = Array.prototype.slice.call(el.querySelectorAll("[data-stu-draw]"));
		if (!paths.length) paths = Array.prototype.slice.call(el.querySelectorAll("path"));
		var nodes = Array.prototype.slice.call(el.querySelectorAll("[data-stu-node]"));
		var lengths = paths.map(function (p) {
			try {
				return p.getTotalLength();
			} catch (e) {
				return 0;
			}
		});
		paths.forEach(function (p, i) {
			if (!lengths[i]) return;
			p.style.strokeDasharray = lengths[i] + " " + lengths[i];
			p.style.strokeDashoffset = String(lengths[i]);
		});
		ctx.whenVisible(el, function () {
			var duration = ctx.duration(o.duration || 1400);
			var stagger = ctx.delay(o.stagger === undefined ? 180 : o.stagger);
			StudioMotion.reveal(el);
			nodes.forEach(function (n, i) {
				n.style.transitionDelay = Math.round(duration * 0.4 + i * 70) + "ms";
			});
			paths.forEach(function (p, i) {
				if (!lengths[i]) return;
				p.style.transition = "stroke-dashoffset " + duration + "ms var(--stu-ease-standard) " + i * stagger + "ms";
				window.requestAnimationFrame(function () {
					p.style.strokeDashoffset = "0";
				});
			});
			var total = duration + Math.max(0, paths.length - 1) * stagger;
			window.setTimeout(function () {
				paths.forEach(function (p) {
					p.style.strokeDasharray = "";
					p.style.strokeDashoffset = "";
					p.style.transition = "";
				});
				startSignal();
			}, total + 60);
		}, o.start);

		function startSignal() {
			var dot = el.querySelector("[data-stu-signal]");
			var track = el.querySelector("[data-stu-track]") || paths[0];
			if (!o.signal && o.signal !== undefined) return;
			if (!dot || !track || !track.getTotalLength) return;
			var len = track.getTotalLength();
			var trip = ctx.duration(o.signal_duration || 5000);
			var raf = null;
			var t0 = null;
			var offset = 0;
			var frame = function (t) {
				if (t0 === null) t0 = t - offset;
				var p = ((t - t0) % trip) / trip;
				var pt = track.getPointAtLength(p * len);
				dot.setAttribute("cx", pt.x.toFixed(1));
				dot.setAttribute("cy", pt.y.toFixed(1));
				dot.style.opacity = p < 0.08 ? String(p / 0.08) : p > 0.9 ? String((1 - p) / 0.1) : "1";
				raf = window.requestAnimationFrame(frame);
			};
			el.classList.add("stu-pd-live");
			ctx.loop({
				play: function () {
					if (raf) return;
					t0 = null;
					raf = window.requestAnimationFrame(frame);
				},
				pause: function () {
					if (!raf) return;
					window.cancelAnimationFrame(raf);
					raf = null;
					offset = t0 === null ? 0 : (performance.now() - t0) % trip;
				},
			});
		}
	},
});
