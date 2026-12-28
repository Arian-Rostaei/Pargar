"""صفحه‌های ماشین‌حساب بلک‌شولز، وجه تضمین و کارمزد."""
from __future__ import annotations

import datetime as dt

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

from ..core import fees, jalali, margin, pricing  # noqa: E402
from .common import choice_row, fnum, frial, num_row, out_row, read, switch_row, text_row  # noqa: E402

KINDS = ["اختیار خرید (کال)", "اختیار فروش (پوت)"]
KIND_KEYS = ["call", "put"]
MARKET_KEYS = list(fees.MARKETS)
MARKET_NAMES = list(fees.MARKETS.values())


def days_until(text: str) -> int:
    return (jalali.parse(text) - dt.date.today()).days


class CalcPage(Adw.PreferencesPage):
    """قیمت نظری، یونانی‌ها، نوسان ضمنی و نقطهٔ سربه‌سر."""

    def __init__(self, app_state):
        super().__init__(title="ماشین‌حساب", icon_name="accessories-calculator-symbolic")
        self.app_state = app_state
        u = self.recalc
        g = Adw.PreferencesGroup(title="قرارداد", description="همهٔ قیمت‌ها به ریال")
        self.kind = choice_row("نوع", KINDS, u)
        self.spot = num_row("قیمت سهم پایه", "10000", u)
        self.strike = num_row("قیمت اعمال", "10000", u)
        self.expiry = text_row("تاریخ سررسید (شمسی، اختیاری)", "", u)
        self.days = num_row("روز تا سررسید", "30", u)
        self.vol = num_row("نوسان سالانه (٪)", "40", u)
        self.rate = num_row("نرخ بهرهٔ بدون ریسک (٪)", f"{app_state.rate_pct:g}", u)
        self.market = num_row("قیمت بازار قرارداد (اختیاری، برای نوسان ضمنی)", "", u)
        for w in (self.kind, self.spot, self.strike, self.expiry, self.days, self.vol, self.rate, self.market):
            g.add(w)
        self.add(g)

        o = Adw.PreferencesGroup(title="نتیجه")
        self.o_price = out_row("قیمت نظری (بلک‌شولز)")
        self.o_intr = out_row("ارزش ذاتی")
        self.o_time = out_row("ارزش زمانی")
        self.o_iv = out_row("نوسان ضمنی از قیمت بازار")
        self.o_bubble = out_row("اختلاف قیمت بازار با نظری")
        for w in (self.o_price, self.o_intr, self.o_time, self.o_iv, self.o_bubble):
            o.add(w)
        self.add(o)

        gk = Adw.PreferencesGroup(title="یونانی‌ها", description="به ازای هر سهم")
        self.o_delta = out_row("دلتا")
        self.o_gamma = out_row("گاما")
        self.o_theta = out_row("تتا (هر روز)")
        self.o_vega = out_row("وگا (هر ۱٪ نوسان)")
        self.o_rho = out_row("رو (هر ۱٪ نرخ بهره)")
        for w in (self.o_delta, self.o_gamma, self.o_theta, self.o_vega, self.o_rho):
            gk.add(w)
        self.add(gk)

        gb = Adw.PreferencesGroup(title="نقطهٔ سربه‌سر در سررسید",
                                  description="با کارمزد معامله، کارمزد اعمال و مالیات تسویهٔ فیزیکی")
        self.o_be_long = out_row("خریدار")
        self.o_be_short = out_row("فروشنده")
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
                    txt = jalali.to_persian_digits(str(d))
                    if self.days.get_text() != txt:
                        self.days.set_text(txt)
                except ValueError:
                    self.expiry.add_css_class("error")
            days = read(self.days, minimum=0)
            vol = read(self.vol, minimum=0) / 100
            r = read(self.rate, minimum=-100) / 100
        except ValueError:
            return
        g = pricing.greeks(kind, s, k, days, r, vol)
        self.o_price.value.set_label(frial(g.price))
        self.o_intr.value.set_label(frial(g.intrinsic))
        self.o_time.value.set_label(frial(g.time_value))
        self.o_delta.value.set_label(fnum(g.delta, 3))
        self.o_gamma.value.set_label(fnum(g.gamma, 6))
        self.o_theta.value.set_label(fnum(g.theta_day, 1))
        self.o_vega.value.set_label(fnum(g.vega_pct, 1))
        self.o_rho.value.set_label(fnum(g.rho_pct, 1))
        try:
            mkt = read(self.market, minimum=0) if self.market.get_text().strip() else None
        except ValueError:
            mkt = None
        if mkt:
            iv = pricing.implied_vol(kind, mkt, s, k, days, r)
            self.o_iv.value.set_label("محاسبه‌پذیر نیست" if iv is None else fnum(iv * 100, 1) + "٪")
            diff = mkt - g.price
            pct = abs(diff / g.price * 100) if g.price else 0
            self.o_bubble.value.set_label(
                f"{frial(diff, sign=True, pos='گران‌تر', neg='ارزان‌تر')} ({fnum(pct, 1)}٪)")
            prem = mkt
        else:
            self.o_iv.value.set_label("—")
            self.o_bubble.value.set_label("—")
            prem = g.price
        self.o_be_long.value.set_label(frial(fees.breakeven(kind, "long", k, prem)))
        self.o_be_short.value.set_label(frial(fees.breakeven(kind, "short", k, prem)))


class MarginPage(Adw.PreferencesPage):
    def __init__(self, app_state):
        super().__init__(title="وجه تضمین", icon_name="security-medium-symbolic")
        u = self.recalc
        g = Adw.PreferencesGroup(title="موقعیت فروش", description="فرمول ماشین‌حساب بورس تهران و فرابورس")
        self.kind = choice_row("چه می‌فروشید", KINDS, u)
        self.spot = num_row("قیمت پایانی سهم پایه", "10000", u)
        self.strike = num_row("قیمت اعمال", "10000", u)
        self.price = num_row("قیمت قرارداد (سفارش فروش)", "600", u)
        self.size = num_row("اندازهٔ قرارداد", "1000", u)
        self.qty = num_row("تعداد قرارداد", "1", u)
        for w in (self.kind, self.spot, self.strike, self.price, self.size, self.qty):
            g.add(w)
        self.add(g)
        c = Adw.PreferencesGroup(title="ضرایب", description="پیش‌فرض‌ها از اطلاعیه‌های آبان ۱۴۰۵؛ برای هر نماد اطلاعیهٔ همان نماد را ببینید")
        self.a = num_row("ضریب A (٪)", "20", u)
        self.b = num_row("ضریب B (٪)", "10", u)
        self.c = num_row("ضریب گرد کردن C (ریال)", "10000", u)
        self.minr = num_row("حداقل وجه تضمین (٪ وجه تضمین لازم)", "70", u)
        for w in (self.a, self.b, self.c, self.minr):
            c.add(w)
        self.add(c)
        o = Adw.PreferencesGroup(title="نتیجه")
        self.o_loss = out_row("مقدار در زیان بودن (L)")
        self.o_i1 = out_row("I1")
        self.o_i2 = out_row("I2")
        self.o_v1 = out_row("V1 (پس از گرد کردن)")
        self.o_v2 = out_row("V2 (ارزش قرارداد)")
        self.o_per = out_row("وجه تضمین هر قرارداد")
        self.o_total = out_row("وجه تضمین کل")
        self.o_min = out_row("حداقل وجه تضمین (آستانهٔ اخطاریه)")
        self.o_alt = out_row("عدد متن دستورالعمل (B×K)")
        for w in (self.o_loss, self.o_i1, self.o_i2, self.o_v1, self.o_v2, self.o_per, self.o_total, self.o_min, self.o_alt):
            o.add(w)
        self.add(o)
        self.recalc()

    def recalc(self):
        try:
            m = margin.margin(KIND_KEYS[self.kind.get_selected()], read(self.spot, minimum=1e-9),
                              read(self.strike, minimum=1e-9), read(self.price, minimum=0),
                              int(read(self.size, minimum=1)), int(read(self.qty, minimum=1)),
                              read(self.a) / 100, read(self.b) / 100, read(self.c, minimum=1),
                              read(self.minr) / 100)
        except ValueError:
            return
        self.o_loss.value.set_label(frial(m.loss))
        self.o_i1.value.set_label(frial(m.i1))
        self.o_i2.value.set_label(frial(m.i2))
        self.o_v1.value.set_label(frial(m.v1))
        self.o_v2.value.set_label(frial(m.v2))
        self.o_per.value.set_label(frial(m.per_contract))
        self.o_total.value.set_label(frial(m.total))
        self.o_min.value.set_label(frial(m.minimum))
        self.o_alt.set_visible(m.alt_text_rule is not None)
        if m.alt_text_rule is not None:
            self.o_alt.value.set_label(frial(m.alt_text_rule))


class FeesPage(Adw.PreferencesPage):
    def __init__(self, app_state):
        super().__init__(title="کارمزد", icon_name="view-list-bullet-symbolic")
        u = self.recalc
        g = Adw.PreferencesGroup(title="معامله", description="کارمزد خرید و فروش و هزینهٔ اعمال برای یک طرف")
        self.market = choice_row("بازار", MARKET_NAMES, u)
        self.kind = choice_row("نوع", KINDS, u)
        self.side = choice_row("موقعیت", ["خرید (دارنده)", "فروش (متعهد)"], u)
        self.price = num_row("قیمت قرارداد", "500", u)
        self.strike = num_row("قیمت اعمال", "10000", u)
        self.size = num_row("اندازهٔ قرارداد", "1000", u)
        self.qty = num_row("تعداد قرارداد", "10", u)
        self.fund = switch_row("دارایی پایه صندوق است", "مالیات نقل‌وانتقال ندارد", u)
        for w in (self.market, self.kind, self.side, self.price, self.strike, self.size, self.qty, self.fund):
            g.add(w)
        self.add(g)
        o = Adw.PreferencesGroup(title="نتیجه")
        self.o_trade = out_row("کارمزد معامله")
        self.o_ex = out_row("کارمزد اعمال (۰٫۰۵٪)")
        self.o_tax = out_row("مالیات تسویهٔ فیزیکی (۰٫۵٪)")
        self.o_total = out_row("جمع در صورت اعمال فیزیکی")
        self.o_be = out_row("نقطهٔ سربه‌سر هر سهم")
        for w in (self.o_trade, self.o_ex, self.o_tax, self.o_total, self.o_be):
            o.add(w)
        self.add(o)
        self.recalc()

    def recalc(self):
        try:
            mk = MARKET_KEYS[self.market.get_selected()]
            kind = KIND_KEYS[self.kind.get_selected()]
            side = "long" if self.side.get_selected() == 0 else "short"
            p = read(self.price, minimum=0)
            k = read(self.strike, minimum=1e-9)
            size = int(read(self.size, minimum=1))
            qty = int(read(self.qty, minimum=1))
        except ValueError:
            return
        fund = self.fund.switch.get_active()
        tf = fees.trade_fee(p * size * qty, mk, "buy" if side == "long" else "sell")
        ex = k * size * qty * fees.DEFAULT.exercise_rate
        total_ex = fees.exercise_costs(kind, side, k, size, qty, True, fund)
        self.o_trade.value.set_label(frial(tf))
        self.o_ex.value.set_label(frial(ex))
        self.o_tax.value.set_label(frial(total_ex - ex))
        self.o_total.value.set_label(frial(tf + total_ex))
        self.o_be.value.set_label(frial(fees.breakeven(kind, side, k, p, mk, fund)))
