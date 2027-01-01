"""Pictures for Roam, Solara, Motorline, Pitlane and Route. Usage: python3 scripts/template_pictures/batch_5.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def boat(c="#ffffff", s=1, sail=("#f6e3c5", "#e98a5a")):
	return at(path("M-120 0L120 0L84 46L-84 46Z", c) + rect(-4, -190, 8, 190, "#8a6a4a") + poly([(-10, -180), (-10, -20), (-96, -20)], sail[0]) + poly([(10, -160), (10, -20), (74, -20)], sail[1]), 0, 0, 0, s)


def roam():
	teal = "#186e76"
	out = {}
	out["lake-road"] = (1600, 900, sky(1600, 900, "#f6cfa6", "#fbeedd", (1180, 250, 76, "#fff2cf"), ()) + mountains(1600, 900, 560, "#3f7f86", "#86aeb0", seed=6) + rect(0, 555, 1600, 130, "#7fb9bd") + "".join(rect(x, y, w, 5, "#ffffff", 3, 'opacity=".5"') for x, y, w in ((300, 590, 120), (700, 620, 180), (1100, 600, 140))) + rect(0, 680, 1600, 220, "#6f9a72") + path("M640 900Q700 800 860 760T820 690", stroke="#4b5358", width=64) + path("M640 900Q700 800 860 760T820 690", stroke="#f6e9c9", width=5, extra='stroke-dasharray="26 24"') + "".join(at(tree(s, "#2f6b5a", "#245246", "pine"), x, y) for x, y, s in ((140, 800, 1.3), (260, 760, 1), (1240, 780, 1.2), (1380, 830, 1.5), (1500, 770, 1))) + at(van("#e98a5a", "#c96d3f", "#ffffff"), 760, 800, -18, 0.24))
	out["old-town"] = (W, H, sky(W, H, "#f2b48c", "#fbe3cc", (230, 210, 60, "#fff0cf"), (), "#c9a78a", 0.84) + "".join(at(g(block(170, f, 2, c, "#5a7f86", 104, "#fff6e8", "#ffe3a0", i)) + poly([(-98, -f * 104 - 42), (0, -f * 104 - 120), (98, -f * 104 - 42)], "#b5573a"), x, 756) for i, (x, f, c) in enumerate(((120, 3, "#e9a25f"), (300, 4, "#f0d3a0"), (480, 3, "#d97f5f"), (900, 3, "#f0d3a0"), (1080, 4, "#c9685a")))) + at(g(rect(-62, -560, 124, 560, "#f6e3c5") + rect(-76, -570, 152, 22, "#b5573a") + poly([(-70, -570), (0, -690), (70, -570)], "#b5573a") + circle(0, -490, 36, "#ffffff", f'stroke="{teal}" stroke-width="7"') + line(0, -490, 0, -512, teal, 5) + line(0, -490, 15, -482, teal, 5) + path("M-30 0L-30 -90Q0 -140 30 -90L30 0Z", teal)), 690, 756))
	out["coast"] = (W, H, sky(W, H, "#bfe3ea", "#f3f8ee", (930, 190, 62, "#fff3c4"), (), None) + rect(0, 430, W, 250, "#3f9aa3") + "".join(rect(x, y, w, 5, "#ffffff", 3, 'opacity=".45"') for x, y, w in ((120, 480, 130), (520, 520, 160), (860, 470, 120), (300, 580, 200))) + path("M0 660Q300 620 620 670T1200 640L1200 900L0 900Z", "#f2dcae") + at(boat(), 430, 500) + at(boat("#f6e3c5", 0.6, ("#ffffff", "#2f7f86")), 800, 462) + at(tree(1.25, "#4f9a6b", "#357a52", "palm"), 1030, 760) + at(tree(1, "#4f9a6b", "#357a52", "palm"), 1120, 790) + at(line(0, 0, 0, -210, "#8a6a4a", 9) + path("M-150 -170Q-120 -290 0 -296Q120 -290 150 -170Z", "#e98a5a") + path("M-50 -172Q-40 -270 0 -296Q40 -270 50 -172Z", "#ffffff"), 250, 850) + rect(300, 810, 170, 20, teal, 8) + line(460, 810, 510, 750, teal, 15))
	out["forest"] = (W, H, sky(W, H, "#cfe3d9", "#eef5ea", None, [(0.55, "#a9cbb8", 2), (0.68, "#7fae95", 5)], "#4f7f63", 0.8) + "".join(at(tree(s, c, "#245246", "pine"), x, y) for x, y, s, c in ((110, 780, 1.9, "#2f6b5a"), (300, 740, 1.4, "#3b7a66"), (910, 750, 1.6, "#2f6b5a"), (1090, 790, 2.1, "#3b7a66"))) + at(g(poly([(-170, 0), (0, -210), (170, 0)], "#e98a5a") + poly([(0, -210), (170, 0), (60, 0)], "#c96d3f") + poly([(-44, 0), (0, -120), (44, 0)], "#3a2b24")), 590, 800) + glow(400, 810, 70, "#ffb13d", 0.6) + at(path("M0 0C-30 -30 -10 -56 -16 -94C14 -74 30 -40 0 0Z", "#ffb13d"), 400, 812))
	out["map"] = (W, H, wood(W, H, "#caa37a") + at(g(rect(-400, -270, 800, 540, "#f3ead2", 4), SH) + "".join(line(-400 + 200 * i, -270, -400 + 200 * i, 270, "#ddd0ae", 4) for i in (1, 2, 3)) + path("M-360 -120Q-200 -220 -60 -120T240 -150T390 -40L390 -260L-360 -260Z", "#9cc8ba") + path("M-390 240Q-200 120 20 200T390 160L390 262L-390 262Z", "#a9d3dc") + path("M-260 60Q-120 -60 40 40T290 -20", stroke="#e0663f", width=8, extra='stroke-dasharray="20 15"') + "".join(at(path("M0 0C-36 -46 -36 -92 0 -94C36 -92 36 -46 0 0Z", c) + circle(0, -60, 13, "#fff"), x, y) for x, y, c in ((-260, 60, teal), (40, 40, "#e0a526"), (290, -20, "#e0663f"))), 560, 440, -5) + at(g(circle(0, 0, 92, "#d9b36c") + circle(0, 0, 76, "#fffaf0") + poly([(0, -62), (15, 0), (-15, 0)], "#e0663f") + poly([(0, 62), (15, 0), (-15, 0)], teal)), 1020, 690) + at(g(camera()), 250, 850, -8, 0.7))
	return out


def solara():
	gold, sea, cr = "#b48c50", "#4f8f98", "#faf6ec"
	out = {}
	lounger = rect(0, -46, 210, 20, "#ffffff", 8) + line(20, -28, 10, 0, "#8a6a4a", 9) + line(190, -28, 200, 0, "#8a6a4a", 9) + path("M6 -40L-70 -110", stroke="#ffffff", width=20)
	out["terrace"] = (1600, 1000, sky(1600, 1000, "#f4d3ac", "#fbf0de", (1160, 330, 84, "#fff4d8"), ()) + rect(0, 520, 1600, 200, sea) + path("M980 520Q1130 420 1290 480T1600 440L1600 520Z", "#8fa38f") + "".join(rect(x, y, w, 5, "#fff3d8", 3, 'opacity=".55"') for x, y, w in ((1060, 560, 200), (1100, 600, 130), (300, 580, 160), (640, 630, 220))) + rect(0, 700, 1600, 300, "#ecdcc0") + "".join(line(0, 740 + i * 62, 1600, 740 + i * 62, "#dcc8a6", 4) for i in range(5)) + rect(0, 660, 1600, 14, cr) + "".join(rect(x, 660, 10, 60, cr) for x in range(0, 1600, 66)) + "".join(rect(x, 110, 46, 740, cr, 0, SS) for x in (90, 1470)) + rect(60, 80, 1480, 46, cr, 4, SS) + "".join(path(f"M{100+i*175} 126Q{187+i*175} 210 {275+i*175} 126Z", "#ffffff") for i in range(8)) + at(lounger, 420, 920, 0, 1.35) + at(lounger, 900, 920, 0, 1.35) + at(table(120, "#8a6a4a", "#6b4f36", 90, 14) + at(veg("orange"), -18, -88, 0, 0.5) + at(path("M-20 -70L20 -70L14 0L-14 0Z", "#f2b46a"), 28, -90), 800, 930) + at(plant("#c98a5f", "#5f7d5a", "#87a578", 1.3), 210, 850) + at(plant("#c98a5f", "#5f7d5a", "#87a578", 1.1), 1390, 860))
	wall = lambda: room(W, H, "#f1e6d2", "#c9a67c", 0.77, cr)  # noqa: E731
	out["sea-room"] = (W, H, wall() + at(window(360, 420, ("#cfe6ea", sea), cr, False, 2), 960, 310) + path("M760 60Q800 360 750 690M1160 60Q1130 360 1180 690", stroke="#ffffff", width=40, extra='opacity=".8"') + at(g(bed(600, "#4f8f98", "#a9815a")), 400, 820) + at(pendant(150, gold, 54), 80, 0) + at(picture(300, 130, gold, cr, "#f2b46a", sea), 400, 300) + at(vase(gold, ["#ffffff", "#f2d3a8"]), 980, 820, 0, 1.1))
	out["garden-room"] = (W, H, wall() + at(window(300, 470, ("#e4efdc", "#8fae86"), cr, True, 2), 250, 330) + at(g(bed(520, "#87a578", "#8a6a4a")), 760, 820) + at(plant("#c98a5f", "#5f7d5a", "#87a578", 1.15), 440, 740) + at(picture(200, 240, gold, cr, "#f2b46a", "#5f7d5a"), 760, 320) + at(floorlamp("#f8ecd2", 440), 1100, 820))
	out["dinner"] = (W, H, sky(W, H, "#e9a877", "#f8dcb8", (600, 330, 70, "#fff0d0"), ()) + rect(0, 430, W, 170, "#3f7a84") + rect(0, 590, W, 310, "#d9bf98") + "".join(path(f"M0 {70+i*46}Q600 {190+i*46} 1200 {70+i*46}", stroke="#8a6a4a", width=3) for i in range(2)) + "".join(circle(x, 70 + (i % 2) * 46 + (1 - ((x - 600) / 600) ** 2) * 60, 10, "#ffeab8") for i, x in enumerate(range(60, 1180, 80))) + at(chair("#8a6a4a", "#faf6ec"), 340, 850) + at(chair("#8a6a4a", "#faf6ec"), 860, 850) + at(g(table(460, "#ffffff", "#8a6a4a", 200, 26)) + at(candle("#faf6ec", 70), 0, -200) + "".join(ellipse(x, -202, 58, 9, "#f1e6d2") for x in (-140, 140)) + at(vase("#4f8f98", ["#ffffff", "#f2b46a"]), 70, -200, 0, 0.6), 600, 860))
	out["bay"] = (W, H, sky(W, H, "#bfe0e6", "#f6f4e4", (210, 180, 58, "#fff3c8"), [(0.5, "#a9bfa5", 4)]) + rect(0, 440, W, 300, sea) + path("M0 720Q400 660 760 740T1200 700L1200 900L0 900Z", "#f0dcb2") + at(boat("#ffffff", 1.2, (cr, gold)), 760, 560) + at(path("M-190 0Q0 46 190 0Q150 40 0 42Q-150 40 -190 0Z", "#e0a35f") + line(60, -70, -40, 50, "#8a6a4a", 9), 330, 640) + at(tree(1.1, "#5f9a6b", "#427a52", "palm"), 1080, 800))
	return out


def showroom(w, h, floor="#232a32"):
	return rect(0, 0, w, h, "#1f262e") + "".join(rect(60 + i * (w - 120) / 5, 50, (w - 120) / 5 - 16, h * 0.42, "#2b3540", 4) for i in range(5)) + rect(0, h * 0.72, w, h * 0.28, floor) + "".join(rect(w * 0.16 + i * w * 0.25, 0, w * 0.18, 12, "#f4f7fa", 6) + glow(w * 0.25 + i * w * 0.25, 60, 130, "#dfe9f2", 0.22) for i in range(3)) + ellipse(w / 2, h * 0.84, w * 0.42, h * 0.07, "#39434d")


def motorline():
	r = "#e85b48"
	out = {}
	out["showroom"] = (1500, 1000, showroom(1500, 1000) + at(g(car(r, "#b8402f"), SH), 750, 850, 0, 1.75))
	for name, c, d, kind, bg in (("city", "#f2b84b", "#c98f2a", "hatch", None), ("family", "#5f8fb5", "#43708f", "suv", None), ("saloon", "#d9dee3", "#9aa3ab", "sedan", None), ("electric", "#57a892", "#3b7f6d", "hatch", None)):
		out[name] = (W, H, showroom(W, H) + at(g(car(c, d, kind), SH), 600, 765, 0, 1.45) + (at(rect(-34, -250, 68, 250, "#f4f7fa", 12) + rect(-22, -226, 44, 60, "#57a892", 6) + path("M34 -150Q90 -150 84 -70", stroke="#f4f7fa", width=9) + poly([(4, -220), (-12, -192), (0, -192), (-4, -172), (12, -200), (0, -200)], "#fff"), 1060, 780) if name == "electric" else ""))
	out["keys"] = (W, H, rect(0, 0, W, H, "#232a32") + at(g(sheet(480, 600, r, 9, True, 11), SH), 460, 460, -6) + at(g(circle(0, 0, 54, "none", 'stroke="#c9d0d6" stroke-width="14"') + rect(-46, 50, 92, 150, "#14181d", 24) + circle(0, 96, 15, r) + rect(-22, 126, 44, 12, "#5b6670", 5) + rect(-22, 148, 44, 12, "#5b6670", 5) + rect(-13, 196, 26, 110, "#c9d0d6", 4)), 900, 330, 18) + at(g(pencil(240, r)), 800, 800, 62))
	return out


def pitlane():
	o, k, cr = "#c9651f", "#2f2b27", "#f7f3eb"
	def shop(w=W, h=H):
		return rect(0, 0, w, h, "#ead9bf") + rect(0, h * 0.5, w, h * 0.28, "#d9c19c") + rect(0, h * 0.5, w, 12, o) + rect(0, h * 0.78, w, h * 0.22, "#8a8279") + "".join(poly([(x, h * 0.78), (x + 46, h * 0.78), (x + 26, h * 0.81), (x - 20, h * 0.81)], "#f2b84b") for x in range(0, w, 92))
	tools = "".join(at(f, x, 0) for x, f in ((-300, wrench("#9aa3ab", 210)), (-200, wrench("#b9c0c7", 170)), (-90, hammer("#a8713f", "#5b6168", 190)), (30, screwdriver(o, 200)), (120, screwdriver("#3f6f8f", 170)), (230, wrench("#9aa3ab", 190))))
	out = {}
	out["lift"] = (1400, 1100, shop(1400, 1100) + at(rect(-360, -250, 720, 270, "#c9b08a", 6, SS) + tools, 400, 330) + "".join(rect(x, 300, 50, 560, "#3f6f8f", 6) + rect(x - 30, 850, 110, 24, "#31586f", 4) for x in (340, 1010)) + at(g(car("#d9dee3", "#9aa3ab", "suv")), 700, 560, 0, 1.15) + rect(380, 566, 640, 26, "#31586f", 6) + at(rect(-120, -240, 240, 240, o, 10, SS) + "".join(rect(-104, -222 + i * 56, 208, 44, "#a84f14", 4) + rect(-30, -206 + i * 56, 60, 8, cr, 4) for i in range(4)) + "".join(circle(x, 8, 18, k) for x in (-84, 84)), 1210, 960) + at(wheel(74, 0, -74), 170, 980) + at(wheel(74, 0, -74), 170, 850))
	out["maintenance"] = (W, H, shop() + at(g(car("#8fae9a", "#6a8a76", "hatch")), 560, 790, 0, 1.3) + at(g(bottle(110, 210, o, cr, k) + rect(-20, -286, 40, 46, k, 6)), 1040, 820) + at(drop(1.1, "#e0a526"), 1040, 500))
	out["diagnostics"] = (W, H, shop() + at(g(laptop(1.05, rect(0, 0, 600, 372, "#1d2a33") + "".join(rect(24 + i * 190, 24, 172, 90, "#2b3b46", 8) + rect(44 + i * 190, 46, 80, 9, "#8fb3bd", 3) + rect(44 + i * 190, 70, 60, 18, c, 4) for i, c in enumerate(("#57b894", "#f2b84b", "#57b894"))) + path("M24 250L120 250L150 170L190 320L230 230L270 250L380 250L410 190L440 290L470 250L576 250", stroke="#57d0a0", width=7)), SH), 540, 720) + path("M850 740Q980 760 980 620", stroke=k, width=13) + at(g(rect(-60, -50, 120, 100, k, 12) + rect(-40, -30, 80, 40, "#57b894", 4)), 980, 580) + rect(0, 740, W, 20, "#a8713f"))
	out["repairs"] = (W, H, rect(0, 0, W, H, "#ddc7a3") + at(g(gear(150, "#8a9299", "#ddc7a3")), 380, 400) + at(g(gear(96, o, "#ddc7a3", 10)), 612, 300, 14) + at(g(wrench("#5b6168", 560)), 820, 800, 32) + at(g(screwdriver(o, 420)), 560, 850, -62) + at(g(wheel(120, 0, 0)), 1010, 250))
	return out


def route():
	b, k, o = "#245d87", "#1d2f3d", "#e8883a"
	sk = lambda w, h, g_="#9aa5ad": sky(w, h, "#cfe0ec", "#eef4f8", (w * 0.8, h * 0.22, 60, "#ffffff"), (), g_, 0.84)  # noqa: E731
	stack = lambda x, y, n, cols, w=230, h=96: "".join(container(0, 0, 0, "", "") if False else at(container(w, h, c, d), x, y - (i + 1) * (h + 3)) for i, (c, d) in enumerate(cols[:n]))  # noqa: E731
	pal = [(b, "#1b4869"), (o, "#c06a22"), ("#5f9a8f", "#457a70"), ("#c9d3da", "#9fb0ba"), ("#c9503f", "#9c3a2c")]
	gantry = lambda w, h: "".join(rect(x, -h, 26, h, o) for x in (0, w - 26)) + rect(-50, -h - 34, w + 100, 38, o, 4) + "".join(path(f"M{i} {-h-32}L{i+24} {-h}L{i+48} {-h-32}", stroke="#c06a22", width=5) for i in range(-40, w, 48)) + rect(w * 0.45, -h - 52, 70, 30, k, 4) + line(w * 0.45 + 35, -h, w * 0.45 + 35, -h + 120, k, 5)  # noqa: E731
	out = {}
	out["terminal"] = (1400, 1000, sk(1400, 1000) + "".join(stack(40 + i * 236, 840, n, pal[i % 5:] + pal[:i % 5]) for i, n in enumerate((4, 3, 2))) + at(gantry(520, 560), 780, 850) + at(container(230, 96, *pal[4]), 935, 408) + stack(830, 840, 2, pal[1:]) + at(truck("#f4f7f9", b, k), 720, 950, 0, 0.72))
	out["road"] = (W, H, sky(W, H, "#cfe0ec", "#f3f6f4", (230, 190, 56, "#fff6dc"), [(0.66, "#a9c0ae", 2), (0.74, "#8fab93", 6)]) + rect(0, 690, W, 210, "#55606a") + "".join(rect(x, 790, 110, 9, "#f4f7f9") for x in range(20, 1200, 190)) + at(g(truck("#ffffff", b, k)), 600, 776, 0, 1.15))
	out["warehouse"] = (W, H, room(W, H, "#dbe5ec", "#b9c4cc", 0.8, "#f4f7f9") + "".join(rect(x, 110, 16, 610, b) for x in (70, 420, 770, 1120)) + "".join(rect(70, 290 + r * 200, 1066, 15, o) for r in range(3)) + "".join(at(parcel(w, h, c), x, 290 + r * 200) for r in range(3) for x, w, h, c in ((160, 110, 120 - r * 8, "#c89a68"), (290, 130, 96, "#d9b184"), (520, 140, 130, "#c89a68"), (680, 110, 90, "#b98a58"), (860, 120, 110, "#d9b184"), (1010, 140, 84 + r * 12, "#c89a68"))) + at(g(rect(-110, -130, 170, 100, o, 10) + rect(-60, -240, 110, 120, "none", 6, f'stroke="{k}" stroke-width="12"') + rect(66, -300, 16, 290, k) + rect(80, -40, 130, 12, k) + at(parcel(110, 90), 146, -42) + wheel(34, -70, -24) + wheel(34, 30, -24)), 560, 860))
	nodes = [(200, 300), (430, 560), (620, 330), (820, 600), (1010, 280)]
	out["network"] = (W, H, rect(0, 0, W, H, "#e3edf4") + "".join(ellipse(x, y, a, c, "#d0dfe9") for x, y, a, c in ((300, 420, 260, 190), (760, 440, 300, 220), (1080, 300, 150, 120))) + "".join(line(*nodes[i], *nodes[j], b, 7) for i, j in ((0, 1), (1, 2), (2, 3), (3, 4), (2, 4), (0, 2))) + "".join(g(circle(x, y, 44, "#ffffff") + circle(x, y, 27, c)) for (x, y), c in zip(nodes, (b, o, b, b, o))) + at(truck("#ffffff", o, k), 530, 455, -48, 0.17) + at(path("M-90 0L90 0L64 34L-64 34Z", b) + rect(-30, -34, 62, 34, "#fff") + rect(-60, -18, 28, 18, o), 940, 760))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (roam, solara, motorline, pitlane, route)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
