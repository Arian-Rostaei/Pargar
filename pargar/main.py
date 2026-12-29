"""نقطهٔ شروع برنامهٔ پرگار."""
from __future__ import annotations

import json
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import __version__, i18n  # noqa: E402
from .core import currency, fees  # noqa: E402
from .core import markets as MK  # noqa: E402
from .core.journal import Journal  # noqa: E402
from .i18n import t  # noqa: E402

APP_ID = "io.github.Arian_Rostaei.Pargar"


class AppState:
    """تنظیمات ماندگار (در جدول settings دفتر معاملات) و ساخت قواعد بازار."""

    THEMES = ("system", "light", "dark")

    def __init__(self, path=None):
        self.journal = Journal(path)
        g = self.journal.get_setting
        self.lang = g("lang", "fa") if g("lang", "fa") in i18n.LANGS else "fa"
        self.market_key = g("market", "tse") if g("market", "tse") in MK.KEYS else "tse"
        dc = g("display_ccy")
        self.display_ccy_set = dc if dc in currency.CURRENCIES else None
        try:
            self.usd_irr = float(g("usd_irr", str(currency.DEFAULT_USD_IRR)))
        except ValueError:
            self.usd_irr = currency.DEFAULT_USD_IRR
        self.rates = dict(currency.DEFAULT_RATES)
        for k, v in self._json("ccy_rates").items():
            try:
                if k in self.rates and float(v) > 0:
                    self.rates[k] = float(v)
            except (TypeError, ValueError):
                pass
        # نرخ‌های مستقیم جفت ارز (مثل EUR/IRR) و واحدهایی که کاربر نرخ دلاری‌شان را خودش نوشته
        self.pairs = currency.clean_pairs(self._json("ccy_pairs"))
        self.rates_user = {k for k, v in self._json("ccy_user").items() if v and k in currency.CURRENCIES}
        self.theme = g("theme", "system") if g("theme", "system") in self.THEMES else "system"
        self.products = {k: g("product_" + k, MK.default_product(k)) for k in MK.KEYS}
        for k, v in self.products.items():
            if v not in MK.PRODUCTS[k]:
                self.products[k] = MK.default_product(k)
        self.fs = fees.FeeSettings()
        self.us_fees = MK.USFees.from_dict(self._json("fees_us"))
        self.crypto_fees = MK.CryptoFees.from_dict(self._json("fees_crypto"))
        self.gen_fees = {k: MK.GenericFees.from_dict(self._json("fees_" + k), MK.gen_default(k))
                         for k in MK.GENERIC}
        self.journal.us_fees = self.us_fees
        self.journal.crypto_fees = self.crypto_fees
        self.journal.gen_fees = self.gen_fees

    def _json(self, key):
        try:
            v = json.loads(self.journal.get_setting(key, "") or "{}")
            return v if isinstance(v, dict) else {}
        except ValueError:
            return {}

    @property
    def product(self) -> str:
        return self.products[self.market_key]

    @property
    def native_ccy(self) -> str:
        return MK.product(self.market_key, self.product).ccy

    @property
    def display_ccy(self) -> str:
        """واحد پول نمایش؛ تا کاربر انتخاب نکرده، همان واحد بومی بازار (پنس به پوند)."""
        return self.display_ccy_set or currency.display_default(self.native_ccy)

    def rate_pct(self) -> float:
        k = self.market_key
        legacy = self.journal.get_setting("rate_pct") if k == "tse" else None
        v = self.journal.get_setting("rate_pct_" + k, legacy)
        try:
            return float(v) if v is not None else MK.DEFAULT_RATE_PCT[k]
        except ValueError:
            return MK.DEFAULT_RATE_PCT[k]

    def market(self, **kw) -> MK.Market:
        kw.setdefault("product", self.product)
        return MK.Market(self.market_key, fs=self.fs, us=self.us_fees, crypto=self.crypto_fees,
                         gen=self.gen_fees.get(self.market_key), **kw)

    def set(self, key: str, value: str):
        if key == "lang":
            self.lang = value
        elif key == "market":
            self.market_key = value
        elif key == "display_ccy":
            self.display_ccy_set = value
        elif key == "theme":
            self.theme = value
        elif key == "product":
            self.products[self.market_key] = value
            key = "product_" + self.market_key
        self.journal.set_setting(key, value)

    def _sync_ctx(self):
        from .ui import common
        common.CTX.usd_irr = self.usd_irr
        common.CTX.rates = self.rates
        common.CTX.pairs = self.pairs

    def _mark_user(self, codes):
        new = set(codes) - self.rates_user
        if new:
            self.rates_user |= new
            self.journal.set_setting("ccy_user", json.dumps({c: 1 for c in sorted(self.rates_user)}))

    def set_usd_irr(self, rate: float):
        if abs(rate - self.usd_irr) > 1e-9 * max(rate, 1):
            self._mark_user(["IRR"])
        self.usd_irr = rate
        self.journal.set_setting("usd_irr", f"{rate:.10g}")
        self._sync_ctx()

    def set_rates(self, vals: dict):
        self._mark_user([c for c, v in vals.items() if abs(v - self.rates.get(c, 0)) > 1e-12 * max(v, 1)])
        self.rates.update(vals)
        self.journal.set_setting("ccy_rates", json.dumps(self.rates))
        self._sync_ctx()

    def set_pair(self, base: str, quote: str, value: float | None):
        """نرخ «۱ base = value quote» را ذخیره می‌کند؛ None نرخ مستقیم را پاک می‌کند."""
        usd_irr, rates, pairs = currency.set_pair(base, quote, value, self.usd_irr, self.rates, self.pairs)
        if usd_irr != self.usd_irr:
            self.set_usd_irr(usd_irr)
        changed = {c: v for c, v in rates.items() if v != self.rates.get(c)}
        if changed:
            self.set_rates(changed)
        if value is not None and "USD" in (base, quote):
            # نوشتن همان نرخ نمونه هم یعنی کاربر نرخ روز را تأیید کرده است
            self._mark_user([c for c in (currency.major(base), currency.major(quote)) if c != "USD"])
        if pairs != self.pairs:
            self.pairs.clear()
            self.pairs.update(pairs)
            self.journal.set_setting("ccy_pairs", json.dumps(self.pairs))
        self._sync_ctx()

    def leg_is_placeholder(self, ccy: str) -> bool:
        """نرخ دلاری این واحد هنوز همان نرخ نمونهٔ برنامه است؟"""
        ccy = currency.major(ccy)
        if ccy == "USD" or ccy in self.rates_user:
            return False
        if ccy == "IRR":
            return self.usd_irr == currency.DEFAULT_USD_IRR
        return self.rates.get(ccy) == currency.DEFAULT_RATES.get(ccy)

    def rate_status(self, src: str, dst: str) -> dict:
        """نرخ جفت به جهت خواندنی، روش آن و اینکه هنوز نرخ نمونه است یا نه."""
        base, quote = currency.canonical_pair(src, dst)
        rate, how = currency.pair_rate(base, quote, self.usd_irr, self.rates, self.pairs)
        legs = currency.legs_used(base, quote, self.pairs)
        return dict(base=base, quote=quote, rate=rate, how=how,
                    placeholder=any(self.leg_is_placeholder(c) for c in legs), legs=legs)

    def set_fees(self, key: str, vals: dict):
        if key == "us":
            for k, v in vals.items():
                setattr(self.us_fees, k, v)
            self.journal.set_setting("fees_us", json.dumps(self.us_fees.to_dict()))
        elif key == "crypto":
            for k, v in vals.items():
                setattr(self.crypto_fees, k, v)
            self.journal.set_setting("fees_crypto", json.dumps(self.crypto_fees.to_dict()))
        elif key in MK.GENERIC:
            g = self.gen_fees[key]
            for k, v in vals.items():
                if k == "exch_fee":
                    g.exch_fee.update(v)
                else:
                    setattr(g, k, v)
            self.journal.set_setting("fees_" + key, json.dumps(g.to_dict()))

    # --- ضرایب وجه تضمین (برای هر بازار و محصول)
    def margin_coeffs(self, defaults: dict) -> dict:
        saved = self._json(f"margin_{self.market_key}_{self.product}")
        out = dict(defaults)
        for k, v in saved.items():
            if k in out:
                try:
                    out[k] = float(v)
                except (TypeError, ValueError):
                    pass
        return out

    def set_margin_coeffs(self, vals: dict):
        self.journal.set_setting(f"margin_{self.market_key}_{self.product}", json.dumps(vals))


class PargarApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.state_obj: AppState | None = None
        act = Gio.SimpleAction.new("about", None)
        act.connect("activate", self.on_about)
        self.add_action(act)
        quit_ = Gio.SimpleAction.new("quit", None)
        quit_.connect("activate", lambda *_: self.quit())
        self.add_action(quit_)
        self.set_accels_for_action("app.quit", ["<Ctrl>q"])

    def do_startup(self):
        Adw.Application.do_startup(self)
        from .ui import fonts
        fonts.register_with_pango()
        fonts.apply_css()

    def _ensure_state(self):
        if self.state_obj is not None:
            return
        self.state_obj = AppState()
        st = self.state_obj
        for name, cur, key in (("lang", st.lang, "lang"), ("market", st.market_key, "market"),
                               ("ccy", st.display_ccy, "display_ccy"), ("theme", st.theme, "theme"),
                               ("product", st.product, "product")):
            a = Gio.SimpleAction.new_stateful(name, GLib.VariantType.new("s"), GLib.Variant.new_string(cur))
            a.connect("change-state", self._on_setting, key)
            self.add_action(a)

    def configure(self):
        """زبان، جهت متن و واحد پول را از تنظیمات اعمال می‌کند."""
        st = self.state_obj
        i18n.set_lang(st.lang)
        Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if st.lang == "fa" else Gtk.TextDirection.LTR)
        from .ui import common
        spec = MK.product(st.market_key, st.product)
        common.configure(st.market_key, spec.ccy, st.display_ccy, st.usd_irr, st.rates,
                         st.product, spec.index, pairs=st.pairs)
        self.apply_theme()
        for name, val in (("lang", st.lang), ("market", st.market_key), ("ccy", st.display_ccy),
                          ("theme", st.theme), ("product", st.product)):
            a = self.lookup_action(name)
            if a is not None:
                a.set_state(GLib.Variant.new_string(val))

    def apply_theme(self):
        sm = Adw.StyleManager.get_default()
        sm.set_color_scheme({"light": Adw.ColorScheme.FORCE_LIGHT, "dark": Adw.ColorScheme.FORCE_DARK}
                            .get(self.state_obj.theme, Adw.ColorScheme.DEFAULT))

    def _on_setting(self, action, value, key):
        v = value.get_string()
        if action.get_state().get_string() == v and key != "display_ccy":
            return
        if key == "theme":
            # ظاهر بدون ساختن دوبارهٔ پنجره عوض می‌شود
            self.state_obj.set(key, v)
            action.set_state(value)
            self.apply_theme()
            return
        self.apply_setting(key, v)

    def apply_setting(self, key: str, value: str):
        """تنظیم را ذخیره می‌کند و پنجره را فوراً با آن از نو می‌سازد."""
        self.state_obj.set(key, value)
        return self.rebuild()

    def rebuild(self):
        from .ui.window import MainWindow
        old = self.props.active_window
        page = old.stack.get_visible_child_name() if old is not None and hasattr(old, "stack") else None
        self.configure()
        win = MainWindow(self, self.state_obj)
        if old is not None:
            win.set_default_size(old.get_width() or 900, old.get_height() or 760)
            if old.is_maximized():
                win.maximize()
        if page:
            win.stack.set_visible_child_name(page)
        win.present()
        if old is not None:
            old.destroy()
        return win

    def do_activate(self):
        from .ui.window import MainWindow
        win = self.props.active_window
        if not win:
            self._ensure_state()
            self.configure()
            win = MainWindow(self, self.state_obj)
        win.present()
        if os.environ.get("PARGAR_SELFTEST"):
            # برای آزمون خودکار نسخهٔ بسته‌بندی‌شده: چند ثانیه باز بماند و ببندد
            GLib.timeout_add_seconds(4, lambda: (self.quit(), False)[1])

    def do_shutdown(self):
        if self.state_obj:
            self.state_obj.journal.close()
        Adw.Application.do_shutdown(self)

    def on_about(self, *_):
        about = Adw.AboutDialog(
            application_name=t("app.name"),
            application_icon=APP_ID,
            version=__version__,
            comments=t("app.comments"),
            website="https://github.com/Arian-Rostaei/Pargar",
            issue_url="https://github.com/Arian-Rostaei/Pargar/issues",
            license_type=Gtk.License.GPL_3_0,
        )
        about.present(self.props.active_window)


def main() -> int:
    from .ui import fonts
    fonts.register_before_gtk()
    return PargarApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
