/* Enquiry form: checks the fields and shows the result. Sending is done by the engine's form helper
   (capability "forms"); this script makes no network requests. Without JavaScript the browser posts the
   form and the server sends the visitor back to #<section>-sent or #<section>-error. */
StudioComponents.register("form.enquiry", function (el) {
	function word(text) { return (window.StudioWords || {})[text] || text; }
	var form = el.querySelector("[data-stu-form]");
	if (!form) return;
	var sent = el.querySelector(".stu-c-form-enquiry__done"), error = el.querySelector(".stu-c-form-enquiry__error");
	var page = form.querySelector("[data-stu-page]");
	if (page) page.value = window.location.pathname;
	/* A product page links here with ?about=<product>; it only starts the message, which visitors can change. */
	var about = (new URLSearchParams(window.location.search).get("about") || "").trim().slice(0, 140);
	var message = form.querySelector('textarea[name="message"]');
	if (about && message && !message.value) message.value = word("I'm interested in: ") + about + "\n\n";
	if (about) {
		/* tells the business which product it was, even if the visitor rewrites the message */
		var from = document.createElement("input");
		from.type = "hidden"; from.name = "about"; from.value = about;
		form.appendChild(from);
		/* and picks it in a question that offers it */
		Array.prototype.forEach.call(form.querySelectorAll("select"), function (s) {
			Array.prototype.forEach.call(s.options, function (o) { if (o.text === about) s.value = o.value; });
		});
	}
	function show(box, text) {
		sent.classList.remove("is-shown"); error.classList.remove("is-shown");
		if (!box) return;
		if (text && box === error) box.querySelector("[data-stu-error-text]").textContent = text;
		box.classList.add("is-shown");
		box.focus();
	}
	form.addEventListener("stu:form-check", function (e) {
		var fields = Array.prototype.slice.call(form.querySelectorAll("[required]"));
		fields.forEach(function (f) { f.removeAttribute("aria-invalid"); });
		var missing = fields.filter(function (f) { return !f.value.trim(); });
		var email = form.querySelector('input[type="email"]');
		if (email && email.value && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.value.trim())) missing.push(email);
		/* numbers and dates the browser itself finds wrong have an empty value */
		Array.prototype.forEach.call(form.querySelectorAll('input[type="number"], input[type="date"]'), function (f) {
			f.removeAttribute("aria-invalid");
			if (missing.indexOf(f) < 0 && f.validity && !f.validity.valid) missing.push(f);
		});
		var files = form.querySelector("[data-stu-files]");
		if (files) {
			var most = Number(files.dataset.stuFiles), mb = Number(files.dataset.stuMb);
			files.removeAttribute("aria-invalid");
			if (files.files.length > most || Array.prototype.some.call(files.files, function (f) { return f.size > mb * 1048576; })) missing.push(files);
		}
		if (missing.length) {
			e.preventDefault();
			missing.forEach(function (f) { f.setAttribute("aria-invalid", "true"); });
			var own = missing.some(function (f) { return /^(q\d+|files)$/.test(f.name); });
			show(error, own ? word("Please fill in the marked fields.") : word("Please fill in your name, a valid email and your message."));
			missing[0].focus();
		} else {
			show(null);
		}
	});
	form.addEventListener("stu:form-sent", function () { show(sent); });
	form.addEventListener("stu:form-error", function (e) { show(error, e.detail.message || null); });
});
