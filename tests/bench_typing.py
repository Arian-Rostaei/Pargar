"""سنجش تأخیر تایپ: زمان هر کلید در خانه‌های عددی چند صفحه (برای پیدا کردن کندی).

اجرا:  xvfb-run -a python3 tests/bench_typing.py
خروجی: میانگین و بیشینهٔ زمانی که حلقهٔ رابط برای هر کلید مشغول است (ms)
و زمان یک محاسبهٔ کامل پس از توقف تایپ.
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
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from pargar import fmt, i18n  # noqa: E402
from pargar.core import strategy as ST  # noqa: E402
from pargar.state import AppState  # noqa: E402
from pargar.ui.pages import CalcPage, MarginPage  # noqa: E402
from pargar.ui.strategy_page import StrategyPage  # noqa: E402

KEY_GAP = 0.08      # فاصلهٔ دو کلید برای تایپ سریع (۸۰ میلی‌ثانیه)


def busy_pump(seconds):
    """رویدادها را تا seconds پردازش می‌کند و زمان مشغول بودن حلقه را برمی‌گرداند."""
    ctx = GLib.MainContext.default()
    end = time.perf_counter() + seconds
    busy = 0.0
    while time.perf_counter() < end:
        t0 = time.perf_counter()
        did = ctx.iteration(False)
        if did:
            busy += time.perf_counter() - t0
        else:
            time.sleep(0.002)
    return busy


class FakeWin:
    def toast(self, *_):
        pass


def setup(lang, market, product=None, display=None):
    st = AppState(os.path.join(tempfile.mkdtemp(), "j.db"))
    st.lang = lang
    st.market_key = market
    if product:
        st.products[market] = product
    st.display_ccy_set = display
    i18n.set_lang(lang)
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if lang == "fa" else Gtk.TextDirection.LTR)
    from pargar.core import markets as MK
    spec = MK.product(st.market_key, st.product)
    fmt.configure(st.market_key, spec.ccy, st.display_ccy, st.usd_irr, st.rates, st.product, spec.index,
                  pairs=st.pairs)
    return st


def type_into(row, text, win):
    """یک عدد را کلید به کلید می‌نویسد؛ زمان هر کلید (پردازش هم‌زمان + رویدادهای بعدی)."""
    per = []
    row.set_text("")
    busy_pump(0.4)
    for i in range(1, len(text) + 1):
        t0 = time.perf_counter()
        row.set_text(text[:i])
        sync = time.perf_counter() - t0
        per.append(sync + busy_pump(KEY_GAP))
    settle = busy_pump(0.6)
    return per, settle


def bench(name, make_page, field, text):
    win = Adw.ApplicationWindow(application=APP)
    win.set_default_size(900, 900)
    page = make_page(win)
    win.set_content(page)
    win.present()
    busy_pump(0.8)
    row = getattr(page, field)
    per, settle = type_into(row, text, win)
    ms = [x * 1000 for x in per]
    res = dict(name=name, keys=len(ms), avg=sum(ms) / len(ms), max=max(ms), total=sum(ms) + settle * 1000,
               settle=settle * 1000)
    win.destroy()
    busy_pump(0.2)
    return res


def run(_app):
    results = []
    # ۱) ماشین‌حساب تهران (فارسی)
    st = setup("fa", "tse")
    results.append(bench("Calculator fa Tehran (spot)", lambda w: CalcPage(st), "spot", "12500"))
    # ۲) اختیار آمریکایی (درخت دوجمله‌ای)
    st = setup("en", "us")
    results.append(bench("Calculator en US American (spot)", lambda w: CalcPage(st), "spot", "105.25"))

    # ۳) استراتژی چهارپایه (آیرون کاندور) آمریکا
    def strat(w, st=None):
        st = setup("en", "us")
        p = StrategyPage(st, FakeWin())
        mk = st.market()
        p.set_legs(ST.build_preset("iron_condor", 100, 30, 0.04, 0.25, mk))
        return p
    results.append(bench("Strategy en US iron condor 4 legs (spot)", strat, "spot", "102.5"))

    def strat_t(w):
        st = setup("fa", "tse")
        p = StrategyPage(st, FakeWin())
        p.set_legs(ST.build_preset("iron_condor", 10000, 30, 0.3, 0.4, st.market()))
        return p
    results.append(bench("Strategy fa Tehran iron condor 4 legs (spot)", strat_t, "spot", "10500"))
    st = setup("fa", "eurex", "stock", "IRR")
    results.append(bench("Calculator fa Frankfurt in rial (spot)", lambda w: CalcPage(st), "spot", "102.5"))
    st = setup("en", "us")
    results.append(bench("Margin en US (spot)", lambda w: MarginPage(st), "spot", "105.25"))
    print(f"{'case':48s} {'keys':>4s} {'avg ms/key':>11s} {'max ms':>8s} {'after pause':>11s} {'total ms':>9s}")
    for r in results:
        print(f"{r['name']:48s} {r['keys']:4d} {r['avg']:11.1f} {r['max']:8.1f} {r['settle']:11.1f} {r['total']:9.1f}")
    APP.quit()


APP = Adw.Application(application_id="io.github.Arian_Rostaei.PargarBench")
APP.connect("activate", lambda a: (a.hold(), GLib.idle_add(lambda: (run(a), False)[1])))
APP.run([])
