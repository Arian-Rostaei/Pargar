"""استراتژی چندپایه: سود و زیان در سررسید و امروز، نقاط سربه‌سر، بیشینهٔ سود و زیان.

همهٔ مبالغ به ریال و برای کل موقعیت است (قیمت × اندازه × تعداد).
در سررسید فرض می‌شود قراردادی که ارزش ذاتی‌اش از کارمزد اعمالش بیشتر است،
فیزیکی اعمال می‌شود؛ کارمزد اعمال و مالیات طرف تحویل‌دهنده کسر می‌شود.
"""
from __future__ import annotations

import math

from dataclasses import dataclass

from . import fees as F
from .markets import STOCK_BUY_RATE, STOCK_SELL_RATE, Market  # noqa: F401
from .pricing import intrinsic


@dataclass
class Leg:
    kind: str            # call / put / stock
    side: str            # long / short
    strike: float = 0.0  # برای سهم بی‌معناست
    price: float = 0.0   # پرمیوم یا قیمت خرید سهم (به واحد پول بازار، برای هر سهم)
    qty: float = 1       # تعداد قرارداد (برای سهم: تعداد بسته‌ها)؛ در رمزارز کسری
    size: float = 1000   # اندازهٔ قرارداد (برای سهم: تعداد سهم در هر بسته)

    @property
    def units(self) -> float:
        return self.qty * self.size

    @property
    def sign(self) -> int:
        return 1 if self.side == "long" else -1


def as_market(market="tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT) -> Market:
    """رشتهٔ قدیمی ('tse'/'ifb') یا شیء Market را به Market تبدیل می‌کند."""
    if isinstance(market, Market):
        return market
    return Market("tse", exchange=market or "tse", fund=fund, fs=fs)


def open_fee(leg: Leg, market="tse", fs: F.FeeSettings = F.DEFAULT) -> float:
    mk = as_market(market, fs=fs)
    side = "buy" if leg.side == "long" else "sell"
    if leg.kind == "stock":
        return mk.stock_fee(leg.price, leg.units, side)
    return mk.option_fee(leg.price, leg.size, leg.qty, side, mk.spot or leg.strike)


def leg_pnl_expiry(leg: Leg, s: float, market="tse", fund: bool = False,
                   fs: F.FeeSettings = F.DEFAULT, with_fees: bool = True) -> float:
    mk = as_market(market, fund, fs)
    if leg.kind == "stock":
        pnl = (s - leg.price) * leg.units * leg.sign
        return pnl - (open_fee(leg, mk) if with_fees else 0.0)
    intr = intrinsic(leg.kind, s, leg.strike)
    pnl = (intr - leg.price) * leg.units * leg.sign
    if not with_fees:
        return pnl
    pnl -= open_fee(leg, mk)
    if mk.exercises(leg.kind, s, leg.strike, leg.size, leg.qty):
        pnl -= mk.expiry_cost(leg.kind, leg.side, leg.strike, leg.size, leg.qty, s)
    return pnl


def leg_pnl_today(leg: Leg, s: float, days: float, r: float, vol: float,
                  market="tse", fs: F.FeeSettings = F.DEFAULT) -> float:
    mk = as_market(market, fs=fs)
    if leg.kind == "stock":
        return (s - leg.price) * leg.units * leg.sign - open_fee(leg, mk)
    val = mk.price(leg.kind, max(s, 1e-9), leg.strike, days, r, vol)
    return (val - leg.price) * leg.units * leg.sign - open_fee(leg, mk)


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
    market = as_market(market, fund, fs)
    if today and market.american:
        market = market.with_(steps=min(market.steps, 40))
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
              market="tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT) -> Summary:
    market = as_market(market, fund, fs)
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
    lo, hi = max(ks) * 1e-4, max(ks) * 3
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
        gr = market.greeks(l.kind, spot, l.strike, days, r, vol)
        m = l.sign * l.units
        g["delta"] += gr.delta * m
        g["gamma"] += gr.gamma * m
        g["theta_day"] += gr.theta_day * m
        g["vega_pct"] += gr.vega_pct * m
    return Summary(net, fees_open, max_p, max_l, [round(b, 2) for b in bes], **g)


# کلیدها شناسه‌اند؛ نام نمایشی هر الگو در pargar/i18n.py با پیشوند preset. است.
# (نوع، جهت، فاصلهٔ قیمت اعمال از قیمت پایه به گام)
PRESETS = {
    "long_call": [("call", "long", 0)],
    "long_put": [("put", "long", 0)],
    "covered_call": [("stock", "long", None), ("call", "short", 1)],
    "protective_put": [("stock", "long", None), ("put", "long", -1)],
    "bull_call_spread": [("call", "long", -1), ("call", "short", 1)],
    "bear_put_spread": [("put", "long", 1), ("put", "short", -1)],
    "long_straddle": [("call", "long", 0), ("put", "long", 0)],
    "long_strangle": [("call", "long", 1), ("put", "long", -1)],
    "call_butterfly": [("call", "long", -1), ("call", "short", 0), ("call", "short", 0), ("call", "long", 1)],
    "bear_call_spread": [("call", "short", -1), ("call", "long", 1)],
    "bull_put_spread": [("put", "short", 1), ("put", "long", -1)],
    "short_straddle": [("call", "short", 0), ("put", "short", 0)],
    "short_strangle": [("call", "short", 1), ("put", "short", -1)],
    "iron_condor": [("put", "long", -2), ("put", "short", -1), ("call", "short", 1), ("call", "long", 2)],
    "iron_butterfly": [("put", "long", -1), ("put", "short", 0), ("call", "short", 0), ("call", "long", 1)],
    "collar": [("stock", "long", None), ("put", "long", -1), ("call", "short", 1)],
    "put_butterfly": [("put", "long", 1), ("put", "short", 0), ("put", "short", 0), ("put", "long", -1)],
    "call_ratio_spread": [("call", "long", 0), ("call", "short", 1), ("call", "short", 1)],
    "risk_reversal": [("put", "short", -1), ("call", "long", 1)],
}


def nice_step(x: float) -> float:
    """گام گرد (۱، ۲، ۲٫۵ یا ۵ × توانی از ده) نزدیک به x."""
    if x <= 0:
        return 1.0
    e = math.floor(math.log10(x))
    base = 10 ** e
    for m in (1, 2, 2.5, 5, 10):
        if x <= m * base * 1.25:
            return m * base
    return 10 * base


def build_preset(name: str, spot: float, days: float, r: float, vol: float, market="tse") -> list[Leg]:
    """پایه‌های یک الگوی آماده با اندازهٔ قرارداد پیش‌فرض بازار و قیمت نظری مدل همان بازار."""
    mk = as_market(market)
    size = mk.default_size
    if mk.key == "tse":
        step = max(round(spot * 0.1, -2), 1)
        base = round(spot, -2) or spot
        nd = 0
    else:
        step = nice_step(spot * 0.05)
        base = round(spot / step) * step or spot
        nd = 2
    legs = []
    for kind, side, off in PRESETS[name]:
        if kind == "stock":
            legs.append(Leg("stock", side, 0, spot, 1, size))
        else:
            k = max(base + off * step, step)
            p = mk.price(kind, spot, k, days, r, vol)
            legs.append(Leg(kind, side, k, round(p, nd) if nd else round(p), 1, size))
    return legs


@dataclass
class Matrix:
    prices: list[float]        # ردیف‌ها: قیمت سهم پایه (از بالا به پایین، زیاد به کم)
    days_left: list[float]     # ستون‌ها: روزهای باقی‌مانده تا سررسید (آخری صفر)
    values: list[list[float]]  # values[i][j]: سود و زیان کل در قیمت i و زمان j


def pnl_matrix(legs: list[Leg], spot: float, days: float, r: float, vol: float,
               market="tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT,
               step_pct: float = 5.0, n_each_side: int = 4, n_cols: int = 5) -> Matrix:
    """ماتریس سود و زیان: قیمت پایه در برابر زمان.

    ستون سررسید با همهٔ هزینه‌ها (کارمزد معامله، اعمال و مالیات) حساب می‌شود و
    ستون‌های پیش از آن با بلک‌شولز و کارمزد باز کردن موقعیت.
    """
    market = as_market(market, fund, fs)
    if market.american:
        market = market.with_(steps=min(market.steps, 100))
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
          market="tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT,
          summary: "Summary | None" = None) -> Stats:
    """آمار احتمالاتی موقعیت با فرض توزیع لگ‌نرمال قیمت (مثل ابزارهای خارجی)."""
    market = as_market(market, fund, fs)
    t = max(days, 0) / 365
    sd = vol * math.sqrt(t)
    move = spot * sd
    rng = (spot * math.exp(-sd), spot * math.exp(sd))
    if t <= 0 or vol <= 0:
        v = sum(leg_pnl_expiry(l, spot, market, fund, fs) for l in legs)
        pp, ev = (1.0 if v > 0 else 0.0), v
    else:
        mu = math.log(spot) + (r - market.q - vol * vol / 2) * t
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


def single_leg_breakeven(kind: str, side: str, strike: float, premium: float, market="tse",
                         size: float | None = None, qty: float = 1) -> float | None:
    """نقطهٔ سربه‌سر یک پایه در سررسید، با همهٔ هزینه‌های بازار (جست‌وجوی عددی)."""
    mk = as_market(market)
    leg = Leg(kind, side, strike, premium, qty, size or mk.default_size)
    s = summarize([leg], strike, 0, 0.0, 0.0, mk)
    return s.breakevens[0] if s.breakevens else None
