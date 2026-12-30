"""آزمون دود رابط اندروید روی پشتیبان آزمایشی Toga (toga-dummy): ساختن برنامه، عوض کردن
بازار/واحد پول/زبان/زبانه بدون خطا، و زمان هر تغییر (بخش پایتونی، بدون رسم واقعی).

اجرا:  TOGA_BACKEND=toga_dummy python tests/smoke_mobile_dummy.py
"""
import asyncio
import os
import sys
import tempfile
import time

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "android", "src"))
os.environ.setdefault("TOGA_BACKEND", "toga_dummy")
os.environ["HOME"] = tempfile.mkdtemp()

import toga  # noqa: E402

from pargar.core import markets as MK  # noqa: E402
from pargar.debounce import flush_all  # noqa: E402
from pargar.i18n import t  # noqa: E402
from pargar_mobile import app as A  # noqa: E402

errors = []


def main():
    app = A.main()
    loop = app.loop

    async def idle(limit=5.0):
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < limit:
            await asyncio.sleep(0.02)
            if not app._pending and set(app.pages) == set(A.PAGES):
                return
        errors.append(f"pages not all built in background: {sorted(app.pages)}")

    async def drive():
        await asyncio.sleep(0.05)
        if "calc" not in app.pages:
            errors.append("calc not built at startup")
        # بقیهٔ زبانه‌ها در زمان بیکاری ساخته می‌شوند
        await idle()
        before = dict(app.pages)
        for n in A.PAGES:
            app.tabs.current_tab = app.tab_order.index(n)
            await asyncio.sleep(0.02)
        if any(app.pages[n] is not before[n] for n in A.PAGES):
            errors.append("tab switch rebuilt a page")
        app.tabs.current_tab = app.tab_order.index("calc")
        await asyncio.sleep(0.05)
        rows = []
        for kind, val in [("market", "us"), ("market", "eurex"), ("ccy", "USD"), ("ccy", "IRR"),
                          ("lang", "en"), ("tab", "strategy"), ("market", "jpx"), ("lang", "fa"),
                          ("tab", "journal"), ("market", "tse")]:
            t0 = time.perf_counter()
            if kind == "market":
                app.m_sel.value = t("market." + val)
            elif kind == "ccy":
                app.c_sel.value = t("ccy_unit." + val)
            elif kind == "lang":
                app.toggle_lang()
            elif kind == "tab":
                app.tabs.current_tab = app.tab_order.index(val)
            while app._pending:
                await asyncio.sleep(0.005)
            rows.append((f"{kind}:{val}", (time.perf_counter() - t0) * 1000, app._phases))
            app._phases = ""
            if kind == "market" and app.st.market_key != val:
                errors.append(f"market not applied {val}")
            if kind == "tab" and app.page_name != val:
                errors.append(f"tab not applied {val}")
        # پس از عوض شدن بازار همهٔ صفحه‌ها دوباره (در پس‌زمینه) ساخته می‌شوند
        old = dict(app.pages)
        await idle()
        for n in A.PAGES:
            app.tabs.current_tab = app.tab_order.index(n)
            while app._pending:
                await asyncio.sleep(0.005)
        if set(app.pages) != set(A.PAGES):
            errors.append(f"tabs not built on open: {sorted(app.pages)}")
        if any(app.pages[n] is old.get(n) for n in A.PAGES if n != "journal"):
            errors.append("stale page kept after market switch")
        # فهرست نرخ ارزها در صفحهٔ کارمزد با دکمه (گام به گام) ساخته و پنهان/پیدا می‌شود
        fp = app.pages["fees"]
        fp.toggle_rates()
        for _ in range(200):
            await asyncio.sleep(0.01)
            if fp.rates_usd is not None:
                break
        if fp.rates_usd is None or not fp._rates_open:
            errors.append("fees rates not built on tap")
        fp.toggle_rates()
        if fp._rates_open:
            errors.append("fees rates did not hide")
        # صفحهٔ عیب‌یابی سرعت و آزمون درون‌برنامه‌ای
        app.show_perf()
        await app._perf_screen[1]()
        txt = app.perf_text()
        if "widgets" not in txt:
            errors.append("perf report missing tab timings")
        app.main_window.content = app.root
        # محاسبه در رشتهٔ پس‌زمینه نتیجه را روی صفحه می‌گذارد
        cp = app.pages["calc"]
        cp.form.inputs["spot"].value = "12345"
        flush_all()
        for _ in range(200):
            await asyncio.sleep(0.01)
            if not app._pending:
                break
        if not cp.results._parts:
            errors.append("calc results not shown")
        # برچسب زبانه‌ها با زبان فارسی
        if app.tabs.content[len(A.PAGES) - 1].text != t("page.calc"):
            errors.append("tab labels not in RTL order")
        app._on_ime(True)
        app._on_ime(False)
        for r in rows:
            print(f"{r[0]:16s} {r[1]:7.0f} ms  {r[2]}")

    loop.run_until_complete(drive())


try:
    main()
except SystemExit:
    pass
print("errors:", errors or "none")
sys.exit(1 if errors else 0)
