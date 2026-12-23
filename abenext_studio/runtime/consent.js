/* Engine consent helper: Google Analytics loads only after a visitor accepts. Until then nothing is requested from
   Google and no analytics cookie exists. The choice is kept in this browser for 180 days. A browser that sends the
   Global Privacy Control signal counts as "no" and isn't asked. "Cookie choices" opens the banner again. */
(function () {
	var KEY = "stu-consent", DAYS = 180, loaded = false, choice = null;
	function start() {
		var box = document.querySelector("[data-stu-consent]");
		var again = document.querySelector("[data-stu-consent-again]");
		if (!box || !again) return;
		var id = box.getAttribute("data-stu-consent");
		var opener = again.querySelector("button");

		function read() {
			try {
				var s = JSON.parse(localStorage.getItem(KEY) || "null");
				var age = s ? Date.now() - s.at : -1;
				if (s && s.id === id && age >= 0 && age < DAYS * 864e5 && (s.choice === "yes" || s.choice === "no")) return s.choice;
			} catch (e) { /* storage is blocked or unreadable: ask again */ }
			return null;
		}
		function keep(value) {
			choice = value;
			try { localStorage.setItem(KEY, JSON.stringify({ id: id, choice: value, at: Date.now() })); } catch (e) { /* asked again next time */ }
		}
		function load() {
			window["ga-disable-" + id] = false;
			if (loaded) return;
			loaded = true;
			window.dataLayer = window.dataLayer || [];
			window.gtag = function () { window.dataLayer.push(arguments); };
			/* Visitors agree to statistics, not to advertising. */
			window.gtag("consent", "default", {
				analytics_storage: "granted", ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied"
			});
			window.gtag("js", new Date());
			window.gtag("config", id);
			var s = document.createElement("script");
			s.async = true;
			s.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(id);
			document.head.appendChild(s);
		}
		function forget() {
			window["ga-disable-" + id] = true;
			var parts = location.hostname.split(".");
			document.cookie.split(";").forEach(function (c) {
				var name = c.split("=")[0].trim();
				if (!/^_ga(_|$)/.test(name)) return;
				var end = name + "=; Max-Age=0; path=/";
				document.cookie = end;
				for (var i = 0; i < parts.length - 1; i++) document.cookie = end + "; domain=." + parts.slice(i).join(".");
			});
		}
		function show(open) {
			box.hidden = !open;
			again.hidden = open;
			/* Room to scroll, so the banner never covers the end of the page or a focused link. */
			var room = open ? box.offsetHeight + 32 + "px" : "";
			document.body.style.paddingBottom = room;
			document.documentElement.style.scrollPaddingBottom = room;
		}
		function choose(value) {
			keep(value);
			if (value === "yes") load(); else forget();
			var inside = box.contains(document.activeElement);
			show(false);
			if (inside) opener.focus({ preventScroll: true });
		}
		box.addEventListener("click", function (e) {
			var b = e.target.closest("[data-stu-choice]");
			if (b) choose(b.getAttribute("data-stu-choice"));
		});
		opener.addEventListener("click", function () { show(true); box.querySelector("button").focus(); });
		window.addEventListener("resize", function () { if (!box.hidden) show(true); });
		/* Another tab changed the choice. */
		window.addEventListener("storage", function (e) {
			if (e.key !== KEY || read() === choice) return;
			choice = read();
			if (choice === "yes") load(); else forget();
			show(!choice);
		});

		choice = read() || (navigator.globalPrivacyControl ? "no" : null);
		if (choice === "yes") load(); else forget();
		show(!choice);
	}
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
