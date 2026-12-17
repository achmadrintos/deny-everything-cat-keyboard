#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A one-frame picture drawn with nothing but the Python standard library:
a big orange cat caught sitting on a keyboard, one paw still planted on
the keys, the other raised in denial, gibberish glowing on the screen
behind it and an "EMAIL SENT!" stamp it swears it knows nothing about.
Writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2  # supersampling factor for smooth edges
INK = (38, 28, 34)

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        row = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[row:row + n * 3] = bytes(color) * n

    def fill_all(self, color):
        self.px[:] = bytes(color) * (self.w * self.h)

    def rect(self, x, y, w, h, color, radius=0):
        x, y, w, h = [int(round(v * SS)) for v in (x, y, w, h)]
        r = int(round(radius * SS))
        for yy in range(y, y + h):
            inset = 0
            if r:
                dy = min(yy - y, y + h - 1 - yy)
                if dy < r:
                    inset = int(r - math.sqrt(max(0, r * r - (r - dy) ** 2)))
            self.span(yy, x + inset, x + w - 1 - inset, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        pts = []
        steps = 72
        ca, sa = math.cos(rot), math.sin(rot)
        for i in range(steps):
            t = 2 * math.pi * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(math.floor(min(ys))), int(math.ceil(max(ys)))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            yc = yy + 0.5
            nodes = []
            for i in range(n):
                x1, y1e = pts[i]
                x2, y2e = pts[(i + 1) % n]
                if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                    nodes.append(x1 + (yc - y1e) * (x2 - x1) / (y2e - y1e))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, int(math.ceil(nodes[i])), int(math.floor(nodes[i + 1])), color)

    def line(self, p1, p2, width, color):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(2, int(dist / max(2.0, width / 3)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(p1[0] + (p2[0] - p1[0]) * t,
                         p1[1] + (p2[1] - p1[1]) * t,
                         width / 2, width / 2, color)

    def polyline(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = 40
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, rot=0.0, outline=10):
        self.ellipse(cx, cy, rx + outline, ry + outline, INK, rot)
        self.ellipse(cx, cy, rx, ry, color, rot)

    def outlined_rect(self, x, y, w, h, color, radius=18, outline=10):
        self.rect(x - outline, y - outline, w + 2 * outline, h + 2 * outline,
                  INK, radius + outline)
        self.rect(x, y, w, h, color, radius)

    def outlined_polygon(self, pts, color, outline=10):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        grown = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1.0
            grown.append((x + dx / d * outline, y + dy / d * outline))
        self.polygon(grown, INK)
        self.polygon(pts, color)


# ------------------------------------------------------------------- font
# A chunky 5x7 bitmap font, drawn as fat blocks so it reads at thumbnail size.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["###..", "#..#.", "#...#", "#...#", "#...#", "#..#.", "###.."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    ".": [".....", ".....", ".....", ".....", ".....", ".....", "..#.."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    " ": ["....."] * 7,
}


def text(c, x, y, s, scale, color):
    """Draw s with its top-left at (x, y); each font pixel is scale x scale."""
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row_i, row in enumerate(glyph):
            run = None
            for col_i, bit in enumerate(row + "."):
                if bit == "#" and run is None:
                    run = col_i
                elif bit != "#" and run is not None:
                    c.rect(cx + run * scale, y + row_i * scale,
                           (col_i - run) * scale, scale, color)
                    run = None
        cx += 6 * scale
    return cx - x


def text_width(s, scale):
    return len(s) * 6 * scale - scale


# ------------------------------------------------------------------ scene
def draw():
    c = Canvas(W * SS, H * SS)
    navy = (23, 34, 56)
    wall = (35, 52, 82)
    orange = (245, 154, 60)
    orange_dark = (214, 112, 34)
    cream = (255, 238, 205)
    pink = (244, 141, 160)
    screen = (214, 246, 255)
    glow = (20, 120, 90)
    red = (224, 49, 49)
    slate = (52, 60, 78)
    key_face = (226, 232, 240)

    # room
    c.fill_all(navy)
    c.rect(0, 0, W, 700, wall)
    c.ellipse(512, 360, 620, 430, (44, 66, 102))
    c.rect(0, 930, W, 94, (16, 24, 40))

    # monitor with the gibberish it just typed
    c.outlined_rect(84, 40, 856, 470, (30, 36, 50), radius=26, outline=9)
    c.rect(114, 70, 796, 410, screen, radius=14)
    c.rect(114, 70, 796, 52, (160, 220, 240), radius=14)
    for i, dot in enumerate([red, (250, 190, 60), (70, 200, 120)]):
        c.ellipse(150 + i * 46, 96, 15, 15, dot)
    text(c, 310, 80, "EMAIL TO: BOSS", 4.6, (30, 70, 90))
    lines = ["ASDFGHJKL;;;;", "QWERTYUIOP[]", "ZXCVBNM,,,,,,", "HJKL;ASDFGHJK"]
    for i, line in enumerate(lines):
        text(c, 138, 146 + i * 58, line, 6.8, glow)
    # the dreaded stamp, tilted, top-right of the screen
    stamp = [(700, 142), (932, 108), (946, 210), (714, 244)]
    c.outlined_polygon(stamp, (255, 244, 214), outline=7)
    for i, word in enumerate(["EMAIL", "SENT!"]):
        text(c, 752, 136 + i * 42, word, 5.4, red)
    text(c, 800, 300, ";;;;", 6.4, glow)
    text(c, 800, 356, "ASDF", 6.4, glow)
    c.rect(468, 510, 88, 36, (30, 36, 50))
    c.outlined_rect(392, 542, 240, 26, (30, 36, 50), radius=10, outline=6)

    # tail curling up beside the keyboard, tip twitching
    c.polyline([(812, 910), (922, 868), (958, 748), (916, 632)], 76, INK)
    c.polyline([(812, 910), (922, 868), (958, 748), (916, 632)], 54, orange)
    for p in [(948, 796), (944, 712), (922, 652)]:
        c.ellipse(p[0], p[1], 30, 16, orange_dark, rot=0.5)

    # body sitting squarely on the keyboard
    c.outlined_ellipse(512, 812, 318, 238, orange, outline=11)
    c.ellipse(512, 862, 196, 158, cream)

    # keyboard in front, keys peeking out around the cat
    c.outlined_polygon([(52, 806), (972, 806), (1010, 1024), (14, 1024)],
                       slate, outline=10)
    rows = [(828, 58, 84), (898, 66, 92), (966, 40, 92)]
    for row_y, key_h, key_w in rows:
        x = 66
        while x + key_w < 966:
            c.outlined_rect(x, row_y, key_w - 14, key_h - 16, key_face,
                            radius=10, outline=5)
            x += key_w
    # the one red key being mashed right now
    c.outlined_rect(796, 902, 128, 62, red, radius=12, outline=6)
    text(c, 836, 920, "SEND", 4.2, (255, 255, 255))
    # one hind foot planted on the keys: it is sitting ON the keyboard
    c.outlined_ellipse(238, 962, 96, 46, orange, outline=10)
    for dx in (-44, 0, 44):
        c.line((238 + dx, 934), (238 + dx, 976), 9, orange_dark)

    # ears: one up, one flattened in alarm
    c.outlined_polygon([(292, 340), (322, 150), (462, 252)], orange, outline=10)
    c.polygon([(330, 302), (346, 202), (418, 258)], pink)
    c.outlined_polygon([(732, 340), (724, 142), (562, 252)], orange, outline=10)
    c.polygon([(694, 302), (688, 196), (606, 258)], pink)

    # the huge head, close-up
    c.outlined_ellipse(512, 486, 278, 240, orange, outline=12)
    for x in (408, 512, 616):  # forehead stripes
        c.line((x, 262), (x + (x - 512) // 6, 330), 24, orange_dark)
    for sx, sy, rot in [(276, 500, 0.4), (286, 574, 0.2),
                        (748, 500, -0.4), (738, 574, -0.2)]:
        c.ellipse(sx, sy, 44, 15, orange_dark, rot=rot)
    c.ellipse(512, 618, 160, 100, cream)  # muzzle

    # raised eyebrows: pure innocence
    c.arc(410, 392, 88, 58, math.pi * 1.12, math.pi * 1.88, 17, INK)
    c.arc(614, 392, 88, 58, math.pi * 1.12, math.pi * 1.88, 17, INK)

    # enormous eyes, side-eyeing the viewer who just walked in
    for ex in (410, 614):
        c.outlined_ellipse(ex, 486, 80, 98, (255, 255, 255), outline=9)
        c.ellipse(ex - 38, 462, 38, 56, INK)          # pupil, hard left
        c.ellipse(ex - 52, 438, 15, 20, (255, 255, 255))
        c.ellipse(ex - 18, 496, 8, 11, (255, 255, 255))

    # nose and the little "o" of a cat mid-denial
    c.outlined_polygon([(480, 582), (544, 582), (512, 616)], pink, outline=6)
    c.outlined_ellipse(512, 662, 29, 35, (120, 44, 52), outline=7)
    c.ellipse(512, 678, 16, 14, pink)

    # whiskers, splayed
    for side in (-1, 1):
        for i, dy in enumerate((-26, 8, 42)):
            c.line((512 + side * 116, 610 + dy // 2),
                   (512 + side * 318, 586 + dy + i * 6), 9, (255, 250, 235))

    # sweat drops of the caught
    for dx, dy, s in [(-330, -60, 28), (330, -90, 34), (368, 10, 22)]:
        cx, cy = 512 + dx, 486 + dy
        c.outlined_polygon([(cx, cy - s), (cx + s * 0.72, cy + s * 0.5),
                            (cx - s * 0.72, cy + s * 0.5)],
                           (120, 205, 255), outline=6)
        c.ellipse(cx, cy + s * 0.42, s * 0.72, s * 0.6, (120, 205, 255))

    # left paw raised, palm out: "stop, it wasn't me"
    c.line((300, 760), (196, 600), 104, INK)
    c.line((300, 760), (196, 600), 80, orange)
    c.outlined_ellipse(182, 548, 86, 96, orange, rot=-0.25, outline=10)
    c.ellipse(182, 574, 40, 34, pink)                  # main pad
    for dx, dy in [(-52, -52), (-18, -72), (20, -72), (54, -50)]:
        c.ellipse(182 + dx, 548 + dy, 19, 24, pink)    # toe beans

    # right paw still planted on the SEND key, caught in the act
    c.line((672, 796), (742, 892), 108, INK)
    c.line((672, 796), (742, 892), 84, orange)
    c.outlined_ellipse(748, 918, 80, 54, orange, outline=10)
    for dx in (-46, 0, 46):
        c.line((748 + dx, 890), (748 + dx, 930), 9, orange_dark)
    # impact starburst where paw meets key
    star = []
    for i in range(16):
        ang = math.pi * i / 8
        r = 74 if i % 2 == 0 else 34
        star.append((840 + r * math.cos(ang), 850 + r * math.sin(ang) * 0.8))
    c.outlined_polygon(star, (255, 210, 63), outline=6)
    text(c, 828, 818, "!", 9, red)

    # the denial itself, in a speech bubble
    c.outlined_polygon([(320, 188), (398, 292), (252, 208)], (255, 255, 255),
                       outline=8)
    c.outlined_rect(24, 24, 392, 164, (255, 255, 255), radius=44, outline=10)
    text(c, 56, 46, "WASN'T", 8.8, INK)
    text(c, 56, 112, "ME!", 8.8, red)

    return c


def downsample(c):
    """Box-downsample the supersampled canvas to W x H."""
    out = bytearray(W * H * 3)
    src, sw = c.px, c.w
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
            o += 3
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    except OSError:
        out = "entry.png"
    size = write_png(out, downsample(draw()))
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
