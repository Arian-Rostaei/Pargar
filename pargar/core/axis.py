"""درجه‌بندی محور نمودار با عددهای گرد (۱، ۲ یا ۵ × توانی از ده)."""
from __future__ import annotations

import math


def nice_step(span: float, target: int = 4) -> float:
    """گامی گرد که بازهٔ span را به حدود target بخش تقسیم کند."""
    if span <= 0 or not math.isfinite(span):
        return 1.0
    raw = span / max(target, 1)
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if m * mag >= raw * (1 - 1e-9):
            return m * mag
    return 10 * mag


def nice_ticks(lo: float, hi: float, target: int = 4) -> tuple[float, float, list[float]]:
    """(پایین، بالا، درجه‌ها): مرزها مضرب گام‌اند، پس اگر بازه از صفر بگذرد صفر هم درجه است."""
    if hi < lo:
        lo, hi = hi, lo
    if hi - lo < 1e-12:
        pad = abs(lo) * 0.1 or 1.0
        lo, hi = lo - pad, hi + pad
    step = nice_step(hi - lo, target)
    a = math.floor(lo / step + 1e-9) * step
    b = math.ceil(hi / step - 1e-9) * step
    n = int(round((b - a) / step))
    ticks = []
    for i in range(n + 1):
        v = a + i * step
        v = round(v / step) * step          # حذف خطای ممیز شناور
        ticks.append(0.0 if abs(v) < step * 1e-9 else v)
    return a, b, ticks


def inner_ticks(lo: float, hi: float, target: int = 4) -> list[float]:
    """درجه‌های گرد درون بازهٔ [lo, hi] (برای محور قیمت که مرزهایش ثابت‌اند)."""
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi - lo < 1e-12:
        return [lo]
    out: list[float] = []
    for tgt in range(max(target, 2), max(target, 2) + 6):
        step = nice_step(hi - lo, tgt)
        first = math.ceil(lo / step - 1e-9) * step
        out = []
        v = first
        while v <= hi + step * 1e-9:
            out.append(round(v / step) * step)
            v += step
        if len(out) >= 3:        # دست‌کم سه درجه روی محور
            break
    return out
