"""ابزارهای کمکی آفلاین: رتبه و صدک نوسان ضمنی، نوسان تاریخی، اندازهٔ موقعیت،
احتمال لمس قیمت، برابری کال و پوت، بررسی اعمال زودهنگام و محاسبهٔ رول.

همهٔ ورودی‌ها را کاربر دستی وارد می‌کند؛ هیچ دادهٔ زنده‌ای خوانده نمی‌شود.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from . import pricing as P
from .jalali import to_latin_digits


# --- رتبه و صدک نوسان ضمنی
def iv_rank(current: float, low: float, high: float) -> float | None:
    """IV Rank = (فعلی − کمینه) ÷ (بیشینه − کمینهٔ ۵۲ هفته)، بین ۰ و ۱۰۰."""
    if high <= low:
        return None
    return min(max((current - low) / (high - low) * 100.0, 0.0), 100.0)


def iv_percentile(current: float, history: list[float]) -> float | None:
    """IV Percentile = درصد روزهای ثبت‌شده که نوسانشان کمتر از نوسان فعلی بوده است."""
    if not history:
        return None
    return sum(1 for x in history if x < current) / len(history) * 100.0


def premium_hint(score: float | None) -> str | None:
    """کلید راهنمای کوتاه: گران (rich)، معمولی (normal) یا ارزان (cheap)."""
    if score is None:
        return None
    if score >= 50:
        return "rich"
    if score <= 25:
        return "cheap"
    return "normal"


# --- نوسان تاریخی
def parse_prices(text: str) -> list[float]:
    """فهرست قیمت‌ها با هر جداکننده‌ای (فاصله، خط تازه، ویرگول، نقطه‌ویرگول، تب)
    و رقم فارسی یا انگلیسی. جداکنندهٔ هزارگان فارسی (٬) و ممیز فارسی (٫) پذیرفته می‌شود."""
    t = to_latin_digits(text).replace("٬", "").replace("٫", ".")
    # ویرگول بین دو رقم سه‌تایی جداکنندهٔ هزارگان است (1,250.5)
    t = re.sub(r"(?<=\d),(?=\d{3}(\D|$))", "", t)
    out = []
    for tok in re.split(r"[\s,;،؛|]+", t):
        tok = tok.strip()
        if not tok:
            continue
        try:
            v = float(tok)
        except ValueError:
            continue
        if v > 0:
            out.append(v)
    return out


def hist_vol(prices: list[float], periods_per_year: float = 252) -> float | None:
    """نوسان تاریخی سالانه: انحراف معیار نمونه‌ای بازده لگاریتمی × √(دوره‌های سال)."""
    if len(prices) < 3:
        return None
    rets = [math.log(b / a) for a, b in zip(prices, prices[1:]) if a > 0 and b > 0]
    n = len(rets)
    if n < 2:
        return None
    m = sum(rets) / n
    var = sum((x - m) ** 2 for x in rets) / (n - 1)
    return math.sqrt(var) * math.sqrt(periods_per_year)


# --- اندازهٔ موقعیت
@dataclass
class Sizing:
    budget: float          # بیشترین زیان مجاز (پول)
    per_set: float         # بیشترین زیان یک واحد استراتژی (مثبت)
    sets: int              # بیشترین تعداد واحد استراتژی
    used: float            # زیان در بدترین حالت با این تعداد
    used_pct: float        # همان به درصد حساب


def position_size(account: float, risk_pct: float, max_loss: float | None) -> Sizing | None:
    """max_loss: بیشترین زیان یک واحد استراتژی (منفی یا مثبت). None یعنی زیان نامحدود."""
    if max_loss is None or account <= 0 or risk_pct <= 0:
        return None
    per = abs(max_loss)
    budget = account * risk_pct / 100.0
    if per <= 0:
        return Sizing(budget, 0.0, 0, 0.0, 0.0)
    n = int(math.floor(budget / per + 1e-9))
    return Sizing(budget, per, n, n * per, n * per / account * 100.0)


# --- احتمال‌ها (توزیع لگ‌نرمال با رانش r − q)
def _d(spot, price, days, vol, r, q):
    t = days / 365.0
    sd = vol * math.sqrt(t)
    mu = (r - q - vol * vol / 2) * t
    return (math.log(price / spot) - mu) / sd


def prob_above(spot, price, days, vol, r=0.0, q=0.0) -> float:
    if days <= 0 or vol <= 0:
        return 1.0 if spot > price else 0.0
    return 1.0 - P.norm_cdf(_d(spot, price, days, vol, r, q))


def prob_beyond(spot, target, days, vol, r=0.0, q=0.0) -> float:
    """احتمال پایان دوره آن سوی هدف (بالاتر اگر هدف بالای قیمت است، وگرنه پایین‌تر)."""
    p = prob_above(spot, target, days, vol, r, q)
    return p if target >= spot else 1.0 - p


def prob_touch(spot, target, days, vol, r=0.0, q=0.0) -> float:
    """احتمال لمس هدف پیش از پایان دوره ≈ ۲ × احتمال پایان آن سوی هدف (حداکثر ۱)."""
    return min(2.0 * prob_beyond(spot, target, days, vol, r, q), 1.0)


def prob_between(spot, lo, hi, days, vol, r=0.0, q=0.0) -> float:
    lo, hi = min(lo, hi), max(lo, hi)
    return max(prob_above(spot, lo, days, vol, r, q) - prob_above(spot, hi, days, vol, r, q), 0.0)


# --- برابری کال و پوت
@dataclass
class Parity:
    lhs: float             # C − P
    rhs: float             # S·e^(−qT) − K·e^(−rT)
    gap: float             # lhs − rhs؛ مثبت یعنی کال نسبت به پوت گران است
    synth_call: float      # P + S·e^(−qT) − K·e^(−rT)
    synth_put: float       # C − S·e^(−qT) + K·e^(−rT)
    implied_fwd: float     # قیمت آتی ضمنی K + (C − P)·e^(rT)


def parity(call: float, put: float, spot: float, strike: float, days: float, r: float,
           q: float = 0.0) -> Parity:
    t = max(days, 0) / 365.0
    pv_s = spot * math.exp(-q * t)
    pv_k = strike * math.exp(-r * t)
    lhs = call - put
    rhs = pv_s - pv_k
    return Parity(lhs, rhs, lhs - rhs, put + rhs, call - rhs, strike + lhs * math.exp(r * t))


# --- اعمال زودهنگام کال آمریکایی پیش از سود نقدی
@dataclass
class EarlyEx:
    exercise_value: float  # S − K هنگام اعمال پیش از تاریخ بدون سود
    hold_value: float      # ارزش کال پس از کسر سود (S − D) تا سررسید
    time_value_left: float  # ارزش زمانی که با اعمال از دست می‌رود
    dividend: float
    exercise: bool         # اعمال به‌صرفه است؟


def early_exercise_call(spot, strike, days, ex_days, dividend, r, vol) -> EarlyEx:
    """مقایسهٔ اعمال درست پیش از تاریخ بدون سود با نگه داشتن.
    فرض: قیمت تا روز پیش از تاریخ بدون سود ثابت می‌ماند و در آن روز به اندازهٔ سود افت می‌کند."""
    ex_val = max(spot - strike, 0.0)
    left = max(days - ex_days, 0.0)
    s_after = max(spot - dividend, 1e-9)
    hold = P.bs_price("call", s_after, strike, left, r, vol)
    tv_left = max(hold - max(s_after - strike, 0.0), 0.0)
    return EarlyEx(ex_val, hold, tv_left, dividend, ex_val > 0 and ex_val > hold + 1e-12)


# --- رول (بستن پایهٔ فعلی و باز کردن پایهٔ تازه)
@dataclass
class Roll:
    close_cash: float      # جریان نقدی بستن (مثبت = دریافتی)
    open_cash: float       # جریان نقدی باز کردن
    fees: float
    net: float             # خالص رول پس از کارمزد (مثبت = دریافتی)
    total_premium: float   # خالص پرمیوم کل موقعیت هر سهم (مثبت = دریافتی) با پرمیوم اول
    breakeven: float       # نقطهٔ سربه‌سر پایهٔ تازه با احتساب همهٔ جریان‌ها


def roll(kind: str, side: str, qty: float, size: float, close_price: float, new_strike: float,
         new_price: float, original: float = 0.0, fees: float = 0.0) -> Roll:
    """side: جهت پایه (long/short) که بسته و دوباره در همان جهت باز می‌شود."""
    units = qty * size
    sign = 1 if side == "short" else -1        # فروش = دریافت پرمیوم
    close_cash = -sign * close_price * units
    open_cash = sign * new_price * units
    net = close_cash + open_cash - fees
    per = (sign * original * units + close_cash + open_cash - fees) / units  # مثبت = دریافتی
    if side == "short":
        be = new_strike + per if kind == "call" else new_strike - per
    else:
        paid = -per
        be = new_strike + paid if kind == "call" else new_strike - paid
    return Roll(close_cash, open_cash, fees, net, per, be)
