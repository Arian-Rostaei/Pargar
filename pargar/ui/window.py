"""پنجرهٔ اصلی پرگار."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from ..core import markets as MK  # noqa: E402
from ..i18n import t  # noqa: E402
from .journal_page import JournalPage  # noqa: E402
from .pages import CalcPage, FeesPage, MarginPage  # noqa: E402
from .strategy_page import StrategyPage  # noqa: E402


def build_menu() -> Gio.Menu:
    m = Gio.Menu()
    lang = Gio.Menu()
    lang.append(t("lang.fa"), "app.lang::fa")
    lang.append(t("lang.en"), "app.lang::en")
    m.append_section(t("menu.language"), lang)
    mk = Gio.Menu()
    for k in MK.KEYS:
        mk.append(t("market." + k), f"app.market::{k}")
    m.append_section(t("menu.market"), mk)
    cc = Gio.Menu()
    cc.append(t("ccy.irr"), "app.ccy::IRR")
    cc.append(t("ccy.usd"), "app.ccy::USD")
    m.append_section(t("menu.currency"), cc)
    about = Gio.Menu()
    about.append(t("menu.about"), "app.about")
    m.append_section(None, about)
    return m


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, app_state):
        super().__init__(application=app, title=t("app.name"))
        self.app_state = app_state
        self.set_default_size(900, 760)
        self.set_size_request(360, 480)
        self.toasts = Adw.ToastOverlay()
        self.stack = Adw.ViewStack()

        pages = [
            ("calc", t("page.calc"), "accessories-calculator-symbolic", CalcPage(app_state)),
            ("strategy", t("page.strategy"), "power-profile-performance-symbolic", StrategyPage(app_state, self)),
            ("journal", t("page.journal"), "x-office-spreadsheet-symbolic", JournalPage(app_state, self)),
            ("margin", t("page.margin"), "security-medium-symbolic", MarginPage(app_state)),
            ("fees", t("page.fees"), "view-list-bullet-symbolic", FeesPage(app_state)),
        ]
        for name, title, icon, widget in pages:
            self.stack.add_titled_with_icon(widget, name, title, icon)
        # با برگشتن به یک صفحه، تنظیمات تازه (مثل نرخ دلار و کارمزدها) اعمال شود
        self.stack.connect("notify::visible-child", self._on_page)

        header = Adw.HeaderBar()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        # انتخاب بازار در نوار بالا
        self.market_dd = Gtk.DropDown.new_from_strings([t("market_short." + k) for k in MK.KEYS])
        self.market_dd.set_selected(MK.KEYS.index(app_state.market_key))
        self.market_dd.set_tooltip_text(t("menu.market"))
        self.market_dd.set_valign(Gtk.Align.CENTER)
        self.market_dd.connect("notify::selected", self._on_market)
        header.pack_start(self.market_dd)

        menu = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text=t("menu.tooltip"))
        menu.set_menu_model(build_menu())
        header.pack_end(menu)

        bottom = Adw.ViewSwitcherBar(stack=self.stack)
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        view.set_content(self.stack)
        view.add_bottom_bar(bottom)
        self.toasts.set_child(view)
        self.set_content(self.toasts)

        # در پنجرهٔ باریک، نوار پایین جای سوییچر بالا را می‌گیرد
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        bp.add_setter(switcher, "visible", False)
        bp.add_setter(bottom, "reveal", True)
        self.add_breakpoint(bp)

    def _on_market(self, dd, _):
        key = MK.KEYS[dd.get_selected()]
        if key != self.app_state.market_key:
            app = self.get_application()
            GLib.idle_add(lambda: (app.activate_action("market", GLib.Variant.new_string(key)), False)[1])

    def _on_page(self, *_):
        child = self.stack.get_visible_child()
        fn = getattr(child, "recalc", None)
        if fn:
            fn()
        if isinstance(child, JournalPage):
            child.reload()

    def toast(self, text: str):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))
