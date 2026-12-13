#!/usr/bin/env python3
"""The Cat Is Innocent.

Draws one single-frame picture, with the Python standard library only:
a composed orange cat sits primly under a little halo, eyes wide and
looking away, while a toppled flowerpot spills soil beside it and a
trail of big muddy pawprints leads straight from the spill to the
cat's own muddy front paws.  No caption: the pawprints carry the joke.

The scene is rendered at twice the final size and box-downsampled, so
the flat shapes get smooth edges.  Output is a deterministic
1024x1024 PNG written to /output/entry.png.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE pixels
SS = 2               # supersampling factor while drawing
W = SIZE * SS
H = SIZE * SS

# Palette (RGB tuples).
CREAM = (255, 241, 214)
MINT = (176, 224, 204)
FLOOR = (226, 188, 138)
FLOOR_LINE = (201, 158, 104)
RUG = (240, 205, 160)
SHADOW = (205, 164, 112)
ORANGE = (246, 152, 56)
ORANGE_DARK = (205, 100, 34)
CREAM_FUR = (255, 238, 205)
PINK = (248, 145, 165)
INK = (52, 36, 28)
WHITE = (255, 255, 255)
GOLD = (250, 196, 48)
TERRA = (192, 76, 46)
TERRA_DARK = (158, 56, 34)
SOIL = (76, 49, 32)
LEAF = (54, 162, 82)
LEAF_DARK = (38, 128, 66)


class Canvas:
    """A tiny RGB raster with the few shape primitives the scene needs."""

    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.px = bytearray(background * (width * height))

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.height:
            return
        x0 = max(0, x0)
        x1 = min(self.width - 1, x1)
        if x1 < x0:
            return
        row = y * self.width * 3
        self.px[row + x0 * 3:row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), color)

    def ellipse(self, cx, cy, rx, ry, color, angle=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        if angle == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                t = (y - cy) / ry
                if abs(t) > 1.0:
                    continue
                dx = rx * math.sqrt(1.0 - t * t)
                self._span(y, int(cx - dx), int(cx + dx), color)
            return
        ca, sa = math.cos(angle), math.sin(angle)
        reach = int(math.hypot(rx, ry)) + 1
        for y in range(int(cy) - reach, int(cy) + reach + 1):
            for x in range(int(cx) - reach, int(cx) + reach + 1):
                dx, dy = x - cx, y - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                if u * u + v * v <= 1.0 and 0 <= x < self.width and 0 <= y < self.height:
                    i = (y * self.width + x) * 3
                    self.px[i:i + 3] = bytes(color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, x0, y0, x1, y1, width, color):
        """A thick round-capped segment."""
        x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
        r = width * SS / 2.0
        vx, vy = x1 - x0, y1 - y0
        length2 = vx * vx + vy * vy or 1.0
        for y in range(int(min(y0, y1) - r), int(max(y0, y1) + r) + 1):
            for x in range(int(min(x0, x1) - r), int(max(x0, x1) + r) + 1):
                t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / length2))
                dx, dy = x - (x0 + t * vx), y - (y0 + t * vy)
                if dx * dx + dy * dy <= r * r and 0 <= x < self.width and 0 <= y < self.height:
                    i = (y * self.width + x) * 3
                    self.px[i:i + 3] = bytes(color)

    def curve(self, p0, p1, p2, width, color):
        """A quadratic Bezier, stamped with circles."""
        steps = 90
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            self.circle(x, y, width / 2.0, color)

    def pawprint(self, cx, cy, size, angle, color):
        """One unmistakable muddy pawprint: a pad plus four toes."""
        ca, sa = math.cos(angle), math.sin(angle)

        def place(dx, dy):
            return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca

        x, y = place(0, size * 0.30)
        self.ellipse(x, y, size * 0.70, size * 0.56, color, angle)
        for dx, dy in ((-0.68, -0.28), (-0.24, -0.56), (0.24, -0.56), (0.68, -0.28)):
            x, y = place(dx * size, dy * size)
            self.ellipse(x, y, size * 0.27, size * 0.36, color, angle)


def draw_scene():
    c = Canvas(W, H, CREAM)

    # Room: cream wall, a mint disc framing the cat, light wooden floor.
    c.circle(395, 470, 365, MINT)
    c.rect(0, 728, SIZE, SIZE, FLOOR)
    c.rect(0, 712, SIZE, 732, WHITE)
    for y in (800, 880, 960):
        c.rect(0, y, SIZE, y + 5, FLOOR_LINE)
    c.ellipse(500, 905, 470, 105, RUG)
    c.ellipse(405, 945, 250, 52, SHADOW)
    c.ellipse(800, 870, 215, 48, SHADOW)

    # The crime scene, right: a flowerpot toppled on its side, its open
    # mouth facing the cat, soil spilling out toward it.
    c.ellipse(672, 842, 118, 42, SOIL)                # spilled soil
    c.ellipse(712, 820, 82, 34, SOIL)
    for x, y, r in ((585, 862, 13), (620, 882, 10), (760, 866, 12)):
        c.circle(x, y, r, SOIL)                        # stray clods
    c.polygon([(588, 884), (628, 866), (634, 896)], TERRA)   # pot shard
    # Plant sprawling out of the mouth, leaves fanning up beside the cat.
    c.curve((725, 685), (665, 580), (620, 545), 13, LEAF_DARK)
    c.curve((725, 715), (675, 640), (640, 625), 13, LEAF_DARK)
    for x, y, a in ((612, 532, -0.6), (668, 505, -0.15), (718, 545, 0.45),
                    (632, 628, 0.65), (688, 600, 0.15), (735, 632, -0.5)):
        c.ellipse(x, y, 52, 24, LEAF, a)
        c.ellipse(x, y, 34, 13, LEAF_DARK, a)
    # Pot body: mouth at left, narrower base at right.
    c.polygon([(722, 592), (922, 638), (922, 788), (722, 832)], TERRA)
    c.polygon([(722, 592), (922, 638), (922, 690), (722, 655)], TERRA_DARK)
    c.ellipse(925, 713, 34, 76, TERRA_DARK)            # base
    c.ellipse(722, 712, 50, 122, TERRA_DARK)           # rim
    c.ellipse(722, 712, 34, 100, SOIL)                 # soil inside mouth

    # The giveaway: big muddy pawprints marching from the spill,
    # across the rug, straight to the cat's front paws.
    c.pawprint(728, 922, 44, -1.20, SOIL)
    c.pawprint(632, 958, 46, -1.70, SOIL)
    c.pawprint(545, 922, 46, -1.25, SOIL)

    # The suspect, left: sitting up very straight, paws together.
    c.curve((215, 815), (105, 900), (235, 962), 58, ORANGE)       # tail
    c.curve((150, 905), (185, 945), (235, 962), 58, ORANGE_DARK)  # tail tip
    c.ellipse(405, 725, 208, 238, ORANGE)              # body
    c.ellipse(405, 775, 118, 165, CREAM_FUR)           # belly
    for x in (245, 565):                               # flank stripes
        for y in (660, 725, 790):
            c.line(x - 28, y, x + 28, y + 16, 17, ORANGE_DARK)
    c.ellipse(332, 800, 54, 150, ORANGE)               # front legs
    c.ellipse(478, 800, 54, 150, ORANGE)
    c.line(405, 680, 405, 905, 7, ORANGE_DARK)          # leg seam

    # Ears, then the big round head.
    c.polygon([(238, 330), (268, 138), (392, 248)], ORANGE)
    c.polygon([(418, 248), (545, 138), (572, 330)], ORANGE)
    c.polygon([(272, 300), (290, 190), (362, 258)], PINK)
    c.polygon([(450, 258), (522, 190), (540, 300)], PINK)
    c.ellipse(405, 385, 218, 198, ORANGE)
    for x in (350, 405, 460):                          # forehead stripes
        c.line(x, 205, x, 262, 19, ORANGE_DARK)
    c.ellipse(405, 482, 102, 66, CREAM_FUR)            # muzzle

    # Perfectly innocent face: huge eyes looking up and away from the
    # pot, raised brows, tiny mouth.  A speck of soil on one cheek.
    for x in (318, 492):
        c.ellipse(x, 368, 54, 70, WHITE)
        c.ellipse(x - 22, 330, 25, 36, INK)           # pupils up-left
        c.circle(x - 30, 316, 9, WHITE)
        c.curve((x - 52, 282), (x, 258), (x + 52, 282), 11, ORANGE_DARK)
    c.polygon([(382, 448), (428, 448), (405, 476)], PINK)   # nose
    c.curve((405, 476), (388, 498), (362, 490), 8, INK)     # mouth
    c.curve((405, 476), (422, 498), (448, 490), 8, INK)
    for side in (-1, 1):                               # whiskers
        for dy in (-18, 4, 26):
            c.line(405 + side * 70, 468 + dy // 2,
                   405 + side * 205, 452 + dy, 6, INK)
    c.circle(562, 498, 14, SOIL)                       # soil speck
    c.circle(585, 522, 9, SOIL)

    # Front paws together -- and unmistakably muddy.
    for x in (322, 488):
        c.ellipse(x, 932, 76, 44, ORANGE)
        c.ellipse(x, 918, 62, 32, SOIL)
        c.circle(x - 34, 900, 14, SOIL)
        c.circle(x + 36, 902, 12, SOIL)
        for dx in (-26, 0, 26):
            c.line(x + dx, 940, x + dx, 962, 6, ORANGE_DARK)

    # A little halo, because of course the cat did nothing at all.
    for i in range(161):
        t = i / 160 * 2 * math.pi
        x = 405 + 128 * math.cos(t)
        y = 112 + 30 * math.sin(t) - 14 * math.cos(t)
        c.circle(x, y, 11, GOLD)

    return c


def downsample(canvas):
    """Box-downsample the supersampled canvas to SIZE x SIZE RGB rows."""
    rows = []
    src, sw = canvas.px, canvas.width
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * sw + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += src[i]
                    acc[1] += src[i + 1]
                    acc[2] += src[i + 2]
            n = SS * SS
            row[x * 3:x * 3 + 3] = bytes((acc[0] // n, acc[1] // n, acc[2] // n))
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample(draw_scene()))
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), SIZE, SIZE))


if __name__ == "__main__":
    main()
