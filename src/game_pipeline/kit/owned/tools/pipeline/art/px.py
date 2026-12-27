"""Petit atelier de pixel art : des formes simples, ombrées toutes de la même façon.
La lumière vient d'en haut à gauche ; chaque matière a 5 teintes, de l'ombre au reflet."""
import math
from PIL import Image, ImageDraw

INK = (18, 12, 18)
RAMPS = {
    'iron':   ['1f1c28', '343243', '54536a', '7f8299', 'b9bfce'],
    'dark':   ['120e16', '1d1925', '2b2735', '3d3849', '57516a'],
    'steel':  ['2c3446', '4a5870', '7488a2', 'a9bccd', 'e6f1f5'],
    'brass':  ['3d1f16', '74401c', 'b0742a', 'e0aa45', 'ffe08a'],
    'gold':   ['5a2a12', 'a35a18', 'e39a26', 'ffcb45', 'fff3a6'],
    'copper': ['3a1418', '6f2a22', 'ab4d30', 'd97f4a', 'ffb983'],
    'red':    ['3c0c1c', '7a1626', 'bd2a2c', 'ea5136', 'ff9a62'],
    'ember':  ['6b1a12', 'b8341a', 'f0641e', 'ffa02e', 'ffe27a'],
    'white':  ['55506a', '8f8ba4', 'c4c2d0', 'e9e6ea', 'ffffff'],
    'bone':   ['5b4a4a', '9c8571', 'd1bd9b', 'efe2c4', 'fffaec'],
    'teal':   ['0c2a38', '13505c', '1f8580', '45bfa2', 'a8f0cc'],
    'blue':   ['131a44', '22357a', '3563b8', '5b9ae4', 'a9dbff'],
    'ice':    ['23406e', '3f79ab', '74b4d8', 'b2e2f0', 'f2ffff'],
    'violet': ['26103f', '4d2079', '8038b5', 'b665e2', 'eab0ff'],
    'pink':   ['4a1038', '8c2358', 'd0467a', 'f5829a', 'ffc6c6'],
    'green':  ['0f2a20', '1d5a34', '39913f', '7ac74f', 'd2f285'],
    'wood':   ['2c1618', '52291f', '824a2b', 'b3743d', 'dda563'],
    'skin':   ['5a2a2a', '9a5140', 'd08a62', 'f0b98a', 'ffdfb8'],
    'black':  ['08060a', '0f0c13', '18141e', '28222f', '433b4c'],
}


def rgb(h):
    if isinstance(h, tuple):
        return h
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


RAMPS = {k: [rgb(c) for c in v] for k, v in RAMPS.items()}

FONT = {
    '0': '757 5757 7'.replace(' ', ''), }
_G = {
    '0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111',
    '4': '101101111001001', '5': '111100111001111', '6': '111100111101111', '7': '111001001010010',
    '8': '111101111101111', '9': '111101111001111', '+': '000010111010000', '-': '000000111000000',
    'x': '000101010101000', 'A': '010101111101101', 'S': '111100111001111', 'O': '111101101101111',
    '!': '010010010000010', '?': '111001011000010', '%': '101001010100101', 'E': '111100110100111',
    'X': '101101010101101', '=': '000111000111000', '/': '001001010100100', '°': '111101111000000',
    'B': '110101110101110', 'V': '101101101101010', 'D': '110101101101110', 'R': '110101110101101',
    'J': '001001001101111', 'Q': '111101101111001', 'K': '101101110101101', 'C': '111100100100111',
    'I': '111010010010111', 'N': '110101101101101', 'M': '101111111101101', 'P': '111101111100100',
    'T': '111010010010010', 'U': '101101101101111', 'L': '100100100100111', 'F': '111100110100100',
    'G': '111100101101111', 'H': '101101111101101', 'W': '101101111111101', 'Y': '101101010010010', 'Z': '111001010100111',
}


class Canvas:
    def __init__(self, w, h=None):
        self.w, self.h = w, h or w
        self.im = Image.new('RGBA', (self.w, self.h), (0, 0, 0, 0))

    # ------------------------------------------------------------ masques
    def _mask(self):
        m = Image.new('1', (self.w, self.h), 0)
        return m, ImageDraw.Draw(m)

    def _paint(self, m, ramp, mode='bevel', base=2):
        """Remplit le masque avec les teintes d'une matière."""
        px, mk = self.im.load(), m.load()
        if isinstance(ramp, str) and ramp not in RAMPS:
            ramp = rgb(ramp)
        if isinstance(ramp, tuple):
            for y in range(self.h):
                for x in range(self.w):
                    if mk[x, y]:
                        px[x, y] = ramp + (255,)
            return self
        shades = RAMPS[ramp]
        box = m.getbbox()
        if box is None:
            return self
        cx, cy = (box[0] + box[2] - 1) / 2, (box[1] + box[3] - 1) / 2
        rx, ry = max(1, (box[2] - box[0]) / 2), max(1, (box[3] - box[1]) / 2)
        inside = lambda x, y: 0 <= x < self.w and 0 <= y < self.h and mk[x, y]
        for y in range(box[1], box[3]):
            for x in range(box[0], box[2]):
                if not mk[x, y]:
                    continue
                s = base
                if mode == 'round':
                    dx, dy = (x - cx) / rx, (y - cy) / ry
                    lit = -(dx * 0.6 + dy * 0.8)
                    d = math.hypot(dx + 0.38, dy + 0.42)
                    s = 4 if d < 0.24 else 3 if d < 0.62 else 2 if lit > -0.35 else 1
                    if lit < -0.75:
                        s = 0
                elif mode == 'bevel':
                    if not inside(x - 1, y) or not inside(x, y - 1):
                        s = base + 1
                    if not inside(x + 1, y) or not inside(x, y + 1):
                        s = base - 1
                    if not inside(x - 1, y) and not inside(x, y - 1):
                        s = base + 2
                elif mode == 'vert':
                    s = 3 - int(3.99 * (y - box[1]) / max(1, box[3] - box[1]))
                    if not inside(x, y - 1):
                        s += 1
                elif mode == 'horiz':
                    t = (x - box[0]) / max(1, box[2] - box[0] - 1)
                    s = 2 if t < 0.12 else 4 if t < 0.3 else 3 if t < 0.5 else 2 if t < 0.75 else 1
                px[x, y] = shades[max(0, min(4, s))] + (255,)
        return self

    # ------------------------------------------------------------ formes
    def r(self, x0, y0, x1, y1, ramp='iron', mode='bevel', base=2):
        m, d = self._mask(); d.rectangle((x0, y0, x1, y1), fill=1)
        return self._paint(m, ramp, mode, base)

    def rr(self, x0, y0, x1, y1, ramp='iron', mode='bevel', base=2, rad=2):
        m, d = self._mask(); d.rounded_rectangle((x0, y0, x1, y1), rad, fill=1)
        return self._paint(m, ramp, mode, base)

    def o(self, cx, cy, rx, ry=None, ramp='red', mode='round', base=2):
        if isinstance(ry, str):
            ramp, ry = ry, None
        ry = ry or rx
        m, d = self._mask(); d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=1)
        return self._paint(m, ramp, mode, base)

    def ring(self, cx, cy, r, w=2, ramp='brass', mode='bevel', base=2, ry=None):
        ry = ry or r
        m, d = self._mask(); d.ellipse((cx - r, cy - ry, cx + r, cy + ry), fill=1)
        d.ellipse((cx - r + w, cy - ry + w, cx + r - w, cy + ry - w), fill=0)
        return self._paint(m, ramp, mode, base)

    def p(self, pts, ramp='iron', mode='bevel', base=2):
        m, d = self._mask(); d.polygon([tuple(q) for q in pts], fill=1)
        return self._paint(m, ramp, mode, base)

    def l(self, pts, w=2, ramp='iron', mode='bevel', base=2):
        m, d = self._mask()
        pts = [tuple(q) for q in pts]
        d.line(pts, fill=1, width=w, joint='curve')
        return self._paint(m, ramp, mode, base)

    def arc(self, cx, cy, r, a0, a1, w=2, ramp='iron', mode='bevel', base=2):
        m, d = self._mask(); d.arc((cx - r, cy - r, cx + r, cy + r), a0, a1, fill=1, width=w)
        return self._paint(m, ramp, mode, base)

    def gear(self, cx, cy, r, teeth=8, ramp='brass', hole=None, th=2, phase=0.0):
        m, d = self._mask()
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=1)
        for i in range(teeth):
            a = phase + 2 * math.pi * i / teeth
            c, s = math.cos(a), math.sin(a)
            pts = [(cx + c * (r - 1) - s * th * .75, cy + s * (r - 1) + c * th * .75),
                   (cx + c * (r + th) - s * th * .6, cy + s * (r + th) + c * th * .6),
                   (cx + c * (r + th) + s * th * .6, cy + s * (r + th) - c * th * .6),
                   (cx + c * (r - 1) + s * th * .75, cy + s * (r - 1) - c * th * .75)]
            d.polygon(pts, fill=1)
        h = r // 3 if hole is None else hole
        if h:
            d.ellipse((cx - h, cy - h, cx + h, cy + h), fill=0)
        return self._paint(m, ramp)

    def card(self, x, y, w=12, h=17, ramp='bone', suit=None, text='', color='bd2a2c'):
        self.rr(x, y, x + w, y + h, ramp, base=3, rad=1)
        if text:
            self.t(x + 2, y + 2, text, color)
        if suit is not None:
            self.suit(x + w // 2 - 2 + (1 if w > 10 else 0), y + h // 2, suit, color)
        return self

    def suit(self, x, y, kind, color):
        shapes = {
            'h': ['01010', '11111', '11111', '01110', '00100'],
            'd': ['00100', '01110', '11111', '01110', '00100'],
            's': ['00100', '01110', '11111', '10101', '00100'],
            'c': ['01110', '01110', '11111', '11011', '00100'],
        }
        for j, row in enumerate(shapes[kind]):
            for i, v in enumerate(row):
                if v == '1':
                    self.px(x + i, y + j, color)
        return self

    def t(self, x, y, text, color='ffffff', sp=1, scale=1):
        for ch in text:
            g = _G.get(ch.upper())
            if g:
                for i, v in enumerate(g):
                    if v == '1':
                        for a in range(scale):
                            for b in range(scale):
                                self.px(x + (i % 3) * scale + a, y + (i // 3) * scale + b, color)
            x += (3 + sp) * scale if ch != ' ' else 2 * scale
        return self

    def px(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.im.putpixel((int(x), int(y)), rgb(color) + (255,))
        return self

    def pxs(self, color, *pts):
        for x, y in pts:
            self.px(x, y, color)
        return self

    def spark(self, x, y, color='fff3a6', n=2):
        self.px(x, y, 'ffffff')
        for i in range(1, n + 1):
            for dx, dy in ((i, 0), (-i, 0), (0, i), (0, -i)):
                self.px(x + dx, y + dy, color)
        return self

    def outline(self, color=INK, thick=1):
        for _ in range(thick):
            src = self.im.copy(); s, px = src.load(), self.im.load()
            for y in range(self.h):
                for x in range(self.w):
                    if s[x, y][3] == 0 and any(
                            0 <= x + a < self.w and 0 <= y + b < self.h and s[x + a, y + b][3]
                            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                        px[x, y] = color + (255,)
        return self

    def save(self, path):
        self.im.save(path)


def sheet(items, path, cols=12, scale=3, cell=36, bg=(43, 39, 53)):
    rows = (len(items) + cols - 1) // cols
    out = Image.new('RGBA', (cols * cell, rows * cell), bg + (255,))
    for i, (_, im) in enumerate(items):
        out.alpha_composite(im, ((i % cols) * cell + (cell - im.width) // 2, (i // cols) * cell + (cell - im.height) // 2))
    out.resize((out.width * scale, out.height * scale), 0).save(path)
