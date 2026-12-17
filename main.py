#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A single-frame vector-style illustration rendered with the standard library
only: shapes are rasterised into a pixel buffer and the PNG is written by
hand (zlib + struct). No third-party imports.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def blend_span(y, x0, x1, col, alpha):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    ia = 1.0 - alpha
    base = (y * W + x0) * 3
    for k in range(x1 - x0 + 1):
        i = base + k * 3
        buf[i] = int(buf[i] * ia + col[0] * alpha)
        buf[i + 1] = int(buf[i + 1] * ia + col[1] * alpha)
        buf[i + 2] = int(buf[i + 2] * ia + col[2] * alpha)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0), int(y1) + 1):
        span(y, x0, x1, col)


def vgrad(x0, y0, x1, y1, top, bot):
    n = max(1, int(y1 - y0))
    for y in range(int(y0), int(y1) + 1):
        span(y, x0, x1, mix(top, bot, (y - y0) / n))


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        if alpha >= 1.0:
            span(y, cx - dx, cx + dx, col)
        else:
            blend_span(y, cx - dx, cx + dx, col, alpha)


def rrect(x0, y0, x1, y1, r, col, alpha=1.0):
    for y in range(int(y0), int(y1) + 1):
        if y < y0 + r:
            dy = y0 + r - y
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        elif y > y1 - r:
            dy = y - (y1 - r)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        else:
            inset = 0
        if alpha >= 1.0:
            span(y, x0 + inset, x1 - inset, col)
        else:
            blend_span(y, x0 + inset, x1 - inset, col, alpha)


def poly(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            if alpha >= 1.0:
                span(y, nodes[i], nodes[i + 1], col)
            else:
                blend_span(y, nodes[i], nodes[i + 1], col, alpha)


def line(x0, y0, x1, y1, width, col, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
    r = width / 2
    for i in range(steps + 1):
        t = i / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
    px = py = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        if px is not None:
            line(px, py, x, y, width, col, alpha)
        px, py = x, y


# --------------------------------------------------------------- pixel font
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    ";": [".....", "..##.", "..##.", ".....", "..##.", "..##.", ".#..."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    ":": [".....", "..##.", "..##.", ".....", "..##.", "..##.", "....."],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    " ": ["....."] * 7,
}


def text(x, y, s, scale, col):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == "#":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + gx * scale + scale - 1,
                         y + gy * scale + scale - 1, col)
        cx += 6 * scale
    return cx


def text_w(s, scale):
    return len(s) * 6 * scale - scale


# ------------------------------------------------------------------- scene
def draw():
    # room: warm night wall, desk
    vgrad(0, 0, W - 1, 830, C("#241c33"), C("#4a3049"))
    vgrad(0, 830, W - 1, H - 1, C("#6b4226"), C("#3d2417"))
    # lamp glow, top right (soft concentric warm ellipses, lamp off-frame)
    for r, a in [(560, 0.03), (450, 0.035), (340, 0.045), (240, 0.055), (150, 0.07)]:
        ellipse(1060, -30, r, r * 0.8, C("#ffb75e"), a)
    # blurred background shapes: poster + shelf silhouettes
    rrect(36, 36, 196, 210, 10, C("#3b2c50"))
    rrect(52, 52, 180, 150, 8, C("#5a4470"))
    ellipse(116, 100, 34, 34, C("#c98ba6"), 0.8)
    rrect(52, 164, 180, 182, 6, C("#7a5f92"), 0.7)
    rrect(820, 210, 1010, 226, 6, C("#332544"))
    for bx, bw, bc in [(836, 26, "#8a4f5e"), (868, 20, "#4f6e8a"), (894, 30, "#7a8a4f")]:
        rrect(bx, 150, bx + bw, 212, 4, C(bc), 0.85)
    ellipse(972, 178, 26, 34, C("#4f7a5e"), 0.85)

    # ---------------- monitor (behind, left) with the evidence
    rrect(28, 238, 548, 668, 22, C("#14101d"))            # frame shadow edge
    rrect(36, 230, 540, 660, 20, C("#2c2738"))
    rrect(56, 250, 520, 616, 10, C("#eaf4fb"))            # screen
    rrect(56, 250, 520, 300, 10, C("#cfe4f2"))            # chat header
    rect(56, 286, 520, 300, C("#cfe4f2"))
    ellipse(92, 275, 17, 17, C("#8fb8d8"))
    rrect(122, 262, 252, 276, 7, C("#7fa6c4"))
    rrect(122, 282, 196, 293, 5, C("#a9c8de"))
    # incoming bubble
    rrect(76, 322, 312, 384, 16, C("#ffffff"))
    poly([(96, 380), (84, 402), (128, 384)], C("#ffffff"))
    text(92, 340, "YOU THERE?", 3, C("#3a4a5a"))
    # THE gibberish bubble — big, undeniable, fully clear of the cat
    rrect(70, 416, 470, 556, 18, C("#2f8fe8"))
    poly([(430, 550), (452, 578), (396, 556)], C("#2f8fe8"))
    text(90, 432, "ASDFGHJ", 5, C("#ffffff"))
    text(90, 478, "KL;;;;Q", 5, C("#ffffff"))
    text(90, 524, "QQWWEE", 4, C("#cfeaff"))
    # red stamp twist
    rrect(76, 570, 386, 612, 8, C("#e83a3a"))
    text(90, 580, "SENT: EVERYONE!", 3, C("#ffffff"))
    # monitor stand (mostly hidden)
    poly([(240, 660), (336, 660), (366, 716), (210, 716)], C("#241f30"))
    # screen glow spilling left
    ellipse(190, 440, 260, 230, C("#9fd0ff"), 0.035)

    # ---------------- cat body (behind keyboard, right)
    ellipse(730, 830, 320, 270, C("#d97c26"))            # body shadow side
    ellipse(705, 815, 310, 260, C("#f59a3c"))
    ellipse(665, 880, 190, 170, C("#ffd9a8"))             # cream chest
    for sx, sy in [(880, 700), (915, 770), (895, 845)]:   # flank stripes
        arc(sx, sy, 60, 26, math.radians(200), math.radians(340), 15, C("#c96a1e"))

    # ---------------- ears (behind head)
    # left ear upright
    poly([(428, 322), (452, 92), (628, 202)], C("#e8892e"))
    poly([(462, 292), (478, 146), (588, 214)], C("#f7b1a0"))
    poly([(480, 264), (490, 186), (552, 222)], C("#e88a8a"))
    # right ear slightly flattened — caught!
    poly([(722, 198), (922, 88), (918, 326)], C("#e8892e"))
    poly([(760, 214), (884, 134), (882, 296)], C("#f7b1a0"))
    poly([(784, 224), (856, 168), (854, 274)], C("#e88a8a"))
    # ear tufts
    line(452, 92, 430, 54, 9, C("#f59a3c"))
    line(922, 88, 954, 56, 9, C("#f59a3c"))

    # ---------------- head: huge close-up, clear of the monitor text
    ellipse(680, 468, 318, 308, C("#d97c26"))             # rim/shadow
    ellipse(665, 453, 318, 308, C("#f59a3c"))
    ellipse(590, 352, 235, 195, C("#f7a94e"), 0.26)       # top light
    # cheek fluff
    for cx, cy, rx, ry in [(962, 565, 62, 92), (932, 652, 68, 78)]:
        ellipse(cx, cy, rx, ry, C("#f59a3c"))
    # forehead tabby stripes: tapered wedges running down from the crown
    for sx, ln in [(545, 78), (665, 92), (785, 78)]:
        poly([(sx - 17, 168), (sx + 17, 168), (sx + 7, 168 + ln),
              (sx, 182 + ln), (sx - 7, 168 + ln)], C("#c96a1e"))
    poly([(452, 238), (482, 222), (492, 300), (468, 312)], C("#c96a1e"))
    poly([(878, 238), (848, 222), (838, 300), (862, 312)], C("#c96a1e"))
    # muzzle
    ellipse(665, 642, 200, 138, C("#ffe3ba"))
    ellipse(665, 614, 146, 94, C("#ffedcf"))

    # ---------------- eyes: WIDE, innocent, glancing at the evidence
    for ex in (530, 800):
        ellipse(ex, 455, 108, 122, C("#ffffff"))
        ellipse(ex, 462, 100, 114, C("#fdfdf8"))
        # iris pushed hard left (toward screen) + up
        ellipse(ex - 42, 428, 52, 62, C("#3f9e4d"))
        ellipse(ex - 42, 428, 44, 54, C("#57c465"))
        ellipse(ex - 46, 424, 20, 34, C("#14251a"))       # pupil
        ellipse(ex - 58, 398, 15, 15, C("#ffffff"))       # main highlight
        ellipse(ex - 28, 448, 8, 8, C("#ffffff"), 0.9)
        arc(ex, 455, 108, 122, math.radians(185), math.radians(355), 13, C("#8a4d14"))
    # raised innocent brows
    arc(530, 332, 92, 54, math.radians(205), math.radians(330), 15, C("#b45f16"))
    arc(800, 332, 92, 54, math.radians(210), math.radians(335), 15, C("#b45f16"))
    # blush
    ellipse(432, 592, 54, 32, C("#f28a6a"), 0.45)
    ellipse(898, 592, 54, 32, C("#f28a6a"), 0.45)

    # nose + tiny denial mouth
    poly([(625, 598), (705, 598), (665, 642)], C("#e86a7a"))
    ellipse(647, 608, 14, 8, C("#f79dab"))
    line(665, 642, 665, 664, 8, C("#8a4d14"))
    arc(637, 652, 30, 22, math.radians(15), math.radians(160), 9, C("#8a4d14"))
    arc(693, 652, 30, 22, math.radians(20), math.radians(165), 9, C("#8a4d14"))
    # one tiny fang of guilt
    poly([(621, 670), (637, 670), (629, 696)], C("#ffffff"))

    # whiskers
    for (x0, y0, x1, y1) in [(495, 618, 362, 580), (490, 650, 352, 648),
                             (500, 682, 372, 722), (835, 622, 1018, 578),
                             (840, 652, 1022, 648), (830, 682, 1000, 722)]:
        line(x0, y0, x1, y1, 7, C("#ffffff"), 0.92)

    # ---------------- keyboard foreground (chunky, perspective)
    poly([(-30, 1024), (60, 806), (980, 806), (1060, 1024)], C("#241f30"))
    poly([(-16, 1024), (72, 820), (968, 820), (1044, 1024)], C("#3a3350"))
    rows = [(838, 876, 92), (884, 928, 104), (936, 990, 118)]
    glow_keys = {(0, 3), (0, 4), (1, 2), (1, 3), (1, 4), (1, 5), (2, 3), (2, 4)}
    for ri, (ky0, ky1, kw) in enumerate(rows):
        x = 84 - ri * 14
        ci = 0
        while x < 950:
            pressed = (ri, ci) in glow_keys
            top = C("#ffe066") if pressed else C("#e8e4f5")
            side = C("#d9a62e") if pressed else C("#9a92bd")
            dy = 7 if pressed else 0
            rrect(x, ky0 + 8 + dy, x + kw - 12, ky1 + dy, 10, side)
            rrect(x, ky0 + dy, x + kw - 12, ky1 - 8 + dy, 10, top)
            if pressed:  # glow halo on the crime-scene keys
                ellipse(x + kw // 2, (ky0 + ky1) // 2, kw // 2 + 16, 34,
                        C("#ffd23e"), 0.20)
            x += kw
            ci += 1
    # letters on the visible top-row keys (keyboard reads instantly)
    for lx, ch in [(116, "Q"), (208, "W"), (300, "E"), (760, "I"), (852, "O")]:
        text(lx, 846, ch, 3, C("#6a6288"))
    # spacebar
    rrect(330, 996, 700, 1022, 10, C("#9a92bd"))
    rrect(330, 990, 700, 1016, 10, C("#e8e4f5"))

    # ---------------- THE PAW, still planted on the keys
    # forearm reaching from body down-left onto keyboard (rounded segments)
    line(855, 772, 692, 838, 150, C("#d97c26"))
    line(692, 838, 552, 884, 142, C("#d97c26"))
    line(848, 756, 690, 822, 142, C("#f59a3c"))
    line(690, 822, 556, 868, 134, C("#f59a3c"))
    line(820, 720, 690, 782, 60, C("#f7a94e"), 0.3)       # arm top light
    for sx, sy in [(712, 806), (662, 848)]:               # arm stripes
        arc(sx, sy, 44, 20, math.radians(210), math.radians(330), 13, C("#c96a1e"))
    # paw shadow on keys
    ellipse(500, 928, 150, 52, C("#1c1626"), 0.35)
    # paw: big rounded mitt + toe bumps pressing keys
    ellipse(505, 885, 128, 88, C("#e8892e"))
    ellipse(498, 876, 128, 88, C("#f7a94e"))
    for tx in (408, 472, 538, 600):
        ellipse(tx, 930, 40, 36, C("#f7a94e"))
        ellipse(tx, 922, 34, 30, C("#fbb963"))
    # toe separations + pink pads peeking
    for tx in (440, 505, 570):
        line(tx, 908, tx, 946, 7, C("#c96a1e"))
    arc(505, 862, 62, 30, math.radians(205), math.radians(335), 12, C("#e8892e"))
    for tx in (408, 472, 538, 600):
        ellipse(tx, 946, 17, 12, C("#f28a9a"))
    # claws just out — busted
    for tx in (408, 472, 538, 600):
        poly([(tx - 8, 956), (tx + 8, 956), (tx, 978)], C("#fff6e8"))

    # gentle vignette, top corners only (keeps the keyboard clean)
    for cx in (0, W):
        ellipse(cx, 0, 300, 300, C("#140e1e"), 0.10)
        ellipse(cx, 0, 190, 190, C("#140e1e"), 0.08)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"))
    print(f"entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
