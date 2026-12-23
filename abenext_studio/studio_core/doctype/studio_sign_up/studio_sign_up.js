frappe.ui.form.on("Studio Sign-up", {
	refresh(frm) {
		if (frm.doc.status !== "Waiting for approval") return;
		const send = (method) => frm.call(method).then(() => frm.reload_doc());
		frm.add_custom_button(__("Approve"), () => send("approve")).addClass("btn-primary");
		frm.add_custom_button(__("Decline"), () => {
			frappe.confirm(__("Decline this request? {0} gets a short email.", [frappe.utils.escape_html(frm.doc.email)]), () => send("decline"));
		});
	},
});
