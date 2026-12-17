#!/usr/bin/env python3
"""My Shadow Did It - a golden retriever denies everything.

One 1024x1024 editorial-cartoon picture, drawn from scratch with a tiny
stdlib-only rasterizer (no PIL, no fonts, no assets): the dog sits proudly
in exploded sofa-cushion fluff wearing his most innocent face, while his
giant shadow on the wall is caught mid-bite on the cushion.  Rendered at
2x and box-downsampled for clean edges; fully deterministic.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersample factor
SIZE = 1024                 # final image is SIZE x SIZE
W = SIZE * SS               # canvas edge in device pixels

# --- palette -------------------------------------------------------------
INK = (74, 44, 26)          # warm brown outline
WALL_TOP = (248, 228, 183)
WALL_BOT = (238, 205, 150)
WALL_LINE = (222, 188, 132)
FLOOR = (146, 92, 58)
FLOOR_DARK = (124, 76, 47)
RUG = (94, 58, 84)
RUG_RING = (196, 120, 92)
SOFA = (184, 74, 57)        # rust
SOFA_DARK = (150, 56, 44)
SOFA_LIGHT = (205, 99, 76)
SHADOW = (59, 42, 74)       # flat plum silhouette
SHADOW_SOFT = (112, 88, 110)
LAMP = (217, 164, 65)       # mustard
LAMP_DARK = (176, 126, 44)
GLOW = (255, 240, 190)
DOG = (233, 168, 58)        # golden
DOG_DARK = (201, 133, 40)
DOG_DEEP = (172, 106, 30)
CREAM = (255, 238, 205)
FLUFF = (255, 246, 232)
FLUFF_EDGE = (216, 185, 138)
FLUFF_SHADE = (243, 226, 198)
NOSE = (56, 36, 30)
COLLAR = (201, 59, 74)
TAG = (240, 198, 84)
BLUSH = (240, 150, 110)
WHITE = (255, 255, 255)


class Canvas:
    """An RGB bytearray canvas with scanline shape fills."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.w - 1, int(round(x1)))
        if x1 < x0:
            return
        n = x1 - x0 + 1
        start = (y * self.w + x0) * 3
        if alpha >= 255:
            self.buf[start:start + 3 * n] = bytes(color) * n
        else:
            a = alpha / 255.0
            b = 1.0 - a
            r, g, bl = color
            buf = self.buf
            for i in range(start, start + 3 * n, 3):
                buf[i] = int(buf[i] * b + r * a)
                buf[i + 1] = int(buf[i + 1] * b + g * a)
                buf[i + 2] = int(buf[i + 2] * b + bl * a)

    def poly(self, pts, color, alpha=255):
        """Scanline polygon fill; pts are (x, y) in canvas pixels."""
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        edges = []
        m = len(pts)
        for i in range(m):
            x_a, y_a = pts[i]
            x_b, y_b = pts[(i + 1) % m]
            if y_a != y_b:
                edges.append((y_a, y_b, x_a, x_b))
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            hits = []
            for y_a, y_b, x_a, x_b in edges:
                if (y_a <= yc < y_b) or (y_b <= yc < y_a):
                    t = (yc - y_a) / (y_b - y_a)
                    hits.append(x_a + t * (x_b - x_a))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, hits[i], hits[i + 1], color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def thick_line(self, pts, width, color, alpha=255, closed=False):
        """Round-capped polyline: stamps circles along each segment."""
        r = width / 2.0
        seq = list(pts) + ([pts[0]] if closed else [])
        for i in range(len(seq) - 1):
            x_a, y_a = seq[i]
            x_b, y_b = seq[i + 1]
            dist = math.hypot(x_b - x_a, y_b - y_a)
            steps = max(1, int(dist / max(2.0, r * 0.55)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x_a + t * (x_b - x_a),
                            y_a + t * (y_b - y_a), r, color, alpha)


def S(v):
    """Scale a design coordinate (1024 space) to canvas pixels."""
    return v * SS


def pts(raw):
    return [(S(x), S(y)) for x, y in raw]


def smooth(raw, samples=7):
    """Closed Catmull-Rom curve through raw design points."""
    out = []
    m = len(raw)
    for i in range(m):
        p0 = raw[(i - 1) % m]
        p1 = raw[i]
        p2 = raw[(i + 1) % m]
        p3 = raw[(i + 2) % m]
        for s in range(samples):
            t = s / samples
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def bezier(p0, p1, p2, p3, n=26):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
        y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
        out.append((x, y))
    return out


def rounded_rect(x0, y0, x1, y1, r):
    raw = []
    corners = [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
               (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]
    for cx, cy, start in corners:
        for i in range(7):
            a = math.radians(start + i * 15)
            raw.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return raw


def shape(cv, raw, color, outline=INK, width=5.0, alpha=255):
    cv.poly(pts(raw), color, alpha)
    if outline is not None:
        cv.thick_line(pts(raw), S(width), outline, closed=True)


def blob(cv, cx, cy, rx, ry, color, outline=INK, width=5.0):
    cv.ellipse(S(cx), S(cy), S(rx), S(ry), color)
    if outline is not None:
        ring = [(cx + rx * math.cos(math.radians(a)),
                 cy + ry * math.sin(math.radians(a)))
                for a in range(0, 360, 9)]
        cv.thick_line(pts(ring), S(width), outline, closed=True)


def fluff(cv, cx, cy, r, seed=0):
    """One scalloped stuffing puff: shaded base, cream lobes, tan edge."""
    lobes = [(-0.55, 0.18, 0.62), (0.0, -0.34, 0.72), (0.58, 0.14, 0.60),
             (-0.28, 0.42, 0.55), (0.34, 0.44, 0.52), (0.02, 0.05, 0.66)]
    for i, (ox, oy, orr) in enumerate(lobes):
        wob = 1.0 + 0.10 * math.sin(seed * 2.3 + i * 1.7)
        cv.circle(S(cx + ox * r), S(cy + oy * r), S(orr * r * wob) + S(2.2),
                  FLUFF_EDGE)
    for i, (ox, oy, orr) in enumerate(lobes):
        wob = 1.0 + 0.10 * math.sin(seed * 2.3 + i * 1.7)
        shade = FLUFF_SHADE if oy > 0.3 else FLUFF
        cv.circle(S(cx + ox * r), S(cy + oy * r), S(orr * r * wob), shade)
    cv.circle(S(cx - 0.20 * r), S(cy - 0.32 * r), S(0.17 * r), WHITE)


def scrap(cv, cx, cy, size, angle, color=SOFA):
    """A torn fabric scrap: jagged triangle with a thread curl."""
    raw = []
    for i, (ox, oy) in enumerate([(-1.0, 0.4), (-0.2, -0.7), (0.5, -0.2),
                                  (1.0, 0.5), (0.2, 0.25), (-0.4, 0.75)]):
        ca, sa = math.cos(angle), math.sin(angle)
        raw.append((cx + size * (ox * ca - oy * sa),
                    cy + size * (ox * sa + oy * ca)))
    shape(cv, raw, color, width=3.5)
    tail = bezier((cx, cy), (cx + size * 1.4, cy - size * 0.9),
                  (cx + size * 2.1, cy + size * 0.4),
                  (cx + size * 2.7, cy - size * 0.5), 18)
    cv.thick_line(pts(tail), S(2.6), SOFA_DARK)


def draw_room(cv):
    # wall: soft vertical gradient in bands
    for y in range(0, S(856), SS):
        t = y / S(856)
        color = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                      for i in range(3))
        cv.span(y, 0, W - 1, color)
        cv.span(y + 1, 0, W - 1, color)
    # wall panel seams
    for x in (196, 836):
        cv.thick_line(pts([(x, 26), (x, 700)]), S(3), WALL_LINE)
    cv.thick_line(pts([(0, 700), (1024, 700)]), S(3), WALL_LINE)
    # floor boards
    shape(cv, [(0, 856), (1024, 856), (1024, 1024), (0, 1024)],
          FLOOR, outline=None)
    for i, y in enumerate((892, 934, 980)):
        cv.thick_line(pts([(0, y), (1024, y)]), S(3.5), FLOOR_DARK)
    for x in (150, 430, 720):
        cv.thick_line(pts([(x, 856), (x - 46, 1024)]), S(3), FLOOR_DARK)
    # rug under the crime scene
    blob(cv, 512, 952, 470, 96, RUG, outline=INK, width=4.5)
    ring = [(512 + 428 * math.cos(math.radians(a)),
             952 + 78 * math.sin(math.radians(a))) for a in range(0, 360, 6)]
    cv.thick_line(pts(ring), S(5), RUG_RING, closed=True)


def draw_frame_and_lamp(cv):
    # picture frame knocked crooked by the explosion
    frame = [(196, 96), (392, 64), (424, 216), (228, 252)]
    shape(cv, frame, (122, 79, 44), width=5)
    inner = [(216, 112), (380, 84), (406, 202), (240, 232)]
    shape(cv, inner, (168, 196, 188), outline=INK, width=3.5)
    blob(cv, 300, 128, 34, 20, (246, 220, 150), outline=None)
    shape(cv, [(232, 222), (300, 158), (356, 196), (398, 196), (398, 210),
               (244, 238)], (104, 142, 110), outline=None)
    # floor lamp, left: the light that betrays him
    cv.thick_line(pts([(126, 330), (126, 838)]), S(9), (96, 64, 40))
    blob(cv, 126, 848, 58, 15, (96, 64, 40), width=4)
    cv.circle(S(126), S(300), S(74), GLOW, alpha=90)
    shade = [(66, 318), (186, 318), (160, 196), (92, 196)]
    shape(cv, shade, LAMP, width=5)
    shape(cv, [(66, 318), (186, 318), (180, 290), (72, 290)],
          LAMP_DARK, outline=None)
    cv.circle(S(126), S(330), S(17), (255, 226, 140))
    cv.thick_line(pts([(168, 318), (168, 372)]), S(3.5), INK)
    cv.circle(S(168), S(380), S(7), INK)
    # cone of light thrown across the wall toward the shadow
    cone = [(168, 268), (1006, 96), (1006, 610), (186, 352)]
    cv.poly(pts(cone), GLOW, alpha=88)


def draw_shadow(cv):
    """The giant flat-plum shadow, caught biting the cushion.

    One explicit silhouette path (no smoothing, so the mouth notch and
    snout stay sharp): skull in profile, jaws open around the cushion.
    """
    # the cushion first, so the shadow's jaws overlap its torn edge:
    # rust fabric so it reads as an object against the plum silhouette
    cushion = []
    for x, y in rounded_rect(856, 252, 996, 388, 34):
        ca, sa = math.cos(0.16), math.sin(0.16)
        cushion.append((926 + (x - 926) * ca - (y - 320) * sa,
                        320 + (x - 926) * sa + (y - 320) * ca))
    shape(cv, cushion, SOFA_DARK, outline=SHADOW, width=6)
    piping = []
    for x, y in rounded_rect(874, 270, 978, 370, 26):
        ca, sa = math.cos(0.16), math.sin(0.16)
        piping.append((926 + (x - 926) * ca - (y - 320) * sa,
                       320 + (x - 926) * sa + (y - 320) * ca))
    cv.thick_line(pts(piping), S(4), (120, 40, 34), closed=True)
    cv.circle(S(930), S(320), S(8), (120, 40, 34))
    # sitting-dog profile silhouette built from bezier segments so the
    # neck, belly and leg concavities survive; whole body above the sofa
    outline = []
    outline += bezier((940, 250), (902, 192), (852, 150), (800, 140))
    outline += bezier((800, 140), (756, 140), (724, 176), (716, 222))
    outline += bezier((716, 222), (700, 292), (682, 330), (676, 392))
    outline += bezier((676, 392), (670, 444), (680, 474), (706, 488))
    outline += [(812, 488), (800, 450)]
    outline += bezier((800, 450), (812, 428), (822, 416), (828, 404))
    outline += [(832, 488), (906, 488)]
    outline += bezier((906, 488), (884, 430), (868, 384), (856, 348))
    outline += bezier((856, 348), (848, 332), (856, 322), (868, 318))
    outline += [(918, 308), (864, 274), (914, 280), (940, 250)]
    soft = [(x + 7, y + 5) for x, y in outline]
    cv.poly(pts(soft), SHADOW_SOFT, alpha=110)
    cv.poly(pts(outline), SHADOW)
    # tail curling behind the haunch, above the sofa back
    tail = bezier((688, 444), (628, 482), (598, 448), (610, 398), 22)
    cv.thick_line(pts(tail), S(27), SHADOW)
    # floppy ear, separated from the skull by a cream crescent gap
    ear = smooth([(790, 164), (752, 208), (744, 292), (770, 344),
                  (806, 316), (812, 226), (806, 182)])
    cv.poly(pts(ear), SHADOW)
    gap = bezier((810, 190), (818, 252), (812, 304), (798, 332), 16)
    cv.thick_line(pts(gap), S(5), (250, 232, 196))
    # stuffing bursting from the bite point, teeth in the fabric
    for i, (x, y, r) in enumerate([(876, 286, 22), (862, 326, 20)]):
        fluff(cv, x, y, r, seed=40 + i)
    for raw in ([(900, 280), (916, 278), (909, 300)],
                [(896, 306), (912, 302), (905, 284)]):
        shape(cv, raw, (250, 232, 196), outline=None)
    cv.circle(S(696), S(176), S(9), SHADOW)
    # one sly cream eye-hole in the silhouette, glancing back at us
    blob(cv, 844, 214, 14, 9, (250, 232, 196), outline=None)
    cv.circle(S(838), S(215), S(5), SHADOW)
    cv.circle(S(934), S(252), S(5), (250, 232, 196))
    # the shadow wears the same collar tag: same dog, no alibi
    cv.circle(S(850), S(352), S(10), (250, 232, 196))
    cv.circle(S(850), S(352), S(4), SHADOW)


def draw_sofa(cv):
    # backrest
    shape(cv, rounded_rect(64, 492, 960, 742, 56), SOFA, width=6)
    shape(cv, rounded_rect(64, 492, 960, 566, 56), SOFA_LIGHT, outline=None)
    for x in (362, 662):
        cv.thick_line(pts(bezier((x, 520), (x - 8, 600), (x + 8, 660),
                                 (x, 726))), S(4), SOFA_DARK)
    # left cushion: still intact, smugly untouched
    shape(cv, rounded_rect(118, 622, 398, 776, 40), SOFA_LIGHT, width=5.5)
    cv.circle(S(258), S(700), S(11), SOFA_DARK)
    cv.circle(S(258), S(700), S(5), INK)
    # right cushion: exploded shell, jagged torn halves
    shell_l = [(636, 640), (716, 618), (700, 664), (742, 690), (696, 716),
               (728, 758), (648, 782), (622, 706)]
    shell_r = [(806, 622), (902, 640), (922, 726), (884, 788), (800, 776),
               (838, 724), (792, 694), (834, 660)]
    shape(cv, shell_l, SOFA_DARK, width=5)
    shape(cv, shell_r, SOFA_DARK, width=5)
    shape(cv, [(652, 656), (706, 642), (692, 678), (716, 700), (680, 724),
               (700, 752), (660, 764), (644, 706)], CREAM, outline=None)
    shape(cv, [(820, 646), (888, 658), (902, 720), (876, 764), (818, 754),
               (846, 718), (812, 692), (844, 668)], CREAM, outline=None)
    # stuffing erupting between the halves
    for i, (x, y, r) in enumerate([(748, 652, 52), (792, 700, 58),
                                   (742, 736, 46), (806, 640, 38)]):
        fluff(cv, x, y, r, seed=10 + i)
    # arms and base
    shape(cv, rounded_rect(40, 576, 178, 846, 58), SOFA, width=6)
    shape(cv, rounded_rect(846, 576, 984, 846, 58), SOFA, width=6)
    shape(cv, rounded_rect(58, 592, 160, 660, 40), SOFA_LIGHT, outline=None)
    shape(cv, rounded_rect(864, 592, 966, 660, 40), SOFA_LIGHT, outline=None)
    shape(cv, rounded_rect(96, 756, 928, 862, 34), SOFA_DARK, width=5.5)
    for x in (150, 874):
        shape(cv, [(x - 18, 856), (x + 18, 856), (x + 12, 906),
                   (x - 12, 906)], (96, 64, 40), width=4)


def draw_airborne(cv):
    puffs = [(238, 420, 34), (150, 540, 28), (320, 300, 24), (612, 196, 26),
             (690, 140, 20), (560, 110, 17), (210, 640, 30), (936, 640, 26),
             (884, 250, 18), (120, 430, 20), (420, 140, 15), (760, 560, 22)]
    for i, (x, y, r) in enumerate(puffs):
        fluff(cv, x, y, r, seed=60 + i)
    scrap(cv, 286, 512, 26, 0.5)
    scrap(cv, 668, 452, 22, -0.7)
    scrap(cv, 880, 716, 24, 0.9)
    scrap(cv, 176, 736, 20, -0.4)
    # a button that gave up and left
    cv.circle(S(612), S(560), S(12), SOFA_DARK)
    cv.circle(S(612), S(560), S(12), INK, alpha=0)
    ring = [(612 + 12 * math.cos(math.radians(a)),
             560 + 12 * math.sin(math.radians(a))) for a in range(0, 360, 15)]
    cv.thick_line(pts(ring), S(3.5), INK, closed=True)
    for dx, dy in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
        cv.circle(S(612 + dx), S(560 + dy), S(2.2), INK)
    # motion ticks around the burst
    for raw in ([(700, 586), (668, 556)], [(848, 590), (884, 560)],
                [(770, 566), (772, 528)]):
        cv.thick_line(pts(raw), S(6), INK)


def draw_dog(cv):
    cx = 462
    # tail sweeping out to the right, feathered
    tail = bezier((606, 796), (716, 852), (806, 838), (838, 752), 30)
    cv.thick_line(pts(tail), S(56), INK)
    cv.thick_line(pts(tail), S(44), DOG_DARK)
    for off, col in ((16, DOG), (30, (244, 192, 96))):
        plume = bezier((640, 812 + off), (736, 864 + off // 2),
                       (812, 842), (842, 768), 26)
        cv.thick_line(pts(plume), S(17), col)
    # haunches and body: proud seated pyramid
    body = smooth([(cx - 118, 492), (cx + 118, 492), (cx + 168, 640),
                   (cx + 186, 806), (cx + 120, 884), (cx - 120, 884),
                   (cx - 186, 806), (cx - 168, 640)])
    shape(cv, body, DOG, width=6.5)
    # darker saddle shading on both flanks
    shape(cv, smooth([(cx - 168, 640), (cx - 186, 806), (cx - 120, 884),
                      (cx - 96, 760), (cx - 104, 620)]), DOG_DARK,
          outline=None)
    shape(cv, smooth([(cx + 168, 640), (cx + 186, 806), (cx + 120, 884),
                      (cx + 96, 760), (cx + 104, 620)]), DOG_DARK,
          outline=None)
    # cream chest bib with soft feather strokes
    chest = smooth([(cx - 88, 536), (cx + 88, 536), (cx + 96, 680),
                    (cx + 60, 820), (cx, 862), (cx - 60, 820),
                    (cx - 96, 680)])
    shape(cv, chest, CREAM, outline=None)
    for i, yy in enumerate((612, 664, 716, 768)):
        for sgn in (-1, 1):
            stroke = bezier((cx + sgn * 14, yy), (cx + sgn * 44, yy + 16),
                            (cx + sgn * 62, yy + 34), (cx + sgn * 66, yy + 54),
                            14)
            cv.thick_line(pts(stroke), S(4), (232, 205, 160))
    # front legs planted like a statue
    for lx in (cx - 78, cx + 78):
        leg = rounded_rect(lx - 37, 648, lx + 37, 862, 34)
        shape(cv, leg, DOG, width=5.5)
        blob(cv, lx, 868, 52, 30, DOG, width=5.5)
        for dx in (-20, 0, 20):
            cv.thick_line(pts([(lx + dx, 848), (lx + dx, 884)]),
                          S(4), INK)
    # hind paws splayed wide in the fluff
    for px, flip in ((cx - 196, -1), (cx + 196, 1)):
        blob(cv, px, 880, 72, 34, DOG_DARK, width=5.5)
        for i in range(3):
            tx = px + flip * (18 + i * 24)
            cv.thick_line(pts([(tx, 862), (tx + flip * 6, 894)]),
                          S(4), INK)
    # collar and tag
    collar = bezier((cx - 104, 508), (cx - 60, 566), (cx + 60, 566),
                    (cx + 104, 508), 24)
    cv.thick_line(pts(collar), S(30), INK)
    cv.thick_line(pts(collar), S(20), COLLAR)
    blob(cv, cx, 574, 21, 24, TAG, width=4.5)
    cv.circle(S(cx), S(566), S(4), INK)

    # ears first so the skull overlaps their tops; left ear flipped inside-out
    ear_l = smooth([(cx - 100, 258), (cx - 176, 302), (cx - 192, 430),
                    (cx - 150, 522), (cx - 92, 500), (cx - 76, 388),
                    (cx - 80, 292)])
    shape(cv, ear_l, DOG_DEEP, width=6)
    inner_l = smooth([(cx - 158, 404), (cx - 164, 484), (cx - 124, 510),
                      (cx - 102, 448), (cx - 116, 392)])
    shape(cv, inner_l, (238, 166, 150), width=4)
    ear_r = smooth([(cx + 100, 258), (cx + 178, 308), (cx + 194, 436),
                    (cx + 148, 528), (cx + 90, 502), (cx + 76, 388),
                    (cx + 80, 292)])
    shape(cv, ear_r, DOG_DEEP, width=6)
    for raw in (bezier((cx + 128, 360), (cx + 142, 440), (cx + 132, 500),
                       (cx + 116, 540)),
                bezier((cx - 128, 340), (cx - 140, 400), (cx - 136, 446),
                       (cx - 124, 486))):
        cv.thick_line(pts(raw), S(4.5), DOG_DARK)

    # head, tilted a touch away from the shadow
    head = smooth([(cx - 138, 330), (cx - 116, 240), (cx - 30, 196),
                   (cx + 72, 202), (cx + 140, 262), (cx + 146, 372),
                   (cx + 96, 472), (cx + 10, 506), (cx - 84, 488),
                   (cx - 136, 420)])
    shape(cv, head, DOG, width=6.5)
    # forehead blaze and cheek shading
    shape(cv, smooth([(cx - 34, 214), (cx + 30, 210), (cx + 40, 300),
                      (cx, 344), (cx - 42, 300)]), (244, 192, 96),
          outline=None)
    blob(cv, cx - 112, 420, 40, 58, DOG_DARK, outline=None)
    blob(cv, cx + 114, 420, 40, 58, DOG_DARK, outline=None)
    blob(cv, cx - 118, 448, 26, 17, BLUSH, outline=None)
    blob(cv, cx + 120, 448, 26, 17, BLUSH, outline=None)

    # muzzle
    blob(cv, cx + 4, 448, 92, 64, CREAM, width=5.5)
    nose = smooth([(cx - 38, 404), (cx + 44, 404), (cx + 52, 436),
                   (cx + 18, 462), (cx - 16, 462), (cx - 44, 434)])
    shape(cv, nose, NOSE, width=4.5)
    blob(cv, cx - 14, 420, 17, 9, (140, 108, 96), outline=None)
    cv.thick_line(pts([(cx + 2, 460), (cx + 2, 478)]), S(4.5), INK)
    # smug asymmetric grin, pulled toward the shadow, one tooth showing
    grin = bezier((cx - 44, 482), (cx + 6, 502), (cx + 58, 500),
                  (cx + 84, 470), 24)
    cv.thick_line(pts(grin), S(6), INK)
    shape(cv, [(cx + 40, 496), (cx + 62, 492), (cx + 56, 518),
               (cx + 44, 516)], WHITE, width=3.5)
    blob(cv, cx + 88, 464, 10, 13, (238, 150, 140), outline=None)

    # eyes: whites with pupils slid hard toward the shadow (right, up)
    for ex in (cx - 66, cx + 66):
        blob(cv, ex, 356, 30, 34, WHITE, width=5)
        cv.circle(S(ex + 13), S(344), S(13), NOSE)
        cv.circle(S(ex + 17), S(339), S(4.5), WHITE)
        lid = bezier((ex - 30, 340), (ex - 8, 318), (ex + 20, 318),
                     (ex + 31, 342), 18)
        cv.thick_line(pts(lid), S(6), INK)
    # guilty brows: raised, uneven
    brow_l = bezier((cx - 100, 300), (cx - 74, 278), (cx - 44, 276),
                    (cx - 30, 292), 18)
    brow_r = bezier((cx + 34, 288), (cx + 62, 264), (cx + 94, 266),
                    (cx + 104, 284), 18)
    cv.thick_line(pts(brow_l), S(9), DOG_DEEP)
    cv.thick_line(pts(brow_r), S(9), DOG_DEEP)
    # forehead worry wrinkles
    for raw in (bezier((cx - 30, 262), (cx, 252), (cx + 30, 254),
                       (cx + 44, 266), 16),
                bezier((cx - 20, 282), (cx + 4, 274), (cx + 26, 276),
                       (cx + 36, 286), 16)):
        cv.thick_line(pts(raw), S(3.5), DOG_DARK)

    # evidence stuck to the suspect: fluff on crown, chin and paw
    fluff(cv, cx - 52, 206, 30, seed=91)
    fluff(cv, cx + 74, 508, 24, seed=92)
    fluff(cv, cx - 150, 548, 20, seed=93)


def draw_foreground(cv):
    # torn cushion shell flopped in front, still spilling stuffing
    shell = [(96, 884), (238, 856), (286, 918), (210, 972), (110, 962),
             (150, 922), (104, 916)]
    shape(cv, shell, SOFA_DARK, width=5.5)
    shape(cv, [(124, 892), (226, 872), (258, 914), (200, 950), (134, 942),
               (168, 916), (130, 910)], CREAM, outline=None)
    fluff(cv, 238, 918, 44, seed=21)
    fluff(cv, 168, 946, 38, seed=22)
    # the fluff sea he is enthroned in, swallowing the floor line
    sea = [(70, 986, 62), (196, 1006, 70), (330, 982, 64), (462, 1008, 74),
           (596, 984, 66), (724, 1006, 70), (852, 982, 64), (962, 1002, 66),
           (140, 940, 44), (880, 938, 46), (770, 952, 40), (262, 952, 40)]
    for i, (x, y, r) in enumerate(sea):
        fluff(cv, x, y, r, seed=30 + i)
    for i, (x, y, r) in enumerate([(392, 922, 34), (548, 928, 36),
                                   (668, 916, 30), (300, 900, 26)]):
        fluff(cv, x, y, r, seed=50 + i)
    scrap(cv, 806, 884, 22, 0.3)
    scrap(cv, 196, 830, 18, -0.9)


def render():
    cv = Canvas(W, W)
    draw_room(cv)
    draw_frame_and_lamp(cv)
    draw_shadow(cv)
    draw_sofa(cv)
    draw_airborne(cv)
    draw_dog(cv)
    draw_foreground(cv)
    return cv


def downsample(cv):
    """Box-average the 2x canvas down to SIZE x SIZE RGB rows."""
    rows = []
    buf = cv.buf
    stride = W * 3
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        top = (2 * y) * stride
        bot = top + stride
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1]
                          + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2]
                          + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    data = png_bytes(downsample(render()))
    folder = os.path.dirname(os.path.abspath(out))
    os.makedirs(folder, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
