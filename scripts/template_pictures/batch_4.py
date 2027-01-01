"""Pictures for Nimble, Uptime, Signal, Exposure and Vow. Usage: python3 scripts/template_pictures/batch_4.py [name]"""

from objects import *
from common import save
import sys

W, H = 1200, 900


def nimble():
	p, s2 = "#483bc4", "#ecebfb"
	out = {}
	win = lambda w, h, body: g(rect(-w / 2, -h / 2, w, h + 34, "#ffffff", 16), SH) + rect(-w / 2, -h / 2, w, 34, "#e3e1f6", 16) + rect(-w / 2, -h / 2 + 18, w, 16, "#e3e1f6") + "".join(circle(-w / 2 + 24 + i * 22, -h / 2 + 17, 6, c) for i, c in enumerate(("#f2716b", "#f2c04f", "#57b894"))) + f'<svg x="{-w/2}" y="{-h/2+34}" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>'  # noqa: E731
	out["board"] = (1600, 800, rect(0, 0, 1600, 800, "#dcd9f8") + circle(260, 700, 300, "#cbc6f4") + circle(1420, 120, 260, "#cbc6f4") + at(win(1000, 560, cards(1000, 560, p, s2, seed=5)), 760, 400) + at(win(330, 280, cards(330, 280, p, s2, kind="chart", seed=3)), 1330, 560) + at(g(rect(-130, -46, 260, 92, "#ffffff", 16), SH) + circle(-86, 0, 24, "#57b894") + path("M-97 0L-89 9L-74 -9", stroke="#fff", width=6) + rect(-48, -18, 130, 12, "#3b3a5a", 4) + rect(-48, 6, 90, 9, "#b9b7d6", 4), 200, 250))
	for name, kind, seed, bg in (("workflows", "list", 2, "#e6e4fb"), ("collaboration", "board", 8, "#d9efe6"), ("reporting", "chart", 4, "#fbe8d3")):
		extra = {"workflows": "", "collaboration": "".join(at(g(circle(0, 0, 44, c) + circle(0, -12, 15, "#fff") + path("M-25 24Q0 -12 25 24Z", "#fff")), x, y) for x, y, c in ((190, 250, "#57b894"), (1010, 330, "#f2a65a"), (980, 690, p))), "reporting": ""}[name]
		out[name] = (W, H, rect(0, 0, W, H, bg) + at(win(800, 560, cards(800, 560, p, s2, seed=seed, kind=kind)), 600, 440) + extra)
	out["phone-app"] = (W, H, backdrop(W, H, "#dcd9f8", "#ecebfb") + at(g(phone(1.45, rect(0, 0, 220, 440, "#ffffff") + rect(0, 0, 220, 120, p) + rect(18, 52, 110, 15, "#fff", 4) + rect(18, 80, 70, 9, "#c5bff2", 4) + "".join(rect(16, 138 + i * 72, 188, 60, s2, 10) + circle(42, 168 + i * 72, 14, ["#57b894", "#f2a65a", p, "#57b894"][i]) + rect(66, 156 + i * 72, 100, 10, "#3b3a5a", 4) + rect(66, 176 + i * 72, 66, 8, "#b9b7d6", 4) for i in range(4)))), 600, 790, 5))
	return out


def uptime():
	c, bg = "#50d5e0", "#111d27"
	grid = lambda w=W, h=H: rect(0, 0, w, h, "#16242f") + "".join(line(x, 0, x, h, "#1d303d", 2) for x in range(0, w, 60)) + "".join(line(0, y, w, y, "#1d303d", 2) for y in range(0, h, 60)) + glow(w * 0.5, h * 0.4, 320, c, 0.14)  # noqa: E731
	out = {}
	out["racks"] = (1400, 1000, grid(1400, 1000) + poly([(0, 860), (1400, 860), (1400, 1000), (0, 1000)], "#0c151d") + "".join(at(server(270, 700, 12, k, c, i), 90 + i * 318, 160) for i, k in enumerate(("#22323e", "#1b2a35", "#22323e", "#1b2a35"))) + path("M225 160Q225 70 400 70L1180 70Q1180 70 1180 160M543 160L543 70M861 160L861 70", stroke=c, width=7, extra='opacity=".75"'))
	out["support-desk"] = (W, H, grid() + rect(0, 690, W, 210, "#22323e") + at(monitor(1.05, rect(0, 0, 600, 372, "#0f1a23") + "".join(rect(24 + i * 190, 24, 172, 90, "#1b2a35", 8) + circle(54 + i * 190, 68, 15, k) + rect(82 + i * 190, 50, 80, 10, "#8fb3bd", 3) + rect(82 + i * 190, 72, 52, 14, "#ffffff", 3) for i, k in enumerate((c, c, "#f2b84b"))) + path("M24 300L90 250L150 270L220 200L300 240L380 170L450 210L576 150", stroke=c, width=6) + rect(24, 330, 552, 3, "#2f4552"), "#0a1219"), 540, 700) + at(rect(-170, -14, 340, 24, "#0a1219", 6), 540, 760) + at(path("M-70 -70A70 70 0 0 1 70 -70", stroke="#e9f4f6", width=14) + rect(-88, -80, 34, 66, c, 14) + rect(54, -80, 34, 66, c, 14) + path("M-70 -16Q-70 24 -10 26", stroke="#e9f4f6", width=8) + circle(-4, 26, 11, c), 980, 740) + at(cup("#e9f4f6", c), 190, 750, 0, 0.9))
	nodes = [(600, 430, 74), (270, 240, 48), (930, 230, 48), (230, 640, 48), (960, 650, 48), (600, 160, 40), (600, 740, 40)]
	out["network"] = (W, H, grid() + "".join(line(600, 430, x, y, c, 5) for x, y, _ in nodes[1:]) + line(270, 240, 600, 160, "#35616d", 4) + line(930, 230, 600, 160, "#35616d", 4) + line(230, 640, 600, 740, "#35616d", 4) + line(960, 650, 600, 740, "#35616d", 4) + "".join(g(circle(x, y, r, "#1b2a35", f'stroke="{c}" stroke-width="5"')) for x, y, r in nodes) + at(rect(-36, -30, 72, 18, c, 4) + rect(-36, -6, 72, 18, c, 4) + rect(-36, 18, 72, 18, c, 4), 600, 426) + "".join(at(rect(-24, -18, 48, 32, "#e9f4f6", 4) + rect(-32, 16, 64, 6, "#e9f4f6", 3), x, y) for x, y, _ in nodes[1:5]) + "".join(circle(x, y, 13, "#f2b84b") for x, y, _ in nodes[5:]))
	out["security"] = (W, H, grid() + "".join(circle(600, 450, r, "none", f'stroke="{c}" stroke-width="3" opacity="{o}"') for r, o in ((210, 0.6), (290, 0.35), (370, 0.18))) + at(g(shield(1.35, c, "#37aab5", bg), SH), 600, 455) + at(lock(0.5, "#22323e", "#8fb3bd"), 250, 480) + at(lock(0.5, "#22323e", "#8fb3bd"), 950, 480))
	return out


def signal():
	m, o, y, k = "#a52a64", "#f0743e", "#f7c548", "#2a1a22"
	horn = poly([(-60, -44), (150, -130), (150, 130), (-60, 44)], m) + rect(-120, -46, 66, 92, k, 12) + ellipse(150, 0, 30, 130, "#8a1f51") + path("M-90 46L-64 140L-22 140L-36 44Z", k) + "".join(path(f"M{205+i*36} {-60-i*22}Q{235+i*40} 0 {205+i*36} {60+i*22}", stroke=c, width=13) for i, c in enumerate((o, y, m)))
	note = lambda c, x, yy, r, body="", w=170, h=170: at(g(rect(-w / 2, -h / 2, w, h, c, 3)) + body, x, yy, r)  # noqa: E731
	out = {}
	out["planning"] = (1600, 900, rect(0, 0, 1600, 900, "#fbd9c4") + at(g(rect(-640, -350, 1280, 700, "#fffaf4", 8), SH), 800, 450) + note(y, 330, 280, -5, rect(-54, -44, 90, 12, k, 3) + rect(-54, -18, 108, 8, "#8a6f2a", 3) + rect(-54, 2, 70, 8, "#8a6f2a", 3)) + note("#f6b3c8", 560, 300, 4, circle(0, 0, 40, "none", f'stroke="{m}" stroke-width="10"') + circle(0, 0, 12, m)) + note("#bfe3d4", 330, 560, 3, path("M-50 40L-20 0L10 20L50 -40", stroke="#2f7d63", width=10)) + note(o, 560, 580, -4, rect(-50, -38, 100, 76, "#ffffff", 4) + poly([(-14, -20), (-14, 20), (22, 0)], o)) + path("M660 300Q760 300 800 380M660 580Q760 570 800 500", stroke=k, width=5, extra='stroke-dasharray="14 12"') + at(g(horn, SS), 1000, 440, -10, 1.15) + at(g(pencil(240, m)), 1330, 690, 50) + at(g(pencil(220, y)), 1290, 720, 66))
	out["strategy"] = (W, H, backdrop(W, H, "#f7c548", "#fbdc8a") + "".join(circle(560, 470, r, c) for r, c in ((260, "#ffffff"), (200, m), (140, "#ffffff"), (80, m), (28, "#ffffff"))) + at(line(0, 0, 320, -230, k, 15) + poly([(300, -250), (400, -310), (370, -190)], o), 560, 470))
	out["content"] = (W, H, rect(0, 0, W, H, "#f6b3c8") + at(g(sheet(400, 520, m, 9, True, 7)), 420, 460, -6) + at(g(rect(-170, -130, 340, 260, k, 14) + rect(-154, -114, 308, 228, o, 8) + circle(0, 0, 50, "#ffffff") + poly([(-15, -25), (-15, 25), (28, 0)], o)), 820, 340, 5) + at(g(rect(-140, -110, 280, 220, "#ffffff", 12) + circle(-96, -66, 22, y) + rect(-62, -78, 120, 11, k, 4) + rect(-62, -58, 76, 8, "#b9a5af", 4) + rect(-116, -26, 232, 11, "#b9a5af", 4) + rect(-116, 0, 180, 11, "#b9a5af", 4) + path("M-104 62C-130 40 -92 26 -84 44C-76 26 -38 40 -64 62L-84 80Z", m)), 840, 660, -5))
	out["campaigns"] = (W, H, sky(W, H, "#f0743e", "#f7c548", None, (), "#7a2450", 0.84) + at(rect(-13, -250, 26, 250, k) + rect(170, -250, 26, 250, k) + g(rect(-270, -560, 730, 320, k, 8) + rect(-252, -542, 694, 284, "#fffaf4")) + at(horn, 20, -395, -8, 0.72) + rect(250, -470, 150, 26, m, 4) + rect(250, -428, 110, 14, "#b9a5af", 4) + rect(250, -402, 130, 14, "#b9a5af", 4) + rect(250, -360, 96, 40, o, 20), 520, 756) + at(block(150, 5, 2, "#5f1c40", "#f7c548", 80, "#5f1c40", None), 1080, 756) + at(block(130, 4, 2, "#6f2249", "#f7c548", 80, "#6f2249", None), 110, 756))
	return out


def exposure():
	k = "#2b2d30"
	back = lambda c, d: rect(0, 0, W, H, "#dedcd6") + path(f"M260 0L940 0L940 560Q940 720 1060 800L140 800Q260 720 260 560Z", c) + path("M140 800L1060 800L1200 900L0 900Z", d)  # noqa: E731
	softbox = lambda: line(0, 0, 0, -520, k, 9) + line(0, -30, -60, 0, k, 8) + line(0, -30, 60, 0, k, 8) + at(rect(-100, -130, 200, 260, k, 8) + rect(-84, -114, 168, 228, "#fffdf4", 4) + glow(0, 0, 130, "#fff3cf", 0.5), 0, -560, -12)  # noqa: E731
	tripod = line(0, -330, -110, 0, k, 11) + line(0, -330, 110, 0, k, 11) + line(0, -330, 0, 0, k, 11) + at(camera(), 0, -330, 0, 0.72)
	person = path("M-150 0Q-150 -150 -52 -176L52 -176Q150 -150 150 0Z", "#5c6b73") + rect(-30, -226, 60, 70, "#c99a7c", 20) + ellipse(0, -290, 70, 84, "#d8ab8c") + path("M-82 -270Q-104 -400 0 -404Q104 -400 82 -270Q70 -340 20 -346Q-50 -340 -82 -270Z", "#3a2a22")
	out = {}
	out["session"] = (1500, 1000, rect(0, 0, 1500, 1000, "#dedcd6") + path("M430 0L1110 0L1110 620Q1110 780 1240 880L300 880Q430 780 430 620Z", "#b9b4a8") + path("M300 880L1240 880L1400 1000L140 1000Z", "#a8a397") + at(rect(-70, -130, 140, 130, "#8a6a4a", 6) + at(person, 0, -110, 0, 1.15), 770, 900) + at(softbox(), 260, 930) + at(tripod, 1260, 960, 0, 1.15))
	out["portrait"] = (W, H, rect(0, 0, W, H, "#a9a498") + circle(600, 470, 340, "#c2bdb1") + at(g(person, SH), 600, 900, 0, 1.75))
	out["product"] = (W, H, back("#e9e4da", "#d9d3c6") + at(g(rect(-170, -60, 340, 60, "#f7f4ec", 6) + rect(-90, -130, 180, 70, "#f7f4ec", 6)), 600, 770) + at(g(bottle(110, 240, "#3f4b45", "#f7f4ec", "#c9a04e")), 600, 640) + at(g(bottle(66, 130, "#c98a6a", "#f7f4ec", k)), 720, 710) + at(leaf(150, "#7d9078"), 480, 720, -30) + at(leaf(120, "#93a58c"), 470, 724, -66))
	out["event"] = (W, H, rect(0, 0, W, H, "#2a2c31") + "".join(path(f"M{-40} {80+i*70}Q600 {260+i*80} 1240 {60+i*70}", stroke="#5a5d64", width=3) + "".join(circle(x, 80 + i * 70 + (1 - ((x - 600) / 640) ** 2) * (88 + i * 6), 10, "#ffe3a0") + glow(x, 80 + i * 70 + (1 - ((x - 600) / 640) ** 2) * (88 + i * 6), 24, "#ffd27a", 0.5) for x in range(60, 1200, 100)) for i in range(2)) + at(table(760, "#efe9dd", "#8a6a4a", 200, 30) + at(bouquet(["#f3e4dd", "#e3b3a6", "#ffffff"], 9, 0.75), 0, -290) + at(candle("#efe9dd", 90), -230, -200) + at(candle("#efe9dd", 70), 240, -200) + "".join(ellipse(x, -202, 54, 9, "#ffffff") for x in (-330, 340)), 600, 860))
	out["camera"] = (W, H, backdrop(W, H, "#cfccc4", "#dedcd6") + at(g(camera(), SH), 600, 620, -4, 1.7) + "".join(at(g(rect(-80, -95, 160, 190, "#ffffff", 3) + rect(-66, -81, 132, 132, c)), x, y, r) for x, y, r, c in ((190, 690, -12, "#a9b5b0"), (1020, 700, 10, "#c9a590"))))
	return out


def vow():
	r1, r2, gr = "#e3b9a6", "#936149", "#7d8f72"
	fl = ["#f3d9cc", "#e3b9a6", "#ffffff", "#c98a72"]
	arch = path("M-240 0L-240 -330Q-240 -560 0 -560Q240 -560 240 -330L240 0", stroke="#c9a27f", width=20)
	out = {}
	out["table"] = (1200, 1200, rect(0, 0, 1200, 1200, "#f3e4d6") + at(rect(-150, -400, 300, 800, "#fbf3ec", 200), 600, 320) + rect(0, 700, 1200, 500, "#fffaf4") + path("M0 700L1200 700", stroke="#e6d3c2", width=6) + at(g(bouquet(fl, 12, 1.5), SS), 600, 520) + at(path("M-70 -130L70 -130L50 30L-50 30Z", "#c98a72"), 600, 800) + "".join(at(g(circle(0, 0, 120, "#ffffff") + circle(0, 0, 88, "none", 'stroke="#e3c9a8" stroke-width="5"') + rect(-30, -74, 60, 148, r1, 4) + at(leaf(70, gr), 0, 34)), x, 960) for x in (250, 950)) + "".join(at(candle("#ffffff", 120), x, 830) for x in (380, 820)) + "".join(at(path("M-44 -150Q-50 -60 0 -50Q50 -60 44 -150Z", "#ffffff", extra='opacity=".75"') + path("M-46 -100Q-42 -54 0 -50Q42 -54 46 -100Z", "#e9c7a3") + rect(-4, -50, 8, 80, "#e6dccf") + ellipse(0, 32, 40, 7, "#e6dccf"), x, 890) for x in (110, 1090)))
	out["ceremony"] = (W, H, sky(W, H, "#f6e3d3", "#fbf1e6", (930, 200, 54, "#fff4d9"), [(0.7, "#c5cdb2", 5)], "#aab68f", 0.8) + poly([(520, 720), (680, 720), (820, 900), (380, 900)], "#fffaf4") + at(arch + "".join(at(bouquet(fl, 6, 0.42, i), x, y) for i, (x, y) in enumerate(((-240, -300), (-215, -430), (-130, -530), (0, -562), (130, -530), (215, -430), (240, -300)))), 600, 740) + "".join(at(chair("#fffaf4", "#f3d9cc", 120), x, 850, 0, 0.8) for x in (140, 270, 930, 1060)))
	out["styling"] = (W, H, backdrop(W, H, "#ead2c3", "#f6e6da") + at(g(bouquet(fl, 14, 1.35, 7)), 520, 430) + at(path("M-50 0L50 0L26 210L-26 210Z", "#fffaf4") + rect(-40, 60, 80, 20, r2, 4), 520, 600) + at(g(rect(-110, -150, 220, 300, "#ffffff", 4) + rect(-90, -130, 180, 260, "none", 2, f'stroke="{r1}" stroke-width="4"') + rect(-50, -40, 100, 9, r2, 4) + rect(-34, -10, 68, 7, r1, 4) + at(leaf(40, gr), 0, 70)), 920, 520, 9) + at(ringj(46, "#d9b36c", "#ffffff", "#dfe9ee", 17), 880, 790) + circle(960, 800, 42, "none", 'stroke="#d9b36c" stroke-width="13"'))
	cake = "".join(rect(-w / 2, y, w, h, "#fffdf9", 8) + rect(-w / 2, y + h - 14, w, 14, r1) for w, y, h in ((300, -130, 130), (220, -240, 110), (140, -330, 90)))
	out["reception"] = (W, H, room(W, H, "#e9d5c6", "#c9a58c", 0.78, "#fbf3ec") + "".join(path(f"M{x} 0Q{x+100} 120 {x+200} 0", stroke="#fffaf4", width=26) for x in range(0, 1200, 200)) + at(table(420, "#ffffff", "#c9a58c", 210, 24) + at(g(cake), 0, -210) + at(bouquet(fl, 5, 0.36), 0, -560), 600, 850) + at(vase("#fffaf4", fl), 250, 820, 0, 1.3) + at(vase("#fffaf4", fl), 950, 820, 0, 1.3))
	out["planner"] = (W, H, wood(W, H, "#d9b899", "#6b4630", 0.3) + at(g(openbook(620, 420, "#c9b3a2", r1)), 520, 450, -4) + at(g(pencil(230, r2)), 950, 560, 24) + at(bouquet(fl, 6, 0.6, 9), 1020, 240) + at(cup("#fffaf4", r1), 1010, 800))
	return out


if __name__ == "__main__":
	sets = {f.__name__: f for f in (nimble, uptime, signal, exposure, vow)}
	for name in sys.argv[1:] or sets:
		save(name, sets[name]())
