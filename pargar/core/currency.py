"""تبدیل واحد پول نمایش با نرخ‌های دستی (آفلاین).

همهٔ تبدیل‌ها از راه دلار انجام می‌شود: مبلغ به دلار برده می‌شود و از دلار
به واحد مقصد. نرخ هر واحد به صورت «۱ واحد = X دلار» نگه داشته می‌شود؛
ریال استثناست و مثل قبل «ریال به ازای هر دلار» وارد می‌شود.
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


def convert(amount: float | None, src: str, dst: str, usd_irr: float = DEFAULT_USD_IRR,
            rates: dict | None = None) -> float | None:
    """amount در واحد src را از راه دلار به واحد dst تبدیل می‌کند. None (نامحدود) همان None می‌ماند."""
    if amount is None or src == dst:
        return amount
    if src not in KNOWN or dst not in KNOWN:
        raise ValueError(f"unknown currency pair {src}->{dst}")
    usd = amount * usd_per_unit(src, usd_irr, rates)
    return usd / usd_per_unit(dst, usd_irr, rates)


def display_default(native: str) -> str:
    """واحد نمایش پیش‌فرض برای واحد بومی (پنس به پوند نمایش داده می‌شود)."""
    return "GBP" if native == "GBX" else native
