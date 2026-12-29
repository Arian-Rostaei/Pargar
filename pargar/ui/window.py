"""پنجرهٔ اصلی پرگار."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from ..core import currency  # noqa: E402
from ..debounce import flush_all  # noqa: E402
from ..core import markets as MK  # noqa: E402
from ..i18n import t  # noqa: E402
from .journal_page import JournalPage  # noqa: E402
from .pages import CalcPage, FeesPage, MarginPage  # noqa: E402
from .strategy_page import StrategyPage  # noqa: E402
from .tools_page import ToolsPage  # noqa: E402


def build_menu() -> Gio.Menu:
    m = Gio.Menu()
    lang = Gio.Menu()
    lang.append(t("lang.fa"), "app.lang::fa")
    lang.append(t("lang.en"), "app.lang::en")
    m.append_section(t("menu.language"), lang)
    # بازارها در زیرمنو، گروه‌بندی‌شده
    mk = Gio.Menu()
    for group, keys in MK.GROUPS:
        sec = Gio.Menu()
        for k in keys:
            sec.append(t("market." + k), f"app.market::{k}")
        mk.append_section(t("group." + group), sec)
    cc = Gio.Menu()
    for c in currency.CURRENCIES:
        cc.append(t("ccy." + c), f"app.ccy::{c}")
    sub = Gio.Menu()
    sub.append_submenu(t("menu.market"), mk)
    sub.append_submenu(t("menu.currency"), cc)
    th = Gio.Menu()
    for k in ("system", "light", "dark"):
        th.append(t("theme." + k), f"app.theme::{k}")
    sub.append_submenu(t("menu.appearance"), th)
    m.append_section(None, sub)
    about = Gio.Menu()
    about.append(t("menu.about"), "app.about")
    m.append_section(None, about)
    return m


def _string_dropdown(labels: list[str], search: bool = False) -> Gtk.DropDown:
    model = Gtk.StringList.new(labels)
    expr = Gtk.PropertyExpression.new(Gtk.StringObject, None, "string")
    dd = Gtk.DropDown(model=model, expression=expr)
    if search:
        dd.set_enable_search(True)
        try:
            dd.set_search_match_mode(Gtk.StringFilterMatchMode.SUBSTRING)
        except AttributeError:
            pass
    return dd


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
            ("tools", t("page.tools"), "applications-utilities-symbolic", ToolsPage(app_state, self)),
        ]
        for name, title, icon, widget in pages:
            self.stack.add_titled_with_icon(widget, name, title, icon)
        # با برگشتن به یک صفحه، تنظیمات تازه (مثل نرخ دلار و کارمزدها) اعمال شود
        self.stack.connect("notify::visible-child", self._on_page)
        # پیش از بستن، محاسبه یا ذخیرهٔ در انتظار (تایپ نیمه‌کاره) انجام شود
        self.connect("close-request", lambda *_: (flush_all(), False)[1])

        header = Adw.HeaderBar()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        # انتخاب بازار (با جست‌وجو) و نوع قرارداد در نوار بالا
        self.market_keys = [k for _, keys in MK.GROUPS for k in keys]
        self.market_dd = _string_dropdown([t("market_short." + k) for k in self.market_keys], search=True)
        self.market_dd.set_selected(self.market_keys.index(app_state.market_key))
        self.market_dd.set_tooltip_text(t("menu.market"))
        self.market_dd.set_valign(Gtk.Align.CENTER)
        self.market_dd.connect("notify::selected", self._on_market)
        header.pack_start(self.market_dd)
        self.product_keys = list(MK.PRODUCTS[app_state.market_key])
        self.product_dd = _string_dropdown([t("prod." + p) for p in self.product_keys])
        self.product_dd.set_selected(self.product_keys.index(app_state.product))
        self.product_dd.set_tooltip_text(t("menu.product"))
        self.product_dd.set_valign(Gtk.Align.CENTER)
        self.product_dd.set_visible(len(self.product_keys) > 1)
        self.product_dd.connect("notify::selected", self._on_product)
        header.pack_start(self.product_dd)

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

        # پنجرهٔ متوسط: سوییچر فشرده (نماد بالای نام)؛ پنجرهٔ باریک: نوار پایین جای سوییچر بالا را می‌گیرد
        mid = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 1180sp"))
        mid.add_setter(switcher, "policy", Adw.ViewSwitcherPolicy.NARROW)
        self.add_breakpoint(mid)
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 780sp"))
        bp.add_setter(switcher, "visible", False)
        bp.add_setter(bottom, "reveal", True)
        self.add_breakpoint(bp)

    def _on_market(self, dd, _):
        i = dd.get_selected()
        if i >= len(self.market_keys):
            return
        key = self.market_keys[i]
        if key != self.app_state.market_key:
            app = self.get_application()
            GLib.idle_add(lambda: (app.activate_action("market", GLib.Variant.new_string(key)), False)[1])

    def _on_product(self, dd, _):
        i = dd.get_selected()
        if i >= len(self.product_keys):
            return
        prod = self.product_keys[i]
        if prod != self.app_state.product:
            app = self.get_application()
            GLib.idle_add(lambda: (app.activate_action("product", GLib.Variant.new_string(prod)), False)[1])

    def _on_page(self, *_):
        child = self.stack.get_visible_child()
        fn = getattr(child, "recalc", None)
        if fn:
            fn()
        if isinstance(child, JournalPage):
            child.reload()

    def toast(self, text: str):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))
