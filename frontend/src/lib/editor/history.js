// Undo and redo for one page. Typing in the same field within a moment counts as one step.
export class History {
	constructor(limit = 100) {
		this.limit = limit;
		this.past = [];
		this.future = [];
		this.lastKey = null;
		this.lastAt = 0;
	}
	/** Remember `before`, the state being changed. `key` names the field, so quick edits to it join up. */
	record(before, key = null, now = Date.now()) {
		const joins = key !== null && key === this.lastKey && now - this.lastAt < 1200 && this.past.length;
		this.lastKey = key;
		this.lastAt = now;
		this.future = [];
		if (joins) return;
		this.past.push(before);
		if (this.past.length > this.limit) this.past.shift();
	}
	undo(current) {
		if (!this.past.length) return null;
		this.lastKey = null;
		this.future.push(current);
		return this.past.pop();
	}
	redo(current) {
		if (!this.future.length) return null;
		this.lastKey = null;
		this.past.push(current);
		return this.future.pop();
	}
	clear() {
		this.past = [];
		this.future = [];
		this.lastKey = null;
	}
	get canUndo() {
		return this.past.length > 0;
	}
	get canRedo() {
		return this.future.length > 0;
	}
}
