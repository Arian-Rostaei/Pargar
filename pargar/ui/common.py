"""ابزارهای مشترک رابط: قالب اعداد و مبالغ به زبان و واحد پول انتخابی، و ردیف‌های ورودی."""
from __future__ import annotations

import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from ..core import currency  # noqa: E402
from ..debounce import DELAY_MS, Debouncer  # noqa: E402
from ..i18n import t  # noqa: E402
from ..fmt import (CTX, _Ctx, _dec_for, _fmt_ccy, _is_zero, _small_dec, bidi, ccy_name, configure,  # noqa: E402,F401
                   digits, fdate, fmoney, fnum, fpct, fprice, fqty, frate, is_fa, money_units, num_text,
                   parse_date, pnum, price_dec, short_money, to_display, today_str, variant)


def plain(row):
    """عنوان ردیف‌ها نشانه‌گذاری (markup) نیست؛ مثلاً «P&L» درست نمایش داده شود."""
    row.set_use_markup(False)
    return row


def action_row(title: str, subtitle: str = "", **kw) -> Adw.ActionRow:
    row = Adw.ActionRow(**kw)
    row.set_use_markup(False)
    row.set_title(title)
    if subtitle:
        row.set_subtitle(subtitle)
    return row


def gtk_debouncer(fn, delay_ms: int = DELAY_MS) -> Debouncer:
    return Debouncer(fn, GLib.timeout_add, GLib.source_remove, delay_ms)


def debounced(fn, delay_ms: int = DELAY_MS) -> Debouncer:
    """یک Debouncer مشترک برای هر تابع؛ همهٔ خانه‌های یک صفحه که recalc آن را صدا می‌زنند
    یک زمان‌سنج دارند، پس تایپ در هر خانه فقط یک محاسبه پس از آخرین کلید می‌سازد."""
    owner = getattr(fn, "__self__", None)
    if owner is not None:
        store = owner.__dict__.setdefault("_debouncers", {})
        key = (fn.__func__, delay_ms)
    else:
        store = fn.__dict__.setdefault("_debouncers", {})
        key = delay_ms
    d = store.get(key)
    if d is None:
        d = store[key] = gtk_debouncer(fn, delay_ms)
    return d


def _wire_entry(row: Adw.EntryRow, on_change):
    """هر کلید فقط زمان‌سنج را از نو شروع می‌کند؛ با Enter یا ترک خانه محاسبه فوراً انجام می‌شود."""
    d = debounced(on_change)
    row.connect("changed", lambda *_: d.trigger())
    row.connect("entry-activated", lambda *_: d.flush())
    focus = Gtk.EventControllerFocus()
    focus.connect("leave", lambda *_: d.flush())
    row.add_controller(focus)
    row.debouncer = d


def num_row(title: str, default: str = "", on_change=None) -> Adw.EntryRow:
    row = plain(Adw.EntryRow())
    row.set_title(title)
    row.set_text(digits(default))
    row.set_input_purpose(Gtk.InputPurpose.NUMBER)
    if on_change:
        _wire_entry(row, on_change)
    return row


def text_row(title: str, default: str = "", on_change=None) -> Adw.EntryRow:
    row = plain(Adw.EntryRow())
    row.set_title(title)
    row.set_text(default)
    if on_change:
        _wire_entry(row, on_change)
    return row


def choice_row(title: str, options: list[str], on_change=None, selected: int = 0) -> Adw.ComboRow:
    row = plain(Adw.ComboRow())
    row.set_title(title)
    row.set_model(Gtk.StringList.new(options))
    row.set_selected(selected)
    if on_change:
        row.connect("notify::selected", lambda *_: on_change())
    return row


def switch_row(title: str, subtitle: str = "", on_change=None) -> Adw.ActionRow:
    row = action_row(title, subtitle)
    sw = Gtk.Switch(valign=Gtk.Align.CENTER)
    row.add_suffix(sw)
    row.set_activatable_widget(sw)
    if on_change:
        sw.connect("notify::active", lambda *_: on_change())
    row.switch = sw
    return row


def out_row(title: str, long: bool = False) -> Adw.ActionRow:
    """ردیف خروجی: عنوان در یک سمت و مقدار در سمت دیگر.
    long=True برای مقدارهای بلند که در پنجرهٔ باریک باید بشکنند."""
    row = action_row(title)
    lbl = Gtk.Label(label="—", selectable=True, xalign=0)
    if long:
        lbl.set_wrap(True)
        lbl.set_width_chars(16)
        lbl.set_max_width_chars(40)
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


class RateRow(Adw.ActionRow):
    """ردیف «۱ یورو = [ … ] ریال» برای نوشتن نرخ مستقیم یک جفت ارز.

    خانه با نرخی که الان در محاسبه به کار می‌رود پر می‌شود؛ نوشتن عدد نرخ مستقیم آن جفت را
    ذخیره می‌کند و on_change را صدا می‌زند. خالی کردن خانه (برای جفت بی‌دلار) نرخ مستقیم را پاک
    می‌کند تا تبدیل دوباره از راه دلار باشد. زیرنویس روش تبدیل و نمونه بودن نرخ را نشان می‌دهد."""

    def __init__(self, app_state, src: str, dst: str, on_change=None, today: bool = True):
        super().__init__()
        self.set_use_markup(False)
        self.app_state = app_state
        self.on_change = on_change
        self.base, self.quote = currency.canonical_pair(src, dst)
        self.set_title(t("rate.today" if today else "rate.pair", base=ccy_name(self.base)))
        self.warn = Gtk.Image(icon_name="dialog-warning-symbolic", valign=Gtk.Align.CENTER)
        self.warn.add_css_class("warning")
        self._warn_shown = False
        self.entry = Gtk.Entry(width_chars=11, max_width_chars=14, valign=Gtk.Align.CENTER,
                               input_purpose=Gtk.InputPurpose.NUMBER)
        self.entry.add_css_class("numeric")
        if not is_fa():
            self.entry.set_alignment(1.0)     # عدد در انگلیسی راست‌چین
        self.entry.set_tooltip_text(t("rate.tooltip", base=ccy_name(self.base), quote=ccy_name(self.quote)))
        unit = Gtk.Label(label=ccy_name(self.quote), valign=Gtk.Align.CENTER)
        self.add_suffix(self.entry)
        self.add_suffix(unit)
        self.set_activatable_widget(self.entry)
        self._updating = False
        self._editing = False
        self._value = None
        # نرخ تازه پس از توقف تایپ ذخیره می‌شود، نه با هر کلید (هر ذخیره یک نوشتن در دیسک است)
        self._commit_later = gtk_debouncer(self._commit)
        self.entry.connect("changed", self._on_changed)
        self.entry.connect("activate", lambda *_: self._commit_later.flush())
        focus = Gtk.EventControllerFocus()
        focus.connect("enter", self._on_focus, True)
        focus.connect("leave", self._on_focus, False)
        self.entry.add_controller(focus)
        # با نمایش دوباره (مثلاً برگشتن به صفحه) نرخی که جای دیگر عوض شده نشان داده شود
        self.connect("map", lambda *_: self.refresh())
        self.refresh()

    @property
    def direct_only(self) -> bool:
        return "USD" not in (self.base, self.quote)

    def status(self) -> dict:
        return self.app_state.rate_status(self.base, self.quote)

    def _on_focus(self, _c, inside):
        self._editing = inside
        if not inside:
            self._commit_later.flush()
            self.refresh()

    def refresh(self):
        info = self.status()
        if not self._editing:
            self._updating = True
            self.entry.set_text(frate(info["rate"]))
            self.entry.remove_css_class("error")
            self._updating = False
        self._show(info)

    def _show(self, info):
        if info["how"] == "via_usd":
            sub = t("rate.via_usd")
            if info["placeholder"]:
                sub += t("sep") + t("rate.placeholder")
        else:
            # نرخ دلاری خود جفت: یا نمونهٔ برنامه است یا نرخی که کاربر نوشته
            sub = t("rate.placeholder") if info["placeholder"] else t("rate.direct")
        self.set_subtitle(sub)
        # نشانهٔ هشدار فقط وقتی هست که لازم است؛ نشانهٔ پنهان هم عنوان را جابه‌جا می‌کرد
        if info["placeholder"] != self._warn_shown:
            if info["placeholder"]:
                self.add_prefix(self.warn)
            else:
                self.remove(self.warn)
            self._warn_shown = info["placeholder"]
        self.uses = info["how"]

    def _on_changed(self, *_):
        if self._updating:
            return
        text = self.entry.get_text().strip()
        try:
            if not text:
                if not self.direct_only:
                    raise ValueError("empty")
                value = None
            else:
                value = pnum(text)
                if value <= 0 or not math.isfinite(value):
                    raise ValueError("rate")
        except ValueError:
            self.entry.add_css_class("error")
            self._commit_later.cancel()
            return
        self.entry.remove_css_class("error")
        self._value = value
        self._commit_later.trigger()

    def _commit(self):
        self.app_state.set_pair(self.base, self.quote, self._value)
        self._show(self.status())
        if self.on_change:
            self.on_change()


def rate_row_for_display(app_state, on_change=None):
    """ردیف نرخ روز برای صفحه‌های کاری؛ فقط وقتی واحد بازار با واحد نمایش فرق دارد."""
    if currency.major(CTX.native) == currency.major(CTX.display):
        return None
    return RateRow(app_state, CTX.native, CTX.display, on_change)
