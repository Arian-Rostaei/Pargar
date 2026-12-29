"""وجه تضمین فروشندهٔ اختیار در بورس تهران و فرابورس.

فرمول ماشین‌حساب بورس تهران (راهنمای ۱۴۰۴/۱۰/۲۱) و پیوست اطلاعیهٔ فرابورس:
  کال:  L = max(K − St, 0) × size ، I1 = A×St×size − L ، I2 = B×St×size
  پوت:  L = max(St − K, 0) × size ، I1 = A×St×size − L ، I2 = B×K×size
  V1 = (⌊max(I1, I2) ÷ C⌋ + 1) × C        (جزء صحیح به‌علاوهٔ یک، نه گرد کردن رو به بالا)
  V2 = P × size
  وجه تضمین هر قرارداد = V1 + V2
ضرایب پیش‌فرض (آبان ۱۴۰۵): A=۲۰٪، B=۱۰٪، C=۱۰٬۰۰۰ ریال، حداقل ۷۰٪ وجه تضمین لازم.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class MarginResult:
    loss: float
    i1: float
    i2: float
    v1: float
    v2: float
    per_contract: float
    total: float
    minimum: float      # حداقل وجه تضمین (۷۰٪)
    alt_text_rule: float | None  # عدد متن دستورالعمل (B×K برای کال) اگر فرق کند


def margin(kind: str, spot: float, strike: float, price: float, size: int = 1000,
           qty: int = 1, a: float = 0.2, b: float = 0.1, c: float = 10_000,
           min_ratio: float = 0.7) -> MarginResult:
    if spot <= 0 or strike <= 0 or size <= 0 or qty <= 0:
        raise ValueError("ورودی‌ها باید بیشتر از صفر باشند")
    if kind == "call":
        loss = max(strike - spot, 0) * size
        i2 = b * spot * size
    else:
        loss = max(spot - strike, 0) * size
        i2 = b * strike * size
    i1 = a * spot * size - loss

    def _v1(x: float) -> float:
        return (math.floor(max(x, 0) / c) + 1) * c

    v1 = _v1(max(i1, i2))
    v2 = price * size
    per = v1 + v2
    alt = None
    if kind == "call":
        alt_per = _v1(max(i1, b * strike * size)) + v2
        if alt_per != per:
            alt = alt_per * qty
    return MarginResult(loss, i1, i2, v1, v2, per, per * qty, per * qty * min_ratio, alt)


# --- آپشن سهام آمریکا (سبک Cboe / Reg T)
@dataclass
class USMarginResult:
    otm: float            # مقدار خارج از پول بودن، هر سهم
    a_part: float         # A×S − OTM
    b_part: float         # B×S برای کال، B×K برای پوت
    per_share: float      # پرمیوم + max(a_part, b_part)
    per_contract: float
    total: float


def margin_us(kind: str, spot: float, strike: float, premium: float, mult: float = 100,
              qty: float = 1, a: float = 0.20, b: float = 0.10) -> USMarginResult:
    """Naked short option (Cboe/Reg T style):
    call = premium + max(A·S − OTM, B·S); put = premium + max(A·S − OTM, B·K)."""
    if spot <= 0 or strike <= 0 or mult <= 0 or qty <= 0:
        raise ValueError("inputs must be positive")
    otm = max(strike - spot, 0.0) if kind == "call" else max(spot - strike, 0.0)
    a_part = a * spot - otm
    b_part = b * spot if kind == "call" else b * strike
    per_share = premium + max(a_part, b_part)
    per_contract = per_share * mult
    return USMarginResult(otm, a_part, b_part, per_share, per_contract, per_contract * qty)


@dataclass
class SpreadResult:
    credit: bool          # اسپرد اعتباری (فروش گران‌تر) است؟
    width: float          # فاصلهٔ دو قیمت اعمال
    requirement: float    # وجه تضمین لازم
    max_loss: float       # بیشترین زیان (مثبت)


def spread_us(kind: str, short_strike: float, long_strike: float, short_premium: float,
              long_premium: float, mult: float = 100, qty: float = 1) -> SpreadResult:
    """Vertical spread with the same expiry: defined risk, requirement = max loss basis.
    Credit spread: requirement = width × mult × qty; debit spread: paid in full, no margin."""
    width = abs(long_strike - short_strike)
    credit = (long_strike > short_strike) if kind == "call" else (long_strike < short_strike)
    net = (short_premium - long_premium) * mult * qty   # مثبت = دریافتی
    if credit:
        req = width * mult * qty
        return SpreadResult(True, width, req, max(req - net, 0.0))
    return SpreadResult(False, width, 0.0, max(-net, 0.0))


# --- آپشن رمزارز (تقریب سبک دریبیت، واحد دلار)
@dataclass
class CryptoMarginResult:
    otm: float
    ratio: float          # max(base − OTM/S, minimum)
    per_contract: float
    total: float


def margin_crypto(kind: str, spot: float, strike: float, premium: float, qty: float = 1,
                  base: float = 0.15, minimum: float = 0.10, size: float = 1) -> CryptoMarginResult:
    """Approximate initial margin for a short option: max(base − OTM/S, minimum)·S + premium."""
    if spot <= 0 or strike <= 0 or qty <= 0:
        raise ValueError("inputs must be positive")
    otm = max(strike - spot, 0.0) if kind == "call" else max(spot - strike, 0.0)
    ratio = max(base - otm / spot, minimum)
    per = (ratio * spot + premium) * size
    return CryptoMarginResult(otm, ratio, per, per * qty)


# --- فروش پوشش‌دار: کاورد کال و پوت با پشتوانهٔ نقدی (cash-secured put)
@dataclass
class CoveredResult:
    kind: str
    requirement: float   # وجه تضمین یا نقدینگی لازم افزون بر دارایی موجود
    collateral: float    # ارزش سهم نگه‌داشته (کال) یا کل نقدینگی کنار گذاشته (پوت)
    premium: float       # پرمیوم دریافتی


def covered(kind: str, spot: float, strike: float, premium: float, mult: float = 100,
            qty: float = 1) -> CoveredResult:
    """Covered call: shares held fully cover the obligation, no extra margin.
    Cash-secured put: strike × multiplier set aside; the premium received reduces the cash needed."""
    if spot <= 0 or strike <= 0 or mult <= 0 or qty <= 0:
        raise ValueError("inputs must be positive")
    prem = premium * mult * qty
    if kind == "call":
        return CoveredResult(kind, 0.0, spot * mult * qty, prem)
    full = strike * mult * qty
    return CoveredResult(kind, max(full - prem, 0.0), full, prem)
