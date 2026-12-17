#!/usr/bin/env python3
"""Night Shift Operator: retro-futuristic mission patch (1024x1024 PNG).

Pure stdlib. Draws a bold circular sleeve patch: a retro robot operator
under a crescent moon and planet ring, with a NIGHT SHIFT banner.
Deterministic: same bytes on every run.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024

# Palette: deep-space navy, warm cream, signal orange, teal, amber.
TRANSPARENT = (0, 0, 0, 0)
NAVY = (11, 16, 38, 255)
NAVY_LIGHT = (22, 33, 62, 255)
CREAM = (242, 232, 207, 255)
ORANGE = (255, 122, 41, 255)
TEAL = (46, 196, 182, 255)
AMBER = (255, 193, 7, 255)
INK = (8, 10, 24, 255)

buf = bytearray(W * H * 4)


def put(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 4
        buf[i:i + 4] = bytes(color)


def span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    row = bytes(color) * (x1 - x0 + 1)
    i = (y * W + x0) * 4
    buf[i:i + len(row)] = row


def circle(cx, cy, r, color):
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y - cy
        dx = math.sqrt(max(0.0, r * r - dy * dy))
        span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)), color)


def ring(cx, cy, r_out, r_in, color):
    for y in range(int(cy - r_out), int(cy + r_out) + 1):
        dy = y - cy
        dxo = math.sqrt(max(0.0, r_out * r_out - dy * dy))
        if abs(dy) < r_in:
            dxi = math.sqrt(r_in * r_in - dy * dy)
            span(y, int(math.ceil(cx - dxo)), int(math.floor(cx - dxi)), color)
            span(y, int(math.ceil(cx + dxi)), int(math.floor(cx + dxo)), color)
        else:
            span(y, int(math.ceil(cx - dxo)), int(math.floor(cx + dxo)), color)


def rect(x0, y0, x1, y1, color):
    for y in range(y0, y1 + 1):
        span(y, x0, x1, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    for y in range(y0, y1 + 1):
        if y < y0 + r:
            dy = (y0 + r) - y
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        elif y > y1 - r:
            dy = y - (y1 - r)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        else:
            inset = 0
        span(y, int(math.ceil(x0 + inset)), int(math.floor(x1 - inset)), color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for y in range(min(ys), max(ys) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, int(math.ceil(nodes[i])), int(math.floor(nodes[i + 1])), color)


def thick_line(x1, y1, x2, y2, width, color):
    steps = max(abs(x2 - x1), abs(y2 - y1), 1)
    r = width / 2
    for s in range(steps + 1):
        t = s / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)


def tilted_ring(cx, cy, a, b, angle_deg, thickness, color):
    """Ellipse outline (planet ring) rotated by angle."""
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    ext = int(a + thickness + 4)
    for y in range(cy - ext, cy + ext + 1):
        for x in range(cx - ext, cx + ext + 1):
            dx, dy = x - cx, y - cy
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            d = math.sqrt((u / a) ** 2 + (v / b) ** 2)
            if abs(d - 1.0) * b <= thickness / 2:
                put(x, y, color)


def star4(cx, cy, r, color):
    polygon([(cx, cy - r), (cx + r // 4, cy - r // 4), (cx + r, cy),
             (cx + r // 4, cy + r // 4), (cx, cy + r),
             (cx - r // 4, cy + r // 4), (cx - r, cy),
             (cx - r // 4, cy - r // 4)], color)


# 5x7 pixel font, only the glyphs this patch needs.
FONT = {
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    " ": ["00000"] * 7,
}


def text_width(s, scale, tracking):
    return len(s) * (5 * scale + tracking) - tracking


def draw_text(s, cx, y_top, scale, color, tracking=None):
    if tracking is None:
        tracking = scale
    x = cx - text_width(s, scale, tracking) // 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, y_top + gy * scale,
                         x + gx * scale + scale - 1,
                         y_top + gy * scale + scale - 1, color)
        x += 5 * scale + tracking


def draw():
    cx = cy = 512

    # --- Patch body: cream rim, orange pinstripe, navy field. ---
    circle(cx, cy, 504, CREAM)
    circle(cx, cy, 474, ORANGE)
    circle(cx, cy, 458, NAVY)

    # --- Star field (fixed positions, deterministic). ---
    stars = [(210, 250, 16), (300, 165, 11), (760, 180, 13), (835, 320, 10),
             (175, 430, 10), (855, 500, 12), (255, 610, 9), (790, 640, 9),
             (420, 130, 9), (640, 120, 10)]
    for sx, sy, sr in stars:
        star4(sx, sy, sr, CREAM)
    for sx, sy in [(350, 230), (700, 260), (230, 540), (810, 420),
                   (520, 105), (160, 340), (880, 600), (300, 700)]:
        circle(sx, sy, 6, TEAL)

    # --- Crescent moon, top right. ---
    circle(742, 238, 74, AMBER)
    circle(782, 214, 66, NAVY)

    # --- Planet ring halo behind the operator's head. ---
    tilted_ring(cx, 452, 352, 118, -16, 26, TEAL)
    tilted_ring(cx, 452, 352, 118, -16, 10, CREAM)

    # --- Shoulders / torso silhouette. ---
    polygon([(268, 820), (330, 668), (694, 668), (756, 820)], NAVY_LIGHT)
    thick_line(330, 668, 268, 820, 14, CREAM)
    thick_line(694, 668, 756, 820, 14, CREAM)
    # Chest control panel with chunky buttons and a gauge.
    rounded_rect(412, 700, 612, 812, 26, INK)
    rounded_rect(424, 712, 600, 800, 18, NAVY_LIGHT)
    circle(466, 740, 20, ORANGE)
    circle(466, 740, 9, AMBER)
    circle(558, 740, 20, TEAL)
    circle(558, 740, 9, CREAM)
    # Shift clock readout on the chest panel, clear of the antenna.
    draw_text("03:00", 512, 766, 4, AMBER, tracking=4)

    # --- Neck. ---
    rect(462, 612, 562, 686, NAVY_LIGHT)
    rect(462, 636, 562, 650, TEAL)
    rect(462, 660, 562, 674, TEAL)

    # --- Ear dials. ---
    circle(300, 452, 52, ORANGE)
    circle(300, 452, 30, NAVY)
    circle(300, 452, 13, AMBER)
    circle(724, 452, 52, ORANGE)
    circle(724, 452, 30, NAVY)
    circle(724, 452, 13, AMBER)

    # --- Head: bold cream-outlined retro robot. ---
    rounded_rect(318, 258, 706, 640, 96, CREAM)
    rounded_rect(338, 278, 686, 620, 80, NAVY_LIGHT)

    # Antenna with signal ball.
    rect(500, 168, 524, 272, CREAM)
    circle(512, 148, 38, ORANGE)
    circle(512, 148, 18, AMBER)
    ring(512, 148, 62, 52, TEAL)

    # Visor with two glowing eyes.
    rounded_rect(378, 348, 646, 500, 64, INK)
    circle(456, 424, 40, AMBER)
    circle(456, 424, 18, ORANGE)
    circle(568, 424, 40, AMBER)
    circle(568, 424, 18, ORANGE)
    # Cheek lights.
    circle(398, 548, 16, ORANGE)
    circle(626, 548, 16, ORANGE)

    # --- Mouth grille. ---
    for i in range(5):
        x = 452 + i * 30
        rounded_rect(x, 532, x + 14, 580, 7, TEAL)

    # --- Forehead badge: tiny crescent in a disc. ---
    circle(512, 316, 30, ORANGE)
    circle(512, 316, 21, NAVY)
    circle(518, 310, 16, AMBER)
    circle(528, 304, 13, NAVY)

    # --- Bottom banner ribbon with the only words on the patch. ---
    polygon([(150, 806), (874, 806), (838, 922), (186, 922)], ORANGE)
    polygon([(150, 806), (214, 864), (150, 922)], (204, 84, 20, 255))
    polygon([(874, 806), (810, 864), (874, 922)], (204, 84, 20, 255))
    rect(186, 806, 838, 822, CREAM)
    draw_text("NIGHT SHIFT", 512, 842, 9, INK, tracking=9)

    # --- Stitched seam dashes around the cream rim (sleeve-patch cue). ---
    for deg in range(0, 360, 6):
        a = math.radians(deg)
        sx = cx + 489 * math.cos(a)
        sy = cy + 489 * math.sin(a)
        circle(sx, sy, 5, NAVY)


def encode_png():
    raw = bytearray()
    stride = W * 4
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if len(sys.argv) > 1:
        out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    draw()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(encode_png())
    print(path)


if __name__ == "__main__":
    main()
