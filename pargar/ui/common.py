"""ابزارهای مشترک رابط: قالب اعداد فارسی و ردیف‌های ورودی."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from ..core.jalali import to_latin_digits, to_persian_digits  # noqa: E402


def fnum(x: float | None, dec: int = 0, sign: bool = False) -> str:
    """عدد با جداکنندهٔ هزارگان و رقم فارسی؛ منفی‌ها مثل صورت‌های مالی داخل پرانتز."""
    if x is None:
        return "نامحدود"
    s = f"{abs(x):,.{dec}f}".replace(",", "٬").replace(".", "٫")
    s = to_persian_digits(s)
    return f"({s})" if x < 0 and round(abs(x), dec) != 0 else s


def frial(x: float | None, sign: bool = False, pos: str = "سود", neg: str = "زیان") -> str:
    """مبلغ ریالی. با sign=True به جای علامت، واژهٔ سود/زیان (یا واژه‌های دلخواه) می‌آید."""
    if x is None:
        return "نامحدود"
    if sign:
        if round(x) == 0:
            return "۰ ریال"
        return f"{pos if x > 0 else neg} {fnum(abs(x))} ریال"
    return f"{fnum(x)} ریال"


def pnum(text: str) -> float:
    """متن ورودی کاربر (با رقم فارسی یا انگلیسی و جداکننده) را به عدد تبدیل می‌کند."""
    t = to_latin_digits(text.strip())
    t = t.replace("٬", "").replace(",", "").replace("٫", ".").replace("/", ".").replace(" ", "")
    t = t.replace("%", "").replace("٪", "")
    if not t:
        raise ValueError("خالی")
    return float(t)


def num_row(title: str, default: str = "", on_change=None) -> Adw.EntryRow:
    row = Adw.EntryRow(title=title)
    row.set_text(to_persian_digits(default))
    row.set_input_purpose(Gtk.InputPurpose.NUMBER)
    if on_change:
        row.connect("changed", lambda *_: on_change())
    return row


def text_row(title: str, default: str = "", on_change=None) -> Adw.EntryRow:
    row = Adw.EntryRow(title=title)
    row.set_text(default)
    if on_change:
        row.connect("changed", lambda *_: on_change())
    return row


def choice_row(title: str, options: list[str], on_change=None, selected: int = 0) -> Adw.ComboRow:
    row = Adw.ComboRow(title=title)
    row.set_model(Gtk.StringList.new(options))
    row.set_selected(selected)
    if on_change:
        row.connect("notify::selected", lambda *_: on_change())
    return row


def switch_row(title: str, subtitle: str = "", on_change=None) -> Adw.ActionRow:
    row = Adw.ActionRow(title=title, subtitle=subtitle)
    sw = Gtk.Switch(valign=Gtk.Align.CENTER)
    row.add_suffix(sw)
    row.set_activatable_widget(sw)
    if on_change:
        sw.connect("notify::active", lambda *_: on_change())
    row.switch = sw
    return row


def out_row(title: str) -> Adw.ActionRow:
    """ردیف خروجی: عنوان در یک سمت و مقدار در سمت دیگر."""
    row = Adw.ActionRow(title=title)
    lbl = Gtk.Label(label="—", selectable=True, xalign=0)
    lbl.add_css_class("numeric")
    row.add_suffix(lbl)
    row.value = lbl
    return row


def set_err(row: Adw.EntryRow, bad: bool):
    if bad:
        row.add_css_class("error")
    else:
        row.remove_css_class("error")


def read(row: Adw.EntryRow, default: float | None = None, minimum: float | None = None) -> float:
    try:
        v = pnum(row.get_text())
        if minimum is not None and v < minimum:
            raise ValueError
        set_err(row, False)
        return v
    except ValueError:
        if default is not None and not row.get_text().strip():
            set_err(row, False)
            return default
        set_err(row, True)
        raise
