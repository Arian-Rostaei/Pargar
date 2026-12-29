"""استراتژی‌ساز چندپایه با نمودار سود و زیان، «اگر چه می‌شد»، یونانی‌های موقعیت و ذخیره."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk  # noqa: E402

import datetime as dt  # noqa: E402

from ..core import strategy  # noqa: E402
from ..core.journal import Trade  # noqa: E402
from ..core.strategy import Leg  # noqa: E402
from ..i18n import t  # noqa: E402
from .chart import PayoffChart  # noqa: E402
from .common import (CTX, action_row, bidi, ccy_name, choice_row, fdate, fmoney, fnum, fpct, fprice,  # noqa: E402
                     fqty, gtk_debouncer, money_units, num_row, num_text, out_row, rate_row_for_display, read, switch_row, text_row, to_display,
                     variant)
from .pages import EXCHANGE_KEYS, defaults, exchange_names, inputs_desc, style_info  # noqa: E402

LEG_KIND_KEYS = ["call", "put", "stock"]


def leg_kinds(v: str) -> list[str]:
    return [t("kind.call_long"), t("kind.put_long"), t("kind.underlying_" + v)]


def leg_label(leg: Leg, v: str) -> str:
    names = {"call": t("kind.call"), "put": t("kind.put"), "stock": t("kind.underlying_" + v)}
    return t("leg.label", side=t("side." + leg.side), kind=names[leg.kind])


def leg_to_dict(l: Leg) -> dict:
    return dict(kind=l.kind, side=l.side, strike=l.strike, price=l.price, qty=l.qty, size=l.size,
                days=l.days, vol=l.vol)


def leg_from_dict(d: dict) -> Leg:
    return Leg(d["kind"], d["side"], float(d.get("strike", 0)), float(d.get("price", 0)),
               float(d.get("qty", 1)), float(d.get("size", 1)),
               None if d.get("days") is None else float(d["days"]),
               None if d.get("vol") is None else float(d["vol"]))


def _scale(lo, hi, step, val, digits_=0):
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
    sc.set_value(val)
    sc.set_digits(digits_)
    sc.set_draw_value(False)
    sc.set_hexpand(False)
    sc.set_valign(Gtk.Align.CENTER)
    sc.set_size_request(200, -1)
    return sc


class StrategyPage(Gtk.Box):
    def __init__(self, app_state, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app_state = app_state
        self.window = window
        self.legs: list[Leg] = []
        self.key = app_state.market_key
        self.v = variant()
        mk0 = app_state.market()
        self.american = mk0.american
        dfl = defaults(app_state)
        self.last_summary = None
        page = Adw.PreferencesPage()
        self.append(page)
        page.set_vexpand(True)
        u = self.recalc

        g = Adw.PreferencesGroup(title=t("strategy.market"), description=inputs_desc() + t("sep") + style_info(mk0))
        self.spot = num_row(t("field.spot_" + self.v), dfl["spot"], u)
        self.days = num_row(t("field.days"), "30", u)
        self.vol = num_row(t("field.vol"), dfl["vol"], u)
        self.rate = num_row(t("field.rate_short"), f"{app_state.rate_pct():g}", u)
        self.q = num_row(t("field.div_yield"), "0", u)
        self.market = choice_row(t("field.exchange"), exchange_names(), u)
        self.fund = switch_row(t("field.fund"), t("strategy.fund_sub"), u)
        for w in (self.spot, self.days, self.vol, self.rate, self.q, self.market, self.fund):
            g.add(w)
        self.q.set_visible(self.key not in ("tse", "crypto"))
        self.market.set_visible(self.key == "tse")
        self.fund.set_visible(self.key == "tse")
        # نرخ روز ارز وقتی نتیجه‌ها به واحد دیگری نشان داده می‌شوند
        self.fx = rate_row_for_display(app_state, u)
        if self.fx is not None:
            g.add(self.fx)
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
        # منوی ذخیره، باز کردن و ارسال به دفتر
        acts = Gio.SimpleActionGroup()
        for name, fn in (("save", self.save_dialog), ("open", self.open_dialog), ("send", self.send_dialog)):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda *_a, fn=fn: fn())
            acts.add_action(a)
        self.insert_action_group("strat", acts)
        menu = Gio.Menu()
        menu.append(t("strat.save"), "strat.save")
        menu.append(t("strat.open"), "strat.open")
        menu.append(t("strat.to_journal"), "strat.send")
        more = Gtk.MenuButton(icon_name="view-more-symbolic", tooltip_text=t("strat.more"), menu_model=menu)
        more.add_css_class("flat")
        for w in (self.preset, add, clear, more):
            bar.append(w)
        lg.set_header_suffix(bar)
        self.leg_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.leg_list.add_css_class("boxed-list")
        lg.add(self.leg_list)
        page.add(lg)

        self.chart_group = Adw.PreferencesGroup(title=t("strategy.chart"))
        self.chart = PayoffChart()
        frame = Gtk.Frame()
        frame.set_child(self.chart)
        self.chart_group.add(frame)
        page.add(self.chart_group)

        # اگر چه می‌شد
        wg = Adw.PreferencesGroup(title=t("whatif.title"), description=t("whatif.desc"))
        reset = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text=t("common.reset"))
        reset.add_css_class("flat")
        reset.connect("clicked", lambda *_: self.reset_whatif())
        wg.set_header_suffix(reset)
        self.w_days = _scale(0, 30, 1, 0)
        self.w_iv = _scale(-30, 30, 1, 0)
        self.w_spot = _scale(-30, 30, 1, 0)
        self.w_rows = []
        # کشیدن لغزنده ده‌ها رویداد می‌سازد؛ محاسبه کمی پس از آخرین حرکت
        self._slide = gtk_debouncer(self.recalc, 90)
        for title, sc in (("whatif.days", self.w_days), ("whatif.iv", self.w_iv), ("whatif.spot", self.w_spot)):
            row = action_row(t(title))
            lbl = Gtk.Label(label="0", width_chars=6, xalign=0.5)
            lbl.add_css_class("numeric")
            row.add_suffix(sc)
            row.add_suffix(lbl)
            sc.connect("value-changed", lambda *_: self._slide.trigger())
            sc.label = lbl
            self.w_rows.append(row)
            wg.add(row)
        self.o_whatif = out_row(t("whatif.pnl"), long=True)
        wg.add(self.o_whatif)
        page.add(wg)

        # ماتریس سود و زیان
        mg = Adw.PreferencesGroup(title=t("matrix.title"), description=t("matrix.desc_" + self.v))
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
        self.o_be = out_row(t("summary.be"), long=True)
        self.o_rr = out_row(t("summary.rr"))
        self.o_pop = out_row(t("summary.pop"))
        self.o_ev = out_row(t("summary.ev"))
        self.o_move = out_row(t("summary.move"), long=True)
        for w in (self.o_net, self.o_fees, self.o_maxp, self.o_maxl, self.o_be, self.o_rr,
                  self.o_pop, self.o_ev, self.o_move):
            sg.add(w)
        page.add(sg)

        # یونانی‌های موقعیت
        gg = Adw.PreferencesGroup(title=t("pg.title"), description=t("pg.desc", ccy=ccy_name(CTX.display)))
        self.o_delta = out_row(t("summary.delta_" + self.v))
        self.o_delta_m = out_row(t("pg.delta_money"))
        self.o_delta_1 = out_row(t("pg.delta_1pct"))
        self.o_gamma_1 = out_row(t("pg.gamma_1pct"))
        self.o_theta = out_row(t("pg.theta"))
        self.o_vega = out_row(t("pg.vega"))
        for w in (self.o_delta, self.o_delta_m, self.o_delta_1, self.o_gamma_1, self.o_theta, self.o_vega):
            gg.add(w)
        self.g_grid = Gtk.Grid(column_spacing=4, row_spacing=4)
        self.g_grid.set_margin_top(10)
        self.g_grid.set_margin_bottom(6)
        gsc = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER)
        gsc.set_child(self.g_grid)
        gsc.set_propagate_natural_height(True)
        gg.add(gsc)
        page.add(gg)
        self.out_rows = (self.o_net, self.o_fees, self.o_maxp, self.o_maxl, self.o_be, self.o_rr, self.o_pop,
                         self.o_ev, self.o_move, self.o_delta, self.o_delta_m, self.o_delta_1, self.o_gamma_1,
                         self.o_theta, self.o_vega, self.o_whatif)
        self.rebuild_list()
        self.recalc()

    # --- ورودی‌ها
    def params(self):
        spot = read(self.spot, minimum=1e-9)
        days = read(self.days, minimum=0)
        vol = read(self.vol, minimum=0) / 100
        r = read(self.rate, minimum=-100) / 100
        q = read(self.q, default=0.0) / 100 if self.q.get_visible() else 0.0
        mk = self.app_state.market(exchange=EXCHANGE_KEYS[self.market.get_selected()],
                                   fund=self.fund.switch.get_active(), q=q, spot=spot)
        return spot, days, vol, r, mk

    def reset_whatif(self):
        for sc in (self.w_days, self.w_iv, self.w_spot):
            sc.set_value(0)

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
                sub = t("leg.stock_sub_" + self.v, units=fqty(leg.units), price=fprice(leg.price))
            else:
                sub = t("leg.option_sub", strike=fprice(leg.strike), price=fprice(leg.price),
                        qty=fqty(leg.qty), size=fqty(leg.size))
                extra = []
                if leg.days is not None:
                    extra.append(t("leg.extra_days", days=fnum(leg.days)))
                if leg.vol is not None:
                    extra.append(t("leg.extra_vol", vol=fpct(leg.vol * 100, 0)))
                if extra:
                    sub += t("sep") + t("list_sep").join(extra)
            row = action_row(leg_label(leg, self.v), sub, activatable=True)
            row.connect("activated", lambda _r, i=i: self.edit_leg(i))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=t("common.delete"))
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, i=i: self.set_legs(self.legs[:i] + self.legs[i + 1:]))
            row.add_suffix(rm)
            self.leg_list.append(row)

    def edit_leg(self, idx):
        dfl = defaults(self.app_state)
        mk_size = self.app_state.market().default_size
        leg = self.legs[idx] if idx is not None else Leg("call", "long", float(dfl["strike"]),
                                                         float(dfl["price"]), 1, mk_size)
        dlg = Adw.AlertDialog(heading=t("leg.edit") if idx is not None else t("leg.new"), body=t("leg.blank_note"))
        grp = Adw.PreferencesGroup()
        kind = choice_row(t("field.kind"), leg_kinds(self.v), selected=LEG_KIND_KEYS.index(leg.kind))
        side = choice_row(t("leg.direction"), [t("side.long"), t("side.short")],
                          selected=0 if leg.side == "long" else 1)
        strike = num_row(t("field.strike"), num_text(leg.strike))
        price = num_row(t("leg.price_" + self.v), num_text(leg.price))
        qty = num_row(t("field.qty"), num_text(leg.qty))
        size = num_row(t("field.size_" + self.v), num_text(leg.size))
        ldays = num_row(t("leg.days"), "" if leg.days is None else num_text(leg.days))
        lvol = num_row(t("leg.vol"), "" if leg.vol is None else num_text(round(leg.vol * 100, 4)))
        for w in (kind, side, strike, price, qty, size, ldays, lvol):
            grp.add(w)
        sc = Gtk.ScrolledWindow(propagate_natural_height=True, max_content_height=440,
                                hscrollbar_policy=Gtk.PolicyType.NEVER)
        sc.set_child(grp)
        dlg.set_extra_child(sc)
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
                d = read(ldays, minimum=0) if ldays.get_text().strip() else None
                vv = read(lvol, minimum=0) / 100 if lvol.get_text().strip() else None
                new = Leg(k, "long" if side.get_selected() == 0 else "short",
                          read(strike, minimum=0) if k != "stock" else 0.0,
                          read(price, minimum=0), q if frac else int(q),
                          read(size, minimum=1e-9), d if k != "stock" else None, vv if k != "stock" else None)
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

    # --- ذخیره، باز کردن، ارسال به دفتر
    def _snapshot(self) -> dict:
        return dict(legs=[leg_to_dict(l) for l in self.legs], spot=self.spot.get_text(),
                    days=self.days.get_text(), vol=self.vol.get_text(), rate=self.rate.get_text(),
                    q=self.q.get_text())

    def save_dialog(self):
        if not self.legs:
            self.window.toast(t("strat.err_empty"))
            return
        dlg = Adw.AlertDialog(heading=t("strat.save_title"), body=t("strat.save_body"))
        grp = Adw.PreferencesGroup()
        name = text_row(t("strat.name"), "")
        grp.add(name)
        dlg.set_extra_child(grp)
        dlg.add_response("cancel", t("common.cancel"))
        dlg.add_response("ok", t("common.save"))
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(_d, resp):
            if resp != "ok":
                return
            try:
                self.app_state.journal.save_strategy(name.get_text(), self.key, self.app_state.product,
                                                     self._snapshot())
            except ValueError:
                self.window.toast(t("strat.err_name"))
                return
            self.window.toast(t("strat.saved"))

        dlg.connect("response", done)
        dlg.present(self.window)
        self._dialog = dlg

    def apply_snapshot(self, data: dict):
        for row, k in ((self.spot, "spot"), (self.days, "days"), (self.vol, "vol"), (self.rate, "rate"),
                       (self.q, "q")):
            if data.get(k):
                row.set_text(data[k])
        self.set_legs([leg_from_dict(d) for d in data.get("legs", [])])

    def open_dialog(self):
        j = self.app_state.journal
        rows = j.strategies(self.key, self.app_state.product)
        dlg = Adw.AlertDialog(heading=t("strat.list_title"))
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        if not rows:
            lb.append(action_row(t("strat.none")))
        for r in rows:
            data = j.load_strategy(r["id"]) or {}
            try:
                date = fdate(dt.date.fromisoformat(r["created"][:10]))
            except ValueError:
                date = ""
            row = action_row(bidi(r["name"]), t("strat.list_sub", legs=fnum(len(data.get("legs", []))), date=date),
                             activatable=True)

            def load(_r, sid=r["id"]):
                d = j.load_strategy(sid)
                if d:
                    self.apply_snapshot(d)
                    self.window.toast(t("strat.loaded"))
                dlg.close()

            def delete(_b, sid=r["id"], row=row):
                j.delete_strategy(sid)
                lb.remove(row)
                self.window.toast(t("strat.deleted"))

            row.connect("activated", load)
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=t("common.delete"))
            rm.add_css_class("flat")
            rm.connect("clicked", delete)
            row.add_suffix(rm)
            lb.append(row)
        sc = Gtk.ScrolledWindow(propagate_natural_height=True, max_content_height=380,
                                hscrollbar_policy=Gtk.PolicyType.NEVER)
        sc.set_child(lb)
        dlg.set_extra_child(sc)
        dlg.add_response("close", t("common.close"))
        dlg.present(self.window)
        self._dialog = dlg

    def send_dialog(self):
        opts = [l for l in self.legs if l.kind != "stock"]
        if not opts:
            self.window.toast(t("strat.err_empty"))
            return
        dlg = Adw.AlertDialog(heading=t("strat.send_title"), body=t("strat.send_body"))
        grp = Adw.PreferencesGroup()
        prefix = text_row(t("strat.symbol_prefix"), "")
        grp.add(prefix)
        dlg.set_extra_child(grp)
        dlg.add_response("cancel", t("common.cancel"))
        dlg.add_response("ok", t("journal.ok"))
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(_d, resp):
            if resp != "ok":
                return
            n = self.send_to_journal(prefix.get_text().strip())
            self.window.toast(t("strat.sent", n=fnum(n)))

        dlg.connect("response", done)
        dlg.present(self.window)
        self._dialog = dlg

    def send_to_journal(self, prefix: str) -> int:
        """هر پایهٔ اختیار را یک معامله در دفتر ثبت می‌کند و تعداد را برمی‌گرداند."""
        try:
            spot, days, _vol, _r, mk = self.params()
        except ValueError:
            return 0
        today = dt.date.today()
        n = 0
        for l in self.legs:
            if l.kind == "stock":
                continue
            d = days if l.days is None else l.days
            sym = f"{prefix} {'C' if l.kind == 'call' else 'P'}{fprice(l.strike)}".strip()
            if not prefix:
                sym = sym.replace(" ", "")
            self.app_state.journal.add(Trade(
                date=today, symbol=sym, kind=l.kind, side="buy" if l.side == "long" else "sell",
                qty=l.qty, price=l.price, size=l.size, strike=l.strike,
                expiry=today + dt.timedelta(days=round(d)), market=self.key,
                exchange=mk.exchange if self.key == "tse" else "tse",
                spot=spot if self.key == "crypto" else 0.0, product=self.app_state.product))
            n += 1
        return n

    # --- محاسبه
    def whatif(self):
        return self.w_days.get_value(), self.w_iv.get_value() / 100, self.w_spot.get_value() / 100

    def recalc(self):
        if not hasattr(self, "out_rows"):
            return
        if not self.legs:
            self.chart.set_data([], [], None)
            for r in self.out_rows:
                r.value.set_label("—")
            self.fill_matrix(None)
            self.fill_greeks(None, 0)
            self.chart_group.set_description(t("strategy.chart_desc", model=self._model()))
            self.last_summary = None
            return
        try:
            spot, days, vol, r, mk = self.params()
        except ValueError:
            return
        t0 = strategy.first_expiry(self.legs, days)
        # بازهٔ اسلایدر روز تا نزدیک‌ترین سررسید
        hi = max(int(t0), 0)
        if self.w_days.get_adjustment().get_upper() != max(hi, 1):
            self.w_days.set_range(0, max(hi, 1))
        fwd, ivs, sm = self.whatif()
        fwd = min(fwd, t0)
        self.w_days.label.set_label(fnum(fwd))
        self.w_iv.label.set_label(("+" if ivs > 0 else "") + fnum(ivs * 100))
        self.w_spot.label.set_label(fpct(sm * 100, 0))
        s_eff = spot * (1 + sm)
        multi = strategy.multi_expiry(self.legs, days)
        self.chart_group.set_description(
            t("strategy.chart_desc_multi", days=fnum(t0), model=self._model()) if multi
            else t("strategy.chart_desc", model=self._model()))
        lo, hi_p = strategy.price_range(self.legs, spot)
        conv = to_display
        exp = [(x, conv(y)) for x, y in strategy.curve(self.legs, lo, hi_p, n=241 if not multi else 161,
                                                      days=days, r=r, vol=vol, market=mk)]
        today = ([(x, conv(y)) for x, y in
                  strategy.curve(self.legs, lo, hi_p, n=121 if (mk.american or multi) else 241, today=True,
                                 days=days, r=r, vol=vol, market=mk, elapsed=fwd, vol_shift=ivs)]
                 if t0 - fwd > 0 else [])
        s = strategy.summarize(self.legs, spot, days, r, vol, mk, elapsed=fwd, vol_shift=ivs)
        st = strategy.stats(self.legs, s_eff, days, r, vol, mk, summary=s, elapsed=fwd, vol_shift=ivs)
        self.last_summary = s
        self.chart.set_data(exp, today, s_eff, st.range_1sd if t0 - fwd > 0 else None)
        self.o_net.value.set_label(fmoney(s.net_premium, sign=True, pos=t("summary.received"),
                                          neg=t("summary.paid")))
        self.o_fees.value.set_label(fmoney(s.total_fees_open))
        self.o_maxp.value.set_label(fmoney(s.max_profit))
        self.o_maxl.value.set_label(fmoney(s.max_loss))
        self.o_be.value.set_label(t("list_sep").join(fprice(b) for b in s.breakevens) or t("summary.none"))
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
        # یونانی‌ها و سود و زیان در حالت «اگر چه می‌شد»
        mk_fast = mk.with_(steps=min(mk.steps, 60)) if mk.american else mk
        g = strategy.position_greeks(self.legs, s_eff, days, r, vol, mk_fast, fwd, ivs)
        wpnl = strategy.value_at(self.legs, s_eff, fwd, days, r, vol, mk_fast, vol_shift=ivs)
        self.o_whatif.value.set_label(fmoney(wpnl, sign=True))
        self.o_whatif.set_subtitle(t("whatif.state", days=fnum(fwd), iv=fpct((vol + ivs) * 100, 0),
                                     spot=fprice(s_eff)))
        self.o_delta.value.set_label(fnum(g["delta"], 2 if self.key == "crypto" else 1))
        self.o_delta_m.value.set_label(fmoney(g["delta"] * s_eff))
        self.o_delta_1.value.set_label(fmoney(g["delta"] * s_eff * 0.01))
        self.o_gamma_1.value.set_label(fmoney(g["gamma"] * s_eff * s_eff * 0.01))
        self.o_theta.value.set_label(fmoney(g["theta_day"]))
        self.o_vega.value.set_label(fmoney(g["vega_pct"]))
        self.fill_greeks(strategy.greeks_table(self.legs, s_eff, days, r, vol, mk, elapsed=fwd, vol_shift=ivs),
                         s_eff)
        step = (2.0, 5.0, 10.0)[self.m_step.get_selected()]
        self.fill_matrix(strategy.pnl_matrix(self.legs, s_eff, days, r, vol, mk, step_pct=step, vol_shift=ivs))

    def _model(self) -> str:
        return t("model.american" if self.american else "model.european")

    # --- جدول یونانی‌ها در برابر قیمت
    def _cell(self, grid, col, row, text, classes, xalign=0.5, hexpand=False, tooltip=None, justify=None):
        """برچسب یک خانهٔ جدول را به‌روز می‌کند؛ برچسب‌ها یک بار ساخته و بعد فقط عوض می‌شوند
        (ساختن دوبارهٔ ده‌ها ویجت با هر محاسبه رابط را کند می‌کرد)."""
        cache = grid.cells
        lbl = cache.get((col, row))
        if lbl is None:
            lbl = Gtk.Label(xalign=xalign, hexpand=hexpand)
            if justify is not None:
                lbl.set_justify(justify)
            grid.attach(lbl, col, row, 1, 1)
            cache[(col, row)] = lbl
        if lbl.get_label() != text:
            lbl.set_label(text)
        if lbl.get_css_classes() != classes:
            lbl.set_css_classes(classes)
        if lbl.get_tooltip_text() != tooltip:
            lbl.set_tooltip_text(tooltip)
        lbl.set_visible(True)
        grid.used.add((col, row))

    @staticmethod
    def _grid_begin(grid):
        if not hasattr(grid, "cells"):
            grid.cells = {}
        grid.used = set()

    @staticmethod
    def _grid_end(grid):
        for key, lbl in grid.cells.items():
            if key not in grid.used:
                lbl.set_visible(False)

    # --- جدول یونانی‌ها در برابر قیمت
    def fill_greeks(self, rows, spot):
        g = self.g_grid
        self._grid_begin(g)
        if rows:
            heads = ("pg.col_price", "pg.col_delta", "pg.col_gamma", "pg.col_theta", "pg.col_vega")
            for j, h in enumerate(heads):
                self._cell(g, j, 0, t(h), ["pnl-head"], xalign=0 if j == 0 else 0.5, hexpand=j > 0)
            for i, row in enumerate(rows):
                is_spot = abs(row.price - spot) < 1e-9 * max(spot, 1)
                pct = (row.price / spot - 1) * 100 if spot else 0
                ptxt = fprice(row.price) + ("" if is_spot else "\n" + t(
                    "matrix.above" if pct > 0 else "matrix.below", pct=fpct(abs(pct), 0)))
                self._cell(g, 0, i + 1, ptxt, ["pnl-head"] + (["pnl-spot"] if is_spot else []), xalign=0)
                vals = (fnum(row.delta, 2 if self.key == "crypto" else 1),
                        fmoney(row.gamma * row.price * row.price * 0.01),
                        fmoney(row.theta_day), fmoney(row.vega_pct))
                for j, txt in enumerate(vals):
                    self._cell(g, j + 1, i + 1, txt, ["pnl-cell", "pnl-z"], hexpand=True)
        self._grid_end(g)

    # --- ماتریس
    def fill_matrix(self, m):
        self.matrix = m
        g = self.m_grid
        self._grid_begin(g)
        if m is None:
            self._cell(g, 0, 0, t("chart.empty"), ["dim-label"], xalign=0)
            self._grid_end(g)
            return
        today = dt.date.today()
        vals = [[to_display(v) for v in row] for row in m.values]
        peak = max((abs(v) for row in vals for v in row), default=1) or 1
        unit, uname = money_units(peak)
        cell_dec = 2 if (unit == 1 and peak < 100 and CTX.display not in ("IRR", "JPY")) else 0
        self._cell(g, 0, 0, t("matrix.head", unit=uname), ["pnl-head"], xalign=0)
        for j, d in enumerate(m.days_left):
            if d <= 0:
                txt = t("matrix.expiry")
            elif j == 0:
                txt = t("matrix.today", days=fnum(d))
            else:
                txt = t("matrix.days_left", days=fnum(d))
            date = fdate(today + dt.timedelta(days=round(m.days_left[0] - d)))
            self._cell(g, j + 1, 0, f"{txt}\n{date}", ["pnl-head"], justify=Gtk.Justification.CENTER)
        spot_i = len(m.prices) // 2
        for i, (p, row) in enumerate(zip(m.prices, vals)):
            pct = (p / m.prices[spot_i] - 1) * 100
            ptxt = fprice(p) + ("" if i == spot_i else "\n" + t(
                "matrix.above" if pct > 0 else "matrix.below", pct=fpct(abs(pct), 0)))
            self._cell(g, 0, i + 1, ptxt, ["pnl-head"] + (["pnl-spot"] if i == spot_i else []), xalign=0)
            for j, v in enumerate(row):
                f = abs(v) / peak
                lvl = 0 if f < 0.02 else 1 if f < 0.34 else 2 if f < 0.67 else 3
                cls = "pnl-z" if lvl == 0 else ("pnl-p" if v > 0 else "pnl-n") + str(lvl)
                self._cell(g, j + 1, i + 1, fnum(v / unit, cell_dec), ["pnl-cell", cls], hexpand=True,
                           tooltip=fmoney(m.values[i][j], sign=True))
        self._grid_end(g)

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
