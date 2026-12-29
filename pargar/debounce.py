"""تأخیر در محاسبه هنگام تایپ (debounce) بدون وابستگی به رابط گرافیکی.

هر کلید فقط زمان‌سنج را از نو شروع می‌کند؛ کار سنگین (محاسبه، رسم نمودار، ذخیره در دیسک)
یک بار و DELAY_MS میلی‌ثانیه پس از آخرین کلید اجرا می‌شود. زمان‌بند از بیرون داده می‌شود
(GLib در نسخهٔ رومیزی، asyncio در اندروید) تا منطق آن بی‌رابط آزمودنی باشد.
"""
from __future__ import annotations

import weakref

DELAY_MS = 250

_live: "weakref.WeakSet[Debouncer]" = weakref.WeakSet()


class Debouncer:
    """schedule(ms, fn) -> handle و cancel(handle) را زمان‌بند فراهم می‌کند."""

    def __init__(self, callback, schedule, cancel, delay_ms: int = DELAY_MS):
        self.callback = callback
        self.schedule = schedule
        self.cancel_fn = cancel
        self.delay_ms = delay_ms
        self._handle = None
        _live.add(self)

    @property
    def pending(self) -> bool:
        return self._handle is not None

    def trigger(self):
        """یک کلید: زمان‌سنج قبلی لغو و زمان‌سنج تازه شروع می‌شود."""
        if self._handle is not None:
            self.cancel_fn(self._handle)
        self._handle = self.schedule(self.delay_ms, self._fire)

    def _fire(self):
        self._handle = None
        self.callback()
        return False      # برای GLib: زمان‌سنج تکرار نشود

    def flush(self):
        """اگر کاری در انتظار است همین حالا اجرا شود (مثلاً با ترک خانه یا بستن پنجره)."""
        if self._handle is not None:
            self.cancel_fn(self._handle)
            self._fire()

    def cancel(self):
        if self._handle is not None:
            self.cancel_fn(self._handle)
            self._handle = None


def flush_all():
    """همهٔ کارهای در انتظار را اجرا می‌کند تا پیش از بستن برنامه چیزی ذخیره‌نشده نماند."""
    for d in list(_live):
        d.flush()
