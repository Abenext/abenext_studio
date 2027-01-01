"""Pictures for Weft, Grain, Imprint, Torque and Daylight. Usage: python3 scripts/template_pictures/batch_6.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def roll(r, l, c, d, core="#e9dcc8"):
	"""A roll of fabric lying on its side."""
	return rect(0, -2 * r, l, 2 * r, c) + rect(0, -2 * r, l, r * 0.5, "#ffffff", 0, 'opacity=".16"') + rect(0, -r * 0.5, l, r * 0.5, "#000", 0, 'opacity=".12"') + ellipse(l, -r, r * 0.42, r, d) + ellipse(0, -r, r * 0.42, r, c) + "".join(ellipse(0, -r, r * 0.42 * k, r * k, "none", f'stroke="{d}" stroke-width="3"') for k in (0.8, 0.6, 0.42)) + ellipse(0, -r, r * 0.12, r * 0.28, core)


def swatch(w, h, c, d, kind="plain"):
	"""Fabric with pinked edges."""
	n = int(w / 16)
	top = "".join(f"L{-w/2+(i+.5)*w/n:.0f} {-h/2-8}L{-w/2+(i+1)*w/n:.0f} {-h/2}" for i in range(n))
	bot = "".join(f"L{w/2-(i+.5)*w/n:.0f} {h/2+8}L{w/2-(i+1)*w/n:.0f} {h/2}" for i in range(n))
	out = path(f"M{-w/2} {-h/2}{top}L{w/2} {h/2}{bot}Z", c)
	if kind == "stripe":
		out += "".join(rect(-w / 2 + 14 + i * 34, -h / 2, 13, h, d) for i in range(int((w - 14) / 34)))
	elif kind == "check":
		out += "".join(rect(-w / 2 + 12 + i * 46, -h / 2, 20, h, d, 0, 'opacity=".55"') for i in range(int((w - 12) / 46))) + "".join(rect(-w / 2, -h / 2 + 12 + i * 46, w, 20, d, 0, 'opacity=".55"') for i in range(int((h - 12) / 46)))
	elif kind == "dot":
		out += "".join(circle(-w / 2 + 24 + i * 38 + (j % 2) * 19, -h / 2 + 24 + j * 30, 6, d) for i in range(int((w - 30) / 38)) for j in range(int((h - 20) / 30)))
	elif kind == "weave":
		out += "".join(line(-w / 2, -h / 2 + j * 11, w / 2, -h / 2 + j * 11, d, 3) for j in range(1, int(h / 11))) + "".join(line(-w / 2 + i * 11, -h / 2, -w / 2 + i * 11, h / 2, c, 3) for i in range(1, int(w / 11)))
	return out


def spool(c, d):
	return rect(-30, -120, 60, 100, c, 4) + "".join(line(-30, -112 + i * 12, 30, -106 + i * 12, d, 3) for i in range(8)) + rect(-40, -136, 80, 18, "#c99d6d", 6) + rect(-40, -20, 80, 20, "#c99d6d", 6)


def sewing(c, d, acc):
	return rect(-260, -34, 520, 34, d, 8) + rect(150, -230, 84, 210, c, 16) + rect(-210, -270, 444, 90, c, 34) + rect(-214, -250, 76, 130, c, 16) + rect(-184, -124, 10, 70, "#c4cacf") + rect(-200, -60, 42, 10, "#c4cacf", 3) + circle(262, -210, 42, d) + circle(262, -210, 15, acc) + at(spool(acc, "#ffffff55"), 90, -262, 0, 0.55) + path("M90 -330Q-60 -350 -178 -262L-178 -124", stroke=acc, width=3) + rect(-120, -236, 180, 12, acc, 5)


def weft():
	b, d, cr, sg, ru = "#795348", "#5a3b32", "#f5eee7", "#8a9a7f", "#c27a58"
	out = {}
	out["rolls"] = (1300, 1000, room(1300, 1000, "#e6d6c6", "#b9977b", 0.84, cr) + "".join(rect(x, 90, 20, 760, d) for x in (60, 1220)) + "".join(rect(60, y, 1180, 16, d) for y in (326, 582, 838)) + "".join(at(g(roll(r, 250, c, k)), x, y) for y, row in ((326, ((b, d), (sg, "#6c7c62"), (ru, "#9c5b3d"), ("#e3c9a4", "#c5a87f"))), (582, (("#e3c9a4", "#c5a87f"), (ru, "#9c5b3d"), ("#5f7480", "#465862"), (b, d))), (838, ((sg, "#6c7c62"), ("#efe2d0", "#d3c0a5"), (b, d), (ru, "#9c5b3d")))) for (x, r), (c, k) in zip(((130, 74), (400, 80), (680, 70), (940, 78)), row)))
	out["swatches"] = (W, H, wood(W, H, "#d6bfa5", "#6b4630", 0.25) + "".join(at(g(swatch(240, 300, c, k, t)), x, y, r) for x, y, r, c, k, t in ((220, 260, -8, b, "#8e675b", "weave"), (480, 230, 4, cr, ru, "stripe"), (750, 270, -3, sg, "#6c7c62", "check"), (1000, 240, 7, ru, cr, "dot"), (330, 620, 5, "#5f7480", "#7b909c", "weave"), (620, 640, -6, "#e3c9a4", b, "check"), (900, 630, 3, cr, sg, "dot"))) + at(g(scissors("#d9dde1", d)), 1090, 640, -28))
	out["sewing"] = (W, H, room(W, H, "#eadccd", "#a98467", 0.72, cr) + at(window(300, 340, ("#e9efe6", "#b9c7a8"), cr), 250, 260) + rect(0, 648, W, 30, d) + at(g(sewing(cr, d, ru), SH), 650, 648, 0, 1.15) + "".join(at(spool(c, "#ffffff55"), x, 648, 0, 0.8) for x, c in ((120, b), (200, sg), (280, ru))) + at(swatch(300, 130, sg, "#6c7c62", "check"), 330, 740, -3) + at(roll(50, 220, b, d), 900, 800))
	out["garments"] = (W, H, room(W, H, "#e6d6c6", "#c5a88c", 0.82, cr) + rect(140, 190, 920, 14, d, 6) + line(170, 200, 150, 740, d, 14) + line(1030, 200, 1050, 740, d, 14) + "".join(at(hanger(at(g(f), 0, 262, 0, 1), d), x, 240) for x, f in ((290, tshirt(b)), (600, tshirt(cr, "#cdbba6")), (910, tshirt(sg)))) + "".join(at(parcel(190, 110), x, 820) for x in (330, 540)) + at(parcel(150, 90), 800, 820))
	return out


def grain():
	gr, oak, wal = "#5e6640", "#c99a63", "#8a5a38"
	bg = lambda c="#ece4cc", f="#d6c49f": rect(0, 0, W, H, c) + rect(0, 690, W, 210, f) + ellipse(600, 800, 420, 36, "#000", 'opacity=".10"')  # noqa: E731
	lounge = line(-120, -150, -170, 60, oak, 20) + line(120, -150, 170, 60, oak, 20) + path("M-130 -160L-96 -470L96 -470L130 -160Z", gr) + "".join(line(x * 0.8, -462, x, -170, "#4c5333", 4) for x in (-60, 0, 60)) + rect(-150, -190, 300, 62, "#717a4d", 24) + line(-176, -270, 176, -270, "none", 0) + rect(-196, -290, 60, 20, oak, 10) + rect(136, -290, 60, 20, oak, 10) + line(-166, -270, -150, -60, oak, 15) + line(166, -270, 150, -60, oak, 15)
	out = {}
	out["chair"] = (1200, 1200, rect(0, 0, 1200, 1200, "#ece4cc") + rect(0, 900, 1200, 300, "#d6c49f") + circle(600, 560, 400, "#f8f4e7") + ellipse(600, 1060, 320, 32, "#000", 'opacity=".14"') + at(g(lounge, SS), 600, 1000, 0, 1.55) + at(plant("#a8684a", "#5f7548", "#8a9c68", 1.1), 1050, 960))
	out["table"] = (W, H, bg() + at(g(table(820, oak, wal, 300, 34), SS), 600, 800) + at(vase(gr, ["#e9c9a0", "#fff8e6"]), 560, 500, 0, 0.9) + at(cup("#f8f4e7", gr), 800, 500, 0, 0.8) + at(book(150, 24, "#a8684a", "#fff", False), 380, 488))
	out["cabinet"] = (W, H, bg("#dfe0c9", "#c9b793") + at(g(rect(-400, -330, 800, 290, oak, 8) + rect(-400, -330, 800, 290, "#3a2415", 8, 'filter="url(#wood)" opacity=".25"') + "".join(rect(x, -310, 240, 250, wal, 4, 'opacity=".28"') + circle(x + 206, -186, 9, gr) for x in (-385, -120, 145)) + "".join(line(x, -40, x * 1.03, 0, wal, 18) for x in (-340, 340)), SS), 600, 800) + at(plant("#f8f4e7", "#5f7548", "#8a9c68", 0.7), 330, 410) + at(picture(170, 210, wal, "#f8f4e7", "#d9a05f", gr), 700, 300) + at(candle("#f8f4e7", 70), 880, 470))
	out["stool"] = (W, H, bg("#f0e6cf") + "".join(at(g(ellipse(0, -270, 130, 26, wal) + ellipse(0, -280, 130, 26, c) + line(-80, -262, -130, 0, wal, 18) + line(80, -262, 130, 0, wal, 18) + line(0, -256, 0, 14, wal, 18) + line(-100, -110, 100, -110, wal, 11), SS), x, y) for x, y, c in ((360, 780, oak), (640, 800, gr), (920, 780, oak))))
	plane = rect(-170, -60, 340, 60, oak, 10) + path("M-60 -60L-20 -140L30 -140L20 -60Z", "#5b6168") + path("M70 -60Q90 -150 130 -130Q150 -110 130 -60Z", wal) + circle(-120, -76, 24, wal)
	out["workshop"] = (W, H, room(W, H, "#e6dcc0", "#a98a62", 0.8, "#f8f4e7") + at(window(330, 300, ("#e4ecd8", "#a9b987"), "#f8f4e7"), 900, 220) + at(rect(-230, -130, 460, 250, "#cdb78d", 6, SS) + "".join(at(f, x, 100) for x, f in ((-160, hammer(wal, "#5b6168", 170)), (-50, screwdriver(gr, 180)), (40, screwdriver("#a8684a", 160)), (150, wrench("#8a9299", 190)))), 340, 230) + rect(60, 560, 1080, 46, oak, 4, SS) + rect(110, 606, 40, 210, wal) + rect(1050, 606, 40, 210, wal) + rect(150, 700, 900, 20, wal) + at(rect(-360, -30, 560, 30, "#d9b27c", 2), 600, 560) + at(plane, 620, 530) + "".join(path(f"M{x} 556Q{x+10} 530 {x+28} 540Q{x+40} 556 {x+22} 556", stroke="#e9cfa0", width=6) for x in (860, 900, 380)))
	return out


def imprint():
	r, k, cr = "#a22c47", "#2b2024", "#fff5e8"
	box = lambda w, h, dd, c, c2, c3: poly([(0, 0), (w, 0), (w, -h), (0, -h)], c) + poly([(w, 0), (w + dd, -dd * 0.5), (w + dd, -dd * 0.5 - h), (w, -h)], c2) + poly([(0, -h), (w, -h), (w + dd, -h - dd * 0.5), (dd, -h - dd * 0.5)], c3)  # noqa: E731
	out = {}
	out["samples"] = (W, H, rect(0, 0, W, H, "#f6d6c4") + rect(0, 640, W, 260, "#eec3ac") + at(g(box(300, 330, 120, r, "#7f2037", "#bb4a63") + circle(150, -165, 70, cr) + at(leaf(90, r), 150, -128), SH), 210, 800) + at(g(box(220, 180, 90, "#f2b84b", "#c98f2a", "#f7cf82") + rect(0, -100, 220, 30, cr), SH), 620, 820) + at(g(box(150, 260, 70, "#3f6f7a", "#2d525b", "#5f8f9a") + circle(75, -130, 34, "none", f'stroke="{cr}" stroke-width="9"'), SH), 920, 800))
	flyer = lambda c, body, w=230, h=320: rect(-w / 2, -h / 2, w, h, c, 3) + body  # noqa: E731
	out["print"] = (W, H, rect(0, 0, W, H, "#e9c7b5") + at(g(flyer(cr, circle(0, -50, 78, r) + rect(-80, 60, 160, 15, k, 3) + rect(-80, 88, 100, 9, "#a8969a", 3))), 330, 430, -9) + at(g(flyer("#3f6f7a", path("M-115 90Q-40 0 30 70T115 40L115 160L-115 160Z", "#f2b84b") + circle(40, -70, 40, cr))), 600, 400, 4) + at(g(flyer(r, "".join(rect(-80, -120 + i * 42, [160, 120, 140][i % 3], 20, cr, 3) for i in range(6)))), 870, 440, 11) + "".join(at(g(rect(-88, -52, 176, 104, c, 4) + rect(-62, -18, 80, 11, d_, 3) + rect(-62, 2, 54, 8, d_, 3)), x, y, a) for x, y, a, c, d_ in ((360, 740, 6, cr, r), (560, 760, -8, r, cr), (770, 745, 4, "#f2b84b", k))))
	out["packaging"] = (W, H, backdrop(W, H, "#f2b84b", "#f7cf82") + at(g(box(380, 240, 160, "#c89a68", "#a67a4a", "#ddb78a") + rect(0, -150, 380, 60, r) + rect(150, -240, 80, 240, "#e9cfa6", 0, 'opacity=".55"'), SH), 330, 700) + at(g(box(150, 120, 60, cr, "#e0cdb6", "#ffffff") + circle(75, -60, 26, r)), 800, 780))
	lab = lambda c, t, x, y, a, s2=1: at(g(circle(0, 0, 105, c) + circle(0, 0, 88, "none", f'stroke="{t}" stroke-width="4" stroke-dasharray="9 8"') + at(leaf(74, t), 0, 36)), x, y, a, s2)  # noqa: E731
	out["labels"] = (W, H, backdrop(W, H, "#d3e0dd", "#e6eeec") + at(g(ellipse(0, 0, 60, 150, "#e9dccb") + rect(0, -150, 330, 300, cr) + ellipse(330, 0, 60, 150, "#f3e8d8") + ellipse(330, 0, 24, 60, "#b99a7a") + "".join(rect(30 + i * 92, -60, 70, 120, r, 35) for i in range(3)), SH), 280, 430) + lab(r, cr, 850, 330, -8) + lab("#f2b84b", k, 980, 560, 9, 0.85) + lab("#3f6f7a", cr, 760, 640, 4, 0.9))
	rolls = "".join(circle(x, 0, 62, "#8f979e") + circle(x, 0, 44, c) + circle(x, 0, 12, k) for x, c in ((-300, "#4fb3d1"), (-130, "#d9447a"), (40, "#f2c93f"), (210, "#333")))
	out["press"] = (W, H, room(W, H, "#f0dccb", "#b9a294", 0.78, cr) + at(g(rect(-470, -330, 900, 330, "#5f6f78", 12) + rect(-470, -330, 900, 26, r) + rect(-430, -270, 820, 170, "#3b474e", 8) + at(rolls, 20, -185) + rect(-430, -70, 820, 20, "#8f979e") + rect(430, -130, 170, 20, "#8f979e") + rect(450, -152, 130, 22, cr, 2) + rect(450, -168, 130, 16, "#ffffff", 2) + rect(-560, -210, 90, 210, "#46535b", 6) + rect(-548, -240, 66, 30, cr, 2)), SH), 590, 790))
	return out


def torque():
	b, st, ac = "#344b60", "#dfe5ea", "#e0943a"
	hall = lambda w=W, h=H: room(w, h, "#dde4e9", "#a9b4bd", 0.8, "#f2f4f6") + "".join(path(f"M{x} 0L{x+w*.17:.0f} {h*.16:.0f}L{x+w*.34:.0f} 0", stroke="#c3cdd5", width=12) for x in range(0, w, int(w * 0.34))) + "".join(poly([(x, h * 0.9), (x + 44, h * 0.9), (x + 20, h * 0.925), (x - 24, h * 0.925)], "#f2c04f") for x in range(0, w, 88))  # noqa: E731
	arm = rect(-90, -40, 180, 40, b, 8) + rect(-60, -110, 120, 76, ac, 14) + line(0, -110, -90, -330, ac, 60) + circle(-90, -330, 46, b) + line(-90, -330, 160, -430, ac, 46) + circle(160, -430, 36, b) + line(160, -430, 230, -310, ac, 30) + path("M200 -300L196 -250M262 -300L266 -250", stroke=b, width=15)
	conv = rect(-300, -130, 600, 34, "#4a565f", 17) + "".join(circle(x, -113, 11, "#c4cacf") for x in range(-276, 300, 46)) + "".join(rect(x, -96, 20, 96, b) for x in (-240, 220))
	out = {}
	out["line"] = (1500, 1050, hall(1500, 1050) + at(g(machine(560, st, b, ac)), 420, 900) + at(g(arm), 880, 900) + at(g(conv), 1170, 900) + "".join(at(rect(-44, -60, 88, 60, "#8a98a3", 4) + circle(0, -30, 15, "#5f6d78"), x, 770) for x in (1030, 1180, 1330)))
	out["mill"] = (W, H, hall() + at(g(machine(760, st, b, ac), SH), 600, 790, 0, 1.2))
	out["robot"] = (W, H, hall() + at(g(arm, SH), 480, 790, 0, 1.45) + at(g(conv), 890, 790, 0, 0.8) + at(rect(-46, -66, 92, 66, "#8a98a3", 4), 850, 686))
	pump = circle(0, -150, 120, b) + circle(0, -150, 84, "#46627c") + circle(0, -150, 32, st) + "".join(circle(x, y - 150, 9, st) for x, y, _ in ring(8, 102)) + rect(-46, -330, 92, 90, b) + rect(-70, -350, 140, 30, ac, 4) + rect(110, -190, 200, 96, "#5f7d97", 12) + "".join(rect(130 + i * 26, -190, 11, 96, "#4b667e") for i in range(7)) + rect(310, -164, 40, 44, st, 4) + rect(-120, -30, 460, 30, "#4a565f", 4)
	out["pump"] = (W, H, backdrop(W, H, "#cfd8df", "#e3e9ee") + at(g(pump, SH), 490, 720, 0, 1.35))
	out["components"] = (W, H, rect(0, 0, W, H, "#2c3f51") + "".join(line(x, 0, x, H, "#34495d", 1.5) for x in range(0, W, 50)) + "".join(line(0, y, W, y, "#34495d", 1.5) for y in range(0, H, 50)) + at(g(gear(140, "#aab6c0", "#2c3f51", 14)), 330, 340) + at(g(gear(88, ac, "#2c3f51", 10)), 548, 250, 12) + at(g(circle(0, 0, 130, "#c4cdd4") + circle(0, 0, 96, "#2c3f51") + "".join(circle(x, y, 20, "#e3e9ee") for x, y, _ in ring(10, 113)) + circle(0, 0, 78, "#8a98a3") + circle(0, 0, 50, "#2c3f51")), 860, 360) + at(g(rect(-210, -26, 420, 52, "#aab6c0", 8) + rect(-280, -16, 80, 32, "#8a98a3", 4) + rect(200, -16, 80, 32, "#8a98a3", 4)), 470, 660, -8) + "".join(at(g(poly([(x_, y_) for x_, y_, _ in ring(6, 46)], c) + circle(0, 0, 21, "#2c3f51")), x, y) for x, y, c in ((880, 640, ac), (1010, 700, "#aab6c0"), (980, 590, "#8a98a3"))))
	return out


def daylight():
	gr, y = "#236b43", "#f6c453"
	sk = lambda w=W, h=H, g_="#8fbf7f": sky(w, h, "#bfe0ee", "#f2f8e6", (w * 0.79, h * 0.2, h * 0.085, "#ffe9a3"), [(0.68, "#b5d6a3", 1), (0.76, "#9cc68a", 4)], g_, 0.82)  # noqa: E731
	def home(s=1):
		return at(rect(-300, -270, 600, 270, "#fdf9ee") + rect(110, -270, 190, 270, "#000", 0, 'opacity=".05"') + poly([(-350, -262), (-210, -450), (350, -450), (350, -262)], "#4b5560") + at(solar(400, 150, 5, 2), -140, -430, 0, 1) + rect(-60, -170, 90, 170, gr, 5) + "".join(rect(x, -190, 120, 100, "#bfe0ee", 4, 'stroke="#ffffff" stroke-width="8"') for x in (-240, 90)), 0, 0, 0, s)
	out = {}
	out["roof"] = (1200, 1100, sk(1200, 1100) + at(tree(1.5), 120, 920) + at(g(home(1.35), SH), 610, 910) + at(bush(200, "#5d9a63", "#3f7a4d"), 1060, 920) + at(van("#ffffff", gr, y), 260, 1060, 0, 0.62))
	out["home"] = (W, H, sk() + at(g(home(1.15), SH), 560, 750) + at(tree(1.1), 1070, 750) + at(rect(-34, -120, 68, 120, "#ffffff", 10) + rect(-20, -100, 40, 30, gr, 5) + path("M34 -60Q80 -60 74 0", stroke="#4b5560", width=8), 1000, 760))
	out["business"] = (W, H, sk(g_="#b5bdb0") + at(g(rect(-460, -260, 920, 260, "#eef1ea") + rect(-460, -284, 920, 30, "#4b5560") + windows(-440, -240, 600, 120, 7, 1, "#9cc4cf") + rect(220, -190, 190, 190, gr, 4) + "".join(rect(220, -170 + i * 30, 190, 4, "#00000022") for i in range(6)), SH), 600, 750) + "".join(at(solar(200, 76, 4, 2), 180 + i * 226, 398) for i in range(4)))
	out["field"] = (W, H, sk() + "".join(at(solar(300 + k * 30, 100 + k * 16, 6, 2), x + k * 14, 500 + k * 132) for k in range(3) for x in (90, 480, 870)) + "")
	out["assessment"] = (W, H, rect(0, 0, W, H, "#dcebd2") + at(g(rect(-330, -240, 660, 480, "#ffffff", 4), SH) + poly([(-230, 60), (-100, -130), (230, -130), (230, 60)], "#dfe5ea") + at(solar(230, 110, 4, 2), -50, -100) + rect(-180, 60, 410, 120, "none", 0, f'stroke="{gr}" stroke-width="6"') + path("M-230 60L-100 -130L230 -130L230 60Z", stroke=gr, width=6) + path("M-260 -60Q-200 -230 60 -215", stroke=y, width=6, extra='stroke-dasharray="14 12"'), 500, 440, -4) + circle(330, 250, 44, y) + at(g(rect(-90, -150, 180, 300, "#2b3a33", 16) + rect(-72, -128, 144, 74, "#cfe8c4", 6) + "".join(circle(-46 + (i % 3) * 46, -16 + (i // 3) * 46, 15, y if i == 4 else "#5f7a6c") for i in range(9))), 970, 480, 8) + at(g(pencil(250, gr)), 840, 800, 68))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (weft, grain, imprint, torque, daylight)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
