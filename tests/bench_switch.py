"""سنجش زمان عوض کردن بازار، واحد پول و زبان در برنامهٔ رومیزی (GTK).

اجرا:  xvfb-run -a python3 tests/bench_switch.py
برای هر تغییر: زمان مشغول بودن حلقهٔ رابط تا آرام شدن (ms) و زمان کل تا رسم.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ.setdefault("GSK_RENDERER", "cairo")

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import GLib  # noqa: E402

from pargar.main import PargarApp  # noqa: E402

STEPS = [("market", "us"), ("market", "eurex"), ("display_ccy", "USD"), ("display_ccy", "IRR"),
         ("lang", "en"), ("lang", "fa"), ("market", "tse")]


def pump(seconds):
    """رویدادها را پردازش می‌کند؛ زمان مشغول بودن و زمان آخرین کار را برمی‌گرداند."""
    ctx = GLib.MainContext.default()
    t_start = time.perf_counter()
    end = t_start + seconds
    busy, last = 0.0, 0.0
    while time.perf_counter() < end:
        t0 = time.perf_counter()
        if ctx.iteration(False):
            busy += time.perf_counter() - t0
            last = time.perf_counter() - t_start
        else:
            time.sleep(0.002)
    return busy, last


def run(app):
    pump(1.5)
    rows = []
    for key, val in STEPS:
        win = app.props.active_window
        t0 = time.perf_counter()
        # همان مسیری که کاربر از منو یا فهرست بالا می‌رود
        app.activate_action({"display_ccy": "ccy"}.get(key, key), GLib.Variant.new_string(val))
        sync = time.perf_counter() - t0
        busy, last = pump(2.0)
        page = getattr(app.props.active_window, "stack", None)
        rows.append((f"{key}={val}", sync * 1000, (sync + busy) * 1000, (sync + last) * 1000))
        del win, page
    print(f"{'switch':22s} {'sync ms':>8s} {'busy ms':>8s} {'settled ms':>10s}")
    for r in rows:
        print(f"{r[0]:22s} {r[1]:8.0f} {r[2]:8.0f} {r[3]:10.0f}")
    app.quit()


app = PargarApp()
app.connect("activate", lambda a: GLib.timeout_add(300, lambda: (run(a), False)[1]))
app.run([])
