"""Pictures for Thread, Aurelia, Basket, Circuit and Fieldnote. Usage: python3 scripts/template_pictures/batch_8.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900
S = 1100


def thread():
	r, bl, sand, ink = "#963e50", "#e9c3bb", "#d9c0a3", "#3b2a2e"
	out = {}
	out["rack"] = (1600, 900, room(1600, 900, "#f3ddd6", "#d9b9a8", 0.82, "#fbf2ee") + at(rect(-170, -270, 340, 540, "#fbf2ee", 170), 1330, 440) + line(260, 150, 1120, 150, ink, 11) + line(290, 150, 270, 820, ink, 11) + line(1090, 150, 1110, 820, ink, 11) + "".join(at(g(hanger(at(b, 0, 360 if t else 300), "#c9a27f")), x, 210) for x, t, b in ((380, 1, coat(sand, "#a98c6c")), (560, 1, dress(r, "#7a2f40")), (720, 0, tshirt("#fffaf6")), (880, 1, coat("#8f9b8c", "#6b7868")), (1020, 1, dress(bl, "#d3a096"))) for _ in (0,)) + at(table(260, "#fbf2ee", "#c9a27f", 130, 20) + at(handbag(r, "#7a2f40"), 0, -130, 0, 0.7), 1330, 820) + at(vase("#fffaf6", [bl, r, "#ffffff"]), 140, 820, 0, 1.3))
	flat = lambda bg, body, disc="#ffffff55": (S, S, rect(0, 0, S, S, bg) + circle(S / 2, S / 2, 400, disc) + g(body, SS))  # noqa: E731
	out["coat"] = flat("#ead7c2", at(hanger(at(coat(sand, "#a98c6c"), 0, 360), "#8a6a4a"), 550, 280, 0, 1.55))
	out["dress"] = flat("#f0cfc9", at(hanger(at(dress(r, "#7a2f40"), 0, 350), "#8a6a4a"), 550, 290, 0, 1.55))
	out["shirt"] = flat("#dfe2da", at(tshirt("#fffaf6", "#d9d0c6"), 550, 820, 0, 2.3))
	out["bag"] = flat("#e6c8b8", at(handbag("#7a4632", "#5f3423"), 550, 800, 0, 2.1))
	out["scarf"] = flat("#e9dccf", path("M360 300Q550 200 740 300Q800 420 660 470L720 860L560 860L570 500Q420 500 360 420Z", r) + "".join(path(f"M{370+i*40} {310-(i*9 if i<5 else (9-i)*9)}L{400+i*36} {455+abs(i-4)*3}", stroke="#b9606f", width=7) for i in range(9)) + "".join(line(566 + i * 20, 860, 562 + i * 20, 905, r, 6) for i in range(8)))
	return out


def aurelia():
	au, d = "#e5c994", "#b9975a"
	vel = lambda w, h, c="#2b2522", c2="#3a312c": rect(0, 0, w, h, c) + circle(w * 0.5, h * 0.45, w * 0.42, c2) + glow(w * 0.3, h * 0.15, w * 0.22, au, 0.16)  # noqa: E731
	pearls = lambda n, r, y0, k: "".join(circle(round(-r + 2 * r * i / (n - 1)), round(y0 + k * (1 - ((i - (n - 1) / 2) / ((n - 1) / 2)) ** 2)), 15, "#f6efe3") + circle(round(-r + 2 * r * i / (n - 1)) - 5, round(y0 + k * (1 - ((i - (n - 1) / 2) / ((n - 1) / 2)) ** 2)) - 5, 4, "#ffffff") for i in range(n))  # noqa: E731
	pend = path("M-170 -260Q-150 60 0 100Q150 60 170 -260", stroke=au, width=6) + circle(0, 108, 12, "none", f'stroke="{au}" stroke-width="5"') + at(path("M0 -60C34 -14 44 10 44 30A44 44 0 1 1 -44 30C-44 10 -34 -14 0 -60Z", au) + at(jewel(26, "#8fb7c9", "#6b98ad"), 0, 26), 0, 186)
	out = {}
	out["display"] = (1200, 1300, vel(1200, 1300) + at(path("M-190 0Q-210 -360 -84 -420Q-60 -470 -60 -540L60 -540Q60 -470 84 -420Q210 -360 190 0Z", "#4a3f38"), 600, 1010) + at(pend, 600, 700, 0, 0.82) + rect(0, 1000, 1200, 300, "#1d1917") + rect(0, 1000, 1200, 6, d) + at(g(ringj(70, au, "#f2f7fa", "#c9dbe4", 30)), 270, 1130) + at(g(ringj(56, "#e9e4da", "#d98a98", "#b9606f", 24)), 430, 1160) + at(g(circle(0, 0, 100, "none", f'stroke="{au}" stroke-width="18"') + "".join(circle(x, y, 8, "#f2f7fa") for x, y, _ in ring(14, 100))), 900, 1130))
	out["rings"] = (S, S, vel(S, S) + at(g(ringj(150, au, "#f2f7fa", "#c9dbe4", 64)), 430, 640) + at(g(ringj(112, "#e9e4da", "#8fb7c9", "#6b98ad", 46)), 740, 700))
	out["necklace"] = (S, S, vel(S, S) + at(g(pend), 550, 500, 0, 1.5))
	out["pearls"] = (S, S, vel(S, S, "#33292a", "#45383a") + at(g(pearls(19, 300, -200, 330)), 550, 480, 0, 1.15) + "".join(at(g(circle(0, 0, 13, au) + line(0, 12, 0, 50, au, 5) + circle(0, 82, 32, "#f6efe3") + circle(-10, 72, 9, "#ffffff")), x, 860) for x in (450, 650)))
	out["sketch"] = (W, H, wood(W, H, "#4a3a2e", "#140d08", 0.5) + at(g(rect(-320, -240, 640, 480, "#f6efe3", 3)) + circle(-110, 40, 92, "none", 'stroke="#6b5a48" stroke-width="5"') + path("M-136 -56L-160 -96L-110 -150L-60 -96L-84 -56M-160 -96L-60 -96", stroke="#6b5a48", width=4) + line(-230, 170, 20, 170, "#b9975a", 2) + "".join(rect(90, -120 + i * 44, [150, 120, 160, 90][i], 7, "#b9a890", 3) for i in range(4)) + "".join(at(jewel(22, c, e), 120 + i * 60, 110) for i, (c, e) in enumerate((("#8fb7c9", "#6b98ad"), ("#d98a98", "#b9606f"), ("#9fc3a0", "#739b75")))), 540, 440, -4) + at(g(pencil(260, d)), 980, 520, 26) + at(g(ringj(60, au, "#f2f7fa", "#c9dbe4", 26)), 980, 760))
	return out


def basket():
	gr, l = "#38703f", "#e6efd6"
	bask = lambda: path("M-170 -150Q0 -420 170 -150", stroke="#a8713f", width=20) + path("M-210 -160L210 -160L164 20L-164 20Z", "#c98f58") + "".join(line(-196 + i * 4, -130 + i * 36, 196 - i * 4, -130 + i * 36, "#a8713f", 7) for i in range(5)) + "".join(line(x, -156, x * 0.8, 16, "#a8713f", 5) for x in range(-170, 200, 48))  # noqa: E731
	out = {}
	cols = [gr, "#e98433", "#e2b53f", "#c8362f", "#6f9fc4"]
	out["market"] = (1600, 850, rect(0, 0, 1600, 850, "#f3f0d9") + "".join(rect(i * 100, 0, 100, 120, gr if i % 2 else "#ffffff") + circle(i * 100 + 50, 120, 50, gr if i % 2 else "#ffffff") for i in range(16)) + at(shelves(420, 250, 2, "#d9b184", [s_bottle(cols), s_box(cols)], 5), 90, 230) + at(shelves(420, 250, 2, "#d9b184", [s_bottle(cols), s_box(cols)], 12), 1090, 230) + rect(0, 740, 1600, 110, "#c9a67c") + "".join(at(g(crate(330, 130, fill=f)), x, 700) for x, f in ((250, ("tomato", "pepper", "tomato", "pepper")), (620, ("cabbage", "aubergine", "cabbage", "leek")), (990, ("orange", "apple", "orange", "apple")), (1360, ("carrot", "corn", "carrot", "corn")))) + "".join(at(g(crate(330, 110)), x, 810) for x in (250, 620, 990, 1360)))
	out["produce"] = (S, S, backdrop(S, S, "#dfe9c4", "#eff4de") + at(g("".join(at(veg(k, 1.25), x, y, r) for k, x, y, r in (("leek", -110, -160, -14), ("carrot", 110, -190, 16), ("corn", 20, -190, -2), ("tomato", -60, -140, 0), ("aubergine", 60, -140, 8))) + bask()), 550, 760, 0, 1.35))
	out["fruit"] = (S, S, backdrop(S, S, "#fbdcb0", "#fdebd2") + at(g(crate(560, 200, fill=("apple", "orange", "apple", "orange", "apple"))), 550, 760, 0, 1.15))
	out["pantry"] = (S, S, backdrop(S, S, "#ead9bd", "#f5ebd9") + at(g(bottle(120, 290, "#d9b04a", "#ffffff", gr)), 370, 800) + at(g(rect(-80, -230, 160, 230, "#f4ead6", 10) + rect(-80, -160, 160, 90, "#e98433") + path("M-80 -230L-60 -262L60 -262L80 -230Z", "#e6d8bd")), 560, 800) + at(g(rect(-62, -150, 124, 150, "#c8362f", 10) + rect(-62, -150, 124, 16, "#c4cacf", 6) + rect(-62, -16, 124, 16, "#c4cacf", 6) + rect(-62, -104, 124, 56, "#ffffff") + circle(0, -76, 18, "#c8362f")), 750, 800))
	out["household"] = (S, S, backdrop(S, S, "#cfe3ea", "#e6f1f4") + at(g(spray("#6f9fc4")), 340, 800, 0, 1.3) + at(g(bottle(120, 260, gr, "#ffffff", "#ffffff", "pump")), 560, 800) + at(towel(220, ["#ffffff", "#9fc3a0", "#ffffff"]), 790, 800))
	out["bread"] = (S, S, backdrop(S, S, "#f2dcb8", "#faeeda") + at(g(rect(-46, -300, 92, 560, "#c98243", 46) + "".join(path(f"M-28 {-210+i*92}Q6 {-234+i*92} 32 {-258+i*92}", stroke="#f3d9a8", width=18) for i in range(6))), 400, 560, -12) + at(g(ellipse(0, 0, 190, 150, "#b26b31") + ellipse(-10, -16, 160, 118, "#c98243") + "".join(path(f"M{x} -70L{x+44} 50", stroke="#f3d9a8", width=17) for x in (-80, -20, 40))), 690, 620))
	return out


def circuit():
	b, l = "#364cc1", "#dfe4fb"
	tile = lambda bg, d_, body: (S, S, backdrop(S, S, bg, d_) + body)  # noqa: E731
	scr = rect(0, 0, 600, 372, "#1f2a6b") + circle(460, 110, 120, "#4a62dd") + circle(150, 320, 150, "#f2a65a", 'opacity=".9"') + rect(40, 60, 220, 26, "#ffffff", 6) + rect(40, 104, 150, 14, "#aab6f0", 5)
	phones = path("M-130 20Q-140 -170 0 -176Q140 -170 130 20", stroke="#2b3047", width=26) + "".join(rect(x - 36, -30, 72, 130, b, 30) + rect(x - 24 + (10 if x < 0 else -10), -18, 48, 106, "#2b3047", 22) for x in (-130, 130))
	spk = rect(-120, -300, 240, 300, "#2b3047", 26) + circle(0, -110, 76, "#3d4463") + circle(0, -110, 46, b) + circle(0, -232, 34, "#3d4463") + circle(0, -232, 16, "#aab6f0")
	router = rect(-170, -60, 340, 60, "#ffffff", 22) + "".join(rect(x, -190, 14, 140, "#2b3047", 7) for x in (-140, 126)) + "".join(circle(-60 + i * 36, -30, 7, c) for i, c in enumerate(("#57b894", "#57b894", b, "#c9cfe6"))) + "".join(path(f"M{-r} {-150-r*.2}Q0 {-150-r*1.1} {r} {-150-r*.2}", stroke=b, width=10) for r in (34, 70, 106))
	watch = rect(-44, -260, 88, 520, "#2b3047", 26) + rect(-82, -100, 164, 200, "#1b2036", 44) + rect(-66, -84, 132, 168, b, 32) + line(0, 0, 0, -50, "#ffffff", 9) + line(0, 0, 36, 20, "#ffffff", 9)
	cam = rect(-90, -200, 180, 200, "#ffffff", 50) + circle(0, -124, 48, "#1b2036") + circle(0, -124, 24, b) + circle(-9, -134, 7, "#ffffff") + rect(-50, 0, 100, 16, "#c9cfe6", 8)
	out = {}
	out["counter"] = (1500, 1000, rect(0, 0, 1500, 1000, "#dfe4fb") + circle(1200, 200, 260, "#cdd5f8") + circle(260, 700, 300, "#cdd5f8") + rect(0, 760, 1500, 240, "#b9c4f2") + at(g(laptop(1.05, scr), SH), 590, 790) + at(g(phone(0.72, rect(0, 0, 220, 440, b) + circle(160, 110, 80, "#5a70e0") + rect(22, 320, 120, 18, "#ffffff", 5) + rect(22, 350, 80, 11, "#aab6f0", 5))), 1090, 830) + at(g(spk), 1300, 840, 0, 0.95) + at(g(phones), 250, 800, 0, 0.9))
	out["laptop"] = tile("#dfe4fb", "#eef1fd", at(g(laptop(1.05, scr), SH), 550, 750))
	out["headphones"] = tile("#fbe2c6", "#fdf0e1", at(g(phones), 550, 600, 0, 2.1))
	out["speaker"] = tile("#d9efe6", "#ebf7f2", at(g(spk), 550, 840, 0, 1.75))
	out["router"] = tile("#e3e1f6", "#f1f0fb", at(g(router), 550, 720, 0, 1.75))
	out["watch"] = tile("#fbdcdc", "#fdeeee", at(g(watch), 550, 550, 12, 1.35))
	out["home-camera"] = tile("#dfe8ef", "#f0f5f8", at(g(cam), 550, 790, 0, 2))
	return out


def fieldnote():
	gr, l, so = "#55703c", "#c9d6a8", "#8a6642"
	field = lambda w=W, h=H: sky(w, h, "#d3e4e0", "#f6f0d6", (w * 0.8, h * 0.2, 60, "#fff0c0"), [(0.5, "#b9c99a", 2), (0.58, "#9fb57e", 5)], so, 0.62)  # noqa: E731
	rows_ = lambda w, h: "".join(poly([(w / 2 + (i - 3.5) * 60, h * 0.62), (w / 2 + (i - 3.5) * 60 + 22, h * 0.62), (w / 2 + (i - 3.5) * 330 + 130, h), (w / 2 + (i - 3.5) * 330 - 20, h)], "#6f5033") for i in range(8)) + "".join(at(leaf(60, c, "#ffffff44") + at(leaf(50, c, "#ffffff44"), 0, 0, 42) + at(leaf(50, c, "#ffffff44"), 0, 0, -42), w / 2 + (i - 3) * (60 + 270 * t * t) - 20 * t, h * (0.64 + 0.36 * t), 0, 0.3 + 1.1 * t) for t in (0.12, 0.3, 0.52, 0.78) for i, c in enumerate([gr, "#6f8f4f", gr, "#7fa05c", gr, "#6f8f4f", gr]))  # noqa: E731
	barn = rect(-190, -190, 380, 190, "#a8482f") + poly([(-214, -186), (-130, -286), (130, -286), (214, -186)], "#5a3a2a") + rect(-60, -130, 120, 130, "#fdf6e6") + path("M-60 -130L60 0M60 -130L-60 0", stroke="#a8482f", width=8) + rect(-26, -250, 52, 44, "#fdf6e6")
	out = {}
	out["field"] = (1300, 1100, field(1300, 1100) + at(barn, 330, 690, 0, 0.85) + at(tree(0.9, "#7fa05c", gr), 620, 690) + at(tree(0.7, "#7fa05c", gr), 1130, 690) + rows_(1300, 1100))
	out["farm-box"] = (W, H, wood(W, H, "#d9bd90", so, 0.35) + at(g(crate(620, 240, fill=("leek", "carrot", "cabbage", "tomato", "corn"))), 600, 760, 0, 1.15))
	out["vegetables"] = (W, H, backdrop(W, H, "#d5dfb8", "#e9efd6") + "".join(at(g(veg(k, 1.7)), x, y, r) for k, x, y, r in (("cabbage", 360, 560, 0), ("carrot", 560, 640, -18), ("leek", 720, 660, 14), ("aubergine", 870, 580, 20), ("pepper", 620, 420, 0))))
	out["fruit"] = (W, H, backdrop(W, H, "#f6d9a8", "#fbeacd") + at(g(crate(480, 190, fill=("apple", "apple", "apple", "apple"))), 540, 740, 0, 1.2) + at(g(veg("apple", 1.4)), 950, 740))
	out["barn"] = (W, H, field() + at(barn, 600, 640, 0, 1.25) + at(tree(1.1, "#7fa05c", gr), 180, 620) + at(tree(0.9, "#7fa05c", gr), 1010, 620) + "".join(line(x, 600, x, 680, "#d9c39a", 11) for x in range(20, 1200, 90)) + line(0, 620, 1200, 620, "#d9c39a", 9) + line(0, 652, 1200, 652, "#d9c39a", 9) + "".join(at(ellipse(0, -44, 46, 34, "#fdf9ee") + circle(38, -74, 17, "#fdf9ee") + poly([(54, -76), (70, -70), (54, -66)], "#e2a53a") + path("M34 -90Q38 -102 44 -90", "#c8362f") + line(-8, -12, -8, 0, "#e2a53a", 5) + line(8, -12, 8, 0, "#e2a53a", 5) + circle(42, -77, 2.6, "#222"), x, y, 0, s) for x, y, s in ((380, 800, 1.1), (520, 840, 1.3), (810, 810, 1))))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (thread, aurelia, basket, circuit, fieldnote)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
