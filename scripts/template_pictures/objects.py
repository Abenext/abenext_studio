"""Objects shared by the template pictures. Each is drawn around its own base point (0, 0): place it with at(...)."""

import random

from common import at, circle, ellipse, group, leaf, path, plant, rect, ring  # noqa: F401

SH = 'filter="url(#sh)"'
SS = 'filter="url(#ss)"'


def g(body, shadow=SS):
	return group(body, shadow)


def glow(x, y, r, c="#ffd98a", o=0.45):
	return circle(x, y, r, c, f'opacity="{o}" filter="url(#blur)"')


def line(x1, y1, x2, y2, c, w):
	return path(f"M{x1} {y1}L{x2} {y2}", stroke=c, width=w)


def poly(pts, fill, extra=""):
	return path("M" + "L".join(f"{round(x, 1)} {round(y, 1)}" for x, y in pts) + "Z", fill, extra=extra)


def wood(w, h, c="#c99d6d", dark="#5a3517", o=0.45):
	return rect(0, 0, w, h, c) + rect(0, 0, w, h, dark, 0, f'filter="url(#wood)" opacity="{o}"')


def backdrop(w, h, bg, disc=None, r=0.36):
	return rect(0, 0, w, h, bg) + (circle(w / 2, h / 2, min(w, h) * r * 1.15, disc) if disc else "")


# ---------------------------------------------------------------- outdoors
def sky(w, h, top, low, sun=None, hills=(), ground=None, gy=0.8):
	out = rect(0, 0, w, h, top) + rect(-w * 0.3, h * 0.3, w * 1.6, h, low, 0, 'filter="url(#b60)"')
	if sun:
		x, y, r, c = sun
		out += glow(x, y, r * 1.7, c, 0.5) + circle(x, y, r, c)
	for i, (y, c, seed) in enumerate(hills):
		rnd, pts = random.Random(seed), ""
		n = 5
		pts = f"M0 {h*y}" + "".join(f"Q{w*(k+.5)/n:.0f} {h*y-rnd.randint(30,150)} {w*(k+1)/n:.0f} {h*y+rnd.randint(-40,30):.0f}" for k in range(n))
		out += path(pts + f"L{w} {h}L0 {h}Z", c)
	return out + (rect(0, h * gy, w, h * (1 - gy), ground) if ground else "")


def mountains(w, h, base, c1, c2, snow="#f4f7fa", seed=2):
	rnd, out = random.Random(seed), ""
	for k, (c, top) in enumerate([(c2, 0.34), (c1, 0.22)]):
		x = -w * 0.1
		while x < w:
			mw, mh = w * rnd.uniform(0.34, 0.5), h * (top + rnd.uniform(0, 0.13))
			px, py = x + mw / 2, base - mh
			out += poly([(x, base), (px, py), (x + mw, base)], c) + poly([(px - mw * 0.09, py + mh * 0.18), (px, py), (px + mw * 0.1, py + mh * 0.2), (px + mw * 0.03, py + mh * 0.15), (px - mw * 0.03, py + mh * 0.22)], snow) + poly([(px, py), (x + mw, base), (px + mw * 0.06, base)], "#000000", 'opacity=".10"')
			x += mw * 0.62
	return out


def tree(s=1, c="#4f7f5b", d="#3a6347", kind="round"):
	if kind == "pine":
		b = rect(-9, -40, 18, 40, "#6b4a33") + "".join(poly([(-78 + i * 14, -34 - i * 56), (0, -150 - i * 50), (78 - i * 14, -34 - i * 56)], d if i % 2 else c) for i in range(3))
	elif kind == "palm":
		b = path("M0 0Q-18 -120 8 -240", stroke="#9a7350", width=18) + "".join(at(path("M0 0Q60 -56 138 6Q62 -18 0 0Z", c if i % 2 else d), 8, -240, a) for i, a in enumerate([-160, -125, -62, -25, 12, 165]))
	else:
		b = rect(-10, -80, 20, 80, "#6b4a33") + circle(0, -150, 82, d) + circle(-34, -132, 60, c) + circle(36, -142, 62, c) + circle(0, -190, 58, c) + circle(-20, -200, 26, "#ffffff", 'opacity=".12"')
	return at(b, 0, 0, 0, s)


def bush(w, c, d):
	return "".join(circle(-w / 2 + w * i / 4, -18 - (i % 2) * 14, w * 0.17, c if i % 2 else d) for i in range(5)) + rect(-w / 2, -20, w, 20, d, 10)


def windows(x, y, w, h, cols, rows, glass, frame="#ffffff", gap=0.34, lit=None, seed=1):
	rnd = random.Random(seed)
	cw, rh = w / cols, h / rows
	return "".join(rect(x + c * cw + cw * gap / 2, y + r * rh + rh * gap / 2, cw * (1 - gap), rh * (1 - gap), lit if lit and rnd.random() < 0.3 else glass, 2, f'stroke="{frame}" stroke-width="5"') for r in range(rows) for c in range(cols))


def house(w, h, wall, roof, door, glass="#bfe0ea", kind="gable", trim="#ffffff"):
	b = rect(-w / 2, -h, w, h, wall) + rect(w * 0.18, -h, w * 0.32, h, "#000", 0, 'opacity=".06"')
	if kind == "gable":
		b += poly([(-w / 2 - 34, -h), (0, -h - w * 0.34), (w / 2 + 34, -h)], roof) + poly([(0, -h - w * 0.34), (w / 2 + 34, -h), (w * 0.1, -h)], "#000", 'opacity=".12"') + circle(0, -h - w * 0.11, w * 0.055, glass, f'stroke="{trim}" stroke-width="7"')
	elif kind == "flat":
		b += rect(-w / 2 - 26, -h - 26, w + 52, 30, roof)
	else:
		b += poly([(-w / 2 - 26, -h), (-w / 2 - 26, -h - 46), (w / 2 + 26, -h - w * 0.2), (w / 2 + 26, -h)], roof)
	b += rect(-w * 0.07, -h * 0.5, w * 0.14, h * 0.5, door, 4) + circle(w * 0.045, -h * 0.24, 5, "#f2d28a")
	for x in (-w * 0.34, w * 0.2):
		b += rect(x, -h * 0.68, w * 0.17, h * 0.36, glass, 3, f'stroke="{trim}" stroke-width="8"') + line(x + w * 0.085, -h * 0.68, x + w * 0.085, -h * 0.32, trim, 5)
	return b


def block(w, floors, cols, wall, glass, fh=74, frame="#ffffff", lit=None, seed=1, top=None):
	h = floors * fh + 30
	return rect(-w / 2, -h, w, h, wall) + rect(w * 0.26, -h, w * 0.24, h, "#000", 0, 'opacity=".08"') + windows(-w / 2 + 12, -h + 18, w - 24, h - 34, cols, floors, glass, frame, 0.34, lit, seed) + rect(-w / 2 - 8, -h - 14, w + 16, 16, top or wall)


def crane(h, c):
	b = rect(-14, -h, 28, h, "none", 0, f'stroke="{c}" stroke-width="7"') + "".join(path(f"M-14 {-y}L14 {-y-36}M14 {-y}L-14 {-y-36}", stroke=c, width=4) for y in range(0, h - 30, 36))
	b += rect(-150, -h - 26, 610, 26, "none", 0, f'stroke="{c}" stroke-width="7"') + "".join(path(f"M{x} {-h}L{x+20} {-h-26}L{x+40} {-h}", stroke=c, width=4) for x in range(-150, 450, 40))
	return b + poly([(-14, -h - 26), (0, -h - 100), (14, -h - 26)], c) + line(0, -h - 98, 420, -h - 26, c, 4) + line(0, -h - 98, -140, -h - 26, c, 4) + rect(-150, -h, 56, 46, "#5b6168") + line(340, -h, 340, -h + 130, "#30363c", 4) + rect(20, -h + 4, 44, 46, c, 4)


def frame(cols, floors, c, cw=110, fh=96):
	w = cols * cw
	return "".join(rect(-w / 2 + i * cw - 8, -floors * fh, 16, floors * fh, c) for i in range(cols + 1)) + "".join(rect(-w / 2 - 14, -i * fh - 8, w + 28, 16, c) for i in range(1, floors + 1)) + "".join(line(-w / 2 + (i % cols) * cw, -(i + 1) * fh, -w / 2 + (i % cols + 1) * cw, -i * fh, c, 4) for i in range(floors))


# ---------------------------------------------------------------- rooms
def room(w, h, wall, floor, fy=0.74, skirting="#ffffff"):
	return rect(0, 0, w, h, wall) + rect(0, h * fy, w, h * (1 - fy), floor) + rect(0, h * fy - 12, w, 14, skirting)


def window(w, h, view=("#cfe6ee", "#9cc4a8"), fr="#ffffff", arch=False, bars=2):
	rr = w / 2 if arch else 6
	clip = f"win{int(w)}x{int(h)}{int(rr)}"
	out = f'<clipPath id="{clip}">' + rect(-w / 2, -h / 2, w, h, "#000", rr) + "</clipPath>" + rect(-w / 2 - 14, -h / 2 - 14, w + 28, h + 28, fr, rr + 12 if arch else 8, SS)
	out += group(rect(-w / 2, -h / 2, w, h, view[0]) + path(f"M{-w/2} {h*.2}Q{-w*.2} {h*.02} 0 {h*.18}T{w/2} {h*.1}L{w/2} {h/2}L{-w/2} {h/2}Z", view[1]), f'clip-path="url(#{clip})"')
	return out + "".join(rect(-w / 2 + w * i / bars - 5, -h / 2, 10, h, fr) for i in range(1, bars)) + (rect(-w / 2, -5, w, 10, fr) if bars > 1 else "")


def picture(w, h, fr, bg, a, b):
	return rect(-w / 2 - 10, -h / 2 - 10, w + 20, h + 20, fr, 2, SS) + rect(-w / 2, -h / 2, w, h, bg) + circle(w * 0.1, -h * 0.12, w * 0.2, a) + path(f"M{-w/2} {h*.2}Q0 {-h*.1} {w/2} {h*.22}L{w/2} {h/2}L{-w/2} {h/2}Z", b)


def sofa(w, c, d, legs="#5a3d2a", cushions=("#e9c9a0", "#ffffff")):
	return rect(-w / 2 + 20, -190, w - 40, 130, c, 26) + rect(-w / 2, -140, 62, 120, d, 26) + rect(w / 2 - 62, -140, 62, 120, d, 26) + rect(-w / 2 + 50, -92, w - 100, 62, c, 16) + line(0, -88, 0, -36, d, 4) + rect(-w / 2 + 24, -36, w - 48, 20, d, 8) + "".join(rect(x, -18, 12, 20, legs) for x in (-w / 2 + 40, w / 2 - 52)) + at(rect(-38, -38, 76, 76, cushions[0], 12), -w * 0.27, -116, -12) + at(rect(-34, -34, 68, 68, cushions[1], 12), w * 0.27, -114, 10)


def armchair(c, d, legs="#5a3d2a"):
	return rect(-74, -210, 148, 170, c, 40) + rect(-96, -120, 46, 92, d, 20) + rect(50, -120, 46, 92, d, 20) + rect(-60, -84, 120, 50, c, 14) + rect(-70, -40, 140, 18, d, 8) + line(-62, -24, -76, 4, legs, 9) + line(62, -24, 76, 4, legs, 9)


def chair(c, seat=None, back=170):
	return "".join(line(x, -96, x * 1.12, 0, c, 11) for x in (-46, 46)) + rect(-60, -108, 120, 18, seat or c, 8) + line(-50, -108, -54, -96 - back, c, 11) + line(50, -108, 54, -96 - back, c, 11) + "".join(rect(-50, -118 - back * k, 100, 16, c, 8) for k in (0.4, 0.68, 0.96))


def table(w, c, d, h=150, top=22):
	return rect(-w / 2, -h, w, top, c, 6) + line(-w / 2 + 34, -h + top, -w / 2 + 16, 0, d, 15) + line(w / 2 - 34, -h + top, w / 2 - 16, 0, d, 15)


def pendant(drop, c, r=70, on=True):
	return line(0, 0, 0, drop, "#55504a", 4) + (glow(0, drop + 90, r * 1.5, "#ffdd94", 0.35) if on else "") + path(f"M{-r} {drop+r}Q{-r} {drop} 0 {drop}Q{r} {drop} {r} {drop+r}Z", c) + ellipse(0, drop + r, r, 9, "#fff0c4")


def floorlamp(c, h=380):
	return line(0, 0, 0, -h, "#4b443e", 8) + ellipse(0, 0, 54, 10, "#4b443e") + glow(0, -h + 40, 120, "#ffdd94", 0.3) + path(f"M-62 {-h+50}L-38 {-h-50}L38 {-h-50}L62 {-h+50}Z", c)


def rug(w, c, d):
	return ellipse(0, 0, w / 2, w * 0.09, c) + ellipse(0, 0, w * 0.43, w * 0.072, "none", f'stroke="{d}" stroke-width="6"')


def bed(w, c, d, linen="#ffffff"):
	return rect(-w / 2, -300, w, 220, d, 24) + rect(-w / 2 + 14, -140, w - 28, 120, linen, 20) + path(f"M{-w/2+6} -104Q0 -150 {w/2-6} -104L{w/2-2} -16L{-w/2+2} -16Z", c) + "".join(rect(x, -190, w * 0.34, 74, linen, 26, SS) for x in (-w * 0.4, w * 0.06)) + rect(-w / 2, -26, w, 26, d, 6)


def shelves(w, h, rows, c, items, seed=1):
	"""items: list of functions(rnd) -> (width, svg drawn from the shelf line)."""
	rnd, out = random.Random(seed), rect(0, 0, w, h, c, 6, SS)
	rh = h / rows
	for r in range(rows):
		out += rect(12, r * rh + 12, w - 24, rh - 16, "#000", 2, 'opacity=".14"')
		x = 26
		while True:
			iw, body = rnd.choice(items)(rnd)
			if x + iw > w - 24:
				break
			out += at(body, x + iw / 2, (r + 1) * rh - 5)
			x += iw + rnd.randint(4, 14)
	return out


def s_bottle(cols, cap="#ffffff", h=90):
	def f(rnd):
		c, k = rnd.choice(cols), rnd.uniform(0.75, 1)
		return 40, rect(-17, -h * k, 34, h * k, c, 7) + rect(-8, -h * k - 16, 16, 18, cap, 3) + rect(-17, -h * k * 0.62, 34, h * k * 0.34, "#ffffff", 0, 'opacity=".75"')
	return f


def s_box(cols, h=86):
	def f(rnd):
		c, bw, k = rnd.choice(cols), rnd.choice([46, 58, 72]), rnd.uniform(0.6, 1)
		return bw, rect(-bw / 2, -h * k, bw, h * k, c, 3) + rect(-bw / 2, -h * k * 0.7, bw, h * k * 0.26, "#ffffff", 0, 'opacity=".7"')
	return f


def s_book(cols, h=100):
	def f(rnd):
		c, bw, k = rnd.choice(cols), rnd.choice([18, 24, 30]), rnd.uniform(0.7, 1)
		return bw, rect(-bw / 2, -h * k, bw, h * k, c, 2) + rect(-bw / 2, -h * k + 14, bw, 5, "#ffffff", 0, 'opacity=".55"')
	return f


def vase(c, flowers=None):
	out = ""
	if flowers:
		for i, (x, y) in enumerate([(-46, -210), (-14, -250), (26, -226), (54, -196), (4, -196)]):
			out += path(f"M0 -90Q{x*.3} -150 {x} {y}", stroke="#5f8559", width=5) + "".join(circle(x + a, y + b, 15, flowers[i % len(flowers)]) for a, b, _ in ring(6, 17)) + circle(x, y, 10, "#f6d27a")
	return out + path("M-26 -100L26 -100Q20 -84 44 -52Q54 -10 26 0L-26 0Q-54 -10 -44 -52Q-20 -84 -26 -100Z", c) + path("M-32 -54Q-38 -24 -22 -12", stroke="#ffffff", width=6, extra='opacity=".4"')


def bouquet(cols, n=9, s=1, seed=4):
	rnd, out = random.Random(seed), ""
	pts = [(0, 0), *[(x, y) for x, y, _ in ring(6, 66)], *[(x, y) for x, y, _ in ring(10, 122, 14)]]
	out += "".join(at(leaf(80, "#7d9c72" if i % 2 else "#5f8559"), x, y, a + 90) for i, (x, y, a) in enumerate(ring(12, 120)))
	for i, (x, y) in enumerate(pts[:n + 8]):
		c = cols[i % len(cols)]
		r = rnd.randint(28, 38)
		out += "".join(circle(x + a, y + b, r * 0.62, c) for a, b, _ in ring(6, r * 0.55, i * 20)) + circle(x, y, r * 0.52, c) + circle(x, y, r * 0.5, "#000", 'opacity=".07"') + path(f"M{x-r*.25:.0f} {y}A{r*.28:.0f} {r*.28:.0f} 0 1 1 {x+r*.1:.0f} {y+r*.24:.0f}", stroke="#ffffff", width=3, extra='opacity=".6"')
	return at(out, 0, 0, 0, s)


# ---------------------------------------------------------------- vehicles
def wheel(r, x, y, rim="#c9d0d6"):
	return circle(x, y, r, "#23272b") + circle(x, y, r * 0.6, rim) + circle(x, y, r * 0.18, "#23272b") + "".join(line(x, y, x + a, y + b, "#8b949c", 4) for a, b, _ in ring(5, r * 0.52, -90))


def car(c, d, kind="sedan", glass="#bcd9e4"):
	roof = {"sedan": "M-170 -112Q-120 -196 -30 -200L60 -200Q130 -196 186 -116Z", "suv": "M-196 -116L-168 -214Q-160 -226 -140 -226L110 -226Q136 -226 190 -116Z", "hatch": "M-196 -112Q-180 -200 -110 -206L40 -206Q110 -200 170 -114Z"}[kind]
	body = path("M-286 -40Q-292 -104 -226 -112L-170 -120L196 -118Q270 -108 288 -78Q296 -40 280 -36L-276 -36Q-286 -36 -286 -40Z", c)
	return ellipse(0, 4, 300, 15, "#000", 'opacity=".22"') + path(roof, c) + at(path(roof, glass), 0, -24, 0, 0.84) + line(0, -204 if kind != "suv" else -224, 4, -116, c, 15) + body + path("M-280 -72L284 -72", stroke=d, width=5) + rect(-70, -100, 34, 7, d, 3) + rect(76, -100, 34, 7, d, 3) + ellipse(276, -88, 13, 11, "#fff3c0") + rect(-288, -98, 18, 20, "#d84a3a", 5) + "".join(circle(x, -34, 56, d) + wheel(47, x, -32) for x in (-176, 176)) + path("M-150 -108Q0 -118 180 -106", stroke="#ffffff", width=5, extra='opacity=".45"')


def van(c, d, mark="#ffffff", glass="#bcd9e4"):
	return ellipse(0, 4, 300, 15, "#000", 'opacity=".22"') + path("M-280 -40L-280 -250Q-280 -272 -258 -272L120 -272Q150 -272 176 -236L236 -150L278 -130Q292 -122 292 -100L292 -40Z", c) + path("M92 -244L124 -244Q142 -242 156 -222L204 -150L92 -150Z", glass) + line(70, -262, 70, -44, d, 4) + line(-120, -262, -120, -44, d, 4) + rect(-280, -66, 572, 14, d) + rect(-240, -196, 92, 60, mark, 6, 'opacity=".9"') + rect(-96, -180, 130, 14, mark, 7, 'opacity=".9"') + rect(-96, -154, 84, 12, mark, 6, 'opacity=".6"') + ellipse(284, -96, 9, 15, "#fff3c0") + "".join(circle(x, -34, 57, d) + wheel(47, x, -32) for x in (-170, 190))


def truck(cab, box, d, glass="#bcd9e4", ribs=True):
	return ellipse(0, 4, 430, 16, "#000", 'opacity=".22"') + rect(-420, -330, 580, 268, box, 6) + ("".join(line(x, -318, x, -74, "#00000022", 5) for x in range(-390, 150, 34)) if ribs else "") + rect(-430, -66, 800, 20, d) + path("M176 -50L176 -260Q176 -276 194 -276L288 -276Q304 -276 314 -256L350 -168L392 -150Q404 -144 404 -126L404 -50Z", cab) + path("M206 -248L284 -248L318 -164L206 -164Z", glass) + rect(206, -138, 40, 8, d, 4) + ellipse(394, -92, 9, 15, "#fff3c0") + "".join(wheel(44, x, -28) for x in (-340, -244, 60, 300))


def container(w, h, c, d):
	return rect(0, 0, w, h, c, 3) + "".join(rect(x, 10, 9, h - 20, d, 0, 'opacity=".55"') for x in range(16, int(w) - 10, 24)) + rect(0, 0, w, 9, d) + rect(0, h - 9, w, 9, d)


# ---------------------------------------------------------------- things
def parcel(w, h, c="#c89a68", tape="#e9cfa6", label=True):
	return rect(-w / 2, -h, w, h, c, 4) + rect(-w / 2, -h, w * 0.5, h, "#ffffff", 4, 'opacity=".10"') + rect(-w * 0.07, -h, w * 0.14, h, tape, 0, 'opacity=".8"') + (rect(w * 0.14, -h * 0.5, w * 0.28, h * 0.3, "#ffffff", 3) + rect(w * 0.18, -h * 0.42, w * 0.18, 5, "#555") + rect(w * 0.18, -h * 0.34, w * 0.12, 5, "#999") if label else "")


def cards(w, h, accent, soft, bg="#ffffff", seed=1, kind="board"):
	"""The inside of an app window, drawn from its top left corner."""
	rnd = random.Random(seed)
	out = rect(0, 0, w, h, bg)
	if kind == "board":
		out += rect(0, 0, w * 0.18, h, soft) + "".join(rect(w * 0.03, h * (0.1 + i * 0.1), w * 0.11, h * 0.028, accent if i == 1 else "#b9bfd0", 4) for i in range(6))
		for c in range(3):
			x = w * (0.22 + c * 0.26)
			out += rect(x, h * 0.08, w * 0.1, h * 0.03, "#5d6478", 4)
			y = h * 0.16
			for _ in range(rnd.choice([2, 3])):
				ch = h * rnd.choice([0.18, 0.24])
				out += rect(x, y, w * 0.235, ch, "#ffffff", 8, 'stroke="#dfe3ee" stroke-width="2"') + rect(x + 14, y + 14, w * 0.07, h * 0.022, rnd.choice([accent, "#f2a65a", "#57b894"]), 5) + rect(x + 14, y + h * 0.065, w * 0.17, h * 0.018, "#8b93a7", 3) + rect(x + 14, y + h * 0.1, w * 0.12, h * 0.016, "#c9cfdd", 3) + circle(x + w * 0.205, y + ch - 20, 10, accent)
				y += ch + h * 0.03
	elif kind == "chart":
		out += "".join(rect(w * (0.05 + i * 0.31), h * 0.08, w * 0.28, h * 0.2, soft, 8) + rect(w * (0.08 + i * 0.31), h * 0.12, w * 0.1, h * 0.022, "#8b93a7", 3) + rect(w * (0.08 + i * 0.31), h * 0.18, w * 0.15, h * 0.045, accent, 4) for i in range(3))
		pts = [(w * (0.06 + i * 0.11), h * (0.8 - (i * 0.045 + rnd.uniform(0, 0.13)))) for i in range(9)]
		out += poly([*pts, (pts[-1][0], h * 0.9), (pts[0][0], h * 0.9)], accent, 'opacity=".15"') + path("M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in pts), stroke=accent, width=7) + rect(w * 0.05, h * 0.9, w * 0.9, 3, "#c9cfdd")
	else:
		out += "".join(rect(w * 0.06, h * (0.08 + i * 0.17), w * 0.88, h * 0.14, soft, 8) + circle(w * 0.13, h * (0.15 + i * 0.17), h * 0.038, accent if i % 2 == 0 else "#57b894") + rect(w * 0.2, h * (0.125 + i * 0.17), w * rnd.uniform(0.25, 0.42), h * 0.022, "#5d6478", 3) + rect(w * 0.2, h * (0.165 + i * 0.17), w * 0.2, h * 0.016, "#b9bfd0", 3) + rect(w * 0.76, h * (0.135 + i * 0.17), w * 0.12, h * 0.03, accent, 8, 'opacity=".35"') for i in range(5))
	return out


def laptop(s, screen, body="#c9ced6", dark="#23272f"):
	"""screen: svg drawn on 600 x 380."""
	return at(rect(-316, -404, 632, 404, dark, 18) + f'<svg x="-300" y="-388" width="600" height="372" viewBox="0 0 600 372">{screen}</svg>' + path("M-390 0L390 0L372 26Q370 30 360 30L-360 30Q-370 30 -372 26Z", body) + rect(-56, 0, 112, 9, "#9aa1ab", 4), 0, 0, 0, s)


def phone(s, screen, dark="#23272f"):
	"""screen: svg drawn on 220 x 440."""
	return at(rect(-122, -464, 244, 464, dark, 34) + f'<svg x="-110" y="-452" width="220" height="440" viewBox="0 0 220 440">{screen}</svg>' + rect(-34, -448, 68, 12, dark, 6), 0, 0, 0, s)


def monitor(s, screen, dark="#23272f"):
	return at(rect(-50, -70, 100, 60, "#9aa1ab") + rect(-110, -14, 220, 16, "#9aa1ab", 8) + rect(-320, -470, 640, 400, dark, 14) + f'<svg x="-304" y="-454" width="608" height="368" viewBox="0 0 600 372">{screen}</svg>', 0, 0, 0, s)


def book(w, h, c, d="#ffffff", lines=True):
	return rect(-w / 2, -h / 2, w, h, c, 6) + rect(-w / 2, -h / 2, w * 0.09, h, "#000", 4, 'opacity=".18"') + (rect(-w * 0.2, -h * 0.25, w * 0.5, h * 0.05, d, 3) + rect(-w * 0.2, -h * 0.15, w * 0.32, h * 0.035, d, 3, 'opacity=".7"') if lines else "")


def openbook(w, h, ink="#9aa3ad", pic=None):
	out = path(f"M0 {-h*.44}Q{-w*.25} {-h*.56} {-w/2} {-h*.46}L{-w/2} {h*.46}Q{-w*.25} {h*.36} 0 {h*.48}Q{w*.25} {h*.36} {w/2} {h*.46}L{w/2} {-h*.46}Q{w*.25} {-h*.56} 0 {-h*.44}Z", "#fffdf8") + line(0, -h * 0.44, 0, h * 0.48, "#d9d4c8", 4)
	out += "".join(rect(-w * 0.43, -h * 0.34 + i * h * 0.09, w * [0.34, 0.36, 0.3, 0.35, 0.22][i % 5], h * 0.022, ink, 3) for i in range(8))
	return out + (rect(w * 0.08, -h * 0.34, w * 0.34, h * 0.36, pic, 6) if pic else "") + "".join(rect(w * 0.08, h * 0.1 + i * h * 0.09, w * [0.34, 0.28, 0.32][i], h * 0.022, ink, 3) for i in range(3))


def sheet(w, h, accent, rows=8, head=True, seed=1, ink="#aab1bb"):
	rnd = random.Random(seed)
	return rect(-w / 2, -h / 2, w, h, "#ffffff", 4) + (rect(-w * 0.4, -h * 0.42, w * 0.38, h * 0.04, accent, 2) if head else "") + "".join(rect(-w * 0.4, -h * 0.3 + i * h * 0.075, w * rnd.uniform(0.5, 0.8), h * 0.016, ink, 3) for i in range(rows))


def pencil(l, c="#e0a526"):
	return rect(-9, -l, 18, l, c, 3) + rect(-3, -l, 6, l, "#ffffff", 0, 'opacity=".25"') + poly([(-9, 0), (9, 0), (0, 32)], "#f3dfb0") + poly([(-3, 22), (3, 22), (0, 32)], "#333") + rect(-9, -l - 20, 18, 22, "#d98a8a", 4)


def cup(c, d="#ffffff"):
	return path("M-44 -84L44 -84L34 0L-34 0Z", c) + path("M40 -70Q82 -66 66 -32Q56 -16 36 -20", stroke=c, width=11) + ellipse(0, -84, 44, 9, "#7a4b2a") + rect(-38, -52, 74, 10, d, 2, 'opacity=".6"')


def bottle(w, h, c, label="#ffffff", cap="#d9b36c", kind="round"):
	return rect(-w / 2, -h, w, h, c, w * 0.16) + rect(-w * 0.19, -h - w * 0.34, w * 0.38, w * 0.36, cap, 5) + (path(f"M0 {-h-w*.34}L0 {-h-w*.6}L{w*.34} {-h-w*.6}", stroke=cap, width=10) if kind == "pump" else "") + rect(-w / 2, -h * 0.66, w, h * 0.36, label) + rect(-w * 0.26, -h * 0.56, w * 0.52, 7, "#555", 3, 'opacity=".55"') + rect(-w * 0.18, -h * 0.47, w * 0.36, 5, "#555", 3, 'opacity=".35"') + rect(-w * 0.4, -h + 10, w * 0.1, h - 20, "#ffffff", 5, 'opacity=".28"')


def towel(w, c, n=3):
	return "".join(rect(-w / 2, -(i + 1) * 46, w, 44, c[i % len(c)], 20) + line(-w / 2 + 18, -(i + 1) * 46 + 22, w / 2 - 8, -(i + 1) * 46 + 22, "#00000018", 4) for i in range(n))


def candle(c, h=90):
	return glow(0, -h - 40, 70, "#ffcf7a", 0.5) + rect(-28, -h, 56, h, c, 6) + line(0, -h, 0, -h - 14, "#444", 3) + path(f"M0 {-h-10}Q-14 {-h-32} 0 {-h-58}Q14 {-h-32} 0 {-h-10}Z", "#ffb948")


def dumbbell(c="#3a3f45", p="#c9ed5a", s=1):
	return at(rect(-90, -13, 180, 26, "#aab0b6", 10) + "".join(rect(x, -58, 36, 116, c, 9) + rect(x + (38 if x < 0 else -26), -44, 24, 88, p, 7) for x in (-162, 126)), 0, 0, 0, s)


def barbell(w, plates):
	out = rect(-w / 2, -8, w, 16, "#c4cacf", 8)
	for k in (-1, 1):
		x = k * (w / 2 - 50)
		for i, (r, c) in enumerate(plates):
			out += rect(x - k * i * 30 - 13, -r, 26, r * 2, c, 8) + rect(x - k * i * 30 - 13, -r, 8, r * 2, "#ffffff", 4, 'opacity=".12"')
	return out


def kettlebell(c, band, s=1):
	return at(path("M-46 -96Q-58 -176 0 -178Q58 -176 46 -96", stroke=c, width=26) + circle(0, -58, 70, c) + rect(-44, -8, 88, 12, c, 4) + rect(-62, -76, 124, 18, band, 4) + ellipse(-28, -84, 14, 20, "#ffffff", 'opacity=".14"'), 0, 0, 0, s)


def wrench(c, l=300):
	return rect(-17, -l + 50, 34, l - 100, c, 10) + rect(-7, -l + 80, 14, l - 160, "#00000022", 7) + path(f"M-46 {-l}Q-58 {-l+70} 0 {-l+84}Q58 {-l+70} 46 {-l}L20 {-l-6}L20 {-l+32}L-20 {-l+32}L-20 {-l-6}Z", c) + circle(0, -34, 44, c) + circle(0, -34, 20, "#00000055")


def hammer(c, head="#5b6168", l=300):
	return rect(-13, -l, 26, l, c, 9) + path(f"M-78 {-l-28}L62 {-l-28}L62 {-l+30}L-40 {-l+30}Q-80 {-l+24} -100 {-l+2}Z", head, extra="")


def screwdriver(c, l=280):
	return rect(-5, -l, 10, l * 0.62, "#b9c0c7") + rect(-10, -l, 20, 16, "#b9c0c7", 2) + rect(-22, -l * 0.42, 44, l * 0.42, c, 16) + "".join(rect(x, -l * 0.38, 5, l * 0.32, "#00000022", 2) for x in (-11, 0, 9))


def scissors(blade="#c4cacf", handle="#8b465e"):
	return at(path("M-9 0L-6 -230Q4 -236 10 -220L12 0Z", blade), 0, 0, -11) + at(path("M9 0L6 -230Q-4 -236 -10 -220L-12 0Z", blade), 0, 0, 11) + circle(0, -26, 9, "#70777e") + "".join(circle(x, 62, 40, "none", f'stroke="{handle}" stroke-width="17"') + line(x * 0.25, 0, x * 0.7, 30, handle, 17) for x in (-46, 46))


def comb(c, w=260):
	return rect(-w / 2, -34, w, 30, c, 10) + "".join(rect(-w / 2 + 12 + i * 13, -10, 6, 62, c, 2) for i in range(int((w - 20) / 13)))


def brush(c, bristle="#3d2b22", ferrule="#c9ced3", l=300, w=40):
	return rect(-w * 0.28, -l * 0.56, w * 0.56, l * 0.56, c, 10) + rect(-w * 0.45, -l * 0.7, w * 0.9, l * 0.16, ferrule) + path(f"M{-w*.45} {-l*.7}Q{-w*.6} {-l*.88} 0 {-l}Q{w*.6} {-l*.88} {w*.45} {-l*.7}Z", bristle)


def gear(r, c, hole="#00000055", teeth=12):
	return "".join(at(rect(-r * 0.13, -r * 1.16, r * 0.26, r * 0.34, c, 4), 0, 0, 360 * i / teeth) for i in range(teeth)) + circle(0, 0, r, c) + circle(0, 0, r * 0.72, "#ffffff", 'opacity=".10"') + circle(0, 0, r * 0.3, hole)


def bulb(s=1, glass="#ffe9a8", on=True):
	return at((glow(0, -130, 130, "#ffd870", 0.5) if on else "") + path("M-34 -50Q-36 -84 -66 -108Q-92 -190 0 -214Q92 -190 66 -108Q36 -84 34 -50Z", glass) + path("M-20 -56L-26 -116L0 -96L26 -116L20 -56", stroke="#d98a2b", width=5) + rect(-34, -52, 68, 42, "#aab0b6", 6) + "".join(rect(-34, -42 + i * 13, 68, 4, "#7c838a") for i in range(3)) + rect(-14, -12, 28, 12, "#5b6168", 5), 0, 0, 0, s)


def tap(c="#c4cacf", d="#8f979e"):
	return rect(-30, -40, 60, 40, d, 6) + path("M0 -36L0 -170Q0 -230 62 -230Q124 -230 124 -168L124 -132", stroke=c, width=38) + rect(100, -140, 48, 18, d, 5) + line(-46, -118, 20, -118, d, 16) + rect(-66, -138, 26, 42, "#3f86b5", 8)


def drop(s, c):
	return at(path("M0 -60C26 -20 36 0 36 20A36 36 0 1 1 -36 20C-36 0 -26 -20 0 -60Z", c) + path("M-16 16Q-16 34 2 38", stroke="#ffffff", width=6, extra='opacity=".7"'), 0, 0, 0, s)


def shield(s, c, d, mark="#ffffff"):
	return at(path("M0 -140Q60 -104 116 -104Q122 46 0 130Q-122 46 -116 -104Q-60 -104 0 -140Z", c) + path("M0 -140Q60 -104 116 -104Q122 46 0 130Z", d) + path("M-46 -6L-10 32L52 -42", stroke=mark, width=20), 0, 0, 0, s)


def lock(s, c, d):
	return at(path("M-44 -90L-44 -130Q-44 -184 0 -184Q44 -184 44 -130L44 -90", stroke=d, width=22) + rect(-76, -98, 152, 120, c, 16) + circle(0, -46, 15, d) + rect(-6, -42, 12, 34, d, 4), 0, 0, 0, s)


def globe(r, sea, land, stand="#8a6a4a"):
	return path(f"M{-r*.9} {-r*1.9}A{r*1.16} {r*1.16} 0 0 0 {r*.7} {-r*.3}", stroke=stand, width=11) + circle(0, -r * 1.22, r, sea) + path(f"M{-r*.7} {-r*1.6}Q{-r*.2} {-r*2.1} {r*.1} {-r*1.7}Q{r*.0} {-r*1.3} {-r*.3} {-r*1.2}Q{-r*.4} {-r*.8} {-r*.6} {-r*1.1}Z", land) + path(f"M{r*.3} {-r*1.3}Q{r*.8} {-r*1.5} {r*.8} {-r*1.1}Q{r*.6} {-r*.6} {r*.3} {-r*.7}Z", land) + rect(-10, -r * 0.24, 20, r * 0.2, stand) + ellipse(0, 0, r * 0.62, 13, stand)


def camera(c="#2b2d30", d="#45484c", ring_c="#d9b36c"):
	return rect(-150, -190, 300, 190, c, 22) + rect(-60, -226, 110, 44, c, 10) + rect(84, -208, 44, 20, "#a33", 6) + rect(-150, -140, 300, 84, d) + circle(0, -98, 88, "#17181a") + circle(0, -98, 88, "none", f'stroke="{ring_c}" stroke-width="5"') + circle(0, -98, 58, "#26384a") + circle(0, -98, 34, "#4b7493") + circle(-20, -120, 15, "#ffffff", 'opacity=".6"') + rect(-126, -174, 42, 20, "#e9e4d6", 4)


def tshirt(c, d=None, mark=None):
	return path("M-60 -250Q0 -214 60 -250L134 -214L170 -128L110 -104L104 -130L104 0L-104 0L-104 -130L-110 -104L-170 -128L-134 -214Z", c) + path("M-60 -250Q0 -200 60 -250", stroke=d or "#00000022", width=9) + (mark or "")


def dress(c, d):
	return path("M-58 -330L-40 -330Q0 -290 40 -330L58 -330L52 -220L46 -190Q90 -90 130 0L-130 0Q-90 -90 -46 -190L-52 -220Z", c) + rect(-50, -204, 100, 16, d, 4) + "".join(path(f"M{x*.4} -180Q{x*.7} -90 {x} -6", stroke=d, width=4, extra='opacity=".5"') for x in (-90, -40, 20, 70))


def coat(c, d):
	return path("M-62 -340Q0 -300 62 -340L130 -300L158 -70L112 -60L98 -210L104 0L-104 0L-98 -210L-112 -60L-158 -70L-130 -300Z", c) + line(0, -296, 0, 0, d, 5) + path("M-62 -340L0 -200L62 -340", stroke=d, width=8) + "".join(circle(16, y, 7, d) for y in (-170, -120, -70))


def hanger(body, c="#8a6a4a"):
	return path("M0 -14Q0 -40 18 -40Q34 -40 30 -56Q24 -72 6 -66", stroke="#9aa0a6", width=6) + path("M-92 30L0 -14L92 30", stroke=c, width=11) + body


def handbag(c, d, metal="#d9b36c"):
	return path("M-62 -140Q-62 -236 0 -236Q62 -236 62 -140", stroke=d, width=15) + path("M-120 -150L120 -150L138 0Q138 8 128 8L-128 8Q-138 8 -138 0Z", c) + path("M-120 -150L120 -150L112 -76Q0 -40 -112 -76Z", d) + rect(-16, -74, 32, 32, metal, 6)


def jewel(r, c, d):
	return poly([(-r, 0), (-r * 0.5, -r * 0.62), (r * 0.5, -r * 0.62), (r, 0), (0, r * 1.1)], c) + poly([(-r, 0), (r, 0), (r * 0.36, 0), (0, r * 1.1), (-r * 0.36, 0)], d) + poly([(-r * 0.5, -r * 0.62), (-r * 0.36, 0), (0, -r * 0.62), (r * 0.36, 0), (r * 0.5, -r * 0.62)], "#ffffff", 'opacity=".55"')


def ringj(r, metal, c, d, stone=34):
	return circle(0, 0, r, "none", f'stroke="{metal}" stroke-width="17"') + path(f"M{-r*.7} {-r*.7}A{r} {r} 0 0 1 {r*.1} {-r}", stroke="#ffffff", width=5, extra='opacity=".6"') + poly([(-20, -r + 6), (-28, -r - 26), (28, -r - 26), (20, -r + 6)], metal) + at(jewel(stone, c, d), 0, -r - 34)


def veg(kind, s=1):
	b = {
		"carrot": path("M-26 -130Q0 -150 26 -130Q20 -40 0 20Q-20 -40 -26 -130Z", "#e98433") + "".join(line(-16 + i * 4, -104 + i * 26, 4 + i * 3, -108 + i * 26, "#c9661d", 4) for i in range(3)) + "".join(at(leaf(70, "#5f9a4b"), 0, -134, a) for a in (-26, 0, 26)),
		"tomato": circle(0, -46, 50, "#d8432f") + ellipse(-18, -64, 12, 8, "#ffffff", 'opacity=".5"') + "".join(at(leaf(28, "#4f8a3f"), 0, -90, a) for a in (-90, -40, 40, 90)),
		"aubergine": path("M-10 -128Q40 -120 50 -56Q52 4 0 6Q-52 4 -46 -50Q-40 -110 -10 -128Z", "#5b2f5f") + path("M-26 -40Q-30 -14 -14 -4", stroke="#ffffff", width=7, extra='opacity=".4"') + path("M-26 -116Q0 -150 24 -112Z", "#5f8a4b"),
		"cabbage": circle(0, -56, 62, "#7fb069") + path("M-58 -50Q-20 -100 0 -56Q20 -100 58 -50M0 -56L0 4M-30 -100Q0 -70 30 -102", stroke="#dff0cf", width=6),
		"apple": path("M0 -84C-30 -100 -62 -80 -58 -40C-54 -6 -24 8 0 0C24 8 54 -6 58 -40C62 -80 30 -100 0 -84Z", "#c8362f") + line(0, -84, 8, -112, "#6b4a33", 7) + at(leaf(36, "#6fa354"), 8, -104, 62) + ellipse(-26, -62, 9, 15, "#ffffff", 'opacity=".45"'),
		"orange": circle(0, -46, 48, "#f09a2e") + circle(0, -88, 6, "#6b8f3f") + ellipse(-16, -62, 12, 9, "#ffffff", 'opacity=".45"'),
		"corn": path("M-26 0Q-38 -90 0 -146Q38 -90 26 0Z", "#f0c53f") + "".join(circle(x, y, 6, "#dba92a") for y in range(-110, 0, 20) for x in (-13, 1, 15)) + path("M-30 6Q-66 -70 -16 -112Q-32 -50 0 6Z", "#7ba653") + path("M30 6Q66 -70 16 -112Q32 -50 0 6Z", "#69954a"),
		"pepper": path("M0 -100C-46 -116 -62 -60 -50 -20C-42 12 -16 6 0 -2C16 6 42 12 50 -20C62 -60 46 -116 0 -100Z", "#e0b02e") + path("M-18 -86Q-30 -50 -20 -14", stroke="#ffffff", width=8, extra='opacity=".45"') + path("M0 -100Q-4 -124 14 -132", stroke="#5f8a4b", width=12),
		"leek": rect(-15, -120, 30, 120, "#eef3e0", 12) + "".join(at(leaf(120, c), 0, -110, a) for a, c in ((-20, "#5f9a4b"), (18, "#4f8a3f"), (0, "#7ab35f"))),
	}[kind]
	return at(b, 0, 0, 0, s)


def crate(w, h, c="#c9975e", d="#9d6f3e", fill=()):
	out = ""
	for i, k in enumerate(fill):
		out += at(veg(k, 0.95), -w / 2 + w * (i + 0.6) / (len(fill) + 0.2), -h + 26 - (i % 2) * 16, (i % 3 - 1) * 9)
	return out + "".join(rect(-w / 2, -h + i * h / 3 + 3, w, h / 3 - 7, c, 4) for i in range(3)) + rect(-w / 2, -h, 20, h, d, 3) + rect(w / 2 - 20, -h, 20, h, d, 3)


def dog(c="#b9783f", d="#8b5228", s=1):
	return at(path("M-70 0Q-96 -150 -20 -178L50 -170Q96 -110 78 0Z", c) + ellipse(-4, -40, 44, 58, "#f6e4cb") + path("M70 -30Q128 -50 120 -104", stroke=c, width=22) + ellipse(0, -226, 82, 74, c) + path("M-76 -262Q-128 -250 -112 -170Q-90 -160 -66 -214Z", d) + path("M76 -262Q128 -250 112 -170Q90 -160 66 -214Z", d) + ellipse(0, -198, 44, 36, "#f6e4cb") + ellipse(0, -214, 15, 11, "#2b211b") + path("M0 -204Q-4 -184 -20 -184M0 -204Q4 -184 20 -184", stroke="#2b211b", width=5) + circle(-32, -240, 9, "#2b211b") + circle(32, -240, 9, "#2b211b") + circle(-29, -243, 3, "#fff") + circle(35, -243, 3, "#fff") + ellipse(-38, -4, 32, 15, c) + ellipse(38, -4, 32, 15, c) + rect(-56, -160, 112, 17, "#2f7d7a", 8) + circle(0, -140, 12, "#f2c04f"), 0, 0, 0, s)


def cat(c="#8a8f97", d="#6b7078", s=1):
	return at(path("M-56 0Q-80 -120 -16 -150L36 -146Q74 -90 60 0Z", c) + path("M56 -14Q130 -20 112 -106Q104 -130 92 -112", stroke=c, width=18) + poly([(-62, -214), (-58, -274), (-18, -240)], c) + poly([(62, -214), (58, -274), (18, -240)], c) + ellipse(0, -196, 68, 56, c) + "".join(line(x, -244, x * 0.8, -224, d, 6) for x in (-14, 0, 14)) + ellipse(-26, -200, 10, 12, "#e8d36a") + ellipse(26, -200, 10, 12, "#e8d36a") + ellipse(-26, -200, 3, 10, "#1f1f22") + ellipse(26, -200, 3, 10, "#1f1f22") + poly([(-7, -182), (7, -182), (0, -174)], "#d98a8a") + "".join(line(k * 20, -176 + j, k * 84, -182 + j * 2, "#ffffff", 2) for k in (-1, 1) for j in (0, 9)) + ellipse(-4, -40, 30, 46, "#ffffff", 'opacity=".35"') + ellipse(-26, -3, 24, 12, c) + ellipse(28, -3, 24, 12, c), 0, 0, 0, s)


def blocks(cols):
	return "".join(at(rect(-44, -88, 88, 88, c, 10) + rect(-32, -76, 64, 64, "#ffffff", 8, 'opacity=".3"') + m, x, y, r) for (x, y, r, m), c in zip([(-94, 0, 0, circle(0, -44, 18, "#fff")), (0, 0, 0, poly([(-20, -26), (20, -26), (0, -64)], "#fff")), (94, 0, 0, rect(-17, -61, 34, 34, "#fff", 4)), (-46, -90, 4, rect(-20, -50, 40, 12, "#fff", 5)), (48, -90, -5, circle(0, -44, 18, "none", 'stroke="#fff" stroke-width="9"')), (2, -182, 3, path("M-18 -44L-4 -28L20 -58", stroke="#fff", width=10))], cols * 3))


def guitar(c="#c98243", d="#7a4522"):
	return path("M0 -250C64 -250 62 -190 50 -166C40 -144 52 -126 70 -106C112 -52 74 20 0 20C-74 20 -112 -52 -70 -106C-52 -126 -40 -144 -50 -166C-62 -190 -64 -250 0 -250Z", c) + circle(0, -128, 30, "#2b1a12") + circle(0, -128, 37, "none", f'stroke="{d}" stroke-width="5"') + rect(-40, -44, 80, 13, d, 4) + rect(-14, -520, 28, 380, d, 4) + "".join(rect(-14, -500 + i * 34, 28, 3, "#d9c9a8") for i in range(9)) + path("M-20 -588L20 -588L16 -516L-16 -516Z", d) + "".join(circle(k * 28, -576 + j * 22, 7, "#d9c9a8") for k in (-1, 1) for j in range(3)) + "".join(line(x, -580, x, -40, "#f4ead6", 1.6) for x in (-8, -3, 3, 8))


def keys(n, w=44, h=190):
	return "".join(rect(i * w, 0, w - 3, h, "#fffdf8", 5) for i in range(n)) + "".join(rect(i * w + w * 0.68, 0, w * 0.6, h * 0.6, "#23201e", 4) for i in range(n - 1) if i % 7 not in (2, 6))


def easel(pic, c="#a8713f"):
	return line(0, -470, 0, 0, c, 15) + line(-60, -400, -130, 0, c, 15) + line(60, -400, 130, 0, c, 15) + rect(-150, -410, 300, 250, "#fffdf8", 4, SS) + f'<svg x="-138" y="-398" width="276" height="226" viewBox="0 0 276 226">{pic}</svg>' + rect(-170, -160, 340, 17, c, 5)


def server(w, h, units, c, led, seed=1):
	rnd = random.Random(seed)
	uh = (h - 30) / units
	return rect(0, 0, w, h, c, 10, SH) + "".join(rect(14, 16 + i * uh, w - 28, uh - 8, "#ffffff", 4, 'opacity=".07"') + "".join(rect(28 + k * 13, 22 + i * uh, 6, uh - 20, "#000", 2, 'opacity=".35"') for k in range(int((w - 120) / 13))) + "".join(circle(w - 36 - k * 20, 12 + (i + 0.5) * uh, 5, rnd.choice([led, led, "#f2b84b", "#ffffff44"])) for k in range(3)) for i in range(units))


def solar(w, h, cols, rows, c="#23406b", d="#5f86b8", skew=-18):
	cw, rh = w / cols, h / rows
	return f'<g transform="skewX({skew})">' + rect(-6, -6, w + 12, h + 12, "#dfe5ea", 4) + "".join(rect(i * cw + 3, j * rh + 3, cw - 6, rh - 6, c, 2) + line(i * cw + cw / 2, j * rh + 4, i * cw + cw / 2, j * rh + rh - 4, d, 1.6) + line(i * cw + 4, j * rh + rh / 2, i * cw + cw - 4, j * rh + rh / 2, d, 1.6) for i in range(cols) for j in range(rows)) + poly([(0, 0), (w * 0.4, 0), (w * 0.12, h), (0, h)], "#ffffff", 'opacity=".10"') + "</g>"


def mosque(c, dome, trim="#d9b36c", glass="#2c4a42"):
	out = "".join(rect(x - 20, -430, 40, 430, c) + rect(x - 28, -330, 56, 13, trim) + rect(x - 28, -436, 56, 13, trim) + path(f"M{x-24} -436Q{x-22} -482 {x} -510Q{x+22} -482 {x+24} -436Z", dome) + line(x, -510, x, -534, trim, 5) for x in (-330, 330))
	out += rect(-260, -210, 520, 210, c) + rect(-150, -262, 300, 60, c) + path("M-140 -260Q-170 -380 0 -460Q170 -380 140 -260Z", dome) + line(0, -460, 0, -500, trim, 6) + path("M-15 -514A17 17 0 1 0 12 -530A13 13 0 1 1 -15 -514Z", trim) + rect(-272, -218, 544, 14, trim)
	arch = lambda x, w, h, f: path(f"M{x-w/2} 0L{x-w/2} {-h*.6}Q{x-w/2} {-h*.9} {x} {-h}Q{x+w/2} {-h*.9} {x+w/2} {-h*.6}L{x+w/2} 0Z", f)  # noqa: E731
	return out + arch(0, 112, 168, trim) + arch(0, 92, 152, glass) + "".join(arch(x, 66, 124, trim) + arch(x, 50, 110, glass) for x in (-190, -100, 100, 190))


def tea(c, body):  # a tray with a few things on it
	return ellipse(0, 0, 200, 30, c) + body


def spray(c, d="#ffffff"):
	return path("M-44 0L-44 -120Q-42 -150 -16 -164L-16 -196L18 -196L18 -164Q44 -150 44 -120L44 0Z", c) + path("M-20 -226L30 -226L58 -208L30 -194L-20 -194Z", d) + path("M-14 -196Q-30 -176 -38 -160", stroke=d, width=9) + rect(-44, -92, 88, 56, "#ffffff", 0, 'opacity=".75"') + rect(-28, -76, 56, 7, c, 3)


def bucket(c, d, foam=True):
	return ("".join(circle(x, y, r, "#ffffff") for x, y, r in ((-52, -134, 26), (-14, -146, 34), (30, -138, 28), (60, -130, 18))) if foam else "") + path("M-84 -130L84 -130L66 0L-66 0Z", c) + rect(-90, -138, 180, 18, d, 8) + path("M-84 -130Q0 -20 84 -130", stroke=d, width=7)


def cctv(c="#e9edf1", d="#2b3138"):
	return rect(-130, -60, 30, 120, d, 6) + line(-110, 0, -50, 0, d, 18) + at(rect(-70, -40, 210, 84, c, 18) + rect(130, -30, 24, 64, d, 8) + circle(142, 2, 20, "#5b8fb5") + rect(-70, -56, 236, 18, c, 8) + circle(-36, 18, 7, "#d84a3a"), 0, 0, 14)


def machine(w, c, d, accent):
	"""A wide machine tool with a window, a panel and a base."""
	return rect(-w / 2, -330, w, 330, c, 10) + rect(-w / 2, -40, w, 40, d, 4) + rect(-w * 0.38, -280, w * 0.48, 190, "#1f2a33", 8) + rect(-w * 0.36, -268, w * 0.44, 166, "#6f8fa6", 4, 'opacity=".55"') + rect(w * 0.18, -290, w * 0.22, 220, d, 8) + rect(w * 0.2, -274, w * 0.18, 84, "#bfe3d0", 4) + "".join(circle(w * (0.225 + (i % 3) * 0.065), -164 + (i // 3) * 36, 10, [accent, "#e9edf1", "#57b894"][i % 3]) for i in range(6)) + rect(-w * 0.16, -268, w * 0.06, 90, "#c4cacf") + poly([(-w * 0.155, -178), (-w * 0.105, -178), (-w * 0.13, -146)], "#f0d27a") + rect(-w * 0.3, -128, w * 0.32, 22, "#aab3ba", 3) + rect(-w / 2, -330, w, 22, accent)
