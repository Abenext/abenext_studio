// Which sections the canvas doesn't show correctly yet. An edit made while a render is on its way must not be
// lost when that render arrives, and a render that fails or is overtaken hands its sections to the next one.
export class RenderScope {
	constructor() {
		this.reset();
	}
	reset() {
		this.waiting = new Set(); // a Set of ids, or null for the whole page
		this.sent = new Set();
	}
	add(id) {
		if (this.waiting) this.waiting.add(id);
	}
	all() {
		this.waiting = null;
	}
	/** Start a render: the ids to render, or null for the whole page. */
	take() {
		this.sent = this.waiting && this.sent ? new Set([...this.sent, ...this.waiting]) : null;
		this.waiting = new Set();
		return this.sent ? [...this.sent] : null;
	}
	/** The newest render arrived; `unfinished` could not be rendered yet. */
	done(unfinished = []) {
		this.sent = new Set(unfinished);
	}
}
