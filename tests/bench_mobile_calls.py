"""شمارش کارهای رابط نسخهٔ اندروید روی پشتیبان آزمایشی Toga (toga-dummy).

هر فراخوانی پشتیبان (ساختن ویجت، set_bounds، تنظیم متن/فونت/رنگ...) در اندروید دست‌کم یک
گذر از JNI است و روی گوشی واقعی گران است؛ این اسکریپت تعداد آن‌ها و زمان پایتونی هر گام را
برای ساختن هر زبانه، رفتن دوباره به زبانه، محاسبهٔ دوباره و عوض کردن بازار گزارش می‌کند.

اجرا:  TOGA_BACKEND=toga_dummy python tests/bench_mobile_calls.py
"""
import asyncio
import collections
import os
import sys
import tempfile
import time

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "android", "src"))
os.environ.setdefault("TOGA_BACKEND", "toga_dummy")
os.environ["HOME"] = tempfile.mkdtemp()

import toga  # noqa: E402,F401
from toga_dummy import utils as DU  # noqa: E402

from pargar.i18n import t  # noqa: E402
from pargar.debounce import flush_all  # noqa: E402
from pargar_mobile import app as A  # noqa: E402

COUNT = collections.Counter()
_orig = {}
for name in ("_action", "_set_value", "_get_value"):
    _orig[name] = getattr(DU.LoggedObject, name)

    def wrap(self, what, *a, _n=name, **kw):
        if _n == "_action":
            COUNT["create" if str(what).startswith("create") else str(what)] += 1
        else:
            COUNT[_n[1:4] + " " + str(what)] += 1
        COUNT["_total"] += 1
        return _orig[_n](self, what, *a, **kw)
    setattr(DU.LoggedObject, name, wrap)


# set_bounds تکراری در نسخهٔ اندروید فرستاده نمی‌شود (perf.install_android)؛ اینجا همان را شبیه‌سازی
# می‌کنیم تا «sent» برآورد گذرهای واقعی JNI باشد. (نسخه‌های پیش از ۰٫۵٫۲ همه را می‌فرستادند.)
from toga_dummy.widgets import base as DB  # noqa: E402
_orig_sb = DB.Widget.set_bounds
SKIP = hasattr(A, "perf")


def _sb(self, x, y, w, h):
    COUNT["set_bounds_raw"] += 1
    key = (x, y, w, h, id(self.container))
    if SKIP and getattr(self, "_pg_b", None) == key:
        return
    self._pg_b = key
    _orig_sb(self, x, y, w, h)


DB.Widget.set_bounds = _sb


def snap():
    c = dict(COUNT)
    COUNT.clear()
    return c


def row(label, ms, c):
    widgets = c.get("create", 0)
    bounds = c.get("set bounds", 0)
    total = c.get("_total", 0)
    raw = c.get("set_bounds_raw", 0)
    print(f"{label:30s} {ms:7.1f} ms  widgets={widgets:4d}  layout_set_bounds={raw:6d}  sent={bounds:6d}  "
          f"backend_calls={total:6d}", flush=True)
    return dict(step=label, ms=round(ms, 1), widgets=widgets, set_bounds=bounds, calls=total)


def main():
    t0 = time.perf_counter()
    app = A.main()
    loop = app.loop
    out = []

    async def settle():
        for _ in range(400):
            await asyncio.sleep(0.005)
            if not getattr(app, "_pending", 0):
                break
        await asyncio.sleep(0.02)

    async def drive():
        # ساختن پس‌زمینه خاموش، تا هزینهٔ نخستین باز شدن هر زبانه جدا دیده شود
        app._bg_ok_at = 1e18
        await settle()
        out.append(row("startup (calc)", (time.perf_counter() - t0) * 1000, snap()))
        for n in ("strategy", "margin", "fees", "journal", "calc", "strategy"):
            s = time.perf_counter()
            app.tabs.current_tab = app.tab_order.index(n)
            await settle()
            out.append(row(f"tab -> {n}", (time.perf_counter() - s) * 1000, snap()))
        if hasattr(app, "_bg_ok_at"):
            # ساختن دوبارهٔ همهٔ صفحه‌ها پس از عوض شدن بازار، در پس‌زمینه
            app._bg_ok_at = 0
        sp = app.pages["strategy"]
        names = list(A.L.strategy.PRESETS)
        s = time.perf_counter()
        sp.set_legs(A.L.build_preset(app.st, sp.form.values(), names.index("iron_condor")))
        flush_all()
        await settle()
        out.append(row("strategy preset iron condor", (time.perf_counter() - s) * 1000, snap()))
        for v in ("10100", "10250"):
            s = time.perf_counter()
            sp.form.inputs["spot"].value = v
            flush_all()
            await settle()
            out.append(row(f"strategy recalc spot={v}", (time.perf_counter() - s) * 1000, snap()))
        s = time.perf_counter()
        app.m_sel.value = t("market.us")
        await settle()
        out.append(row("market -> us (strategy open)", (time.perf_counter() - s) * 1000, snap()))
        s = time.perf_counter()
        app.tabs.current_tab = app.tab_order.index("calc")
        await settle()
        out.append(row("tab -> calc (after switch)", (time.perf_counter() - s) * 1000, snap()))

    loop.run_until_complete(drive())
    return out


if __name__ == "__main__":
    main()
