"""تبدیل واحد پول نمایش با نرخ دستی (آفلاین)."""
from __future__ import annotations

CURRENCIES = ("IRR", "USD")
# نرخ پیش‌فرض ریال به ازای هر دلار؛ کاربر در صفحهٔ کارمزد عوض می‌کند
DEFAULT_USD_IRR = 1_100_000.0


def convert(amount: float | None, src: str, dst: str, usd_irr: float = DEFAULT_USD_IRR) -> float | None:
    """amount در واحد src را به واحد dst تبدیل می‌کند. None (نامحدود) همان None می‌ماند."""
    if amount is None or src == dst:
        return amount
    if usd_irr <= 0:
        raise ValueError("rate must be positive")
    if src == "USD" and dst == "IRR":
        return amount * usd_irr
    if src == "IRR" and dst == "USD":
        return amount / usd_irr
    raise ValueError(f"unknown currency pair {src}->{dst}")
