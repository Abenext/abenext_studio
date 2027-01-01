"""Pictures for Common, Salaam, Perspective, Match and Coverline. Usage: python3 scripts/template_pictures/batch_9.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def person(skin, hair, top, kind=0, s=1):
	"""A simple half figure without a face."""
	h = {0: path("M-62 -250Q-76 -344 0 -348Q76 -344 62 -250Q50 -300 0 -304Q-50 -300 -62 -250Z", hair),
		1: path("M-66 -250Q-84 -352 0 -354Q84 -352 66 -250L74 -170Q50 -164 44 -200L44 -270Q0 -310 -44 -270L-44 -200Q-50 -164 -74 -170Z", hair),
		2: path("M-72 -240Q-82 -356 0 -358Q82 -356 72 -240Q84 -150 60 -130L-60 -130Q-84 -150 -72 -240Z", hair)}[kind]  # noqa: E101
	return at((h if kind == 2 else "") + path("M-128 0Q-128 -128 -44 -150L44 -150Q128 -128 128 0Z", top) + rect(-25, -196, 50, 60, skin, 18) + ellipse(0, -248, 56, 66, skin) + (h if kind != 2 else path("M-58 -250Q-60 -330 0 -332Q60 -330 58 -250Q40 -296 0 -298Q-40 -296 -58 -250Z", hair)), 0, 0, 0, s)


SK = ["#f0c9a8", "#c98f68", "#8a5a3c", "#e3b08c"]


def common_():
	r, l, y, g1 = "#9a482b", "#fbe3c8", "#f0b24a", "#6f9a7c"
	out = {}
	folk = lambda tops, xs, y0, s: "".join(at(person(SK[i % 4], ["#3a2a22", "#1f1a1a", "#6b4226", "#2b2b33"][i % 4], t, (0, 1, 2)[i % 3], s), x, y0) for i, (t, x) in enumerate(zip(tops, xs)))  # noqa: E731
	out["sorting"] = (W, 1000, room(W, 1000, l, "#d9a97c", 0.8) + at(window(260, 300, ("#dcecf0", "#a9c79c")), 190, 260) + at(picture(200, 150, r, "#fff5e8", y, g1), 1000, 250) + folk([g1, r, y, "#5b7f9a"], (250, 500, 750, 990), 760, 1.15) + at(g(rect(-560, -40, 1120, 44, "#c98f58", 8) + rect(-520, 4, 26, 190, "#8a5a36") + rect(494, 4, 26, 190, "#8a5a36")), 600, 790) + at(g(parcel(190, 130)), 330, 752) + at(g(crate(230, 100, fill=("apple", "corn", "apple"))), 600, 752) + at(g(parcel(160, 110, "#d9b184")), 850, 752))
	out["food"] = (W, H, backdrop(W, H, "#f6d6a8", "#fcebd0") + at(g(crate(470, 190, fill=("carrot", "apple", "corn", "tomato"))), 470, 740, 0, 1.15) + at(g(bottle(84, 200, y, "#ffffff", g1)), 850, 740) + at(g(rect(-58, -150, 116, 150, r, 8) + rect(-58, -104, 116, 56, "#ffffff")), 970, 745))
	out["learning"] = (W, H, room(W, H, "#dfe9df", "#d9b184", 0.76) + at(rect(-240, -150, 480, 300, "#3f6b57", 8, 'stroke="#c98f58" stroke-width="15"') + path("M-170 -50L-60 -50M-170 10L20 10M70 60L120 -60L170 60Z", stroke="#ffffff", width=7), 600, 270) + folk([r, y, "#5b7f9a"], (330, 600, 870), 770, 0.95) + at(rect(-420, -30, 840, 36, "#c98f58", 8), 600, 790) + "".join(at(openbook(130, 64), x, 762) for x in (330, 600, 870)))
	out["garden"] = (W, H, sky(W, H, "#cfe5ea", "#fbf2dc", (960, 180, 56, "#fff0c0"), [(0.64, "#b5cfa0", 3)], "#a9855c", 0.74) + at(tree(1.2), 150, 690) + "".join(at(at(leaf(70, c), 0, 0, -30) + at(leaf(80, c), 0, 0, 10) + at(leaf(60, c), 0, 0, 46), x, y0, 0, 1.1) for y0 in (760, 840) for x, c in zip(range(140, 1150, 130), ["#4f7f5b", "#7fa05c"] * 5)) + folk([y, g1], (560, 860), 740, 0.9))
	out["hands"] = (W, H, backdrop(W, H, "#f3cdb5", "#fae6d9") + "".join(at(path("M-46 200L-46 0Q-50 -60 -30 -62Q-14 -62 -14 -10L-10 -120Q-8 -146 8 -146Q24 -146 24 -118L24 -6L34 -100Q38 -122 52 -118Q66 -114 62 -90L52 20Q92 -20 104 -4Q110 8 60 70L48 200Z", c) + rect(-62, 170, 124, 70, t, 10), x, yy, a, 1.2) for x, yy, a, c, t in ((360, 560, 24, SK[0], g1), (600, 600, 0, SK[2], y), (840, 560, -24, SK[1], r))) + at(path("M0 30C-44 0 -44 -40 -18 -42C-6 -42 0 -32 0 -26C0 -32 6 -42 18 -42C44 -40 44 0 0 30Z", r), 600, 250, 0, 1.7))
	return out


def salaam():
	gr, go, cr = "#23604c", "#d9b36c", "#f1ead2"
	star = lambda r, c, w=5: "".join(at(rect(-r, -r, 2 * r, 2 * r, "none", 0, f'stroke="{c}" stroke-width="{w}"'), 0, 0, a) for a in (0, 45))  # noqa: E731
	pat = lambda w, h, c, o=0.5, st=120: group("".join(at(star(30, c, 3) + circle(0, 0, 9, "none", f'stroke="{c}" stroke-width="3"'), x, y) for x in range(0, w + st, st) for y in range(0, h + st, st)), f'opacity="{o}"')  # noqa: E731
	out = {}
	out["courtyard"] = (1600, 850, sky(1600, 850, "#cfe3dc", "#f8f0d8", (1290, 170, 60, "#fff2c8"), (), "#e3d5b0", 0.8) + "".join(at(rect(-60, -250, 120, 250, "#efe6ca") + path("M-44 0L-44 -130Q-44 -190 0 -214Q44 -190 44 -130L44 0Z", "#d5c79d"), x, 690) for x in (70, 200, 330, 1270, 1400, 1530)) + rect(0, 425, 400, 22, go) + rect(1200, 425, 400, 22, go) + at(g(mosque("#f8f3e0", gr, go)), 800, 690, 0, 1.12) + poly([(620, 690), (980, 690), (1180, 850), (420, 850)], "#f3ead0") + ellipse(800, 775, 150, 28, "#9fc7c0") + ellipse(800, 768, 150, 26, "#c9e3df") + at(tree(1, c="#5d8f67", d=gr, kind="palm"), 300, 770) + at(tree(1, c="#5d8f67", d=gr, kind="palm"), 1310, 770))
	out["worship"] = (W, H, rect(0, 0, W, H, "#1d4a3c") + pat(W, H, "#3b7a63", 0.6) + path("M330 900L330 420Q330 170 600 60Q870 170 870 420L870 900Z", cr) + path("M366 900L366 430Q366 200 600 104Q834 200 834 430L834 900Z", "#2f6f59") + at(pendant(210, go, 46), 600, 104) + "".join(at(g(rect(-95, -56, 190, 112, c, 4) + rect(-82, -44, 164, 88, "none", 2, f'stroke="{go}" stroke-width="4"') + path("M-34 44L-34 -4Q-34 -26 0 -36Q34 -26 34 -4L34 44", stroke=go, width=4)), x, 830) for x, c in ((490, "#8a3f35"), (710, gr))))
	out["learning"] = (W, H, wood(W, H, "#c9a06f", "#5a3517", 0.35) + at(g(poly([(-250, 190), (-40, -40), (40, 40), (-170, 250)], "#8a5a36") + poly([(250, 190), (40, -40), (-40, 40), (170, 250)], "#a8713f")), 600, 560) + at(g(openbook(560, 340, "#b9ac84")), 600, 430) + at(star(34, go, 5), 740, 380) + "".join(at(g(book(190, 250, c, go)), x, y, r_) for x, y, r_, c in ((170, 250, -10, gr), (1040, 650, 12, "#8a3f35"))))
	out["community"] = (W, H, room(W, H, "#efe6ca", "#cfae7f", 0.76) + pat(W, 300, go, 0.3) + at(rug(1000, gr, go), 600, 800) + at(table(700, "#a8713f", "#7a5230", 120, 20) + at(circle(0, -44, 0, go) + path("M-60 -10Q-76 -80 -26 -96L26 -96Q76 -80 60 -10Z", go) + rect(-16, -116, 32, 22, go, 8) + path("M58 -66Q112 -80 108 -112", stroke=go, width=13) + path("M-58 -76Q-104 -70 -92 -34Q-84 -20 -62 -24", stroke=go, width=10), 0, -120) + "".join(at(path("M-24 -40L24 -40L16 0L-16 0Z", "#ffffff", extra='opacity=".85"') + path("M-22 -28L22 -28L16 0L-16 0Z", "#b9783f"), x, -120) for x in (-240, -160, 170, 250)) + ellipse(-300, -124, 50, 10, "#f8f3e0") + "".join(ellipse(x, -136, 17, 10, "#6b3f26") for x in (-322, -296, -272)), 600, 820))
	out["night"] = (W, H, rect(0, 0, W, H, "#18382f") + "".join(circle(random.Random(i).randint(0, 1200), random.Random(i + 50).randint(0, 460), random.Random(i).choice([2, 3, 4]), "#f6ecc9") for i in range(50)) + circle(930, 190, 74, "#f6ecc9") + circle(962, 172, 66, "#18382f") + rect(0, 740, W, 160, "#122b24") + at(mosque("#2b5a4b", "#1d4a3c", go, "#ffdf9a"), 560, 745, 0, 1.0) + "".join(line(x, 0, x, d, "#3b6a5a", 4) + at(path("M-26 0L26 0L36 40L20 84L-20 84L-36 40Z", go) + path("M-14 12L14 12L20 40L10 70L-10 70L-20 40Z", "#ffe9ad"), x, d) + glow(x, d + 40, 60, "#ffd98a", 0.4) for x, d in ((80, 180), (210, 90), (1120, 330))))
	return out


def perspective():
	b, l, o = "#3f526a", "#e6e8ea", "#c98a5a"
	out = {}
	note = lambda c, x, y, r=0: at(g(rect(-44, -44, 88, 88, c, 2)) + rect(-28, -18, 56, 6, "#00000044", 3) + rect(-28, -2, 40, 6, "#00000033", 3), x, y, r)  # noqa: E731
	out["workshop"] = (1300, 1000, room(1300, 1000, "#eceae4", "#c9b79f", 0.8) + at(g(rect(-440, -270, 880, 500, "#ffffff", 8, f'stroke="{b}" stroke-width="10"')), 650, 350) + "".join(note(c, x, y, r) for c, x, y, r in (("#f2cf8a", 330, 230, -4), ("#f2cf8a", 440, 240, 3), ("#c5d6e2", 330, 350, 2), ("#c5d6e2", 440, 345, -3), ("#e9b79a", 340, 470, 3))) + path("M560 470L680 400L780 420L900 270L1010 200", stroke=b, width=9) + "".join(circle(x, y, 13, o) for x, y in ((560, 470), (680, 400), (780, 420), (900, 270), (1010, 200))) + line(540, 510, 1030, 510, "#c5cbd2", 4) + "".join(at(person(SK[i], h, t, k, 0.95), x, 930) for i, (x, t, h, k) in enumerate(((240, b, "#3a2a22", 0), (1060, o, "#1f1a1a", 1), (820, "#7d9078", "#6b4226", 0)))) + rect(0, 930, 1300, 70, "#8a6a4a"))
	out["strategy"] = (W, H, backdrop(W, H, "#dfe3e8", "#eef0f3") + "".join(at(g(rect(x, y, 92, 92, "#ffffff" if (i + j) % 2 else b)), 0, 0) for i, x in enumerate(range(320, 880, 92)) for j, y in enumerate(range(420, 760, 92))) + at(g(path("M-46 0L46 0L34 -30Q24 -90 30 -130L-30 -130Q-24 -90 -34 -30Z", o) + circle(0, -164, 42, o) + rect(-40, -138, 80, 15, "#a86c40", 7)), 600, 500, 0, 1.3) + at(g(path("M-36 0L36 0L26 -26Q16 -70 22 -96L-22 -96Q-16 -70 -26 -26Z", "#ffffff") + circle(0, -122, 32, "#ffffff")), 780, 600) + at(g(path("M-36 0L36 0L26 -26Q16 -70 22 -96L-22 -96Q-16 -70 -26 -26Z", "#26323f") + circle(0, -122, 32, "#26323f")), 430, 690))
	out["operations"] = (W, H, backdrop(W, H, "#efe0d2", "#f8f0e8") + at(g(gear(150, b, "#f8f0e8", 14)), 480, 420) + at(g(gear(100, o, "#f8f0e8", 12)), 715, 560, 10) + at(g(gear(66, "#8fa3b5", "#f8f0e8", 10)), 690, 340, 8))
	out["transformation"] = (W, H, sky(W, H, "#cdd8e2", "#f4eee4", (910, 210, 56, "#fff3d6"), [(0.7, "#aebccb", 2)], "#8fa08c", 0.86) + "".join(at(g(rect(0, -h, 170, h, c)), x, 790) for x, h, c in ((190, 90, "#8fa3b5"), (365, 190, "#6b8199"), (540, 300, b), (715, 420, "#2f3f53"))) + at(line(0, 0, 0, -170, "#5a4a3c", 9) + poly([(0, -170), (110, -138), (0, -106)], o), 800, 370) + path("M250 660Q400 560 440 560T620 440T780 320", stroke="#ffffff", width=7, extra='stroke-dasharray="3 20"'))
	out["report"] = (W, H, wood(W, H, "#b59a7c", "#4a3422", 0.35) + at(g(sheet(380, 500, b, 8, True, 4) + "".join(rect(-150 + i * 62, 200 - v, 42, v, [b, b, b, o, b][i], 3) for i, v in enumerate((50, 76, 64, 120, 96)))), 440, 450, -5) + at(g(sheet(340, 450, o, 9, True, 9)), 800, 470, 6) + at(g(pencil(230, b)), 1070, 560, 24) + at(cup("#ffffff", b), 1060, 300))
	return out


def match():
	p, l, y, g1 = "#8547a3", "#efe2f6", "#f2b84b", "#57a98b"
	card = lambda skin, hair, top, k, bg: rect(-130, -170, 260, 340, "#ffffff", 20) + f'<svg x="-110" y="-150" width="220" height="200" viewBox="0 0 220 200">{rect(0, 0, 220, 200, bg, 14)}{at(person(skin, hair, top, k, 0.62), 110, 206)}</svg>' + rect(-100, 74, 130, 13, "#3b2f45", 5) + rect(-100, 100, 90, 10, "#b9a9c4", 5) + "".join(rect(-100 + i * 64, 126, 54, 20, c, 10) for i, c in enumerate((l, "#e0f0e9", "#fcefd3")))  # noqa: E731
	C = [card(SK[0], "#3a2a22", p, 0, "#e6d6f0"), card(SK[2], "#1f1a1a", g1, 1, "#d3ebe1"), card(SK[3], "#6b4226", y, 2, "#fbe6bd"), card(SK[1], "#2b2b33", "#5b7fb0", 0, "#d6e1f0")]
	out = {}
	out["meeting"] = (W, 1000, room(W, 1000, l, "#d9c3b0", 0.78) + at(window(300, 360, ("#dcecf3", "#b5d3b9")), 250, 310) + at(picture(210, 160, p, "#ffffff", y, p), 900, 270) + at(person(SK[2], "#1f1a1a", p, 1, 1.15), 340, 830) + at(person(SK[0], "#6b4226", g1, 0, 1.15), 880, 830) + at(g(rect(-330, -30, 660, 34, "#ffffff", 14) + rect(-26, 4, 52, 170, "#b9a9c4") + rect(-120, 166, 240, 16, "#b9a9c4", 8)), 610, 810) + at(sheet(150, 26, p, 0, False), 540, 768) + at(cup("#ffffff", p), 720, 782, 0, 0.6) + at(plant("#ffffff", "#4f8f7c", g1, 1), 1110, 800))
	out["cards"] = (W, H, rect(0, 0, W, H, "#e3cfee") + at(g(C[1]), 330, 450, -8) + at(g(C[2]), 870, 450, 8) + at(g(C[0], SH), 600, 440, 0, 1.15))
	out["employers"] = (W, H, backdrop(W, H, "#fbe6bd", "#fdf3de") + at(g(block(300, 5, 4, p, "#f7e9ff", 84, "#ffffff", "#ffe3a0", 4)), 430, 760) + at(g(C[3]), 850, 470, 5))
	out["candidates"] = (W, H, backdrop(W, H, "#d3ebe1", "#e9f5f0") + at(g(sheet(390, 520, p, 8, True, 6) + rect(70, -218, 100, 110, l, 8) + at(person(SK[3], "#3a2a22", p, 0, 0.3), 120, -108)), 500, 450, -5) + at(g(circle(0, 0, 90, g1) + path("M-38 2L-10 32L42 -30", stroke="#ffffff", width=17)), 830, 620))
	out["search"] = (W, H, rect(0, 0, W, H, "#ece0f4") + "".join(at(circle(0, 0, 62, c) + f'<clipPath id="c{i}"><circle r="62"/></clipPath>' + group(at(person(SK[i % 4], ["#3a2a22", "#1f1a1a", "#6b4226"][i % 3], [p, g1, y, "#5b7fb0"][i % 4], i % 3, 0.4), 0, 72), f'clip-path="url(#c{i})"'), 180 + (i % 5) * 210, 190 + (i // 5) * 250) for i, c in enumerate(["#ffffff", "#d3ebe1", "#fbe6bd", "#d6e1f0", "#ffffff"] * 3)) + at(line(96, 96, 210, 210, "#3b2f45", 30) + circle(0, 0, 128, "#ffffff", f'fill-opacity=".18" stroke="{p}" stroke-width="22"'), 600, 440))
	return out


def coverline():
	b, l, o, g1 = "#254d78", "#e3ecf5", "#eda35a", "#6fae8f"
	umb = lambda c, d, w=300: path(f"M{-w} 0Q{-w*.9} {-w*.86} 0 {-w*.9}Q{w*.9} {-w*.86} {w} 0Q{w*.83} {-w*.16} {w*.667} 0Q{w*.5} {-w*.16} {w*.333} 0Q{w*.167} {-w*.16} 0 0Q{-w*.167} {-w*.16} {-w*.333} 0Q{-w*.5} {-w*.16} {-w*.667} 0Q{-w*.83} {-w*.16} {-w} 0Z", c) + path(f"M0 {-w*.9}Q{w*.9} {-w*.86} {w} 0Q{w*.83} {-w*.16} {w*.667} 0Q{w*.6} {-w*.6} 0 {-w*.9}Z", d) + path(f"M0 {-w*.06}L0 {w*1.05}Q0 {w*1.2} {w*.14} {w*1.2}Q{w*.28} {w*1.2} {w*.28} {w*1.05}", stroke="#3b4650", width=12) + line(0, -w * 0.9, 0, -w * 1.0, "#3b4650", 10)  # noqa: E731
	out = {}
	out["documents"] = (1400, 1000, rect(0, 0, 1400, 1000, "#d5e1ed") + "".join(line(x, 0, x, 1000, "#c6d5e4", 2) for x in range(0, 1400, 70)) + "".join(line(0, y, 1400, y, "#c6d5e4", 2) for y in range(0, 1000, 70)) + at(g(sheet(430, 580, b, 9, True, 4)), 430, 510, -6) + at(g(sheet(440, 590, b, 6, True, 8) + at(shield(0.62, g1, "#5a977a"), 120, 130) + path("M-170 210C-130 130 -110 260 -70 195S0 160 10 205", stroke="#31507c", width=6)), 810, 490, 3) + at(g(house(150, 84, "#ffffff", b, o)), 1180, 330) + at(g(car(o, "#c67f3a", "hatch")), 1180, 560, 0, 0.42) + at(g(pencil(240, b)), 1130, 850, 62))
	out["personal"] = (W, H, sky(W, H, "#c9d8e6", "#eef3f4", None, [(0.74, "#a9c3ae", 3)], "#86a98a", 0.82) + "".join(line(x, y, x - 14, y + 40, "#9fb8cf", 5) for x, y in ((120, 120), (260, 220), (980, 140), (1100, 260), (70, 360), (1140, 440), (210, 420), (1000, 380))) + at(g(umb(b, "#1d3e62", 380)), 600, 440, 0) + rect(560, 400, 90, 420, "#00000000") + at(g(house(300, 160, "#ffffff", o, b)), 450, 760) + at(g(car(g1, "#4f8a6c", "hatch")), 810, 775, 0, 0.5))
	out["business"] = (W, H, backdrop(W, H, "#f8e2cb", "#fcf1e5") + at(g(rect(-270, -260, 540, 260, "#ffffff", 4) + rect(-270, -300, 540, 50, b, 4) + "".join(rect(-280 + i * 56, -250, 56, 44, o if i % 2 else "#ffffff") for i in range(10)) + rect(-240, -176, 290, 130, l, 4) + rect(90, -176, 120, 176, l, 4, f'stroke="{b}" stroke-width="8"')), 540, 720) + at(g(shield(0.85, g1, "#5a977a")), 880, 640))
	out["review"] = (W, H, backdrop(W, H, "#dbe9e1", "#edf5f0") + at(g(sheet(430, 560, b, 8, True, 3) + "".join(at(circle(0, 0, 17, g1) + path("M-8 0L-2 7L9 -7", stroke="#ffffff", width=5), 170, -160 + i * 84) for i in range(3))), 520, 450, -4) + at(line(74, 74, 170, 170, "#3b4650", 26) + circle(0, 0, 104, "#ffffff", f'fill-opacity=".35" stroke="{b}" stroke-width="18"'), 760, 500))
	out["talk"] = (W, H, room(W, H, l, "#c9d3dc", 0.78) + at(window(280, 320, ("#dcecf3", "#b5d3b9")), 600, 270) + at(person(SK[1], "#1f1a1a", b, 0, 1.05), 300, 780) + at(person(SK[0], "#6b4226", o, 2, 1.05), 900, 780) + at(g(rect(-300, -30, 600, 34, "#ffffff", 14) + rect(-24, 4, 48, 150, "#9fb0be")), 600, 760) + at(umb(b, "#1d3e62", 40), 1100, 660, 0, 1.4))
	return out


if __name__ == "__main__":
	sets = {"common": common_, "salaam": salaam, "perspective": perspective, "match": match, "coverline": coverline}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
