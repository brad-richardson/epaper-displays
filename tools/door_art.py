#!/usr/bin/env python3
"""Draw the door scenes used by the e-paper sign and the Home Assistant card.

    uv run --with pillow python tools/door_art.py

Writes a 400x480 PNG per state to esphome/art (exactly the six panel inks, no
anti-aliasing) and a smooth 800x960 one to homeassistant/www/office-door.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "esphome" / "fonts"
W, H = 400, 480
BLACK, WHITE, YELLOW = (0, 0, 0), (255, 255, 255), (255, 255, 0)
RED, BLUE, GREEN = (255, 0, 0), (0, 0, 255), (0, 255, 0)
INKS = [BLACK, WHITE, YELLOW, RED, BLUE, GREEN]
# What the inks look like on the panel; used for screens.
SCREEN = {BLACK: (24, 24, 26), WHITE: (255, 255, 255), YELLOW: (250, 214, 0),
          RED: (205, 35, 35), BLUE: (35, 70, 170), GREEN: (30, 140, 70)}

DX0, DY0, DX1, FLOOR = 120, 92, 290, 410  # door opening
KNOB = (DX1 - 24, 258)


class Pen:
    """ImageDraw in 400x480 units at any scale."""

    def __init__(self, scale, colors=None):
        self.s, self.colors = scale, colors or {}
        self.img = Image.new("RGB", (W * scale, H * scale), self.c(WHITE))
        self.d = ImageDraw.Draw(self.img)
        if scale == 1:
            self.d.fontmode = "1"

    def c(self, color):
        return self.colors.get(color, color) if color else None

    def pts(self, xy):
        return [(x * self.s, y * self.s) for x, y in xy]

    def line(self, pts, w=4, color=BLACK):
        self.d.line(self.pts(pts), fill=self.c(color), width=w * self.s, joint="curve")

    def rect(self, x0, y0, x1, y1, fill=None, w=0, r=0):
        self.d.rounded_rectangle([v * self.s for v in (x0, y0, x1, y1)], radius=r * self.s,
                                 fill=self.c(fill), outline=self.c(BLACK) if w else None, width=w * self.s)

    def oval(self, x0, y0, x1, y1, fill=None, w=0):
        self.d.ellipse([v * self.s for v in (x0, y0, x1, y1)], fill=self.c(fill),
                       outline=self.c(BLACK) if w else None, width=w * self.s)

    def arc(self, x0, y0, x1, y1, a0, a1, w):
        self.d.arc([v * self.s for v in (x0, y0, x1, y1)], a0, a1, fill=self.c(BLACK), width=w * self.s)

    def poly(self, pts, fill, w=0):
        self.d.polygon(self.pts(pts), fill=self.c(fill))
        if w:
            self.line([*pts, pts[0], pts[1]], w)

    def text(self, x, y, s, size, color=BLACK, face="Black"):
        font = ImageFont.truetype(FONTS / f"BarlowCondensed-{face}.ttf", size * self.s)
        self.d.text((x * self.s, y * self.s), s, font=font, fill=self.c(color), anchor="mm")

    def rays(self, cx, cy, r0, r1, angles, w):
        for a in map(math.radians, angles):
            self.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
                       (cx + r1 * math.cos(a), cy + r1 * math.sin(a))], w)


def floor(p):
    p.line([(14, FLOOR), (386, FLOOR)], 6)
    for x in range(30, 380, 46):
        p.line([(x, FLOOR + 22), (x + 20, FLOOR + 22)], 3)


def knob(p):
    x, y = KNOB
    p.oval(x - 9, y - 9, x + 9, y + 9, BLACK)


def closed_door(p):
    floor(p)
    p.rect(DX0 - 10, DY0 - 10, DX1 + 10, FLOOR, BLACK)
    p.rect(DX0 + 5, DY0 + 5, DX1 - 5, FLOOR - 5, WHITE)
    p.rect(DX0 + 22, DY0 + 24, DX1 - 22, DY0 + 140, w=4)
    p.rect(DX0 + 22, DY0 + 170, DX1 - 22, FLOOR - 26, w=4)
    knob(p)


def hanger(p, label, color):
    x, y = KNOB
    p.rect(x - 30, y + 2, x + 30, y + 112, color, w=4, r=10)
    p.oval(x - 13, y + 9, x + 13, y + 35, WHITE, w=4)
    knob(p)
    p.text(x, y + 74, label, 32, WHITE)


def free(p):
    floor(p)
    p.rect(DX0 - 10, DY0 - 10, DX1 + 10, FLOOR, BLACK)
    p.rect(DX0, DY0, DX1, FLOOR, YELLOW)
    p.poly([(DX0, FLOOR), (DX1, FLOOR), (DX1 + 70, H), (DX0 - 70, H)], YELLOW)
    p.line([(DX0, FLOOR), (DX1, FLOOR)], 3)
    p.poly([(DX0, DY0), (DX0 - 62, DY0 - 30), (DX0 - 62, FLOOR + 38), (DX0, FLOOR)], WHITE, w=5)
    p.oval(DX0 - 48, 262, DX0 - 32, 278, BLACK)
    p.rect(DX0 + 10, FLOOR + 20, DX1 - 10, FLOOR + 56, RED, w=3, r=8)
    p.text((DX0 + DX1) // 2, FLOOR + 38, "HELLO", 27, WHITE)
    x = 345
    p.line([(x, 290), (x, 340)], 4)
    p.oval(x - 42, 250, x - 6, 312, GREEN, w=4)
    p.oval(x + 6, 250, x + 42, 312, GREEN, w=4)
    p.oval(x - 18, 215, x + 18, 300, GREEN, w=4)
    p.poly([(x - 30, 336), (x + 30, 336), (x + 22, FLOOR), (x - 22, FLOOR)], RED, w=4)


def busy(p):
    closed_door(p)
    p.rect(DX0 + 5, FLOOR - 9, DX1 - 5, FLOOR - 3, RED)
    hanger(p, "SHH", RED)
    x = (DX0 + DX1) // 2
    p.rect(x - 72, 16, x + 72, 66, RED, w=5, r=12)
    p.text(x, 41, "ON AIR", 38, WHITE)
    p.rays(x - 72, 41, 14, 40, [160, 180, 200], 5)
    p.rays(x + 72, 41, 14, 40, [-20, 0, 20], 5)


def focus(p):
    closed_door(p)
    x, y = KNOB
    p.arc(x - 30, y - 30, x + 30, y + 30, 180, 360, 8)
    for ex in (x - 30, x + 30):
        p.rect(ex - 10, y - 4, ex + 10, y + 34, YELLOW, w=4, r=8)
    bx, by = 350, 140
    p.rays(bx, by, 36, 50, [-150, -120, -90, -60, -30], 4)
    p.oval(bx - 30, by - 30, bx + 30, by + 30, YELLOW, w=5)
    p.rect(bx - 14, by + 28, bx + 14, by + 50, BLACK)
    p.line([(bx - 14, by + 38), (bx + 14, by + 38)], 2, WHITE)
    p.poly([(160, 136), (238, 128), (244, 202), (166, 210)], YELLOW, w=3)
    p.text(202, 156, "in the", 26, face="SemiBold")
    p.text(204, 182, "zone", 34)


def away(p):
    closed_door(p)
    hanger(p, "BRB", BLUE)
    x0, y0, x1, y1 = 312, 110, 390, 250
    p.rect(x0, y0, x1, y1, BLUE, w=6)
    p.oval(x0 + 10, y0 + 18, x0 + 34, y0 + 42, YELLOW)
    p.oval(x0 + 19, y0 + 13, x0 + 41, y0 + 35, BLUE)
    for sx, sy in [(x0 + 58, y0 + 30), (x0 + 22, y0 + 104), (x0 + 60, y0 + 92)]:
        p.line([(sx - 6, sy), (sx + 6, sy)], 3, WHITE)
        p.line([(sx, sy - 6), (sx, sy + 6)], 3, WHITE)
    p.line([((x0 + x1) // 2, y0), ((x0 + x1) // 2, y1)], 4)
    p.line([(x0, (y0 + y1) // 2), (x1, (y0 + y1) // 2)], 4)


def unknown(p):
    closed_door(p)
    p.text(205, 175, "?", 120)


def main():
    for scene in (free, focus, busy, away, unknown):
        sign = Pen(1)
        scene(sign)
        stray = {c for _, c in sign.img.getcolors(1 << 20)} - set(INKS)
        assert not stray, f"{scene.__name__}: colors outside the six inks: {stray}"
        sign.img.save(ROOT / "esphome" / "art" / f"{scene.__name__}.png", optimize=True)
        card = Pen(6, SCREEN)
        scene(card)
        card.img.resize((2 * W, 2 * H), Image.Resampling.LANCZOS).save(
            ROOT / "homeassistant" / "www" / "office-door" / f"{scene.__name__}.png", optimize=True)


if __name__ == "__main__":
    main()
