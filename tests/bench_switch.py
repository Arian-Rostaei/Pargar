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


def pump(seconds, until=None):
    """رویدادها را پردازش می‌کند؛ زمان مشغول بودن کل و طولانی‌ترین گیر (یک دور حلقه) را برمی‌گرداند."""
    ctx = GLib.MainContext.default()
    t_start = time.perf_counter()
    end = t_start + seconds
    busy, stall = 0.0, 0.0
    while time.perf_counter() < end:
        t0 = time.perf_counter()
        if ctx.iteration(False):
            d = time.perf_counter() - t0
            busy += d
            stall = max(stall, d)
        else:
            time.sleep(0.002)
    return busy, stall


def run(app):
    pump(2.5)
    rows = []
    for key, val in STEPS:
        win = app.props.active_window
        painted = []
        clock = win.get_frame_clock()
        hid = clock.connect("after-paint", lambda *_: painted.append(time.perf_counter()))
        t0 = time.perf_counter()
        # همان مسیری که کاربر از منو یا فهرست بالا می‌رود
        app.activate_action({"display_ccy": "ccy"}.get(key, key), GLib.Variant.new_string(val))
        sync = time.perf_counter() - t0
        busy, stall = pump(2.5)
        clock.disconnect(hid)
        first = (painted[0] - t0) * 1000 if painted else float("nan")
        rows.append((f"{key}={val}", sync * 1000, first, max(stall, sync) * 1000, (sync + busy) * 1000))
    print(f"{'switch':22s} {'sync ms':>8s} {'1st paint':>9s} {'max stall':>9s} {'busy ms':>8s}")
    for r in rows:
        print(f"{r[0]:22s} {r[1]:8.0f} {r[2]:9.0f} {r[3]:9.0f} {r[4]:8.0f}")
    print("1st paint = first frame drawn after the switch; max stall = longest single freeze "
          "of the UI loop; busy = all work incl. building other pages in idle time")
    app.quit()


app = PargarApp()
app.connect("activate", lambda a: GLib.timeout_add(300, lambda: (run(a), False)[1]))
app.run([])
