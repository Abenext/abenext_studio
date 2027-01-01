"""Pictures for Haven, Forgeworks, Axis, Stillroom and Rep. Usage: python3 scripts/template_pictures/batch_2.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def haven():
	day = lambda g="#8fae7f": sky(W, H, "#cfe3ea", "#eef3e6", (930, 190, 58, "#fff1c9"), [(0.66, "#b7cdb5", 1), (0.74, "#9dbb98", 4)], g, 0.79)  # noqa: E731
	lawn = lambda: at(bush(210, "#4f7f5b", "#3a6347"), 190, 750) + at(bush(170, "#5d8f67", "#3a6347"), 1040, 752)  # noqa: E731
	path_ = poly([(560, 715), (640, 715), (740, 900), (440, 900)], "#e6dcc8")
	out = {}
	out["garden-house"] = (W, H, day() + path_ + at(tree(1.25), 170, 735) + at(tree(1.05, "#5d8f67"), 1060, 735) + at(g(house(560, 300, "#f5efe2", "#31584e", "#a8633c"), SH), 600, 720) + lawn())
	out["town-house"] = (W, H, day("#c9c3b6") + "".join(at(g(block(230, 4, 2, c, "#c4dce4", 118) + rect(-30, -124, 60, 124, d, 4)), x, 720) for x, c, d in [(250, "#c98a6a", "#31584e"), (500, "#e6d8bd", "#7a3f2e"), (750, "#8fa79c", "#3b3a4a"), (1000, "#d9b18f", "#31584e")]) + rect(0, 718, W, 26, "#b3ac9d") + at(tree(0.8), 120, 740) + at(tree(0.75, "#5d8f67"), 1120, 740))
	out["apartment"] = (W, H, sky(W, H, "#f3d9b8", "#f8ecd8", (880, 250, 70, "#fff3d0"), [(0.72, "#c9b79a", 3)], "#a9b699", 0.82) + at(g(block(360, 7, 4, "#f4f1e8", "#7fa3a6", 78, "#31584e", "#ffe3a0", 5), SH), 560, 750) + "".join(rect(394 + c * 84, 232 + r * 78, 74, 8, "#31584e") for c in range(4) for r in range(7)) + at(block(210, 4, 2, "#31584e", "#a9c9c5", 84, "#f4f1e8", "#ffe3a0", 3), 850, 750) + at(tree(0.9), 260, 760) + at(tree(0.7, "#5d8f67"), 1030, 760))
	out["shop-unit"] = (W, H, day("#cbc5b8") + at(g(rect(-360, -400, 720, 400, "#31584e", 6) + rect(-320, -250, 430, 210, "#d8eaee", 4) + rect(150, -250, 150, 250, "#d8eaee", 4, 'stroke="#f4f1e8" stroke-width="10"') + rect(-320, -350, 620, 56, "#f4f1e8", 4) + "".join(rect(-350 + i * 50, -290, 50, 56, "#e9c48e" if i % 2 else "#ffffff", 0) for i in range(14)), SH), 600, 740) + at(plant("#c9835a", "#3a6347", "#5d8f67", 0.8), 190, 690) + at(plant("#c9835a", "#3a6347", "#5d8f67", 0.8), 1010, 690))
	out["living-room"] = (W, H, room(W, H, "#e8ebe0", "#c9a77f") + at(window(400, 380, ("#d5e8ee", "#8fb598")), 330, 290) + at(rug(820, "#f1eadb", "#31584e"), 620, 800) + at(g(sofa(560, "#31584e", "#274840")), 700, 760) + at(pendant(130, "#d9a05f"), 700, 0) + at(picture(170, 210, "#8a6a4a", "#f5efe2", "#d9a05f", "#31584e"), 930, 300) + at(plant("#d9a05f", "#3a6347", "#5d8f67", 1.15), 180, 660) + at(table(230, "#a9794f", "#7a5436", 90, 16) + at(vase("#ffffff", ["#e9a58c", "#ffffff"]), 0, -90, 0, 0.55), 420, 850))
	out["keys"] = (W, H, wood(W, H, "#d9bd95") + at(g(rect(-330, -240, 660, 480, "#ffffff", 4), SH) + path("M-250 150L-250 -150L30 -150L30 -20L250 -20L250 150ZM-250 20L-60 20M30 -20L30 60M-60 150L-60 90", stroke="#31584e", width=11) + rect(-30, 146, 60, 9, "#ffffff"), 480, 440, -6) + at(g(circle(0, 0, 62, "none", 'stroke="#c9a04e" stroke-width="24"') + rect(-14, 56, 28, 220, "#c9a04e", 6) + rect(10, 210, 46, 22, "#c9a04e", 4) + rect(10, 250, 34, 22, "#c9a04e", 4)), 910, 340, 24) + at(g(house(190, 110, "#a8633c", "#31584e", "#f5efe2")), 980, 760, 8))
	return out


def forgeworks():
	o, d = "#c9571c", "#2b2a28"
	sk = lambda gr="#b9a88c", sun=(250, 220, 64, "#fff0cf"): sky(W, H, "#e8cfae", "#f5e8d4", sun, [(0.74, "#cdb693", 2)], gr, 0.84)  # noqa: E731
	out = {}
	out["site"] = (1400, 1000, sky(1400, 1000, "#e8cfae", "#f5e8d4", (280, 250, 74, "#fff0cf"), [(0.78, "#cdb693", 2)], "#a8957a", 0.86) + at(block(280, 5, 3, "#d9c8ab", "#a9b9bd", 84), 1210, 862) + at(crane(700, o), 420, 862) + at(g(frame(5, 5, "#6b4634")), 800, 862) + "".join(rect(530 + c * 110, 862 - r * 96 + 12, 90, 78, "#e0d3bd", 0, 'opacity=".9"') for c, r in ((0, 1), (1, 1), (2, 1), (0, 2), (1, 2))) + at(parcel(110, 80, "#8a8f93", "#6c7074", False), 210, 900) + at(parcel(110, 80, "#8a8f93", "#6c7074", False), 325, 900) + "".join(rect(960 + i * 9, 884 - i * 12, 230, 11, "#c99d6d", 2) for i in range(5)))
	out["warehouse"] = (W, H, sk("#a8a39a") + at(g(rect(-420, -270, 840, 270, "#8e9aa0") + "".join(rect(-420 + i * 30, -270, 4, 270, "#00000018") for i in range(28)) + poly([(-440, -270), (0, -370), (440, -270)], "#3f474b") + "".join(rect(x, -180, 170, 180, c, 2) + "".join(rect(x, -166 + k * 26, 170, 4, "#00000022") for k in range(6)) for x, c in ((-360, o), (-85, "#e9e4da"), (190, o))), SH), 600, 756) + at(truck("#e9e4da", "#d9d4c8", d), 860, 850, 0, 0.55))
	out["school"] = (W, H, sk("#9fae84", (960, 210, 60, "#fff0cf")) + at(g(block(700, 3, 9, "#b5623a", "#cfe0e4", 104) + rect(-90, -380, 180, 380, "#e9dcc6") + rect(-44, -130, 88, 130, d, 3) + circle(0, -290, 42, "#ffffff", f'stroke="{d}" stroke-width="7"') + path("M0 -290L0 -316M0 -290L18 -280", stroke=d, width=6), SH), 600, 756) + at(tree(0.8), 140, 770) + at(tree(0.7), 1080, 770))
	out["renovation"] = (W, H, room(W, H, "#e9dfcf", "#b99a76", 0.78) + rect(0, 0, 520, 690, "#c98a6a") + "".join(rect(x, y, 84, 34, "#b87452" if (x + y) % 3 else "#d39a7c", 3) for y in range(6, 690, 42) for x in range(-40 + (y // 42 % 2) * 46, 510, 92)) + path("M520 0L500 120L530 250L496 400L528 540L504 690", stroke="#f5efe2", width=20) + at(window(300, 340, ("#d5e8ee", "#a7bf97"), "#ffffff"), 820, 270) + at(g(line(-70, 0, -14, -400, o, 15) + line(70, 0, 14, -400, o, 15) + "".join(rect(-62 + i * 10, -60 - i * 72, 124 - i * 20, 12, o, 4) for i in range(5))), 420, 830) + at(bucket("#e9e4da", d, False), 720, 840, 0, 0.9) + at(rect(-150, -30, 300, 24, "#c99d6d", 2) + line(-110, -10, -130, 70, "#8a6a4a", 11) + line(110, -10, 130, 70, "#8a6a4a", 11), 980, 780))
	hat = path("M-110 0Q-108 -110 0 -116Q108 -110 110 0Z", "#f0a93b") + rect(-136, -10, 272, 24, "#e2952a", 12) + rect(-16, -126, 32, 120, "#ffc763", 12)
	out["plans"] = (W, H, rect(0, 0, W, H, "#35454c") + at(g(rect(-400, -270, 800, 540, "#2f5f86", 4), SH) + "".join(line(-400 + i * 50, -270, -400 + i * 50, 270, "#4b7ba3", 1.4) for i in range(17)) + "".join(line(-400, -270 + i * 45, 400, -270 + i * 45, "#4b7ba3", 1.4) for i in range(13)) + path("M-300 170L-300 -60L-130 -180L40 -60L40 170ZM40 170L40 -10L290 -10L290 170ZM-170 170L-170 60L-90 60L-90 170M100 50L230 50L230 110L100 110Z", stroke="#ffffff", width=6) + line(-300, 210, 290, 210, "#ffd28a", 4), 560, 440, -5) + at(g(hat), 960, 700, 8, 1.1) + at(g(pencil(260, o)), 300, 760, 62))
	return out


def axis():
	c1, c2, c3, ink = "#d9d7d1", "#b9b6ae", "#eceae5", "#292d36"
	base = rect(0, 0, W, H, "#e5e3dd") + rect(0, 640, W, 260, "#d3d0c8")
	slab = lambda x, y, w, d, h: poly([(x, y), (x + w, y), (x + w, y - h), (x, y - h)], c1) + poly([(x + w, y), (x + w + d, y - d * 0.5), (x + w + d, y - d * 0.5 - h), (x + w, y - h)], c2) + poly([(x, y - h), (x + w, y - h), (x + w + d, y - h - d * 0.5), (x + d, y - h - d * 0.5)], c3)  # noqa: E731
	tr = lambda x, y, s: at(line(0, 0, 0, -70, "#8c8980", 5) + circle(0, -96, 40, "#c5c9bd") + circle(-10, -104, 24, "#d5d8cf"), x, y, 0, s)  # noqa: E731
	out = {}
	out["model"] = (1400, 1000, rect(0, 0, 1400, 1000, "#e5e3dd") + rect(0, 760, 1400, 240, "#cfccc4") + ellipse(700, 850, 560, 40, "#000", 'opacity=".12"') + g(slab(230, 840, 860, 120, 40), SH) + slab(330, 790, 330, 100, 190) + slab(470, 590, 420, 90, 90) + slab(700, 790, 250, 110, 120) + slab(820, 500, 130, 70, 150) + rect(390, 650, 120, 140, "#4a4e57") + "".join(rect(510 + i * 60, 530, 40, 42, "#4a4e57") for i in range(6)) + rect(740, 710, 90, 80, "#4a4e57") + "".join(tr(x, y, s) for x, y, s in ((290, 800, 0.9), (1040, 790, 1), (1100, 810, 0.7))))
	out["pavilion"] = (W, H, sky(W, H, "#dfe4e6", "#f2f0ea", None, [(0.68, "#c9cdc4", 3)], "#b7bba9", 0.78) + ellipse(600, 800, 560, 60, "#aebfc4") + at(g(rect(-430, -250, 860, 34, ink) + "".join(rect(x, -216, 16, 216, ink) for x in (-400, -140, 124, 384)) + rect(-384, -216, 244, 216, "#c6d8dd", 0, 'opacity=".8"') + rect(140, -216, 244, 216, "#a9764d")), 600, 730) + at(tree(0.9, "#8f9f86", "#76876f"), 150, 730) + at(tree(0.7, "#8f9f86", "#76876f"), 1080, 730))
	out["tower"] = (W, H, sky(W, H, "#cdd5da", "#efece6", (250, 220, 56, "#ffffff"), (), "#c9c6be", 0.9) + at(block(200, 5, 3, "#c9c6be", "#9aa7ad", 84), 250, 820) + at(block(230, 4, 3, "#b9b6ae", "#9aa7ad", 84), 960, 820) + at(g(rect(-130, -720, 260, 720, ink) + "".join(rect(-130, -720 + i * 48, 260, 7, "#e5e3dd") for i in range(15)) + "".join(rect(-112 + ((i * 3) % 4) * 58, -706 + i * 48, 46, 32, "#f0cf8f", 0, 'opacity=".85"') for i in range(14)), SH), 600, 820))
	out["courtyard"] = (W, H, sky(W, H, "#e3e1da", "#f4f2ec", None, (), "#cbbfa9", 0.8) + at(rect(-500, -330, 1000, 330, "#f4f2ec") + rect(-500, -350, 1000, 24, ink) + "".join(rect(x, -270, 200, 270, "#4a4e57") + rect(x + 10, -260, 85, 260, "#9fb3b8", 0, 'opacity=".55"') + rect(x + 105, -260, 85, 260, "#9fb3b8", 0, 'opacity=".4"') for x in (-440, 240)) + rect(-170, -270, 340, 270, "#dcd7cb"), 600, 730) + ellipse(600, 790, 250, 42, "#a9b899") + at(tree(1.5, "#8fa37f", "#748a67"), 600, 790) + rect(120, 770, 220, 20, "#a9764d", 4) + rect(140, 790, 14, 40, ink) + rect(306, 790, 14, 40, ink))
	out["sketch"] = (W, H, base + rect(0, 0, W, H, "#cfc9bd") + at(g(rect(-360, -260, 720, 520, "#fbfaf6", 2), SH) + path("M-280 150L-280 -40L-60 -160L200 -60L200 150ZM-280 150L290 150M-60 -160L-60 150M200 -60L290 -20L290 150M-220 150L-220 20L-130 -10L-130 150M0 150L0 0L130 20L130 150", stroke="#565b66", width=4) + path("M-330 180L330 180M-60 -230L-60 200", stroke="#c98a6a", width=2), 540, 440, -4) + at(g(pencil(280, ink)), 980, 560, 30) + at(g(poly([(0, 0), (300, 0), (0, -300)], "#e0b46a", 'opacity=".75"') + poly([(50, -42), (190, -42), (50, -182)], "#cfc9bd")), 800, 860, -14))
	return out


def stillroom():
	t, w2 = "#a8684a", "#efe3d2"
	out = {}
	out["living"] = (1400, 1100, room(1400, 1100, "#e9dac6", "#b98f68", 0.76, "#f6eee3") + at(window(330, 520, ("#f3ead6", "#c9c6a3"), "#f6eee3", True, 2), 300, 400) + poly([(140, 840), (460, 840), (760, 1100), (300, 1100)], "#fff3d6", 'opacity=".25"') + at(rug(1000, "#f1e7d8", "#c79a78"), 760, 960) + at(g(sofa(680, "#c9a98a", "#b39273", "#5a3d2a", ("#795440", "#f6eee3"))), 840, 920) + at(floorlamp("#f6e7c9", 520), 1270, 920) + at(picture(260, 320, "#795440", "#f6eee3", "#c9784f", "#795440"), 840, 400) + at(table(250, "#8a5f42", "#6b4630", 96, 18) + at(vase("#f6eee3"), -40, -96, 0, 0.7) + at(book(110, 20, "#a8684a", "#fff", False), 62, -106), 560, 1030))
	out["dining"] = (W, H, room(W, H, "#d9c3a8", "#a87e5a", 0.76, "#efe3d2") + "".join(at(pendant(150, t, 62), x, 0) for x in (420, 600, 780)) + at(chair("#795440", "#d9a98a"), 340, 810) + at(chair("#795440", "#d9a98a"), 860, 810) + at(g(table(640, "#8a5f42", "#6b4630", 200, 26) + at(vase("#efe3d2", ["#e9c9a0", "#c9784f"]), 0, -200, 0, 0.9) + "".join(ellipse(x, -202, 60, 9, "#fbf6ee") for x in (-200, 200))), 600, 830) + at(picture(200, 150, "#6b4630", "#f6eee3", "#c9784f", "#8a7a5a"), 1020, 320) + at(plant("#efe3d2", "#6f7a55", "#8f9a70", 1.1), 130, 700))
	out["bedroom"] = (W, H, room(W, H, "#cdbfae", "#b08c6a", 0.78, "#efe3d2") + rect(260, 130, 680, 560, "#bda88f") + at(g(bed(560, "#a8684a", "#795440", "#fbf6ee")), 600, 810) + "".join(at(table(130, "#8a5f42", "#6b4630", 110, 16) + at(floorlamp("#f6e7c9", 120), 0, -110, 0, 0.8), x, 810) for x in (230, 970)) + at(picture(260, 170, "#6b4630", "#f6eee3", "#d9a98a", "#8a7a5a"), 600, 330))
	out["kitchen"] = (W, H, room(W, H, "#efe3d2", "#b98f68", 0.8, "#efe3d2") + "".join(rect(x, 300, 46, 46, c, 2) for c, x in zip(["#e3d3be", "#dccab2"] * 13, range(0, 1200, 48))) + "".join(rect(x, 348, 46, 46, c, 2) for c, x in zip(["#dccab2", "#e3d3be"] * 13, range(0, 1200, 48))) + rect(80, 90, 460, 24, "#8a5f42", 4) + "".join(at(x, px, 90) for px, x in ((140, at(vase("#a8684a"), 0, 0, 0, 0.7)), (230, at(cup("#fbf6ee", "#c79a78"), 0, 0, 0, 0.7)), (310, at(cup("#d9a98a"), 0, 0, 0, 0.7)), (430, at(plant("#795440", "#6f7a55", "#8f9a70", 0.42), 0, -40)))) + rect(0, 430, W, 26, "#f6eee3") + rect(0, 456, W, 264, "#795440") + "".join(rect(x, 474, 270, 226, "#8a6350", 4) + rect(x + 110, 492, 50, 8, "#e0b46a", 4) for x in (20, 310, 600, 890)) + at(tap("#c9a04e", "#a9823a"), 760, 430, 0, 0.8) + at(vase("#f6eee3", ["#e9c9a0", "#ffffff"]), 420, 430, 0, 0.8) + at(pendant(120, "#a8684a", 62), 930, 0))
	swatch = lambda c, x, y, r, w=190, h=250, tex=True: at(g(rect(-w / 2, -h / 2, w, h, c, 4) + (rect(-w / 2, -h / 2, w, h, "#3a2415", 4, 'filter="url(#wood)" opacity=".35"') if tex else "")), x, y, r)  # noqa: E731
	out["materials"] = (W, H, rect(0, 0, W, H, "#ded0bc") + swatch("#c99d6d", 260, 330, -8, 230, 380) + swatch("#8a5f42", 430, 560, 6, 210, 330) + swatch("#a8684a", 660, 300, 4, 220, 260, False) + swatch("#f4ecdf", 700, 600, -7, 260, 220, False) + swatch("#7d8467", 900, 420, 9, 200, 280, False) + "".join(circle(900 + i * 62, 700 - i * 14, 46, c, SS) for i, c in enumerate(["#e9c9a0", "#c9784f", "#795440", "#55604a"])) + at(vase("#fbf6ee"), 260, 800, 0, 0.9) + at(g(brush("#c9a04e", "#f4ecdf")), 1060, 380, 24))
	return out


def rep():
	lime, dk = "#c9ed5a", "#181b17"
	hall = lambda w=W, h=H: rect(0, 0, w, h, "#22261f") + "".join(rect(x, 0, 3, h * 0.76, "#2d3229") for x in range(0, w, 90)) + rect(0, h * 0.76, w, h * 0.24, "#33382f") + rect(0, h * 0.76, w, 8, lime, 0, 'opacity=".8"') + glow(w * 0.5, h * 0.1, 300, lime, 0.16)  # noqa: E731
	plates = [(128, "#0e100d"), (128, lime), (92, "#454b3f")]
	rack = "".join(rect(x, -560, 30, 560, "#454b3f", 4) + "".join(circle(x + 15, -540 + i * 40, 5, "#181b17") for i in range(13)) for x in (-300, 270)) + rect(-300, -580, 600, 28, "#454b3f", 4) + rect(-350, -14, 130, 18, "#454b3f", 4) + rect(220, -14, 130, 18, "#454b3f", 4)
	out = {}
	out["rack"] = (1400, 1100, hall(1400, 1100) + at(g(rack, SH) + at(barbell(1000, plates), 0, -380) + rect(-250, -150, 500, 40, "#0e100d", 12) + rect(-30, -110, 60, 100, "#454b3f") + rect(-120, -14, 240, 16, "#454b3f", 4), 700, 960) + at(kettlebell("#0e100d", lime), 190, 980) + at(kettlebell("#454b3f", "#ffffff", 0.8), 320, 990) + at(dumbbell("#0e100d", lime, 0.6), 1200, 980))
	out["dumbbells"] = (W, H, hall() + at(g(rect(-430, -420, 24, 420, "#454b3f", 4) + rect(406, -420, 24, 420, "#454b3f", 4) + "".join(rect(-440, -400 + r * 150, 880, 18, "#454b3f", 4) + "".join(at(dumbbell("#0e100d", lime if (r + i) % 2 else "#6c7464", 0.5 - r * 0.0), -310 + i * 206, -434 + r * 150) for i in range(4)) for r in range(3)), SH), 600, 800))
	out["kettlebells"] = (W, H, hall() + "".join(at(g(kettlebell(c, b, s)), x, 800) for x, s, c, b in ((210, 1.0, "#454b3f", "#ffffff"), (440, 1.35, "#0e100d", lime), (720, 1.7, "#2d3229", lime), (1000, 1.15, "#0e100d", "#ffffff"))))
	out["mats"] = (W, H, room(W, H, "#2a2f26", "#8d7a5c", 0.66, lime) + "".join(at(window(190, 300, ("#aebd8e", "#55633f"), "#454b3f", False, 2), x, 250) for x in (200, 470, 740, 1010)) + "".join(poly([(x, 690), (x + 130, 690), (x + 130 + k, 870), (x - 20 + k, 870)], c) for x, k, c in ((130, -50, lime), (400, -15, "#454b3f"), (670, 15, lime), (930, 50, "#454b3f"))) + at(circle(0, -75, 75, "#dfe6d0") + ellipse(-22, -98, 20, 14, "#fff", 'opacity=".5"'), 1100, 700))
	out["locker"] = (W, H, room(W, H, "#2a2f26", "#4a5044", 0.8, "#33382f") + "".join(rect(90 + i * 172, 150, 160, 570, lime if i in (1, 4) else "#454b3f", 6) + "".join(rect(120 + i * 172, 190 + k * 20, 100, 7, dk, 3, 'opacity=".55"') for k in range(4)) + rect(222 + i * 172, 420, 12, 50, dk, 5) for i in range(6)) + at(g(rect(-300, -90, 600, 30, "#8d7a5c", 6) + rect(-260, -60, 20, 60, "#181b17") + rect(240, -60, 20, 60, "#181b17") + at(towel(150, ["#ffffff", lime, "#ffffff"]), -160, -90) + at(bottle(50, 130, lime, "#181b17", "#ffffff"), 40, -90) + at(path("M-90 0Q-110 -90 -60 -96L60 -96Q110 -90 90 0Z", "#181b17") + path("M-40 -94Q0 -150 40 -94", stroke="#6c7464", width=12) + rect(-90, -50, 180, 8, lime), 180, -90)), 600, 820))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (haven, forgeworks, axis, stillroom, rep)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
