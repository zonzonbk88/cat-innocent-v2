#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

Stdlib-only procedural illustration. Renders at 2x supersample into an RGB
bytearray framebuffer with span-fill primitives, box-downscales to 1024x1024,
and writes a PNG by hand (zlib + struct). No external assets, no network.
"""
import math
import os
import struct
import sys
import zlib

SIZE = 1024          # output edge
SS = 2               # supersample factor
W = SIZE * SS        # framebuffer edge (2048)

# ---- warm palette (turquoise is reserved for the paint evidence) ----
WALL_TOP = (250, 238, 205)
WALL_BOT = (243, 214, 158)
FLOOR_TOP = (176, 118, 70)
FLOOR_BOT = (128, 78, 42)
FLOOR_SEAM = (148, 94, 54)
BASEBOARD = (255, 248, 230)
BASEBOARD_SH = (214, 182, 132)

# cat palette
ORANGE = (242, 148, 56)
ORANGE_L = (250, 170, 82)
ORANGE_D = (219, 112, 34)
STRIPE = (192, 88, 26)
CREAM = (255, 244, 222)
PINK = (246, 158, 168)
NOSE = (233, 104, 124)
IRIS = (196, 124, 28)
DARK = (52, 36, 26)
GOLD = (250, 198, 58)
GOLD_L = (255, 228, 138)
SHADOW = (146, 96, 58)
SHADOW_D = (128, 80, 46)

# the one cold saturated colour: the paint evidence
TURQ = (10, 178, 200)
TURQ_D = (6, 140, 162)
TURQ_L = (110, 224, 238)


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    """RGB framebuffer; all drawing coords are in 1024-space, scaled by SS."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, color):
        """Fill inclusive span [x0, x1] on framebuffer row y."""
        if y < 0 or y >= W:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= W:
            x1 = W - 1
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.buf[start:start + n * 3] = bytes(color) * n

    # -- primitives (1024-space coords) ---------------------------------
    def fill_rect(self, x, y, w, h, color):
        x0, x1 = int(round(x * SS)), int(round((x + w) * SS)) - 1
        for yy in range(int(round(y * SS)), int(round((y + h) * SS))):
            self._span(yy, x0, x1, color)

    def vgradient_rect(self, x, y, w, h, top, bot):
        x0, x1 = int(round(x * SS)), int(round((x + w) * SS)) - 1
        y0, y1 = int(round(y * SS)), int(round((y + h) * SS))
        span = max(1, y1 - y0 - 1)
        for yy in range(y0, y1):
            self._span(yy, x0, x1, _lerp(top, bot, (yy - y0) / span))

    def _ellipse_interval(self, yy, cx, cy, rx, ry, ca, sa):
        """x-interval of a (possibly rotated) ellipse on framebuffer row yy.

        Ellipse: ((dx*ca + dy*sa)/rx)^2 + ((-dx*sa + dy*ca)/ry)^2 <= 1
        with dy fixed per row -> quadratic in dx. Returns (x0, x1) or None.
        All args in framebuffer pixels.
        """
        dy = yy + 0.5 - cy
        # A*dx^2 + B*dx + C <= 0
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        B = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
        C = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
        disc = B * B - 4.0 * A * C
        if disc < 0:
            return None
        root = math.sqrt(disc)
        dx0 = (-B - root) / (2.0 * A)
        dx1 = (-B + root) / (2.0 * A)
        return (int(math.ceil(cx + dx0 - 0.5)), int(math.floor(cx + dx1 - 0.5)))

    def ellipse(self, cx, cy, rx, ry, color, angle=0.0):
        """Filled ellipse; angle in radians (rotation of the rx axis)."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        ca, sa = math.cos(angle), math.sin(angle)
        ext = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)  # vertical extent
        for yy in range(int(math.floor(cy - ext)), int(math.ceil(cy + ext)) + 1):
            iv = self._ellipse_interval(yy, cx, cy, rx, ry, ca, sa)
            if iv:
                self._span(yy, iv[0], iv[1], color)

    def ellipse_ring(self, cx, cy, rx, ry, thickness, color, angle=0.0):
        """Ellipse outline (for the halo) without painting the interior."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        t = thickness * SS
        ca, sa = math.cos(angle), math.sin(angle)
        ext = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        for yy in range(int(math.floor(cy - ext)), int(math.ceil(cy + ext)) + 1):
            outer = self._ellipse_interval(yy, cx, cy, rx, ry, ca, sa)
            if not outer:
                continue
            inner = self._ellipse_interval(yy, cx, cy, rx - t, ry - t, ca, sa)
            if not inner:
                self._span(yy, outer[0], outer[1], color)
            else:
                self._span(yy, outer[0], inner[0] - 1, color)
                self._span(yy, inner[1] + 1, outer[1], color)

    def polygon(self, points, color):
        """Scanline even-odd polygon fill; points are (x, y) in 1024-space."""
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(math.floor(min(ys))), int(math.ceil(max(ys))) + 1):
            yc = yy + 0.5
            nodes = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    nodes.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(math.ceil(nodes[i] - 0.5)),
                           int(math.floor(nodes[i + 1] - 0.5)), color)

    def rounded_rect(self, x, y, w, h, r, color):
        self.fill_rect(x + r, y, w - 2 * r, h, color)
        self.fill_rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        """Capsule: discs stamped along the segment (round caps/joins)."""
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length / max(1.0, width * 0.25)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, color)

    def thick_polyline(self, points, width, color):
        for i in range(len(points) - 1):
            self.thick_line(points[i][0], points[i][1],
                            points[i + 1][0], points[i + 1][1], width, color)

    # -- output ----------------------------------------------------------
    def downscale(self):
        """Box-downscale SSxSS blocks to a SIZE x SIZE RGB bytearray."""
        out = bytearray(SIZE * SIZE * 3)
        buf, stride = self.buf, W * 3
        area = SS * SS
        for y in range(SIZE):
            rows = [(y * SS + dy) * stride for dy in range(SS)]
            obase = y * SIZE * 3
            for x in range(SIZE):
                sx = x * SS * 3
                o = obase + x * 3
                for c in range(3):
                    total = 0
                    for rbase in rows:
                        p = rbase + sx + c
                        for _ in range(SS):
                            total += buf[p]
                            p += 3
                    out[o + c] = total // area
        return out


def write_png(path, rgb, size=SIZE):
    """Hand-written PNG: IHDR + IDAT (filter 0 per scanline) + IEND."""
    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8-bit RGB
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---- scene -------------------------------------------------------------
def draw_room(cv):
    horizon = 648
    cv.vgradient_rect(0, 0, SIZE, horizon, WALL_TOP, WALL_BOT)
    cv.vgradient_rect(0, horizon, SIZE, SIZE - horizon, FLOOR_TOP, FLOOR_BOT)
    # floor plank seams: horizontal rows + perspective verticals
    for y in range(horizon + 34, SIZE, 52):
        cv.fill_rect(0, y, SIZE, 2, FLOOR_SEAM)
    vx = SIZE / 2  # vanishing point x
    for fx in range(-512, SIZE + 513, 170):
        cv.thick_line(fx, SIZE, vx + (fx - vx) * 0.28, horizon, 2, FLOOR_SEAM)
    # baseboard
    cv.fill_rect(0, horizon - 26, SIZE, 26, BASEBOARD)
    cv.fill_rect(0, horizon - 4, SIZE, 4, BASEBOARD_SH)


def arc_points(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


CX = 660  # cat centre x (right of centre; evidence lives on the left)


def draw_cat(cv):
    # soft ground shadow
    cv.ellipse(CX, 908, 315, 46, SHADOW)
    cv.ellipse(CX, 904, 258, 36, SHADOW_D)

    # ---- body: pear silhouette, shading crescent on the right ----
    cv.ellipse(CX + 16, 712, 218, 228, ORANGE_D)       # shade side
    cv.ellipse(CX - 6, 706, 218, 228, ORANGE)          # main mass
    cv.ellipse(CX + 14, 796, 248, 148, ORANGE_D)       # haunch shade
    cv.ellipse(CX - 8, 790, 248, 148, ORANGE)          # haunches
    # haunch stripes (short angled strokes inside the silhouette)
    for sx, sy, ex, ey in ((CX - 232, 742, CX - 186, 762),
                           (CX - 240, 792, CX - 192, 806),
                           (CX - 228, 842, CX - 186, 848),
                           (CX + 224, 738, CX + 182, 760),
                           (CX + 234, 788, CX + 188, 802),
                           (CX + 222, 838, CX + 184, 844)):
        cv.thick_line(sx, sy, ex, ey, 15, STRIPE)
    # chest shadow under chin, then cream chest
    cv.ellipse(CX, 700, 112, 168, CREAM)
    cv.ellipse(CX, 596, 92, 66, CREAM)

    # ---- tail curled around the front of the haunches ----
    tail = arc_points(CX, 800, 270, 100, math.radians(-38),
                      math.radians(196), 40)
    cv.thick_polyline(tail, 54, ORANGE_D)
    tail_in = arc_points(CX, 796, 270, 100, math.radians(-38),
                         math.radians(196), 40)
    cv.thick_polyline(tail_in, 46, ORANGE)
    # tail stripes: radial strokes across the band
    for deg in (8, 42, 78, 114, 150):
        a = math.radians(deg)
        x0 = CX + 244 * math.cos(a)
        y0 = 796 + 86 * math.sin(a)
        x1 = CX + 294 * math.cos(a)
        y1 = 796 + 112 * math.sin(a)
        cv.thick_line(x0, y0, x1, y1, 15, STRIPE)

    # ---- front legs, neatly together; white paws ----
    for lx in (CX - 58, CX + 8):
        cv.rounded_rect(lx - 3, 640, 56, 238, 27, ORANGE_D)
        cv.rounded_rect(lx, 640, 50, 238, 25, ORANGE_L)
        # leg stripes
        cv.thick_line(lx + 9, 706, lx + 41, 696, 11, STRIPE)
    for px in (CX - 33, CX + 33):
        cv.ellipse(px, 884, 44, 27, CREAM)
        cv.thick_line(px - 14, 866, px - 14, 884, 4, (196, 160, 128))
        cv.thick_line(px + 14, 866, px + 14, 884, 4, (196, 160, 128))

    # ---- ears (behind head) ----
    for sgn in (-1, 1):
        bx = CX + sgn * 128
        cv.polygon([(bx - sgn * 52, 388), (CX + sgn * 108, 200),
                    (bx + sgn * 58, 322)], ORANGE_D)
        cv.polygon([(bx - sgn * 36, 376), (CX + sgn * 104, 228),
                    (bx + sgn * 42, 326)], ORANGE)
        cv.polygon([(bx - sgn * 14, 362), (CX + sgn * 98, 258),
                    (bx + sgn * 24, 328)], PINK)

    # ---- head ----
    cv.ellipse(CX + 12, 436, 188, 162, ORANGE_D)       # shade crescent
    cv.ellipse(CX - 4, 430, 188, 162, ORANGE)
    # forehead tabby stripes
    for dx, top in ((-58, 306), (-20, 292), (20, 292), (58, 306)):
        cv.thick_line(CX + dx, top, CX + dx * 1.08, top + 46, 14, STRIPE)
    # cheek stripes
    for sgn in (-1, 1):
        cv.thick_line(CX + sgn * 178, 452, CX + sgn * 132, 462, 12, STRIPE)
        cv.thick_line(CX + sgn * 172, 492, CX + sgn * 130, 494, 12, STRIPE)

    # muzzle
    cv.ellipse(CX, 512, 98, 64, CREAM)
    cv.ellipse(CX - 44, 500, 52, 42, CREAM)
    cv.ellipse(CX + 44, 500, 52, 42, CREAM)

    # ---- eyes looking up and to the side (innocent avoidance) ----
    for ex in (CX - 78, CX + 78):
        cv.ellipse(ex, 430, 43, 47, (255, 252, 246))   # sclera
        cv.ellipse(ex - 16, 408, 26, 30, IRIS)         # iris up-left
        cv.ellipse(ex - 18, 406, 12, 19, DARK)         # pupil
        cv.ellipse(ex - 25, 394, 7, 7, (255, 255, 255))  # highlight
        # upper lid line + raised brow
        lid = arc_points(ex, 428, 46, 52, math.radians(195),
                         math.radians(345), 16)
        cv.thick_polyline(lid, 7, STRIPE)
        brow = arc_points(ex - 4, 414, 52, 56, math.radians(205),
                          math.radians(330), 16)
        cv.thick_polyline(brow, 9, STRIPE)

    # nose + tiny mouth
    cv.polygon([(CX - 17, 486), (CX + 17, 486), (CX, 506)], NOSE)
    cv.ellipse(CX, 488, 17, 10, NOSE)
    cv.thick_line(CX, 506, CX, 516, 4, (170, 110, 96))
    for sgn in (-1, 1):
        mouth = arc_points(CX + sgn * 13, 514, 13, 10,
                           math.radians(15), math.radians(150), 10)
        cv.thick_polyline(mouth, 4.5, (170, 110, 96))

    # whiskers
    for sgn in (-1, 1):
        for i, dy in enumerate((-14, 2, 18)):
            cv.thick_line(CX + sgn * 52, 498 + dy,
                          CX + sgn * (196 + (i % 2) * 22), 486 + dy * 2.1,
                          3.5, (255, 250, 238))

    # ---- halo, tilted slightly ----
    cv.ellipse_ring(CX + 4, 238, 152, 40, 17, (214, 160, 34),
                    angle=math.radians(-5))
    cv.ellipse_ring(CX, 232, 152, 40, 15, GOLD, angle=math.radians(-5))
    cv.thick_line(CX - 118, 214, CX - 40, 200, 6, GOLD_L)


def paw_print(cv, x, y, angle, s=1.0):
    """One big turquoise paw print: main pad + four toes, rotated to heading."""
    ca, sa = math.cos(angle), math.sin(angle)

    def rot(dx, dy):
        return (x + (dx * ca - dy * sa) * s, y + (dx * sa + dy * ca) * s)

    px, py = rot(0, 8)
    cv.ellipse(px, py, 24 * s, 19 * s, TURQ, angle=angle)
    for dx, dy, r in ((-30, -12, 9), (-10, -26, 10), (10, -26, 10),
                      (30, -12, 9)):
        tx, ty = rot(dx, dy)
        cv.ellipse(tx, ty, r * s, (r + 2) * s, TURQ, angle=angle)


def draw_evidence(cv):
    # ---- tipped paint can, bottom-left, mouth toward the cat ----
    bx, by = 126, 788          # closed end centre
    mx, my = 274, 856          # open mouth centre
    dx, dy = mx - bx, my - by
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length      # axis unit vector
    px, py = -uy, ux                       # perpendicular
    r = 76                                 # can radius
    ang = math.atan2(dy, dx)

    def pt(t, off):
        return (bx + dx * t + px * off, by + dy * t + py * off)

    # can shadow + body (metal, shaded lower half)
    cv.ellipse(196, 908, 126, 23, SHADOW_D)
    cv.polygon([pt(0, -r), pt(1, -r), pt(1, r), pt(0, r)], (222, 226, 230))
    cv.polygon([pt(0, 6), pt(1, 6), pt(1, r), pt(0, r)], (188, 196, 204))
    cv.polygon([pt(0, -r), pt(1, -r), pt(1, -r + 22), pt(0, -r + 22)],
               (240, 243, 246))
    # turquoise label band with a white stripe
    cv.polygon([pt(0.30, -r), pt(0.74, -r), pt(0.74, r), pt(0.30, r)], TURQ)
    cv.polygon([pt(0.30, 18), pt(0.74, 18), pt(0.74, r), pt(0.30, r)], TURQ_D)
    cv.polygon([pt(0.30, -16), pt(0.74, -16), pt(0.74, 4), pt(0.30, 4)],
               (245, 250, 250))
    # closed end cap
    cv.ellipse(bx, by, 20, r, (196, 204, 212), angle=ang)
    cv.ellipse(bx, by, 12, r - 14, (214, 220, 226), angle=ang)
    # open mouth: metal rim, turquoise paint inside
    cv.ellipse(mx, my, 32, r, (176, 186, 196), angle=ang)
    cv.ellipse(mx, my, 24, r - 10, (226, 232, 238), angle=ang)
    cv.ellipse(mx + ux * 4, my + uy * 4, 18, r - 20, TURQ, angle=ang)
    cv.ellipse(mx + ux * 8, my + uy * 8 - 18, 8, 26, TURQ_L, angle=ang)
    # paint pouring from the mouth lip down to the puddle
    lip = pt(1.0, r - 6)
    cv.thick_polyline([lip, (lip[0] + 24, lip[1] + 22), (338, 908)], 20, TURQ)

    # ---- puddle ----
    cv.ellipse(326, 916, 100, 33, TURQ_D)
    cv.ellipse(322, 910, 96, 31, TURQ)
    cv.ellipse(268, 892, 52, 21, TURQ)
    cv.thick_line(274, 901, 338, 898, 8, TURQ_L)
    for sx, sy, sr in ((228, 928, 8), (270, 858, 7)):
        cv.ellipse(sx, sy, sr, sr * 0.7, TURQ)

    # ---- paw-print trail: puddle -> the cat's left front paw ----
    # hand-placed along a foreground curve, toes pointing at the cat
    for x, y, ang in ((466, 912, 0.50), (540, 952, 0.32), (600, 934, 0.14)):
        paw_print(cv, x, y, ang, s=1.24)


def draw_dipped_paw(cv):
    """The guilty paw: left front leg dipped in turquoise, with drips."""
    lx = CX - 58
    # paint coating the lower leg (slightly wavy top edge)
    cv.rounded_rect(lx, 828, 50, 52, 10, TURQ)
    for dx in (8, 25, 42):
        cv.ellipse(lx + dx, 836, 9, 9, TURQ)            # wavy paint line
    cv.thick_line(lx + 11, 838, lx + 11, 866, 6, TURQ_L)  # wet highlight
    # paw itself, fully painted
    cv.ellipse(CX - 33, 884, 48, 27, TURQ)
    cv.thick_line(CX - 47, 866, CX - 47, 886, 4, TURQ_D)
    cv.thick_line(CX - 19, 866, CX - 19, 886, 4, TURQ_D)
    # drips and splatter around the paw
    for sx, sy, sr in ((CX + 4, 920, 7),):
        cv.ellipse(sx, sy, sr, sr * 0.65, TURQ)


def render():
    cv = Canvas()
    draw_room(cv)
    draw_cat(cv)
    draw_evidence(cv)
    draw_dipped_paw(cv)
    return cv.downscale()


def main(argv):
    rgb = render()
    if len(argv) > 1:
        out = argv[1]
    else:
        out = "/output/entry.png"
        try:
            os.makedirs("/output", exist_ok=True)
            with open(out, "ab"):
                pass
        except OSError:
            out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "entry.png")
    n = write_png(out, rgb)
    print("wrote %s (%d bytes)" % (out, n))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
