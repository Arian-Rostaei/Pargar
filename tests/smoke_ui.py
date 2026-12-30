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

from pargar.core import markets as MK  # noqa: E402
from pargar.core import strategy as ST  # noqa: E402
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
    # محاسبه‌های در انتظار تایپ (debounce) همین حالا انجام شوند، مثل زدن Enter
    from pargar.debounce import flush_all
    flush_all()
    ctx = GLib.MainContext.default()
    end = time.time() + seconds
    while time.time() < end:
        ctx.iteration(False)
        time.sleep(0.01)


def shot(win, name):
    pump()
    node = None
    for _ in range(4):
        # در ویندوز گاهی یک قاب خالی می‌آید؛ چند بار دوباره تلاش می‌کنیم
        w, h = win.get_width(), win.get_height()
        paintable = Gtk.WidgetPaintable.new(win)
        snap = Gtk.Snapshot()
        paintable.snapshot(snap, w, h)
        node = snap.to_node()
        if node is not None:
            break
        win.queue_draw()
        pump(0.5)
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
        # دادهٔ کاربر (مثل نماد) با نشانهٔ جهت محصور است و ترجمه نمی‌شود
        tx = re.sub("[\u200e\u200f][^\u200e\u200f]*[\u200e\u200f]", "", tx)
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
    # مثل کاربر: گفت‌وگوهای باز (که پنجره را قفل می‌کنند) پیش از عوض کردن تنظیمات بسته شوند
    cur = app.props.active_window
    for _ in range(8):
        dlg = cur.get_visible_dialog() if cur is not None and hasattr(cur, "get_visible_dialog") else None
        if dlg is None:
            break
        dlg.close()
        pump(0.5)
    win = None
    for k, v in kw.items():
        win = app.apply_setting(k, v)
    win.set_default_size(1000, 900)
    pump(1.0)
    expect = Gtk.TextDirection.RTL if app.state_obj.lang == "fa" else Gtk.TextDirection.LTR
    if Gtk.Widget.get_default_direction() != expect:
        errors.append(f"wrong text direction for {kw}")
    return win


def preset_index(name):
    return list(ST.PRESETS).index(name) + 1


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
    if os.environ.get("PARGAR_SMOKE_ONLY") == "fx":
        # اجرای کوتاه فقط برای نرخ روز (هنگام توسعه)
        return _run_v041(app)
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
    scroll_to_widget(sp, sp.m_grid.get_ancestor(Adw.PreferencesGroup))
    shot(win, "2b-matrix")
    scroll_to_widget(sp, sp.o_net.get_ancestor(Adw.PreferencesGroup))
    shot(win, "2c-stats")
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
    _run_v04(app)


def visit_all(win, where, lang):
    for name in ("calc", "strategy", "journal", "margin", "fees", "tools"):
        win.stack.set_visible_child_name(name)
        pump(0.15)
    check_texts(win, where, lang)


def _run_v04(app):
    state = app.state_obj
    j = state.journal
    # --- همهٔ بازارها و محصول‌ها: هر صفحه ساخته شود و متن ترجمه‌نشده نداشته باشد
    win = apply(app, lang="en", display_ccy="EUR")
    app.state_obj.display_ccy_set = None
    for key in MK.KEYS:
        for prod in MK.PRODUCTS[key]:
            win = apply(app, market=key, product=prod)
            if win.app_state.product != prod:
                errors.append(f"product not applied {key}/{prod}")
            spec = MK.product(key, prod)
            sp = strategy_preset(win, idx=preset_index("bull_call_spread"), size=spec.size)
            visit_all(win, f"en-{key}-{prod}", "en")
            ms = win.stack.get_child_by_name("margin")
            if ms.us_like and not ms.index:
                ms.coverage.set_selected(1)
                pump(0.1)
                if not ms.o_cov_req.get_visible():
                    errors.append(f"covered margin not shown {key}")
    win.set_default_size(1000, 900)

    # --- انگلیسی، یورکس، شاخص یورو استاکس
    win = apply(app, market="eurex", product="oesx")
    sp = strategy_preset(win, idx=preset_index("iron_condor"), n_legs=4, size=10)
    check_texts(win, "en-eurex-oesx", "en")
    shot(win, "13-en-eurex-oesx-strategy")
    scroll_to_widget(sp, sp.m_grid.get_ancestor(Adw.PreferencesGroup))
    shot(win, "13b-en-eurex-oesx-matrix")
    win.stack.set_visible_child_name("fees")
    fp = win.stack.get_child_by_name("fees")
    fp.fees_exp.set_expanded(True)
    pump(0.3)
    scroll_to_widget(fp, fp.fees_exp)
    shot(win, "13c-en-eurex-fees")
    win.stack.set_visible_child_name("margin")
    shot(win, "13d-en-eurex-margin")

    # --- ذخیره و باز کردن استراتژی، ارسال به دفتر
    win.stack.set_visible_child_name("strategy")
    sp = win.stack.get_child_by_name("strategy")
    j.save_strategy("Iron condor Dec", "eurex", "oesx", sp._snapshot())
    sp.set_legs([])
    sp.open_dialog()
    pump(0.4)
    check_texts(win, "en-strategy-open-dialog", "en")
    shot(win, "13e-en-saved-strategies")
    sp._dialog.close()
    pump(0.2)
    rows = j.strategies("eurex", "oesx")
    sp.apply_snapshot(j.load_strategy(rows[0]["id"]))
    pump(0.3)
    if len(sp.legs) != 4:
        errors.append("saved strategy not restored")
    n = sp.send_to_journal("OESX")
    if n != 4 or len(j.trades("eurex")) < 4:
        errors.append("send to journal failed")
    win.stack.set_visible_child_name("journal")
    pump(0.3)
    check_texts(win, "en-eurex-journal", "en")
    shot(win, "13f-en-eurex-journal")

    # --- ورود CSV
    jp = win.stack.get_child_by_name("journal")
    import tempfile as _tf
    csv_path = os.path.join(_tf.mkdtemp(), "t.csv")
    j.export_csv(csv_path)
    before = len(j.trades())
    jp.import_path(csv_path)
    pump(0.3)
    if len(j.trades()) != 2 * before:
        errors.append("csv import failed")

    # --- انگلیسی، توکیو، ماشین‌حساب نیکی ۲۲۵
    win = apply(app, market="jpx", product="n225")
    calc = win.stack.get_child_by_name("calc")
    win.stack.set_visible_child_name("calc")
    calc.market.set_text("1150")
    pump(0.3)
    check_texts(win, "en-jpx-calc", "en")
    shot(win, "15-en-jpx-calc")
    scroll_to(calc, 1.0)
    shot(win, "15b-en-jpx-calc-greeks")

    # --- انگلیسی، اسپرد تقویمی (آمریکا)
    win = apply(app, market="us")
    sp = strategy_preset(win, idx=preset_index("call_calendar"), size=100)
    if not ST.multi_expiry(sp.legs, 30):
        errors.append("calendar legs share an expiry")
    check_texts(win, "en-calendar", "en")
    shot(win, "16-en-calendar")
    scroll_to_widget(sp, sp.chart_group)
    shot(win, "16b-en-calendar-chart")
    sp.edit_leg(1)
    pump(0.4)
    check_texts(win, "en-calendar-leg-dialog", "en")
    shot(win, "16c-en-calendar-leg")

    # --- لندن (پنس)
    win = apply(app, market="lse", product="stock")
    sp = strategy_preset(win, idx=preset_index("covered_call"), size=1000)
    check_texts(win, "en-lse", "en")
    shot(win, "21-en-lse-strategy")

    # --- ابزارها (انگلیسی)
    win = apply(app, market="us")
    sp = strategy_preset(win, idx=preset_index("iron_condor"), n_legs=4, size=100)
    win.stack.set_visible_child_name("tools")
    tp = win.stack.get_child_by_name("tools")
    import datetime as _dt
    for i, v in enumerate([22, 25, 31, 28, 35, 40, 19, 27]):
        j.log_iv("AAPL", _dt.date.today() - _dt.timedelta(days=i + 1), v)
    tp.ivr_sym.set_text("AAPL")
    pump(0.3)
    if tp.o_ivr_pctl.value.get_label() == "—":
        errors.append("iv percentile missing")
    check_texts(win, "en-tools-ivr", "en")
    shot(win, "19-en-tools-ivr")
    tp.select("hv")
    tp.hv_text.get_buffer().set_text("101.2, 102.5 100.9\n103.4; 104.1 102.8 105.0 104.4 106.2 105.1")
    pump(0.3)
    tp.use_hv()
    pump(0.2)
    if win.stack.get_child_by_name("calc").vol.get_text() == "25":
        errors.append("HV not copied to volatility")
    check_texts(win, "en-tools-hv", "en")
    shot(win, "19b-en-tools-hv")
    for k in ("size", "prob", "parity", "early", "roll"):
        tp.select(k)
        pump(0.25)
        check_texts(win, "en-tools-" + k, "en")
    tp.select("size")
    pump(0.2)
    if tp.o_sz_sets.value.get_label() == "—":
        errors.append("position sizing not computed")
    shot(win, "19c-en-tools-size")
    tp.select("roll")
    pump(0.2)
    shot(win, "19d-en-tools-roll")

    # --- فارسی، هند (نیفتی)
    win = apply(app, lang="fa", market="nse", product="nifty")
    sp = strategy_preset(win, idx=preset_index("short_strangle"), size=65)
    check_texts(win, "fa-nse", "fa")
    shot(win, "14-fa-nse-strategy")
    win.stack.set_visible_child_name("fees")
    shot(win, "14b-fa-nse-fees")

    # --- فارسی، «اگر چه می‌شد»
    win.stack.set_visible_child_name("strategy")
    sp = win.stack.get_child_by_name("strategy")
    sp.w_days.set_value(10)
    sp.w_iv.set_value(5)
    sp.w_spot.set_value(-3)
    pump(0.5)
    if sp.o_whatif.value.get_label() == "—":
        errors.append("what-if not computed")
    scroll_to_widget(sp, sp.chart_group)
    shot(win, "17-fa-whatif")
    scroll_to_widget(sp, sp.g_grid.get_ancestor(Adw.PreferencesGroup))
    shot(win, "17b-fa-greeks")
    win.stack.set_visible_child_name("tools")
    tp = win.stack.get_child_by_name("tools")
    tp.select("parity")
    pump(0.3)
    shot(win, "20-fa-tools-parity")

    # --- حالت تیره
    win = apply(app, theme="dark", lang="en", market="eurex", product="odax")
    if not Adw.StyleManager.get_default().get_dark():
        errors.append("dark mode not applied")
    sp = strategy_preset(win, idx=preset_index("long_straddle"), size=5)
    shot(win, "18-en-dark-strategy")
    scroll_to_widget(sp, sp.m_grid.get_ancestor(Adw.PreferencesGroup))
    shot(win, "18b-en-dark-matrix")
    win = apply(app, lang="fa", market="tse")
    sp = strategy_preset(win, size=1000)
    shot(win, "18c-fa-dark-strategy")
    win = apply(app, theme="light")
    if Adw.StyleManager.get_default().get_dark():
        errors.append("light mode not applied")
    _run_v041(app)


def _fx_check(win, page, where, typed, lang):
    """ردیف نرخ روز باید دیده شود و نوشتن نرخ، نتیجه را همان لحظه عوض کند."""
    fx = getattr(page, "fx", None)
    if fx is None or not fx.get_visible():
        errors.append(f"{where}: no rate field")
        return None
    out = page.o_maxl if hasattr(page, "o_maxl") else page.o_price
    before = out.value.get_label()
    fx.entry.set_text(typed)
    pump(0.4)
    if out.value.get_label() == before:
        errors.append(f"{where}: result did not follow the typed rate ({before})")
    if fx.uses != "direct" or fx._warn_shown:
        errors.append(f"{where}: rate status not updated ({fx.uses})")
    check_texts(win, where, lang)
    return fx


def _run_v041(app):
    st = app.state_obj
    # --- فارسی، فرانکفورت (داکس)، نمایش به ریال: نرخ روز یورو به ریال
    win = apply(app, lang="fa", market="eurex", product="odax", display_ccy="IRR")
    sp = strategy_preset(win, idx=preset_index("long_straddle"), size=5)
    fx = sp.fx
    if fx is None or fx.base != "EUR" or fx.quote != "IRR":
        errors.append("fa-eurex-irr: wrong rate pair")
    elif not fx._warn_shown or fx.uses != "via_usd":
        errors.append("fa-eurex-irr: placeholder/via-USD not shown")
    shot(win, "22a-fa-eurex-irr-placeholder")
    _fx_check(win, sp, "fa-eurex-irr-strategy", "۱۴۵۰۰۰۰", "fa")
    if st.pairs.get("EUR/IRR") != 1_450_000:
        errors.append(f"EUR/IRR not saved: {st.pairs}")
    shot(win, "22-fa-eurex-irr-strategy")
    scroll_to_widget(sp, sp.chart_group)
    shot(win, "22b-fa-eurex-irr-chart")
    win.stack.set_visible_child_name("calc")
    calc = win.stack.get_child_by_name("calc")
    pump(0.3)
    if calc.fx is None or "۱٬۴۵۰٬۰۰۰" not in calc.fx.entry.get_text():
        errors.append(f"calc rate not refreshed: {calc.fx and calc.fx.entry.get_text()!r}")
    for name in ("margin", "journal"):
        win.stack.set_visible_child_name(name)
        pump(0.2)
        if getattr(win.stack.get_child_by_name(name), "fx", None) is None:
            errors.append(f"no rate field on {name}")
    win.stack.set_visible_child_name("fees")
    fp = win.stack.get_child_by_name("fees")
    fp.direct_exp.set_expanded(True)
    pump(0.3)
    scroll_to_widget(fp, fp.rates_exp)
    check_texts(win, "fa-eurex-irr-fees", "fa")
    shot(win, "22c-fa-eurex-irr-fees")

    # --- انگلیسی، توکیو، نمایش به دلار: ماشین‌حساب
    win = apply(app, lang="en", market="jpx", product="n225", display_ccy="USD")
    win.stack.set_visible_child_name("calc")
    calc = win.stack.get_child_by_name("calc")
    calc.market.set_text("1150")
    pump(0.3)
    if calc.fx is None or (calc.fx.base, calc.fx.quote) != ("USD", "JPY"):
        errors.append("en-jpx-usd: wrong rate pair")
    _fx_check(win, calc, "en-jpx-usd-calc", "150", "en")
    if abs(st.rates["JPY"] - 1 / 150) > 1e-12:
        errors.append(f"JPY rate not saved: {st.rates['JPY']}")
    shot(win, "23-en-jpx-usd-calc")
    # بازار و نمایش یکسان: ردیف نرخ نیست
    win = apply(app, display_ccy="JPY")
    if win.stack.get_child_by_name("calc").fx is not None:
        errors.append("rate field shown for same currency")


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
