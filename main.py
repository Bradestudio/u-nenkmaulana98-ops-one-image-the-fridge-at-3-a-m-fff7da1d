#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. -- make.fun entry.

The joke, in one frame: the cake has been eating *itself*. The fridge
door has just opened at 3 a.m. (clock, top left) and the slice is frozen
mid-bite -- fork raised with a chunk of its own tip on it, frosting
smeared round its mouth, a bite already missing from its point. The milk
carton on guard duty is pointing straight at it; the pickle in its jar
has its hands to its cheeks. Nobody is pretending anything.

Everything is drawn by this program: a tiny scanline rasteriser renders
the scene at 2x and box-downsamples to 1024x1024 for clean edges, then
writes a PNG by hand with zlib + struct. Python 3.13 standard library
only, no network, no files read, deterministic (two runs, identical
bytes). Writes /output/entry.png (MAKEFUN_OUTPUT_DIR overrides the
directory for local runs).
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor

# Palette -----------------------------------------------------------------
NAVY = (16, 22, 48)        # outlines / night
NIGHT = (10, 14, 36)       # kitchen darkness around the fridge
FRAME = (58, 74, 104)      # fridge frame
FRAME_D = (38, 50, 76)
GLOW = (255, 244, 190)     # fridge light
SHELF = (150, 196, 214)
SHELF_D = (96, 140, 166)
WHITE = (252, 252, 250)
MILK_BLUE = (52, 116, 196)
MILK_D = (34, 82, 150)
CAKE_PINK = (244, 114, 158)
CAKE_PINK_D = (214, 74, 122)
CAKE_CREAM = (255, 236, 196)
CAKE_SPONGE = (248, 196, 110)
CHERRY = (206, 30, 58)
PICKLE = (96, 168, 74)
PICKLE_D = (62, 128, 50)
GLASS = (196, 228, 232)
LID_RED = (206, 52, 52)
EGG = (255, 250, 238)
YOLK = (250, 178, 44)
RED = (232, 48, 56)
GOLD = (252, 196, 52)
SKIN = (255, 214, 170)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB raster at SSx resolution, scanline-filled primitives."""

    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.w - 1, int(round(x1)))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 1.0:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            px = self.px
            r, g, b = color
            ia = 1.0 - alpha
            for i in range(base, base + n * 3, 3):
                px[i] = int(r * alpha + px[i] * ia)
                px[i + 1] = int(g * alpha + px[i + 1] * ia)
                px[i + 2] = int(b * alpha + px[i + 2] * ia)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        # Inclusive 1x coords: fill every supersampled row they cover,
        # or a 1px-tall rect would leave alternate rows unpainted.
        for y in range(int(round(y0 * SS)), int(round((y1 + 1) * SS))):
            self._span(y, x0 * SS, (x1 + 1) * SS - 1, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        for yy in range(int(round(y0 * SS)), int(round(y1 * SS)) + 1):
            y = yy / SS
            dy = max(y0 + r - y, y - (y1 - r), 0.0)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
            self._span(yy, (x0 + inset) * SS, (x1 - inset) * SS, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for yy in range(int(round((cy - ry) * SS)),
                        int(round((cy + ry) * SS)) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(round(min(ys) * SS)),
                        int(round(max(ys) * SS)) + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i] * SS, xs[i + 1] * SS, color, alpha)

    def line(self, p1, p2, width, color, alpha=1.0):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)],
                  color, alpha)
        self.circle(p1[0], p1[1], width / 2, color, alpha)
        self.circle(p2[0], p2[1], width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 6))
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                cy + r * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color, alpha)

    def star(self, cx, cy, r, color, alpha=1.0):
        pts = []
        for i in range(10):
            rad = r if i % 2 == 0 else r * 0.45
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.poly(pts, color, alpha)

    def downsample(self):
        """Box-downsample SSx -> 1x, return raw RGB bytes."""
        out = bytearray(W * H * 3)
        px, w = self.px, self.w
        for y in range(H):
            row0 = (2 * y) * w * 3
            row1 = (2 * y + 1) * w * 3
            dst = y * W * 3
            for x in range(W):
                i0 = row0 + 6 * x
                i1 = row1 + 6 * x
                j = dst + 3 * x
                out[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3] + 2) >> 2
                out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1]
                              + px[i1 + 4] + 2) >> 2
                out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2]
                              + px[i1 + 5] + 2) >> 2
        return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# Scene -------------------------------------------------------------------

def eye(c, cx, cy, r, look=(-0.35, 0.0)):
    c.circle(cx, cy, r + 3, NAVY)
    c.circle(cx, cy, r, WHITE)
    c.circle(cx + look[0] * r, cy + look[1] * r, r * 0.48, NAVY)
    c.circle(cx + look[0] * r - r * 0.16, cy + look[1] * r - r * 0.18,
             r * 0.16, WHITE)


def exclaim(c, cx, cy, color, s=1.0):
    c.rrect(cx - 13 * s, cy - 52 * s, cx + 13 * s, cy + 18 * s, 12 * s, NAVY)
    c.rrect(cx - 8 * s, cy - 47 * s, cx + 8 * s, cy + 13 * s, 8 * s, color)
    c.circle(cx, cy + 42 * s, 14 * s, NAVY)
    c.circle(cx, cy + 42 * s, 9 * s, color)


def draw():
    c = Canvas()

    # Night kitchen, then the open fridge glowing against it.
    c.rect(0, 0, W, H, NIGHT)
    for i in range(26):  # faint stars / kitchen specks in the dark
        x = (i * 173 + 41) % W
        y = (i * 97 + 23) % H
        if x < 60 or x > 964 or y < 40 or y > 984:
            c.circle(x, y, 2.2, (120, 140, 190))
    c.rrect(56, 36, 968, 988, 34, FRAME_D)
    c.rrect(68, 48, 956, 976, 28, FRAME)
    # Interior: vertical cold gradient.
    top, bot = (238, 250, 252), (166, 208, 226)
    for y in range(64, 961):
        c.rect(84, y, 940, y, mix(top, bot, (y - 64) / 897))
    c.rrect(84, 64, 940, 960, 20, (0, 0, 0), alpha=0.0)  # no-op anchor
    for x in (300, 512, 724):  # back-wall seams
        c.line((x, 84), (x, 840), 3, (170, 208, 220))

    # Fridge light: bulb, glow and a beam down onto the culprit.
    for grx, gry, ga in ((360, 150, 0.16), (300, 122, 0.20),
                         (230, 96, 0.24), (160, 70, 0.30)):
        c.ellipse(512, 116, grx, gry, GLOW, alpha=ga)
    c.poly([(470, 120), (554, 120), (720, 700), (330, 700)], GLOW, alpha=0.12)
    c.rrect(478, 74, 546, 104, 12, NAVY)
    c.ellipse(512, 116, 34, 20, (255, 252, 220))

    # Clock: exactly 3:00. The whole point of the picture.
    c.circle(176, 176, 70, NAVY)
    c.circle(176, 176, 61, WHITE)
    for k in range(12):
        a = k * math.pi / 6
        r1 = 48 if k % 3 == 0 else 52
        c.line((176 + r1 * math.cos(a), 176 + r1 * math.sin(a)),
               (176 + 57 * math.cos(a), 176 + 57 * math.sin(a)),
               5 if k % 3 == 0 else 3, NAVY)
    c.line((176, 176), (176, 128), 9, NAVY)          # minute hand: up
    c.line((176, 176), (216, 176), 11, RED)          # hour hand: 3
    c.circle(176, 176, 8, NAVY)

    # Top shelf with sleepy jars (the innocent bystanders' neighbours).
    c.rect(96, 272, 928, 286, SHELF_D)
    c.rect(96, 272, 928, 278, SHELF)
    # Jam jar, eyes shut.
    c.rrect(646, 176, 724, 272, 14, NAVY)
    c.rrect(652, 182, 718, 266, 11, (198, 44, 74))
    c.rrect(644, 158, 726, 184, 8, NAVY)
    c.rrect(650, 163, 720, 179, 6, GOLD)
    c.arc(672, 222, 11, math.pi * 0.15, math.pi * 0.85, 5, WHITE)
    c.arc(700, 222, 11, math.pi * 0.15, math.pi * 0.85, 5, WHITE)
    # Cheese wedge asleep beside it, snoring Z's.
    c.poly([(756, 272), (756, 196), (872, 272)], NAVY)
    c.poly([(762, 266), (762, 208), (858, 266)], (250, 196, 64))
    for hx, hy, hr in ((792, 248, 13), (820, 258, 9), (782, 228, 7)):
        c.circle(hx, hy, hr, (232, 164, 40))
    c.arc(800, 232, 10, math.pi * 0.15, math.pi * 0.85, 5, NAVY)
    for zx, zy, zs in ((868, 188, 12), (848, 158, 15)):
        c.polyline([(zx - zs, zy - zs), (zx + zs, zy - zs),
                    (zx - zs, zy + zs), (zx + zs, zy + zs)], 6, MILK_D)
    # Ketchup bottle standing to attention, far right of the top shelf.
    c.rrect(884, 196, 924, 272, 10, NAVY)
    c.rrect(889, 201, 919, 267, 8, (214, 48, 44))
    c.poly([(892, 198), (916, 198), (908, 168), (900, 168)], NAVY)
    c.rrect(898, 150, 910, 170, 4, RED)

    # Main shelf the cast stands on.
    c.ellipse(512, 838, 430, 26, NAVY, alpha=0.18)
    c.rect(84, 828, 940, 858, SHELF_D)
    c.rect(84, 828, 940, 838, (196, 226, 238))
    # Crisper drawer below.
    c.rrect(120, 874, 904, 952, 16, (104, 156, 178))
    c.rrect(120, 874, 904, 892, 8, (128, 182, 200))
    c.rrect(452, 902, 572, 918, 8, FRAME_D)

    # --- The milk carton, on guard duty, pointing at the culprit. ---
    c.ellipse(212, 832, 104, 16, NAVY, alpha=0.22)
    # Far arm on hip.
    c.line((140, 624), (104, 700), 30, NAVY)
    c.line((140, 624), (104, 700), 18, WHITE)
    c.line((104, 700), (146, 736), 30, NAVY)
    c.line((104, 700), (146, 736), 18, WHITE)
    c.circle(150, 738, 17, NAVY)
    c.circle(150, 738, 12, SKIN)
    # Carton body + gable, navy outline first.
    c.poly([(120, 460), (212, 350), (304, 460), (304, 836), (120, 836)], NAVY)
    c.poly([(130, 458), (212, 362), (294, 458), (294, 826), (130, 826)], WHITE)
    c.poly([(212, 362), (294, 458), (130, 458)], (226, 238, 248))
    c.line((130, 458), (294, 458), 6, NAVY)
    c.rrect(196, 336, 228, 368, 6, NAVY)      # cap ridge
    c.rrect(201, 341, 223, 363, 4, MILK_BLUE)
    # Label band with guard star.
    c.rect(130, 648, 294, 742, MILK_BLUE)
    c.rect(130, 648, 294, 660, MILK_D)
    c.star(212, 696, 30, GOLD)
    c.circle(212, 696, 9, MILK_D)
    # Stern face, eyes locked on the cake.
    c.line((152, 512), (196, 530), 11, NAVY)  # brows, angled down-in
    c.line((272, 512), (228, 530), 11, NAVY)
    eye(c, 174, 556, 21, look=(0.55, 0.1))
    eye(c, 250, 556, 21, look=(0.55, 0.1))
    c.arc(212, 622, 26, math.pi * 1.15, math.pi * 1.85, 9, NAVY)  # frown
    c.ellipse(148, 596, 15, 10, (244, 170, 170))
    c.ellipse(276, 596, 15, 10, (244, 170, 170))
    # Pointing arm, straight at the cake.
    c.line((288, 606), (348, 560), 32, NAVY)
    c.line((288, 606), (348, 560), 20, WHITE)
    c.circle(354, 556, 19, NAVY)
    c.circle(354, 556, 14, SKIN)
    c.line((362, 550), (390, 540), 13, NAVY)
    c.line((362, 550), (390, 540), 8, SKIN)
    # Shoes.
    c.ellipse(168, 836, 34, 13, NAVY)
    c.ellipse(258, 836, 34, 13, NAVY)
    exclaim(c, 336, 392, RED, 1.0)

    # --- The pickle jar, hands to cheeks. ---
    c.ellipse(840, 832, 96, 15, NAVY, alpha=0.22)
    c.rrect(748, 478, 932, 836, 26, NAVY)
    c.rrect(756, 486, 924, 828, 21, GLASS)
    # Pickles inside, vertical capsules.
    for px, lean in ((792, -8), (888, 8)):
        c.line((px, 540), (px + lean, 792), 52, PICKLE_D)
        c.line((px, 540), (px + lean, 792), 42, PICKLE)
        for by in (600, 680, 750):
            c.circle(px + lean * (by - 540) / 252 - 8, by, 5, PICKLE_D)
    # Hero pickle in front, shocked.
    c.line((840, 548), (840, 800), 88, NAVY)
    c.line((840, 548), (840, 800), 76, PICKLE)
    c.ellipse(840, 540, 38, 30, PICKLE)
    for bx, by in ((818, 716), (862, 752), (826, 786)):
        c.circle(bx, by, 6, PICKLE_D)
    eye(c, 818, 614, 17, look=(-0.55, 0.0))
    eye(c, 862, 614, 17, look=(-0.55, 0.0))
    c.line((800, 578), (830, 566), 8, NAVY)   # brows up
    c.line((880, 578), (850, 566), 8, NAVY)
    c.circle(840, 668, 17, NAVY)               # O mouth
    c.circle(840, 668, 12, (110, 40, 40))
    c.circle(792, 664, 20, NAVY)               # hands to cheeks
    c.circle(792, 664, 15, PICKLE)
    c.circle(888, 664, 20, NAVY)
    c.circle(888, 664, 15, PICKLE)
    # Lid + glass shine.
    c.rrect(742, 446, 938, 494, 12, NAVY)
    c.rrect(750, 453, 930, 487, 9, LID_RED)
    for lx in range(776, 922, 26):
        c.line((lx, 458), (lx, 482), 6, (176, 36, 36))
    c.poly([(776, 510), (800, 510), (772, 800), (758, 800)], WHITE, alpha=0.35)
    exclaim(c, 840, 384, GOLD, 0.9)

    # --- THE CAKE, caught eating itself. Flat slice, point to the right.
    c.ellipse(560, 840, 205, 18, NAVY, alpha=0.22)
    c.ellipse(560, 832, 198, 20, NAVY)          # plate
    c.ellipse(560, 830, 188, 16, WHITE)
    c.ellipse(560, 830, 140, 10, (214, 232, 240))
    # Raised surrender arm (left), clear of the crust.
    c.line((448, 736), (376, 672), 30, NAVY)
    c.line((448, 736), (376, 672), 18, CAKE_CREAM)
    c.circle(370, 664, 19, NAVY)
    c.circle(370, 664, 14, SKIN)
    for fx, fy in ((348, 644), (362, 636), (378, 636), (392, 646)):
        c.line((370, 658), (fx, fy), 9, SKIN)
    # Slice on its plate: tall frosted back at left, tapered point right,
    # flat bottom so it stands on the shelf like everyone else.
    side = [(408, 452), (724, 620), (724, 828), (408, 828)]
    c.poly([(394, 438), (738, 612), (738, 840), (394, 840)], NAVY)
    c.poly(side, CAKE_SPONGE)

    def xr(y):  # right edge of the slice at height y
        if y <= 620:
            return 408 + 316 * (y - 452) / 168
        return 724

    def band_h(y0, y1, color):
        c.poly([(408, y0), (xr(y0), y0), (xr(y1), y1), (408, y1)], color)

    band_h(452, 540, CAKE_CREAM)
    band_h(540, 584, CAKE_PINK)
    band_h(584, 676, CAKE_SPONGE)
    band_h(676, 720, CAKE_CREAM)
    band_h(720, 762, CAKE_PINK_D)
    band_h(762, 828, CAKE_SPONGE)
    # Frosting slab on top + sprinkles.
    c.poly([(408, 452), (486, 386), (724, 554), (724, 620)], NAVY)
    c.poly([(416, 448), (488, 394), (716, 556), (716, 612)], CAKE_PINK)
    c.poly([(416, 448), (488, 394), (640, 500), (500, 492)],
           (250, 150, 188))
    for sx, sy, sc in ((540, 470, GOLD), (606, 506, WHITE),
                       (662, 544, MILK_BLUE), (576, 520, CHERRY)):
        c.line((sx - 9, sy + 5), (sx + 9, sy - 5), 7, sc)
    # Frosted back crust with drips.
    c.poly([(408, 452), (486, 386), (486, 762), (408, 828)], NAVY)
    c.poly([(416, 448), (486, 394), (486, 754), (416, 818)], CAKE_PINK_D)
    for dy in (520, 600, 680, 752):
        c.ellipse(452, dy, 16, 27, CAKE_PINK)
    # Cherry on top of the crust corner, stem attached.
    c.line((478, 356), (506, 320), 7, (70, 110, 52))
    c.circle(470, 384, 35, NAVY)
    c.circle(470, 384, 29, CHERRY)
    c.circle(459, 373, 9, (255, 170, 180))
    # One bite already taken out of the point's top corner.
    bite_bg = mix(top, bot, 0.62)
    c.circle(738, 614, 27, bite_bg)
    c.arc(724, 622, 23, math.pi * 0.55, math.pi * 1.45, 7, NAVY)
    # Guilty face: wide eyes darting at the milk, frosting round mouth.
    c.line((492, 566), (528, 554), 10, NAVY)
    c.line((612, 566), (576, 554), 10, NAVY)
    eye(c, 514, 604, 26, look=(-0.6, -0.1))
    eye(c, 590, 604, 26, look=(-0.6, -0.1))
    c.ellipse(552, 682, 44, 30, CAKE_PINK)     # frosting smear
    c.ellipse(522, 668, 20, 14, CAKE_PINK)
    c.ellipse(584, 670, 18, 13, (250, 150, 188))
    c.ellipse(552, 680, 17, 21, NAVY)          # caught-mid-chew O
    c.ellipse(552, 684, 11, 14, (110, 40, 40))
    c.ellipse(552, 694, 8, 6, (240, 120, 140))
    c.ellipse(468, 658, 16, 11, (244, 150, 150))
    # Fork arm: a chunk of itself on the fork, halfway to its mouth.
    c.line((622, 788), (664, 732), 30, NAVY)
    c.line((622, 788), (664, 732), 18, CAKE_CREAM)
    c.line((664, 732), (632, 684), 14, NAVY)   # fork handle
    c.line((664, 732), (632, 684), 8, (190, 202, 216))
    c.circle(662, 730, 18, NAVY)
    c.circle(662, 730, 13, SKIN)
    for fx in (-16, 0, 16):                    # prongs under the chunk
        c.line((632, 684), (622 + fx, 648), 7, (140, 158, 180))
    # The incriminating chunk: mini slice, frosting on top, bite notch.
    c.poly([(566, 618), (674, 660), (566, 696)], NAVY)
    c.poly([(574, 626), (662, 660), (574, 688)], CAKE_SPONGE)
    c.poly([(574, 626), (662, 660), (626, 668), (574, 646)], CAKE_PINK)
    c.circle(674, 659, 13, CAKE_CREAM)
    # Crumbs on the plate.
    for cx, cy, cr in ((676, 826, 9), (712, 830, 7), (644, 830, 6)):
        c.circle(cx, cy, cr, CAKE_SPONGE)
        c.circle(cx - 2, cy - 3, cr * 0.5, CAKE_PINK)

    # Freeze lines round the cake: caught in the act.
    for a in (0.5, 0.9, 2.2, 2.6, 3.6, 5.6):
        x1 = 556 + 238 * math.cos(a)
        y1 = 596 + 238 * math.sin(a)
        x2 = 556 + 272 * math.cos(a)
        y2 = 596 + 272 * math.sin(a)
        if 110 < x1 < 735 and 300 < y1 < 820:
            c.line((x1, y1), (x2, y2), 9, GOLD)

    # Vignette corners to keep the night pressing in.
    for vx, vy in ((0, 0), (W, 0), (0, H), (W, H)):
        c.ellipse(vx, vy, 150, 150, NIGHT, alpha=0.35)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), draw().downsample())


if __name__ == "__main__":
    main()
