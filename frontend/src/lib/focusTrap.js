// Keeps keyboard focus inside an open dialog or drawer, and returns it to where it was on close.
const FOCUSABLE =
	'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function trapFocus(container, { initial = null } = {}) {
	const previous = document.activeElement;
	function items() {
		return Array.from(container.querySelectorAll(FOCUSABLE)).filter((el) => el.offsetParent !== null || el === document.activeElement);
	}
	function onKey(e) {
		if (e.key !== "Tab") return;
		const list = items();
		if (!list.length) return;
		const first = list[0];
		const last = list[list.length - 1];
		if (e.shiftKey && document.activeElement === first) {
			e.preventDefault();
			last.focus();
		} else if (!e.shiftKey && document.activeElement === last) {
			e.preventDefault();
			first.focus();
		}
	}
	container.addEventListener("keydown", onKey);
	requestAnimationFrame(() => {
		const target = (initial && container.querySelector(initial)) || items()[0];
		target && target.focus();
	});
	return function release() {
		container.removeEventListener("keydown", onKey);
		if (previous && typeof previous.focus === "function") previous.focus();
	};
}
