"""استراتژی‌ساز چندپایه با نمودار سود و زیان."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

import datetime as dt  # noqa: E402

from ..core import jalali, pricing, strategy  # noqa: E402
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
                                  description="خط پر: سررسید با همهٔ هزینه‌ها · خط‌چین آبی: امروز (بلک‌شولز) · نوار آبی: حرکت مورد انتظار")
        self.chart = PayoffChart()
        frame = Gtk.Frame()
        frame.set_child(self.chart)
        cg.add(frame)
        page.add(cg)

        # ماتریس سود و زیان
        mg = Adw.PreferencesGroup(title="ماتریس سود و زیان",
                                  description="قیمت سهم پایه در برابر زمان؛ ستون آخر سررسید با همهٔ هزینه‌ها")
        mbar = Gtk.Box(spacing=6)
        self.m_step = Gtk.DropDown.new_from_strings(["گام ۲٪", "گام ۵٪", "گام ۱۰٪"])
        self.m_step.set_selected(1)
        self.m_step.connect("notify::selected", lambda *_: self.recalc())
        mexp = Gtk.Button(icon_name="document-save-symbolic", tooltip_text="ذخیرهٔ ماتریس (CSV)")
        mexp.add_css_class("flat")
        mexp.connect("clicked", self.on_export_matrix)
        mbar.append(self.m_step)
        mbar.append(mexp)
        mg.set_header_suffix(mbar)
        self.m_grid = Gtk.Grid(column_spacing=4, row_spacing=4)
        self.m_grid.set_margin_top(6)
        self.m_grid.set_margin_bottom(6)
        msc = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER)
        msc.set_child(self.m_grid)
        msc.set_propagate_natural_height(True)
        mg.add(msc)
        page.add(mg)
        self.matrix = None

        sg = Adw.PreferencesGroup(title="خلاصهٔ موقعیت")
        self.o_net = out_row("پرمیوم خالص")
        self.o_fees = out_row("کارمزد باز کردن")
        self.o_maxp = out_row("بیشترین سود در سررسید")
        self.o_maxl = out_row("بیشترین زیان در سررسید")
        self.o_be = out_row("نقطه‌های سربه‌سر")
        self.o_rr = out_row("نسبت سود به زیان")
        self.o_pop = out_row("احتمال سود در سررسید")
        self.o_ev = out_row("سود و زیان مورد انتظار")
        self.o_move = out_row("حرکت مورد انتظار تا سررسید (۱σ)")
        self.o_delta = out_row("دلتای کل (معادل سهم)")
        self.o_theta = out_row("تتای کل (ریال در روز)")
        self.o_vega = out_row("وگای کل (ریال برای ۱٪ نوسان)")
        self.out_rows = (self.o_net, self.o_fees, self.o_maxp, self.o_maxl, self.o_be, self.o_rr,
                         self.o_pop, self.o_ev, self.o_move, self.o_delta, self.o_theta, self.o_vega)
        for w in self.out_rows:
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
        if not hasattr(self, "out_rows"):
            return
        if not self.legs:
            self.chart.set_data([], [], None)
            for r in self.out_rows:
                r.value.set_label("—")
            self.fill_matrix(None)
            return
        try:
            spot, days, vol, r, mk, fund = self.params()
        except ValueError:
            return
        lo, hi = strategy.price_range(self.legs, spot)
        exp = strategy.curve(self.legs, lo, hi, market=mk, fund=fund)
        today = strategy.curve(self.legs, lo, hi, today=True, days=days, r=r, vol=vol, market=mk) if days > 0 else []
        s = strategy.summarize(self.legs, spot, days, r, vol, mk, fund)
        st = strategy.stats(self.legs, spot, days, r, vol, mk, fund, summary=s)
        self.chart.set_data(exp, today, spot, st.range_1sd if days > 0 else None)
        self.o_net.value.set_label(frial(s.net_premium, sign=True, pos='دریافتی', neg='پرداختی'))
        self.o_fees.value.set_label(frial(s.total_fees_open))
        self.o_maxp.value.set_label(frial(s.max_profit))
        self.o_maxl.value.set_label(frial(s.max_loss))
        self.o_be.value.set_label("، ".join(fnum(b) for b in s.breakevens) or "ندارد")
        self.o_delta.value.set_label(fnum(s.delta, 0))
        self.o_theta.value.set_label(fnum(s.theta_day))
        self.o_vega.value.set_label(fnum(s.vega_pct))
        self.o_rr.value.set_label("نامحدود" if st.risk_reward is None else f"۱ به {fnum(st.risk_reward, 2)}" if st.risk_reward > 0 else "بدون سود")
        self.o_pop.value.set_label(f"{fnum(st.prob_profit * 100, 1)}٪")
        self.o_ev.value.set_label(frial(st.expected_pnl, sign=True))
        self.o_move.value.set_label(f"{fnum(st.move_1sd)} ریال، بین {fnum(st.range_1sd[0])} تا {fnum(st.range_1sd[1])}")
        step = (2.0, 5.0, 10.0)[self.m_step.get_selected()]
        self.fill_matrix(strategy.pnl_matrix(self.legs, spot, days, r, vol, mk, fund, step_pct=step))

    # --- ماتریس
    def fill_matrix(self, m):
        self.matrix = m
        while (c := self.m_grid.get_first_child()) is not None:
            self.m_grid.remove(c)
        if m is None:
            self.m_grid.attach(Gtk.Label(label="پایه‌ای اضافه کنید", css_classes=["dim-label"]), 0, 0, 1, 1)
            return
        today = dt.date.today()
        peak = max((abs(v) for row in m.values for v in row), default=1) or 1
        unit, uname = (1e6, "میلیون ریال") if peak >= 1e8 else (1e3, "هزار ریال") if peak >= 1e5 else (1, "ریال")
        head = Gtk.Label(label=f"قیمت پایه\nسود و زیان به {uname}", css_classes=["pnl-head"], xalign=0)
        self.m_grid.attach(head, 0, 0, 1, 1)
        for j, d in enumerate(m.days_left):
            if d <= 0:
                t = "سررسید"
            elif j == 0:
                t = f"امروز ({fnum(d)} روز)"
            else:
                t = f"{fnum(d)} روز مانده"
            date = jalali.fmt(today + dt.timedelta(days=round(m.days_left[0] - d)))
            lbl = Gtk.Label(label=f"{t}\n{date}", css_classes=["pnl-head"], justify=Gtk.Justification.CENTER)
            self.m_grid.attach(lbl, j + 1, 0, 1, 1)
        spot_i = len(m.prices) // 2
        for i, (p, row) in enumerate(zip(m.prices, m.values)):
            pct = (p / m.prices[spot_i] - 1) * 100
            ptxt = fnum(p) + ("" if i == spot_i else f"  ({fnum(abs(pct))}٪ {'بالاتر' if pct > 0 else 'پایین‌تر'})")
            pl = Gtk.Label(label=ptxt, css_classes=["pnl-head"] + (["pnl-spot"] if i == spot_i else []), xalign=0)
            self.m_grid.attach(pl, 0, i + 1, 1, 1)
            for j, v in enumerate(row):
                f = abs(v) / peak
                lvl = 0 if f < 0.02 else 1 if f < 0.34 else 2 if f < 0.67 else 3
                cls = "pnl-z" if lvl == 0 else ("pnl-p" if v > 0 else "pnl-n") + str(lvl)
                cell = Gtk.Label(label=fnum(v / unit), css_classes=["pnl-cell", cls], hexpand=True)
                cell.set_tooltip_text(frial(v, sign=True))
                self.m_grid.attach(cell, j + 1, i + 1, 1, 1)

    def on_export_matrix(self, *_):
        m = self.matrix
        if m is None:
            return
        dlg = Gtk.FileDialog(title="ذخیرهٔ ماتریس سود و زیان", initial_name="pargar-matrix.csv")

        def done(d, res):
            try:
                f = d.save_finish(res)
            except Exception:
                return
            import csv
            with open(f.get_path(), "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(["price"] + [f"days_left_{d:g}" for d in m.days_left])
                for p, row in zip(m.prices, m.values):
                    w.writerow([round(p)] + [round(v) for v in row])
        dlg.save(self.window, None, done)
