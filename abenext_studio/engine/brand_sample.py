"""The Branding screen's sample page: every place the theme shows, on one page. Neutral text, no website data."""

from abenext_studio.engine.icons import render_icon

CSS = """
.bs { padding-block: 40px 64px; }
.bs-grid { display: grid; width: 100%; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 20px; }
.bs-stack { display: grid; gap: 18px; justify-items: start; }
.bs-card { display: grid; gap: 10px; padding: 24px; border: 1px solid var(--stu-border); border-radius: var(--stu-r-lg); background: var(--stu-surface); box-shadow: var(--stu-shadow-sm); }
.bs-ico { display: grid; place-items: center; width: 44px; height: 44px; border-radius: var(--stu-r-md); background: var(--stu-surface-tint); color: var(--stu-brand); }
.bs-form { display: grid; gap: 14px; width: 100%; }
.bs-form label { display: grid; gap: 6px; font-weight: 600; font-size: var(--stu-fs-small); }
.bs-form input { min-height: 46px; padding: 10px 14px; border: 1px solid var(--stu-border-interactive); border-radius: var(--stu-r-sm); font: inherit; font-weight: 400; color: var(--stu-ink); background: var(--stu-surface); }
.bs-form .is-focus { outline: 3px solid var(--stu-focus-ring); outline-offset: 2px; }
.bs-hover { background: var(--stu-action-hover) !important; }
.bs-off { background: var(--stu-action-disabled) !important; color: var(--stu-action-disabled-on) !important; cursor: not-allowed; }
.bs code { font-family: var(--stu-font-mono); font-size: 0.92em; }
"""


def body() -> str:
	card = lambda icon, title, text: (  # noqa: E731
		f'<div class="bs-card"><span class="bs-ico">{render_icon(icon)}</span><h3 class="stu-h4">{title}</h3>'
		f'<p class="stu-muted">{text}</p><a href="#main">Learn more</a></div>'
	)
	return f"""<main id="main" tabindex="-1">
<section class="stu-surface-tint"><div class="stu-container stu-section-y"><div class="bs-stack">
<p class="stu-eyebrow">Small heading</p><h1 class="stu-display">A headline in your brand</h1>
<p class="stu-lead">An introduction in the body font, with <a href="#main">a link inside the text</a>.</p>
<div class="stu-btns"><a class="stu-btn stu-btn--primary" href="#main">Main button</a><a class="stu-btn stu-btn--secondary" href="#main">Second button</a></div>
</div></div></section>
<section class="bs"><div class="stu-container bs-stack"><h2 class="stu-h2">Cards and text</h2>
<p>Body text looks like this. <span class="stu-muted">Quieter text looks like this.</span> Technical text: <code>INV-2026-001</code></p>
<div class="bs-grid" style-less>{card("sparkles", "First card", "Cards use your corners, borders and shadow.")}{card("shield-check", "Second card", "Icons use the main colour.")}{card("clock", "Third card", "Headings use the heading font.")}</div></div></section>
<section class="stu-surface-alt bs"><div class="stu-container bs-grid">
<div class="bs-stack"><h2 class="stu-h3">Buttons</h2><div class="stu-btns"><span class="stu-btn stu-btn--primary">Normal</span><span class="stu-btn stu-btn--primary bs-hover">Pointer over</span><span class="stu-btn bs-off">Not available</span></div>
<div class="stu-btns"><span class="stu-st stu-st--ok">Done</span><span class="stu-st stu-st--review">Waiting</span><span class="stu-st stu-st--ai">New</span><span class="stu-st stu-st--info">Note</span></div></div>
<form class="bs-form"><label>Your name<input value="Ayesha Khan" readonly></label><label>Email<input class="is-focus" value="Selected field" readonly></label></form></div></section>
<section class="stu-surface-dark bs"><div class="stu-container bs-stack"><p class="stu-eyebrow">On dark</p><h2 class="stu-h2">Dark areas stay readable</h2>
<p class="stu-lead">Text and links on the dark colour.</p><div class="stu-btns"><a class="stu-btn stu-btn--primary" href="#main">Main button</a><a class="stu-btn stu-btn--secondary" href="#main">Second button</a></div></div></section>
</main>""".replace(" style-less", "")
