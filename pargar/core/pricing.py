"""قیمت‌گذاری بلک‌شولز، یونانی‌ها و نوسان ضمنی برای اختیار اروپایی.

اختیارهای بورس تهران فقط در سررسید اعمال می‌شوند (اروپایی)، پس بلک‌شولز
مدل درستی برایشان است. سود نقدی در نظر گرفته نشده است.
واحد زمان سال ۳۶۵ روزه است و تتا به ازای یک روز تقویمی گزارش می‌شود.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

DAYS_IN_YEAR = 365.0


def norm_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


@dataclass
class Greeks:
    price: float
    delta: float
    gamma: float
    theta_day: float   # تغییر قیمت با گذشت یک روز
    vega_pct: float    # تغییر قیمت با یک درصد افزایش نوسان
    rho_pct: float     # تغییر قیمت با یک درصد افزایش نرخ بهره
    intrinsic: float
    time_value: float


def _check(s: float, k: float):
    if s <= 0 or k <= 0:
        raise ValueError("قیمت سهم و قیمت اعمال باید بیشتر از صفر باشند")


def intrinsic(kind: str, s: float, k: float) -> float:
    return max(s - k, 0.0) if kind == "call" else max(k - s, 0.0)


def bs_price(kind: str, s: float, k: float, days: float, r: float, vol: float) -> float:
    """kind: 'call' یا 'put'. r و vol به صورت کسر سالانه (۰٫۳ یعنی ۳۰٪)."""
    _check(s, k)
    t = days / DAYS_IN_YEAR
    if t <= 0 or vol <= 0:
        # در سررسید یا بی‌نوسان: ارزش ذاتیِ تنزیل‌شده‌ی قیمت اعمال
        disc = math.exp(-r * max(t, 0.0))
        fwd = s - k * disc if kind == "call" else k * disc - s
        return max(fwd, 0.0)
    sq = vol * math.sqrt(t)
    d1 = (math.log(s / k) + (r + 0.5 * vol * vol) * t) / sq
    d2 = d1 - sq
    disc = math.exp(-r * t)
    if kind == "call":
        return s * norm_cdf(d1) - k * disc * norm_cdf(d2)
    return k * disc * norm_cdf(-d2) - s * norm_cdf(-d1)


def greeks(kind: str, s: float, k: float, days: float, r: float, vol: float) -> Greeks:
    _check(s, k)
    price = bs_price(kind, s, k, days, r, vol)
    intr = intrinsic(kind, s, k)
    t = days / DAYS_IN_YEAR
    if t <= 0 or vol <= 0:
        itm = intr > 0
        delta = (1.0 if itm else 0.0) if kind == "call" else (-1.0 if itm else 0.0)
        return Greeks(price, delta, 0.0, 0.0, 0.0, 0.0, intr, price - intr)
    sq = vol * math.sqrt(t)
    d1 = (math.log(s / k) + (r + 0.5 * vol * vol) * t) / sq
    d2 = d1 - sq
    disc = math.exp(-r * t)
    gamma = norm_pdf(d1) / (s * sq)
    vega = s * norm_pdf(d1) * math.sqrt(t)
    common = -s * norm_pdf(d1) * vol / (2 * math.sqrt(t))
    if kind == "call":
        delta = norm_cdf(d1)
        theta = common - r * k * disc * norm_cdf(d2)
        rho = k * t * disc * norm_cdf(d2)
    else:
        delta = norm_cdf(d1) - 1.0
        theta = common + r * k * disc * norm_cdf(-d2)
        rho = -k * t * disc * norm_cdf(-d2)
    return Greeks(price, delta, gamma, theta / DAYS_IN_YEAR, vega / 100.0,
                  rho / 100.0, intr, price - intr)


def implied_vol(kind: str, market: float, s: float, k: float, days: float, r: float) -> float | None:
    """نوسان ضمنی از قیمت بازار. اگر قیمت کمتر از کف نظری باشد None برمی‌گرداند."""
    _check(s, k)
    if days <= 0 or market <= 0:
        return None
    lo, hi = 1e-4, 5.0
    if market < bs_price(kind, s, k, days, r, lo) - 1e-9:
        return None
    if market > bs_price(kind, s, k, days, r, hi):
        return None
    vol = 0.5
    for _ in range(50):  # نیوتن با برگشت به دوبخشی
        p = bs_price(kind, s, k, days, r, vol)
        diff = p - market
        if abs(diff) < 1e-6:
            return vol
        if diff > 0:
            hi = vol
        else:
            lo = vol
        vega = greeks(kind, s, k, days, r, vol).vega_pct * 100
        nxt = vol - diff / vega if vega > 1e-10 else (lo + hi) / 2
        vol = nxt if lo < nxt < hi else (lo + hi) / 2
    return vol
