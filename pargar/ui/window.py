"""پنجرهٔ اصلی پرگار."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from .journal_page import JournalPage  # noqa: E402
from .pages import CalcPage, FeesPage, MarginPage  # noqa: E402
from .strategy_page import StrategyPage  # noqa: E402


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, app_state):
        super().__init__(application=app, title="پرگار")
        self.set_default_size(900, 760)
        self.set_size_request(360, 480)
        self.toasts = Adw.ToastOverlay()
        self.stack = Adw.ViewStack()

        pages = [
            ("calc", "ماشین‌حساب", "accessories-calculator-symbolic", CalcPage(app_state)),
            ("strategy", "استراتژی", "power-profile-performance-symbolic", StrategyPage(app_state, self)),
            ("journal", "دفتر معاملات", "x-office-spreadsheet-symbolic", JournalPage(app_state, self)),
            ("margin", "وجه تضمین", "security-medium-symbolic", MarginPage(app_state)),
            ("fees", "کارمزد", "view-list-bullet-symbolic", FeesPage(app_state)),
        ]
        for name, title, icon, widget in pages:
            self.stack.add_titled_with_icon(widget, name, title, icon)

        header = Adw.HeaderBar()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)
        menu = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="منو")
        from gi.repository import Gio
        m = Gio.Menu()
        m.append("دربارهٔ پرگار", "app.about")
        menu.set_menu_model(m)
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

    def toast(self, text: str):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))
