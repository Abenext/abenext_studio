// What the Publish screen says while a background worker publishes (engine/publish_queue.py).
export function progressText(p) {
	if (!p) return { title: "", detail: "", percent: null };
	const who = `Publication #${p.seq}`;
	if (p.status === "Queued") return { title: `${who} is waiting to start`, detail: "A background worker takes it as soon as it's free.", percent: null };
	if (p.status !== "Rendering") return { title: `Checking ${who[0].toLowerCase()}${who.slice(1)}`, detail: "Pages, links and pictures are checked first.", percent: null };
	const total = p.total ? p.total / 2 : 0;
	const percent = p.total ? Math.min(99, Math.floor((p.done / p.total) * 100)) : 0;
	return { title: `Building ${who[0].toLowerCase()}${who.slice(1)}: ${percent}%`, detail: total ? `${total.toLocaleString("en")} pages.` : "", percent };
}
