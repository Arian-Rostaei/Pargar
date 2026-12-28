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
