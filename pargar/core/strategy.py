"""استراتژی چندپایه: سود و زیان در سررسید و امروز، نقاط سربه‌سر، بیشینهٔ سود و زیان.

همهٔ مبالغ به ریال و برای کل موقعیت است (قیمت × اندازه × تعداد).
در سررسید فرض می‌شود قراردادی که ارزش ذاتی‌اش از کارمزد اعمالش بیشتر است،
فیزیکی اعمال می‌شود؛ کارمزد اعمال و مالیات طرف تحویل‌دهنده کسر می‌شود.
"""
from __future__ import annotations

import math

from dataclasses import dataclass

from . import fees as F
from .pricing import bs_price, greeks, intrinsic

STOCK_BUY_RATE = 0.003712   # کارمزد خرید سهم در بورس تهران
STOCK_SELL_RATE = 0.0088    # کارمزد و مالیات فروش سهم


@dataclass
class Leg:
    kind: str            # call / put / stock
    side: str            # long / short
    strike: float = 0.0  # برای سهم بی‌معناست
    price: float = 0.0   # پرمیوم یا قیمت خرید سهم (ریال برای هر سهم)
    qty: int = 1         # تعداد قرارداد (برای سهم: تعداد بسته‌ها)
    size: int = 1000     # اندازهٔ قرارداد (برای سهم: تعداد سهم در هر بسته)

    @property
    def units(self) -> int:
        return self.qty * self.size

    @property
    def sign(self) -> int:
        return 1 if self.side == "long" else -1

    def label(self) -> str:
        names = {"call": "اختیار خرید", "put": "اختیار فروش", "stock": "سهم"}
        sides = {"long": "خرید", "short": "فروش"}
        return f"{sides[self.side]} {names[self.kind]}"


def open_fee(leg: Leg, market: str, fs: F.FeeSettings) -> float:
    value = leg.price * leg.units
    if leg.kind == "stock":
        return value * (STOCK_BUY_RATE if leg.side == "long" else STOCK_SELL_RATE)
    return F.trade_fee(value, market, "buy" if leg.side == "long" else "sell", fs)


def leg_pnl_expiry(leg: Leg, s: float, market: str = "tse", fund: bool = False,
                   fs: F.FeeSettings = F.DEFAULT, with_fees: bool = True) -> float:
    if leg.kind == "stock":
        pnl = (s - leg.price) * leg.units * leg.sign
        return pnl - (open_fee(leg, market, fs) if with_fees else 0.0)
    intr = intrinsic(leg.kind, s, leg.strike)
    pnl = (intr - leg.price) * leg.units * leg.sign
    if not with_fees:
        return pnl
    pnl -= open_fee(leg, market, fs)
    ex_cost_long = F.exercise_costs(leg.kind, "long", leg.strike, leg.size, leg.qty, True, fund, fs)
    if intr * leg.units > ex_cost_long:  # دارنده اعمال می‌کند
        pnl -= F.exercise_costs(leg.kind, leg.side, leg.strike, leg.size, leg.qty, True, fund, fs)
    return pnl


def leg_pnl_today(leg: Leg, s: float, days: float, r: float, vol: float,
                  market: str = "tse", fs: F.FeeSettings = F.DEFAULT) -> float:
    if leg.kind == "stock":
        return (s - leg.price) * leg.units * leg.sign - open_fee(leg, market, fs)
    val = bs_price(leg.kind, max(s, 1e-9), leg.strike, days, r, vol)
    return (val - leg.price) * leg.units * leg.sign - open_fee(leg, market, fs)


@dataclass
class Summary:
    net_premium: float        # مثبت = دریافتی، منفی = پرداختی
    total_fees_open: float
    max_profit: float | None  # None یعنی نامحدود
    max_loss: float | None
    breakevens: list[float]
    delta: float
    gamma: float
    theta_day: float
    vega_pct: float


def price_range(legs: list[Leg], spot: float) -> tuple[float, float]:
    ks = [l.strike for l in legs if l.kind != "stock" and l.strike > 0]
    ks.append(spot)
    lo, hi = min(ks), max(ks)
    span = max(hi - lo, spot * 0.25)
    return max(lo - span, 1.0), hi + span


def curve(legs, lo, hi, n=241, today=False, days=0, r=0.3, vol=0.4,
          market="tse", fund=False, fs=F.DEFAULT):
    pts = []
    for i in range(n):
        s = lo + (hi - lo) * i / (n - 1)
        if today:
            v = sum(leg_pnl_today(l, s, days, r, vol, market, fs) for l in legs)
        else:
            v = sum(leg_pnl_expiry(l, s, market, fund, fs) for l in legs)
        pts.append((s, v))
    return pts


def summarize(legs: list[Leg], spot: float, days: float, r: float, vol: float,
              market: str = "tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT) -> Summary:
    net = sum(-l.sign * l.price * l.units for l in legs if l.kind != "stock")
    fees_open = sum(open_fee(l, market, fs) for l in legs)
    ks = sorted({l.strike for l in legs if l.kind != "stock"} | {spot})
    hi_probe = max(ks) * 10
    probe = [1e-6] + ks + [hi_probe]
    vals = [sum(leg_pnl_expiry(l, s, market, fund, fs) for l in legs) for s in probe]
    # شیب در قیمت‌های خیلی بالا: اگر مثبت باشد سود نامحدود، اگر منفی زیان نامحدود
    slope = sum(l.sign * l.units for l in legs if l.kind in ("call", "stock"))
    max_p = None if slope > 0 else max(vals)
    max_l = None if slope < 0 else min(vals)
    # نقاط سربه‌سر با جست‌وجوی ریز و درون‌یابی
    lo, hi = 1.0, max(ks) * 3
    pts = curve(legs, lo, hi, n=3001, market=market, fund=fund, fs=fs)
    bes = []
    for (s0, v0), (s1, v1) in zip(pts, pts[1:]):
        if v0 == 0:
            bes.append(s0)
        elif (v0 < 0 < v1) or (v0 > 0 > v1):
            bes.append(s0 + (s1 - s0) * (-v0) / (v1 - v0))
    g = dict(delta=0.0, gamma=0.0, theta_day=0.0, vega_pct=0.0)
    for l in legs:
        if l.kind == "stock":
            g["delta"] += l.sign * l.units
            continue
        gr = greeks(l.kind, spot, l.strike, days, r, vol)
        m = l.sign * l.units
        g["delta"] += gr.delta * m
        g["gamma"] += gr.gamma * m
        g["theta_day"] += gr.theta_day * m
        g["vega_pct"] += gr.vega_pct * m
    return Summary(net, fees_open, max_p, max_l, [round(b, 1) for b in bes], **g)


PRESETS = {
    "خرید کال": [("call", "long", 0)],
    "خرید پوت": [("put", "long", 0)],
    "کاورد کال": [("stock", "long", None), ("call", "short", 1)],
    "بیمهٔ سهام (پوت محافظ)": [("stock", "long", None), ("put", "long", -1)],
    "اسپرد صعودی کال": [("call", "long", -1), ("call", "short", 1)],
    "اسپرد نزولی پوت": [("put", "long", 1), ("put", "short", -1)],
    "استرادل خرید": [("call", "long", 0), ("put", "long", 0)],
    "استرنگل خرید": [("call", "long", 1), ("put", "long", -1)],
    "پروانهٔ کال": [("call", "long", -1), ("call", "short", 0), ("call", "short", 0), ("call", "long", 1)],
    "اسپرد نزولی کال": [("call", "short", -1), ("call", "long", 1)],
    "اسپرد صعودی پوت": [("put", "short", 1), ("put", "long", -1)],
    "استرادل فروش": [("call", "short", 0), ("put", "short", 0)],
    "استرنگل فروش": [("call", "short", 1), ("put", "short", -1)],
    "آیرون کاندور": [("put", "long", -2), ("put", "short", -1), ("call", "short", 1), ("call", "long", 2)],
    "آیرون پروانه": [("put", "long", -1), ("put", "short", 0), ("call", "short", 0), ("call", "long", 1)],
    "کالر (سهم + پوت + فروش کال)": [("stock", "long", None), ("put", "long", -1), ("call", "short", 1)],
    "پروانهٔ پوت": [("put", "long", 1), ("put", "short", 0), ("put", "short", 0), ("put", "long", -1)],
    "ریشیو اسپرد کال (۱×۲)": [("call", "long", 0), ("call", "short", 1), ("call", "short", 1)],
    "ریسک ریورسال": [("put", "short", -1), ("call", "long", 1)],
}


@dataclass
class Matrix:
    prices: list[float]        # ردیف‌ها: قیمت سهم پایه (از بالا به پایین، زیاد به کم)
    days_left: list[float]     # ستون‌ها: روزهای باقی‌مانده تا سررسید (آخری صفر)
    values: list[list[float]]  # values[i][j]: سود و زیان کل در قیمت i و زمان j


def pnl_matrix(legs: list[Leg], spot: float, days: float, r: float, vol: float,
               market: str = "tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT,
               step_pct: float = 5.0, n_each_side: int = 4, n_cols: int = 5) -> Matrix:
    """ماتریس سود و زیان: قیمت پایه در برابر زمان.

    ستون سررسید با همهٔ هزینه‌ها (کارمزد معامله، اعمال و مالیات) حساب می‌شود و
    ستون‌های پیش از آن با بلک‌شولز و کارمزد باز کردن موقعیت.
    """
    prices = [spot * (1 + step_pct / 100 * k) for k in range(n_each_side, -n_each_side - 1, -1)]
    prices = [p for p in prices if p > 0]
    if days <= 0:
        cols = [0.0]
    else:
        n = max(2, n_cols)
        cols = [days * (n - 1 - j) / (n - 1) for j in range(n)]
    values = []
    for s in prices:
        row = []
        for d in cols:
            if d <= 0:
                row.append(sum(leg_pnl_expiry(l, s, market, fund, fs) for l in legs))
            else:
                row.append(sum(leg_pnl_today(l, s, d, r, vol, market, fs) for l in legs))
        values.append(row)
    return Matrix(prices, cols, values)


@dataclass
class Stats:
    prob_profit: float          # احتمال سود در سررسید (۰ تا ۱)
    move_1sd: float             # حرکت مورد انتظار یک انحراف معیار تا سررسید (ریال)
    range_1sd: tuple[float, float]
    risk_reward: float | None   # بیشترین سود تقسیم بر بیشترین زیان؛ None اگر یکی نامحدود باشد
    expected_pnl: float         # میانگین سود و زیان در سررسید با توزیع لگ‌نرمال


def stats(legs: list[Leg], spot: float, days: float, r: float, vol: float,
          market: str = "tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT,
          summary: "Summary | None" = None) -> Stats:
    """آمار احتمالاتی موقعیت با فرض توزیع لگ‌نرمال قیمت (مثل ابزارهای خارجی)."""
    t = max(days, 0) / 365
    sd = vol * math.sqrt(t)
    move = spot * sd
    rng = (spot * math.exp(-sd), spot * math.exp(sd))
    if t <= 0 or vol <= 0:
        v = sum(leg_pnl_expiry(l, spot, market, fund, fs) for l in legs)
        pp, ev = (1.0 if v > 0 else 0.0), v
    else:
        mu = math.log(spot) + (r - vol * vol / 2) * t
        n = 1201
        pp = ev = tot = 0.0
        for i in range(n):
            z = -6 + 12 * i / (n - 1)
            w = math.exp(-z * z / 2)
            s_t = math.exp(mu + sd * z)
            v = sum(leg_pnl_expiry(l, s_t, market, fund, fs) for l in legs)
            tot += w
            ev += w * v
            if v > 0:
                pp += w
        pp /= tot
        ev /= tot
    sm = summary or summarize(legs, spot, days, r, vol, market, fund, fs)
    rr = None
    if sm.max_profit is not None and sm.max_loss is not None and sm.max_loss < 0:
        rr = sm.max_profit / abs(sm.max_loss)
    return Stats(pp, move, rng, rr, ev)
