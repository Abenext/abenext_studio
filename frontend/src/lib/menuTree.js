// A menu is stored as a flat list with parents; people edit it as a list with sub-items (one level).
let counter = 0;
const key = () => `k${++counter}`;

export function toTree(items) {
	const nodes = items.map((i) => ({ ...i, key: key(), children: [] }));
	const byId = new Map(nodes.map((n) => [n.item_id, n]));
	const top = [];
	for (const n of nodes) {
		const parent = n.parent_item_id && byId.get(n.parent_item_id);
		(parent && parent !== n ? parent.children : top).push(n);
	}
	return top;
}

const FIELDS = ["item_id", "label", "link_type", "page", "anchor", "url", "description", "badge_text", "icon", "opens_new_tab"];
const ALPHABET = "abcdefghijklmnopqrstuvwxyz234567";
export function newItemId() {
	return "m_" + Array.from(globalThis.crypto.getRandomValues(new Uint8Array(10)), (b) => ALPHABET[b % 32]).join("");
}

export function toItems(tree) {
	const out = [];
	const row = (n, parent) => {
		const r = Object.fromEntries(FIELDS.map((f) => [f, n[f] === undefined || n[f] === "" ? null : n[f]]));
		r.opens_new_tab = n.opens_new_tab ? 1 : 0;
		r.parent_item_id = parent;
		return r;
	};
	for (const n of tree) {
		out.push(row(n, null));
		for (const c of n.children) out.push(row(c, n.item_id));
	}
	return out;
}

export function blankItem() {
	return { key: key(), item_id: newItemId(), label: "", link_type: "Page", page: null, anchor: null, url: null, description: null, badge_text: null, icon: null, opens_new_tab: 0, children: [] };
}

function locate(tree, k) {
	for (let i = 0; i < tree.length; i++) {
		if (tree[i].key === k) return { list: tree, index: i, parent: null, parentIndex: -1 };
		const j = tree[i].children.findIndex((c) => c.key === k);
		if (j >= 0) return { list: tree[i].children, index: j, parent: tree[i], parentIndex: i };
	}
	return null;
}
export function find(tree, k) {
	const at = locate(tree, k);
	return at ? at.list[at.index] : null;
}
/** Change a copy of the tree. Returns the same tree when nothing can change. */
export function act(tree, k, what) {
	const next = tree.map((n) => ({ ...n, children: n.children.slice() }));
	const at = locate(next, k);
	if (!at) return tree;
	const { list, index, parent, parentIndex } = at;
	const node = list[index];
	if (what === "up" || what === "down") {
		const to = index + (what === "up" ? -1 : 1);
		if (to < 0 || to >= list.length) return tree;
		list.splice(index, 1);
		list.splice(to, 0, node);
	} else if (what === "in") {
		// becomes a sub-item of the item above it; an item with sub-items stays where it is
		if (parent || index === 0 || node.children.length) return tree;
		list.splice(index, 1);
		next[index - 1].children.push(node);
	} else if (what === "out") {
		if (!parent) return tree;
		list.splice(index, 1);
		next.splice(parentIndex + 1, 0, node);
	} else if (what === "remove") {
		list.splice(index, 1);
	}
	return next;
}

/** Problems a person can fix before saving: {key: message}. */
export function problems(tree) {
	const out = {};
	const check = (n) => {
		if (!(n.label || "").trim()) out[n.key] = "Give this item a name.";
		else if (n.link_type === "Page" && !n.page) out[n.key] = "Choose the page it opens.";
		else if (n.link_type === "Anchor" && !n.anchor) out[n.key] = "Enter the link name of a section.";
		else if (n.link_type === "External URL" && !n.url) out[n.key] = "Enter the address it opens.";
	};
	for (const n of tree) {
		check(n);
		n.children.forEach(check);
	}
	return out;
}
