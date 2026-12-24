// Sign-up and invitation pages: sends each step and shows what came back. The server decides everything.
(() => {
	const card = document.getElementById("card");
	const form = card.querySelector("form");
	if (!form) return;
	const address = form.elements.address;
	const note = document.getElementById("address-note");
	const error = form.querySelector(".su-error");
	const button = form.querySelector("button");
	const label = button.textContent;

	function message(data) {
		try {
			return new DOMParser().parseFromString(JSON.parse(JSON.parse(data._server_messages).pop()).message, "text/html").body.textContent;
		} catch (e) {
			return "Something went wrong. Please try again in a minute.";
		}
	}
	async function call(method, params, post = true, api = "signup") {
		const query = post ? "" : `?${new URLSearchParams(params)}`;
		const init = post ? { method: "POST", headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": window.su.csrf }, body: JSON.stringify(params) } : {};
		let response;
		try {
			response = await fetch(`/api/method/abenext_studio.api.${api}.${method}${query}`, { ...init, headers: { Accept: "application/json", ...init.headers } });
		} catch (e) {
			throw new Error("The connection was lost. Check your internet and try again.");
		}
		const data = await response.json().catch(() => ({}));
		if (response.status === 429) throw new Error("Too many attempts. Please try again in an hour.");
		if (!response.ok) throw new Error(message(data));
		return data.message;
	}
	function done(title, text) {
		const h = document.createElement("h1");
		const p = document.createElement("p");
		h.textContent = title;
		h.tabIndex = -1;
		p.textContent = text;
		card.replaceChildren(h, p);
		h.focus();
	}

	// ---- the address: suggested from the business name, checked while typing
	let typed = Boolean(address && address.value);
	let timer;
	let latest = 0;
	const usual = note && note.textContent;
	function say(text, tone) {
		note.textContent = text;
		note.className = `su-note ${tone}`;
		address.setAttribute("aria-invalid", String(tone === "is-bad"));
	}
	function check() {
		clearTimeout(timer);
		const turn = ++latest;
		if (!address.value.trim()) return say(usual, "");
		timer = setTimeout(async () => {
			try {
				const r = await call("check_address", { address: address.value }, false);
				if (turn === latest) say(r.free ? "This address is free." : r.message, r.free ? "is-good" : "is-bad");
			} catch (e) {
				if (turn === latest) say(usual, ""); // checked again when it's sent
			}
		}, 350);
	}
	if (address) {
		address.addEventListener("input", () => {
			typed = Boolean(address.value);
			check();
		});
		if (form.elements.business)
			form.elements.business.addEventListener("input", (e) => {
				if (typed) return;
				address.value = e.target.value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "");
				check();
			});
	}

	form.addEventListener("input", () => (error.hidden = true));
	form.addEventListener("submit", async (event) => {
		event.preventDefault();
		error.hidden = true;
		const value = Object.fromEntries(new FormData(form));
		button.disabled = true;
		try {
			if (form.id === "ask") {
				button.textContent = "Sending…";
				await call("request", { ...value, time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone });
				done("Check your email", `We sent a link to ${value.email}. Open it to continue. If it isn't there in a few minutes, look in the spam folder.`);
			} else if (form.id === "confirm") {
				await call("confirm", { token: window.su.token, address: value.address });
				location.reload();
			} else if (form.id === "accept") {
				location.assign((await call("accept", { token: window.su.token }, true, "people")).path);
			} else {
				button.textContent = "Creating your website…";
				const r = await call("create", { token: window.su.token, code: value.code || null });
				location.assign(r.link);
			}
		} catch (e) {
			error.textContent = e.message;
			error.hidden = false;
			button.disabled = false;
			button.textContent = label;
		}
	});
})();
