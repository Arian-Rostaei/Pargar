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

    def __init__(self):
        self.journal = Journal()
        g = self.journal.get_setting
        self.lang = g("lang", "fa") if g("lang", "fa") in i18n.LANGS else "fa"
        self.market_key = g("market", "tse") if g("market", "tse") in MK.KEYS else "tse"
        dc = g("display_ccy")
        self.display_ccy_set = dc if dc in currency.CURRENCIES else None
        try:
            self.usd_irr = float(g("usd_irr", str(currency.DEFAULT_USD_IRR)))
        except ValueError:
            self.usd_irr = currency.DEFAULT_USD_IRR
        self.fs = fees.FeeSettings()
        self.us_fees = MK.USFees.from_dict(self._json("fees_us"))
        self.crypto_fees = MK.CryptoFees.from_dict(self._json("fees_crypto"))
        self.journal.us_fees = self.us_fees
        self.journal.crypto_fees = self.crypto_fees

    def _json(self, key):
        try:
            return json.loads(self.journal.get_setting(key, "") or "{}")
        except ValueError:
            return {}

    @property
    def display_ccy(self) -> str:
        """واحد پول نمایش؛ تا کاربر انتخاب نکرده، همان واحد بومی بازار."""
        return self.display_ccy_set or MK.CURRENCY[self.market_key]

    def rate_pct(self) -> float:
        k = self.market_key
        legacy = self.journal.get_setting("rate_pct") if k == "tse" else None
        v = self.journal.get_setting("rate_pct_" + k, legacy)
        try:
            return float(v) if v is not None else MK.DEFAULT_RATE_PCT[k]
        except ValueError:
            return MK.DEFAULT_RATE_PCT[k]

    def market(self, **kw) -> MK.Market:
        return MK.Market(self.market_key, fs=self.fs, us=self.us_fees, crypto=self.crypto_fees, **kw)

    def set(self, key: str, value: str):
        if key == "lang":
            self.lang = value
        elif key == "market":
            self.market_key = value
        elif key == "display_ccy":
            self.display_ccy_set = value
        self.journal.set_setting(key, value)

    def set_usd_irr(self, rate: float):
        self.usd_irr = rate
        self.journal.set_setting("usd_irr", f"{rate:g}")
        from .ui import common
        common.CTX.usd_irr = rate

    def set_fees(self, key: str, vals: dict):
        if key == "us":
            for k, v in vals.items():
                setattr(self.us_fees, k, v)
            self.journal.set_setting("fees_us", json.dumps(self.us_fees.to_dict()))
        elif key == "crypto":
            for k, v in vals.items():
                setattr(self.crypto_fees, k, v)
            self.journal.set_setting("fees_crypto", json.dumps(self.crypto_fees.to_dict()))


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
                               ("ccy", st.display_ccy, "display_ccy")):
            a = Gio.SimpleAction.new_stateful(name, GLib.VariantType.new("s"), GLib.Variant.new_string(cur))
            a.connect("change-state", self._on_setting, key)
            self.add_action(a)

    def configure(self):
        """زبان، جهت متن و واحد پول را از تنظیمات اعمال می‌کند."""
        st = self.state_obj
        i18n.set_lang(st.lang)
        Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if st.lang == "fa" else Gtk.TextDirection.LTR)
        from .ui import common
        common.configure(st.market_key, MK.CURRENCY[st.market_key], st.display_ccy, st.usd_irr)
        for name, val in (("lang", st.lang), ("market", st.market_key), ("ccy", st.display_ccy)):
            a = self.lookup_action(name)
            if a is not None:
                a.set_state(GLib.Variant.new_string(val))

    def _on_setting(self, action, value, key):
        v = value.get_string()
        if action.get_state().get_string() == v and key != "display_ccy":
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
