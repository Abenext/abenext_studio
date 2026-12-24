"""Short emails that Studio itself sends to people: sign-up and invitations."""

import frappe
from frappe import _
from frappe.utils import escape_html


class MailError(frappe.ValidationError):
	pass


def can_send() -> bool:
	"""Whether this site has an email account to send with. A muted site has none that reaches anyone."""
	from frappe.email.doctype.email_account.email_account import EmailAccount

	if frappe.conf.get("mute_emails"):
		return False
	try:
		return bool(EmailAccount.find_default_outgoing())
	except Exception:
		return False


def send(to: str, subject: str, lines: list[str], button: tuple[str, str] | None = None, small: str | None = None):
	"""Straight away, so a problem shows here and now. Every value is text."""
	parts = [f"<p>{escape_html(line)}</p>" for line in lines]
	if button:
		label, link = map(escape_html, button)
		parts.append(f'<p><a href="{link}" style="display:inline-block;background:#c20d49;color:#ffffff;padding:11px 20px;border-radius:8px;text-decoration:none;font-weight:600">{label}</a></p>')
		parts.append(f'<p style="font-size:13px;color:#526178">{link}</p>')
	if small:
		parts.append(f'<p style="font-size:13px;color:#526178">{escape_html(small)}</p>')
	try:
		frappe.sendmail(recipients=[to], subject=subject, message="\n".join(parts), now=True)
	except Exception as e:
		frappe.log_error(title="Studio: an email couldn't be sent")
		raise MailError(_("The email couldn't be sent. Please try again later.")) from e
