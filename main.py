#!/usr/bin/env python3
"""Caught Red-Pawed: guilty dog beside a ruined Christmas dinner.

Judge brief: instant laugh first, story at a glance, fake-innocence
expression, craft. So: a GIANT dog head fills the frame, huge shiny
eyes glancing away, brows up in the classic guilty arch, gravy all
over its muzzle, a drumstick bone still sticking out of its mouth
corner, one paw planted on the overturned turkey platter. Crooked
Santa hat, tilted tree, cranberry splat and a gravy pawprint trail
tell the rest. Dark pine-green room + warm halo so the golden dog
pops at thumbnail size; 3-tone shading, rim light, thick outlines.

Renderer: pure-stdlib supersampled rasterizer (2x, box downsample);
the kit only guarantees python3.13 in the grader, no Pillow.
Writes /output/entry.png (1024x1024), else ./entry.png.
"""
import math
import os
import struct
import zlib

S = 2
W = H = 1024
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)
_tables = {}

INK = (43, 26, 18)
FUR = (216, 150, 84)
FUR_SH = (176, 108, 54)
FUR_HI = (242, 192, 122)
FUR_D = (128, 74, 36)
EAR = (110, 62, 32)
EAR_SH = (82, 44, 22)
CREAM = (250, 232, 204)
CREAM_SH = (232, 204, 164)
WHITE = (255, 255, 255)
PINK = (244, 150, 150)
RED = (198, 40, 48)
RED_SH = (150, 26, 36)
GREEN = (34, 96, 58)
GREEN_D = (20, 64, 40)
GOLD = (246, 196, 84)
GRAVY = (122, 72, 34)
GRAVY_L = (166, 106, 54)
TURKEY = (196, 116, 56)
TURKEY_D = (150, 78, 36)
CRAN = (172, 24, 44)
SILVER = (206, 216, 224)
SILVER_SH = (150, 164, 178)


def _blend_span(y, x0, x1, color, alpha):
    x0 = max(0, x0)
    x1 = min(CW, x1)
    if x1 <= x0 or not 0 <= y < CH:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(color) * n
        return
    a = alpha / 255.0
    for k in range(3):
        key = (color[k], alpha)
        table = _tables.get(key)
        if table is None:
            c = color[k]
            table = bytes(int(v * (1 - a) + c * a) for v in range(256))
            _tables[key] = table
        seg = bytes(buf[i + k:i + n * 3:3]).translate(table)
        buf[i + k:i + n * 3:3] = seg


def _split(fill):
    return fill[:3], (fill[3] if len(fill) > 3 else 255)


def ellipse(box, fill):
    color, alpha = _split(fill)
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    rx, ry = (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    if rx <= 0 or ry <= 0:
        return
    for y in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = (y / S - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _blend_span(y, int((cx - dx) * S), int((cx + dx) * S), color, alpha)


def poly(pts, fill):
    color, alpha = _split(fill)
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys) * S), int(max(ys) * S) + 1):
        py = y / S
        nodes = []
        for i in range(n):
            xi, yi = pts[i]
            xj, yj = pts[(i + 1) % n]
            if (yi > py) != (yj > py):
                nodes.append(xi + (py - yi) * (xj - xi) / (yj - yi))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            _blend_span(y, int(a * S), int(b * S), color, alpha)


def _disc(cx, cy, r, color, alpha):
    ellipse((cx - r, cy - r, cx + r, cy + r), color + (alpha,))


def line(pts, fill, width):
    color, alpha = _split(fill)
    r = width / 2
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * r, dx / length * r
        poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
              (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color + (alpha,))
        _disc(x0, y0, r, color, alpha)
    _disc(pts[-1][0], pts[-1][1], r, color, alpha)


def arc(box, start, end, fill, width):
    color, alpha = _split(fill)
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    rx, ry = (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    steps = max(8, int(abs(end - start) * max(rx, ry) / 40))
    for i in range(steps + 1):
        ang = math.radians(start + (end - start) * i / steps)
        _disc(cx + rx * math.cos(ang), cy + ry * math.sin(ang),
              width / 2, color, alpha)


def bez(p0, p1, p2, p3, n=28):
    return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b
                  + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                  for a, b, c, d in zip(p0, p1, p2, p3))
            for t in (i / n for i in range(n + 1))]


def rot_pts(pts, cx, cy, deg):
    ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(cx + (x - cx) * ca - (y - cy) * sa,
             cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def ellipse_rot(cx, cy, rx, ry, deg, fill):
    pts = [(cx + rx * math.cos(2 * math.pi * i / 48),
            cy + ry * math.sin(2 * math.pi * i / 48)) for i in range(48)]
    poly(rot_pts(pts, cx, cy, deg), fill)


def background():
    # dark pine-green room, banded gradient, warm floor
    for i in range(24):
        t = i / 23
        col = tuple(int(a + (b - a) * t) for a, b in
                    zip((16, 52, 44), (38, 104, 72)))
        poly([(0, i * 34), (1024, i * 34), (1024, i * 34 + 36),
              (0, i * 34 + 36)], col)
    poly([(0, 812), (1024, 812), (1024, 1024), (0, 1024)], (96, 52, 34))
    poly([(0, 812), (1024, 812), (1024, 848), (0, 848)], (128, 74, 44))
    for x in range(60, 1024, 150):
        line([(x, 852), (x - 40, 1024)], (74, 40, 26), 7)
    # warm spotlight halo behind the giant head
    for i in range(28, 0, -1):
        f = i / 28
        ellipse((600 - 520 * f, 420 - 460 * f, 600 + 520 * f, 420 + 460 * f),
                (255, 206, 120, 7))
    # string lights across the top
    for seg in range(3):
        pts = bez((seg * 360 - 40, 26), (seg * 360 + 90, 120),
                  (seg * 360 + 250, 120), (seg * 360 + 380, 26), 30)
        line(pts, INK, 5)
        for j in range(2, 30, 4):
            x, y = pts[j]
            col = (RED, GOLD, (96, 200, 220), PINK)[(j // 4 + seg) % 4]
            ellipse((x - 17, y + 2, x + 17, y + 38), col + (70,))
            ellipse((x - 10, y + 6, x + 10, y + 32), col)
            ellipse((x - 5, y + 10, x + 1, y + 20), WHITE + (220,))


def tilted_tree():
    # Christmas tree leaning hard left, ornaments sliding off
    cx, base = 128, 820
    poly([(cx - 18, base), (cx + 18, base), (cx + 12, base - 90),
          (cx - 12, base - 90)], (90, 54, 32))
    for i, (w, y) in enumerate(((230, 820), (186, 690), (138, 566),
                                (88, 452))):
        lean = -i * 26
        poly([(cx - w + lean, y), (cx + w + lean, y),
              (cx + lean - 14, y - 170)], GREEN_D if i % 2 else GREEN)
        poly([(cx - w + lean, y), (cx + lean - 14, y - 170),
              (cx - 30 + lean, y - 40)], (52, 132, 78, 160))
    # star, knocked sideways at the top
    sx, sy = cx - 92, 300
    star = []
    for i in range(10):
        a = math.pi * i / 5 - 0.9
        r = 44 if i % 2 == 0 else 19
        star.append((sx + r * math.cos(a), sy + r * math.sin(a)))
    poly(star, GOLD)
    ellipse((sx - 10, sy - 10, sx + 10, sy + 10), (255, 230, 160))
    # ornaments on tree + two escaped onto the floor
    for x, y, col in ((70, 760, RED), (180, 716, GOLD), (96, 624, GOLD),
                      (168, 590, RED), (70, 512, (96, 200, 220)),
                      (128, 470, RED)):
        ellipse((x - 17, y - 17, x + 17, y + 17), col)
        ellipse((x - 8, y - 11, x, y - 3), WHITE + (230,))
    for x, y, col in ((268, 962, RED), (342, 990, GOLD)):
        ellipse((x - 24, y - 24, x + 24, y + 24), col)
        ellipse((x - 12, y - 16, x - 2, y - 5), WHITE + (230,))


def ruined_dinner():
    # overturned silver platter, foreground left, turkey sliding off
    ellipse_rot(268, 916, 238, 66, -8, INK)
    ellipse_rot(268, 908, 232, 62, -8, SILVER)
    ellipse_rot(268, 902, 188, 46, -8, SILVER_SH)
    ellipse_rot(252, 896, 150, 34, -8, (226, 234, 240))
    # half-eaten turkey body tipped on the platter
    ellipse_rot(238, 838, 158, 96, -14, INK)
    ellipse_rot(238, 832, 150, 90, -14, TURKEY)
    ellipse_rot(196, 800, 96, 52, -14, (222, 150, 82, 170))
    ellipse_rot(300, 866, 92, 48, -14, TURKEY_D + (150,))
    # bite taken out of the top: pale meat crescent
    ellipse_rot(322, 782, 62, 40, -20, CREAM)
    ellipse_rot(338, 770, 44, 30, -20, (240, 214, 176))
    # remaining drumstick on the bird
    line([(150, 790), (96, 726)], TURKEY_D, 62)
    line([(150, 790), (102, 734)], TURKEY, 48)
    ellipse((66, 694, 118, 746), CREAM)
    ellipse((86, 688, 132, 732), CREAM)
    # gravy pool under the platter + cranberry splat + escaped veg,
    # all kept on the floor left of the sweater so nothing floats
    ellipse((24, 958, 470, 1018), GRAVY)
    ellipse((80, 966, 380, 1004), GRAVY_L + (170,))
    ellipse((130, 972, 270, 992), (255, 236, 210, 110))
    for x, y, r in ((452, 952, 28), (492, 978, 18), (414, 988, 15)):
        ellipse((x - r, y - r * .55, x + r, y + r * .55), CRAN)
        ellipse((x - r * .4, y - r * .3, x, y), (255, 170, 180, 200))
    for x, y in ((470, 922), (436, 940), (498, 944), (404, 918)):
        ellipse((x - 13, y - 13, x + 13, y + 13), (86, 178, 84))
        ellipse((x - 6, y - 8, x, y - 2), WHITE + (200,))
    for x, y, d in ((452, 906, 24), (500, 968, -30)):
        ellipse_rot(x, y, 30, 11, d, (240, 128, 44))
    # broken plate shards on the floor
    poly([(486, 896), (552, 884), (530, 926), (492, 922)], WHITE)
    poly([(556, 912), (606, 904), (588, 938)], (226, 234, 240))
    # glaze streaks so the turkey reads roasted, not a loaf
    arc((120, 756, 360, 900), 196, 300, (255, 214, 150, 190), 16)
    arc((150, 786, 330, 896), 210, 292, TURKEY_D + (170,), 12)


def dog_body():
    # red Christmas sweater body under the giant head
    ellipse((330, 712, 1010, 1070), INK)
    ellipse((344, 720, 996, 1060), RED)
    ellipse((700, 730, 996, 1040), RED_SH + (140,))
    ellipse((344, 736, 560, 1000), (224, 84, 84, 120))
    # sweater cream zigzag + collar
    zig = []
    for i in range(9):
        zig.append((400 + i * 68, 884 + (34 if i % 2 else -6)))
    line(zig, CREAM, 20)
    ellipse((470, 700, 860, 806), CREAM)
    ellipse((470, 700, 860, 762), WHITE)
    # right front leg planted primly, cream paw
    line([(846, 852), (846, 986)], INK, 112)
    line([(846, 852), (846, 986)], FUR_SH, 94)
    ellipse((768, 968, 928, 1034), INK)
    ellipse((778, 974, 918, 1028), CREAM)
    for dx in (818, 850, 882):
        line([(dx, 990), (dx, 1018)], FUR_D, 7)


def guilty_paw():
    # left arm reaching down-left; paw STILL on the platter rim
    arm = bez((520, 836), (448, 848), (402, 862), (372, 884), 24)
    line(arm, INK, 104)
    line(arm, FUR, 86)
    line(arm[2:12], FUR_HI, 28)
    ellipse((300, 848, 446, 950), INK)
    ellipse((310, 856, 436, 942), CREAM)
    ellipse((310, 856, 436, 902), WHITE + (150,))
    for dx in (344, 374, 404):
        line([(dx, 884), (dx - 4, 926)], FUR_D, 8)
    # gravy-wet toes: the evidence
    ellipse((318, 906, 430, 944), GRAVY + (225,))


def dog_head():
    cx, cy = 612, 436
    # long floppy ears, dark brown, framing the face
    for sgn in (-1, 1):
        ear = bez((cx + sgn * 252, cy - 238), (cx + sgn * 392, cy - 160),
                  (cx + sgn * 396, cy + 190), (cx + sgn * 268, cy + 300), 30)
        line(ear, INK, 168)
        line(ear, EAR if sgn < 0 else EAR_SH, 148)
        line(ear[4:20], (146, 90, 48, 150), 52)
    # giant head: ink silhouette, base, 3-tone shading
    ellipse((cx - 352, cy - 322, cx + 352, cy + 322), INK)
    ellipse((cx - 340, cy - 310, cx + 340, cy + 310), FUR)
    ellipse((cx + 80, cy - 292, cx + 340, cy + 292), FUR_SH + (115,))
    ellipse((cx - 340, cy - 292, cx - 120, cy + 170), FUR_HI + (105,))
    # cream blaze up the forehead
    ellipse((cx - 66, cy - 312, cx + 66, cy - 60), CREAM + (210,))
    # cream muzzle, big and low
    ellipse((cx - 224, cy + 52, cx + 224, cy + 316), CREAM)
    ellipse((cx + 60, cy + 84, cx + 224, cy + 298), CREAM_SH + (120,))
    # rim light hugging the silhouette
    arc((cx - 346, cy - 316, cx + 346, cy + 316), -52, -8,
        (150, 226, 220, 235), 12)
    arc((cx - 346, cy - 316, cx + 346, cy + 316), 198, 242,
        (255, 226, 160, 220), 10)
    # guilty brows: inner ends raised high, the classic arch
    line(bez((cx - 236, cy - 148), (cx - 150, cy - 214),
             (cx - 70, cy - 226), (cx - 22, cy - 196)), FUR_D, 18)
    line(bez((cx + 22, cy - 196), (cx + 70, cy - 226),
             (cx + 150, cy - 214), (cx + 236, cy - 148)), FUR_D, 18)
    # HUGE shiny eyes glancing up-left, away from the dinner
    for ex in (cx - 148, cx + 148):
        ellipse((ex - 102, cy - 150, ex + 102, cy + 92), INK)
        ellipse((ex - 94, cy - 142, ex + 94, cy + 84), WHITE)
        ellipse((ex - 94, cy - 142, ex + 94, cy - 42), (226, 240, 244, 160))
        ellipse((ex - 72, cy - 134, ex + 30, cy + 14), (96, 58, 30))
        ellipse((ex - 72, cy - 134, ex + 30, cy - 52), (150, 98, 52, 170))
        ellipse((ex - 52, cy - 120, ex + 4, cy + 2), INK)
        ellipse((ex - 66, cy - 142, ex - 28, cy - 104), WHITE)
        ellipse((ex - 6, cy - 58, ex + 14, cy - 38), WHITE)
        arc((ex - 94, cy - 142, ex + 94, cy + 84), 182, 356, INK, 13)
        # droopy lower lids: wounded innocence
        arc((ex - 80, cy - 46, ex + 80, cy + 92), 18, 162, PINK + (170,), 9)
    # big wet nose
    ellipse((cx - 82, cy + 96, cx + 82, cy + 196), INK)
    ellipse((cx - 56, cy + 108, cx - 6, cy + 142), (120, 96, 88, 220))
    ellipse((cx - 44, cy + 112, cx - 16, cy + 132), WHITE + (235,))
    # mouth: tight guilty line, drumstick bone sticking out the corner
    line(bez((cx - 108, cy + 248), (cx - 40, cy + 232),
             (cx + 60, cy + 232), (cx + 122, cy + 244)), INK, 11)
    line([(cx + 112, cy + 240), (cx + 238, cy + 196)], CREAM, 34)
    ellipse((cx + 222, cy + 158, cx + 282, cy + 218), CREAM)
    ellipse((cx + 240, cy + 196, cx + 298, cy + 252), CREAM)
    ellipse((cx + 236, cy + 170, cx + 262, cy + 194), WHITE)
    # gravy smear low on the muzzle + short rounded chin drips
    ellipse((cx - 190, cy + 196, cx - 96, cy + 262), GRAVY + (215,))
    ellipse((cx - 166, cy + 210, cx - 118, cy + 244), GRAVY_L + (200,))
    ellipse((cx - 120, cy + 238, cx - 40, cy + 282), GRAVY + (190,))
    for dx, ln in ((-132, 34), (-58, 48), (44, 30), (98, 42)):
        line([(cx + dx, cy + 252), (cx + dx, cy + 252 + ln)], GRAVY, 26)
        ellipse((cx + dx - 16, cy + 246 + ln, cx + dx + 16,
                 cy + 282 + ln), GRAVY)
    ellipse((cx + 128, cy + 150, cx + 196, cy + 210), CRAN + (200,))
    # blush
    ellipse((cx - 296, cy + 92, cx - 186, cy + 152), PINK + (140,))
    ellipse((cx + 186, cy + 92, cx + 296, cy + 152), PINK + (140,))
    # sweat drops: the act is not holding
    for sx, sy, s in ((cx - 386, cy - 208, 1.0), (cx + 392, cy - 140, 0.8)):
        ellipse((sx - 24 * s, sy - 8 * s, sx + 24 * s, sy + 58 * s),
                (140, 216, 244))
        poly([(sx - 20 * s, sy + 6 * s), (sx + 20 * s, sy + 6 * s),
              (sx, sy - 52 * s)], (140, 216, 244))
        ellipse((sx - 12 * s, sy + 8 * s, sx + 2 * s, sy + 26 * s),
                WHITE + (235,))


def santa_hat():
    # crooked Santa hat flopped over the right ear
    hat = [(398, 196), (560, 66), (760, 84), (884, 210), (806, 238),
           (640, 150), (470, 238)]
    poly([(x, y - 8) for x, y in hat], INK)
    poly(hat, RED)
    poly([(560, 66), (760, 84), (884, 210), (806, 238), (700, 128)],
         RED_SH + (150,))
    # white brim, tilted
    brim = rot_pts([(392, 196), (880, 196), (880, 262), (392, 262)],
                   636, 229, -7)
    poly([(x, y - 6) for x, y in brim], INK)
    poly(brim, WHITE)
    poly(rot_pts([(392, 238), (880, 238), (880, 262), (392, 262)],
                 636, 250, -7), (216, 228, 238))
    # pom-pom dangling by the ear
    ellipse((842, 196, 942, 296), INK)
    ellipse((850, 204, 934, 288), WHITE)
    ellipse((866, 216, 902, 248), (255, 255, 255))


def pawprint(cx, cy, scale, deg):
    pad = [(cx + 52 * scale * math.cos(2 * math.pi * i / 36),
            cy + 34 * scale * math.sin(2 * math.pi * i / 36))
           for i in range(36)]
    poly(rot_pts(pad, cx, cy, deg), GRAVY + (225,))
    for dx, dy in ((-52, -34), (-18, -48), (18, -48), (52, -34)):
        toe = [(cx + dx * scale + 17 * scale * math.cos(2 * math.pi * i / 24),
                cy + dy * scale + 22 * scale * math.sin(2 * math.pi * i / 24))
               for i in range(24)]
        poly(rot_pts(toe, cx, cy, deg), GRAVY + (225,))


def save_png(path):
    raw = bytearray()
    stride = CW * 3
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * stride
        r1 = r0 + stride
        out = bytearray(W * 3)
        for x in range(W):
            i = x * 6
            j = x * 3
            out[j] = (buf[r0 + i] + buf[r0 + i + 3]
                      + buf[r1 + i] + buf[r1 + i + 3]) >> 2
            out[j + 1] = (buf[r0 + i + 1] + buf[r0 + i + 4]
                          + buf[r1 + i + 1] + buf[r1 + i + 4]) >> 2
            out[j + 2] = (buf[r0 + i + 2] + buf[r0 + i + 5]
                          + buf[r1 + i + 2] + buf[r1 + i + 5]) >> 2
        raw += out

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    background()
    tilted_tree()
    # contact shadows
    ellipse((330, 966, 1010, 1030), (30, 16, 10, 110))
    ellipse((30, 946, 560, 1010), (30, 16, 10, 100))
    dog_body()
    ruined_dinner()
    guilty_paw()
    dog_head()
    santa_hat()
    # one gravy pawprint on the floorboards, dinner -> dog
    pawprint(548, 990, 0.72, -14)
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    size = save_png(path)
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
