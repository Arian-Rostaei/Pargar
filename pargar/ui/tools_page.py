"""صفحهٔ ابزارها: رتبه و صدک نوسان ضمنی، نوسان تاریخی، اندازهٔ موقعیت، احتمال لمس،
برابری کال و پوت، اعمال زودهنگام و رول. همه آفلاین و با ورودی دستی."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from ..core import tools  # noqa: E402
from ..i18n import t  # noqa: E402
from .common import (CTX, action_row, bidi, ccy_name, choice_row, fmoney, fnum, fpct, fprice,  # noqa: E402
                     gtk_debouncer, num_row, num_text, out_row, parse_date, read, text_row, today_str, variant)
from .pages import KIND_KEYS, defaults, kinds  # noqa: E402

TOOL_KEYS = ("ivr", "hv", "size", "prob", "parity", "early", "roll")


class ToolsPage(Adw.PreferencesPage):
    def __init__(self, app_state, window):
        super().__init__(title=t("page.tools"), icon_name="applications-utilities-symbolic")
        self.app_state = app_state
        self.window = window
        self.key = app_state.market_key
        self.mk = app_state.market()
        dfl = defaults(app_state)
        self.dfl = dfl
        v = variant()
        rate = f"{app_state.rate_pct():g}"

        top = Adw.PreferencesGroup(description=t("tools.offline") + t("sep") + t("common.inputs_in",
                                                                               ccy=ccy_name(CTX.native)))
        self.pick = choice_row(t("tools.pick"), [t("tools." + k) for k in TOOL_KEYS], self.on_pick)
        top.add(self.pick)
        self.add(top)
        self.groups = {}

        # ۱. رتبه و صدک نوسان ضمنی
        u = self.calc_ivr
        g = self._group("ivr", t("tools.ivr"))
        self.ivr_cur = num_row(t("ivr.current"), "30", u)
        self.ivr_high = num_row(t("ivr.high"), "45", u)
        self.ivr_low = num_row(t("ivr.low"), "18", u)
        self.o_ivr_rank = out_row(t("ivr.rank"))
        self.o_ivr_pctl = out_row(t("ivr.pctl"))
        self.o_ivr_hint = out_row(t("ivr.hint"), long=True)
        for w in (self.ivr_cur, self.ivr_high, self.ivr_low, self.o_ivr_rank, self.o_ivr_pctl, self.o_ivr_hint):
            g.add(w)
        lg = self._group("ivr", t("ivr.log"), t("ivr.log_desc"))
        self.ivr_sym = text_row(t("ivr.symbol"), "", u)
        self.ivr_date = text_row(t("ivr.date"), today_str())
        self.ivr_val = num_row(t("ivr.value"), "")
        add = Gtk.Button(label=t("ivr.add"), valign=Gtk.Align.CENTER)
        add.add_css_class("suggested-action")
        add.connect("clicked", lambda *_: self.add_iv())
        lg.set_header_suffix(add)
        self.o_ivr_count = action_row("—")
        for w in (self.ivr_sym, self.ivr_date, self.ivr_val, self.o_ivr_count):
            lg.add(w)

        # ۲. نوسان تاریخی
        g = self._group("hv", t("tools.hv"))
        self.hv_text = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        self.hv_text.set_left_margin(10)
        self.hv_text.set_right_margin(10)
        self.hv_text.set_top_margin(8)
        self.hv_text.set_bottom_margin(8)
        self._hv_later = gtk_debouncer(self.calc_hv)
        self.hv_text.get_buffer().connect("changed", lambda *_: self._hv_later.trigger())
        sc = Gtk.ScrolledWindow(min_content_height=110, hscrollbar_policy=Gtk.PolicyType.NEVER)
        sc.set_child(self.hv_text)
        frame = Gtk.Frame()
        frame.set_child(sc)
        lbl = Gtk.Label(label=t("hv.prices"), xalign=0, css_classes=["dim-label"])
        lbl.set_margin_bottom(6)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(lbl)
        box.append(frame)
        g.add(box)
        self.hv_basis = choice_row(t("hv.basis"), [t("hv.b252"), t("hv.b365")], self.calc_hv,
                                   selected=1 if self.key == "crypto" else 0)
        self.o_hv = out_row(t("hv.result"))
        self.o_hv_n = out_row(t("hv.count"))
        use = Gtk.Button(label=t("hv.use"), valign=Gtk.Align.CENTER)
        use.connect("clicked", lambda *_: self.use_hv())
        g.set_header_suffix(use)
        self.hv_use = use
        for w in (self.hv_basis, self.o_hv, self.o_hv_n):
            g.add(w)

        # ۳. اندازهٔ موقعیت
        u = self.calc_size
        g = self._group("size", t("tools.size"), t("common.outputs_in", ccy=ccy_name(CTX.display)))
        self.sz_acc = num_row(t("size.account") + f" ({ccy_name(CTX.display)})",
                              "100000" if CTX.display not in ("IRR", "JPY", "INR") else "10000000000", u)
        self.sz_risk = num_row(t("size.risk"), "2", u)
        self.o_sz_strat = out_row(t("size.strategy"), long=True)
        self.o_sz_strat.set_subtitle(t("size.strategy_sub"))
        self.o_sz_budget = out_row(t("size.budget"))
        self.o_sz_per = out_row(t("size.per_set"))
        self.o_sz_sets = out_row(t("size.sets"), long=True)
        self.o_sz_used = out_row(t("size.used"))
        for w in (self.sz_acc, self.sz_risk, self.o_sz_strat, self.o_sz_budget, self.o_sz_per, self.o_sz_sets,
                  self.o_sz_used):
            g.add(w)

        # ۴. احتمال لمس و بازه
        u = self.calc_prob
        g = self._group("prob", t("tools.prob"), t("prob.desc"))
        spot = float(dfl["spot"])
        self.pr_spot = num_row(t("field.spot_" + v), dfl["spot"], u)
        self.pr_target = num_row(t("prob.target"), num_text(round(spot * 1.1, 2)), u)
        self.pr_lo = num_row(t("prob.lo"), num_text(round(spot * 0.95, 2)), u)
        self.pr_hi = num_row(t("prob.hi"), num_text(round(spot * 1.05, 2)), u)
        self.pr_days = num_row(t("field.days"), "30", u)
        self.pr_vol = num_row(t("field.vol"), dfl["vol"], u)
        self.pr_rate = num_row(t("field.rate_short"), rate, u)
        self.o_pr_beyond = out_row(t("prob.beyond"))
        self.o_pr_touch = out_row(t("prob.touch"))
        self.o_pr_between = out_row(t("prob.between"))
        for w in (self.pr_spot, self.pr_target, self.pr_lo, self.pr_hi, self.pr_days, self.pr_vol, self.pr_rate,
                  self.o_pr_beyond, self.o_pr_touch, self.o_pr_between):
            g.add(w)

        # ۵. برابری کال و پوت
        u = self.calc_parity
        g = self._group("parity", t("tools.parity"),
                        t("par.american") if self.mk.american else t("par.european"))
        p0 = float(dfl["price"])
        self.pa_call = num_row(t("par.call"), num_text(p0), u)
        self.pa_put = num_row(t("par.put"), num_text(round(p0 * 0.85, 2)), u)
        self.pa_spot = num_row(t("field.spot_" + v), dfl["spot"], u)
        self.pa_strike = num_row(t("field.strike"), dfl["strike"], u)
        self.pa_days = num_row(t("field.days"), "30", u)
        self.pa_rate = num_row(t("field.rate_short"), rate, u)
        self.pa_q = num_row(t("field.div_yield"), "0", u)
        self.o_pa_lhs = out_row(t("par.lhs"))
        self.o_pa_rhs = out_row(t("par.rhs"))
        self.o_pa_gap = out_row(t("par.gap"), long=True)
        self.o_pa_sc = out_row(t("par.synth_call"))
        self.o_pa_sp = out_row(t("par.synth_put"))
        self.o_pa_fwd = out_row(t("par.fwd"))
        for w in (self.pa_call, self.pa_put, self.pa_spot, self.pa_strike, self.pa_days, self.pa_rate, self.pa_q,
                  self.o_pa_lhs, self.o_pa_rhs, self.o_pa_gap, self.o_pa_sc, self.o_pa_sp, self.o_pa_fwd):
            g.add(w)

        # ۶. اعمال زودهنگام
        u = self.calc_early
        g = self._group("early", t("tools.early"), t("early.desc") if self.mk.american else t("early.na"))
        self.ea_spot = num_row(t("field.spot_" + v), num_text(round(spot * 1.2, 2)), u)
        self.ea_strike = num_row(t("field.strike"), dfl["strike"], u)
        self.ea_days = num_row(t("field.days"), "30", u)
        self.ea_ex = num_row(t("early.ex_days"), "5", u)
        self.ea_div = num_row(t("early.dividend"), num_text(round(spot * 0.02, 2)), u)
        self.ea_vol = num_row(t("field.vol"), dfl["vol"], u)
        self.ea_rate = num_row(t("field.rate_short"), rate, u)
        self.o_ea_ex = out_row(t("early.ex_value"))
        self.o_ea_hold = out_row(t("early.hold"))
        self.o_ea_tv = out_row(t("early.tv"))
        self.o_ea_verdict = out_row(t("early.verdict"), long=True)
        self.early_rows = (self.ea_spot, self.ea_strike, self.ea_days, self.ea_ex, self.ea_div, self.ea_vol,
                           self.ea_rate, self.o_ea_ex, self.o_ea_hold, self.o_ea_tv, self.o_ea_verdict)
        for w in self.early_rows:
            g.add(w)
            w.set_visible(self.mk.american)

        # ۷. رول
        u = self.calc_roll
        g = self._group("roll", t("tools.roll") + t("sep") + t("roll.current"),
                        t("common.outputs_in", ccy=ccy_name(CTX.display)))
        self.ro_kind = choice_row(t("field.kind"), kinds(), u)
        self.ro_side = choice_row(t("leg.direction"), [t("side.long"), t("side.short")], u, selected=1)
        self.ro_qty = num_row(t("field.qty"), "1", u)
        self.ro_size = num_row(t("field.size_" + v), num_text(self.mk.default_size), u)
        self.ro_orig = num_row(t("roll.original"), num_text(p0), u)
        self.ro_close = num_row(t("roll.close_price"), num_text(round(p0 * 1.3, 2)), u)
        for w in (self.ro_kind, self.ro_side, self.ro_qty, self.ro_size, self.ro_orig, self.ro_close):
            g.add(w)
        g2 = self._group("roll", t("roll.new"))
        self.ro_spot = num_row(t("field.spot_" + v), dfl["spot"], u)
        self.ro_strike = num_row(t("roll.new_strike"), num_text(round(float(dfl["strike"]) * 1.05, 2)), u)
        self.ro_days = num_row(t("roll.new_days"), "60", u)
        self.ro_vol = num_row(t("field.vol"), dfl["vol"], u)
        self.ro_rate = num_row(t("field.rate_short"), rate, u)
        self.ro_price = num_row(t("roll.new_price") + " (" + t("common.default_blank") + ")", "", u)
        self.o_ro_model = out_row(t("roll.fill_model"))
        self.o_ro_close = out_row(t("roll.close_cash"))
        self.o_ro_open = out_row(t("roll.open_cash"))
        self.o_ro_fees = out_row(t("roll.fees"))
        self.o_ro_net = out_row(t("roll.net"))
        self.o_ro_total = out_row(t("roll.total"))
        self.o_ro_be = out_row(t("roll.be"))
        for w in (self.ro_spot, self.ro_strike, self.ro_days, self.ro_vol, self.ro_rate, self.ro_price,
                  self.o_ro_model, self.o_ro_close, self.o_ro_open, self.o_ro_fees, self.o_ro_net,
                  self.o_ro_total, self.o_ro_be):
            g2.add(w)

        self.on_pick()
        for fn in (self.calc_ivr, self.calc_hv, self.calc_prob, self.calc_parity, self.calc_early, self.calc_roll):
            fn()

    def _group(self, key, title, desc=None) -> Adw.PreferencesGroup:
        g = Adw.PreferencesGroup(title=title)
        if desc:
            g.set_description(desc)
        self.add(g)
        self.groups.setdefault(key, []).append(g)
        return g

    def select(self, key: str):
        self.pick.set_selected(TOOL_KEYS.index(key))

    def on_pick(self):
        cur = TOOL_KEYS[self.pick.get_selected()]
        for k, gs in self.groups.items():
            for g in gs:
                g.set_visible(k == cur)
        if cur == "size":
            self.calc_size()

    def recalc(self):
        """با برگشتن به این صفحه، اندازهٔ موقعیت از استراتژی تازه خوانده شود."""
        if hasattr(self, "groups"):
            self.calc_size()
            self.calc_ivr()

    # --- ۱
    def calc_ivr(self):
        try:
            cur = read(self.ivr_cur, minimum=0)
            hi = read(self.ivr_high, minimum=0)
            lo = read(self.ivr_low, minimum=0)
        except ValueError:
            return
        rank = tools.iv_rank(cur, lo, hi)
        self.o_ivr_rank.value.set_label("—" if rank is None else fpct(rank, 0))
        sym = self.ivr_sym.get_text().strip()
        hist = [r["iv"] for r in self.app_state.journal.iv_history(sym)] if sym else []
        pctl = tools.iv_percentile(cur, hist)
        self.o_ivr_pctl.value.set_label("—" if pctl is None else fpct(pctl, 0))
        self.o_ivr_count.set_title(t("ivr.count", n=fnum(len(hist)), sym=bidi(sym)) if sym else t("ivr.need_symbol"))
        hint = tools.premium_hint(pctl if pctl is not None else rank)
        self.o_ivr_hint.value.set_label("—" if hint is None else t("ivr.hint_" + hint))

    def add_iv(self):
        try:
            sym = self.ivr_sym.get_text().strip()
            d = parse_date(self.ivr_date.get_text())
            iv = read(self.ivr_val, minimum=1e-9)
            self.app_state.journal.log_iv(sym, d, iv)
        except ValueError:
            self.window.toast(t("journal.err_input"))
            return
        self.ivr_val.set_text("")
        self.window.toast(t("ivr.added"))
        self.calc_ivr()

    # --- ۲
    def hv_value(self):
        buf = self.hv_text.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        prices = tools.parse_prices(text)
        basis = 365 if self.hv_basis.get_selected() == 1 else 252
        return prices, tools.hist_vol(prices, basis)

    def calc_hv(self):
        prices, hv = self.hv_value()
        self.o_hv_n.value.set_label(fnum(len(prices)))
        self.o_hv.value.set_label(t("hv.too_few") if hv is None else fpct(hv * 100, 1))
        self.hv_use.set_sensitive(hv is not None)

    def use_hv(self):
        _p, hv = self.hv_value()
        if hv is None:
            return
        txt = num_text(round(hv * 100, 2))
        for name in ("calc", "strategy"):
            page = self.window.stack.get_child_by_name(name)
            if page is not None and hasattr(page, "vol"):
                page.vol.set_text(txt)
        for row in (self.pr_vol, self.ea_vol, self.ro_vol):
            row.set_text(txt)
        self.window.toast(t("hv.used"))

    # --- ۳
    def calc_size(self):
        sp = self.window.stack.get_child_by_name("strategy") if hasattr(self.window, "stack") else None
        s = getattr(sp, "last_summary", None) if sp is not None else None
        for r in (self.o_sz_budget, self.o_sz_per, self.o_sz_sets, self.o_sz_used):
            r.value.set_label("—")
        try:
            acc = read(self.sz_acc, minimum=1e-9)
            risk = read(self.sz_risk, minimum=1e-9)
        except ValueError:
            return
        if s is None:
            self.o_sz_strat.value.set_label(t("size.no_strategy"))
            return
        legs = getattr(sp, "legs", [])
        self.o_sz_strat.value.set_label(t("size.legs", n=fnum(len(legs))))
        if s.max_loss is None:
            self.o_sz_strat.value.set_label(t("size.unlimited"))
            return
        # حساب به واحد نمایش است؛ زیان استراتژی به واحد بومی و تبدیل می‌شود
        from .common import to_display
        loss = to_display(s.max_loss)
        res = tools.position_size(acc, risk, loss)
        if res is None:
            return
        self.o_sz_budget.value.set_label(self._disp(res.budget))
        self.o_sz_per.value.set_label(self._disp(res.per_set))
        self.o_sz_sets.value.set_label(t("size.contracts", n=fnum(res.sets)))
        self.o_sz_used.value.set_label(f"{self._disp(res.used)} ({fpct(res.used_pct, 2)})")

    @staticmethod
    def _disp(x: float) -> str:
        """مبلغی که از پیش به واحد نمایش است."""
        from .common import _fmt_ccy
        return _fmt_ccy(x, CTX.display)

    # --- ۴
    def calc_prob(self):
        try:
            s = read(self.pr_spot, minimum=1e-9)
            tgt = read(self.pr_target, minimum=1e-9)
            lo = read(self.pr_lo, minimum=1e-9)
            hi = read(self.pr_hi, minimum=1e-9)
            d = read(self.pr_days, minimum=0)
            vol = read(self.pr_vol, minimum=0) / 100
            r = read(self.pr_rate, minimum=-100) / 100
        except ValueError:
            return
        self.o_pr_beyond.value.set_label(fpct(tools.prob_beyond(s, tgt, d, vol, r) * 100, 1))
        self.o_pr_touch.value.set_label(fpct(tools.prob_touch(s, tgt, d, vol, r) * 100, 1))
        self.o_pr_between.value.set_label(fpct(tools.prob_between(s, lo, hi, d, vol, r) * 100, 1))

    # --- ۵
    def calc_parity(self):
        try:
            c = read(self.pa_call, minimum=0)
            p = read(self.pa_put, minimum=0)
            s = read(self.pa_spot, minimum=1e-9)
            k = read(self.pa_strike, minimum=1e-9)
            d = read(self.pa_days, minimum=0)
            r = read(self.pa_rate, minimum=-100) / 100
            q = read(self.pa_q, default=0.0) / 100
        except ValueError:
            return
        res = tools.parity(c, p, s, k, d, r, q)
        self.o_pa_lhs.value.set_label(fprice(res.lhs))
        self.o_pa_rhs.value.set_label(fprice(res.rhs))
        word = t("par.call_rich") if res.gap > 0 else t("par.put_rich")
        units = self.mk.default_size
        self.o_pa_gap.value.set_label(f"{fprice(abs(res.gap))} ({word}{t('sep')}{fmoney(abs(res.gap) * units)})"
                                      if abs(res.gap) > 1e-9 else fprice(0))
        self.o_pa_sc.value.set_label(fprice(res.synth_call))
        self.o_pa_sp.value.set_label(fprice(res.synth_put))
        self.o_pa_fwd.value.set_label(fprice(res.implied_fwd))

    # --- ۶
    def calc_early(self):
        if not self.mk.american:
            return
        try:
            s = read(self.ea_spot, minimum=1e-9)
            k = read(self.ea_strike, minimum=1e-9)
            d = read(self.ea_days, minimum=0)
            ex = read(self.ea_ex, minimum=0)
            div = read(self.ea_div, minimum=0)
            vol = read(self.ea_vol, minimum=0) / 100
            r = read(self.ea_rate, minimum=-100) / 100
        except ValueError:
            return
        e = tools.early_exercise_call(s, k, d, min(ex, d), div, r, vol)
        self.o_ea_ex.value.set_label(fprice(e.exercise_value))
        self.o_ea_hold.value.set_label(fprice(e.hold_value))
        self.o_ea_tv.value.set_label(fprice(e.time_value_left))
        self.o_ea_verdict.value.set_label(t("early.yes") if e.exercise else t("early.no"))

    # --- ۷
    def calc_roll(self):
        try:
            kind = KIND_KEYS[self.ro_kind.get_selected()]
            side = "long" if self.ro_side.get_selected() == 0 else "short"
            frac = self.key == "crypto"
            qty = read(self.ro_qty, minimum=0.1 if frac else 1)
            size = read(self.ro_size, minimum=1e-9)
            orig = read(self.ro_orig, default=0.0, minimum=0)
            close = read(self.ro_close, minimum=0)
            s = read(self.ro_spot, minimum=1e-9)
            k = read(self.ro_strike, minimum=1e-9)
            d = read(self.ro_days, minimum=0)
            vol = read(self.ro_vol, minimum=0) / 100
            r = read(self.ro_rate, minimum=-100) / 100
            model = self.mk.with_(spot=s).price(kind, s, k, d, r, vol)
            newp = read(self.ro_price, minimum=0) if self.ro_price.get_text().strip() else model
        except ValueError:
            return
        mk = self.mk.with_(spot=s)
        close_side = "sell" if side == "long" else "buy"
        open_side = "buy" if side == "long" else "sell"
        fees = mk.option_fee(close, size, qty, close_side, s) + mk.option_fee(newp, size, qty, open_side, s)
        res = tools.roll(kind, side, qty, size, close, k, newp, orig, fees)
        self.o_ro_model.value.set_label(fprice(model))
        self.o_ro_close.value.set_label(fmoney(res.close_cash, sign=True, pos=t("summary.received"),
                                               neg=t("summary.paid")))
        self.o_ro_open.value.set_label(fmoney(res.open_cash, sign=True, pos=t("summary.received"),
                                              neg=t("summary.paid")))
        self.o_ro_fees.value.set_label(fmoney(res.fees))
        self.o_ro_net.value.set_label(fmoney(res.net, sign=True, pos=t("summary.received"), neg=t("summary.paid")))
        self.o_ro_total.value.set_label(fmoney(res.total_premium, sign=True, pos=t("summary.received"),
                                               neg=t("summary.paid"), convert=False))
        self.o_ro_be.value.set_label(fprice(res.breakeven))

