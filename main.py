#!/usr/bin/env python3
"""Caught red-pawed: a guilty dog blames the sleeping cat.

Pure standard library. Draws a bold cartoon scene at 2x and box-downsamples
to a smooth 1024x1024 PNG written to /output/entry.png.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
IW, IH = W * SS, H * SS
buf = bytearray(IW * IH * 3)

# palette
INK = (43, 30, 26)
WALL_T = (24, 74, 66)
WALL_B = (16, 52, 48)
FLOOR = (122, 76, 44)
FLOOR_D = (96, 58, 33)
RUG = (154, 38, 42)
RUG_D = (122, 28, 34)
CREAM = (252, 244, 222)
WHITE = (255, 253, 247)
RED = (198, 40, 44)
RED_D = (150, 26, 32)
GREEN = (28, 112, 62)
GREEN_D = (18, 82, 46)
GOLD = (246, 183, 49)
DOG = (214, 154, 84)
DOG_L = (240, 196, 128)
DOG_D = (164, 104, 52)
EAR = (122, 72, 38)
PINK = (242, 150, 150)
GRAVY = (128, 74, 30)
CRAN = (176, 24, 48)
CAT = (138, 146, 158)
CAT_D = (96, 104, 118)
SILVER = (205, 212, 218)
PEA = (84, 168, 62)


def span(y, x0, x1, c):
    if y < 0 or y >= IH:
        return
    x0 = max(0, x0)
    x1 = min(IW - 1, x1)
    if x1 < x0:
        return
    i = (y * IW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x, y, w, h, c):
    x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
    for yy in range(y, y + h):
        span(yy, x, x + w - 1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, int(cx - dx), int(cx + dx), c)


def poly(pts, c):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(p)):
            x1, y1 = p[i]
            x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), c)


def line(x1, y1, x2, y2, w, c):
    x1, y1, x2, y2, w = x1 * SS, y1 * SS, x2 * SS, y2 * SS, w * SS / 2
    vx, vy = x2 - x1, y2 - y1
    L2 = vx * vx + vy * vy or 1
    for yy in range(int(min(y1, y2) - w), int(max(y1, y2) + w) + 1):
        for xx in range(int(min(x1, x2) - w), int(max(x1, x2) + w) + 1):
            t = max(0.0, min(1.0, ((xx - x1) * vx + (yy - y1) * vy) / L2))
            dx, dy = xx - (x1 + t * vx), yy - (y1 + t * vy)
            if dx * dx + dy * dy <= w * w:
                span(yy, xx, xx, c)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    steps = max(8, int(abs(a1 - a0) * 40))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], pt[0], pt[1], w, c)
        prev = pt


def star(cx, cy, r, c):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, c)


FONT = {
    "I": ["###", " # ", " # ", " # ", "###"],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  "],
    "W": ["#   #", "#   #", "# # #", "## ##", "#   #"],
    "A": [" ### ", "#   #", "#####", "#   #", "#   #"],
    "S": [" ####", "#    ", " ### ", "    #", "#### "],
    "H": ["#   #", "#   #", "#####", "#   #", "#   #"],
    "E": ["#####", "#    ", "#### ", "#    ", "#####"],
    "C": [" ####", "#    ", "#    ", "#    ", " ####"],
    "!": ["#", "#", "#", " ", "#"],
    "Z": ["#####", "   # ", "  #  ", " #   ", "#####"],
    " ": ["   "] * 5,
}


def text(s, cx, y, scale, c):
    widths = [len(FONT[ch][0]) for ch in s]
    total = (sum(widths) + len(s) - 1) * scale
    x = cx - total / 2
    for ch, gw in zip(s, widths):
        for r, row in enumerate(FONT[ch]):
            for col, px in enumerate(row):
                if px == "#":
                    rect(x + col * scale, y + r * scale, scale, scale, c)
        x += (gw + 1) * scale


def paw(cx, cy, s, c, tilt=0.0):
    ca, sa = math.cos(tilt), math.sin(tilt)

    def place(dx, dy, rx, ry):
        ellipse(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca, rx, ry, c)

    place(0, 6 * s, 15 * s, 12 * s)
    for dx, dy in ((-20, -6), (-7, -14), (7, -14), (20, -6)):
        place(dx * s, dy * s, 7 * s, 9 * s)


def background():
    for y in range(760):
        t = y / 760
        c = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t) for i in range(3))
        rect(0, y, W, 1, c)
    rect(0, 760, W, 264, FLOOR)
    for x in range(-200, 1200, 150):
        line(x, 1024, x + 90, 760, 5, FLOOR_D)
    line(0, 760, 1024, 760, 8, FLOOR_D)
    ellipse(540, 925, 470, 105, RUG_D)
    ellipse(540, 920, 440, 92, RUG)
    ellipse(540, 920, 380, 72, (170, 48, 50))
    # garland with lights across the top
    arc(512, -120, 620, 210, 0.25, math.pi - 0.25, 10, GREEN_D)
    cols = [RED, GOLD, (80, 190, 230), PINK, (140, 220, 120)]
    for i in range(17):
        a = 0.32 + i * (math.pi - 0.64) / 16
        x, y = 512 + 620 * math.cos(a), -120 + 210 * math.sin(a)
        ellipse(x, y + 14, 11, 14, cols[i % len(cols)])
        ellipse(x - 3, y + 9, 3, 4, WHITE)


def tree():
    rect(96, 690, 34, 80, (96, 58, 33))
    for i, (cy, hw) in enumerate(((650, 150), (540, 125), (435, 98), (340, 68))):
        poly([(113 - hw, cy), (113 + hw, cy), (113, cy - 190)], GREEN_D if i % 2 else GREEN)
    star(113, 132, 34, GOLD)
    orn = [(80, 300, RED), (150, 350, GOLD), (60, 430, (80, 190, 230)),
           (170, 470, PINK), (95, 520, GOLD), (185, 585, RED),
           (45, 600, PINK), (130, 640, (80, 190, 230))]
    for x, y, c in orn:
        ellipse(x, y, 13, 13, c)
        ellipse(x - 4, y - 4, 4, 4, WHITE)
    for i in range(9):  # tinsel
        x = 45 + i * 17
        ellipse(x, 470 + 55 * math.sin(i * 1.4), 5, 5, GOLD)
    # gifts
    rect(18, 790, 92, 70, RED)
    rect(56, 790, 14, 70, GOLD)
    rect(18, 818, 92, 12, GOLD)
    rect(122, 812, 76, 52, (36, 110, 160))
    rect(152, 812, 13, 52, CREAM)


def dog_body():
    # tail thumping guiltily behind the chair
    arc(252, 716, 62, 96, 2.9, 5.5, 36, DOG_D)
    ellipse(206, 648, 24, 24, DOG_L)
    # body + round, very full belly
    ellipse(452, 660, 185, 205, DOG)
    ellipse(452, 720, 150, 140, DOG_L)
    # bib with a gravy confession down the front
    poly([(368, 545), (536, 545), (575, 760), (452, 800), (330, 760)], WHITE)
    poly([(368, 545), (536, 545), (548, 610), (452, 585), (356, 610)], (238, 232, 218))
    ellipse(448, 648, 34, 42, GRAVY)
    ellipse(414, 706, 20, 15, CRAN)
    ellipse(490, 700, 15, 22, GRAVY)
    ellipse(452, 728, 12, 18, GRAVY)
    ellipse(402, 648, 11, 11, CRAN)
    arc(452, 548, 86, 34, 0.15, math.pi - 0.15, 12, RED)


def dog_head():
    # ears pinned flat back
    poly([(300, 250), (205, 330), (225, 520), (320, 545), (345, 380)], EAR)
    poly([(605, 250), (700, 330), (682, 520), (588, 545), (560, 380)], EAR)
    ellipse(452, 385, 215, 200, DOG)
    ellipse(452, 455, 150, 118, DOG_L)          # muzzle area
    ellipse(330, 430, 52, 70, (226, 170, 100))  # cheeks
    ellipse(575, 430, 52, 70, (226, 170, 100))
    # crooked Santa hat, pom-pom over one ear
    poly([(330, 235), (520, 175), (640, 265), (610, 300), (360, 295)], RED)
    poly([(520, 175), (665, 235), (700, 330), (640, 265)], RED_D)
    ellipse(700, 345, 34, 34, WHITE)
    for x in range(330, 625, 36):
        ellipse(x, 278 + 14 * math.sin(x / 60), 24, 20, WHITE)
    # raised, uneven guilty brows
    arc(378, 318, 52, 26, math.pi * 1.08, math.pi * 1.92, 13, EAR)
    arc(528, 300, 52, 26, math.pi * 1.08, math.pi * 1.92, 13, EAR)
    # whale eyes: big whites, pupils sliding toward the cat
    ellipse(382, 368, 56, 62, WHITE)
    ellipse(528, 368, 56, 62, WHITE)
    ellipse(410, 388, 21, 27, INK)
    ellipse(556, 388, 21, 27, INK)
    ellipse(417, 378, 7, 9, WHITE)
    ellipse(563, 378, 7, 9, WHITE)
    # nose + gravy moustache
    ellipse(452, 452, 46, 34, INK)
    ellipse(436, 440, 13, 9, (110, 96, 92))
    ellipse(398, 492, 34, 15, GRAVY)
    ellipse(508, 492, 34, 15, GRAVY)
    # clenched guilty grin
    poly([(368, 505), (540, 505), (528, 562), (382, 562)], WHITE)
    line(368, 505, 540, 505, 9, INK)
    line(382, 562, 528, 562, 9, INK)
    for x in range(398, 535, 34):
        line(x, 508, x - 4, 560, 5, (190, 180, 168))
    line(372, 534, 536, 534, 5, (190, 180, 168))
    # drumstick tucked behind the right ear, bone poking out
    ellipse(648, 300, 42, 58, (168, 92, 44))
    ellipse(632, 272, 24, 30, (196, 118, 58))
    line(672, 352, 706, 402, 17, CREAM)
    ellipse(712, 408, 17, 17, CREAM)
    ellipse(692, 416, 15, 15, CREAM)
    # sweat drops of pure innocence
    for x, y in ((252, 300), (228, 372), (668, 448)):
        poly([(x, y - 26), (x - 14, y + 14), (x + 14, y + 14)], (120, 205, 235))
        ellipse(x, y + 12, 14, 12, (120, 205, 235))


def table():
    # legs + cloth
    rect(468, 800, 34, 150, (96, 58, 33))
    rect(918, 800, 34, 150, (96, 58, 33))
    poly([(400, 712), (1005, 712), (975, 838), (430, 838)], WHITE)
    poly([(400, 712), (1005, 712), (995, 758), (412, 758)], (244, 236, 220))
    for x in range(452, 980, 74):  # cloth stripes
        poly([(x, 758), (x + 26, 758), (x + 18, 838), (x - 6, 838)], (232, 120, 120))
    line(400, 712, 1005, 712, 7, (214, 202, 182))
    # cranberry pawprint right on the cloth
    paw(618, 802, 1.0, CRAN, tilt=0.4)
    # empty platter with a picked-clean turkey skeleton
    ellipse(700, 708, 172, 42, (150, 162, 172))
    ellipse(700, 702, 152, 34, (216, 226, 232))
    ellipse(700, 694, 104, 32, (214, 178, 128))
    for i in range(5):  # ribs
        arc(644 + i * 28, 692, 22, 38, math.pi, math.pi * 2, 10, (250, 240, 214))
    line(606, 692, 556, 662, 16, (250, 240, 214))   # drumstick bones, both bare
    ellipse(548, 656, 16, 16, (250, 240, 214))
    ellipse(570, 644, 14, 14, (250, 240, 214))
    line(796, 692, 848, 660, 16, (250, 240, 214))
    ellipse(856, 654, 16, 16, (250, 240, 214))
    ellipse(834, 642, 14, 14, (250, 240, 214))
    ellipse(700, 660, 34, 19, (168, 92, 44))  # one last scrap
    ellipse(652, 676, 22, 13, (190, 112, 54))
    # toppled gravy boat + spill running off the edge
    poly([(905, 668), (972, 640), (986, 676), (928, 700)], (90, 140, 190))
    ellipse(880, 700, 62, 15, GRAVY)
    poly([(918, 706), (946, 706), (940, 800), (926, 800)], GRAVY)
    ellipse(933, 806, 13, 10, GRAVY)
    # fallen candle, still smoking
    line(414, 700, 478, 684, 24, RED)
    ellipse(484, 682, 8, 8, GOLD)
    arc(494, 652, 13, 22, 0.4, 4.4, 6, (140, 150, 158))
    # untouched peas, scattered everywhere except eaten
    for x, y in ((470, 728), (520, 738), (612, 742), (655, 730), (905, 738),
                 (958, 726), (700, 748), (815, 744), (560, 722)):
        ellipse(x, y, 10, 10, PEA)
        ellipse(x - 3, y - 3, 3, 3, (170, 230, 150))
    # tilted plate + cranberry splat
    ellipse(520, 716, 58, 17, SILVER)
    ellipse(520, 712, 44, 12, WHITE)
    ellipse(958, 700, 34, 13, CRAN)
    ellipse(930, 712, 16, 8, CRAN)


def arms():
    # left paw on the table, fork still in it, one pea speared
    line(322, 632, 428, 704, 62, DOG)
    ellipse(442, 708, 40, 30, DOG_L)
    line(442, 708, 500, 622, 12, (150, 162, 172))
    for dx in (-14, 0, 14):
        line(500 + dx, 622, 506 + dx, 582, 7, (150, 162, 172))
    ellipse(506, 574, 15, 15, PEA)
    # right arm stretched out, red paw pointing accusingly at the cat
    line(585, 620, 758, 748, 62, DOG)
    ellipse(780, 762, 46, 38, CRAN)  # cranberry-red paw
    line(812, 782, 884, 834, 28, CRAN)  # accusing toe, aimed at the cat
    for dx, dy in ((-28, -24), (0, -34)):
        ellipse(780 + dx, 762 + dy, 14, 16, CRAN)


def cat():
    ellipse(895, 958, 105, 20, (0, 0, 0))  # placeholder overwritten below
    ellipse(895, 952, 108, 22, RUG_D)
    # curled-up, spotless, fast asleep
    ellipse(892, 918, 92, 52, CAT)
    ellipse(822, 900, 46, 42, CAT)
    poly([(792, 872), (800, 832), (828, 862)], CAT_D)
    poly([(830, 858), (856, 826), (866, 866)], CAT_D)
    poly([(798, 864), (803, 846), (818, 860)], PINK)
    arc(806, 902, 16, 10, 0.2, math.pi - 0.2, 6, INK)   # closed eye
    arc(846, 902, 16, 10, 0.2, math.pi - 0.2, 6, INK)
    ellipse(826, 918, 7, 5, PINK)
    for i in range(3):  # stripes
        line(898 + i * 28, 878, 906 + i * 28, 908, 9, CAT_D)
    arc(962, 928, 44, 30, 2.8, 5.9, 20, CAT)  # tail curled round
    ellipse(918, 946, 30, 13, CAT_D)          # tucked paws, clean
    text("Z", 682, 912, 6, CREAM)
    text("Z", 716, 876, 8, CREAM)


def speech():
    poly([(612, 300), (700, 190), (742, 268)], WHITE)  # tail to the grin
    # rounded bubble
    rect(600, 52, 398, 158, WHITE)
    ellipse(600, 131, 34, 79, WHITE)
    ellipse(998, 131, 26, 79, WHITE)
    ellipse(799, 52, 199, 30, WHITE)
    ellipse(799, 210, 199, 30, WHITE)
    text("IT WAS", 799, 72, 10, INK)
    text("THE CAT!", 799, 138, 10, RED_D)


def main():
    background()
    tree()
    # gravy pawprint trail across the floor, straight to the dog
    paw(640, 968, 1.0, GRAVY, tilt=0.5)
    paw(540, 930, 1.0, CRAN, tilt=-0.4)
    paw(455, 972, 1.0, GRAVY, tilt=0.3)
    dog_body()
    dog_head()
    table()
    arms()
    cat()
    speech()
    # downsample 2x2 -> 1024
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * IW * 3
        r1 = r0 + IW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            for ch in range(3):
                out[o + x * 3 + ch] = (buf[i0 + ch] + buf[i0 + 3 + ch] +
                                       buf[i1 + ch] + buf[i1 + 3 + ch]) // 4
    raw = b"".join(b"\x00" + bytes(out[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(png)


if __name__ == "__main__":
    main()
