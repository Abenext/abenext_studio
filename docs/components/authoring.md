# Writing Studio components and animation presets

Components and presets are **trusted code**: they ship inside `abenext_studio` or inside a Frappe app that a
system administrator installs. Template packages imported through Studio can never add them. Even so, the registry
checks every component strictly when it loads and leaves out anything that breaks a rule, with the reason shown to
Studio Administrators (`list_components` → `problems`).

## Component folder

```
<app>/…/components/<category>.<name>/
├── component.json   manifest and schemas (required)
├── template.html    Jinja template (required)
├── style.css        scoped styles (required, may be empty)
├── behaviour.js     optional script
└── preview.webp     library thumbnail (640×400), made by e2e/make_component_previews.py
```

The folder name must equal the component `id`. Apps register a folder of components in `hooks.py`, relative to
the app's folder:

```python
studio_components = ["my_app/studio/components"]
studio_animation_presets = ["my_app/studio/presets"]
```

## Manifest (`component.json`)

| Key | Required | Rules |
|---|---|---|
| `id` | ✓ | `category.name`, lowercase words joined by hyphens |
| `version` | ✓ | SemVer `1.0.0`. One implementation per **major** can be installed |
| `name`, `description` | ✓ | ≤ 60 and ≤ 240 characters, plain language |
| `category` | ✓ | site, hero, features, cards, cta, content, media, social-proof, pricing, faq, contact, layout |
| `engine` | ✓ | Range the engine must satisfy, e.g. `>=1.0.0 <2.0.0` (engine is 1.0.0) |
| `props_schema` | ✓ | Schema below; **every top-level property needs `x-role`: `content` or `design`** |
| `variants` | ✓ | 1–8 `{id, name, description?}` layouts |
| `defaults` | ✓ | `{variant, props, style}`; must be valid against the schemas |
| `style_schema` | | Only choices (`enum`) or toggles (`boolean`); always design settings |
| `responsive` | | `mobile_variants` (variant ids allowed on phones), `hideable` (`{name: label}`) |
| `animations` | | `targets: {name: {label, kind: element\|group, allowed: [presets…, "none"], default}}` |
| `a11y` | | `landmark` (banner, contentinfo, navigation, main, region, none), `heading_levels` (e.g. `["h1"]`) |
| `requires` | | `components: ["site.header@^1"]`; missing dependencies leave the component out |
| `migrations` | | `{"1->2": "dotted.path"}` for major upgrades (applied by an explicit "Upgrade section" action later) |
| `tags` | | Up to 12 lowercase words |

### Schemas

A strict subset of JSON Schema: `type` (string, integer, number, boolean, array, object), `properties`, `required`,
`items`, `enum`, `default`, `minLength`/`maxLength`, `minimum`/`maximum`, `minItems`/`maxItems`, `pattern`, `$ref`,
`$defs`, `title`, `description`, plus `x-role`, `x-widget` (text, textarea, rich-text, image, icon, link, select,
list, toggle, number) and `x-help`.

- Strings need `maxLength` (or `enum`), arrays need `maxItems`. Objects never accept unknown keys.
- Built-in types via `$ref`: `studio://link` (`{type: none|page|anchor|url, page, anchor, url, new_tab}`; URLs only
  http(s), mailto, tel), `studio://image` (`{src, alt, decorative, width, height}`; public `/files/` or `/assets/`
  only; alt text required unless decorative), `studio://icon` (a name from `engine/icons.json`),
  `studio://rich-text` (sanitised on save and on render).
- Content Editors can change `content` properties of existing sections only; everything else needs Website Designer.

## Template (`template.html`)

Rendered in a sandboxed, autoescaped Jinja environment. `include`, `import` and `extends` are refused. Available:
`props`, `style`, `variant`, `section` (`id`, `anchor`, `index`, `heading`, `mobile_variant`), `site`, and the
helpers `link()`, `link_attrs()`, `img()`, `icon()`, `rich()`, `anim()`, `menu()`, `hide_m()` (documented in
`engine/render.py`).

- Use `section.heading` for the section's main heading: the first component on a page that declares `h1` gets
  `h1`, everything else `h2`.
- No `style="…"` attributes and no inline scripts: pages run under a strict Content Security Policy.
- Put `{{ anim("target") }}` on the element to animate; for `group` targets mark the children with `data-stu-item`.
- Use `props["items"]` (not `props.items`) for a property called `items`.

The renderer wraps the output in `<div class="stu-c-<id> stu-c-<id>--v-<variant> …">` and adds modifier classes for
style values (`--s-<key>-<value>`, `--s-<key>` for toggles) and the phone layout (`--m-<variant>`).

## Styles (`style.css`)

- Every selector starts with `.stu-c-<id with dots as hyphens>` (BEM `__element` and `--modifier` allowed);
  `@keyframes` names start with `stu-c-<id>`. `@media`, `@supports`, `@container` are allowed.
- Colours, fonts, radii, shadows and spacing come from theme tokens: `var(--stu-brand)`, `var(--stu-ink)`,
  `var(--stu-font-heading)`, `var(--stu-r-lg)`, `var(--stu-shadow-md)`, `var(--stu-section-y)` and so on. Literal
  colours, `url()`, `@import` and `@font-face` are refused.
- Shared base classes are available: `stu-container`, `stu-section-y`, `stu-eyebrow`, `stu-lead`, `stu-muted`,
  `stu-btn` (`--primary`, `--secondary`, `--link`), `stu-btns`, `stu-surface-<default|alt|tint|dark>`, `stu-h1…h4`,
  `stu-display`, `stu-sr`.
- Respect `prefers-reduced-motion` for any transition you add yourself.

## Behaviour (`behaviour.js`)

Optional and rarely needed. It must call `StudioComponents.register("<id>", function (el) { … })` and may not use
`eval`, the Function constructor, network requests, visitor storage, raw HTML writes or string timers.

## Animation presets

```
motion/presets/<id>.json   manifest
motion/presets/<id>.js     StudioMotion.register("<id>", { setup(el, options, ctx), final?(el, options) })
motion/presets/<id>.css    selectors must contain [data-stu-anim="<id>"]; keyframes named stu-m-<id>…
```

Manifest keys: `id`, `version`, `name`, `description`, `category` (entrance, text, number, loop, interaction,
scroll), `targets` (element/group), `options_schema` (every option needs a default), `reduced_motion`
(`final-state` or `static`), `loops`, optional `devices.mobile` (`duration_factor`, `disabled`) and `engine`.

`ctx` gives `duration(ms)`, `delay(ms)` (scaled by the theme's motion speed and phone factor), `items(el)`,
`whenVisible(el, callback, start)` and `loop({play, pause})` (adds the section's pause control and pauses
off-screen). Hide content before it reveals only under `.stu-motion-ready`, so it stays visible without JavaScript.
