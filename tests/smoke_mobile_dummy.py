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
from pargar.i18n import t  # noqa: E402
from pargar_mobile import app as A  # noqa: E402

errors = []


def main():
    app = A.main()
    loop = app.loop

    async def drive():
        await asyncio.sleep(0.3)
        assert set(app.pages) == {"calc"}, app.pages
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
        # فقط صفحهٔ باز ساخته می‌شود؛ بقیه هنگام باز شدن
        await asyncio.sleep(0.5)
        if set(app.pages) != {"journal"}:
            errors.append(f"unexpected pages built: {sorted(app.pages)}")
        for n in A.PAGES:
            app.tabs.current_tab = app.tab_order.index(n)
            while app._pending:
                await asyncio.sleep(0.005)
        if set(app.pages) != set(A.PAGES):
            errors.append(f"tabs not built on open: {sorted(app.pages)}")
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
