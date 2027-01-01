"""Pictures for Still, Veloura, Clip, Cedar and Skillpath. Usage: python3 scripts/template_pictures/batch_3.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def still():
	gr, lt, cl = "#536c49", "#8fa77f", "#d9a77f"
	out = {}
	mat = lambda c, d: rect(-330, -26, 600, 26, c, 13) + circle(290, -40, 40, c) + circle(290, -40, 27, d) + circle(290, -40, 14, c)  # noqa: E731
	out["studio"] = (1600, 900, room(1600, 900, "#ebe8d3", "#cba67c", 0.76, "#f6f5e9") + "".join(at(window(230, 430, ("#eef3e4", "#b9cba6"), "#f6f5e9", True, 2), x, 330) for x in (330, 800, 1270)) + "".join(poly([(x - 110, 690), (x + 110, 690), (x + 260, 900), (x - 20, 900)], "#fff6dc", 'opacity=".3"') for x in (330, 800, 1270)) + at(g(mat(gr, lt)), 800, 830) + at(rect(-50, -56, 100, 56, cl, 8) + rect(-50, -56, 100, 12, "#c48f66", 6), 1230, 810) + at(plant("#c9835a", "#4f7045", "#7f9d6e", 1.25), 110, 720) + at(plant("#f6f5e9", "#4f7045", "#7f9d6e", 0.95), 1500, 740) + at(candle("#f6f5e9", 60), 420, 830) + at(candle("#d9a77f", 40), 490, 836))
	out["mats"] = (W, H, wood(W, H, "#d6b48c", o=0.3) + "".join(at(g(rect(-95, -330, 190, 660, c, 14) + "".join(rect(-80, -310 + k * 62, 160, 3, "#ffffff", 0, 'opacity=".18"') for k in range(11))), x, 450, r) for x, r, c in ((210, -3, gr), (470, 2, lt), (730, -1, cl), (990, 3, "#73885f"))) + at(leaf(110, "#4f7045"), 1120, 840, 30))
	stone = lambda y, rx, ry, c: ellipse(0, y, rx, ry, c) + ellipse(-rx * 0.3, y - ry * 0.35, rx * 0.35, ry * 0.25, "#ffffff", 'opacity=".25"')  # noqa: E731
	out["stones"] = (W, H, rect(0, 0, W, H, "#dfe4cf") + "".join(ellipse(600, 740, 480 - i * 70, 120 - i * 18, "none", 'stroke="#c3ccb0" stroke-width="6"') for i in range(6)) + at(g(stone(-40, 190, 62, "#8d9384") + stone(-138, 146, 50, "#b5b8a8") + stone(-218, 108, 40, "#737a6a") + stone(-282, 74, 30, "#c9c8b8")), 600, 760) + "".join(at(leaf(150, "#4f7045" if i % 2 else "#7f9d6e"), 960, 760, a) for i, a in enumerate((-50, -20, 15, 44))))
	out["tea"] = (W, H, rect(0, 0, W, H, "#cdb38f") + rect(0, 0, W, H, "#5a3517", 0, 'filter="url(#wood)" opacity=".3"') + at(g(circle(0, 0, 330, "#a9794f") + circle(0, 0, 304, "#b98a5e")), 560, 460) + at(g(circle(0, 0, 130, "#f6f5e9") + circle(0, 0, 104, "#b7a24f") + path("M-40 -20Q0 -50 44 -14", stroke="#ffffff", width=7, extra='opacity=".5"')), 490, 420) + at(g(circle(0, 0, 92, gr) + circle(0, 0, 70, "#3f5437") + "".join(at(leaf(40, c), x, y, a) for x, y, a, c in ((-20, 10, 20, "#8fb06f"), (20, 14, -50, "#a8c488"), (0, -10, 90, "#7f9d6e")))), 720, 560) + at(openbook(330, 230, "#b5ae98"), 980, 240, 14) + "".join(at(leaf(90, "#4f7045"), 1020 + i * 24, 760, a) for i, a in enumerate((-40, 0, 40))))
	return out


def veloura():
	p, d, s2 = "#8b465e", "#6b3247", "#e9b9b3"
	out = {}
	out["salon"] = (1200, 1300, room(1200, 1300, "#f3d9d3", "#e0b9a6", 0.8, "#fff3f1") + at(rect(-170, -260, 340, 520, "#fff7f4", 170, SS) + rect(-148, -238, 296, 476, "#dfeaea", 148) + path("M-90 120L60 -190M-30 170L110 -110", stroke="#ffffff", width=18, extra='opacity=".7"'), 600, 440) + at(table(620, "#fff7f4", "#d9a99a", 250, 26) + at(bottle(56, 120, p, "#fff3f1", "#d9b36c", "pump"), -190, -250) + at(bottle(50, 90, s2, "#ffffff", "#d9b36c"), -110, -250) + at(vase("#fff7f4", [s2, "#ffffff", p]), 190, -250, 0, 0.9) + at(candle("#fff7f4", 50), 60, -250), 600, 1120) + at(armchair(p, d, "#d9b36c"), 600, 1190, 0, 1.15) + at(pendant(170, "#d9b36c", 60), 220, 0) + at(pendant(170, "#d9b36c", 60), 980, 0) + at(plant("#fff7f4", "#5f7d63", "#8aa588", 1.2), 110, 1020))
	out["hair"] = (W, H, backdrop(W, H, "#f0cfc9", "#f8e6e1") + at(g(scissors("#d9dde1", p)), 420, 560, -24, 1.25) + at(g(comb(d, 330)), 700, 320, -10, 1.15) + at(g(brush("#d9b36c", d, "#fff3f1", 340, 74)), 840, 720, 18) + at(g(bottle(84, 190, s2, "#fff7f4", "#d9b36c")), 590, 800, -6))
	jar = lambda r, c, cream: circle(0, 0, r, c) + circle(0, 0, r * 0.82, cream) + path(f"M{-r*.45} {r*.1}Q0 {-r*.5} {r*.45} {-r*.05}Q{r*.1} {r*.2} {-r*.1} {r*.45}", stroke="#ffffff", width=r * 0.14)  # noqa: E731
	out["skin"] = (W, H, rect(0, 0, W, H, "#f8e6e1") + rect(0, 560, W, 340, "#eecbc3") + at(g(bottle(130, 330, p, "#fff3f1", "#d9b36c", "pump")), 330, 720) + at(g(bottle(110, 250, "#fff7f4", s2, "#d9b36c")), 510, 740) + at(g(bottle(90, 190, s2, "#fff7f4", d)), 650, 750) + at(g(jar(120, p, "#fbe9e4")), 900, 680) + "".join(at(leaf(130, c), 1060, 420, a) for a, c in ((-40, "#5f7d63"), (0, "#8aa588"), (38, "#5f7d63"))))
	out["towels"] = (W, H, room(W, H, "#eecbc3", "#c99d8a", 0.7, "#fff3f1") + at(g(rect(-430, -70, 860, 70, "#fff7f4", 20) + rect(-400, 0, 22, 130, "#a8765f") + rect(378, 0, 22, 130, "#a8765f")), 600, 720) + at(towel(260, ["#ffffff", s2, p, "#ffffff"], 4), 380, 650) + at(candle("#fff7f4", 110), 640, 650) + at(candle(p, 70), 720, 650) + at(vase("#d9b36c", [s2, "#ffffff"]), 880, 650, 0, 1.1) + at(picture(260, 190, "#d9b36c", "#fff3f1", s2, p), 600, 230))
	return out


def clip():
	o, k = "#e8ad66", "#2b2622"
	wall = lambda w, h: rect(0, 0, w, h, "#2f2924") + "".join(rect(x, y, 112, 46, c, 2) for y in range(0, int(h * 0.55), 52) for x, c in ((x + (y // 52 % 2) * 58 - 60, "#372f29" if (x // 118 + y) % 3 else "#3f362f") for x in range(0, w + 120, 118))) + rect(0, h * 0.55, w, h * 0.25, "#4a3728") + rect(0, h * 0.8, w, h * 0.2, "#1b1714") + "".join(poly([(x, h * 0.8), (x + 90, h * 0.8), (x + 60, h), (x - 60, h)], "#28221e") for x in range(0, w, 180))  # noqa: E731
	pole = rect(-34, -250, 68, 250, "#fff7ea", 8) + '<clipPath id="pole"><rect x="-34" y="-250" width="68" height="250" rx="8"/></clipPath>' + group("".join(path(f"M-50 {y}L50 {y-60}", stroke=c, width=18) for y, c in zip(range(-260, 80, 36), ["#b8402f", "#3a5a7c"] * 6)), 'clip-path="url(#pole)"') + rect(-42, -276, 84, 30, o, 8) + rect(-42, -6, 84, 30, o, 8) + circle(0, -290, 26, o)
	bchair = rect(-26, -130, 52, 110, "#b9bfc4") + ellipse(0, -14, 120, 18, "#b9bfc4") + rect(-130, -230, 260, 76, "#8a3a2c", 20) + rect(-112, -500, 224, 290, "#8a3a2c", 30) + "".join(line(x, -480, x, -240, "#6f2c21", 5) for x in (-56, 0, 56)) + rect(-64, -580, 128, 74, "#8a3a2c", 20) + rect(-170, -320, 50, 110, "#b9bfc4", 14) + rect(120, -320, 50, 110, "#b9bfc4", 14) + rect(-176, -336, 62, 26, k, 12) + rect(114, -336, 62, 26, k, 12) + rect(-90, -96, 180, 22, "#b9bfc4", 8)
	out = {}
	out["chair"] = (1300, 1200, wall(1300, 1200) + at(rect(-200, -250, 400, 500, o, 12, SS) + rect(-180, -230, 360, 460, "#56646b", 4) + path("M-120 160L60 -200M-50 200L130 -130", stroke="#ffffff", width=20, extra='opacity=".14"'), 650, 330) + "".join(circle(x, y, 17, "#fff0c4") + glow(x, y, 46, "#ffdd94", 0.5) for x in (420, 880) for y in (130, 260, 390, 520)) + at(g(bchair, SH), 650, 1120) + at(pole, 190, 640) + at(rect(-170, 0, 340, 22, "#8a6a4a", 4) + at(bottle(48, 110, "#3a5a7c", "#fff7ea"), -100, 0) + at(bottle(44, 90, "#8a3a2c", "#fff7ea"), -30, 0) + at(brush("#fff7ea", "#b9a48c", o, 120, 46), 50, 0) + at(cup(k, o), 120, 0, 0, 0.7), 1090, 600))
	out["haircut"] = (W, H, wood(W, H, "#5a4332", "#140d08", 0.6) + at(g(scissors("#d9dde1", k)), 430, 560, -32, 1.35) + at(g(comb("#1b1714", 360)), 760, 330, 12, 1.1) + at(g(rect(-52, -250, 104, 300, "#23201e", 30) + rect(-46, -290, 92, 46, "#c4cacf", 6) + "".join(rect(-42 + i * 12, -306, 6, 18, "#c4cacf") for i in range(8)) + rect(-14, -170, 28, 60, o, 10)), 900, 720, 16))
	razor = at(rect(-22, -240, 44, 250, "#d9dde1", 5) + rect(-22, -240, 12, 250, "#ffffff", 4), 0, 0, -38) + rect(-18, -10, 36, 250, "#5a3222", 16) + circle(0, 6, 8, o)
	out["beard"] = (W, H, wood(W, H, "#6b4f39", "#1c120b", 0.5) + at(g(razor), 360, 440, 14, 1.15) + at(g(brush("#fff7ea", "#c9b59c", o, 330, 110)), 640, 700, -6) + at(g(circle(0, 0, 130, "#fff7ea") + circle(0, 0, 104, "#ffffff") + path("M-60 10C-40 -60 40 -60 50 0S-20 70 -30 20", stroke="#e8e2d6", width=18)), 920, 360) + at(g(bottle(84, 170, "#8a5a2c", "#fff7ea", k)), 930, 790))
	out["styling"] = (W, H, wall(W, H) + at(rect(-430, 0, 860, 28, "#8a6a4a", 4), 600, 620) + "".join(at(f, x, 620) for x, f in ((270, bottle(80, 200, "#3a5a7c", "#fff7ea")), (390, bottle(70, 150, "#8a3a2c", "#fff7ea", k)), (540, rect(-62, -62, 124, 62, k, 8) + rect(-66, -84, 132, 26, o, 8) + rect(-40, -44, 80, 26, "#fff7ea", 3)), (700, rect(-54, -50, 108, 50, "#8a5a2c", 8) + rect(-58, -72, 116, 26, "#fff7ea", 8)), (850, bottle(66, 180, "#55604a", "#fff7ea", o, "pump")))) + at(pendant(160, o, 70), 380, 0) + at(pendant(160, o, 70), 820, 0))
	return out


def cedar():
	b, y, rd = "#275a85", "#f2b84b", "#e0725a"
	books = [s_book([b, y, rd, "#6fa58a", "#8fb8d9"], 90)]
	out = {}
	desk = rect(-110, -130, 220, 20, "#d9a869", 6) + line(-90, -110, -96, 0, "#8b98a5", 9) + line(90, -110, 96, 0, "#8b98a5", 9) + at(rect(-50, -62, 100, 14, rd, 6) + rect(-50, -140, 14, 84, rd, 5) + line(-40, -48, -46, 30, "#8b98a5", 8) + line(40, -48, 46, 30, "#8b98a5", 8), 0, 40)
	out["classroom"] = (W, H, room(W, H, "#dcebf7", "#e2c49a", 0.72, "#ffffff") + at(rect(-290, -150, 580, 300, "#2f6b5a", 8, 'stroke="#d9a869" stroke-width="16"') + path("M-230 -60Q-180 -110 -130 -60T-30 -60M40 60L110 -60L180 60Z", stroke="#ffffff", width=6, extra='opacity=".85"') + circle(-180, 50, 34, "none", 'stroke="#ffe08a" stroke-width="6"'), 640, 240) + at(shelves(230, 330, 3, "#d9a869", books, 3), 40, 318) + at(window(160, 300, ("#cfe6f2", "#9cc8a0")), 1070, 260) + "".join(at(g(desk), x, 800) for x in (360, 660, 960)) + at(openbook(90, 50), 660, 664) + at(globe(46, "#7ab8dc", "#6fa58a"), 360, 670))
	out["early-years"] = (W, H, room(W, H, "#fdeccb", "#e9c792", 0.74, "#ffffff") + at(rug(820, "#8fb8d9", b), 600, 800) + at(g(blocks([rd, b, y, "#6fa58a"]), SS), 480, 800, 0, 1.15) + at(ellipse(0, 0, 90, 84, "#b9783f") + circle(-62, -72, 30, "#b9783f") + circle(62, -72, 30, "#b9783f") + ellipse(0, 22, 42, 32, "#f6e4cb") + ellipse(0, 10, 13, 10, "#2b211b") + circle(-32, -14, 8, "#2b211b") + circle(32, -14, 8, "#2b211b") + ellipse(0, 130, 76, 78, "#b9783f") + ellipse(0, 138, 44, 50, "#f6e4cb"), 820, 590) + "".join(poly([(x, 0), (x + 90, 0), (x + 45, 80)], c) for x, c in zip(range(20, 1160, 95), [rd, y, b, "#6fa58a"] * 4)) + at(shelves(240, 250, 2, "#ffffff", books, 9), 60, 400))
	out["primary"] = (W, H, backdrop(W, H, "#cfe0ee", "#e9f2f9") + at(g(openbook(560, 380, "#a9b8c4", "#8fc3a8")), 600, 480, -4) + at(g(pencil(260, y)), 980, 540, 28) + at(g(pencil(220, rd)), 1060, 560, 40) + at(g(rect(-36, -36, 72, 72, "#ffffff", 8) + rect(-36, -36, 72, 30, rd, 8)), 210, 700, 14) + at(veg("apple", 1.3), 220, 320))
	out["activities"] = (W, H, sky(W, H, "#bfe0f0", "#eaf6ea", (180, 180, 58, "#fff1c0"), [(0.66, "#9cc8a0", 3)], "#7fb37a", 0.76) + at(tree(1.2), 1040, 720) + at(tree(0.8, "#5d9a63"), 110, 710) + at(line(-170, 0, -120, -330, rd, 15) + line(-70, 0, -120, -330, rd, 15) + line(170, 0, 120, -330, rd, 15) + line(70, 0, 120, -330, rd, 15) + line(-130, -326, 130, -326, rd, 15) + line(-50, -326, -70, -110, "#8b98a5", 5) + line(10, -326, -10, -110, "#8b98a5", 5) + rect(-84, -112, 90, 15, y, 5), 480, 760) + at(circle(0, -48, 48, "#ffffff") + poly([(x, y_ - 48) for x, y_, _ in ring(5, 20, -90)], "#23272b") + "".join(line(a * .42, c * .42 - 48, a, c - 48, "#23272b", 4) for a, c, _ in ring(5, 46, -90)), 780, 840))
	return out


def skillpath():
	p, l, g2 = "#6242a5", "#e4dafb", "#f2a65a"
	vid = lambda: rect(0, 0, 600, 372, "#ffffff") + rect(24, 24, 380, 220, p, 10) + circle(214, 134, 40, "#ffffff") + poly([(202, 112), (202, 156), (238, 134)], p) + rect(24, 262, 380, 9, l, 4) + rect(24, 262, 170, 9, g2, 4) + rect(24, 290, 240, 15, "#3b3350", 4) + rect(24, 316, 310, 9, "#b9b0cf", 4) + "".join(rect(428, 24 + i * 62, 148, 50, l if i != 1 else "#cdbdf5", 8) + circle(452, 49 + i * 62, 11, "#57b894" if i < 1 else p) + rect(472, 38 + i * 62, 84, 8, "#5d5476", 3) + rect(472, 53 + i * 62, 54, 6, "#a79dc2", 3) for i in range(5))  # noqa: E731
	out = {}
	out["course"] = (1400, 1050, rect(0, 0, 1400, 1050, "#e9e0fb") + circle(700, 470, 400, "#f6f2ff") + rect(0, 840, 1400, 210, "#d3c3f1") + at(g(laptop(1.3, vid()), SH), 660, 850) + at(cup("#ffffff", g2), 1220, 880, 0, 1.15) + at(plant(g2, "#4f7f6a", "#7ab39a", 0.95), 130, 780) + at(g(rect(-120, -26, 240, 26, g2, 4) + rect(-104, -52, 220, 26, p, 4) + rect(-112, -76, 210, 24, "#57b894", 4)), 1170, 960))
	tile = lambda bg, disc, body: (W, H, backdrop(W, H, bg, disc) + body)  # noqa: E731
	out["foundations"] = tile("#dccff6", "#eee6fc", at(g(blocks([p, g2, "#57b894", "#8f74cf", "#f2cf8a", "#7c5cc4"])), 600, 640, 0, 1.55))
	out["practice"] = tile("#fbe2c6", "#fdf0e1", at(g(sheet(420, 540, p, 7, True, 5)), 540, 450, -5) + "".join(at(circle(0, 0, 20, "#57b894") + path("M-9 0L-2 8L11 -8", stroke="#fff", width=5), 420 + 4 * i, 330 + i * 78) for i in range(4)) + at(g(pencil(330, g2)), 880, 560, 26))
	nodes = [(250, 680), (430, 480), (640, 600), (800, 360), (980, 250)]
	out["path"] = tile("#cfe9de", "#e6f4ee", path("M" + "L".join(f"{x} {y}" for x, y in nodes), stroke="#ffffff", width=34) + path("M" + "L".join(f"{x} {y}" for x, y in nodes), stroke=p, width=7, extra='stroke-dasharray="4 20"') + "".join(g(circle(x, y, 46, c) + circle(x, y, 24, "#ffffff")) for (x, y), c in zip(nodes, ["#57b894", "#57b894", g2, p, p])) + at(line(0, 0, 0, -150, "#3b3350", 9) + poly([(0, -150), (104, -118), (0, -86)], g2), 980, 218))
	out["notes"] = tile("#e4dafb", "#f6f2ff", at(g(openbook(640, 430, "#b3a6d1", g2)), 560, 460, -3) + at(g(pencil(280, p)), 1000, 560, 20) + at(g(phone(0.9, rect(0, 0, 220, 440, "#ffffff") + rect(16, 50, 188, 110, p, 10) + "".join(rect(16, 180 + i * 50, 188, 38, l, 8) for i in range(5)))), 1010, 420, 8, 0.8))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (still, veloura, clip, cedar, skillpath)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
