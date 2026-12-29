"""نمودار سود و زیان با Gtk.Snapshot و Gsk (بدون وابستگی به cairo یا matplotlib)."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

from ..core.axis import inner_ticks, nice_ticks  # noqa: E402
from ..i18n import t  # noqa: E402
from .common import fprice, short_money  # noqa: E402

PAD_L, PAD_R, PAD_T, PAD_B = 70, 16, 16, 34


def _rgba(r, g, b, a=1.0) -> Gdk.RGBA:
    c = Gdk.RGBA()
    c.red, c.green, c.blue, c.alpha = r, g, b, a
    return c


GREEN = _rgba(0.18, 0.76, 0.49)
RED = _rgba(0.88, 0.11, 0.14)
BLUE = _rgba(0.21, 0.52, 0.89)


class PayoffChart(Gtk.Widget):
    def __init__(self):
        super().__init__()
        self.set_size_request(-1, 260)
        self.set_hexpand(True)
        self.set_direction(Gtk.TextDirection.LTR)  # محور قیمت از چپ به راست
        self.expiry: list[tuple[float, float]] = []
        self.today: list[tuple[float, float]] = []
        self.spot: float | None = None
        self.band: tuple[float, float] | None = None

    def set_data(self, expiry, today, spot, band=None):
        self.expiry, self.today, self.spot, self.band = expiry, today, spot, band
        self.queue_draw()

    # --- رسم
    def _text(self, snap, text, x, y, color, anchor="left"):
        layout = self.create_pango_layout(text)
        w, h = layout.get_pixel_size()
        if anchor == "right":
            x -= w
        elif anchor == "center":
            x -= w / 2
        snap.save()
        snap.translate(Graphene.Point().init(x, y - h / 2))
        snap.append_layout(layout, color)
        snap.restore()

    def _line(self, snap, pts, color, width=2.0, dash=None):
        if len(pts) < 2:
            return
        b = Gsk.PathBuilder.new()
        b.move_to(*pts[0])
        for p in pts[1:]:
            b.line_to(*p)
        st = Gsk.Stroke.new(width)
        if dash:
            st.set_dash(dash)
        snap.append_stroke(b.to_path(), st, color)

    def do_snapshot(self, snap):
        w, h = self.get_width(), self.get_height()
        fg = self.get_color()
        grid = _rgba(fg.red, fg.green, fg.blue, 0.15)
        if not self.expiry:
            self._text(snap, t("chart.empty"), w / 2, h / 2, fg, "center")
            return
        xs = [p[0] for p in self.expiry]
        ys = [p[1] for p in self.expiry] + [p[1] for p in self.today] + [0.0]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        if y1 - y0 < 1e-9:
            y0, y1 = y0 - 1, y1 + 1
        # درجه‌های گرد که اگر نمودار از صفر بگذرد صفر را هم دارند
        y0, y1, yticks = nice_ticks(y0, y1, 4)
        m = (y1 - y0) * 0.03
        y0, y1 = y0 - m, y1 + m
        # حاشیهٔ چپ به اندازهٔ بلندترین برچسب محور تا برچسب بریده نشود
        labels = [(v, short_money(v)) for v in yticks]
        pad_l = max([PAD_L] + [self.create_pango_layout(s).get_pixel_size()[0] + 12 for _, s in labels])
        pw, ph = w - pad_l - PAD_R, h - PAD_T - PAD_B

        def X(v):
            return pad_l + (v - x0) / (x1 - x0) * pw

        def Y(v):
            return PAD_T + (y1 - v) / (y1 - y0) * ph

        # بازهٔ حرکت مورد انتظار (یک انحراف معیار)
        if self.band:
            a, b = max(self.band[0], x0), min(self.band[1], x1)
            if b > a:
                r = Graphene.Rect().init(X(a), PAD_T, X(b) - X(a), ph)
                snap.append_color(_rgba(BLUE.red, BLUE.green, BLUE.blue, 0.07), r)
                self._text(snap, t("chart.band"), X(a) + 4, PAD_T + 8, BLUE, "left")
        # ناحیهٔ سود و زیان
        for (sa, va), (sb, vb) in zip(self.expiry, self.expiry[1:]):
            col = GREEN if (va + vb) / 2 >= 0 else RED
            top, bot = sorted((Y(max(va, vb, 0)), Y(min(va, vb, 0))))
            r = Graphene.Rect().init(X(sa), top, max(X(sb) - X(sa), 1), bot - top)
            snap.append_color(_rgba(col.red, col.green, col.blue, 0.10), r)
        # خطوط راهنما
        for v, lbl in labels:
            self._line(snap, [(pad_l, Y(v)), (w - PAD_R, Y(v))], grid, 1)
            self._text(snap, lbl, pad_l - 6, Y(v), fg, "right")
        # درجه‌های گرد قیمت (مثلاً ۸۰، ۱۰۰، ۱۲۰)؛ برچسب نزدیک لبه به داخل می‌چسبد تا بریده نشود
        for v in inner_ticks(x0, x1, max(3, int(pw / 110))):
            x = X(v)
            tw = self.create_pango_layout(fprice(v)).get_pixel_size()[0]
            anchor = "left" if x - tw / 2 < 2 else ("right" if x + tw / 2 > w - 2 else "center")
            self._line(snap, [(x, PAD_T + ph), (x, PAD_T + ph + 4)], grid, 1)
            self._text(snap, fprice(v), x, h - PAD_B / 2, fg, anchor)
        self._line(snap, [(pad_l, Y(0)), (w - PAD_R, Y(0))], _rgba(fg.red, fg.green, fg.blue, 0.6), 1.2)
        if self.spot and x0 <= self.spot <= x1:
            self._line(snap, [(X(self.spot), PAD_T), (X(self.spot), PAD_T + ph)], BLUE, 1.2, [4, 4])
        if self.today:
            self._line(snap, [(X(a), Y(b)) for a, b in self.today], BLUE, 1.6, [6, 4])
        self._line(snap, [(X(a), Y(b)) for a, b in self.expiry], fg, 2.2)
