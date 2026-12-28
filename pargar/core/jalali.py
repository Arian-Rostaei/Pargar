"""تبدیل تاریخ میلادی و شمسی، بدون وابستگی بیرونی.

الگوریتم بر پایهٔ روش شناخته‌شدهٔ jalaali-js (دورهٔ ۳۳ ساله و جدول breaks).
"""
from __future__ import annotations

import datetime as _dt

_BREAKS = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
           1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178]

MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]


def _div(a: int, b: int) -> int:
    return int(a / b)


def _mod(a: int, b: int) -> int:
    return a - int(a / b) * b


def _jal_cal(jy: int):
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]
    if jy < jp or jy >= _BREAKS[-1]:
        raise ValueError("سال خارج از محدوده است")
    jump = 0
    for jm in _BREAKS[1:]:
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    if leap == -1:
        leap = 4
    return leap, gy, march


def _g2d(gy: int, gm: int, gd: int) -> int:
    d = (_div((gy + _div(gm - 8, 6) + 100100) * 1461, 4)
         + _div(153 * _mod(gm + 9, 12) + 2, 5) + gd - 34840408)
    d = d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752
    return d


def _d2g(jdn: int):
    j = 4 * jdn + 139361631
    j = j + _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    gy = _div(j, 1461) - 100100 + _div(8 - gm, 6)
    return gy, gm, gd


def _j2d(jy: int, jm: int, jd: int) -> int:
    _, gy, march = _jal_cal(jy)
    return _g2d(gy, 3, march) + (jm - 1) * 31 - _div(jm, 7) * (jm - 7) + jd - 1


def _d2j(jdn: int):
    gy = _d2g(jdn)[0]
    jy = gy - 621
    leap, _, march = _jal_cal(jy)
    jdn1f = _g2d(gy, 3, march)
    k = jdn - jdn1f
    if k >= 0:
        if k <= 185:
            return jy, 1 + _div(k, 31), _mod(k, 31) + 1
        k -= 186
    else:
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return jy, 7 + _div(k, 30), _mod(k, 30) + 1


def to_jalali(d: _dt.date) -> tuple[int, int, int]:
    return _d2j(_g2d(d.year, d.month, d.day))


def to_gregorian(jy: int, jm: int, jd: int) -> _dt.date:
    if not (1 <= jm <= 12 and 1 <= jd <= 31):
        raise ValueError("ماه یا روز نامعتبر است")
    if jm > 6 and jd > 30:
        raise ValueError("این ماه ۳۰ روز دارد")
    if jm == 12 and jd == 30 and not is_leap(jy):
        raise ValueError("اسفند این سال ۲۹ روز دارد")
    return _dt.date(*_d2g(_j2d(jy, jm, jd)))


def is_leap(jy: int) -> bool:
    return _jal_cal(jy)[0] == 0


def parse(text: str) -> _dt.date:
    """«۱۴۰۵/۱۰/۳۰» یا «1405-10-30» را به تاریخ میلادی تبدیل می‌کند."""
    t = to_latin_digits(text.strip()).replace("-", "/").replace(".", "/")
    parts = [p for p in t.split("/") if p]
    if len(parts) != 3:
        raise ValueError("تاریخ را به شکل ۱۴۰۵/۱۰/۳۰ بنویسید")
    jy, jm, jd = (int(p) for p in parts)
    if jy < 100:
        jy += 1400
    return to_gregorian(jy, jm, jd)


def fmt(d: _dt.date, persian_digits: bool = True) -> str:
    jy, jm, jd = to_jalali(d)
    s = f"{jy:04d}/{jm:02d}/{jd:02d}"
    return to_persian_digits(s) if persian_digits else s


def today_str() -> str:
    return fmt(_dt.date.today())


_FA = "۰۱۲۳۴۵۶۷۸۹"
_AR = "٠١٢٣٤٥٦٧٨٩"


def to_persian_digits(s: str) -> str:
    return s.translate(str.maketrans("0123456789", _FA))


def to_latin_digits(s: str) -> str:
    s = s.translate(str.maketrans(_FA, "0123456789"))
    return s.translate(str.maketrans(_AR, "0123456789"))
