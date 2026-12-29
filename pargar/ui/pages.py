"""صفحه‌های ماشین‌حساب، وجه تضمین و کارمزد، با قواعد بازار و محصول انتخاب‌شده."""
from __future__ import annotations

import datetime as dt

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

from ..core import currency, fees, margin, strategy  # noqa: E402
from ..core import markets as MK  # noqa: E402
from ..core.pricing import intrinsic  # noqa: E402
from ..i18n import t  # noqa: E402
from .common import (CTX, RateRow, ccy_name, choice_row, fmoney, fnum, fpct, fprice, num_row,  # noqa: E402
                     num_text, out_row, parse_date, rate_row_for_display, read, switch_row, text_row,
                     to_display, variant)

KIND_KEYS = ["call", "put"]
EXCHANGE_KEYS = list(fees.MARKETS)


def kinds() -> list[str]:
    return [t("kind.call_long"), t("kind.put_long")]


def exchange_names() -> list[str]:
    return [t("exchange." + k) for k in EXCHANGE_KEYS]


def days_until(text: str) -> int:
    return (parse_date(text) - dt.date.today()).days


# پیش‌فرض ورودی‌های فرم‌ها (فقط نمونه‌اند؛ کاربر عدد خودش را می‌نویسد)
_EXTRA = {
    "tse": dict(fee_price="500", qty="10"),
    "us": dict(fee_price="2.5", qty="10"),
    "crypto": dict(fee_price="3500", qty="1"),
}


def defaults(app_state) -> dict:
    """پیش‌فرض‌های فرم برای بازار و محصول فعلی."""
    spec = MK.product(app_state.market_key, app_state.product)
    d = dict(spot=spec.spot, strike=spec.strike, vol=spec.vol, price=spec.price,
             fee_price=spec.price, qty="1" if spec.index else "10", size=num_text(spec.size))
    d.update(_EXTRA.get(app_state.market_key, {}))
    return d


# سازگاری با کد قدیمی‌تر
DEFAULTS = {k: dict(spot=next(iter(v.values())).spot, strike=next(iter(v.values())).strike,
                    vol=next(iter(v.values())).vol, price=next(iter(v.values())).price, **_EXTRA.get(k, {}))
            for k, v in MK.PRODUCTS.items()}


def unit_word(app_state) -> str:
    if app_state.market_key == "crypto":
        return t("unit.per_coin")
    if MK.product(app_state.market_key, app_state.product).index:
        return t("unit.per_point")
    return t("unit.per_share")


def style_info(mk: MK.Market) -> str:
    return t("common.style_info", style=t("style.american" if mk.american else "style.european"),
             settle=t("settle.cash" if mk.cash_settled else "settle.physical"))


def _greek_num(x: float) -> str:
    v = to_display(x)
    if currency.decimals(CTX.display) == 0:
        return fnum(v, 1 if abs(v) < 100 else 0)
    return fnum(v, 2 if abs(v) >= 1 else 4)


def _add(group, rows):
    for w in rows:
        group.add(w)


def inputs_desc() -> str:
    if CTX.native == CTX.display:
        return t("common.inputs_in", ccy=ccy_name(CTX.native))
    return t("common.inputs_outputs", ccy=ccy_name(CTX.native), out=ccy_name(CTX.display))


class CalcPage(Adw.PreferencesPage):
    """قیمت نظری، یونانی‌ها، نوسان ضمنی و نقطهٔ سربه‌سر."""

    def __init__(self, app_state):
        super().__init__(title=t("page.calc"), icon_name="accessories-calculator-symbolic")
        self.app_state = app_state
        self.key = app_state.market_key
        mk = app_state.market()
        self.american = mk.american
        dfl = defaults(app_state)
        v = variant()
        u = self.recalc
        g = Adw.PreferencesGroup(title=t("calc.contract"),
                                 description=t("common.inputs_in", ccy=ccy_name(CTX.native)) + t("sep")
                                 + style_info(mk))
        self.kind = choice_row(t("field.kind"), kinds(), u)
        self.spot = num_row(t("field.spot_" + v), dfl["spot"], u)
        self.strike = num_row(t("field.strike"), dfl["strike"], u)
        self.expiry = text_row(t("calc.expiry_date"), "", u)
        self.days = num_row(t("field.days"), "30", u)
        self.vol = num_row(t("field.vol"), dfl["vol"], u)
        self.rate = num_row(t("field.rate"), f"{app_state.rate_pct():g}", u)
        self.q = num_row(t("field.div_yield"), "0", u)
        self.q.set_visible(self.key not in ("tse", "crypto"))
        self.market = num_row(t("calc.market_price"), "", u)
        _add(g, (self.kind, self.spot, self.strike, self.expiry, self.days, self.vol, self.rate,
                 self.q, self.market))
        # نرخ روز ارز وقتی نتیجه‌ها به واحد دیگری نشان داده می‌شوند
        self.fx = rate_row_for_display(app_state, u)
        if self.fx is not None:
            g.add(self.fx)
        self.add(g)

        o = Adw.PreferencesGroup(title=t("common.result"),
                                 description=t("common.outputs_in", ccy=ccy_name(CTX.display)))
        self.o_price = out_row(t("calc.price_crr") if self.american else t("calc.price_bs"))
        self.o_intr = out_row(t("calc.intrinsic"))
        self.o_time = out_row(t("calc.time_value"))
        self.o_iv = out_row(t("calc.iv"))
        self.o_bubble = out_row(t("calc.bubble"), long=True)
        _add(o, (self.o_price, self.o_intr, self.o_time, self.o_iv, self.o_bubble))
        self.add(o)

        gk = Adw.PreferencesGroup(title=t("calc.greeks"), description=unit_word(app_state))
        self.o_delta = out_row(t("greek.delta"))
        self.o_gamma = out_row(t("greek.gamma"))
        self.o_theta = out_row(t("greek.theta"))
        self.o_vega = out_row(t("greek.vega"))
        self.o_rho = out_row(t("greek.rho"))
        _add(gk, (self.o_delta, self.o_gamma, self.o_theta, self.o_vega, self.o_rho))
        self.add(gk)

        gb = Adw.PreferencesGroup(title=t("calc.breakeven"), description=t("calc.breakeven_desc_" + v))
        self.o_be_long = out_row(t("calc.buyer"))
        self.o_be_short = out_row(t("calc.seller"))
        gb.add(self.o_be_long)
        gb.add(self.o_be_short)
        self.add(gb)
        self.recalc()

    _busy = False

    def recalc(self):
        if self._busy:
            return
        self._busy = True
        try:
            self._update()
        finally:
            self._busy = False

    def _update(self):
        try:
            kind = KIND_KEYS[self.kind.get_selected()]
            s = read(self.spot, minimum=1e-9)
            k = read(self.strike, minimum=1e-9)
            if self.expiry.get_text().strip():
                try:
                    d = max(days_until(self.expiry.get_text()), 0)
                    self.expiry.remove_css_class("error")
                    txt = num_text(d)
                    if self.days.get_text() != txt:
                        self.days.set_text(txt)
                except ValueError:
                    self.expiry.add_css_class("error")
            days = read(self.days, minimum=0)
            vol = read(self.vol, minimum=0) / 100
            r = read(self.rate, minimum=-100) / 100
            q = read(self.q, default=0.0) / 100 if self.q.get_visible() else 0.0
        except ValueError:
            return
        mk = self.app_state.market(q=q, spot=s)
        g = mk.greeks(kind, s, k, days, r, vol)
        self.o_price.value.set_label(fmoney(g.price))
        self.o_intr.value.set_label(fmoney(g.intrinsic))
        self.o_time.value.set_label(fmoney(g.time_value))
        self.o_delta.value.set_label(fnum(g.delta, 3))
        self.o_gamma.value.set_label(fnum(g.gamma, 6))
        self.o_theta.value.set_label(_greek_num(g.theta_day))
        self.o_vega.value.set_label(_greek_num(g.vega_pct))
        self.o_rho.value.set_label(_greek_num(g.rho_pct))
        try:
            mkt = read(self.market, minimum=0) if self.market.get_text().strip() else None
        except ValueError:
            mkt = None
        if mkt:
            iv = mk.implied_vol(kind, mkt, s, k, days, r)
            self.o_iv.value.set_label(t("calc.iv_na") if iv is None else fpct(iv * 100, 1))
            diff = mkt - g.price
            pct = abs(diff / g.price * 100) if g.price else 0
            self.o_bubble.value.set_label(
                f"{fmoney(diff, sign=True, pos=t('calc.dearer'), neg=t('calc.cheaper'))} ({fpct(pct, 1)})")
            prem = mkt
        else:
            self.o_iv.value.set_label("—")
            self.o_bubble.value.set_label("—")
            prem = g.price
        if self.key == "tse":
            be_l = fees.breakeven(kind, "long", k, prem)
            be_s = fees.breakeven(kind, "short", k, prem)
        else:
            be_l = strategy.single_leg_breakeven(kind, "long", k, prem, mk)
            be_s = strategy.single_leg_breakeven(kind, "short", k, prem, mk)
        self.o_be_long.value.set_label("—" if be_l is None else fmoney(be_l, convert=False, irr_dec=0))
        self.o_be_short.value.set_label("—" if be_s is None else fmoney(be_s, convert=False, irr_dec=0))


class MarginPage(Adw.PreferencesPage):
    def __init__(self, app_state):
        super().__init__(title=t("page.margin"), icon_name="security-medium-symbolic")
        self.app_state = app_state
        self.key = app_state.market_key
        mk = app_state.market()
        self.index = mk.index
        self.us_like = self.key == "us" or mk.generic      # فرمول سبک Cboe برای آمریکا و بازارهای جهانی
        dfl = defaults(app_state)
        v = variant()
        u = self.recalc
        g = Adw.PreferencesGroup(title=t("margin.short_position"), description=t("margin.desc_" + v))
        self.kind = choice_row(t("margin.what_sell"), kinds(), u)
        self.coverage = choice_row(t("margin.coverage"), [t("margin.naked"), t("margin.covered")], u)
        self.spot = num_row(t("margin.spot_close"), dfl["spot"], u)
        self.strike = num_row(t("field.strike"), dfl["strike"], u)
        self.price = num_row(t("margin.sell_price"), dfl["price"], u)
        self.size = num_row(t("field.size_" + v), num_text(mk.default_size), u)
        self.qty = num_row(t("field.qty"), "1", u)
        _add(g, (self.kind, self.coverage, self.spot, self.strike, self.price, self.size, self.qty))
        self.coverage.set_visible(self.us_like and not self.index)
        if self.key == "crypto":
            self.size.set_visible(False)
        self.add(g)
        if self.us_like:
            sg = Adw.PreferencesGroup(title=t("margin.spread"), description=t("margin.spread_desc"))
            self.long_strike = num_row(t("margin.long_strike"), "", u)
            self.long_price = num_row(t("margin.long_price"), "", u)
            _add(sg, (self.long_strike, self.long_price))
            self.add(sg)

        c = Adw.PreferencesGroup(title=t("margin.coeffs"),
                                 description=t("margin.coeffs_desc_" + v) + t("sep") + t("margin.saved_note"))
        if self.key == "tse":
            dflt = dict(a=20, b=10, c=10000, minr=70)
            labels = (("a", "margin.coef_a"), ("b", "margin.coef_b"), ("c", "margin.coef_c"),
                      ("minr", "margin.min_ratio"))
        elif self.us_like:
            dflt = dict(a=15, b=10) if self.index else dict(a=20, b=10)
            labels = (("a", "margin.us_a"), ("b", "margin.us_b"))
        else:
            dflt = dict(a=15, b=10)
            labels = (("a", "margin.crypto_base"), ("b", "margin.crypto_min"))
        saved = app_state.margin_coeffs(dflt)
        self.coef_rows = {}
        for name, label in labels:
            row = num_row(t(label), num_text(saved[name]), self.on_coeff)
            self.coef_rows[name] = row
            c.add(row)
        self.a, self.b = self.coef_rows["a"], self.coef_rows["b"]
        self.c = self.coef_rows.get("c")
        self.minr = self.coef_rows.get("minr")
        self.add(c)

        o = Adw.PreferencesGroup(title=t("common.result"),
                                 description=t("common.outputs_in", ccy=ccy_name(CTX.display)))
        if self.key == "tse":
            self.o_loss = out_row(t("margin.loss_l"))
            self.o_i1 = out_row("I1")
            self.o_i2 = out_row("I2")
            self.o_v1 = out_row(t("margin.v1"))
            self.o_v2 = out_row(t("margin.v2"))
            self.o_per = out_row(t("margin.per_contract"))
            self.o_total = out_row(t("margin.total"))
            self.o_min = out_row(t("margin.minimum"))
            self.o_alt = out_row(t("margin.alt"))
            rows = (self.o_loss, self.o_i1, self.o_i2, self.o_v1, self.o_v2, self.o_per,
                    self.o_total, self.o_min, self.o_alt)
        elif self.us_like:
            self.o_otm = out_row(t("margin.otm"))
            self.o_a = out_row(t("margin.us_a_part"))
            self.o_b = out_row(t("margin.us_b_part"))
            self.o_per = out_row(t("margin.per_contract"))
            self.o_total = out_row(t("margin.total_naked") if self.key == "us" else t("margin.total_approx"))
            self.o_cov_req = out_row(t("margin.cov_call_req"))
            self.o_cov_coll = out_row(t("margin.cov_shares"))
            self.o_cov_prem = out_row(t("margin.cov_premium"))
            self.o_sp_type = out_row(t("margin.spread_type"))
            self.o_sp_req = out_row(t("margin.spread_req"))
            self.o_sp_loss = out_row(t("margin.spread_loss"))
            rows = (self.o_otm, self.o_a, self.o_b, self.o_per, self.o_total, self.o_cov_req,
                    self.o_cov_coll, self.o_cov_prem, self.o_sp_type, self.o_sp_req, self.o_sp_loss)
        else:
            self.o_otm = out_row(t("margin.otm"))
            self.o_ratio = out_row(t("margin.crypto_ratio"))
            self.o_per = out_row(t("margin.per_contract"))
            self.o_total = out_row(t("margin.total_approx"))
            rows = (self.o_otm, self.o_ratio, self.o_per, self.o_total)
        self.fx = rate_row_for_display(app_state, u)
        if self.fx is not None:
            o.add(self.fx)
        _add(o, rows)
        self.add(o)
        self.recalc()

    def on_coeff(self):
        try:
            vals = {n: read(r) for n, r in self.coef_rows.items()}
        except ValueError:
            return
        self.app_state.set_margin_coeffs(vals)
        self.recalc()

    def recalc(self):
        try:
            kind = KIND_KEYS[self.kind.get_selected()]
            s = read(self.spot, minimum=1e-9)
            k = read(self.strike, minimum=1e-9)
            p = read(self.price, minimum=0)
            if self.key == "crypto":
                size = 1.0
                qty = read(self.qty, minimum=0.1)
            else:
                size = read(self.size, minimum=1e-9)
                qty = int(read(self.qty, minimum=1))
            a = read(self.a) / 100
            b = read(self.b) / 100
            if self.key == "tse":
                m = margin.margin(kind, s, k, p, int(size), qty, a, b, read(self.c, minimum=1),
                                  read(self.minr) / 100)
        except ValueError:
            return
        if self.key == "tse":
            self.o_loss.value.set_label(fmoney(m.loss))
            self.o_i1.value.set_label(fmoney(m.i1))
            self.o_i2.value.set_label(fmoney(m.i2))
            self.o_v1.value.set_label(fmoney(m.v1))
            self.o_v2.value.set_label(fmoney(m.v2))
            self.o_per.value.set_label(fmoney(m.per_contract))
            self.o_total.value.set_label(fmoney(m.total))
            self.o_min.value.set_label(fmoney(m.minimum))
            self.o_alt.set_visible(m.alt_text_rule is not None)
            if m.alt_text_rule is not None:
                self.o_alt.value.set_label(fmoney(m.alt_text_rule))
            return
        if self.us_like:
            covered = self.coverage.get_visible() and self.coverage.get_selected() == 1
            m = margin.margin_us(kind, s, k, p, size, qty, a, b)
            for r in (self.o_otm, self.o_a, self.o_b, self.o_per, self.o_total):
                r.set_visible(not covered)
            for r in (self.o_cov_req, self.o_cov_coll, self.o_cov_prem):
                r.set_visible(covered)
            self.o_otm.value.set_label(fmoney(m.otm))
            self.o_a.value.set_label(fmoney(m.a_part))
            self.o_b.value.set_label(fmoney(m.b_part))
            self.o_per.value.set_label(fmoney(m.per_contract))
            self.o_total.value.set_label(fmoney(m.total))
            if covered:
                cv = margin.covered(kind, s, k, p, size, qty)
                self.o_cov_req.set_title(t("margin.cov_call_req" if kind == "call" else "margin.cov_put_req"))
                self.o_cov_coll.set_title(t("margin.cov_shares" if kind == "call" else "margin.cov_put_cash"))
                self.o_cov_req.value.set_label(fmoney(cv.requirement))
                self.o_cov_coll.value.set_label(fmoney(cv.collateral))
                self.o_cov_prem.value.set_label(fmoney(cv.premium))
            sp = None
            if self.long_strike.get_text().strip():
                try:
                    lk = read(self.long_strike, minimum=1e-9)
                    lp = read(self.long_price, default=0.0, minimum=0)
                    sp = margin.spread_us(kind, k, lk, p, lp, size, qty)
                except ValueError:
                    sp = None
            for r in (self.o_sp_type, self.o_sp_req, self.o_sp_loss):
                r.set_visible(sp is not None)
            if sp is not None:
                self.o_sp_type.value.set_label(t("margin.credit") if sp.credit else t("margin.debit"))
                self.o_sp_req.value.set_label(fmoney(sp.requirement))
                self.o_sp_loss.value.set_label(fmoney(sp.max_loss))
            return
        m = margin.margin_crypto(kind, s, k, p, qty, a, b)
        self.o_otm.value.set_label(fmoney(m.otm))
        self.o_ratio.value.set_label(fpct(m.ratio * 100, 1))
        self.o_per.value.set_label(fmoney(m.per_contract))
        self.o_total.value.set_label(fmoney(m.total))


# ردیف‌های کارمزد بازارهای جهانی: (فیلد، کلید برچسب، ضریب نمایش، مبلغ است؟)
GEN_FIELDS = (
    ("commission", "settings.g_commission", 1, True),
    ("commission_order", "settings.g_commission_order", 1, True),
    ("commission_pct", "settings.g_commission_pct", 100, False),
    ("exch_fee", "settings.g_exch_fee", 1, True),
    ("exch_pct", "settings.g_exch_pct", 100, False),
    ("reg_pct", "settings.g_reg_pct", 100, False),
    ("buy_tax_pct", "settings.g_buy_tax_pct", 100, False),
    ("sell_tax_pct", "settings.g_sell_tax_pct", 100, False),
    ("gst_pct", "settings.g_gst_pct", 100, False),
    ("exercise_fee", "settings.g_exercise_fee", 1, True),
    ("cash_ex_tax_pct", "settings.g_cash_ex_tax_pct", 100, False),
    ("delivery_buyer_pct", "settings.g_delivery_buyer_pct", 100, False),
    ("delivery_seller_pct", "settings.g_delivery_seller_pct", 100, False),
    ("stock_pct", "settings.g_stock_pct", 100, False),
)


class FeesPage(Adw.PreferencesPage):
    def __init__(self, app_state):
        super().__init__(title=t("page.fees"), icon_name="view-list-bullet-symbolic")
        self.app_state = app_state
        self.key = app_state.market_key
        mk = app_state.market()
        self.generic = mk.generic
        dfl = defaults(app_state)
        v = variant()
        u = self.recalc
        g = Adw.PreferencesGroup(title=t("fees.trade"), description=t("fees.trade_desc"))
        self.exchange = choice_row(t("field.exchange"), exchange_names(), u)
        self.kind = choice_row(t("field.kind"), kinds(), u)
        self.side = choice_row(t("fees.position"), [t("fees.long_holder"), t("fees.short_writer")], u)
        self.price = num_row(t("fees.option_price"), dfl["fee_price"], u)
        self.strike = num_row(t("field.strike"), dfl["strike"], u)
        cash_spot = self.key == "crypto" or (self.generic and mk.cash_settled)
        self.spot = num_row(t("fees.settle_spot") if cash_spot else t("field.spot_" + v), dfl["spot"], u)
        self.size = num_row(t("field.size_" + v), num_text(mk.default_size), u)
        self.qty = num_row(t("field.qty"), dfl["qty"], u)
        self.fund = switch_row(t("field.fund"), t("fees.fund_sub"), u)
        _add(g, (self.exchange, self.kind, self.side, self.price, self.strike, self.spot, self.size,
                 self.qty, self.fund))
        self.exchange.set_visible(self.key == "tse")
        self.fund.set_visible(self.key == "tse")
        self.spot.set_visible(cash_spot)
        self.size.set_visible(self.key != "crypto")
        self.add(g)

        o = Adw.PreferencesGroup(title=t("common.result"),
                                 description=t("common.outputs_in", ccy=ccy_name(CTX.display)))
        if self.key == "tse":
            self.o_trade = out_row(t("fees.trade_fee"))
            self.o_ex = out_row(t("fees.ex_fee_tse"))
            self.o_tax = out_row(t("fees.tax_tse"))
            self.o_total = out_row(t("fees.total_physical"))
        elif self.key == "us":
            self.o_trade = out_row(t("fees.us_trade"))
            self.o_ex = out_row(t("fees.us_ex"))
            self.o_tax = out_row(t("fees.us_sec_delivery"))
            self.o_total = out_row(t("fees.total_exercised"))
        elif self.generic:
            self.o_trade = out_row(t("fees.gen_trade"))
            self.o_ex = out_row(t("fees.gen_ex_cash") if mk.cash_settled else t("fees.gen_ex_phys"))
            self.o_tax = out_row(t("fees.exch_only"))
            self.o_total = out_row(t("fees.total_settled") if mk.cash_settled else t("fees.total_exercised"))
        else:
            self.o_trade = out_row(t("fees.crypto_trade"))
            self.o_ex = out_row(t("fees.crypto_settle"))
            self.o_tax = out_row(t("fees.crypto_cap_used"))
            self.o_total = out_row(t("fees.total_settled"))
        self.o_be = out_row(t("fees.breakeven"))
        _add(o, (self.o_trade, self.o_ex, self.o_tax, self.o_total, self.o_be))
        self.add(o)

        # تنظیمات: نرخ ارزها و کارمزدهای قابل تغییر بازار
        st = Adw.PreferencesGroup(title=t("settings.title"), description=t("settings.desc"))
        self.fx_rows = []
        usd = Adw.ExpanderRow(title=t("settings.rates_usd"), subtitle=t("settings.rates_sub"))
        usd.set_use_markup(False)
        direct = Adw.ExpanderRow(title=t("settings.rates_direct"), subtitle=t("settings.rates_direct_sub"))
        direct.set_use_markup(False)
        self.rates_exp, self.direct_exp = usd, direct
        pairs = [("USD", "IRR", usd)]
        for c in currency.CURRENCIES:
            if c not in ("IRR", "USD"):
                pairs += [(c, "USD", usd), (c, "IRR", direct)]
        # جفت بازار فعلی اگر در فهرست بالا نیست (مثلاً یورو به ین)
        nat, disp = currency.major(mk.currency), app_state.display_ccy
        if nat != disp and "USD" not in (nat, disp) and "IRR" not in (nat, disp):
            pairs.append((nat, disp, direct))
        for a, b, exp in pairs:
            row = RateRow(app_state, a, b, self.recalc, today=False)
            self.fx_rows.append(row)
            exp.add_row(row)
        st.add(usd)
        st.add(direct)
        self.fee_rows = {}
        ccy_major = currency.display_default(mk.currency)
        if self.key == "us":
            f = app_state.us_fees
            spec = [("commission", "settings.us_commission", f.commission, 1),
                    ("regulatory", "settings.us_regulatory", f.regulatory, 1),
                    ("exercise", "settings.us_exercise", f.exercise, 1),
                    ("sec_rate", "settings.us_sec", f.sec_rate, 1e6),
                    ("stock_commission", "settings.us_stock", f.stock_commission, 1)]
            for name, label, val, scale in spec:
                row = num_row(t(label), f"{val * scale:.6g}", self.save_settings)
                self.fee_rows[name] = (row, scale)
                st.add(row)
        elif self.key == "crypto":
            f = app_state.crypto_fees
            spec = [("trade_rate", "settings.cr_trade", f.trade_rate, 100),
                    ("trade_cap", "settings.cr_trade_cap", f.trade_cap, 100),
                    ("settle_rate", "settings.cr_settle", f.settle_rate, 100),
                    ("settle_cap", "settings.cr_settle_cap", f.settle_cap, 100),
                    ("spot_rate", "settings.cr_spot", f.spot_rate, 100)]
            for name, label, val, scale in spec:
                row = num_row(t(label), f"{val * scale:.6g}", self.save_settings)
                self.fee_rows[name] = (row, scale)
                st.add(row)
        elif self.generic:
            gf = app_state.gen_fees[self.key]
            exp = Adw.ExpanderRow(title=t("settings.gen_fees", market=t("market." + self.key)),
                                  subtitle=t("settings.gen_fees_sub"))
            exp.set_use_markup(False)
            self.fees_exp = exp
            for name, label, scale, money in GEN_FIELDS:
                val = gf.exch_fee.get(app_state.product, 0.0) if name == "exch_fee" else getattr(gf, name)
                title = t(label, ccy=ccy_name(ccy_major)) if money else t(label)
                row = num_row(title, f"{val * scale:.6g}", self.save_settings)
                self.fee_rows[name] = (row, scale)
                exp.add_row(row)
            st.add(exp)
        self.add(st)
        self.recalc()

    def save_settings(self):
        try:
            vals = {n: read(r, minimum=0) / sc for n, (r, sc) in self.fee_rows.items()}
        except ValueError:
            return
        if vals:
            if self.generic:
                vals["exch_fee"] = {self.app_state.product: vals["exch_fee"]}
            self.app_state.set_fees(self.key, vals)
        self.recalc()

    def recalc(self):
        # نرخ یک جفت روی نرخ‌های دیگر (از راه دلار) اثر دارد؛ همهٔ ردیف‌ها به‌روز شوند
        for row in getattr(self, "fx_rows", ()):
            row.refresh()
        try:
            ex = EXCHANGE_KEYS[self.exchange.get_selected()]
            kind = KIND_KEYS[self.kind.get_selected()]
            side = "long" if self.side.get_selected() == 0 else "short"
            p = read(self.price, minimum=0)
            k = read(self.strike, minimum=1e-9)
            if self.key == "crypto":
                s = read(self.spot, minimum=1e-9)
                size = 1.0
                qty = read(self.qty, minimum=0.1)
            else:
                s = read(self.spot, minimum=1e-9) if self.spot.get_visible() else k
                size = read(self.size, minimum=1e-9)
                qty = int(read(self.qty, minimum=1))
        except ValueError:
            return
        fund = self.fund.switch.get_active()
        trade_side = "buy" if side == "long" else "sell"
        if self.key == "tse":
            size = int(size)
            tf = fees.trade_fee(p * size * qty, ex, trade_side, self.app_state.fs)
            exf = k * size * qty * self.app_state.fs.exercise_rate
            total_ex = fees.exercise_costs(kind, side, k, size, qty, True, fund, self.app_state.fs)
            self.o_trade.value.set_label(fmoney(tf))
            self.o_ex.value.set_label(fmoney(exf))
            self.o_tax.value.set_label(fmoney(total_ex - exf))
            self.o_total.value.set_label(fmoney(tf + total_ex))
            self.o_be.value.set_label(fmoney(fees.breakeven(kind, side, k, p, ex, fund, self.app_state.fs),
                                             convert=False))
            return
        mk = self.app_state.market(spot=s)
        tf = mk.option_fee(p, size, qty, trade_side, s)
        if self.key == "us":
            exf = qty * mk.us.exercise
            total_ex = mk.expiry_cost(kind, side, k, size, qty, k)
            self.o_trade.value.set_label(fmoney(tf))
            self.o_ex.value.set_label(fmoney(exf))
            self.o_tax.value.set_label(fmoney(total_ex - exf))
            self.o_total.value.set_label(fmoney(tf + total_ex))
        elif self.generic:
            settle_s = s if mk.cash_settled else k
            total_ex = mk.expiry_cost(kind, side, k, size, qty, settle_s)
            exch = (mk.gen.exch_fee.get(mk.product, 0.0) * qty * mk.fee_scale
                    + (mk.gen.exch_pct + mk.gen.reg_pct) * p * size * qty)
            self.o_trade.value.set_label(fmoney(tf))
            if mk.cash_settled and intrinsic(kind, s, k) <= 0:
                self.o_ex.value.set_label(t("fees.otm_no_fee"))
            else:
                self.o_ex.value.set_label(fmoney(total_ex))
            self.o_tax.value.set_label(fmoney(exch))
            self.o_total.value.set_label(fmoney(tf + total_ex))
        else:
            per_trade = MK.crypto_trade_fee_per_contract(s, p, mk.crypto)
            capped = mk.crypto.trade_cap * p < mk.crypto.trade_rate * s
            value = intrinsic(kind, s, k)
            settle = mk.expiry_cost(kind, side, k, size, qty, s)
            self.o_trade.value.set_label(fmoney(per_trade * qty))
            self.o_ex.value.set_label(fmoney(settle) if value > 0 else t("fees.otm_no_fee"))
            self.o_tax.value.set_label(t("fees.cap_premium") if capped else t("fees.cap_underlying"))
            self.o_total.value.set_label(fmoney(tf + settle))
        be = strategy.single_leg_breakeven(kind, side, k, p, mk, size, qty)
        if be is None:
            self.o_be.value.set_label("—")
        else:
            self.o_be.value.set_label(fprice(be) if mk.index else fmoney(be, convert=False))
