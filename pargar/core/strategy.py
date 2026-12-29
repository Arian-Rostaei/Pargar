"""استراتژی چندپایه: سود و زیان در سررسید و امروز، نقاط سربه‌سر، بیشینهٔ سود و زیان.

همهٔ مبالغ به واحد پول بازار و برای کل موقعیت است (قیمت × اندازه × تعداد).
در سررسید فرض می‌شود قراردادی که ارزش ذاتی‌اش از کارمزد اعمالش بیشتر است،
اعمال می‌شود؛ کارمزد اعمال و مالیات‌ها کسر می‌شود.

هر پایه می‌تواند سررسید (روز) و نوسان خودش را داشته باشد (اسپرد تقویمی و قطری).
منحنی «سررسید» در نزدیک‌ترین سررسید رسم می‌شود: پایه‌هایی که آن روز سررسید
می‌شوند با ارزش ذاتی و همهٔ هزینه‌ها، و پایه‌های بلندتر با مدل همان بازار.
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
    days: float | None = None   # روز تا سررسید این پایه؛ None = روز استراتژی
    vol: float | None = None    # نوسان این پایه (کسر)؛ None = نوسان استراتژی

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


def leg_days(leg: Leg, days: float) -> float:
    return days if leg.days is None else leg.days


def leg_vol(leg: Leg, vol: float) -> float:
    return vol if leg.vol is None else leg.vol


def first_expiry(legs: list[Leg], days: float) -> float:
    """نزدیک‌ترین سررسید میان پایه‌های اختیار (روز)."""
    ds = [leg_days(l, days) for l in legs if l.kind != "stock"]
    return max(min(ds), 0.0) if ds else max(days, 0.0)


def multi_expiry(legs: list[Leg], days: float) -> bool:
    ds = {round(leg_days(l, days), 6) for l in legs if l.kind != "stock"}
    return len(ds) > 1


def leg_value_at(leg: Leg, s: float, elapsed: float, days: float, r: float, vol: float,
                 market, fund: bool = False, fs: F.FeeSettings = F.DEFAULT, vol_shift: float = 0.0) -> float:
    """سود و زیان یک پایه پس از گذشت elapsed روز از امروز، در قیمت s."""
    if leg.kind == "stock":
        return leg_pnl_expiry(leg, s, market, fund, fs)
    left = leg_days(leg, days) - elapsed
    if left <= 1e-9:
        return leg_pnl_expiry(leg, s, market, fund, fs)
    v = max(leg_vol(leg, vol) + vol_shift, 0.0)
    return leg_pnl_today(leg, s, left, r, v, market, fs)


def value_at(legs, s, elapsed, days, r, vol, market, fund=False, fs=F.DEFAULT, vol_shift=0.0) -> float:
    return sum(leg_value_at(l, s, elapsed, days, r, vol, market, fund, fs, vol_shift) for l in legs)


def pnl_first_expiry(legs, s, days, r, vol, market, fund=False, fs=F.DEFAULT) -> float:
    """سود و زیان در نزدیک‌ترین سررسید (برای یک‌سررسیدی همان سود و زیان سررسید)."""
    return value_at(legs, s, first_expiry(legs, days), days, r, vol, market, fund, fs)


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
    return max(lo - span, spot * 0.01), hi + span


def _fast(market: Market, steps: int = 40) -> Market:
    return market.with_(steps=min(market.steps, steps)) if market.american else market


def curve(legs, lo, hi, n=241, today=False, days=0, r=0.3, vol=0.4,
          market="tse", fund=False, fs=F.DEFAULT, elapsed: float = 0.0, vol_shift: float = 0.0):
    """منحنی سود و زیان. today=False: نزدیک‌ترین سررسید؛ today=True: پس از elapsed روز
    (پیش‌فرض امروز) با جابه‌جایی نوسان vol_shift."""
    market = as_market(market, fund, fs)
    if today:
        market = _fast(market)
        t = elapsed
    else:
        t = first_expiry(legs, days)
        if multi_expiry(legs, days):
            market = _fast(market)
    pts = []
    for i in range(n):
        s = lo + (hi - lo) * i / (n - 1)
        pts.append((s, value_at(legs, s, t, days, r, vol, market, fund, fs, vol_shift if today else 0.0)))
    return pts


def position_greeks(legs, spot, days, r, vol, market, elapsed: float = 0.0, vol_shift: float = 0.0) -> dict:
    """یونانی‌های کل موقعیت (به واحد سهم/کوین برای دلتا و گاما، به پول برای تتا و وگا)."""
    g = dict(delta=0.0, gamma=0.0, theta_day=0.0, vega_pct=0.0)
    for l in legs:
        if l.kind == "stock":
            g["delta"] += l.sign * l.units
            continue
        left = leg_days(l, days) - elapsed
        v = max(leg_vol(l, vol) + vol_shift, 0.0)
        gr = market.greeks(l.kind, spot, l.strike, max(left, 0.0), r, v)
        m = l.sign * l.units
        g["delta"] += gr.delta * m
        g["gamma"] += gr.gamma * m
        g["theta_day"] += gr.theta_day * m
        g["vega_pct"] += gr.vega_pct * m
    return g


def summarize(legs: list[Leg], spot: float, days: float, r: float, vol: float,
              market="tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT,
              elapsed: float = 0.0, vol_shift: float = 0.0) -> Summary:
    market = as_market(market, fund, fs)
    net = sum(-l.sign * l.price * l.units for l in legs if l.kind != "stock")
    fees_open = sum(open_fee(l, market, fs) for l in legs)
    ks = sorted({l.strike for l in legs if l.kind != "stock"} | {spot})
    # شیب در قیمت‌های خیلی بالا: اگر مثبت باشد سود نامحدود، اگر منفی زیان نامحدود
    slope = sum(l.sign * l.units for l in legs if l.kind in ("call", "stock"))
    lo, hi = max(ks) * 1e-4, max(ks) * 3
    if multi_expiry(legs, days):
        mk = _fast(market)
        t0 = first_expiry(legs, days)
        pts = [(s_, value_at(legs, s_, t0, days, r, vol, mk, fund, fs))
               for s_ in (lo + (hi - lo) * i / 600 for i in range(601))]
        vals = [v for _, v in pts]
    else:
        hi_probe = max(ks) * 10
        probe = [1e-6] + ks + [hi_probe]
        vals = [sum(leg_pnl_expiry(l, s_, market, fund, fs) for l in legs) for s_ in probe]
        # شبکهٔ درشت برای یافتن تغییر علامت؛ سپس دوبخشی روی تابع واقعی (دقیق‌تر و سریع‌تر از
        # شبکهٔ ۳۰۰۱ نقطه‌ای قبلی)
        pts = curve(legs, lo, hi, n=601, market=market, fund=fund, fs=fs)
    max_p = None if slope > 0 else max(vals)
    max_l = None if slope < 0 else min(vals)
    t_be = first_expiry(legs, days)
    mk_be = _fast(market) if multi_expiry(legs, days) else market

    def f(s_):
        return value_at(legs, s_, t_be, days, r, vol, mk_be, fund, fs)

    bes = []
    for (s0, v0), (s1, v1) in zip(pts, pts[1:]):
        if v0 == 0:
            bes.append(s0)
        elif (v0 < 0 < v1) or (v0 > 0 > v1):
            a, b, fa = s0, s1, v0
            for _ in range(40):
                m = 0.5 * (a + b)
                fm = f(m)
                if fm == 0:
                    a = b = m
                    break
                if (fa < 0) == (fm < 0):
                    a, fa = m, fm
                else:
                    b = m
                if b - a < 1e-7 * max(1.0, abs(b)):
                    break
            bes.append(0.5 * (a + b))
    g = position_greeks(legs, spot, days, r, vol, market, elapsed, vol_shift)
    return Summary(net, fees_open, max_p, max_l, [round(b, 2) for b in bes], **g)


@dataclass
class GreekRow:
    price: float
    delta: float
    gamma: float
    theta_day: float
    vega_pct: float


def greeks_table(legs, spot, days, r, vol, market="tse", pcts=(-10, -5, 0, 5, 10),
                 elapsed: float = 0.0, vol_shift: float = 0.0) -> list[GreekRow]:
    """یونانی‌های کل موقعیت در چند قیمت پایه (برای جدول یونانی‌ها در برابر قیمت)."""
    mk = _fast(as_market(market), 60)
    out = []
    for p in sorted(pcts, reverse=True):
        s_ = spot * (1 + p / 100)
        g = position_greeks(legs, s_, days, r, vol, mk, elapsed, vol_shift)
        out.append(GreekRow(s_, **g))
    return out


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
    # تقویمی و قطری: عنصر چهارم = روزهای بیشتر برای پایهٔ دورتر
    "call_calendar": [("call", "short", 0), ("call", "long", 0, 30)],
    "put_calendar": [("put", "short", 0), ("put", "long", 0, 30)],
    "call_diagonal": [("call", "short", 1), ("call", "long", 0, 30)],
    "put_diagonal": [("put", "short", -1), ("put", "long", 0, 30)],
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
    else:
        step = nice_step(spot * 0.05)
        base = round(spot / step) * step or spot
    nd = 0 if mk.currency in ("IRR", "JPY") else 2
    legs = []
    for item in PRESETS[name]:
        kind, side, off = item[:3]
        extra = item[3] if len(item) > 3 else None
        if kind == "stock":
            legs.append(Leg("stock", side, 0, spot, 1, size))
        else:
            k = max(base + off * step, step)
            d = days + extra if extra is not None else days
            p = mk.price(kind, spot, k, d, r, vol)
            leg = Leg(kind, side, k, round(p, nd) if nd else round(p), 1, size)
            if extra is not None:
                leg.days = d
            legs.append(leg)
    return legs


@dataclass
class Matrix:
    prices: list[float]        # ردیف‌ها: قیمت سهم پایه (از بالا به پایین، زیاد به کم)
    days_left: list[float]     # ستون‌ها: روزهای باقی‌مانده تا سررسید (آخری صفر)
    values: list[list[float]]  # values[i][j]: سود و زیان کل در قیمت i و زمان j


def pnl_matrix(legs: list[Leg], spot: float, days: float, r: float, vol: float,
               market="tse", fund: bool = False, fs: F.FeeSettings = F.DEFAULT,
               step_pct: float = 5.0, n_each_side: int = 4, n_cols: int = 5,
               vol_shift: float = 0.0) -> Matrix:
    """ماتریس سود و زیان: قیمت پایه در برابر زمان تا نزدیک‌ترین سررسید.

    ستون آخر نزدیک‌ترین سررسید است (با همهٔ هزینه‌ها برای پایه‌هایی که سررسید می‌شوند)
    و ستون‌های پیش از آن با مدل بازار و کارمزد باز کردن موقعیت.
    """
    market = as_market(market, fund, fs)
    if market.american:
        market = market.with_(steps=min(market.steps, 100))
    t0 = first_expiry(legs, days)
    prices = [spot * (1 + step_pct / 100 * k) for k in range(n_each_side, -n_each_side - 1, -1)]
    prices = [p for p in prices if p > 0]
    if t0 <= 0:
        cols = [0.0]
    else:
        n = max(2, n_cols)
        cols = [t0 * (n - 1 - j) / (n - 1) for j in range(n)]
    values = []
    for s_ in prices:
        values.append([value_at(legs, s_, t0 - d, days, r, vol, market, fund, fs,
                                vol_shift if d > 0 else 0.0) for d in cols])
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
          summary: "Summary | None" = None, elapsed: float = 0.0, vol_shift: float = 0.0) -> Stats:
    """آمار احتمالاتی موقعیت تا نزدیک‌ترین سررسید با فرض توزیع لگ‌نرمال قیمت.
    elapsed و vol_shift برای «اگر چه می‌شد»: از elapsed روز بعد با نوسان جابه‌جاشده."""
    market = as_market(market, fund, fs)
    t0 = first_expiry(legs, days)
    t = max(t0 - elapsed, 0) / 365
    v_eff = max(vol + vol_shift, 0.0)
    sd = v_eff * math.sqrt(t)
    move = spot * sd
    rng = (spot * math.exp(-sd), spot * math.exp(sd))
    mk = _fast(market) if multi_expiry(legs, days) else market

    def pnl(s_):
        return value_at(legs, s_, t0, days, r, vol, mk, fund, fs)

    if t <= 0 or v_eff <= 0:
        v = pnl(spot)
        pp, ev = (1.0 if v > 0 else 0.0), v
    else:
        mu = math.log(spot) + (r - market.q - v_eff * v_eff / 2) * t
        n = 1201 if mk is market else 241
        pp = ev = tot = 0.0
        for i in range(n):
            z = -6 + 12 * i / (n - 1)
            w = math.exp(-z * z / 2)
            v = pnl(math.exp(mu + sd * z))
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
