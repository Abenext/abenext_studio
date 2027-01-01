"""Pictures for Verdict, Dentara, Ledger, Nocturne and Crumb. Usage: python3 scripts/template_pictures/batch_1.py"""

import random

from common import at, circle, ellipse, group, leaf, path, plant, rect, ring, save


# ---------------------------------------------------------------- Verdict
def books(x, y, w, h, seed, colours):
	rnd, out, cx = random.Random(seed), "", x
	while cx < x + w - 18:
		bw, bh = rnd.choice([20, 24, 28, 34]), h * rnd.uniform(0.72, 0.95)
		if cx + bw > x + w:
			break
		c = rnd.choice(colours)
		out += rect(cx, y + h - bh, bw - 2, bh, c, 2) + rect(cx, y + h - bh + 18, bw - 2, 5, "#d9b36c", 0, 'opacity=".8"') + rect(cx, y + h - 34, bw - 2, 4, "#d9b36c", 0, 'opacity=".6"') + rect(cx, y + h - bh, 4, bh, "#ffffff", 0, 'opacity=".12"')
		cx += bw
	return out


def law_lamp():
	return rect(-9, -150, 18, 150, "#b98f45", 4) + ellipse(0, 0, 70, 13, "#a57d39") + path("M-105 -150Q-95 -215 0 -218Q95 -215 105 -150Z", "#1f5a49") + path("M-105 -150Q-95 -215 0 -218", stroke="#3f8a72", width=5) + rect(-105, -154, 210, 9, "#c9a258", 4)


def verdict():
	cols = ["#183b32", "#274f44", "#5b2b26", "#7a4a32", "#26343f", "#8a6a3c", "#3d4a43"]
	shelf = rect(0, 0, 1200, 1200, "#3b2a20") + rect(0, 0, 1200, 1200, "#000", 0, 'filter="url(#wood)" opacity=".35"')
	for r in range(4):
		for c in range(2):
			x, y = [40, 850][c], 40 + r * 205
			w = [330, 310][c]
			shelf += rect(x, y, w, 185, "#1f1510") + books(x + 10, y + 5, w - 20, 180, r * 7 + c, cols)
	window = rect(410, 30, 400, 800, "#4a3629", 0, 'filter="url(#sh)"') + rect(434, 54, 352, 752, "#dfe9e4") + path("M434 560Q520 480 610 540T786 510L786 806L434 806Z", "#a9c2b4") + path("M434 660Q560 590 660 650T786 620L786 806L434 806Z", "#7fa08f") + circle(690, 210, 52, "#fff6dc")
	window += "".join(rect(x, 54, 12, 752, "#4a3629") for x in (545, 663)) + "".join(rect(434, y, 352, 12, "#4a3629") for y in (230, 420, 610))
	light = path("M434 806L786 806L1010 1200L210 1200Z", "#fff3cf", extra='opacity=".16" filter="url(#b8)"')
	desk = rect(0, 905, 1200, 295, "#5e412d") + rect(0, 905, 1200, 295, "#000", 0, 'filter="url(#wood)" opacity=".4"') + rect(0, 905, 1200, 14, "#8a6344")
	paper = at(rect(-150, -14, 300, 15, "#f4f1e8", 2) + rect(-140, -28, 280, 14, "#183b32", 2) + rect(-128, -50, 262, 22, "#7a4a32", 3) + rect(-120, -46, 245, 14, "#f0e7d2", 1), 420, 940)
	cup = at(path("M-38 -70L38 -70L30 0L-30 0Z", "#f6f3ea") + path("M36 -56Q70 -52 58 -26Q50 -14 32 -16", stroke="#f6f3ea", width=9) + ellipse(0, 2, 56, 8, "#e4dfd2"), 700, 944)
	hero = shelf + window + light + desk + paper + cup + circle(930, 800, 210, "#ffdf9a", 'opacity=".28" filter="url(#blur)"') + at(law_lamp(), 930, 948, 0, 1.15)

	lines = "".join(rect(-170, -210 + i * 34, [340, 340, 300, 340, 220, 340, 320, 260][i % 8], 7, "#9aa39f", 3) for i in range(9))
	sheet = lambda rot, x, y, extra="": at(rect(-220, -310, 440, 620, "#fbfaf5", 3, 'filter="url(#sh)"') + rect(-170, -262, 190, 16, "#183b32", 2) + extra, x, y, rot)  # noqa: E731
	sign = path("M-160 205C-120 120 -100 260 -70 190S-10 150 10 200S70 170 110 190", stroke="#1c3f7a", width=6) + rect(-170, 228, 300, 3, "#555")
	seal = "".join(at(rect(-15, -15, 30, 30, "#8b2f2a", 6), 130 + x, 200 + y, a) for x, y, a in ring(12, 42)) + circle(130, 200, 46, "#a33b34") + circle(130, 200, 32, "none", 'stroke="#d98b80" stroke-width="3"')
	pen = rect(-12, -230, 24, 300, "#16241f", 10) + rect(-12, -60, 24, 12, "#d9b36c") + path("M-12 70L12 70L0 124Z", "#d9b36c") + path("M0 90L0 122", stroke="#5a431b", width=2)
	table = rect(0, 0, 1200, 900, "#24463c") + rect(0, 0, 1200, 900, "#000", 0, 'filter="url(#wood)" opacity=".18"')
	papers = table + sheet(-9, 400, 470, lines) + sheet(5, 690, 460, lines[:0] + "".join(rect(-170, -210 + i * 34, [340, 300, 340, 320, 340, 240][i % 6], 7, "#9aa39f", 3) for i in range(10)) + sign + seal) + at(group(pen, 'filter="url(#sh)"'), 1010, 480, 24)

	wall = rect(0, 0, 1200, 900, "#dfe5e1") + rect(0, 560, 1200, 340, "#b99b7b") + rect(0, 548, 1200, 14, "#f7f8f8")
	pane = rect(130, 90, 420, 380, "#183b32", 0) + rect(146, 106, 388, 348, "#eaf2ee") + path("M146 360Q260 290 350 350T534 320L534 454L146 454Z", "#8fb0a0") + rect(334, 106, 12, 348, "#183b32")
	frame = rect(760, 120, 250, 300, "#183b32", 0, 'filter="url(#ss)"') + rect(778, 138, 214, 264, "#f5f1e6") + circle(885, 255, 62, "#c98f4a") + path("M778 330Q885 250 992 330L992 402L778 402Z", "#274f44")
	chair = lambda x, f: at(rect(-78, -240, 156, 190, "#274f44", 26) + rect(-92, -72, 184, 54, "#1d3e35", 18) + rect(-74, -20, 12, 120, "#4a3222") + rect(62, -20, 12, 120, "#4a3222"), x, 660, 0, f)  # noqa: E731
	meet = wall + pane + frame + chair(330, 1.05) + chair(870, 1.05) + ellipse(600, 800, 330, 26, "#00000033") + rect(300, 600, 600, 30, "#5a3d2a", 8, 'filter="url(#ss)"') + rect(560, 630, 80, 150, "#4a3222") + rect(470, 772, 260, 22, "#4a3222", 10) + at(rect(-90, -12, 180, 12, "#f7f5ee", 2) + rect(-80, -24, 160, 12, "#8b2f2a", 2), 500, 600) + at(plant("#c98f4a", "#274f44", "#4c7a69", 0.55), 720, 545) + at(plant("#8a6a3c", "#1d4a3c", "#4c7a69", 1.2), 1090, 720)
	return {"chambers": (1200, 1200, hero), "documents": (1200, 900, papers), "meeting-room": (1200, 900, meet)}


# ---------------------------------------------------------------- Dentara
def dentara():
	wall = rect(0, 0, 1200, 1200, "#d9ecee") + rect(0, 900, 1200, 300, "#f1e6d8") + rect(0, 888, 1200, 14, "#ffffff")
	win = rect(90, 110, 470, 520, "#ffffff", 30, 'filter="url(#ss)"') + rect(112, 132, 426, 476, "#bfe3ee", 18) + circle(430, 240, 46, "#fff3c4") + path("M112 500Q230 420 330 490T538 460L538 590Q538 608 520 608L130 608Q112 608 112 590Z", "#8cc5a5") + rect(318, 132, 14, 476, "#ffffff")
	cab = rect(700, 520, 430, 380, "#ffffff", 20, 'filter="url(#ss)"') + "".join(rect(722, 545 + i * 112, 386, 96, "#eaf4f5", 12) + rect(880, 585 + i * 112, 70, 10, "#0f7d8c", 5) for i in range(3)) + at(rect(-34, -90, 68, 90, "#0f7d8c", 12) + "".join(at(rect(-5, -150, 10, 90, c, 5) + rect(-9, -168, 18, 40, "#fff", 5), x, 0, r) for x, r, c in [(-14, -9, "#f08a6b"), (6, 4, "#075e6b"), (22, 13, "#f5c05a")]), 790, 520) + at(plant("#f08a6b", "#2f7d63", "#68b38f", 0.7), 1020, 445)
	lamp = path("M640 0L640 120L860 230", stroke="#b6cdd1", width=16) + at(rect(-80, -30, 160, 54, "#ffffff", 27, 'filter="url(#ss)"') + ellipse(0, 24, 58, 10, "#fff0b8"), 850, 250, 18) + path("M790 285L900 320L760 700L420 640Z", "#fff6cf", extra='opacity=".4" filter="url(#b8)"')
	chair = ellipse(510, 1085, 300, 26, "#00000022") + rect(470, 900, 90, 160, "#c6d7da") + rect(360, 1050, 310, 34, "#a9c0c4", 17) + group(path("M150 620Q120 560 180 540Q230 528 262 590L390 800L760 800Q830 800 860 850L905 940Q915 985 865 985Q838 985 820 955L790 905L380 905Q330 905 300 860Z", "#0f8796") + path("M178 575Q215 560 245 612L372 826Q386 848 420 848L770 848", stroke="#4fb6c1", width=12) + rect(118, 500, 130, 86, "#0b6f7d", 40, 'transform="rotate(-28 183 543)"'), 'filter="url(#sh)"') + rect(430, 742, 220, 30, "#075e6b", 15)
	tray = path("M640 905L700 660", stroke="#a9c0c4", width=14) + rect(600, 640, 240, 22, "#ffffff", 11, 'filter="url(#ss)"') + "".join(rect(630 + i * 42, 612, 8, 30, "#8aa5aa", 4) for i in range(4))
	room = wall + win + cab + lamp + chair + tray

	care = rect(0, 0, 1200, 900, "#fbe3d8") + circle(600, 470, 340, "#ffffff", 'opacity=".55"')
	brush = lambda c: rect(-13, -250, 26, 470, c, 13) + rect(-20, -330, 40, 110, c, 14) + "".join(rect(20, -322 + i * 19, 40, 13, "#ffffff" if i % 2 else "#bfe3ee", 4) for i in range(5)) + rect(-5, -60, 10, 220, "#ffffff", 5, 'opacity=".35"')  # noqa: E731
	glass = path("M-85 -150L85 -150L66 150L-66 150Z", "#cfe9ee", extra='opacity=".9"') + path("M-76 -20L76 -20L66 150L-66 150Z", "#8fcbd6") + path("M-60 -130L-46 130", stroke="#fff", width=9, extra='opacity=".7"')
	paste = path("M-70 -200L70 -200L52 120L-52 120Z", "#075e6b") + rect(-78, -222, 156, 26, "#0b4e59", 6) + rect(-34, 120, 68, 58, "#f5c05a", 8) + path("M-40 -60Q0 20 40 -60", stroke="#ffffff", width=14) + rect(-44, -130, 88, 14, "#8fcbd6", 7)
	care += at(group(paste, 'filter="url(#sh)"'), 340, 470, -14) + at(group(brush("#f08a6b"), 'filter="url(#sh)"'), 560, 480, 12) + at(group(brush("#0f8796"), 'filter="url(#sh)"'), 690, 480, 24) + at(group(glass, 'filter="url(#sh)"'), 900, 520) + at(leaf(120, "#2f7d63"), 1030, 300, 40) + at(leaf(90, "#68b38f"), 1010, 320, -10)

	desk = rect(0, 0, 1200, 900, "#e9f4f5") + rect(0, 700, 1200, 200, "#f1e6d8") + circle(600, 300, 170, "#ffffff") + path("M520 285Q600 400 680 285", stroke="#0f8796", width=24) + circle(545, 235, 13, "#0f8796") + circle(655, 235, 13, "#0f8796")
	desk += "".join(path(f"M{x} 0L{x} 100", stroke="#9fb9bd", width=5) + path(f"M{x-60} 160Q{x-55} 100 {x} 98Q{x+55} 100 {x+60} 160Z", "#f5c05a") for x in (270, 930)) + rect(190, 540, 820, 240, "#ffffff", 34, 'filter="url(#sh)"') + "".join(rect(232 + i * 62, 585, 30, 160, "#d3e9ec", 15) for i in range(12)) + rect(165, 515, 870, 40, "#0f8796", 20) + at(rect(-100, -130, 200, 126, "#2a4247", 12) + rect(-88, -118, 176, 100, "#bfe3ee", 6) + rect(-12, -6, 24, 24, "#2a4247"), 780, 500) + at(plant("#f08a6b", "#2f7d63", "#68b38f", 0.7), 360, 445) + at(plant("#075e6b", "#2f7d63", "#68b38f", 1.25), 1110, 700)
	return {"treatment-room": (1200, 1200, room), "daily-care": (1200, 900, care), "reception": (1200, 900, desk)}


# ---------------------------------------------------------------- Ledger
def ledger():
	page = lambda b, w=430, h=560: rect(-w / 2, -h / 2, w, h, "#ffffff", 6, 'filter="url(#sh)"') + b  # noqa: E731
	bars = "".join(rect(-165 + i * 56, 130 - v, 34, v, "#263e80" if i != 4 else "#e0a526", 3) for i, v in enumerate([70, 110, 95, 150, 205, 170])) + rect(-175, 132, 350, 3, "#8b93aa")
	rows = "".join(rect(-175, 165 + i * 26, 190, 8, "#c4cada", 4) + rect(115, 165 + i * 26, 60, 8, "#263e80", 4) for i in range(4))
	table = "".join(rect(-175, -170 + i * 48, 350, 40, "#eef1f8" if i % 2 else "#ffffff", 3) + rect(-163, -154 + i * 48, [130, 160, 110, 145, 120, 150, 100][i], 9, "#9aa3ba", 4) + rect(40, -154 + i * 48, 46, 9, "#c4cada", 4) + rect(112, -154 + i * 48, 52, 9, "#263e80", 4) for i in range(7))
	donut = "".join(f'<circle r="74" fill="none" stroke="{c}" stroke-width="38" stroke-dasharray="{ln} 465" stroke-dashoffset="{-o}" transform="rotate(-90)"/>' for c, ln, o in [("#263e80", 220, 0), ("#6d86cf", 130, 220), ("#e0a526", 115, 350)])
	bg = rect(0, 0, 1400, 1000, "#e6eaf5") + "".join(path(f"M{x} 0L{x} 1000", stroke="#cfd7ea", width=1.5) for x in range(0, 1400, 50)) + "".join(path(f"M0 {y}L1400 {y}", stroke="#cfd7ea", width=1.5) for y in range(0, 1000, 50))
	calc = rect(-110, -165, 220, 330, "#1b2747", 18, 'filter="url(#sh)"') + rect(-88, -142, 176, 66, "#cfe0c9", 6) + "".join(rect(-88 + c * 47, -52 + r * 50, 36, 36, "#e0a526" if (c, r) == (3, 3) else "#42537f", 8) for r in range(4) for c in range(4))
	reports = bg + at(page(rect(-175, -240, 170, 18, "#1b2747", 3) + table), 420, 520, -7) + at(page(rect(-175, -240, 210, 18, "#1b2747", 3) + rect(-175, -208, 120, 10, "#9aa3ba", 4) + bars + rows, 430, 620), 800, 500, 3) + at(rect(-150, -150, 300, 300, "#ffffff", 6, 'filter="url(#sh)"') + group(donut), 1150, 300, 8) + at(calc, 1160, 730, -6) + at(rect(-9, -210, 18, 380, "#e0a526", 4) + path("M-9 170L9 170L0 205Z", "#f3dfb0") + rect(-9, -230, 18, 24, "#c46a5a", 4), 600, 860, 74, 1, 'filter="url(#ss)"')

	rnd = random.Random(3)
	slip = lambda h: path(f"M-70 {-h/2}L70 {-h/2}L70 {h/2}" + "".join(f"L{70 - (i+1)*14} {h/2 - (10 if i % 2 == 0 else 0)}" for i in range(10)) + "Z", "#ffffff", extra='filter="url(#ss)"') + rect(-46, -h / 2 + 22, 92, 10, "#1b2747", 3) + "".join(rect(-46, -h / 2 + 52 + i * 24, rnd.choice([40, 52, 60]), 7, "#b5bccd", 3) + rect(24, -h / 2 + 52 + i * 24, 24, 7, "#6d86cf", 3) for i in range(int((h - 90) / 24)))  # noqa: E731
	tidy = rect(0, 0, 1200, 900, "#263e80") + rect(620, 0, 580, 900, "#e6eaf5") + at(slip(250), 150, 210, -18) + at(slip(300), 330, 330, 14) + at(slip(220), 170, 560, 22) + at(slip(260), 420, 640, -12) + at(slip(200), 480, 180, -30) + path("M540 450L690 450M648 408L692 450L648 492", stroke="#e0a526", width=18)
	tidy += at(rect(-170, -260, 340, 520, "#1b2747", 14, 'filter="url(#sh)"') + rect(-150, -250, 330, 500, "#ffffff", 8) + "".join(rect(-120, -190 + i * 52, 200, 12, "#9aa3ba", 5) + rect(110, -190 + i * 52, 44, 12, "#263e80", 5) for i in range(7)) + rect(-120, 190, 274, 30, "#e0a526", 6) + "".join(rect(178, -220 + i * 90, 34, 62, c, 5) for i, c in enumerate(["#6d86cf", "#e0a526", "#263e80"])), 930, 450)
	return {"reports": (1400, 1000, reports), "receipts-to-records": (1200, 900, tidy)}


# ---------------------------------------------------------------- Nocturne
def plate(body, rim="#3a3633", well="#2b2826", edge="#e7bd86"):
	return circle(0, 0, 330, rim, 'filter="url(#sh)"') + circle(0, 0, 322, "none", f'stroke="{edge}" stroke-width="3" opacity=".8"') + circle(0, 0, 232, well) + circle(0, 0, 232, "none", 'stroke="#00000055" stroke-width="8"') + path("M-290 -90A305 305 0 0 1 -90 -290", stroke="#ffffff", width=10, extra='opacity=".12"') + body


def herb(n, r, seed=1, colours=("#6f9a5b", "#8fb56e", "#4f7a45")):
	rnd = random.Random(seed)
	return "".join(at(leaf(rnd.randint(30, 52), rnd.choice(colours)), x * rnd.uniform(0.4, 1), y * rnd.uniform(0.4, 1), rnd.randint(0, 360)) for x, y, _a in ring(n, r))


def dots(n, r, c, seed, lo=6, hi=14):
	rnd = random.Random(seed)
	return "".join(circle(round(x * rnd.uniform(0.85, 1.1)), round(y * rnd.uniform(0.85, 1.1)), rnd.randint(lo, hi), c) for x, y, _a in ring(n, r))


def nocturne():
	cloth = lambda w, h: rect(0, 0, w, h, "#1b1918") + rect(0, 0, w, h, "#000", 0, 'filter="url(#wood)" opacity=".5"') + circle(w * 0.25, h * 0.15, w * 0.35, "#e7bd86", 'opacity=".16" filter="url(#blur)"')  # noqa: E731
	beet = "".join(at(circle(0, 0, 62, c) + circle(0, 0, 44, "none", 'stroke="#ffffff33" stroke-width="5"') + circle(0, 0, 22, "none", 'stroke="#ffffff33" stroke-width="5"'), x, y) for x, y, c in [(-90, -50, "#8e2547"), (10, -95, "#d9822b"), (95, -20, "#8e2547"), (40, 80, "#a8325a"), (-70, 75, "#d9822b")]) + "".join(circle(x, y, 20, "#f7f0e2") for x, y in [(-15, -10), (70, 35), (-120, 20), (-10, 135)]) + herb(9, 130, 3)
	soup = circle(0, 0, 205, "#d98a35") + path("M-130 20C-90 -110 90 -120 120 -10S-20 120 -60 50S40 -40 60 10", stroke="#f8e3b8", width=16, extra='opacity=".9"') + dots(9, 90, "#5b7d3f", 4, 5, 9) + herb(4, 50, 8)
	fish = group(path("M-170 -20Q-60 -120 110 -70Q190 -40 170 20Q150 75 20 72Q-120 75 -170 -20Z", "#e58f6c") + "".join(path(f"M{-120+i*52} {-48+abs(i-2)*6}Q{-90+i*52} 10 {-115+i*52} 56", stroke="#f6c3a6", width=8) for i in range(5)), 'filter="url(#ss)" transform="rotate(-14)"') + "".join(at(rect(-9, -95, 18, 165, "#6f9a5b", 9) + path("M-9 -95L0 -130L9 -95Z", "#8fb56e"), 60 + i * 30, 120, -62 + i * 7) for i in range(4)) + at(circle(0, 0, 44, "#f2d25b") + circle(0, 0, 34, "#fbeeaa") + "".join(path(f"M0 0L{x:.0f} {y:.0f}", stroke="#f2d25b", width=4) for x, y, _ in ring(8, 32)), -120, 110)
	lamb = "".join(at(rect(-9, -150, 18, 130, "#eadcc4", 9) + ellipse(0, 20, 62, 54, "#6b3326") + ellipse(0, 22, 42, 36, "#a9473d") + ellipse(-8, 14, 20, 15, "#c96a5d"), x, y, r) for x, y, r in [(-85, 10, -24), (0, -12, 2), (85, 12, 26)]) + path("M-190 90Q-60 170 180 80", stroke="#4a1f1a", width=24, extra='opacity=".85"') + dots(7, 165, "#d9b04a", 6, 10, 16) + herb(5, 90, 11)
	tart = group(circle(0, 0, 150, "#b97b3d") + circle(0, 0, 130, "#3b211a"), 'filter="url(#ss)"') + "".join(at(circle(0, 0, 17, "#b2283f") + circle(-5, -5, 5, "#e88a98"), x, y) for x, y, _ in ring(9, 88)) + "".join(rect(-34 + i * 24, -32 + i * 20, 44, 9, "#e7bd86", 2, f'transform="rotate({i*35})"') for i in range(3)) + at(ellipse(0, 0, 50, 36, "#fbf3e3"), 168, 108, -24)
	pear = group(path("M0 -165C48 -165 44 -90 74 -40C110 20 92 120 0 122C-92 120 -110 20 -74 -40C-44 -90 -48 -165 0 -165Z", "#a5324a") + path("M-40 -30C-66 20 -56 70 -28 90", stroke="#e08a99", width=12, extra='opacity=".7"'), 'filter="url(#ss)" transform="translate(-35 20)"') + path("M-35 -142Q-30 -185 -8 -200", stroke="#5a3a22", width=9) + at(leaf(60, "#6f9a5b"), -20, -178, 70) + at(circle(0, 0, 62, "#fbf3e3") + path("M-35 -14Q0 -50 34 -12", stroke="#e9d9ba", width=8), 120, 70) + dots(12, 185, "#c98f4a", 9, 7, 13)
	out = {}
	for name, body in {"beetroot": beet, "squash-soup": soup, "river-fish": fish, "lamb": lamb, "chocolate-tart": tart, "poached-pear": pear}.items():
		cutlery = at(rect(-9, -60, 18, 320, "#c9a16a", 9) + "".join(rect(-27 + i * 15, -190, 8, 110, "#c9a16a", 4) for i in range(4)) + rect(-27, -100, 53, 46, "#c9a16a", 20), 115, 590) + at(path("M-14 -190Q34 -180 16 40L-14 40Z", "#c9a16a") + rect(-14, 30, 26, 230, "#c9a16a", 12), 1085, 590)
		out[name] = (1200, 1200, cloth(1200, 1200) + group(cutlery, 'filter="url(#ss)"') + at(plate(body), 600, 600, 0, 1.18))
	candle = circle(0, -100, 150, "#ffcf7a", 'opacity=".5" filter="url(#blur)"') + rect(-36, -60, 72, 180, "#f3e6cd", 8) + path("M0 -66Q-26 -104 0 -160Q26 -104 0 -66Z", "#ffb948") + path("M0 -72Q-11 -96 0 -126Q11 -96 0 -72Z", "#fff3cf")
	wine = path("M-64 -210Q-76 -70 0 -60Q76 -70 64 -210Z", "#ffffff", extra='opacity=".16"') + path("M-70 -140Q-66 -66 0 -62Q66 -66 70 -140Z", "#7c1f33") + rect(-5, -62, 10, 130, "#ffffff", 0, 'opacity=".35"') + ellipse(0, 70, 56, 10, "#ffffff", 'opacity=".35"') + path("M-48 -196Q-54 -130 -36 -96", stroke="#fff", width=6, extra='opacity=".5"')
	out["evening-table"] = (1400, 1000, cloth(1400, 1000) + at(plate(lamb), 640, 540, 0, 1.15) + at(group(plate(soup, "#47413d"), ""), 1180, 250, 0, 0.55) + at(candle, 190, 300, 0, 1.15) + at(wine, 1200, 780, 0, 1.25) + at(rect(-10, -190, 20, 430, "#c9a16a", 10, 'filter="url(#ss)"'), 190, 720))
	stars = "".join(circle(random.Random(i).randint(470, 930), random.Random(i + 90).randint(110, 420), random.Random(i).choice([2, 3, 4]), "#f4e4c6") for i in range(34))
	room = rect(0, 0, 1400, 1000, "#2a2523") + rect(0, 760, 1400, 240, "#181514") + rect(440, 80, 520, 560, "#8a6a45", 260) + rect(456, 96, 488, 544, "#16233a", 244) + stars + circle(800, 240, 52, "#f7ecd0") + path("M456 560L560 500L640 540L760 470L860 530L944 500L944 640L456 640Z", "#0d1626") + rect(694, 96, 10, 544, "#8a6a45")
	room += "".join(path(f"M{x} 0L{x} {h}", stroke="#8a6a45", width=5) + circle(x, h + 90, 120, "#ffca73", 'opacity=".3" filter="url(#blur)"') + path(f"M{x-70} {h+70}Q{x-60} {h} {x} {h}Q{x+60} {h} {x+70} {h+70}Z", "#e7bd86") for x, h in [(220, 190), (1180, 190)])
	table = lambda x: at(path("M-190 0L190 0L160 210L-160 210Z", "#efe4d2") + path("M-190 0L190 0L186 30L-186 30Z", "#ffffff") + at(candle, 0, -58, 0, 0.45) + at(wine, -100, -36, 0, 0.5) + at(wine, 100, -36, 0, 0.5) + "".join(at(rect(-60, -190, 120, 190, "#6b2f38", 34) + rect(-70, -30, 140, 46, "#57252d", 16) + rect(-58, 10, 12, 150, "#1b1210") + rect(46, 10, 12, 150, "#1b1210"), d, 60) for d in (-290, 290)), x, 690)  # noqa: E731
	out["dining-room"] = (1400, 1000, room + table(700))
	out["kitchen"] = (1400, 1000, rect(0, 0, 1400, 1000, "#211d1b") + "".join(rect(x, y, 128, 62, "#2d2826", 4) for y in range(20, 560, 70) for x in range(-60 + (y // 70 % 2) * 66, 1400, 136)) + rect(0, 760, 1400, 240, "#3d3936") + rect(0, 748, 1400, 16, "#6b645f") + circle(700, 620, 300, "#ff9a3c", 'opacity=".38" filter="url(#blur)"') + "".join(at(path("M0 0C-60 -60 -20 -110 -30 -190C30 -150 20 -110 40 -100C50 -120 46 -140 44 -150C90 -90 70 -30 30 0Z", c), x, y, 0, s) for x, y, c, s in [(560, 560, "#f0762b", 1.3), (660, 540, "#ffb13d", 1.6), (790, 560, "#f0762b", 1.4), (700, 560, "#ffe08a", 0.9)]) + group(path("M410 560L950 560Q930 700 820 704L540 704Q430 700 410 560Z", "#14110f") + rect(935, 566, 330, 30, "#14110f", 15) + rect(410, 552, 540, 16, "#57504b", 8), 'filter="url(#sh)"') + "".join(path(f"M{560+i*60} 744Q{545+i*60} 720 {560+i*60} 704Q{575+i*60} 720 {560+i*60} 744", "#5aa7e8") for i in range(5)) + "".join(rect(150 + i * 90, 70, 10, 150 + i * 14, "#c9a16a", 5) + circle(155 + i * 90, 250 + i * 14, 34 - i * 3, "#c9a16a") for i in range(4)))
	return out


# ---------------------------------------------------------------- Crumb
def croissant():
	seg = [(-205, 62, 46, 58, -52), (-140, 0, 62, 88, -34), (-55, -38, 74, 108, -12), (45, -40, 76, 110, 10), (135, -2, 62, 90, 33), (203, 60, 44, 58, 52)]
	out = "".join(at(ellipse(0, 0, rx, ry, c) + path(f"M{-rx*.55:.0f} {-ry*.55:.0f}Q0 {-ry*.95:.0f} {rx*.5:.0f} {-ry*.6:.0f}", stroke="#f3c987", width=11, extra='opacity=".8"') + path(f"M{-rx*.6:.0f} {ry*.25:.0f}Q0 {ry*.02:.0f} {rx*.6:.0f} {ry*.2:.0f}", stroke="#9a5520", width=6, extra='opacity=".55"'), x, y, r) for (x, y, rx, ry, r), c in zip(seg, ["#b8692b", "#c97a34", "#d98d41", "#d98d41", "#c97a34", "#b8692b"]))
	return group(out, 'filter="url(#sh)"')


def boule():
	flour = "".join(path(f"M{-150+i*50} {-170+abs(i-3)*24}Q{-130+i*50} 0 {-150+i*50} {170-abs(i-3)*24}", stroke="#f6e3c2", width=9, extra='opacity=".5"') for i in range(7))
	return group(circle(0, 0, 215, "#8a4b22") + circle(0, 0, 205, "#b26b31") + circle(-20, -24, 165, "#c98243", 'filter="url(#b8)"') + flour + path("M-120 90Q-10 -10 110 -110", stroke="#f0cf97", width=34) + path("M-120 90Q-10 -10 110 -110", stroke="#8a4b22", width=6) + "".join(at(leaf(64, "#f0cf97", "#8a4b22"), x, y, r) for x, y, r in [(-60, 20, -80), (0, -34, -80), (-20, 40, 150), (46, -8, 150)]), 'filter="url(#sh)"')


def roll():
	return group(circle(0, 0, 190, "#a95f2a") + circle(0, 0, 176, "#d9964f") + path("M0 0C30 -30 62 6 36 42C4 84 -64 62 -72 2C-82 -78 10 -122 84 -84C160 -40 150 70 84 116C10 160 -100 140 -136 50", stroke="#7a3b17", width=22) + "".join(path(f"M{-145+abs(i-2)*26} {-92+i*46}Q-40 {-122+i*46} 20 {-88+i*46}T{145-abs(i-2)*26} {-96+i*46}", stroke="#fffaf0", width=13, extra='opacity=".92"') for i in range(5)), 'filter="url(#sh)"')


def berry_tart():
	return group("".join(circle(x, y, 26, "#c98243") for x, y, _ in ring(22, 176)) + circle(0, 0, 176, "#d9964f") + circle(0, 0, 148, "#fbeecb") + "".join(circle(x, y, 30, c) + circle(x - 8, y - 9, 8, "#ffffff", 'opacity=".5"') for (x, y, _), c in zip([*ring(11, 108), *ring(6, 52, 20), (0, 0, 0)], ["#b2283f", "#3f4f8f", "#b2283f", "#d8475c", "#3f4f8f"] * 4)) + at(leaf(54, "#6f9a5b"), 24, 30, 60) + at(leaf(46, "#8fb56e"), -20, 24, -50), 'filter="url(#sh)"')


def coffee(cup="#fffaf3", saucer="#87412e"):
	return group(circle(0, 0, 215, saucer) + circle(0, 0, 200, "none", 'stroke="#ffffff33" stroke-width="5"') + path("M120 -20Q230 -40 224 30Q216 84 118 46", stroke=cup, width=28) + circle(0, 0, 146, cup) + circle(0, 0, 124, "#8b5228") + path("M0 78C-76 30 -70 -44 -24 -40C-8 -38 0 -22 0 -16C0 -22 8 -38 24 -40C70 -44 76 30 0 78Z", "#f6e3c2") + path("M0 50C-40 22 -38 -14 -16 -14C-4 -12 0 0 0 4C0 0 4 -12 16 -14C38 -14 40 22 0 50Z", "#b9783f"), 'filter="url(#sh)"')


def baguettes():
	one = rect(-46, -300, 92, 600, "#b26b31", 46) + rect(-34, -286, 60, 570, "#cf8c48", 32, 'filter="url(#b8)"') + "".join(path(f"M-28 {-210+i*92}Q6 {-234+i*92} 32 {-258+i*92}", stroke="#f3d9a8", width=20) for i in range(6))
	return group(at(one, -90, 0, -14), 'filter="url(#sh)"') + group(at(one, 40, 0, 4), 'filter="url(#sh)"') + group(at(one, 150, 20, 19), 'filter="url(#sh)"') + at(rect(-205, -46, 430, 92, "#f5ead8", 4) + rect(-205, -28, 430, 8, "#87412e") + rect(-205, 20, 430, 8, "#87412e"), 20, 60, 4)


def crumb():
	rnd = random.Random(5)
	top = lambda w, h, c: rect(0, 0, w, h, c) + "".join(circle(rnd.randint(0, w), rnd.randint(0, h), rnd.choice([2, 3, 4, 6]), "#fffdf8", 'opacity=".8"') for _ in range(90))  # noqa: E731
	out = {n: (1200, 1200, top(1200, 1200, bg) + circle(600, 600, 430, board) + circle(600, 600, 408, "none", 'stroke="#ffffff55" stroke-width="4"') + at(b, 600, 600, 0, s)) for n, b, bg, board, s in [("croissant", croissant(), "#f2dccb", "#fbf3e8", 1.35), ("sourdough", boule(), "#e6d3bd", "#f6ead9", 1.5), ("cinnamon-roll", roll(), "#f0cfc0", "#fbf3e8", 1.6), ("berry-tart", berry_tart(), "#dfe3d0", "#fbf3e8", 1.5), ("coffee", coffee(), "#ead9c8", "#f6ead9", 1.45), ("baguettes", baguettes(), "#f3e3c6", "#fbf3e8", 1.15)]}
	wood = rect(0, 0, 1400, 1000, "#c99d6d") + "".join(rect(0, y, 1400, 4, "#8f6338", 0, 'opacity=".5"') for y in range(160, 1000, 168)) + rect(0, 0, 1400, 1000, "#5a3517", 0, 'filter="url(#wood)" opacity=".5"')
	half = path("M-330 130C-370 -60 -240 -190 0 -192C240 -190 370 -60 330 130Q0 172 -330 130Z", "#8a4b22") + path("M-302 108C-334 -46 -216 -160 0 -162C216 -160 334 -46 302 108Q0 146 -302 108Z", "#f8e9cb") + "".join(ellipse(x, y, a, b, "#e2c795") for x, y, a, b in [(-200, 20, 34, 20), (-110, -60, 26, 32), (-20, 30, 44, 24), (70, -70, 36, 22), (160, 10, 30, 36), (230, 60, 22, 14), (-240, 76, 20, 12), (-60, 92, 30, 12), (110, 88, 34, 14), (-170, -40, 16, 12), (20, -116, 20, 12)])
	out["open-loaf"] = (1400, 1000, wood + at(rect(-520, -300, 1040, 600, "#a8713f", 40, 'filter="url(#sh)"') + circle(465, 0, 22, "#6d4522"), 700, 520) + at(group(half, 'filter="url(#sh)"'), 660, 540, -3, 1.15) + "".join(circle(rnd.randint(250, 1100), rnd.randint(700, 790), rnd.randint(3, 8), "#e2c795") for _ in range(26)))
	bricks = "".join(rect(x, y, 150, 62, rnd.choice(["#a65a42", "#98503a", "#b0664c"]), 5) for y in range(0, 1000, 70) for x in range(-80 + (y // 70 % 2) * 78, 1400, 158))
	out["oven"] = (1400, 1000, rect(0, 0, 1400, 1000, "#7d3f2e") + bricks + path("M330 800L330 520Q330 200 700 200Q1070 200 1070 520L1070 800Z", "#5a2b1f") + path("M380 800L380 530Q380 250 700 250Q1020 250 1020 530L1020 800Z", "#1f0f0a") + circle(700, 620, 240, "#ff9a3c", 'opacity=".65" filter="url(#blur)"') + "".join(at(path("M0 0C-60 -60 -20 -110 -30 -190C30 -150 20 -110 40 -100C50 -120 46 -140 44 -150C90 -90 70 -30 30 0Z", c), x, 690, 0, s) for x, c, s in [(480, "#f0762b", 1), (560, "#ffb13d", 1.25), (880, "#f0762b", 1.05), (800, "#ffb13d", 1.2)]) + rect(300, 796, 800, 50, "#d9b894", 6) + "".join(at(boule(), x, 730, 0, 0.42) for x in (560, 700, 840)) + group(rect(676, 830, 48, 200, "#c99d6d") , ""))
	return out


if __name__ == "__main__":
	for name, draw in {"verdict": verdict, "dentara": dentara, "ledger": ledger, "nocturne": nocturne, "crumb": crumb}.items():
		save(name, draw())
