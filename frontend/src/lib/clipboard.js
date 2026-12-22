// Browsers offer the clipboard API only on https and localhost; elsewhere fall back to a hidden text box.
export async function copyText(text) {
	if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
	const box = document.createElement("textarea");
	box.value = text;
	box.style.cssText = "position:fixed;opacity:0";
	document.body.appendChild(box);
	box.select();
	const ok = document.execCommand("copy");
	box.remove();
	if (!ok) throw new Error("The browser didn't allow copying.");
}
