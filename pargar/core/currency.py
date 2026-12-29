"""تبدیل واحد پول نمایش با نرخ‌های دستی (آفلاین).

دو نوع نرخ نگه داشته می‌شود:
- نرخ هر واحد در برابر دلار («۱ واحد = X دلار»؛ ریال به صورت «ریال به ازای هر دلار»).
- نرخ مستقیم یک جفت ارز که کاربر خودش نوشته، مثل «۱ یورو = X ریال» (کلید "EUR/IRR").
تبدیل اگر نرخ مستقیم آن جفت (در هر جهت) باشد از همان استفاده می‌کند و گرنه از راه دلار.
GBX (پنس) یک‌صدم پوند است و جدا نرخ ندارد.
"""
from __future__ import annotations

# واحدهایی که کاربر می‌تواند برای نمایش انتخاب کند
CURRENCIES = ("IRR", "USD", "EUR", "GBP", "JPY", "AUD", "HKD", "INR", "CAD", "CHF", "CNY", "AED", "TRY")
# همهٔ واحدهای شناخته‌شده (پنس فقط واحد قیمت آپشن سهام لندن است)
KNOWN = CURRENCIES + ("GBX",)

# رقم اعشار برای نمایش مبلغ
DECIMALS = {"IRR": 0, "JPY": 0, "GBX": 2}

# نماد انگلیسی؛ (پیشوند، پسوند)
SYMBOLS = {
    "USD": ("$", ""), "EUR": ("€", ""), "GBP": ("£", ""), "JPY": ("¥", ""),
    "AUD": ("A$", ""), "HKD": ("HK$", ""), "INR": ("₹", ""), "CAD": ("C$", ""),
    "CHF": ("CHF ", ""), "CNY": ("CN¥", ""), "AED": ("AED ", ""), "TRY": ("₺", ""),
    "IRR": ("", " IRR"), "GBX": ("", "p"),
}

# نرخ پیش‌فرض ریال به ازای هر دلار؛ کاربر در صفحهٔ کارمزد عوض می‌کند
DEFAULT_USD_IRR = 1_100_000.0

# نرخ‌های نمونه (۱ واحد = X دلار). فقط نقطهٔ شروع‌اند؛ برنامه آفلاین است و
# کاربر باید نرخ روز را خودش بنویسد. درهم امارات به دلار میخ‌کوب است.
DEFAULT_RATES = {
    "USD": 1.0, "EUR": 1.10, "GBP": 1.30, "JPY": 0.0068, "AUD": 0.66, "HKD": 0.128,
    "INR": 0.0115, "CAD": 0.73, "CHF": 1.15, "CNY": 0.14, "AED": 0.2723, "TRY": 0.025,
}


def decimals(ccy: str) -> int:
    return DECIMALS.get(ccy, 2)


def usd_per_unit(ccy: str, usd_irr: float = DEFAULT_USD_IRR, rates: dict | None = None) -> float:
    """ارزش یک واحد از ccy به دلار."""
    if ccy == "USD":
        return 1.0
    if ccy == "IRR":
        if usd_irr <= 0:
            raise ValueError("rate must be positive")
        return 1.0 / usd_irr
    if ccy == "GBX":
        return usd_per_unit("GBP", usd_irr, rates) / 100.0
    r = (rates or {}).get(ccy, DEFAULT_RATES.get(ccy))
    if r is None:
        raise ValueError(f"unknown currency {ccy}")
    if r <= 0:
        raise ValueError("rate must be positive")
    return float(r)


def major(ccy: str) -> str:
    """واحد اصلی (پنس ← پوند)."""
    return "GBP" if ccy == "GBX" else ccy


def _sub_factor(ccy: str) -> float:
    """چند واحد اصلی در یک واحد ccy است (پنس = ۰٫۰۱ پوند)."""
    return 0.01 if ccy == "GBX" else 1.0


def pair_key(base: str, quote: str) -> str:
    return f"{base}/{quote}"


def canonical_pair(a: str, b: str) -> tuple[str, str]:
    """جهت خواندنی یک جفت: واحد بزرگ‌تر پایه است («۱ یورو = … ریال»، «۱ دلار = … ین»).
    بر پایهٔ نرخ‌های نمونه تعیین می‌شود تا با عوض شدن نرخ جهت برچسب عوض نشود."""
    a, b = major(a), major(b)
    if a == b:
        return a, b
    va, vb = usd_per_unit(a), usd_per_unit(b)
    return (a, b) if va >= vb else (b, a)


def clean_pairs(pairs: dict | None) -> dict:
    """فقط جفت‌های معتبر، بدون دلار (نرخ‌های دلاری جای خودشان را دارند) و با نرخ مثبت."""
    out = {}
    for k, v in (pairs or {}).items():
        try:
            a, b = k.split("/")
            v = float(v)
        except (AttributeError, ValueError, TypeError):
            continue
        if a in CURRENCIES and b in CURRENCIES and a != b and "USD" not in (a, b) and v > 0:
            out[pair_key(a, b)] = v
    return out


def pair_rate(src: str, dst: str, usd_irr: float = DEFAULT_USD_IRR, rates: dict | None = None,
              pairs: dict | None = None) -> tuple[float, str]:
    """نرخ «۱ واحد src = چند واحد dst» و روش آن:
    same (یک واحد)، direct (نرخ مستقیم یا نرخ دلاری خود جفت)، via_usd (از راه دلار)."""
    if src not in KNOWN or dst not in KNOWN:
        raise ValueError(f"unknown currency pair {src}->{dst}")
    f = _sub_factor(src) / _sub_factor(dst)
    a, b = major(src), major(dst)
    if a == b:
        return f, "same"
    pairs = pairs or {}
    if pair_key(a, b) in pairs:
        r = float(pairs[pair_key(a, b)])
        if r <= 0:
            raise ValueError("rate must be positive")
        return f * r, "direct"
    if pair_key(b, a) in pairs:
        r = float(pairs[pair_key(b, a)])
        if r <= 0:
            raise ValueError("rate must be positive")
        return f / r, "direct"
    r = usd_per_unit(a, usd_irr, rates) / usd_per_unit(b, usd_irr, rates)
    return f * r, "direct" if "USD" in (a, b) else "via_usd"


def convert(amount: float | None, src: str, dst: str, usd_irr: float = DEFAULT_USD_IRR,
            rates: dict | None = None, pairs: dict | None = None) -> float | None:
    """amount در واحد src را به واحد dst تبدیل می‌کند: با نرخ مستقیم جفت اگر کاربر نوشته باشد،
    وگرنه از راه دلار. None (نامحدود) همان None می‌ماند."""
    if amount is None or src == dst:
        return amount
    r, _ = pair_rate(src, dst, usd_irr, rates, pairs)
    return amount * r


def set_pair(base: str, quote: str, value: float | None, usd_irr: float, rates: dict,
             pairs: dict) -> tuple[float, dict, dict]:
    """نرخ «۱ base = value quote» را ثبت می‌کند و (usd_irr، rates، pairs) تازه را برمی‌گرداند.
    جفت‌های دلاری نرخ دلاری همان واحد را عوض می‌کنند؛ بقیه نرخ مستقیم می‌شوند.
    value=None نرخ مستقیم را پاک می‌کند تا تبدیل دوباره از راه دلار باشد."""
    base, quote = major(base), major(quote)
    rates, pairs = dict(rates), dict(pairs)
    if base == quote:
        return usd_irr, rates, pairs
    if value is not None and value <= 0:
        raise ValueError("rate must be positive")
    if "USD" in (base, quote):
        if value is None:
            return usd_irr, rates, pairs
        other, per_usd = (quote, value) if base == "USD" else (base, 1.0 / value)
        # per_usd: چند واحد other برای هر دلار
        if other == "IRR":
            usd_irr = per_usd
        else:
            rates[other] = 1.0 / per_usd
        return usd_irr, rates, pairs
    pairs.pop(pair_key(quote, base), None)
    if value is None:
        pairs.pop(pair_key(base, quote), None)
    else:
        pairs[pair_key(base, quote)] = float(value)
    return usd_irr, rates, pairs


def legs_used(src: str, dst: str, pairs: dict | None = None) -> tuple[str, ...]:
    """نرخ‌های دلاری که تبدیل src به dst به آن‌ها تکیه دارد (برای فهمیدن نرخ نمونه)."""
    a, b = major(src), major(dst)
    if a == b:
        return ()
    pairs = pairs or {}
    if pair_key(a, b) in pairs or pair_key(b, a) in pairs:
        return ()
    return tuple(c for c in (a, b) if c != "USD")


def display_default(native: str) -> str:
    """واحد نمایش پیش‌فرض برای واحد بومی (پنس به پوند نمایش داده می‌شود)."""
    return "GBP" if native == "GBX" else native
