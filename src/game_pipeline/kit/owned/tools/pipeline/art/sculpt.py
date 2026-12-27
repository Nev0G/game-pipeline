"""Sculpture en pixel art : chaque pièce est une forme mathématique (distance signée), éclairée comme un
volume puis ramenée aux 5 teintes de sa matière. Lumière en haut à gauche, comme dans px.py."""
import math
import numpy as np
from px import Canvas, RAMPS, INK, rgb

LIGHT = np.array([-0.50, -0.66, 0.56])
LIGHT = LIGHT / np.linalg.norm(LIGHT)

RAMPS.update({
    'glass':   [rgb(c) for c in ('1d3a63', '2f6296', '5aa0cf', '9ed8ee', 'effdff')],
    'leather': [rgb(c) for c in ('2a1414', '552820', '8a4630', 'b96a40', 'e0a066')],
    'denim':   [rgb(c) for c in ('141c3c', '233564', '365490', '5a80bd', '94b8e2')],
    'ash':     [rgb(c) for c in ('17131b', '2a2430', '443c4a', '69606c', '9d939b')],
    'lava':    [rgb(c) for c in ('5a1010', 'b02a12', 'ee5d18', 'ffae30', 'fff0a0')],
    'paper':   [rgb(c) for c in ('8b765f', 'bfa981', 'e4d3ae', 'f6ecd2', 'fffdf2')],
})


class Sculpt(Canvas):
    def __init__(self, w, h=None, unit=None):
        """unit : largeur du plan. Un dessin prévu sur 32 se rend net dans n'importe quelle taille."""
        super().__init__(w, h)
        self.k = w / (unit or w)
        self.Y, self.X = (np.mgrid[0:self.h, 0:self.w] + .5) / self.k - .5
        self._stack = []

    # ------------------------------------------------------------ repère incliné
    def turn(self, cx, cy, degrees):
        """with c.turn(16, 16, 20): ... dessine dans un repère tourné autour d'un point."""
        self._stack.append((self.X, self.Y))
        a = math.radians(-degrees)
        dx, dy = self.X - cx, self.Y - cy
        self.X, self.Y = cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)
        self._pivot = (cx, cy, degrees)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.X, self.Y = self._stack.pop()

    # ------------------------------------------------------------ détails posés au pixel près
    def spot(self, x, y, w=1, h=1):
        """Coin d'un détail de w×h pixels, recentré à la taille du rendu."""
        if self.k == 1:
            return x, y
        return round((x + w / 2) * self.k - w / 2), round((y + h / 2) * self.k - h / 2)

    def pxs(self, color, *pts):
        for p in pts:
            self.px(*self.spot(*p), color)
        return self

    def t(self, x, y, text, color='ffffff', sp=1, scale=1):
        return super().t(*self.spot(x, y, (len(text) * (3 + sp) - sp) * scale, 5 * scale), text, color, sp, scale)

    def suit(self, x, y, kind, color):
        return super().suit(*self.spot(x, y, 5, 5), kind, color)

    def spark(self, x, y, color='fff3a6', n=2):
        return super().spark(*self.spot(x, y), color, n)

    # ------------------------------------------------------------ formes : distance, négative dedans
    def circle(self, cx, cy, r):
        return np.hypot(self.X - cx, self.Y - cy) - r

    def oval(self, cx, cy, rx, ry):
        k = np.hypot((self.X - cx) / rx, (self.Y - cy) / ry)
        g = np.hypot((self.X - cx) / rx ** 2, (self.Y - cy) / ry ** 2)
        return np.where(g > 1e-6, k * (k - 1) / np.maximum(g, 1e-6), -min(rx, ry))

    def box(self, x0, y0, x1, y1, rad=0.0):
        """Coordonnées des pixels extrêmes, comprises."""
        cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 0.5, (y1 - y0) / 2 + 0.5
        qx, qy = np.abs(self.X - cx) - hx + rad, np.abs(self.Y - cy) - hy + rad
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad

    def seg(self, ax, ay, bx, by, r=1.5, r2=None):
        r2 = r if r2 is None else r2
        dx, dy = bx - ax, by - ay
        t = np.clip(((self.X - ax) * dx + (self.Y - ay) * dy) / max(1e-6, dx * dx + dy * dy), 0, 1)
        return np.hypot(self.X - ax - t * dx, self.Y - ay - t * dy) - (r + (r2 - r) * t)

    def path(self, pts, r=1.5, r2=None):
        n = len(pts) - 1
        r2 = r if r2 is None else r2
        return union(*[self.seg(*pts[i], *pts[i + 1], r + (r2 - r) * i / n, r + (r2 - r) * (i + 1) / n) for i in range(n)])

    def poly(self, *pts, rad=0.0):
        X, Y = self.X, self.Y
        d = np.full(X.shape, 1e9); s = np.ones(X.shape)
        j = len(pts) - 1
        for i in range(len(pts)):
            (xi, yi), (xj, yj) = pts[i], pts[j]
            ex, ey, wx, wy = xj - xi, yj - yi, X - xi, Y - yi
            t = np.clip((wx * ex + wy * ey) / max(1e-9, ex * ex + ey * ey), 0, 1)
            d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
            c1, c2, c3 = Y >= yi, Y < yj, ex * wy > ey * wx
            flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
            s = np.where(flip, -s, s); j = i
        return s * np.sqrt(d) - rad

    def hoop(self, cx, cy, r, w=1.5, ry=None):
        return np.abs(self.circle(cx, cy, r) if ry is None else self.oval(cx, cy, r, ry)) - w

    def arch(self, cx, cy, r, a0, a1, w=1.5, steps=14):
        """Arc de cercle, angles en degrés, 0 à droite et 90 en bas."""
        pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
               for i in range(steps + 1)]
        return self.path(pts, w)

    def cog(self, cx, cy, r, teeth=8, tooth=2.2, hole=0.0, phase=0.0):
        a = np.arctan2(self.Y - cy, self.X - cx) + phase
        rr = np.hypot(self.X - cx, self.Y - cy)
        wave = np.clip(np.cos(a * teeth) * 2.4 + 0.3, -1, 1) * 0.5 + 0.5
        d = rr - (r + tooth * wave)
        return np.maximum(d, hole - rr) if hole else d

    def star(self, cx, cy, r, inner=0.45, n=5, phase=-90.0):
        pts = []
        for i in range(n * 2):
            a = math.radians(phase + 180 / n * i); q = r if i % 2 == 0 else r * inner
            pts.append((cx + q * math.cos(a), cy + q * math.sin(a)))
        return self.poly(*pts)

    def heartd(self, cx, cy, s):
        return union(self.circle(cx - s * .5, cy - s * .3, s * .56), self.circle(cx + s * .5, cy - s * .3, s * .56),
                     self.poly((cx - s * .98, cy - s * .02), (cx, cy - s * .45), (cx + s * .98, cy - s * .02), (cx, cy + s * 1.05)))

    def spaded(self, cx, cy, s):
        return union(self.circle(cx - s * .48, cy + s * .22, s * .5), self.circle(cx + s * .48, cy + s * .22, s * .5),
                     self.poly((cx, cy - s * 1.05), (cx + s * .93, cy + s * .05), (cx, cy + s * .5), (cx - s * .93, cy + s * .05)),
                     self.poly((cx, cy + s * .1), (cx + s * .42, cy + s * 1.05), (cx - s * .42, cy + s * 1.05)))

    def boltd(self, cx, cy, s):
        q = [(.25, -1), (-.6, .15), (-.05, .15), (-.3, 1), (.6, -.25), (.05, -.25), (.45, -1)]
        return self.poly(*[(cx + x * s, cy + y * s) for x, y in q])

    def flamed(self, cx, base, w, h, lean=0.0):
        y0 = base - h
        return smooth(self.oval(cx, base - h * .26, w * .5, h * .28),
                      self.poly((cx - w * .42, base - h * .34), (cx - w * .3, base - h * .72), (cx - w * .1, base - h * .52), (cx + w * (.06 + lean), y0),
                                (cx + w * .22, base - h * .52), (cx + w * .36, base - h * .66), (cx + w * .43, base - h * .32)), 1.0)

    # ------------------------------------------------------------ matière
    def put(self, d, ramp='iron', depth=3.0, tone=0.0, sep=True, gloss=0.0, bounce=0.35, where=None):
        """Pose une pièce. depth : arrondi en pixels (0 = à plat). tone : plus clair ou plus sombre.
        sep : filet sombre qui la détache de ce qu'il y a dessous. gloss : reflet, 0 à 1."""
        inside = d < 0.0
        if where is not None:
            inside = inside & where
        px = self.im.load()
        if sep:
            near = (d >= 0.0) & (d < 1.0 / self.k)
            for y, x in zip(*np.nonzero(near)):
                p = px[int(x), int(y)]
                if p[3]:
                    px[int(x), int(y)] = tuple(int(v * 0.34 + k * 0.3) for v, k in zip(p[:3], INK)) + (255,)
        if isinstance(ramp, (str, tuple)) and ramp not in RAMPS:
            color = rgb(ramp)
            for y, x in zip(*np.nonzero(inside)):
                px[int(x), int(y)] = color + (255,)
            return self
        shades = RAMPS[ramp]
        gy, gx = np.gradient(d)
        norm = np.maximum(np.hypot(gx, gy), 1e-6)
        gx, gy = gx / norm, gy / norm
        tilt = np.clip(1.0 + d / depth, 0, 1) if depth > 0 else np.zeros(d.shape)
        nz = np.sqrt(np.maximum(0.0, 1.0 - tilt ** 2))
        lit = gx * tilt * LIGHT[0] + gy * tilt * LIGHT[1] + nz * LIGHT[2]
        v = 1.05 + 2.85 * lit + tone + bounce * np.clip(-lit, 0, 1) * 2.0
        if gloss:
            v = v + 2.2 * gloss * np.clip((lit - 0.93) / 0.07, 0, 1)
        index = np.clip(np.floor(v + 0.5), 0, 4).astype(int)
        for y, x in zip(*np.nonzero(inside)):
            px[int(x), int(y)] = shades[index[y, x]] + (255,)
        return self

    def flat(self, d, ramp, level=2, where=None):
        inside = d < 0.0 if where is None else (d < 0.0) & where
        color = RAMPS[ramp][level] if ramp in RAMPS else rgb(ramp)
        px = self.im.load()
        for y, x in zip(*np.nonzero(inside)):
            px[int(x), int(y)] = color + (255,)
        return self

    # ------------------------------------------------------------ objets fréquents
    def fire(self, cx, base, w, h, lean=0.0):
        self.flat(self.flamed(cx, base, w, h, lean), 'lava', 1)
        self.flat(self.flamed(cx, base, w * .74, h * .74, lean), 'lava', 2)
        self.flat(self.flamed(cx, base, w * .5, h * .5, lean), 'lava', 3)
        return self.flat(self.flamed(cx, base, w * .28, h * .28), 'lava', 4)

    def coin(self, cx, cy, r, ramp='gold', mark='E'):
        self.put(self.circle(cx, cy, r), ramp, 1.6)
        if r >= 4:
            self.put(self.circle(cx, cy, r - 1.7), ramp, 1.0, tone=-.35, sep=False)
        if mark:
            self.t(round(cx) - 1, round(cy) - 2, mark, RAMPS[ramp][0])
        return self

    def stack(self, cx, base, rx, n, ramp='gold'):
        """Pile de pièces vue de trois quarts."""
        ry = rx * .42
        for i in range(n):
            y = base - i * 2.4
            self.put(union(self.oval(cx, y, rx, ry), self.box(cx - rx + .5, y - 1.6, cx + rx - .5, y, 0), self.oval(cx, y - 2, rx, ry)), ramp, 1.2, tone=-.6)
            self.flat(self.oval(cx, y - 2, rx, ry), ramp, 3)
        self.flat(self.oval(cx, base - (n - 1) * 2.4 - 2, rx - 1.6, ry - .9), ramp, 2)
        return self

    def sheet(self, cx, cy, w, h, angle=0, ramp='paper', suit=None, color='bd2a2c', text='', tone=.6):
        """Une carte, au besoin inclinée."""
        with self.turn(cx, cy, angle):
            self.put(self.box(cx - w / 2 + .5, cy - h / 2 + .5, cx + w / 2 - .5, cy + h / 2 - .5, 1.2), ramp, .9, tone=tone)
        if suit:
            self.suit(round(cx) - 2, round(cy) - 1, suit, color)
        if text:
            a = math.radians(angle); ox, oy = -w / 2 + 3, -h / 2 + 4
            self.t(round(cx + ox * math.cos(a) - oy * math.sin(a)) - 1, round(cy + ox * math.sin(a) + oy * math.cos(a)) - 2, text, color)
        return self

    def puff(self, *blobs, ramp='white', tone=0.0):
        """Fumée ou vapeur : (x, y, rayon)."""
        return self.put(smooth(*[self.circle(*b) for b in blobs], k=1.2), ramp, 3.0, tone=tone)

    def tube(self, x0, y0, x1, y1, ramp='steel', rad=1.0, tone=0.0, vertical=True):
        """Cylindre : lumière d'un seul côté."""
        d = self.box(x0, y0, x1, y1, rad)
        c, half = ((x0 + x1) / 2, (x1 - x0) / 2 + .5) if vertical else ((y0 + y1) / 2, (y1 - y0) / 2 + .5)
        t = ((self.X if vertical else self.Y) - c) / half
        self.put(d, ramp, 1.0)
        level = np.select([t < -.72, t < -.3, t < .12, t < .55], [2, 4, 3, 2], 1) + tone
        px = self.im.load()
        for y, x in zip(*np.nonzero(d < 0)):
            px[int(x), int(y)] = RAMPS[ramp][int(np.clip(level[y, x], 0, 4))] + (255,)
        return self


def union(*ds):
    out = ds[0]
    for d in ds[1:]:
        out = np.minimum(out, d)
    return out


def cut(a, *bs):
    for b in bs:
        a = np.maximum(a, -b)
    return a


def both(*ds):
    out = ds[0]
    for d in ds[1:]:
        out = np.maximum(out, d)
    return out


def smooth(*ds, k=1.5):
    out = ds[0]
    for d in ds[1:]:
        h = np.clip(.5 + .5 * (d - out) / k, 0, 1)
        out = d * (1 - h) + out * h - k * h * (1 - h)
    return out


def art(*books, unit=None):
    """Dessine dans chaque collection donnée : (images, taille), ou images seules pour du 32×32.
    unit : largeur du plan, si le même dessin sert à plusieurs tailles."""
    books = [b if isinstance(b, tuple) else (b, 32) for b in books]
    def deco(f):
        for book, size in books:
            c = Sculpt(size, unit=unit); f(c); c.outline(); book[f.__name__.strip('_')] = c.im
        return f
    return deco
