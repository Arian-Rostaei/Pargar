"""نقطهٔ شروع برنامهٔ پرگار."""
from __future__ import annotations

import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import __version__  # noqa: E402
from .core.journal import Journal  # noqa: E402

APP_ID = "io.github.Arian_Rostaei.Pargar"


class AppState:
    def __init__(self):
        self.journal = Journal()
        self.rate_pct = float(self.journal.get_setting("rate_pct", "30"))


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
        Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        from .ui import fonts
        fonts.register_with_pango()
        fonts.apply_css()

    def do_activate(self):
        from .ui.window import MainWindow
        win = self.props.active_window
        if not win:
            self.state_obj = AppState()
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
            application_name="پرگار",
            application_icon=APP_ID,
            version=__version__,
            comments="محاسبه و حساب‌وکتاب اختیار معامله در بورس تهران و فرابورس",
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
