"""کارمزد معاملات اختیار، کارمزد اعمال و مالیات تسویهٔ فیزیکی.

نرخ‌ها (آبان ۱۴۰۵):
- فرابورس از جدول رسمی فرابورس (۱۴۰۵/۰۶/۳۰)
- بورس تهران از جدول کارگزاری مفید
- کارمزد اعمال ۰٫۰۵٪ ارزش اعمال، هر دو طرف (مادهٔ ۱۳ دستورالعمل)
- مالیات مقطوع ۰٫۵٪ ارزش اعمال برای طرف تحویل‌دهندهٔ سهم
  (فروشندهٔ کال و خریدار پوت) فقط در تسویهٔ فیزیکی؛ برای صندوق صفر.
نرخ‌ها ممکن است عوض شوند؛ همه در تنظیمات برنامه قابل تغییرند.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

# هر جزء کارمزد سقف ۲۰۰ میلیون ریال در هر معامله دارد
COMPONENT_CAP = 200_000_000

_COMPONENTS = {
    # (خرید, فروش) به صورت کسر
    "tse": {"broker": (0.0008, 0.0008), "exchange": (0.00008, 0.00008),
            "csd": (0.00008, 0.00008), "tech": (0.00004, 0.00004),
            "sec": (0.00003, 0.00003)},
    "ifb": {"broker": (0.0008, 0.0008), "exchange": (0.00008, 0.00008),
            "csd": (0.00008, 0.00008), "tech": (0.00004, 0.00004),
            "sec": (0.00002, 0.00003)},
}

MARKETS = {"tse": "بورس تهران", "ifb": "فرابورس"}


@dataclass
class FeeSettings:
    exercise_rate: float = 0.0005
    delivery_tax: float = 0.005
    components: dict = field(default_factory=lambda: {m: dict(v) for m, v in _COMPONENTS.items()})

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "FeeSettings":
        if not d:
            return cls()
        base = cls()
        comps = {m: {k: tuple(v) for k, v in c.items()} for m, c in d.get("components", {}).items()}
        return cls(d.get("exercise_rate", base.exercise_rate),
                   d.get("delivery_tax", base.delivery_tax),
                   comps or base.components)


DEFAULT = FeeSettings()


def trade_rate(market: str, side: str, fs: FeeSettings = DEFAULT) -> float:
    i = 0 if side == "buy" else 1
    return sum(v[i] for v in fs.components[market].values())


def trade_fee(value: float, market: str, side: str, fs: FeeSettings = DEFAULT) -> float:
    """کارمزد خرید یا فروش قرارداد. value = قیمت × اندازه × تعداد (ریال)."""
    i = 0 if side == "buy" else 1
    return sum(min(value * v[i], COMPONENT_CAP) for v in fs.components[market].values())


def exercise_costs(kind: str, side: str, strike: float, size: int, qty: int,
                   physical: bool = True, fund: bool = False,
                   fs: FeeSettings = DEFAULT) -> float:
    """هزینهٔ اعمال برای یک طرف. side: 'long' (دارنده) یا 'short' (فروشنده)."""
    value = strike * size * qty
    cost = value * fs.exercise_rate
    delivers = (kind == "call" and side == "short") or (kind == "put" and side == "long")
    if physical and delivers and not fund:
        cost += value * fs.delivery_tax
    return cost


def breakeven(kind: str, side: str, strike: float, premium: float, market: str = "tse",
              fund: bool = False, fs: FeeSettings = DEFAULT) -> float:
    """قیمت سهم در سررسید که سود خالص (با کارمزد و تسویهٔ فیزیکی) صفر شود، به ازای هر سهم."""
    ex = fs.exercise_rate
    tax = 0.0 if fund else fs.delivery_tax
    rb = trade_rate(market, "buy", fs)
    rs = trade_rate(market, "sell", fs)
    if kind == "call" and side == "long":
        return strike * (1 + ex) + premium * (1 + rb)
    if kind == "call" and side == "short":
        return strike * (1 - ex - tax) + premium * (1 - rs)
    if kind == "put" and side == "long":
        return strike * (1 - ex - tax) - premium * (1 + rb)
    return strike * (1 + ex) - premium * (1 - rs)
