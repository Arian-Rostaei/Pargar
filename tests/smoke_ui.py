"""آزمون دود رابط کاربری: پنجره را می‌سازد، هر صفحه را باز می‌کند و از آن عکس می‌گیرد.

اجرا:  xvfb-run -a python3 tests/smoke_ui.py screenshots/
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
os.environ.setdefault("GSK_RENDERER", "cairo")

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import GLib, Gtk  # noqa: E402

import datetime as dt  # noqa: E402

from pargar.core.journal import Trade  # noqa: E402
from pargar.main import AppState, PargarApp  # noqa: E402
from pargar.ui.window import MainWindow  # noqa: E402
from pargar.ui import fonts  # noqa: E402

fonts.register_before_gtk()

OUT = sys.argv[1] if len(sys.argv) > 1 else "screenshots"
os.makedirs(OUT, exist_ok=True)
errors = []


def pump(seconds=0.6):
    ctx = GLib.MainContext.default()
    end = time.time() + seconds
    while time.time() < end:
        ctx.iteration(False)
        time.sleep(0.01)


def shot(win, name):
    pump()
    w, h = win.get_width(), win.get_height()
    paintable = Gtk.WidgetPaintable.new(win)
    snap = Gtk.Snapshot()
    paintable.snapshot(snap, w, h)
    node = snap.to_node()
    if node is None:
        errors.append(f"no render node for {name}")
        return
    tex = win.get_renderer().render_texture(node, None)
    tex.save_to_png(os.path.join(OUT, f"{name}.png"))
    print("saved", name, w, h)


def _find(w, cls):
    c = w.get_first_child()
    while c is not None:
        if isinstance(c, cls):
            return c
        r = _find(c, cls)
        if r is not None:
            return r
        c = c.get_next_sibling()
    return None


def _run(app):
    state = AppState()
    j = state.journal
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "ضهرم1043", "call", "buy", qty=5, price=26000, strike=120000, expiry=dt.date(2027, 1, 20)))
    j.add(Trade(d, "ضهرم1043", "call", "sell", qty=2, price=28600, strike=120000, expiry=dt.date(2027, 1, 20)))
    j.add(Trade(d, "طفولا1012", "put", "sell", qty=3, price=150, strike=700, expiry=dt.date(2027, 1, 20)))
    win = MainWindow(app, state)
    win.set_default_size(1000, 900)
    win.present()
    pump(1.0)
    stack = win.stack
    shot(win, "1-calc")
    calc = stack.get_child_by_name("calc")
    calc.market.set_text("650")
    pump(0.2)
    shot(win, "1b-calc-iv")
    stack.set_visible_child_name("strategy")
    sp = stack.get_child_by_name("strategy")
    sp.preset.set_selected(5)   # اسپرد صعودی کال
    pump(0.3)
    if len(sp.legs) != 2:
        errors.append(f"preset legs = {len(sp.legs)}")
    shot(win, "2-strategy")
    # پایین صفحهٔ استراتژی: ماتریس و آمار
    sw = _find(sp, Gtk.ScrolledWindow)
    if sw is None:
        errors.append("no scrolled window in strategy page")
    else:
        adj = sw.get_vadjustment()
        for frac, nm in ((0.62, "2b-matrix"), (1.0, "2c-stats")):
            adj.set_value((adj.get_upper() - adj.get_page_size()) * frac)
            pump(0.3)
            shot(win, nm)
        adj.set_value(0)
    if sp.matrix is None or len(sp.matrix.values) != 9:
        errors.append("matrix not built")
    stack.set_visible_child_name("journal")
    shot(win, "3-journal")
    stack.set_visible_child_name("margin")
    shot(win, "4-margin")
    stack.set_visible_child_name("fees")
    shot(win, "5-fees")
    # پنجرهٔ باریک (حالت موبایل)
    win.set_default_size(400, 800)
    stack.set_visible_child_name("strategy")
    pump(1.0)
    shot(win, "6-narrow")
    # دیالوگ‌ها ساخته شوند
    jp = stack.get_child_by_name("journal")
    jp.add_dialog()
    sp.edit_leg(0)
    pump(0.4)
    win.toast("test")


def run(app):
    try:
        _run(app)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        errors.append(repr(e))
    finally:
        app.release()
        app.quit()


class TestApp(PargarApp):
    def do_activate(self):
        self.hold()
        GLib.idle_add(lambda: (run(self), False)[1])


app = TestApp()


def excepthook(t, v, tb):
    import traceback
    traceback.print_exception(t, v, tb)
    errors.append(repr(v))


sys.excepthook = excepthook
app.run([])
if errors:
    print("ERRORS:", errors)
    sys.exit(1)
print("UI smoke OK")
