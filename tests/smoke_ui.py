"""آزمون دود رابط کاربری: پنجره را می‌سازد، هر صفحه را باز می‌کند و از آن عکس می‌گیرد.

اجرا:  xvfb-run -a python3 tests/smoke_ui.py screenshots/
"""
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
os.environ.setdefault("GSK_RENDERER", "cairo")

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, GLib, Graphene, Gtk  # noqa: E402

import datetime as dt  # noqa: E402

from pargar.core.journal import Trade  # noqa: E402
from pargar.main import PargarApp  # noqa: E402
from pargar.ui import fonts  # noqa: E402

fonts.register_before_gtk()

try:
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
except Exception:  # noqa: BLE001
    pass

OUT = sys.argv[1] if len(sys.argv) > 1 else "screenshots"
os.makedirs(OUT, exist_ok=True)
errors = []
PERSIAN = re.compile("[\u0621-\u064a\u067e\u0686\u0698\u06a9\u06af\u06cc\u06c0]")
ALLOWED = {"فارسی (Persian)"}   # نام زبان فارسی در منوی زبان
RAW_KEY = re.compile(r"^[a-z_]+\.[a-z_.]+$")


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


def _texts(w, out):
    if isinstance(w, Gtk.Label):
        out.append(w.get_label() or "")
    if isinstance(w, Adw.PreferencesRow):
        out.append(w.get_title() or "")
    c = w.get_first_child()
    while c is not None:
        _texts(c, out)
        c = c.get_next_sibling()
    return out


def check_texts(win, where, lang):
    """متن ترجمه‌نشده یا کلید خام نباید دیده شود."""
    texts = _texts(win, [win.get_title() or ""])
    for tx in texts:
        if RAW_KEY.match(tx.strip()):
            errors.append(f"{where}: raw i18n key {tx!r}")
        if lang == "en" and PERSIAN.search(tx) and tx not in ALLOWED:
            errors.append(f"{where}: untranslated text {tx!r}")


def scroll_to(page, frac):
    sw = _find(page, Gtk.ScrolledWindow)
    if sw is None:
        errors.append("no scrolled window")
        return
    adj = sw.get_vadjustment()
    adj.set_value((adj.get_upper() - adj.get_page_size()) * frac)
    pump(0.3)


def scroll_to_widget(page, widget):
    """تا جایی پایین می‌رود که ویجت بالای صفحه باشد."""
    sw = _find(page, Gtk.ScrolledWindow)
    ok, pt = widget.compute_point(sw.get_child(), Graphene.Point().init(0, 0))
    if ok:
        adj = sw.get_vadjustment()
        adj.set_value(min(max(pt.y - 12, 0), adj.get_upper() - adj.get_page_size()))
    pump(0.3)


def apply(app, **kw):
    win = None
    for k, v in kw.items():
        win = app.apply_setting(k, v)
    win.set_default_size(1000, 900)
    pump(1.0)
    expect = Gtk.TextDirection.RTL if app.state_obj.lang == "fa" else Gtk.TextDirection.LTR
    if Gtk.Widget.get_default_direction() != expect:
        errors.append(f"wrong text direction for {kw}")
    return win


def strategy_preset(win, idx=5, n_legs=2, size=None):
    stack = win.stack
    stack.set_visible_child_name("strategy")
    sp = stack.get_child_by_name("strategy")
    sp.preset.set_selected(idx)
    pump(0.6)
    if len(sp.legs) != n_legs:
        errors.append(f"preset legs = {len(sp.legs)}")
    if size is not None and any(l.size != size for l in sp.legs):
        errors.append(f"preset sizes {[l.size for l in sp.legs]} != {size}")
    if sp.o_maxl.value.get_label() == "—" or sp.matrix is None:
        errors.append("strategy not computed")
    return sp


def _run(app):
    app._ensure_state()
    state = app.state_obj
    j = state.journal
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "ضهرم1043", "call", "buy", qty=5, price=26000, strike=120000, expiry=dt.date(2027, 1, 20)))
    j.add(Trade(d, "ضهرم1043", "call", "sell", qty=2, price=28600, strike=120000, expiry=dt.date(2027, 1, 20)))
    j.add(Trade(d, "طفولا1012", "put", "sell", qty=3, price=150, strike=700, expiry=dt.date(2027, 1, 20),
                exchange="ifb"))
    j.add(Trade(d, "AAPL 270115C200", "call", "buy", qty=3, price=7.45, size=100, strike=200,
                expiry=dt.date(2027, 1, 15), market="us"))
    j.add(Trade(d, "AAPL 270115C200", "call", "sell", qty=1, price=9.10, size=100, strike=200,
                expiry=dt.date(2027, 1, 15), market="us"))
    j.add(Trade(d, "SPY 270115P550", "put", "sell", qty=2, price=4.20, size=100, strike=550,
                expiry=dt.date(2027, 1, 15), market="us"))
    j.add(Trade(d, "BTC-29JAN27-100000-C", "call", "buy", qty=0.5, price=4200, size=1, strike=100000,
                expiry=dt.date(2027, 1, 29), market="crypto", spot=98000))
    win = apply(app, lang="fa", market="tse")
    stack = win.stack
    check_texts(win, "fa-tse-calc", "fa")
    shot(win, "1-calc")
    calc = stack.get_child_by_name("calc")
    calc.market.set_text("650")
    pump(0.2)
    shot(win, "1b-calc-iv")
    sp = strategy_preset(win, size=1000)
    shot(win, "2-strategy")
    for frac, nm in ((0.62, "2b-matrix"), (1.0, "2c-stats")):
        scroll_to(sp, frac)
        shot(win, nm)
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
    jp = stack.get_child_by_name("journal")
    jp.add_dialog()
    sp.edit_leg(0)
    pump(0.4)
    win.toast("test")
    pump(0.2)

    # --- انگلیسی و آمریکا
    win = apply(app, lang="en", market="us")
    stack = win.stack
    sp = strategy_preset(win, size=100)
    check_texts(win, "en-us-strategy", "en")
    shot(win, "7-en-us-strategy")
    scroll_to_widget(sp, sp.m_grid.get_ancestor(Adw.PreferencesGroup))
    shot(win, "7b-en-us-matrix")
    scroll_to(sp, 1.0)
    shot(win, "7c-en-us-stats")
    check_texts(win, "en-us-stats", "en")
    stack.set_visible_child_name("margin")
    mp = stack.get_child_by_name("margin")
    mp.kind.set_selected(1)
    mp.strike.set_text("95")
    mp.price.set_text("1.80")
    mp.long_strike.set_text("90")
    mp.long_price.set_text("0.75")
    pump(0.3)
    if not mp.o_sp_req.get_visible():
        errors.append("US spread margin not shown")
    check_texts(win, "en-us-margin", "en")
    scroll_to(mp, 1.0)
    shot(win, "8-en-us-margin")
    stack.set_visible_child_name("journal")
    check_texts(win, "en-us-journal", "en")
    shot(win, "8b-en-us-journal")
    stack.set_visible_child_name("calc")
    calc = stack.get_child_by_name("calc")
    calc.market.set_text("3.10")
    pump(0.3)
    scroll_to(calc, 0.55)
    shot(win, "8c-en-us-calc")
    stack.set_visible_child_name("fees")
    check_texts(win, "en-us-fees", "en")
    shot(win, "8d-en-us-fees")
    sp = stack.get_child_by_name("strategy")
    sp.edit_leg(0)
    pump(0.4)
    check_texts(win, "en-us-leg-dialog", "en")

    # --- انگلیسی و رمزارز
    win = apply(app, market="crypto")
    stack = win.stack
    stack.set_visible_child_name("calc")
    calc = stack.get_child_by_name("calc")
    calc.market.set_text("4300")
    pump(0.3)
    check_texts(win, "en-crypto-calc", "en")
    scroll_to(calc, 0.45)
    shot(win, "9-en-crypto-calc")
    stack.set_visible_child_name("margin")
    check_texts(win, "en-crypto-margin", "en")
    scroll_to(stack.get_child_by_name("margin"), 1.0)
    shot(win, "9b-en-crypto-margin")
    stack.set_visible_child_name("journal")
    jp = stack.get_child_by_name("journal")
    jp.add_dialog()
    pump(0.4)
    check_texts(win, "en-crypto-journal-dialog", "en")

    # --- فارسی و رمزارز
    win = apply(app, lang="fa")
    sp = strategy_preset(win, size=1)
    check_texts(win, "fa-crypto-strategy", "fa")
    shot(win, "10-fa-crypto-strategy")
    scroll_to_widget(sp, sp.m_grid.get_ancestor(Adw.PreferencesGroup))
    shot(win, "10b-fa-crypto-matrix")

    # --- بورس تهران با نمایش دلاری
    win = apply(app, market="tse", display_ccy="USD")
    sp = strategy_preset(win, size=1000)
    shot(win, "11-fa-tse-usd-strategy")
    win = apply(app, lang="en")
    win.stack.set_visible_child_name("journal")
    pump(0.3)
    shot(win, "12-en-tse-usd-journal")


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
    print("ERRORS:", ascii(errors))
    sys.exit(1)
print("UI smoke OK")
