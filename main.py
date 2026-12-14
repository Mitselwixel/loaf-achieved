#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted kitchen robot presents its first sourdough.

Procedural 1024x1024 PNG rendered with the standard library only.
The scene is drawn at 2x supersampling with simple shape primitives,
box-downsampled for soft edges, and encoded as PNG via zlib/struct.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

# RGB framebuffer at supersampled resolution.
buf = bytearray(W * H * 3)


def _blend_row(y, x0, x1, color, alpha):
    """Fill span [x0, x1) on row y, blending when alpha < 1."""
    x0 = max(0, x0)
    x1 = min(W, x1)
    if x1 <= x0 or y < 0 or y >= H:
        return
    base = (y * W + x0) * 3
    if alpha >= 1.0:
        buf[base:base + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
        return
    r, g, b = color
    inv = 1.0 - alpha
    for i in range(base, base + (x1 - x0) * 3, 3):
        buf[i] = int(buf[i] * inv + r * alpha)
        buf[i + 1] = int(buf[i + 1] * inv + g * alpha)
        buf[i + 2] = int(buf[i + 2] * inv + b * alpha)


def rect(x, y, w, h, color, alpha=1.0):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS), int((y + h) * SS)
    for yy in range(y0, y1):
        _blend_row(yy, x0, x1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    y0 = int((cy - ry) * SS)
    y1 = int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        dy = (yy / SS - cy) / ry
        if abs(dy) >= 1.0:
            continue
        span = rx * math.sqrt(1.0 - dy * dy)
        _blend_row(yy, int((cx - span) * SS), int((cx + span) * SS), color, alpha)


def rot_ellipse(cx, cy, rx, ry, deg, color, alpha=1.0):
    """Ellipse rotated by deg degrees (clockwise on screen)."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    reach = math.hypot(rx, ry)
    x0, x1 = int((cx - reach) * SS), int((cx + reach) * SS)
    y0, y1 = int((cy - reach) * SS), int((cy + reach) * SS)
    for yy in range(max(0, y0), min(H, y1)):
        py = yy / SS - cy
        run_start = None
        for xx in range(max(0, x0), min(W, x1) + 1):
            inside = False
            if xx < min(W, x1):
                px = xx / SS - cx
                u = (px * ca + py * sa) / rx
                v = (-px * sa + py * ca) / ry
                inside = u * u + v * v <= 1.0
            if inside and run_start is None:
                run_start = xx
            elif not inside and run_start is not None:
                _blend_row(yy, run_start, xx, color, alpha)
                run_start = None


def polygon(points, color, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _blend_row(yy, int(nodes[i]), int(nodes[i + 1]), color, alpha)


def capsule(x1, y1, x2, y2, radius, color, alpha=1.0):
    """Thick line segment with round caps."""
    minx = int((min(x1, x2) - radius) * SS)
    maxx = int((max(x1, x2) + radius) * SS)
    miny = int((min(y1, y2) - radius) * SS)
    maxy = int((max(y1, y2) + radius) * SS)
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    r2 = radius * radius
    for yy in range(max(0, miny), min(H, maxy)):
        py = yy / SS
        run_start = None
        for xx in range(max(0, minx), min(W, maxx) + 1):
            inside = False
            if xx < min(W, maxx):
                px = xx / SS
                t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
                ex = px - (x1 + t * dx)
                ey = py - (y1 + t * dy)
                inside = ex * ex + ey * ey <= r2
            if inside and run_start is None:
                run_start = xx
            elif not inside and run_start is not None:
                _blend_row(yy, run_start, xx, color, alpha)
                run_start = None


def arc(cx, cy, rx, ry, start_deg, end_deg, thickness, color, alpha=1.0):
    """Thick elliptical arc; angles in degrees, 0 = right, clockwise."""
    steps = max(24, int(abs(end_deg - start_deg) * 2))
    prev = None
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        point = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev is not None:
            capsule(prev[0], prev[1], point[0], point[1], thickness / 2, color, alpha)
        prev = point


def rounded_rect(x, y, w, h, r, color, alpha=1.0):
    rect(x + r, y, w - 2 * r, h, color, alpha)
    rect(x, y + r, w, h - 2 * r, color, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, color, alpha)


def gradient_wall():
    top = (253, 233, 199)
    bottom = (246, 205, 158)
    for yy in range(H):
        t = yy / H
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        _blend_row(yy, 0, W, color, 1.0)


def sparkle(cx, cy, r, color, alpha=0.9):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
             (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
             (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
             (cx - r * 0.22, cy - r * 0.22)], color, alpha)


def dust_dots(count, seed, region, rmax=5.0, alpha=0.75):
    """Deterministic flour motes scattered through a region."""
    x0, y0, x1, y1 = region
    for i in range(count):
        fx = math.sin(seed + i * 12.9898) * 43758.5453
        fy = math.sin(seed + i * 78.233) * 12543.123
        fx -= math.floor(fx)
        fy -= math.floor(fy)
        r = 1.6 + (i % 5) / 4.0 * (rmax - 1.6)
        ellipse(x0 + fx * (x1 - x0), y0 + fy * (y1 - y0), r, r * 0.85,
                (255, 252, 244), alpha)


def draw_kitchen():
    gradient_wall()

    # Window with warm morning light, upper left.
    rounded_rect(64, 84, 252, 330, 26, (146, 94, 58))
    rounded_rect(82, 102, 216, 294, 18, (255, 224, 150))
    ellipse(150, 176, 44, 44, (255, 246, 196))
    ellipse(150, 176, 66, 66, (255, 240, 180), 0.35)
    polygon([(82, 330), (170, 262), (244, 318), (298, 282), (298, 396), (82, 396)],
            (240, 183, 116), 0.8)
    rect(182, 102, 14, 294, (146, 94, 58))
    rect(82, 240, 216, 14, (146, 94, 58))
    # Light spilling into the room.
    polygon([(120, 414), (300, 414), (560, 800), (250, 800)], (255, 238, 190), 0.16)

    # Small shelf with jars, upper right.
    rect(716, 206, 248, 16, (150, 98, 60))
    rect(716, 222, 248, 6, (120, 76, 44))
    for jx, jw, jh, jc in ((736, 52, 74, (214, 132, 84)),
                           (806, 44, 58, (126, 170, 152)),
                           (868, 58, 84, (232, 190, 120))):
        rounded_rect(jx, 206 - jh, jw, jh, 10, jc)
        rounded_rect(jx + 4, 206 - jh - 12, jw - 8, 16, 6, (120, 76, 44))
        ellipse(jx + jw * 0.32, 206 - jh * 0.62, 6, jh * 0.26, (255, 255, 255), 0.35)

    # Wooden floor.
    rect(0, 806, SIZE, SIZE - 806, (182, 122, 76))
    rect(0, 806, SIZE, 10, (150, 96, 56))
    for i, fy in enumerate((856, 908, 962)):
        rect(0, fy, SIZE, 5, (158, 102, 60), 0.8)
    for fx in (150, 420, 700, 920):
        rect(fx, 816, 5, 44, (158, 102, 60), 0.6)
        rect(fx + 120, 912, 5, 48, (158, 102, 60), 0.6)

    # Soft shadow under the robot.
    ellipse(512, 928, 340, 52, (110, 66, 38), 0.35)
    ellipse(512, 924, 260, 38, (110, 66, 38), 0.25)


def draw_flour_sack():
    """The defeated flour sack, toppled at the robot's feet (left)."""
    ellipse(196, 922, 150, 34, (255, 250, 238), 0.95)      # spilled flour
    ellipse(268, 906, 92, 26, (255, 253, 246), 0.95)
    rot_ellipse(150, 856, 108, 78, -24, (196, 162, 118))   # sack outline
    rot_ellipse(150, 852, 104, 74, -24, (226, 198, 158))   # sack body
    rot_ellipse(138, 838, 88, 58, -24, (238, 214, 176))
    rot_ellipse(228, 886, 52, 34, -24, (206, 176, 132))    # folded mouth
    ellipse(252, 894, 40, 24, (255, 251, 240))             # flour pouring out
    # Little wheat sprig printed on the sack (no text).
    capsule(118, 884, 142, 818, 4, (178, 132, 70))
    for i in range(4):
        gy = 838 + i * 13
        ellipse(128 - i * 2, gy, 13, 6, (196, 150, 82))
        ellipse(152 - i * 2, gy, 13, 6, (196, 150, 82))
    dust_dots(26, 7.3, (60, 760, 380, 930), rmax=6.0, alpha=0.8)

    # Mixing bowl with flour, right side.
    ellipse(862, 934, 104, 20, (110, 66, 38), 0.3)
    polygon([(776, 862), (948, 862), (918, 932), (806, 932)], (196, 96, 74))
    ellipse(862, 862, 86, 22, (222, 122, 92))
    ellipse(862, 858, 72, 17, (255, 251, 240))
    ellipse(838, 850, 34, 12, (255, 254, 248))


def draw_robot_body():
    # Feet and stubby legs.
    for fx in (428, 596):
        rounded_rect(fx - 26, 846, 52, 52, 16, (74, 128, 122))
        ellipse(fx, 908, 62, 26, (96, 62, 44))
        ellipse(fx - 8, 900, 44, 17, (122, 84, 56))

    # Round body with layered shading.
    ellipse(512, 716, 196, 182, (72, 138, 130))
    ellipse(500, 704, 186, 172, (94, 168, 158))
    ellipse(448, 648, 96, 110, (122, 192, 180), 0.55)
    ellipse(596, 760, 92, 118, (62, 122, 116), 0.45)

    # Apron: cream, already losing its fight with the flour.
    polygon([(432, 586), (592, 586), (636, 842), (388, 842)], (250, 243, 226))
    polygon([(592, 586), (636, 842), (566, 842), (540, 586)], (238, 226, 200))
    capsule(446, 590, 476, 540, 11, (250, 243, 226))       # straps
    capsule(578, 590, 548, 540, 11, (250, 243, 226))
    rounded_rect(458, 720, 108, 86, 16, (216, 198, 164))    # pocket edge
    rounded_rect(462, 724, 100, 78, 14, (244, 234, 210))    # pocket
    rounded_rect(462, 724, 100, 20, 10, (232, 218, 188))
    # Flour dust all over the apron.
    for cx, cy, rx, ry in ((470, 646, 44, 24), (556, 706, 50, 28),
                           (458, 784, 54, 26), (576, 812, 40, 20),
                           (512, 612, 36, 16)):
        ellipse(cx, cy, rx, ry, (255, 255, 252), 0.55)
    dust_dots(60, 3.1, (400, 590, 630, 840), rmax=5.0, alpha=0.9)
    # A handprint-ish smear.
    ellipse(548, 652, 26, 30, (255, 255, 252), 0.9)
    for dx in (-22, -8, 7, 21):
        ellipse(548 + dx, 616, 7, 16, (255, 255, 252), 0.9)


def draw_arms():
    # Arms reaching up, elbows out with effort.
    for shoulder, elbow, hand in (((352, 648), (232, 508), (258, 356)),
                                  ((672, 648), (798, 500), (766, 392))):
        capsule(shoulder[0], shoulder[1], elbow[0], elbow[1], 34, (62, 122, 116))
        capsule(elbow[0], elbow[1], hand[0], hand[1], 30, (72, 138, 130))
        capsule(shoulder[0] - 6, shoulder[1] - 8, elbow[0] - 4, elbow[1] - 6,
                15, (110, 182, 170), 0.8)
        capsule(elbow[0] - 4, elbow[1] - 6, hand[0] - 4, hand[1] + 4,
                13, (110, 182, 170), 0.8)
        ellipse(elbow[0], elbow[1], 36, 36, (84, 152, 142))
        ellipse(elbow[0] - 8, elbow[1] - 10, 16, 13, (140, 204, 192), 0.8)
        ellipse(shoulder[0], shoulder[1], 44, 44, (84, 152, 142))


def draw_board():
    # Wide wooden board, tilted so the loaf slides toward the low right end.
    # Drawn after the head so the plank reads clearly across the frame.
    polygon([(168, 298), (862, 372), (852, 416), (158, 342)], (150, 98, 56))
    polygon([(168, 298), (862, 372), (858, 390), (164, 316)], (190, 132, 80))
    capsule(210, 322, 820, 392, 4, (128, 82, 44), 0.7)
    capsule(250, 338, 780, 398, 3, (128, 82, 44), 0.5)
    ellipse(196, 322, 10, 8, (128, 82, 44), 0.8)   # knot
    # Flour smears where the loaf has been sliding.
    ellipse(640, 368, 90, 12, (255, 250, 238), 0.5)
    ellipse(420, 342, 70, 10, (255, 250, 238), 0.4)


def draw_hands():
    # Palms under the board, fingertips curling over its top edge.
    for hx, hy in ((258, 348), (766, 386)):
        ellipse(hx, hy + 26, 36, 30, (84, 152, 142))
        ellipse(hx - 10, hy + 16, 15, 11, (140, 204, 192), 0.7)
        for dx in (-26, -9, 9, 26):
            ellipse(hx + dx, hy - 6, 11, 19, (94, 168, 158))
            ellipse(hx + dx - 3, hy - 13, 4, 8, (150, 212, 198), 0.8)
        dust_dots(8, hx * 0.01, (hx - 36, hy - 24, hx + 36, hy + 44),
                  rmax=4.0, alpha=0.9)


def draw_loaf():
    # Sagging lobe drooping over the low right edge of the board.
    rot_ellipse(738, 302, 104, 88, 30, (146, 82, 38))
    rot_ellipse(730, 290, 92, 76, 30, (178, 106, 46))
    rot_ellipse(712, 272, 64, 46, 30, (206, 138, 68), 0.9)

    # Main lopsided dome, leaning with the board, lifted clear of it.
    rot_ellipse(500, 218, 252, 116, 7, (140, 78, 36))
    rot_ellipse(494, 208, 242, 108, 7, (176, 104, 45))
    rot_ellipse(480, 190, 216, 90, 7, (205, 136, 66))
    rot_ellipse(444, 166, 152, 56, 7, (228, 168, 94), 0.85)

    # Scoring: thin curved cuts following the dome, pale inside, dark lip.
    for cx, cy, ln in ((384, 166, 92), (506, 144, 104), (624, 162, 88)):
        for dy, thick, color, alpha in ((6, 10, (122, 64, 30), 0.85),
                                        (0, 8, (250, 228, 184), 1.0),
                                        (-2, 4, (255, 242, 208), 1.0)):
            prev = None
            for i in range(13):
                t = i / 12.0
                px = cx - ln / 2 + ln * t
                py = cy + dy + 14 * t - 20 * math.sin(math.pi * t)
                if prev is not None:
                    capsule(prev[0], prev[1], px, py, thick / 2, color, alpha)
                prev = (px, py)
    # A crack opening on the sagging lobe.
    capsule(684, 268, 756, 242, 5, (122, 64, 30), 0.8)
    capsule(684, 262, 756, 236, 4, (250, 228, 184))

    # Flour dusting settled on the crust.
    for cx, cy, rx, ry in ((412, 138, 80, 20), (576, 128, 66, 17),
                           (706, 218, 44, 16), (322, 194, 38, 14)):
        ellipse(cx, cy, rx, ry, (255, 250, 238), 0.4)
    dust_dots(30, 9.7, (270, 70, 820, 330), rmax=4.5, alpha=0.8)


def draw_head():
    # Ear caps and antenna.
    ellipse(318, 486, 34, 48, (72, 138, 130))
    ellipse(706, 486, 34, 48, (72, 138, 130))
    ellipse(312, 486, 18, 30, (110, 182, 170))
    ellipse(712, 486, 18, 30, (110, 182, 170))
    capsule(624, 358, 648, 316, 8, (84, 152, 142))
    ellipse(652, 308, 16, 16, (255, 196, 92))
    ellipse(646, 302, 7, 7, (255, 236, 180))

    # Head with soft layered shading.
    rounded_rect(322, 352, 380, 252, 96, (84, 152, 142))
    rounded_rect(334, 362, 356, 232, 88, (112, 186, 174))
    ellipse(430, 420, 120, 74, (142, 208, 194), 0.5)
    ellipse(618, 548, 96, 58, (84, 152, 142), 0.45)

    # Flour dust across the face: forehead, cheek, chin.
    ellipse(566, 402, 74, 26, (255, 255, 252), 0.55)
    ellipse(396, 528, 46, 28, (255, 255, 252), 0.5)
    ellipse(540, 578, 60, 20, (255, 255, 252), 0.5)
    dust_dots(46, 11.3, (350, 380, 680, 590), rmax=5.0, alpha=0.9)

    # Rosy cheeks under the dust.
    ellipse(398, 524, 40, 24, (246, 150, 128), 0.65)
    ellipse(632, 524, 40, 24, (246, 150, 128), 0.65)

    # Brows: one raised hopeful, one lowered in proud concentration.
    arc(448, 440, 46, 30, 195, 330, 11, (52, 92, 88))
    arc(588, 448, 46, 30, 210, 345, 11, (52, 92, 88))

    # Right eye (viewer right): wide, hopeful, glowing.
    ellipse(588, 486, 40, 46, (255, 196, 92), 0.35)
    ellipse(588, 486, 31, 38, (58, 44, 40))
    ellipse(588, 490, 22, 29, (255, 178, 72))
    ellipse(588, 494, 12, 17, (255, 214, 120))
    ellipse(578, 472, 9, 11, (255, 255, 255))

    # Left eye: squeezed shut in a proud, glowing squint.
    ellipse(448, 486, 44, 30, (255, 196, 92), 0.35)
    arc(448, 478, 34, 26, 15, 165, 15, (58, 44, 40))
    arc(448, 478, 34, 26, 25, 155, 8, (255, 178, 72))
    capsule(414, 500, 402, 512, 5, (58, 44, 40))   # happy crease
    capsule(482, 500, 494, 512, 5, (58, 44, 40))

    # Tiny nose rivet and a lopsided, deeply proud smile.
    ellipse(518, 516, 10, 8, (84, 152, 142))
    arc(512, 522, 52, 40, 18, 128, 13, (58, 44, 40))
    arc(512, 522, 52, 40, 30, 116, 6, (146, 84, 66))
    ellipse(566, 548, 12, 9, (58, 44, 40))          # smile dimple, higher side


def draw_scene():
    draw_kitchen()
    draw_flour_sack()
    draw_robot_body()
    draw_arms()
    draw_head()
    draw_board()
    draw_loaf()
    draw_hands()
    # Floating flour and a little triumph sparkle.
    dust_dots(70, 21.9, (90, 70, 950, 760), rmax=5.5, alpha=0.55)
    sparkle(856, 120, 26, (255, 214, 110))
    sparkle(212, 150, 18, (255, 224, 140))
    sparkle(812, 452, 16, (255, 224, 140), 0.8)


def downsample():
    """Box-downsample the supersampled buffer to SIZE x SIZE RGB rows."""
    rows = []
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        top = (2 * y) * W * 3
        bottom = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i = top + 6 * x
            j = bottom + 6 * x
            o = 3 * x
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    draw_scene()
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
