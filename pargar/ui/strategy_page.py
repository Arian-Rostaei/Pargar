"""استراتژی‌ساز چندپایه با نمودار سود و زیان."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

import datetime as dt  # noqa: E402

from ..core import strategy  # noqa: E402
from ..core.strategy import Leg  # noqa: E402
from ..i18n import t  # noqa: E402
from .chart import PayoffChart  # noqa: E402
from .common import (CTX, action_row, ccy_name, choice_row, fdate, fmoney, fnum, fpct, fprice, fqty,  # noqa: E402
                     money_units, num_row, num_text, out_row, read, switch_row, to_display)
from .pages import DEFAULTS, EXCHANGE_KEYS, exchange_names  # noqa: E402

LEG_KIND_KEYS = ["call", "put", "stock"]


def leg_kinds(key: str) -> list[str]:
    return [t("kind.call_long"), t("kind.put_long"), t("kind.underlying_" + key)]


def leg_label(leg: Leg, key: str) -> str:
    names = {"call": t("kind.call"), "put": t("kind.put"), "stock": t("kind.underlying_" + key)}
    return t("leg.label", side=t("side." + leg.side), kind=names[leg.kind])


class StrategyPage(Gtk.Box):
    def __init__(self, app_state, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app_state = app_state
        self.window = window
        self.legs: list[Leg] = []
        self.key = app_state.market_key
        dfl = DEFAULTS[self.key]
        page = Adw.PreferencesPage()
        self.append(page)
        page.set_vexpand(True)
        u = self.recalc

        desc = (t("common.inputs_in", ccy=ccy_name(CTX.native)) if CTX.native == CTX.display else
                t("common.inputs_outputs", ccy=ccy_name(CTX.native), out=ccy_name(CTX.display)))
        g = Adw.PreferencesGroup(title=t("strategy.market"), description=desc)
        self.spot = num_row(t("field.spot_" + self.key), dfl["spot"], u)
        self.days = num_row(t("field.days"), "30", u)
        self.vol = num_row(t("field.vol"), dfl["vol"], u)
        self.rate = num_row(t("field.rate_short"), f"{app_state.rate_pct():g}", u)
        self.q = num_row(t("field.div_yield"), "0", u)
        self.market = choice_row(t("field.exchange"), exchange_names(), u)
        self.fund = switch_row(t("field.fund"), t("strategy.fund_sub"), u)
        for w in (self.spot, self.days, self.vol, self.rate, self.q, self.market, self.fund):
            g.add(w)
        self.q.set_visible(self.key == "us")
        self.market.set_visible(self.key == "tse")
        self.fund.set_visible(self.key == "tse")
        page.add(g)

        lg = Adw.PreferencesGroup(title=t("strategy.legs"))
        bar = Gtk.Box(spacing=6)
        self.preset = Gtk.DropDown.new_from_strings(
            [t("strategy.preset")] + [t("preset." + k) for k in strategy.PRESETS])
        self.preset.connect("notify::selected", self.on_preset)
        add = Gtk.Button(icon_name="list-add-symbolic", tooltip_text=t("strategy.add_leg"))
        add.add_css_class("flat")
        add.connect("clicked", lambda *_: self.edit_leg(None))
        clear = Gtk.Button(icon_name="edit-clear-all-symbolic", tooltip_text=t("strategy.clear"))
        clear.add_css_class("flat")
        clear.connect("clicked", lambda *_: self.set_legs([]))
        for w in (self.preset, add, clear):
            bar.append(w)
        lg.set_header_suffix(bar)
        self.leg_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.leg_list.add_css_class("boxed-list")
        lg.add(self.leg_list)
        page.add(lg)

        cg = Adw.PreferencesGroup(title=t("strategy.chart"),
                                  description=t("strategy.chart_desc", model=t("model." + self.key)))
        self.chart = PayoffChart()
        frame = Gtk.Frame()
        frame.set_child(self.chart)
        cg.add(frame)
        page.add(cg)

        # ماتریس سود و زیان
        mg = Adw.PreferencesGroup(title=t("matrix.title"), description=t("matrix.desc_" + self.key))
        mbar = Gtk.Box(spacing=6)
        self.m_step = Gtk.DropDown.new_from_strings([t("matrix.step", pct=fpct(x, 0)) for x in (2, 5, 10)])
        self.m_step.set_selected(1)
        self.m_step.connect("notify::selected", lambda *_: self.recalc())
        mexp = Gtk.Button(icon_name="document-save-symbolic", tooltip_text=t("matrix.save"))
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

        sg = Adw.PreferencesGroup(title=t("summary.title"),
                                  description=t("common.outputs_in", ccy=ccy_name(CTX.display)))
        self.o_net = out_row(t("summary.net"))
        self.o_fees = out_row(t("summary.fees"))
        self.o_maxp = out_row(t("summary.maxp"))
        self.o_maxl = out_row(t("summary.maxl"))
        self.o_be = out_row(t("summary.be"))
        self.o_rr = out_row(t("summary.rr"))
        self.o_pop = out_row(t("summary.pop"))
        self.o_ev = out_row(t("summary.ev"))
        self.o_move = out_row(t("summary.move"), long=True)
        self.o_delta = out_row(t("summary.delta_" + self.key))
        self.o_theta = out_row(t("summary.theta", ccy=ccy_name(CTX.display)))
        self.o_vega = out_row(t("summary.vega", ccy=ccy_name(CTX.display)))
        self.out_rows = (self.o_net, self.o_fees, self.o_maxp, self.o_maxl, self.o_be, self.o_rr,
                         self.o_pop, self.o_ev, self.o_move, self.o_delta, self.o_theta, self.o_vega)
        for w in self.out_rows:
            sg.add(w)
        page.add(sg)
        self.rebuild_list()
        self.recalc()

    # --- ورودی‌ها
    def params(self):
        spot = read(self.spot, minimum=1e-9)
        days = read(self.days, minimum=0)
        vol = read(self.vol, minimum=0) / 100
        r = read(self.rate, minimum=-100) / 100
        q = read(self.q, default=0.0) / 100 if self.key == "us" else 0.0
        mk = self.app_state.market(exchange=EXCHANGE_KEYS[self.market.get_selected()],
                                   fund=self.fund.switch.get_active(), q=q, spot=spot)
        return spot, days, vol, r, mk

    def on_preset(self, dd, _):
        i = dd.get_selected()
        if i == 0:
            return
        name = list(strategy.PRESETS)[i - 1]
        dd.set_selected(0)
        try:
            spot, days, vol, r, mk = self.params()
        except ValueError:
            return
        self.set_legs(strategy.build_preset(name, spot, days, r, vol, mk))

    def set_legs(self, legs):
        self.legs = legs
        self.rebuild_list()
        self.recalc()

    def rebuild_list(self):
        while (child := self.leg_list.get_first_child()) is not None:
            self.leg_list.remove(child)
        if not self.legs:
            row = action_row(t("strategy.no_legs"), t("strategy.no_legs_sub"))
            self.leg_list.append(row)
            return
        for i, leg in enumerate(self.legs):
            if leg.kind == "stock":
                sub = t("leg.stock_sub_" + self.key, units=fqty(leg.units), price=fprice(leg.price))
            else:
                sub = t("leg.option_sub", strike=fprice(leg.strike), price=fprice(leg.price),
                        qty=fqty(leg.qty), size=fqty(leg.size))
            row = action_row(leg_label(leg, self.key), sub, activatable=True)
            row.connect("activated", lambda _r, i=i: self.edit_leg(i))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=t("common.delete"))
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, i=i: self.set_legs(self.legs[:i] + self.legs[i + 1:]))
            row.add_suffix(rm)
            self.leg_list.append(row)

    def edit_leg(self, idx):
        dfl = DEFAULTS[self.key]
        mk_size = self.app_state.market().default_size
        leg = self.legs[idx] if idx is not None else Leg("call", "long", float(dfl["strike"]),
                                                         float(dfl["price"]), 1, mk_size)
        dlg = Adw.AlertDialog(heading=t("leg.edit") if idx is not None else t("leg.new"))
        grp = Adw.PreferencesGroup()
        kind = choice_row(t("field.kind"), leg_kinds(self.key), selected=LEG_KIND_KEYS.index(leg.kind))
        side = choice_row(t("leg.direction"), [t("side.long"), t("side.short")],
                          selected=0 if leg.side == "long" else 1)
        strike = num_row(t("field.strike"), num_text(leg.strike))
        price = num_row(t("leg.price_" + self.key), num_text(leg.price))
        qty = num_row(t("field.qty"), num_text(leg.qty))
        size = num_row(t("field.size_" + self.key), num_text(leg.size))
        for w in (kind, side, strike, price, qty, size):
            grp.add(w)
        dlg.set_extra_child(grp)
        dlg.add_response("cancel", t("common.cancel"))
        dlg.add_response("ok", t("common.save"))
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("ok")

        def done(_d, resp):
            if resp != "ok":
                return
            try:
                k = LEG_KIND_KEYS[kind.get_selected()]
                frac = self.key == "crypto"
                q = read(qty, minimum=0.1 if frac else 1)
                new = Leg(k, "long" if side.get_selected() == 0 else "short",
                          read(strike, minimum=0) if k != "stock" else 0.0,
                          read(price, minimum=0), q if frac else int(q),
                          read(size, minimum=1e-9) if frac else int(read(size, minimum=1)))
                if k != "stock" and new.strike <= 0:
                    raise ValueError
            except ValueError:
                self.window.toast(t("leg.invalid"))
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
            spot, days, vol, r, mk = self.params()
        except ValueError:
            return
        lo, hi = strategy.price_range(self.legs, spot)
        conv = to_display
        exp = [(x, conv(y)) for x, y in strategy.curve(self.legs, lo, hi, market=mk)]
        today = ([(x, conv(y)) for x, y in
                  strategy.curve(self.legs, lo, hi, n=121 if mk.american else 241, today=True,
                                 days=days, r=r, vol=vol, market=mk)] if days > 0 else [])
        s = strategy.summarize(self.legs, spot, days, r, vol, mk)
        st = strategy.stats(self.legs, spot, days, r, vol, mk, summary=s)
        self.chart.set_data(exp, today, spot, st.range_1sd if days > 0 else None)
        self.o_net.value.set_label(fmoney(s.net_premium, sign=True, pos=t("summary.received"),
                                          neg=t("summary.paid")))
        self.o_fees.value.set_label(fmoney(s.total_fees_open))
        self.o_maxp.value.set_label(fmoney(s.max_profit))
        self.o_maxl.value.set_label(fmoney(s.max_loss))
        self.o_be.value.set_label(t("list_sep").join(fprice(b) for b in s.breakevens) or t("summary.none"))
        self.o_delta.value.set_label(fnum(s.delta, 2 if self.key == "crypto" else 0))
        dec = 2 if CTX.display == "USD" else 0
        self.o_theta.value.set_label(fnum(conv(s.theta_day), dec))
        self.o_vega.value.set_label(fnum(conv(s.vega_pct), dec))
        if st.risk_reward is None:
            rr = t("unlimited")
        elif st.risk_reward > 0:
            rr = t("summary.rr_fmt", one=fnum(1), x=fnum(st.risk_reward, 2))
        else:
            rr = t("summary.no_profit")
        self.o_rr.value.set_label(rr)
        self.o_pop.value.set_label(fpct(st.prob_profit * 100, 1))
        self.o_ev.value.set_label(fmoney(st.expected_pnl, sign=True))
        self.o_move.value.set_label(t("summary.move_fmt", move=fmoney(st.move_1sd, convert=False),
                                      lo=fprice(st.range_1sd[0]), hi=fprice(st.range_1sd[1])))
        step = (2.0, 5.0, 10.0)[self.m_step.get_selected()]
        self.fill_matrix(strategy.pnl_matrix(self.legs, spot, days, r, vol, mk, step_pct=step))

    # --- ماتریس
    def fill_matrix(self, m):
        self.matrix = m
        while (c := self.m_grid.get_first_child()) is not None:
            self.m_grid.remove(c)
        if m is None:
            self.m_grid.attach(Gtk.Label(label=t("chart.empty"), css_classes=["dim-label"]), 0, 0, 1, 1)
            return
        today = dt.date.today()
        vals = [[to_display(v) for v in row] for row in m.values]
        peak = max((abs(v) for row in vals for v in row), default=1) or 1
        unit, uname = money_units(peak)
        cell_dec = 2 if (CTX.display == "USD" and unit == 1 and peak < 100) else 0
        head = Gtk.Label(label=t("matrix.head", unit=uname), css_classes=["pnl-head"], xalign=0)
        self.m_grid.attach(head, 0, 0, 1, 1)
        for j, d in enumerate(m.days_left):
            if d <= 0:
                txt = t("matrix.expiry")
            elif j == 0:
                txt = t("matrix.today", days=fnum(d))
            else:
                txt = t("matrix.days_left", days=fnum(d))
            date = fdate(today + dt.timedelta(days=round(m.days_left[0] - d)))
            lbl = Gtk.Label(label=f"{txt}\n{date}", css_classes=["pnl-head"], justify=Gtk.Justification.CENTER)
            self.m_grid.attach(lbl, j + 1, 0, 1, 1)
        spot_i = len(m.prices) // 2
        for i, (p, row) in enumerate(zip(m.prices, vals)):
            pct = (p / m.prices[spot_i] - 1) * 100
            ptxt = fprice(p) + ("" if i == spot_i else "  " + t(
                "matrix.above" if pct > 0 else "matrix.below", pct=fpct(abs(pct), 0)))
            pl = Gtk.Label(label=ptxt, css_classes=["pnl-head"] + (["pnl-spot"] if i == spot_i else []), xalign=0)
            self.m_grid.attach(pl, 0, i + 1, 1, 1)
            for j, v in enumerate(row):
                f = abs(v) / peak
                lvl = 0 if f < 0.02 else 1 if f < 0.34 else 2 if f < 0.67 else 3
                cls = "pnl-z" if lvl == 0 else ("pnl-p" if v > 0 else "pnl-n") + str(lvl)
                cell = Gtk.Label(label=fnum(v / unit, cell_dec), css_classes=["pnl-cell", cls], hexpand=True)
                cell.set_tooltip_text(fmoney(m.values[i][j], sign=True))
                self.m_grid.attach(cell, j + 1, i + 1, 1, 1)

    def on_export_matrix(self, *_):
        m = self.matrix
        if m is None:
            return
        dlg = Gtk.FileDialog(title=t("matrix.save_title"), initial_name="pargar-matrix.csv")

        def done(d, res):
            try:
                f = d.save_finish(res)
            except Exception:
                return
            import csv
            with open(f.get_path(), "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(["price"] + [f"days_left_{d:g}" for d in m.days_left]
                           + [f"currency={CTX.display}"])
                for p, row in zip(m.prices, m.values):
                    w.writerow([round(p, 2)] + [round(to_display(v), 2) for v in row])
        dlg.save(self.window, None, done)
