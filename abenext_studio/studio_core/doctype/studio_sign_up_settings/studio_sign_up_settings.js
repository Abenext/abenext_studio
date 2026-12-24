frappe.ui.form.on("Studio Sign-up Settings", {
	refresh(frm) {
		const state = frm.doc.__onload || {};
		const lines = (state.problems || []).map((p) => `<li>${frappe.utils.escape_html(p)}</li>`).join("");
		const spares = __("{0} spare sites are ready for new customers.", [state.spares || 0]);
		frm.get_field("status_html").$wrapper.html(
			lines
				? `<p>${__("Customers can't sign up yet:")}</p><ul>${lines}</ul>`
				: `<p>${__("Customers can sign up at")} <a href="/studio-signup" target="_blank">/studio-signup</a>. ${spares}</p>`
		);
	},
	after_save(frm) {
		frm.reload_doc();
	},
});
