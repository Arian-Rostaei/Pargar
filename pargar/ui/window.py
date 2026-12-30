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


_RETIRED: list = []


class LazyPage(Gtk.Box):
    """جای یک صفحه در ViewStack که صفحهٔ واقعی را فقط هنگام نیاز می‌سازد.

    با عوض کردن بازار، واحد پول یا زبان فقط صفحهٔ باز فوراً ساخته می‌شود؛ بقیه هنگام باز شدن
    یا در زمان بیکاری. هر ویژگی که روی خود جعبه نیست به صفحهٔ واقعی می‌رسد (و آن را می‌سازد)،
    پس stack.get_child_by_name(name).spot و مانند آن مثل قبل کار می‌کند."""

    def __init__(self, factory):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._factory = factory
        self._real = None

    @property
    def built(self) -> bool:
        return self._real is not None

    def ensure(self):
        if self._real is None:
            real = self._factory()
            real.set_vexpand(True)
            real.set_hexpand(True)
            self._real = real
            self.append(real)
        return self._real

    def reset(self, factory):
        """صفحهٔ ساخته‌شده کنار گذاشته می‌شود؛ بار بعد با تنظیمات تازه ساخته شود.
        صفحهٔ قدیمی تا تغییر بعدی نگه داشته می‌شود تا رویدادهای در صف GTK به ویجت آزادشده نرسند."""
        self._factory = factory
        if self._real is not None:
            old = self._real
            self._real = None
            old.set_visible(False)
            self.remove(old)
            _RETIRED.append(old)
            del _RETIRED[:-12]

    def __getattr__(self, name):
        if name.startswith("__") or name in ("_factory", "_real"):
            raise AttributeError(name)
        return getattr(self.ensure(), name)


class MainWindow(Adw.ApplicationWindow):
    PAGES = (
        ("calc", "page.calc", "accessories-calculator-symbolic"),
        ("strategy", "page.strategy", "power-profile-performance-symbolic"),
        ("journal", "page.journal", "x-office-spreadsheet-symbolic"),
        ("margin", "page.margin", "security-medium-symbolic"),
        ("fees", "page.fees", "view-list-bullet-symbolic"),
        ("tools", "page.tools", "applications-utilities-symbolic"),
    )

    def __init__(self, app, app_state):
        super().__init__(application=app, title=t("app.name"))
        self.app_state = app_state
        self._quiet = False
        self._prebuild_id = 0
        self.set_default_size(900, 760)
        self.set_size_request(360, 480)
        self.toasts = Adw.ToastOverlay()
        self.stack = Adw.ViewStack()
        # با برگشتن به یک صفحه، تنظیمات تازه (مثل نرخ دلار و کارمزدها) اعمال شود
        self.stack.connect("notify::visible-child", self._on_page)
        # پیش از بستن، محاسبه یا ذخیرهٔ در انتظار (تایپ نیمه‌کاره) انجام شود
        self.connect("close-request", lambda *_: (flush_all(), False)[1])
        self.connect("destroy", lambda *_: self._cancel_prebuild())

        header = Adw.HeaderBar()
        self.switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(self.switcher)

        # انتخاب بازار (با جست‌وجو) و نوع قرارداد در نوار بالا
        self.market_keys = [k for _, keys in MK.GROUPS for k in keys]
        self.market_dd = _string_dropdown([t("market_short." + k) for k in self.market_keys], search=True)
        self.market_dd.set_valign(Gtk.Align.CENTER)
        self.market_dd.connect("notify::selected", self._on_market)
        header.pack_start(self.market_dd)
        self.product_keys = []
        self.product_dd = _string_dropdown([])
        self.product_dd.set_valign(Gtk.Align.CENTER)
        self.product_dd.connect("notify::selected", self._on_product)
        header.pack_start(self.product_dd)

        self.menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic")
        header.pack_end(self.menu_btn)

        bottom = Adw.ViewSwitcherBar(stack=self.stack)
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        view.set_content(self.stack)
        view.add_bottom_bar(bottom)
        self.toasts.set_child(view)
        self.set_content(self.toasts)

        # پنجرهٔ متوسط: سوییچر فشرده (نماد بالای نام)؛ پنجرهٔ باریک: نوار پایین جای سوییچر بالا را می‌گیرد
        mid = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 1180sp"))
        mid.add_setter(self.switcher, "policy", Adw.ViewSwitcherPolicy.NARROW)
        self.add_breakpoint(mid)
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 780sp"))
        bp.add_setter(self.switcher, "visible", False)
        bp.add_setter(bottom, "reveal", True)
        self.add_breakpoint(bp)
        # پنجره دیگر با هر تنظیم از نو ساخته نمی‌شود، پس نقطه‌های شکست باید زنده بمانند
        # (بدون این ارجاع پایتون آن‌ها را آزاد می‌کرد و تغییر اندازهٔ بعدی Adwaita را می‌انداخت)
        self._breakpoints = (mid, bp)
        self._lang = None
        self.refresh_settings()

    # --- تنظیمات تازه (بازار، نوع قرارداد، واحد پول، زبان) بدون ساختن پنجرهٔ تازه
    def refresh_settings(self, page: str | None = None):
        """برچسب‌های سرصفحه را به‌روز می‌کند، صفحه‌ها را کنار می‌گذارد و فقط صفحهٔ باز را
        فوراً می‌سازد؛ بقیه هنگام باز شدن یا در زمان بیکاری ساخته می‌شوند."""
        st = self.app_state
        page = page or self.stack.get_visible_child_name() or "calc"
        self.set_focus(None)
        self._quiet = True
        try:
            self.set_title(t("app.name"))
            from ..i18n import lang
            if self._lang != lang():
                self._lang = lang()
                self.market_dd.set_model(Gtk.StringList.new([t("market_short." + k) for k in self.market_keys]))
                self.market_dd.set_tooltip_text(t("menu.market"))
                self.product_dd.set_tooltip_text(t("menu.product"))
                self.menu_btn.set_tooltip_text(t("menu.tooltip"))
                self.menu_btn.set_menu_model(build_menu())
                self.product_keys = []      # برچسب‌ها به زبان تازه
            self.market_dd.set_selected(self.market_keys.index(st.market_key))
            keys = list(MK.PRODUCTS[st.market_key])
            if keys != self.product_keys:
                self.product_keys = keys
                self.product_dd.set_model(Gtk.StringList.new([t("prod." + p) for p in keys]))
            self.product_dd.set_selected(self.product_keys.index(st.product))
            self.product_dd.set_visible(len(self.product_keys) > 1)

            self._cancel_prebuild()
            # جای صفحه‌ها در ViewStack ثابت می‌ماند (برداشتن و افزودن صفحه‌ها در Adw.ViewStack ناپایدار
            # بود)؛ فقط محتوای هر جا کنار گذاشته و عنوانش به زبان تازه نوشته می‌شود.
            for name, title, icon in self.PAGES:
                holder = self.stack.get_child_by_name(name)
                if holder is None:
                    self.stack.add_titled_with_icon(LazyPage(self._factory(name)), name, t(title), icon)
                else:
                    holder.reset(self._factory(name))
                    self.stack.get_page(holder).set_title(t(title))
            self.stack.set_visible_child_name(page)
            self.stack.get_visible_child().ensure()
        finally:
            self._quiet = False
        self._schedule_prebuild()

    def _factory(self, name):
        st = self.app_state
        return {
            "calc": lambda: CalcPage(st),
            "strategy": lambda: StrategyPage(st, self),
            "journal": lambda: JournalPage(st, self),
            "margin": lambda: MarginPage(st),
            "fees": lambda: FeesPage(st),
            "tools": lambda: ToolsPage(st, self),
        }[name]

    def _cancel_prebuild(self):
        if self._prebuild_id:
            GLib.source_remove(self._prebuild_id)
            self._prebuild_id = 0

    def _schedule_prebuild(self, ms=700):
        self._cancel_prebuild()
        self._prebuild_id = GLib.timeout_add(ms, self._prebuild_one)

    def _prebuild_one(self):
        """صفحه‌های دیگر یکی‌یکی در زمان بیکاری ساخته می‌شوند (نه وقتی کاربر در حال تایپ است)."""
        self._prebuild_id = 0
        from ..debounce import _live
        if any(d.pending for d in list(_live)):
            self._schedule_prebuild(500)
            return False
        for name, _title, _icon in self.PAGES:
            child = self.stack.get_child_by_name(name)
            if isinstance(child, LazyPage) and not child.built:
                child.ensure()
                self._schedule_prebuild(150)
                break
        return False

    def page(self, name):
        """صفحهٔ واقعی (ساخته‌شده) با این نام."""
        child = self.stack.get_child_by_name(name)
        return child.ensure() if isinstance(child, LazyPage) else child

    def _on_market(self, dd, _):
        if self._quiet:
            return
        i = dd.get_selected()
        if i >= len(self.market_keys):
            return
        key = self.market_keys[i]
        if key != self.app_state.market_key:
            app = self.get_application()
            GLib.idle_add(lambda: (app.activate_action("market", GLib.Variant.new_string(key)), False)[1])

    def _on_product(self, dd, _):
        if self._quiet:
            return
        i = dd.get_selected()
        if i >= len(self.product_keys):
            return
        prod = self.product_keys[i]
        if prod != self.app_state.product:
            app = self.get_application()
            GLib.idle_add(lambda: (app.activate_action("product", GLib.Variant.new_string(prod)), False)[1])

    def _on_page(self, *_):
        if self._quiet:
            return
        child = self.stack.get_visible_child()
        if child is None:
            return
        built = not isinstance(child, LazyPage) or child.built
        page = child.ensure() if isinstance(child, LazyPage) else child
        if not built:
            return      # تازه ساخته شد و محاسبه‌اش انجام شده
        fn = getattr(page, "recalc", None)
        if fn:
            fn()
        if isinstance(page, JournalPage):
            page.reload()

    def toast(self, text: str):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))
