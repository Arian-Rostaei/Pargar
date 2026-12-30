"""نمودار سود و زیان روی toga.Canvas (همان منطق نمودار رومیزی)."""
from __future__ import annotations

import toga
from toga.colors import rgb, rgba
from toga.constants import Baseline
from toga.style.pack import Pack

from pargar.core.axis import inner_ticks, nice_ticks
from pargar.fmt import fprice, short_money
from pargar.i18n import t

PAD_R, PAD_T, PAD_B = 10, 12, 26
GREEN = (46, 194, 126)
RED = (224, 28, 36)
BLUE = (53, 132, 228)


class PayoffChart:
    def __init__(self, font_family: str, dark: bool, height: int = 250):
        self.dark = dark
        self.font = toga.Font(family=font_family, size=10)
        self.canvas = toga.Canvas(style=Pack(height=height, flex=1), on_resize=self._resized)
        self.expiry, self.today, self.spot, self.band = [], [], None, None
        self.w, self.h = 0, 0
        self._mw = {}
        self._key = None

    def _resized(self, widget, width, height, **kw):
        if (self.w, self.h) == (width, height):
            return
        self.w, self.h = width, height
        self.draw()

    def set_data(self, expiry, today, spot, band=None):
        key = (tuple(expiry), tuple(today), spot, band)
        if key == self._key:
            return      # همان داده: دوباره رسم نمی‌شود
        self._key = key
        self.expiry, self.today, self.spot, self.band = expiry, today, spot, band
        self.draw()

    # --- رسم
    def _fg(self, a=1.0):
        c = (230, 230, 230) if self.dark else (30, 30, 30)
        return rgba(*c, a) if a < 1 else rgb(*c)

    def _measure(self, c, text):
        """اندازهٔ متن (هر بار یک گذر JNI بود) یک بار برای هر متن."""
        w = self._mw.get(text)
        if w is None:
            w = self._mw[text] = c.measure_text(text, self.font)[0]
            if len(self._mw) > 400:
                self._mw.clear()
        return w

    def _text(self, c, text, x, y, color, anchor="left"):
        w = self._measure(c, text)
        if anchor == "right":
            x -= w
        elif anchor == "center":
            x -= w / 2
        c.fill_style = color
        c.fill_text(text, x, y, font=self.font, baseline=Baseline.MIDDLE)

    def _line(self, c, pts, color, width=2.0, dash=None):
        if len(pts) < 2:
            return
        c.begin_path()
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.stroke(color=color, line_width=width, line_dash=dash)

    def _rect(self, c, x, y, w, h, color):
        c.begin_path()
        c.rect(x, y, w, h)
        c.fill(color=color)

    def draw(self):
        """هر فرمان رسم Toga خودش redraw می‌خواست؛ اینجا همه با یک redraw در پایان،
        و ناحیهٔ سود/زیان دو چندضلعی است به‌جای صدها مستطیل."""
        c = self.canvas
        impl = c._impl
        real = impl.redraw
        impl.redraw = lambda: None
        try:
            self._draw(c)
        finally:
            impl.redraw = real
        c.redraw()

    def _draw(self, c):
        c.root_state.drawing_actions.clear()
        w = self.w or getattr(c.layout, "content_width", 0) or 320
        h = self.h or 250
        fg = self._fg()
        if not self.expiry:
            self._text(c, t("chart.empty"), w / 2, h / 2, fg, "center")
            return
        xs = [p[0] for p in self.expiry]
        ys = [p[1] for p in self.expiry] + [p[1] for p in self.today] + [0.0]
        x0, x1 = min(xs), max(xs)
        if x1 - x0 < 1e-12:
            x1 = x0 + 1
        y0, y1 = min(ys), max(ys)
        if y1 - y0 < 1e-9:
            y0, y1 = y0 - 1, y1 + 1
        y0, y1, yticks = nice_ticks(y0, y1, 4)
        m = (y1 - y0) * 0.03
        y0, y1 = y0 - m, y1 + m
        labels = [(v, short_money(v)) for v in yticks]
        pad_l = max([40] + [self._measure(c, s) + 8 for _, s in labels])
        pw, ph = w - pad_l - PAD_R, h - PAD_T - PAD_B

        def X(v):
            return pad_l + (v - x0) / (x1 - x0) * pw

        def Y(v):
            return PAD_T + (y1 - v) / (y1 - y0) * ph

        if self.band:
            a, b = max(self.band[0], x0), min(self.band[1], x1)
            if b > a:
                self._rect(c, X(a), PAD_T, X(b) - X(a), ph, rgba(*BLUE, 0.09))
                self._text(c, t("chart.band"), X(a) + 3, PAD_T + 7, rgb(*BLUE))
        # ناحیهٔ سود (سبز) و زیان (قرمز) میان منحنی سررسید و خط صفر: دو چندضلعی
        exp = simplify([(X(a), Y(b)) for a, b in self.expiry], 0.4)
        y_zero = Y(0)
        pos, neg = zero_split(exp, y_zero)
        for poly, col in ((pos, GREEN), (neg, RED)):
            if len(poly) > 2:
                c.begin_path()
                c.move_to(*poly[0])
                for p in poly[1:]:
                    c.line_to(*p)
                c.close_path()
                c.fill(color=rgba(*col, 0.14))
        for v, lbl in labels:
            self._line(c, [(pad_l, Y(v)), (w - PAD_R, Y(v))], self._fg(0.15), 1)
            self._text(c, lbl, pad_l - 4, Y(v), fg, "right")
        # درجه‌های گرد قیمت؛ برچسب نزدیک لبه به داخل می‌چسبد تا بریده نشود
        for v in inner_ticks(x0, x1, max(3, int(pw / 90))):
            x = X(v)
            tw = self._measure(c, fprice(v))
            anchor = "left" if x - tw / 2 < 2 else ("right" if x + tw / 2 > w - 2 else "center")
            self._line(c, [(x, PAD_T + ph), (x, PAD_T + ph + 4)], self._fg(0.3), 1)
            self._text(c, fprice(v), x, h - PAD_B / 2, fg, anchor)
        self._line(c, [(pad_l, Y(0)), (w - PAD_R, Y(0))], self._fg(0.6), 1.2)
        if self.spot and x0 <= self.spot <= x1:
            self._line(c, [(X(self.spot), PAD_T), (X(self.spot), PAD_T + ph)], rgb(*BLUE), 1.2, [4, 4])
        if self.today:
            self._line(c, simplify([(X(a), Y(b)) for a, b in self.today], 0.4), rgb(*BLUE), 1.8, [6, 4])
        self._line(c, exp, fg, 2.4)


def simplify(pts, tol):
    """نقطه‌هایی که از خط میان همسایه‌ها کمتر از tol پیکسل دورند حذف می‌شوند
    (منحنی سررسید تکه‌خطی است و از صدها نقطه چند رأس می‌ماند)."""
    if len(pts) < 3:
        return list(pts)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = pts[i], pts[j]
        dx, dy = x2 - x1, y2 - y1
        n = (dx * dx + dy * dy) ** 0.5 or 1e-12
        best, k = -1.0, -1
        for m in range(i + 1, j):
            x, y = pts[m]
            d = abs(dy * (x - x1) - dx * (y - y1)) / n
            if d > best:
                best, k = d, m
        if k > 0 and best > tol:
            keep[k] = True
            stack.append((i, k))
            stack.append((k, j))
    return [p for p, f in zip(pts, keep) if f]


def zero_split(pts, y0):
    """چندضلعی بالای خط صفر (سود) و زیر آن (زیان)؛ نقطه‌های گذر از صفر افزوده می‌شوند.
    محور y صفحه رو به پایین است: سود یعنی y کوچک‌تر از y0."""
    if len(pts) < 2:
        return [], []
    line = [pts[0]]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if (ya - y0) * (yb - y0) < 0:
            f = (y0 - ya) / (yb - ya)
            line.append((xa + f * (xb - xa), y0))
        line.append((xb, yb))
    x_first, x_last = line[0][0], line[-1][0]
    pos = [(x_first, y0)] + [(x, min(y, y0)) for x, y in line] + [(x_last, y0)]
    neg = [(x_first, y0)] + [(x, max(y, y0)) for x, y in line] + [(x_last, y0)]
    if all(abs(y - y0) < 0.01 for _, y in pos):
        pos = []
    if all(abs(y - y0) < 0.01 for _, y in neg):
        neg = []
    return pos, neg
