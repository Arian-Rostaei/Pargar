"""سرعت روی گوشی واقعی: سنجش زمان‌ها و چند بهینه‌سازی چیدمان Toga.

در Toga هر تغییر کوچک (متن یک برچسب، افزودن یک ردیف) کل درخت ویجت‌های آن صفحه را دوباره
می‌چیند و برای تک‌تک ویجت‌ها set_bounds می‌فرستد؛ در اندروید هر set_bounds چند گذر از JNI
است (ساختن LayoutParams و setLayoutParams) به‌اضافهٔ گرد کردن با Decimal. با ساختن نتیجه‌ها
ردیف به ردیف، این کار ده‌ها بار پشت سر هم تکرار می‌شد (چند هزار set_bounds در هر محاسبه).

اینجا:
- چیدمان دسته‌ای: هر چند تغییر در یک نوبت حلقهٔ رویداد فقط یک چیدمان می‌سازد؛
- set_bounds تکراری (همان جا و همان اندازه) فرستاده نمی‌شود؛
- گرد کردن پیکسل بی‌Decimal؛
- جدا شدن ویجت از صفحه دیگر اندازه‌گیری (measure) بی‌فایده نمی‌کند؛
- زمان‌ها و شمارنده‌ها برای صفحهٔ «عیب‌یابی سرعت» نگه داشته می‌شوند.
"""
from __future__ import annotations

import asyncio
import collections
import math
import time

T_IMPORT = time.perf_counter()

COUNT = collections.Counter()       # layouts, bounds_set, bounds_skipped, widgets
EVENTS: dict[str, float] = {}       # نام → میلی‌ثانیه
TABS: dict[str, dict] = {}          # صفحه → ساختن نخست، شمار ویجت، محاسبهٔ نخست
SWITCH: dict[str, list] = {}        # صفحه → زمان‌های رفتن به زبانه (تا رسم)
RECALC: dict[str, dict] = {}        # صفحه → نخستین/آخرین/بیشترین (محاسبه در پس‌زمینه، اعمال روی رابط)
WTIME: dict[str, list] = {}         # نوع ویجت → [تعداد، میلی‌ثانیهٔ ساختن]
LOG: list[str] = []


def ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000


def event(name: str, value_ms: float):
    EVENTS[name] = value_ms
    _log(f"{name}={value_ms:.0f}")


def tab(name: str, **kw):
    TABS.setdefault(name, {}).update(kw)
    _log(name + " " + " ".join(f"{k}={v:.0f}" if isinstance(v, float) else f"{k}={v}" for k, v in kw.items()))


def switch(name: str, value_ms: float):
    SWITCH.setdefault(name, []).append(value_ms)
    del SWITCH[name][:-20]
    _log(f"switch {name}={value_ms:.0f}")


def recalc(name: str, compute_ms: float, apply_ms: float):
    d = RECALC.get(name)
    v = (compute_ms, apply_ms)
    if d is None:
        RECALC[name] = {"first": v, "last": v, "max": v, "n": 1}
        _log(f"recalc {name} compute={compute_ms:.0f} apply={apply_ms:.0f} (first)")
    else:
        d["last"] = v
        d["n"] += 1
        if sum(v) > sum(d["max"]):
            d["max"] = v


def _log(text: str):
    LOG.append(text)
    del LOG[:-60]
    print("PARGAR_PERF " + text, flush=True)


def reset():
    COUNT.clear()
    EVENTS.clear()
    TABS.clear()
    SWITCH.clear()
    RECALC.clear()
    WTIME.clear()


# ---------------------------------------------------------------- چیدمان دسته‌ای
_dirty: dict[int, object] = {}
_scheduled = [False]
_installed = [False]


def _schedule():
    if _scheduled[0]:
        return
    _scheduled[0] = True
    try:
        asyncio.get_event_loop().call_soon(flush_layout)
    except RuntimeError:
        _scheduled[0] = False
        flush_layout()


def flush_layout():
    """همهٔ چیدمان‌های در انتظار را همین حالا انجام می‌دهد."""
    from travertino.node import Node
    _scheduled[0] = False
    for _ in range(8):
        if not _dirty:
            return
        roots = list(_dirty.values())
        _dirty.clear()
        for r in roots:
            if r._root is not None:          # در این فاصله به درخت دیگری پیوست
                _dirty[id(r._root)] = r._root
                continue
            c = r._impl.container
            if c is None:
                continue
            Node.refresh(r, c)
            c.refreshed()
            COUNT["layouts"] += 1


def install_layout_batching():
    """Widget.refresh در Toga: اندازهٔ ذاتی همان ویجت فوراً، چیدمان کل درخت یک بار در پایان نوبت."""
    if _installed[0]:
        return
    _installed[0] = True
    import toga

    orig_init = toga.Widget.__init__

    def refresh(self):
        self._impl.refresh()
        root = self._root or self
        if getattr(root._impl, "container", None) is None:
            return
        _dirty[id(root)] = root
        _schedule()

    def init(self, *a, **kw):
        COUNT["widgets"] += 1
        t0 = time.perf_counter()
        orig_init(self, *a, **kw)
        d = WTIME.setdefault(type(self).__name__, [0, 0.0])
        d[0] += 1
        d[1] += (time.perf_counter() - t0) * 1000

    toga.Widget.refresh = refresh
    toga.Widget.__init__ = init


def install_android():
    """وصله‌های ویژهٔ پشتیبان اندروید Toga (روی رایانه کاری نمی‌کند)."""
    try:
        from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_UP

        from toga_android.widgets import base as B
    except Exception:  # noqa: BLE001
        return False

    orig_round = B.Scalable.scale_round

    def scale_round(self, value, rounding):
        if rounding is None:
            return value
        if rounding is ROUND_HALF_EVEN or rounding == ROUND_HALF_EVEN:
            return int(round(value))
        if rounding == ROUND_DOWN:
            return int(value)
        if rounding == ROUND_UP:
            return math.ceil(value) if value >= 0 else math.floor(value)
        return orig_round(self, value, rounding)
    B.Scalable.scale_round = scale_round

    orig_bounds = B.Widget.set_bounds

    def set_bounds(self, x, y, width, height):
        key = (x, y, width, height, id(self.container))
        if getattr(self, "_pg_bounds", None) == key:
            COUNT["bounds_skipped"] += 1
            return
        self._pg_bounds = key
        COUNT["bounds_set"] += 1
        orig_bounds(self, x, y, width, height)
    B.Widget.set_bounds = set_bounds

    # آیکون زبانه‌ها: Toga با افزودن هر زبانه همهٔ منو را از نو می‌سازد و هر بار همهٔ PNGها را
    # دوباره به Drawable تبدیل می‌کند (۱+۲+…+۵ بار)؛ هر آیکون یک بار تبدیل و نگه داشته می‌شود
    try:
        import toga
        from toga_android.widgets import optioncontainer as OC
        cache = {}

        def set_option_icon(self, index, icon):
            option = self.options[index]
            option.icon = icon
            if option.menu_item:
                if icon is None:
                    icon = toga.Icon.OPTION_CONTAINER_DEFAULT_TAB_ICON
                hit = cache.get(id(icon))
                if hit is None or hit[0] is not icon:
                    hit = cache[id(icon)] = (icon, icon._impl.as_drawable(self, 32))
                option.menu_item.setIcon(hit[1])
        OC.OptionContainer.set_option_icon = set_option_icon
    except Exception:  # noqa: BLE001
        pass

    def _get_container(self):
        return self._container

    def _set_container(self, container):
        # همان کار Toga، اما ویجتی که از صفحه جدا می‌شود دیگر اندازه‌گیری نمی‌شود
        if self._container:
            self._container.remove_content(self)
        self._container = container
        self._pg_bounds = None
        if container:
            container.add_content(self)
        for child in self.interface.children:
            child._impl.container = container
        if container:
            self.refresh()
    B.Widget.container = property(_get_container, _set_container)
    return True


def device_info() -> list[tuple[str, str]]:
    import platform as _p
    import sqlite3
    import sys
    rows = [("Python", sys.version.split()[0]), ("sqlite threadsafety", str(sqlite3.threadsafety))]
    try:
        from android.os import Build
        import os
        rows = [("Device", f"{Build.MANUFACTURER} {Build.MODEL}"),
                ("Android", f"{Build.VERSION.RELEASE} (API {Build.VERSION.SDK_INT})"),
                ("ABI", str(Build.SUPPORTED_ABIS[0])),
                ("CPU cores", str(os.cpu_count()))] + rows
    except Exception:  # noqa: BLE001
        rows.insert(0, ("Platform", _p.platform()))
    return rows


def process_age_ms() -> float | None:
    """میلی‌ثانیه از آغاز فرایند برنامه (اندروید ۷+)."""
    try:
        from android.os import Process, SystemClock
        return float(SystemClock.uptimeMillis() - Process.getStartUptimeMillis())
    except Exception:  # noqa: BLE001
        return None
