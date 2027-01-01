"""Pictures for Careline, Remedy, Pawcare, Freshspace and Fixpoint. Usage: python3 scripts/template_pictures/batch_7.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def cross(s, c):
	return rect(-s * 0.17, -s / 2, s * 0.34, s, c, s * 0.05) + rect(-s / 2, -s * 0.17, s, s * 0.34, c, s * 0.05)


def steth(c, metal="#c4cacf"):
	return path("M-90 -220Q-110 -60 0 -40Q110 -60 90 -220", stroke=metal, width=13) + "".join(rect(x - 11, -240, 22, 34, c, 9) for x in (-90, 90)) + path("M0 -40Q0 120 120 120Q230 120 220 10", stroke=c, width=17) + circle(220, -20, 44, metal) + circle(220, -20, 28, c)


def careline():
	b, l, mint = "#2256a0", "#dfeaf8", "#7cc4b4"
	out = {}
	out["reception"] = (W, 1000, room(W, 1000, "#e6f0fb", "#d5dfe9", 0.76, "#ffffff") + at(window(260, 330, ("#cfe6f2", "#a8d0b4")), 190, 300) + at(g(circle(0, 0, 92, "#ffffff")) + cross(96, b), 640, 230) + "".join(at(pendant(90, "#ffffff", 46), x, 0) for x in (440, 840)) + at(g(rect(-340, -230, 680, 230, "#ffffff", 26) + rect(-340, -110, 680, 22, mint) + rect(-370, -258, 740, 36, b, 18), SH), 640, 850) + at(monitor(0.34, rect(0, 0, 600, 372, l)), 760, 596) + at(vase("#ffffff", ["#f3c9b4", "#ffffff", mint]), 430, 594, 0, 0.7) + at(armchair(mint, "#62ad9d"), 130, 880, 0, 0.9) + at(plant(b, "#4f8f7c", mint, 1.1), 1100, 790))
	out["consulting-room"] = (W, H, room(W, H, "#eef5fc", "#cfdbe6", 0.76) + at(window(300, 320, ("#cfe6f2", "#a8d0b4")), 250, 270) + at(g(rect(-270, -150, 540, 44, "#ffffff", 16) + rect(-270, -112, 540, 26, mint, 8) + rect(-250, -210, 130, 64, "#ffffff", 22) + "".join(rect(x, -88, 18, 88, "#9fb0be") for x in (-240, 222))), 800, 800) + at(rect(-120, -160, 240, 320, "#ffffff", 6, SS) + "".join(rect(-10 * (6 - i) / 1.6, -130 + i * 46, 20 * (6 - i) / 1.6, 20 - i * 2, b, 2) for i in range(6)), 720, 280) + at(line(0, 0, 0, -430, "#9fb0be", 9) + ellipse(0, 0, 60, 9, "#9fb0be") + path("M0 -430Q10 -500 90 -470", stroke="#9fb0be", width=9) + path("M60 -490L150 -450L120 -400L50 -440Z", b), 1080, 820) + at(table(250, "#ffffff", "#9fb0be", 140, 18) + at(laptop(0.28, rect(0, 0, 600, 372, l)), 0, -142), 250, 820))
	out["general"] = (W, H, backdrop(W, H, l, "#f1f7fd") + at(g(steth(b), SS), 560, 470, -8, 1.25) + at(g(sheet(260, 340, b, 7, True, 3)), 930, 560, 8))
	out["specialist"] = (W, H, backdrop(W, H, "#f6dfd4", "#fbeee7") + at(g(path("M0 190C-240 30 -230 -170 -100 -180C-40 -184 0 -130 0 -104C0 -130 40 -184 100 -180C230 -170 240 30 0 190Z", "#e07a6b")), 600, 460) + path("M210 470L440 470L490 380L560 590L630 340L690 500L730 470L990 470", stroke="#ffffff", width=17) + path("M210 470L440 470L490 380L560 590L630 340L690 500L730 470L990 470", stroke=b, width=7))
	out["diagnostics"] = (W, H, room(W, H, "#dbe7f4", "#c6d4e2", 0.78) + at(g(rect(-250, -470, 500, 470, "#ffffff", 120) + circle(0, -240, 150, "#c6d4e2") + circle(0, -240, 122, "#8fa9c2") + rect(-250, -40, 500, 40, mint, 12), SH), 700, 800) + at(g(rect(-520, -250, 620, 34, "#ffffff", 16) + rect(-500, -276, 560, 30, b, 14) + rect(-420, -216, 60, 216, "#9fb0be")), 640, 800) + "".join(circle(700 + i * 34, 350, 8, c) for i, c in enumerate((mint, mint, "#f2b84b"))))
	return out


def remedy():
	g1, l, o = "#176c55", "#dff0e6", "#f2a65a"
	cols = [g1, "#57a98b", o, "#8fc7e0", "#e98a7a"]
	out = {}
	out["shelves"] = (1400, 1000, room(1400, 1000, "#e8f5ec", "#cfe3d3", 0.84, "#ffffff") + at(g(shelves(560, 620, 4, "#ffffff", [s_bottle(cols), s_box(cols), s_box(cols, 100)], 4)), 90, 170) + at(g(shelves(560, 620, 4, "#ffffff", [s_bottle(cols), s_box(cols), s_box(cols, 100)], 9)), 750, 170) + at(g(circle(0, 0, 70, "#ffffff")) + cross(76, g1), 700, 100) + at(g(rect(-430, -170, 860, 170, "#ffffff", 20) + rect(-450, -196, 900, 34, g1, 17)), 700, 960) + at(vase("#dff0e6", ["#ffffff", o]), 420, 764, 0, 0.6) + at(rect(-46, -72, 92, 72, "#2b3a35", 8) + rect(-36, -62, 72, 36, l, 3), 920, 764))
	out["essentials"] = (W, H, backdrop(W, H, l, "#f2faf5") + at(g(bottle(130, 270, o, "#ffffff", "#ffffff")), 420, 690) + at(g(rect(-120, -190, 240, 190, "#ffffff", 8) + rect(-120, -190, 240, 54, g1, 8) + cross(0, g1)), 640, 690) + at(cross(70, "#57a98b"), 640, 590) + "".join(at(g(rect(-40, -19, 80, 38, "#ffffff", 19) + path("M0 -19L21 -19A19 19 0 0 1 21 19L0 19Z", c)), x, y, r) for x, y, r, c in ((830, 620, 24, g1), (900, 680, -30, o), (800, 700, 6, "#8fc7e0"))))
	out["prescription"] = (W, H, backdrop(W, H, "#f7e5d2", "#fcf3e8") + at(g(sheet(430, 560, g1, 7, True, 5)), 520, 460, -5) + at(cross(70, g1), 640, 255, -5) + path("M390 690Q450 620 500 690T600 680", stroke="#31507c", width=7) + at(g(pencil(260, g1)), 860, 560, 26) + at(g(bottle(90, 170, o, "#ffffff", "#ffffff")), 920, 800))
	out["personal-care"] = (W, H, rect(0, 0, W, H, "#dcecf3") + rect(0, 620, W, 280, "#c4dfea") + at(g(bottle(120, 290, "#57a98b", "#ffffff", "#ffffff", "pump")), 380, 760) + at(g(bottle(100, 220, "#ffffff", l, g1)), 540, 770) + at(g(rect(-110, -62, 220, 62, "#fbeede", 26) + rect(-76, -46, 152, 9, "#e4cba9", 4)), 740, 775) + at(towel(230, ["#ffffff", "#8fc7e0", "#ffffff"]), 950, 780) + at(leaf(120, "#57a98b"), 250, 300, 30) + at(leaf(90, g1), 262, 306, -24))
	return out


def pawcare():
	br, cr, gr = "#825035", "#fbe7cc", "#7fa58c"
	paw = lambda c, s=1: at(ellipse(0, 26, 46, 38, c) + "".join(ellipse(x, y, 17, 23, c) for x, y in ((-54, -18), (-21, -48), (21, -48), (54, -18))), 0, 0, 0, s)  # noqa: E731
	out = {}
	out["friends"] = (1200, 1100, room(1200, 1100, cr, "#e0bd94", 0.76, "#ffffff") + circle(600, 560, 400, "#ffffff", 'opacity=".55"') + at(rug(840, gr, "#ffffff"), 600, 960) + at(g(dog(), SS), 430, 960, 0, 1.75) + at(g(cat(), SS), 800, 970, 0, 1.45) + "".join(at(paw("#f2d0a4"), x, y, r) for x, y, r in ((130, 190, -18), (270, 120, 10), (1040, 180, 20), (930, 90, -8))))
	out["exam-room"] = (W, H, room(W, H, "#e3efe6", "#d9c3a5", 0.78) + at(window(280, 300, ("#cfe6f2", "#a8d0b4")), 220, 260) + at(shelves(330, 250, 2, "#ffffff", [s_bottle([br, gr, "#e9a86a"], h=80), s_box([gr, br, "#e9a86a"], 74)], 6), 790, 110) + at(g(rect(-290, -250, 580, 34, "#c4cacf", 10) + rect(-34, -216, 68, 190, "#9fabb3") + rect(-130, -28, 260, 28, "#9fabb3", 10)), 580, 830) + at(dog("#e9c79a", "#c99a68"), 580, 582, 0, 1.1))
	out["routine"] = (W, H, backdrop(W, H, "#d5e5d8", "#eaf2eb") + at(g(steth(br), SS), 470, 440, -12, 1.1) + at(paw(br, 2.2), 850, 470, 14))
	out["prevention"] = (W, H, backdrop(W, H, "#f7d9b5", "#fcecd6") + at(g(shield(1.5, gr, "#6b947a", "none")), 540, 460) + at(paw("#ffffff", 1.5), 540, 430) + at(g(bottle(90, 190, br, "#ffffff", "#e9a86a")), 900, 720))
	bowl = lambda c, f: ellipse(0, -66, 104, 26, f) + path("M-112 -66Q-104 0 -74 0L74 0Q104 0 112 -66Q60 -38 0 -38Q-60 -38 -112 -66Z", c)  # noqa: E731
	out["at-home"] = (W, H, room(W, H, "#fbe7cc", "#d8b189", 0.74) + at(ellipse(0, 0, 320, 64, br) + ellipse(0, -18, 270, 46, "#f6e1c5"), 470, 770) + at(g(cat("#d99a5b", "#b9783f")), 470, 766, 0, 1.3) + at(g(bowl(gr, "#8b5228")), 940, 800) + at(g(bowl("#e9a86a", "#bcd9e4")), 1090, 850, 0, 0.8) + at(picture(200, 150, br, "#ffffff", "#e9a86a", gr), 840, 250) + at(plant("#ffffff", "#5f8f70", "#8fb59a", 1), 120, 700))
	return out


def freshspace():
	t, l, y = "#086c76", "#d3eef0", "#f6d36b"
	out = {}
	out["living-room"] = (W, 1000, room(W, 1000, "#e3f5f5", "#e6cfae", 0.76, "#ffffff") + at(window(330, 430, ("#cdeaf4", "#a5d6b4")), 250, 350) + poly([(90, 760), (410, 760), (660, 1000), (200, 1000)], "#ffffff", 'opacity=".3"') + at(rug(760, "#ffffff", "#7cc9cf"), 720, 900) + at(g(sofa(600, "#7cc9cf", "#5fb3ba", "#8a6a4a", (y, "#ffffff"))), 760, 860) + at(picture(230, 170, "#ffffff", "#f3fbfb", y, t), 760, 300) + at(plant("#ffffff", "#3f8f78", "#74bd9e", 1.15), 110, 800) + "".join(at(path("M0 -26Q4 -4 26 0Q4 4 0 26Q-4 4 -26 0Q-4 -4 0 -26Z", "#ffffff"), x, yy, 0, s) for x, yy, s in ((480, 300, 1.2), (1000, 420, 1), (560, 610, 0.9), (1080, 690, 1.1))))
	kit = at(g(bucket(t, "#04525a")), 0, 0) + at(g(spray("#7cc9cf", "#ffffff")), 170, 0) + at(g(spray(y, t)), 280, 0, 0, 0.86)
	out["home"] = (W, H, backdrop(W, H, l, "#eefafa") + at(kit, 480, 690, 0, 1.45) + at(g(rect(-60, -40, 120, 50, y, 14) + rect(-60, -52, 120, 22, "#5fb36f", 9)), 300, 740, -8))
	out["deep"] = (W, H, room(W, H, "#ffffff", "#cfe3e5", 0.8, "#b9dfe2") + "".join(rect(x, yy, 92, 92, "#e6f6f7" if (x + yy) // 98 % 2 else "#d3eef0", 4) for x in range(0, 1200, 98) for yy in range(0, 700, 98)) + at(g(rect(-330, -230, 660, 210, "#ffffff", 90) + rect(-360, -250, 720, 34, "#ffffff", 17) + "".join(rect(x, -24, 40, 24, "#c9a04e", 8) for x in (-230, 190))), 560, 810) + "".join(circle(x, yy, r, "#ffffff", 'stroke="#b9dfe2" stroke-width="3"') for x, yy, r in ((330, 560, 34), (390, 545, 46), (460, 556, 36), (530, 548, 42), (600, 560, 30))) + at(tap("#c9a04e", "#a9823a"), 760, 560, 0, 0.7) + at(towel(150, [t, "#ffffff"], 2), 1040, 800) + at(spray(y, t), 1040, 708, 0, 0.7))
	out["moving"] = (W, H, room(W, H, "#e3f5f5", "#e0c49d", 0.76) + at(window(280, 340, ("#cdeaf4", "#a5d6b4")), 920, 290) + at(g(parcel(260, 200)), 330, 800) + at(g(parcel(200, 150)), 350, 600) + at(g(parcel(190, 160)), 560, 810) + at(line(0, 0, 90, -520, "#c99d6d", 15) + path("M-70 30Q-60 -40 0 -34Q60 -40 74 30Z", y) + rect(-60, 22, 128, 18, t, 5), 800, 790))
	out["window"] = (W, H, rect(0, 0, W, H, "#bfe5ea") + at(window(760, 620, ("#d8f1f7", "#a5d6b4"), "#ffffff", False, 2), 600, 440) + path("M260 250Q480 330 560 240T860 300", stroke="#ffffff", width=90, extra='opacity=".4"') + at(g(rect(-150, -22, 300, 34, "#2c4a4f", 8) + rect(-150, 8, 300, 12, "#7cc9cf") + rect(-15, -170, 30, 150, t, 8)), 820, 430, 58))
	return out


def fixpoint():
	o, n, cr = "#c9501f", "#2c3b47", "#fbe5d3"
	out = {}
	peg = lambda: "".join(circle(x, y, 4, "#00000022") for x in range(40, 1400, 50) for y in range(40, 560, 50))  # noqa: E731
	out["bench"] = (1400, 1000, rect(0, 0, 1400, 1000, "#efcfb4") + peg() + at(g(wrench("#8f979e", 340)), 260, 500) + at(g(hammer("#8a5a36", "#5b6168", 290)), 450, 500) + "".join(at(g(screwdriver(c)), x, 500) for x, c in ((610, o), (700, n), (790, "#e2a53a"))) + at(g(circle(0, 0, 88, "none", f'stroke="{o}" stroke-width="26"') + circle(0, 0, 56, "none", 'stroke="#e07a4a" stroke-width="16"')), 980, 330) + at(g(bulb(1.05)), 1210, 420, 180) + rect(0, 640, 1400, 360, "#a8713f") + rect(0, 640, 1400, 26, "#c98f58") + at(g(rect(-230, -170, 460, 170, o, 16) + rect(-230, -100, 460, 22, "#a53f16") + rect(-34, -118, 68, 46, "#f2c04f", 6) + path("M-90 -168L-90 -214Q-90 -230 -74 -230L74 -230Q90 -230 90 -214L90 -168", stroke=n, width=20)), 420, 900) + at(tap(), 820, 890, 0, 0.9) + at(g(path("M-130 0L0 0L0 -110L120 -110", stroke="#b9683a", width=36) + "".join(rect(x, y, w, h, "#d98a55", 4) for x, y, w, h in ((-146, -26, 26, 52), (-28, -26, 56, 52), (-26, -136, 52, 52), (110, -136, 26, 52)))), 1130, 890))
	out["plumbing"] = (W, H, rect(0, 0, W, H, "#d3e3ea") + "".join(rect(x, y, 112, 72, "#dfecf1" if (x // 118 + y // 78) % 2 else "#e9f2f5", 4) for x in range(0, 1200, 118) for y in range(0, 560, 78)) + at(g(rect(-360, 0, 720, 44, "#ffffff", 16) + path("M-300 44Q-290 200 -150 210L150 210Q290 200 300 44Z", "#f4f8fa")), 600, 520) + at(g(tap()), 560, 520, 0, 1.25) + at(drop(0.55, "#3f86b5"), 716, 430) + path("M600 730L600 790Q600 830 660 830L720 830Q760 830 760 790L760 760L900 760", stroke="#8f979e", width=36))
	sock = rect(-100, -100, 200, 200, "#ffffff", 24, SS) + circle(0, 0, 70, "#eef1f3") + circle(-26, 0, 11, n) + circle(26, 0, 11, n)
	out["electrical"] = (W, H, rect(0, 0, W, H, "#f4d7bd") + at(pendant(40, "#00000000", 1, False), 0, 0) + line(600, 0, 600, 150, n, 7) + at(rect(-34, 0, 68, 56, n, 8) + at(bulb(1.5), 0, 44, 180), 600, 150) + at(sock, 250, 620) + at(rect(-70, -100, 140, 200, "#ffffff", 20, SS) + rect(-36, -60, 72, 120, "#eef1f3", 10) + rect(-36, -60, 72, 60, "#ffffff", 10, 'stroke="#dfe3e6" stroke-width="3"'), 950, 620) + at(g(rect(-60, -40, 100, 80, n, 18) + "".join(rect(40, y, 50, 13, "#c4cacf", 4) for y in (-26, 13)) + path("M-60 0Q-160 0 -170 90T-260 190", stroke=n, width=15)), 560, 740))
	out["maintenance"] = (W, H, backdrop(W, H, "#f2c04f", "#f8dc98") + at(g(house(430, 230, "#fff7ef", o, n)), 600, 620, 0, 1) + at(g(wrench("#5b6168", 320)), 880, 750, 34) + at(g(gear(64, n, "#f8dc98")), 300, 330) + at(g(gear(42, o, "#f8dc98", 10)), 392, 410))
	out["van"] = (W, H, sky(W, H, "#f6dcc4", "#fdf1e4", (950, 190, 56, "#fff0cf"), [(0.72, "#dcc0a0", 2)], "#a99a8c", 0.82) + at(house(330, 200, "#fff7ef", n, o), 260, 740) + at(house(300, 180, "#f4d7bd", o, n, kind="flat"), 960, 740) + at(g(van(o, "#a53f16", "#ffffff")), 600, 850, 0, 1.15))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (careline, remedy, pawcare, freshspace, fixpoint)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
