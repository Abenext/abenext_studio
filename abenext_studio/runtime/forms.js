/* Engine form helper (capability "forms"). Component scripts can't make network requests; this trusted
   engine code sends a form[data-stu-form] to Studio's own enquiry endpoint only, then tells the component
   with events on the form: "stu:form-check" (cancelable, before sending), "stu:form-sent", "stu:form-error"
   (detail.message). Without JavaScript the form posts normally and the server redirects back to the page. */
(function () {
	var ENDPOINT = "/api/method/abenext_studio.api.forms.submit_enquiry";
	var TOKEN = "/api/method/abenext_studio.api.forms.form_token";
	function word(text) { return (window.StudioWords || {})[text] || text; }
	function emit(form, name, detail) { form.dispatchEvent(new CustomEvent(name, { detail: detail || {} })); }
	function enhance(form) {
		if (form.getAttribute("action") !== ENDPOINT || form.dataset.stuFormReady) return;
		form.dataset.stuFormReady = "1";
		form.addEventListener("submit", function (e) {
			e.preventDefault();
			var check = new CustomEvent("stu:form-check", { cancelable: true });
			if (!form.dispatchEvent(check)) return;
			var btn = form.querySelector('button[type="submit"]');
			if (btn) btn.disabled = true;
			fetch(TOKEN, { credentials: "same-origin", headers: { Accept: "application/json" } })
				.then(function (r) { return r.json(); })
				.then(function (t) {
					return fetch(ENDPOINT, {
						method: "POST", credentials: "same-origin",
						headers: { Accept: "application/json", "X-Frappe-CSRF-Token": (t.message && t.message.csrf) || "" },
						body: new FormData(form)
					});
				})
				.then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; }); })
				.then(function (res) {
					var m = res.j.message || {};
					if (res.ok && m.ok) { form.reset(); emit(form, "stu:form-sent", { message: m.message }); return; }
					emit(form, "stu:form-error", { message: res.status === 429 ? word("Too many messages from this connection. Please try again later.") : m.message || "" });
				})
				.catch(function () { emit(form, "stu:form-error", { message: word("We couldn't reach the server. Please check your connection and try again.") }); })
				.then(function () { if (btn) btn.disabled = false; });
		});
	}
	function start() { Array.prototype.forEach.call(document.querySelectorAll("form[data-stu-form]"), enhance); }
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
