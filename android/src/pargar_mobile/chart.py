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

    def _resized(self, widget, width, height, **kw):
        self.w, self.h = width, height
        self.draw()

    def set_data(self, expiry, today, spot, band=None):
        self.expiry, self.today, self.spot, self.band = expiry, today, spot, band
        self.draw()

    # --- رسم
    def _fg(self, a=1.0):
        c = (230, 230, 230) if self.dark else (30, 30, 30)
        return rgba(*c, a) if a < 1 else rgb(*c)

    def _text(self, c, text, x, y, color, anchor="left"):
        w, h = c.measure_text(text, self.font)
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
        c = self.canvas
        c.root_state.drawing_actions.clear()
        w = self.w or getattr(c.layout, "content_width", 0) or 320
        h = self.h or 250
        fg = self._fg()
        if not self.expiry:
            self._text(c, t("chart.empty"), w / 2, h / 2, fg, "center")
            c.redraw()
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
        pad_l = max([40] + [c.measure_text(s, self.font)[0] + 8 for _, s in labels])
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
        # ناحیهٔ سود (سبز) و زیان (قرمز) زیر منحنی سررسید
        for (sa, va), (sb, vb) in zip(self.expiry, self.expiry[1:]):
            col = GREEN if (va + vb) / 2 >= 0 else RED
            top, bot = sorted((Y(max(va, vb, 0)), Y(min(va, vb, 0))))
            self._rect(c, X(sa), top, max(X(sb) - X(sa), 1), bot - top, rgba(*col, 0.14))
        for v, lbl in labels:
            self._line(c, [(pad_l, Y(v)), (w - PAD_R, Y(v))], self._fg(0.15), 1)
            self._text(c, lbl, pad_l - 4, Y(v), fg, "right")
        # درجه‌های گرد قیمت؛ برچسب نزدیک لبه به داخل می‌چسبد تا بریده نشود
        for v in inner_ticks(x0, x1, max(3, int(pw / 90))):
            x = X(v)
            tw = c.measure_text(fprice(v), self.font)[0]
            anchor = "left" if x - tw / 2 < 2 else ("right" if x + tw / 2 > w - 2 else "center")
            self._line(c, [(x, PAD_T + ph), (x, PAD_T + ph + 4)], self._fg(0.3), 1)
            self._text(c, fprice(v), x, h - PAD_B / 2, fg, anchor)
        self._line(c, [(pad_l, Y(0)), (w - PAD_R, Y(0))], self._fg(0.6), 1.2)
        if self.spot and x0 <= self.spot <= x1:
            self._line(c, [(X(self.spot), PAD_T), (X(self.spot), PAD_T + ph)], rgb(*BLUE), 1.2, [4, 4])
        if self.today:
            self._line(c, [(X(a), Y(b)) for a, b in self.today], rgb(*BLUE), 1.8, [6, 4])
        self._line(c, [(X(a), Y(b)) for a, b in self.expiry], fg, 2.4)
        c.redraw()
