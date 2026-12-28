"""استراتژی‌ساز چندپایه با نمودار سود و زیان."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from ..core import pricing, strategy  # noqa: E402
from ..core.strategy import Leg  # noqa: E402
from .chart import PayoffChart  # noqa: E402
from .common import choice_row, fnum, frial, num_row, out_row, read, switch_row  # noqa: E402
from .pages import MARKET_KEYS, MARKET_NAMES  # noqa: E402

LEG_KINDS = ["اختیار خرید (کال)", "اختیار فروش (پوت)", "سهم"]
LEG_KIND_KEYS = ["call", "put", "stock"]


class StrategyPage(Gtk.Box):
    def __init__(self, app_state, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app_state = app_state
        self.window = window
        self.legs: list[Leg] = []
        page = Adw.PreferencesPage()
        self.append(page)
        page.set_vexpand(True)
        u = self.recalc

        g = Adw.PreferencesGroup(title="بازار", description="قیمت‌ها به ریال")
        self.spot = num_row("قیمت سهم پایه", "10000", u)
        self.days = num_row("روز تا سررسید", "30", u)
        self.vol = num_row("نوسان سالانه (٪)", "40", u)
        self.rate = num_row("نرخ بهره (٪)", f"{app_state.rate_pct:g}", u)
        self.market = choice_row("بازار", MARKET_NAMES, u)
        self.fund = switch_row("دارایی پایه صندوق است", "مالیات تسویهٔ فیزیکی ندارد", u)
        for w in (self.spot, self.days, self.vol, self.rate, self.market, self.fund):
            g.add(w)
        page.add(g)

        lg = Adw.PreferencesGroup(title="پایه‌ها")
        bar = Gtk.Box(spacing=6)
        self.preset = Gtk.DropDown.new_from_strings(["الگوی آماده…"] + list(strategy.PRESETS))
        self.preset.connect("notify::selected", self.on_preset)
        add = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="افزودن پایه")
        add.add_css_class("flat")
        add.connect("clicked", lambda *_: self.edit_leg(None))
        clear = Gtk.Button(icon_name="edit-clear-all-symbolic", tooltip_text="پاک کردن همه")
        clear.add_css_class("flat")
        clear.connect("clicked", lambda *_: self.set_legs([]))
        for w in (self.preset, add, clear):
            bar.append(w)
        lg.set_header_suffix(bar)
        self.leg_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.leg_list.add_css_class("boxed-list")
        lg.add(self.leg_list)
        page.add(lg)

        cg = Adw.PreferencesGroup(title="نمودار سود و زیان",
                                  description="خط پر: سررسید با همهٔ هزینه‌ها · خط‌چین آبی: امروز (بلک‌شولز)")
        self.chart = PayoffChart()
        frame = Gtk.Frame()
        frame.set_child(self.chart)
        cg.add(frame)
        page.add(cg)

        sg = Adw.PreferencesGroup(title="خلاصهٔ موقعیت")
        self.o_net = out_row("پرمیوم خالص (+ دریافتی / − پرداختی)")
        self.o_fees = out_row("کارمزد باز کردن")
        self.o_maxp = out_row("بیشترین سود در سررسید")
        self.o_maxl = out_row("بیشترین زیان در سررسید")
        self.o_be = out_row("نقطه‌های سربه‌سر")
        self.o_delta = out_row("دلتای کل (معادل سهم)")
        self.o_theta = out_row("تتای کل (ریال در روز)")
        self.o_vega = out_row("وگای کل (ریال برای ۱٪ نوسان)")
        for w in (self.o_net, self.o_fees, self.o_maxp, self.o_maxl, self.o_be,
                  self.o_delta, self.o_theta, self.o_vega):
            sg.add(w)
        page.add(sg)
        self.rebuild_list()
        self.recalc()

    # --- ورودی‌ها
    def params(self):
        return (read(self.spot, minimum=1e-9), read(self.days, minimum=0),
                read(self.vol, minimum=0) / 100, read(self.rate, minimum=-100) / 100,
                MARKET_KEYS[self.market.get_selected()], self.fund.switch.get_active())

    def on_preset(self, dd, _):
        i = dd.get_selected()
        if i == 0:
            return
        name = list(strategy.PRESETS)[i - 1]
        dd.set_selected(0)
        try:
            spot, days, vol, r, *_ = self.params()
        except ValueError:
            return
        step = max(round(spot * 0.1, -2), 1)
        base = round(spot, -2) or spot
        legs = []
        for kind, side, off in strategy.PRESETS[name]:
            if kind == "stock":
                legs.append(Leg("stock", side, 0, spot, 1, 1000))
            else:
                k = max(base + off * step, step)
                legs.append(Leg(kind, side, k, round(pricing.bs_price(kind, spot, k, days, r, vol)), 1, 1000))
        self.set_legs(legs)

    def set_legs(self, legs):
        self.legs = legs
        self.rebuild_list()
        self.recalc()

    def rebuild_list(self):
        while (child := self.leg_list.get_first_child()) is not None:
            self.leg_list.remove(child)
        if not self.legs:
            row = Adw.ActionRow(title="هنوز پایه‌ای نیست", subtitle="یک الگوی آماده انتخاب کنید یا با + پایه اضافه کنید")
            self.leg_list.append(row)
            return
        for i, leg in enumerate(self.legs):
            if leg.kind == "stock":
                sub = f"{fnum(leg.units)} سهم به قیمت {fnum(leg.price)}"
            else:
                sub = (f"اعمال {fnum(leg.strike)} · پرمیوم {fnum(leg.price)} · "
                       f"{fnum(leg.qty)} قرارداد × {fnum(leg.size)}")
            row = Adw.ActionRow(title=leg.label(), subtitle=sub, activatable=True)
            row.connect("activated", lambda _r, i=i: self.edit_leg(i))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text="حذف")
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, i=i: self.set_legs(self.legs[:i] + self.legs[i + 1:]))
            row.add_suffix(rm)
            self.leg_list.append(row)

    def edit_leg(self, idx):
        leg = self.legs[idx] if idx is not None else Leg("call", "long", 10000, 500, 1, 1000)
        dlg = Adw.AlertDialog(heading="ویرایش پایه" if idx is not None else "پایهٔ تازه")
        grp = Adw.PreferencesGroup()
        kind = choice_row("نوع", LEG_KINDS, selected=LEG_KIND_KEYS.index(leg.kind))
        side = choice_row("جهت", ["خرید", "فروش"], selected=0 if leg.side == "long" else 1)
        strike = num_row("قیمت اعمال", str(int(leg.strike)))
        price = num_row("پرمیوم یا قیمت سهم (هر سهم)", str(int(leg.price)))
        qty = num_row("تعداد", str(leg.qty))
        size = num_row("اندازهٔ قرارداد", str(leg.size))
        for w in (kind, side, strike, price, qty, size):
            grp.add(w)
        dlg.set_extra_child(grp)
        dlg.add_response("cancel", "انصراف")
        dlg.add_response("ok", "ذخیره")
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("ok")

        def done(_d, resp):
            if resp != "ok":
                return
            try:
                k = LEG_KIND_KEYS[kind.get_selected()]
                new = Leg(k, "long" if side.get_selected() == 0 else "short",
                          read(strike, minimum=0) if k != "stock" else 0.0,
                          read(price, minimum=0), int(read(qty, minimum=1)), int(read(size, minimum=1)))
                if k != "stock" and new.strike <= 0:
                    raise ValueError
            except ValueError:
                self.window.toast("ورودی پایه نامعتبر بود")
                return
            legs = list(self.legs)
            if idx is None:
                legs.append(new)
            else:
                legs[idx] = new
            self.set_legs(legs)

        dlg.connect("response", done)
        dlg.present(self.window)

    # --- محاسبه
    def recalc(self):
        if not hasattr(self, "chart"):
            return
        if not self.legs:
            self.chart.set_data([], [], None)
            for r in (self.o_net, self.o_fees, self.o_maxp, self.o_maxl, self.o_be,
                      self.o_delta, self.o_theta, self.o_vega):
                r.value.set_label("—")
            return
        try:
            spot, days, vol, r, mk, fund = self.params()
        except ValueError:
            return
        lo, hi = strategy.price_range(self.legs, spot)
        exp = strategy.curve(self.legs, lo, hi, market=mk, fund=fund)
        today = strategy.curve(self.legs, lo, hi, today=True, days=days, r=r, vol=vol, market=mk) if days > 0 else []
        self.chart.set_data(exp, today, spot)
        s = strategy.summarize(self.legs, spot, days, r, vol, mk, fund)
        self.o_net.value.set_label(frial(s.net_premium, sign=True))
        self.o_fees.value.set_label(frial(s.total_fees_open))
        self.o_maxp.value.set_label(frial(s.max_profit))
        self.o_maxl.value.set_label(frial(s.max_loss))
        self.o_be.value.set_label("، ".join(fnum(b) for b in s.breakevens) or "ندارد")
        self.o_delta.value.set_label(fnum(s.delta, 0))
        self.o_theta.value.set_label(fnum(s.theta_day, 0, True))
        self.o_vega.value.set_label(fnum(s.vega_pct, 0, True))
