"""ابزارهای مشترک رابط: قالب اعداد و مبالغ به زبان و واحد پول انتخابی، و ردیف‌های ورودی."""
from __future__ import annotations

import datetime as dt
import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from .. import i18n  # noqa: E402
from ..core import currency, jalali  # noqa: E402
from ..core.jalali import to_latin_digits, to_persian_digits  # noqa: E402
from ..i18n import t  # noqa: E402


class _Ctx:
    """وضعیت نمایش: بازار، محصول، واحد پول بومی و نمایش و نرخ‌ها."""
    native = "IRR"
    display = "IRR"
    usd_irr = currency.DEFAULT_USD_IRR
    rates: dict = dict(currency.DEFAULT_RATES)
    market = "tse"
    product = "stock"
    index = False


CTX = _Ctx()


def configure(market: str, native: str, display: str, usd_irr: float, rates: dict | None = None,
              product: str = "", index: bool = False):
    CTX.market, CTX.native, CTX.display, CTX.usd_irr = market, native, display, usd_irr
    CTX.product, CTX.index = product, index
    if rates is not None:
        CTX.rates = rates


def variant(key: str | None = None, index: bool | None = None) -> str:
    """پسوند رشته‌های وابسته به بازار: tse، us و crypto خودشان؛ بازارهای جهانی stock یا index."""
    key = key or CTX.market
    if key in ("tse", "us", "crypto"):
        return key
    return "index" if (CTX.index if index is None else index) else "stock"


def is_fa() -> bool:
    return i18n.lang() == "fa"


def digits(s: str) -> str:
    return to_persian_digits(s) if is_fa() else s


def fnum(x: float | None, dec: int = 0, sign: bool = False) -> str:
    """عدد با جداکنندهٔ هزارگان؛ در فارسی رقم فارسی و منفی داخل پرانتز."""
    if x is None:
        return t("unlimited")
    s = f"{abs(x):,.{dec}f}"
    neg = x < 0 and round(abs(x), dec) != 0
    if is_fa():
        s = to_persian_digits(s.replace(",", "٬").replace(".", "٫"))
        return f"({s})" if neg else s
    return f"-{s}" if neg else s


def fqty(x: float) -> str:
    """تعداد قرارداد؛ کسری فقط وقتی لازم است."""
    if abs(x - round(x)) < 1e-9:
        return fnum(x, 0)
    return fnum(x, 2).rstrip("0").rstrip("٫.")


def fpct(x: float, dec: int = 1) -> str:
    return fnum(x, dec) + ("٪" if is_fa() else "%")


def price_dec(x: float | None = None) -> int:
    """تعداد رقم اعشار برای قیمت‌های بومی بازار."""
    if CTX.native == "IRR":
        return 0
    if x is not None and abs(x) >= 10_000:
        return 0
    if CTX.native == "JPY":
        return 0 if x is None or abs(x) >= 100 else 1
    return 2


def fprice(x: float | None) -> str:
    """قیمت به واحد بومی بازار، بدون نام واحد."""
    if x is None:
        return t("unlimited")
    return fnum(x, price_dec(x))


def ccy_name(ccy: str) -> str:
    return t("ccy_unit." + ccy)


def to_display(x: float | None) -> float | None:
    return currency.convert(x, CTX.native, CTX.display, CTX.usd_irr, CTX.rates)


def _small_dec(a: float, base: int) -> int:
    """برای مبالغ خیلی کوچک (مثل کارمزد یک قرارداد کوچک) رقم اعشار بیشتر."""
    if base == 0 or a == 0 or a >= 0.995:
        return base
    return min(6, max(base, -math.floor(math.log10(a)) + 2))


def fmoney(x: float | None, sign: bool = False, pos: str | None = None, neg: str | None = None,
           convert: bool = True, irr_dec: int = 0) -> str:
    """مبلغ به واحد پول نمایش. ورودی به واحد بومی بازار است و تبدیل می‌شود.
    با sign=True به جای علامت، واژهٔ سود/زیان (یا واژه‌های دلخواه) می‌آید."""
    if x is None:
        return t("unlimited")
    v = to_display(x) if convert else x
    ccy = CTX.display if convert else CTX.native
    if sign:
        word = (pos or t("profit")) if v > 0 else (neg or t("loss"))
        if _is_zero(v, ccy, irr_dec):
            return _fmt_ccy(0.0, ccy, irr_dec)
        return f"{word} {_fmt_ccy(abs(v), ccy, irr_dec)}"
    return _fmt_ccy(v, ccy, irr_dec)


def _dec_for(v: float, ccy: str, irr_dec: int) -> int:
    if ccy == "IRR":
        return irr_dec
    return _small_dec(abs(v), currency.decimals(ccy))


def _is_zero(v: float, ccy: str, irr_dec: int) -> bool:
    return round(abs(v), _dec_for(v, ccy, irr_dec)) == 0


def _fmt_ccy(v: float, ccy: str, irr_dec: int = 0) -> str:
    dec = _dec_for(v, ccy, irr_dec)
    if is_fa():
        return f"{fnum(v, dec)} {ccy_name(ccy)}"
    pre, suf = currency.SYMBOLS.get(ccy, ("", " " + ccy))
    s = f"{pre}{abs(v):,.{dec}f}{suf}"
    return f"-{s}" if v < 0 and round(abs(v), dec) != 0 else s


def money_units(peak: float) -> tuple[float, str]:
    """واحد فشرده برای جدول‌ها: (مقسوم‌علیه، نام واحد) بر پایهٔ بزرگ‌ترین مقدار به واحد نمایش."""
    name = ccy_name(CTX.display)
    big = 1e8 if CTX.display in ("IRR", "JPY", "INR") else 1e6
    if peak >= big:
        return 1e6, t("unit.m_ccy", ccy=name)
    if peak >= (1e5 if big == 1e8 else 1e4):
        return 1e3, t("unit.k_ccy", ccy=name)
    return 1, name


def short_money(v: float) -> str:
    """برچسب کوتاه محور نمودار (مقدار به واحد نمایش)."""
    a = abs(v)
    if a >= 1e9:
        body = fnum(v / 1e9, 1) + " " + t("unit.b_word")
    elif a >= 1e6:
        body = fnum(v / 1e6, 1) + " " + t("unit.m_word")
    elif a >= 1e4:
        body = fnum(v / 1e3, 0) + " " + t("unit.k_word")
    elif a >= 10 or currency.decimals(CTX.display) == 0:
        body = fnum(v, 0)
    else:
        body = fnum(v, 2)
    if is_fa():
        return body
    pre, _ = currency.SYMBOLS.get(CTX.display, ("", ""))
    pre = pre.strip() if len(pre.strip()) <= 3 and pre.strip() else ""
    if not pre or CTX.display == "IRR":
        return body
    return "-" + pre + body.lstrip("-") if body.startswith("-") else pre + body


# --- تاریخ: فارسی شمسی، انگلیسی میلادی (YYYY-MM-DD)
def fdate(d: dt.date) -> str:
    return jalali.fmt(d) if is_fa() else d.isoformat()


def parse_date(text: str) -> dt.date:
    if is_fa():
        return jalali.parse(text)
    s = to_latin_digits(text.strip()).replace("/", "-").replace(".", "-")
    return dt.date.fromisoformat("-".join(p.zfill(2) for p in s.split("-")))


def today_str() -> str:
    return fdate(dt.date.today())


def pnum(text: str) -> float:
    """متن ورودی کاربر (با رقم فارسی یا انگلیسی و جداکننده) را به عدد تبدیل می‌کند."""
    t_ = to_latin_digits(text.strip())
    t_ = t_.replace("٬", "").replace(",", "").replace("٫", ".").replace("/", ".").replace(" ", "")
    t_ = t_.replace("%", "").replace("٪", "").replace("$", "").replace("€", "").replace("£", "")
    if not t_:
        raise ValueError("empty")
    return float(t_)


def num_text(x: float) -> str:
    """عدد برای پر کردن خانهٔ ورودی (بدون جداکننده)."""
    s = f"{x:.6f}".rstrip("0").rstrip(".") if abs(x - round(x)) > 1e-9 else str(int(round(x)))
    return digits(s.replace(".", "٫") if is_fa() else s)


def bidi(text: str) -> str:
    """متن کاربر (مثل نماد) را با نشانهٔ جهت زبان رابط محصور می‌کند تا با متن کنارش قاطی نشود."""
    m = "\u200f" if is_fa() else "\u200e"
    return f"{m}{text}{m}"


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


def num_row(title: str, default: str = "", on_change=None) -> Adw.EntryRow:
    row = plain(Adw.EntryRow())
    row.set_title(title)
    row.set_text(digits(default))
    row.set_input_purpose(Gtk.InputPurpose.NUMBER)
    if on_change:
        row.connect("changed", lambda *_: on_change())
    return row


def text_row(title: str, default: str = "", on_change=None) -> Adw.EntryRow:
    row = plain(Adw.EntryRow())
    row.set_title(title)
    row.set_text(default)
    if on_change:
        row.connect("changed", lambda *_: on_change())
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
