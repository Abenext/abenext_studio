/* Demo sequence: plays a scripted product demo once, then rests on its final, readable state.
   Steps are [data-stu-step] elements; [data-stu-type] text types out; [data-stu-meter] (an SVG rect) and
   [data-stu-ring] (an SVG circle with pathLength 100) fill to the values already in the markup.
   The markup is the final state, so without JS or with reduced motion nothing changes.
   It replays when the scene is shown again (a "stu:scene" event from the component) or from Replay. */
StudioMotion.register("demo-sequence", {
	setup: function (el, o, ctx) {
		var steps = Array.prototype.slice.call(el.querySelectorAll("[data-stu-step]"));
		var typed = Array.prototype.slice.call(el.querySelectorAll("[data-stu-type]")).map(function (n) {
			return { node: n, text: n.textContent };
		});
		var meters = Array.prototype.slice.call(el.querySelectorAll("[data-stu-meter]")).map(function (n) {
			return { node: n, value: n.getAttribute("width") };
		});
		var rings = Array.prototype.slice.call(el.querySelectorAll("[data-stu-ring]")).map(function (n) {
			return { node: n, value: n.getAttribute("stroke-dasharray") };
		});
		var timers = [];
		var running = false;
		var played = false;
		var replayBtn = null;
		var stepMs = ctx.duration(o.step || 650);

		var later = function (fn, ms) {
			timers.push(window.setTimeout(fn, ms));
		};
		var clear = function () {
			timers.forEach(window.clearTimeout);
			timers = [];
		};
		var finish = function () {
			clear();
			running = false;
			el.classList.remove("stu-ds-run");
			steps.forEach(function (s) {
				s.classList.add("stu-ds-on", "stu-ds-done");
			});
			typed.forEach(function (t) {
				t.node.textContent = t.text;
				t.node.classList.remove("stu-ds-caret");
			});
			meters.forEach(function (m) {
				m.node.setAttribute("width", m.value);
			});
			rings.forEach(function (r) {
				r.node.setAttribute("stroke-dasharray", r.value);
			});
			if (replayBtn) replayBtn.hidden = false;
		};
		var isShown = function () {
			return el.offsetParent !== null || el.getClientRects().length > 0;
		};
		var play = function () {
			clear();
			if (!isShown()) {
				finish();
				return;
			}
			running = true;
			played = true;
			if (replayBtn) replayBtn.hidden = true;
			el.classList.add("stu-ds-run");
			steps.forEach(function (s) {
				s.classList.remove("stu-ds-on", "stu-ds-done");
			});
			meters.forEach(function (m) {
				m.node.setAttribute("width", "0");
			});
			rings.forEach(function (r) {
				r.node.setAttribute("stroke-dasharray", "0 100");
			});
			typed.forEach(function (t) {
				t.node.textContent = "";
			});
			var t = 200;
			steps.forEach(function (s, i) {
				later(function () {
					s.classList.add("stu-ds-on");
				}, t + i * Math.round(stepMs * 0.45));
			});
			t += steps.length * Math.round(stepMs * 0.45) + stepMs;
			var meterMax = steps.length ? steps.length : 1;
			steps.forEach(function (s, i) {
				later(function () {
					s.classList.add("stu-ds-done");
					var share = (i + 1) / meterMax;
					meters.forEach(function (m) {
						m.node.setAttribute("width", String(Math.round(parseFloat(m.value || "0") * share)));
					});
					rings.forEach(function (r) {
						var v = parseFloat(r.value || "0");
						r.node.setAttribute("stroke-dasharray", Math.round(v * share) + " 100");
					});
				}, t + i * stepMs);
			});
			t += steps.length * stepMs;
			if (o.typing !== false) {
				typed.forEach(function (tp) {
					var chars = tp.text.length;
					var per = Math.max(12, Math.min(28, Math.round(2400 / Math.max(chars, 1))));
					tp.node.classList.add("stu-ds-caret");
					for (var c = 1; c <= chars; c += 2) {
						(function (n) {
							later(function () {
								tp.node.textContent = tp.text.slice(0, n);
							}, t + n * per);
						})(c);
					}
					t += chars * per + 300;
				});
			}
			later(finish, t + 200);
		};

		if (o.replay !== false) {
			var slot = el.querySelector("[data-stu-replay-slot]") || el;
			replayBtn = document.createElement("button");
			replayBtn.type = "button";
			replayBtn.className = "stu-ds-replay";
			replayBtn.hidden = true;
			replayBtn.textContent = "Replay demo";
			replayBtn.addEventListener("click", play);
			slot.appendChild(replayBtn);
		}
		el.addEventListener("stu:scene", play);
		el.addEventListener("stu:scene-hide", function () {
			if (running) finish();
		});
		StudioMotion.reveal(el);
		ctx.whenVisible(
			el,
			function () {
				if (!played) play();
			},
			o.start || 0
		);
	},
});
