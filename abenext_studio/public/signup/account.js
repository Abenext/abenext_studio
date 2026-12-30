// The Studio console of an account: sends each action and shows what came back. The server decides everything.
(() => {
	function message(data) {
		try {
			return new DOMParser().parseFromString(JSON.parse(JSON.parse(data._server_messages).pop()).message, "text/html").body.textContent;
		} catch (e) {
			return "Something went wrong. Please try again in a minute.";
		}
	}
	async function call(method, params) {
		let response;
		try {
			response = await fetch(`/api/method/abenext_studio.api.accounts.${method}`, {
				method: "POST",
				headers: { Accept: "application/json", "Content-Type": "application/json", "X-Frappe-CSRF-Token": window.su.csrf },
				body: JSON.stringify(params),
			});
		} catch (e) {
			throw new Error("The connection was lost. Check your internet and try again.");
		}
		const data = await response.json().catch(() => ({}));
		if (response.status === 429) throw new Error("Too many attempts. Please try again in an hour.");
		if (!response.ok) throw new Error(message(data));
		return data.message;
	}
	function busy(button, on, text) {
		button.disabled = on;
		if (on) {
			button.dataset.label = button.textContent;
			button.textContent = text;
		} else if (button.dataset.label) button.textContent = button.dataset.label;
	}
	function show(error, text) {
		error.textContent = text;
		error.hidden = false;
	}

	// forms: activate, refresh, new website
	const steps = {
		activate: { method: "activate", wait: "Activating…", params: (f) => ({ code: f.elements.code.value }) },
		refresh: { method: "refresh", wait: "Checking…", params: () => ({}) },
		new: {
			method: "new_website",
			wait: "Creating the website… this takes a few seconds.",
			params: (f) => ({ client: f.elements.client.value, address: f.elements.address.value, domain: f.elements.domain.value }),
			tab: true, // the new website opens in Studio, signed in
		},
	};
	for (const [id, step] of Object.entries(steps)) {
		const form = document.getElementById(id);
		if (!form) continue;
		const error = form.querySelector(".su-error");
		const button = form.querySelector("button");
		form.addEventListener("input", () => (error.hidden = true));
		form.addEventListener("submit", async (event) => {
			event.preventDefault();
			busy(button, true, step.wait);
			// open the tab now, while the click still counts; popup blockers refuse it later
			const tab = step.tab ? window.open("", "_blank") : null;
			try {
				const result = await call(step.method, step.params(form));
				if (tab && result && result.link) {
					tab.opener = null;
					tab.location = result.link;
				} else if (tab) tab.close();
				window.location.reload();
			} catch (e) {
				if (tab) tab.close();
				busy(button, false);
				show(error, e.message);
			}
		});
	}

	// suggest an address from the client's name
	const form = document.getElementById("new");
	if (form) {
		let typed = false;
		form.elements.address.addEventListener("input", () => (typed = Boolean(form.elements.address.value)));
		form.elements.client.addEventListener("input", (e) => {
			if (typed) return;
			form.elements.address.value = e.target.value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "");
		});
	}

	// each website: open, finish, remove
	for (const item of document.querySelectorAll(".ac-site")) {
		const error = item.querySelector(".su-error");
		for (const button of item.querySelectorAll("button[data-do]")) {
			button.addEventListener("click", async () => {
				const action = button.dataset.do;
				if (button.dataset.confirm && !window.confirm(button.dataset.confirm)) return;
				error.hidden = true;
				// open the new tab now, while the click still counts, then send it to the one-time link
				const tab = action === "open_website" || action === "finish" ? window.open("", "_blank") : null;
				busy(button, true, action === "remove_website" ? "Removing…" : "Opening…");
				try {
					const result = await call(action, { website: item.dataset.website });
					if (tab && result && result.link) {
						tab.opener = null;
						tab.location = result.link;
					}
					if (action !== "open_website") window.location.reload();
					else busy(button, false);
				} catch (e) {
					if (tab) tab.close();
					busy(button, false);
					show(error, e.message);
				}
			});
		}
	}
})();
