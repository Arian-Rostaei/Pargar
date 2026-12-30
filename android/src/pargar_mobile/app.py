"""پرگار برای اندروید: رابط Toga روی هستهٔ مشترک پرگار (بدون اینترنت).

فارسی (پیش‌فرض، راست‌به‌چپ، تاریخ شمسی) و انگلیسی (چپ‌به‌راست، میلادی).
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import traceback
from pathlib import Path

import toga
from toga.style.pack import BOLD, COLUMN, LEFT, LTR, RIGHT, ROW, RTL, Pack

import pargar
from pargar import fmt, i18n
from pargar.debounce import DELAY_MS, Debouncer, flush_all
from pargar.core import currency
from pargar.core import markets as MK
from pargar.i18n import t
from pargar.state import AppState

from . import logic as L
from . import perf
from . import platform as PF
from .chart import PayoffChart

perf.install_layout_batching()

FONT = "Vazirmatn"
PAGES = ("calc", "strategy", "margin", "fees", "journal")
RES = Path(__file__).parent / "resources"
PT = 4 / 3      # پوینت فونت Toga به dp؛ پهنای حروف در text_width کمی بیشتر از واقعی است


def debouncer(fn, delay_ms: int = DELAY_MS) -> Debouncer:
    """محاسبه یا ذخیره پس از توقف تایپ (حلقهٔ asyncio برنامه)."""
    def schedule(ms, cb):
        try:
            return asyncio.get_event_loop().call_later(ms / 1000, cb)
        except RuntimeError:
            cb()
            return None

    def cancel(h):
        if h is not None:
            h.cancel()
    return Debouncer(fn, schedule, cancel, delay_ms)


def _ready():
    """نشانهٔ آماده بودن رابط در logcat (برای عکس‌گیری خودکار)."""
    print("PARGAR_READY", flush=True)


def register_fonts() -> str:
    """فونت وزیرمتن (همان فونت برنامهٔ رومیزی) را ثبت می‌کند؛ اگر نشد فونت سیستم."""
    base = Path(pargar.__file__).parent / "fonts"
    try:
        if (base / "Vazirmatn-Regular.ttf").is_file():
            toga.Font.register(FONT, str(base / "Vazirmatn-Regular.ttf"))
            toga.Font.register(FONT, str(base / "Vazirmatn-Bold.ttf"), weight=BOLD)
            return FONT
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    return "sans-serif"


class UI:
    """ابزار ساخت ویجت با جهت متن زبان فعلی."""

    def __init__(self, app):
        self.app = app

    @property
    def rtl(self) -> bool:
        return i18n.lang() == "fa"

    @property
    def start(self):
        return RIGHT if self.rtl else LEFT

    @property
    def end(self):
        return LEFT if self.rtl else RIGHT

    def S(self, **kw) -> Pack:
        kw.setdefault("text_direction", RTL if self.rtl else LTR)
        kw.setdefault("font_family", self.app.font)
        return Pack(**kw)

    def col(self, children=(), **kw) -> toga.Box:
        return toga.Box(children=list(children), style=self.S(direction=COLUMN, **kw))

    def row(self, children=(), **kw) -> toga.Box:
        kw.setdefault("align_items", "center")
        return toga.Box(children=list(children), style=self.S(direction=ROW, **kw))

    @property
    def content_w(self) -> float:
        """پهنای محتوای صفحه (dp) پس از حاشیه‌های دو طرف."""
        return max(PF.screen_width_dp() - 28, 200)

    def label(self, text, size=14, bold=False, dim=False, align=None, wrap: float | None = 0, **kw) -> toga.Label:
        """wrap: چند dp از پهنای صفحه کم شود (برای ویجت‌های کنار برچسب)؛ None یعنی نشکن.
        برچسب Toga در اندروید خودش نمی‌شکند و متن بلند از صفحه بیرون می‌زد."""
        st = dict(font_size=size, text_align=align or self.start)
        if bold:
            st["font_weight"] = BOLD
        if dim:
            st["color"] = "#9a9a9a" if self.app.dark else "#6b6b6b"
        st.update(kw)
        lbl = toga.Label("", style=self.S(**st))
        lbl._wrap = None if wrap is None else (wrap, size * (1.08 if bold else 1.0))
        self.set_text(lbl, text)
        return lbl

    def set_text(self, lbl: toga.Label, text: str):
        w = getattr(lbl, "_wrap", None)
        if w is not None and text:
            # اندازهٔ فونت Toga به پوینت است: ۱pt = ۴/۳ dp
            text = L.wrap_text(text, self.content_w - w[0], w[1] * PT)
        if lbl.text != text:
            lbl.text = text

    def title(self, text) -> toga.Label:
        return self.label(text, size=16, bold=True, margin=(14, 0, 2, 0),
                          color="#5ed39a" if self.app.dark else "#1c8a5a")

    def button(self, text, on_press, **kw) -> toga.Button:
        kw.setdefault("margin", (4, 0))
        return toga.Button(text, on_press=on_press, style=self.S(font_size=14, **kw))

    def divider(self):
        return toga.Divider(style=Pack(margin=(8, 0)))


class _Hidden:
    """جانشین ویجت برای فیلد پنهان (مقدار پیش‌فرض، بی هزینهٔ ساختن TextInput در اندروید)."""

    def __init__(self, f):
        if f.kind == "choice":
            self.value = f.options[int(f.default or 0)] if f.options else None
        elif f.kind == "switch":
            self.value = f.default in ("1", "true")
        else:
            self.value = f.default or ""


class Form:
    """فیلدهای ورودی یک صفحه (از logic.Field).

    برای کم کردن ویجت‌ها هر فیلد جعبهٔ جدا ندارد (برچسب و خانه مستقیم در جعبهٔ فرم‌اند).
    lazy=True: ساختن در steps() گام به گام انجام می‌شود (برای ساختن صفحه در چند تکه)."""

    def __init__(self, ui: UI, fields: list[L.Field], on_change, on_rate=None, lazy=False):
        self.ui = ui
        self.field_list = fields
        self.fields = {f.key: f for f in fields}
        self.on_change = on_change
        self.on_rate = on_rate
        self.inputs: dict[str, object] = {}
        self.hints: dict[str, toga.Label] = {}
        self.rows: dict[str, object] = {}
        self._errors: dict[str, str | None] = {}
        self._quiet = False
        self.box = ui.col()
        if not lazy:
            for _ in self.steps():
                pass

    def steps(self):
        for f in self.field_list:
            if not f.visible:
                # فیلد پنهان (در این بازار به کار نمی‌آید) ویجتی نمی‌سازد؛ فقط مقدارش نگه داشته می‌شود
                self.inputs[f.key] = _Hidden(f)
                continue
            for w in self._build(f):
                self.box.add(w)
            yield
        # «بعدی» در صفحه‌کلید به خانهٔ بعدی می‌رود، «تمام» صفحه‌کلید را می‌بندد (و محاسبه انجام می‌شود)
        texts = [self.inputs[f.key] for f in self.field_list if f.kind in ("num", "text", "rate") and f.visible]
        for w in texts:
            w.on_lose_focus = lambda _w: flush_all()
        PF.chain_inputs(texts)

    def _build(self, f: L.Field) -> list:
        ui = self.ui
        top = 6
        if f.kind == "choice":
            w = toga.Selection(items=f.options, style=ui.S(flex=1, font_size=14),
                               on_change=lambda _w, k=f.key: self._changed(k))
            if f.default:
                w.value = f.options[int(f.default)]
            out = [ui.label(f.label, size=13, dim=True, margin=(top, 0, 0, 0)), w]
        elif f.kind == "switch":
            w = toga.Switch("", on_change=lambda _w, k=f.key: self._changed(k), style=ui.S())
            w.value = f.default in ("1", "true")
            out = [ui.row([ui.label(f.label, flex=1, wrap=72), w], margin=(top, 0, 0, 0))]
        elif f.kind == "rate":
            w = toga.TextInput(value=f.default, style=ui.S(flex=1, font_size=15, text_align=LEFT),
                               on_change=lambda _w, k=f.key: self._changed(k))
            PF.numeric_input(w)
            # واحد (ارز مقصد) در خود برچسب، بی جعبه و برچسب جدا کنار خانه
            out = [ui.label(f"{f.label} … {fmt.ccy_name(f.pair[1])}", size=13, dim=True,
                            margin=(top, 0, 0, 0)), w]
        else:
            w = toga.TextInput(value=f.default, style=ui.S(flex=1, font_size=15,
                                                           text_align=LEFT if f.kind == "num" else ui.start),
                               on_change=lambda _w, k=f.key: self._changed(k))
            if f.kind == "num":
                PF.numeric_input(w)
            out = [ui.label(f.label, size=13, dim=True, margin=(top, 0, 0, 0)), w]
        if f.hint:
            h = ui.label(f.hint, size=12, dim=True)
            self.hints[f.key] = h
            out.append(h)
        self.inputs[f.key] = w
        self.rows[f.key] = out[0]
        return out

    def _changed(self, key):
        if self._quiet:
            return
        f = self.fields[key]
        if f.kind == "rate" and self.on_rate:
            self.on_rate(self, f)
            return
        self.on_change(key)

    def value(self, key):
        f = self.fields[key]
        w = self.inputs[key]
        if f.kind == "choice":
            try:
                return str(f.options.index(w.value))
            except ValueError:
                return "0"
        if f.kind == "switch":
            return bool(w.value)
        return w.value or ""

    def values(self) -> dict:
        return {k: self.value(k) for k, f in self.fields.items() if f.kind != "rate"}

    def set_value(self, key, text):
        w = self.inputs[key]
        if (w.value or "") == text:
            return
        self._quiet = True
        try:
            w.value = text
        finally:
            self._quiet = False

    def set_error(self, key, msg):
        if self._errors.get(key) != msg:
            self._errors[key] = msg
            PF.set_error(self.inputs[key], msg)

    def set_hint(self, key, text):
        if key in self.hints:
            self.ui.set_text(self.hints[key], text)

    def mark(self, bad: str | None):
        """نشانهٔ خطا فقط وقتی عوض شود به اندروید فرستاده می‌شود (نه برای همهٔ خانه‌ها در هر محاسبه)."""
        for k, f in self.fields.items():
            if f.kind in ("num", "text", "rate") and f.visible:
                want = "!" if k == bad else None
                if self._errors.get(k) != want:
                    self._errors[k] = want
                    PF.set_error(self.inputs[k], want)


class Results:
    """بخش‌های خروجی (عنوان، توضیح و جدول برچسب/مقدار).

    هر بخش فقط دو برچسب چندسطری کنار هم دارد (ستون عنوان‌ها و ستون مقدارها) به‌جای یک جعبه
    و دو برچسب برای هر ردیف؛ شکستن عنوان‌های بلند را خود برنامه انجام می‌دهد و به همان
    اندازه سطر خالی در ستون مقدار می‌گذارد (وزیرمتن معمولی و پررنگ ارتفاع سطر یکسان دارند)."""

    def __init__(self, ui: UI):
        self.ui = ui
        self.box = ui.col()
        self._shape = None
        self._parts: list[tuple[toga.Label, toga.Label, toga.Label]] = []

    def _columns(self, rows) -> tuple[str, str]:
        ui = self.ui
        if not rows:
            return "", ""
        room = max(max(L.text_width(v, 14 * PT * 1.05) for _, v in rows) + 16, 80)
        width = ui.content_w - room
        keys, vals = [], []
        for k, v in rows:
            kw = L.wrap_text(k, width, 14 * PT)
            keys.append(kw)
            vals.append(v + "\n" * kw.count("\n"))
        return "\n".join(keys), "\n".join(vals)

    def show(self, sections: list[L.Section]):
        shape = tuple((s.title, len(s.rows)) for s in sections)
        if shape != self._shape:
            self._shape = shape
            ui = self.ui
            self.box.clear()
            self._parts = []
            for s in sections:
                title = ui.title(s.title)
                d = ui.label("", size=12, dim=True)
                keys = ui.label("", size=14, flex=1, wrap=None)
                vals = ui.label("", size=14, bold=True, align=ui.end, wrap=None,
                                margin=(0, 0, 0, 6) if not ui.rtl else (0, 6, 0, 0))
                self.box.add(title, d, ui.row([keys, vals], margin=(5, 0), align_items="start"))
                self._parts.append((d, keys, vals))
        for (d, keys, vals), s in zip(self._parts, sections):
            self.ui.set_text(d, s.desc)
            kt, vt = self._columns(s.rows)
            if keys.text != kt:
                keys.text = kt
            if vals.text != vt:
                vals.text = vt


class Page:
    """صفحهٔ ساده: فرم ورودی + نتیجه.

    ساختن ویجت‌ها در build() گام به گام انجام می‌شود (برنامه میان گام‌ها فرصت رسم دارد)؛
    محاسبه در رشتهٔ پس‌زمینه (prepare → compute) و فقط اعمال نتیجه روی رشتهٔ رابط."""

    name = ""

    def __init__(self, app: "PargarApp"):
        self.app = app
        self.st = app.st
        self.ui = app.ui
        self._recalc_later = debouncer(self._run)
        self._rate_later = debouncer(self._commit_rate)
        self._pending_rate = None
        self._gen = 0
        self.box = self.ui.col(margin=(4, 14, 24, 14))
        self.scroll = None      # ظرف لغزندهٔ زبانه (برنامه می‌گذارد)

    def build(self):
        """گام‌های ساختن صفحه (generator)."""
        return
        yield

    def after_build(self):
        """پس از وصل شدن صفحه به زبانه: نخستین محاسبه."""
        self.app.defer(self._run)

    def schedule(self, *_):
        """هر کلید فقط زمان‌سنج را از نو شروع می‌کند؛ محاسبه ۲۵۰ میلی‌ثانیه پس از آخرین کلید."""
        self._recalc_later.trigger()

    def prepare(self):
        """روی رشتهٔ رابط: ورودی‌ها را می‌خواند و (compute, apply) برمی‌گرداند یا None."""
        return None

    def _run(self):
        """محاسبه در پس‌زمینه؛ نتیجهٔ کهنه (اگر در این فاصله ورودی عوض شده) کنار گذاشته می‌شود."""
        self._gen += 1
        gen = self._gen
        try:
            job = self.prepare()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            return
        if job is None:
            return
        compute, apply = job

        def done(res):
            if gen == self._gen:
                apply(res)
        self.app.run_bg(self.name, compute, done)

    def recalc(self):
        """همان محاسبه، هم‌زمان (برای آزمون‌ها و سنجش)."""
        job = self.prepare()
        if job is not None:
            compute, apply = job
            apply(_safe(compute))

    def on_rate(self, form: Form, f: L.Field):
        """نرخ روز ارز تایپ شد: فقط بررسی؛ ذخیره در دیسک و به‌روزرسانی صفحه‌های دیگر پس از توقف تایپ."""
        text = form.inputs[f.key].value
        if not L.rate_text_ok(f.pair, text):
            form.set_error(f.key, "!")
            self._rate_later.cancel()
            return
        form.set_error(f.key, None)
        self._pending_rate = (form, f, text)
        self._rate_later.trigger()

    def _commit_rate(self):
        if self._pending_rate is None:
            return
        form, f, text = self._pending_rate
        self._pending_rate = None
        try:
            info = L.set_rate(self.st, f.pair, text)
        except ValueError:
            form.set_error(f.key, "!")
            return
        form.set_hint(f.key, L.rate_hint(info))
        self.after_rate(form, f)
        self.app.rates_changed(self)
        self._run()

    def after_rate(self, form, f):
        pass

    def refresh_rates(self):
        """نرخی که در صفحهٔ دیگری عوض شد اینجا هم دیده شود."""
        for form in self.forms():
            for k, f in form.fields.items():
                if f.kind == "rate":
                    info = self.st.rate_status(*f.pair)
                    form.set_value(k, L.rate_text(info["rate"]))
                    form.set_hint(k, L.rate_hint(info))
        self.schedule()

    def forms(self):
        return [self.form] if getattr(self, "form", None) else []


def _safe(fn):
    """نتیجهٔ محاسبه یا خطای ورودی (به‌جای پرتاب، تا از رشتهٔ پس‌زمینه برگردد)."""
    try:
        return fn()
    except ValueError as e:     # FieldError هم ValueError است
        return e


class FormPage(Page):
    fields_fn = None
    calc_fn = None
    desc_fn = None

    def build(self):
        ui = self.ui
        if self.desc_fn:
            self.box.add(ui.label(type(self).desc_fn(self.st), size=12, dim=True, margin=(8, 0, 0, 0)))
        self.form = Form(ui, type(self).fields_fn(self.st), self.on_field, self.on_rate, lazy=True)
        self.box.add(self.form.box)
        yield
        yield from self.form.steps()
        self.results = Results(ui)
        self.box.add(self.results.box)
        yield from self.build_more()

    def build_more(self):
        return
        yield

    def on_field(self, key):
        self.schedule()

    def compute(self, vals):
        return type(self).calc_fn(self.st, vals)

    def prepare(self):
        vals = self.form.values()
        return (lambda: self.compute(vals)), self.apply

    def apply(self, out):
        if isinstance(out, L.FieldError):
            self.form.mark(out.key)
            return
        if isinstance(out, Exception):
            return
        self.form.mark(None)
        if isinstance(out, tuple):
            out, updates = out
            for k, v in updates.items():
                self.form.set_value(k, v)
        self.results.show(out)


class CalcPage(FormPage):
    name = "calc"
    fields_fn = staticmethod(L.calc_fields)
    calc_fn = staticmethod(L.calc)
    desc_fn = staticmethod(L.calc_desc)


class MarginPage(FormPage):
    name = "margin"
    fields_fn = staticmethod(L.margin_fields)
    calc_fn = staticmethod(L.margin_calc)
    desc_fn = staticmethod(L.margin_desc)

    def __init__(self, app):
        super().__init__(app)
        self._save_later = debouncer(self._save_coeffs)

    def _save_coeffs(self):
        try:
            L.save_margin_coeffs(self.st, self.form.values())
        except ValueError:
            pass

    def on_field(self, key):
        if key.startswith("coef_"):
            # ضرایب پس از توقف تایپ ذخیره می‌شوند، نه با هر کلید
            self._save_later.trigger()
        self.schedule()


class FeesPage(FormPage):
    name = "fees"
    fields_fn = staticmethod(L.fees_fields)
    calc_fn = staticmethod(L.fees_calc)
    desc_fn = staticmethod(lambda st: t("fees.trade_desc"))

    def __init__(self, app):
        super().__init__(app)
        self._fees_pending = {}
        self._fees_later = debouncer(self._save_fees)
        self.rates_usd = self.rates_direct = self.fee_form = None

    def build_more(self):
        ui = self.ui
        self.box.add(ui.divider())
        self.box.add(ui.title(t("settings.title")))
        self.box.add(ui.label(t("settings.desc"), size=12, dim=True))
        # فهرست نرخ‌ها (۲۳ خانهٔ ورودی، گران‌ترین بخش ساختن این صفحه در اندروید) با دکمه باز می‌شود
        # و نخستین بار گام به گام ساخته می‌شود؛ نرخ روز ارز صفحهٔ فعلی در خود همان صفحه هم هست
        self.rates_btn = ui.button(t("settings.rates_show"), self.toggle_rates)
        self.box.add(self.rates_btn)
        self.rates_box = ui.col()
        self.box.add(self.rates_box)
        self._rates_open = False
        yield
        fee_fields = L.settings_fee_fields(self.st)
        if fee_fields:
            title = (t("settings.gen_fees", market=t("market." + self.st.market_key))
                     if self.st.market_key in MK.GENERIC else t("page.fees"))
            self.box.add(ui.title(title))
            if self.st.market_key in MK.GENERIC:
                self.box.add(ui.label(t("settings.gen_fees_sub"), size=12, dim=True))
            self.fee_form = Form(ui, fee_fields, self.on_fee, lazy=True)
            self.box.add(self.fee_form.box)
            yield from self.fee_form.steps()

    def toggle_rates(self, *_):
        if self.rates_usd is None:
            if getattr(self, "_rates_building", False):
                return
            self._rates_building = True
            self.rates_btn.text = t("common.loading")
            self.app.run_steps(self._build_rates(), self._rates_built)
            return
        self._rates_open = not self._rates_open
        self.rates_box.style.display = "pack" if self._rates_open else "none"
        self.rates_btn.text = t("settings.rates_hide") if self._rates_open else t("settings.rates_show")

    def _build_rates(self):
        ui = self.ui
        box = ui.col()      # جدا از صفحه ساخته می‌شود و یک‌جا افزوده می‌شود (یک چیدمان)
        usd, direct = L.rate_fields(self.st)
        box.add(ui.title(t("settings.rates_usd")))
        box.add(ui.label(t("settings.rates_sub"), size=12, dim=True))
        ru = Form(ui, usd, self.on_field, self.on_rate, lazy=True)
        box.add(ru.box)
        yield from ru.steps()
        box.add(ui.title(t("settings.rates_direct")))
        box.add(ui.label(t("settings.rates_direct_sub"), size=12, dim=True))
        rd = Form(ui, direct, self.on_field, self.on_rate, lazy=True)
        box.add(rd.box)
        yield from rd.steps()
        self._new_rates = (box, ru, rd)

    def _rates_built(self):
        box, self.rates_usd, self.rates_direct = self._new_rates
        self.rates_box.add(box)
        self._rates_open = True
        self._rates_building = False
        self.rates_btn.text = t("settings.rates_hide")

    def forms(self):
        return [f for f in (getattr(self, "form", None), self.rates_usd, self.rates_direct) if f]

    def after_rate(self, form, f):
        # نرخ یک جفت روی نرخ‌های دیگر (از راه دلار) اثر دارد
        for other in (self.rates_usd, self.rates_direct):
            if other is None:
                continue
            for k, g in other.fields.items():
                if g.kind == "rate" and k != f.key:
                    info = self.st.rate_status(*g.pair)
                    other.set_value(k, L.rate_text(info["rate"]))
                    other.set_hint(k, L.rate_hint(info))

    def on_fee(self, key):
        text = self.fee_form.inputs[key].value
        try:
            if fmt.pnum(text) < 0:
                raise ValueError
            self.fee_form.set_error(key, None)
        except ValueError:
            self.fee_form.set_error(key, "!")
            return
        self._fees_pending[key] = text
        self._fees_later.trigger()

    def _save_fees(self):
        pending, self._fees_pending = self._fees_pending, {}
        for key, text in pending.items():
            try:
                L.save_fee(self.st, key, text)
            except ValueError:
                self.fee_form.set_error(key, "!")
        self._run()


class StrategyPage(Page):
    name = "strategy"

    def build(self):
        ui = self.ui
        st = self.st
        app = self.app
        self.v = fmt.variant()
        self.legs = [L.leg_from_dict(d) for d in app.saved_legs.get(self.key(), [])]
        self.box.add(ui.label(L.inputs_desc() + t("sep") + L.style_info(st.market()), size=12, dim=True,
                              margin=(8, 0, 0, 0)))
        self.form = Form(ui, L.strategy_fields(st), lambda k: self.schedule(), self.on_rate, lazy=True)
        self.box.add(self.form.box)
        yield
        yield from self.form.steps()

        self.box.add(ui.title(t("strategy.legs")))
        self.preset = toga.Selection(items=L.preset_names(), on_change=self.on_preset,
                                     style=ui.S(flex=1, font_size=14, margin=(4, 0)))
        self.box.add(self.preset)
        self.legs_box = ui.col()
        self.box.add(self.legs_box)
        self.box.add(ui.row([ui.button("+ " + t("strategy.add_leg"), lambda _w: self.app.edit_leg(self, None), flex=1),
                             ui.button(t("strategy.clear"), lambda _w: self.set_legs([]), flex=1,
                                       margin=(4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0))]))
        self.rebuild_list()
        yield

        self.box.add(ui.title(t("strategy.chart")))
        self.chart_desc = ui.label("", size=12, dim=True)
        self.box.add(self.chart_desc)
        self.chart = PayoffChart(app.font, app.dark)
        self.chart.canvas.style.margin = (6, 0)
        self.box.add(self.chart.canvas)
        yield

        # اگر چه می‌شد
        self.box.add(ui.title(t("whatif.title")))
        self.box.add(ui.label(t("whatif.desc"), size=12, dim=True))
        self.sliders = {}
        # کشیدن لغزنده ده‌ها رویداد می‌سازد؛ محاسبه کمی پس از آخرین حرکت
        self._slide_later = debouncer(self._run, 120)
        for key, title, lo, hi in (("days", "whatif.days", 0, 30), ("iv", "whatif.iv", -30, 30),
                                   ("spot", "whatif.spot", -30, 30)):
            val = ui.label("0", size=14, bold=True, width=56, align=ui.end, wrap=None)
            sl = toga.Slider(min=lo, max=hi, value=0, tick_count=hi - lo + 1, on_change=self.on_slider,
                             style=Pack(flex=1))
            self.sliders[key] = (sl, val)
            self.box.add(ui.label(t(title), size=13, dim=True, margin=(6, 0, 0, 0)))
            self.box.add(ui.row([sl, val]))
        self.box.add(ui.button(t("common.reset"), self.reset_whatif))
        self.results = Results(ui)
        self.box.add(self.results.box)
        yield

        self.box.add(ui.divider())
        self.box.add(ui.title(t("strat.send_title")))
        self.box.add(ui.label(t("strat.send_body"), size=12, dim=True))
        self.prefix = toga.TextInput(placeholder=t("strat.symbol_prefix"), style=ui.S(flex=1, font_size=15))
        self.box.add(self.prefix)
        self.box.add(ui.button(t("strat.to_journal").rstrip("…"), self.send))
        self.status = ui.label("", size=13, dim=True)
        self.box.add(self.status)

    def key(self):
        return f"{self.st.market_key}/{self.st.product}"

    def set_legs(self, legs):
        self.legs = list(legs)
        self.app.saved_legs[self.key()] = [L.leg_to_dict(x) for x in self.legs]
        self.app.save_ui_state()
        self.rebuild_list()
        self.schedule()

    def on_preset(self, w):
        try:
            i = L.preset_names().index(w.value)
        except ValueError:
            return
        if i == 0:
            return
        try:
            legs = L.build_preset(self.st, self.form.values(), i - 1)
        except ValueError:
            return
        self.set_legs(legs)
        w.value = L.preset_names()[0]

    def rebuild_list(self):
        ui = self.ui
        self.legs_box.clear()
        if not self.legs:
            self.legs_box.add(ui.label(t("strategy.no_legs"), bold=True, margin=(6, 0, 0, 0)))
            self.legs_box.add(ui.label(t("strategy.no_legs_sub"), size=12, dim=True))
            return
        for i, leg in enumerate(self.legs):
            text = ui.col([ui.label(L.leg_label(leg, self.v), bold=True, wrap=104),
                           ui.label(L.leg_sub(leg, self.v), size=12, dim=True, wrap=104)], flex=1)
            edit = toga.Button("✎", on_press=lambda _w, i=i: self.app.edit_leg(self, i), style=Pack(width=48))
            rm = toga.Button("✕", on_press=lambda _w, i=i: self.set_legs(self.legs[:i] + self.legs[i + 1:]),
                             style=Pack(width=48))
            self.legs_box.add(ui.row([text, edit, rm], margin=(4, 0)))

    def on_slider(self, *_):
        self._slide_later.trigger()

    def reset_whatif(self, *_):
        for sl, _v in self.sliders.values():
            sl.value = 0
        self.schedule()

    def whatif(self):
        return (round(self.sliders["days"][0].value), round(self.sliders["iv"][0].value) / 100,
                round(self.sliders["spot"][0].value) / 100)

    def prepare(self):
        fwd, ivs, sm = self.whatif()
        vals = self.form.values()
        legs = list(self.legs)
        st = self.st
        return (lambda: (L.strategy_eval(st, vals, legs, fwd, ivs, sm), fwd, ivs, sm)), self.apply

    def apply(self, out):
        if isinstance(out, L.FieldError):
            self.form.mark(out.key)
            return
        if isinstance(out, Exception):
            return
        res, fwd, ivs, sm = out
        self.form.mark(None)
        sl = self.sliders["days"][0]
        hi = max(res.max_days, 1)
        if sl.max != hi:
            sl.max = hi
            sl.tick_count = hi + 1
        fwd = min(fwd, res.max_days)
        for key, text in (("days", fmt.fnum(fwd)), ("iv", ("+" if ivs > 0 else "") + fmt.fnum(ivs * 100)),
                          ("spot", fmt.fpct(sm * 100, 0))):
            lbl = self.sliders[key][1]
            if lbl.text != text:
                lbl.text = text
        self.ui.set_text(self.chart_desc, res.chart_desc)
        self.chart.set_data(res.expiry, res.today, res.spot, res.band)
        self.results.show(res.sections)

    def send(self, *_):
        if not self.legs or not any(leg.kind != "stock" for leg in self.legs):
            self.ui.set_text(self.status, t("strat.err_empty"))
            return
        try:
            n = L.legs_to_journal(self.st, self.form.values(), self.legs, (self.prefix.value or "").strip())
        except ValueError:
            self.ui.set_text(self.status, t("journal.err_input"))
            return
        self.ui.set_text(self.status, t("strat.sent", n=fmt.fnum(n)))
        self.app.journal_changed()


class JournalPage(Page):
    name = "journal"

    def build(self):
        ui = self.ui
        self.summary = Results(ui)
        self.box.add(self.summary.box)
        self.status = ui.label("", size=13, dim=True)
        self.add_btn = ui.button("+ " + t("journal.add"), self.toggle_form, flex=1)
        self.box.add(ui.row([self.add_btn, ui.button(t("journal.export"), self.export, flex=1,
                                                     margin=(4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0))]))
        self.box.add(self.status)
        self.form_box = ui.col()
        self.box.add(self.form_box)
        self.form = None
        self.box.add(ui.title(t("journal.positions")))
        self.pos_box = ui.col()
        self.box.add(self.pos_box)
        self.box.add(ui.title(t("journal.trades")))
        self.tr_box = ui.col()
        self.box.add(self.tr_box)
        self._shown = None
        yield
        self.apply(_safe(self._read()))

    def after_build(self):
        pass    # داده‌ها هنگام ساختن خوانده شدند

    def forms(self):
        return []

    def toggle_form(self, *_):
        ui = self.ui
        if self.form is not None:
            self.form_box.clear()
            self.form = None
            return
        self.form = Form(ui, L.journal_fields(self.st), lambda k: None)
        self.form_box.add(self.form.box)
        self.form_box.add(ui.row([ui.button(t("journal.ok"), self.add_trade, flex=1),
                                  ui.button(t("common.cancel"), self.toggle_form, flex=1,
                                            margin=(4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0))]))

    def add_trade(self, *_):
        try:
            tr = L.journal_trade(self.st, self.form.values())
            self.st.journal.add(tr)
        except L.FieldError as e:
            self.form.mark(e.key)
            self.ui.set_text(self.status, t("journal.err_symbol") if e.key == "symbol" else t("journal.err_input"))
            return
        except ValueError:
            self.ui.set_text(self.status, t("journal.err_input"))
            return
        self.form_box.clear()
        self.form = None
        self.ui.set_text(self.status, t("journal.added"))
        self.reload()

    def _read(self):
        st = self.st
        return lambda: (L.journal_summary(st), L.journal_positions(st), L.journal_trades(st))

    def prepare(self):
        return self._read(), self.apply

    def reload(self):
        """خواندن دفتر (SQLite) در پس‌زمینه، ساختن فهرست روی رشتهٔ رابط."""
        self._run()

    def apply(self, out):
        if isinstance(out, Exception):
            return
        summary, ps, trs = out
        ui = self.ui
        self.summary.show([summary])
        if (ps, trs) == self._shown:
            return      # فهرست همان است: ویجت‌ها دوباره ساخته نمی‌شوند
        self._shown = (ps, trs)
        self.pos_box.clear()
        if not ps:
            self.pos_box.add(ui.label(t("journal.no_positions"), dim=True))
        for title, sub in ps:
            self.pos_box.add(ui.label(title, bold=True, margin=(4, 0, 0, 0)))
            self.pos_box.add(ui.label(sub, size=12, dim=True, margin=(0, 0, 4, 0)))
        self.tr_box.clear()
        if not trs:
            self.tr_box.add(ui.label(t("journal.no_trades"), dim=True))
        for tid, title, sub in trs:
            rm = toga.Button("✕", on_press=lambda _w, tid=tid: self.app.loop.create_task(self.delete(tid)),
                             style=Pack(width=48))
            text = ui.col([ui.label(title, bold=True), ui.label(sub, size=12, dim=True)], flex=1)
            self.tr_box.add(ui.row([text, rm], margin=(4, 0)))

    async def delete(self, tid):
        ok = await self.app.main_window.dialog(toga.ConfirmDialog(t("journal.del_q"), t("journal.del_body")))
        if ok:
            self.st.journal.delete(tid)
            self.reload()

    def export(self, *_):
        name = f"pargar-journal-{dt.date.today().isoformat()}.csv"
        try:
            PF.share_file(name, L.journal_csv(self.st), "text/csv", t("journal.export"))
            self.ui.set_text(self.status, t("journal.exported"))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.ui.set_text(self.status, str(e))


PAGE_CLASSES = {c.name: c for c in (CalcPage, StrategyPage, MarginPage, FeesPage, JournalPage)}


class PargarApp(toga.App):
    def startup(self):
        import time
        self._t_start = time.perf_counter()
        perf.install_android()
        age = perf.process_age_ms()
        if age is not None:
            perf.event("process_to_startup", age)
        perf.event("import_to_startup", perf.ms(perf.T_IMPORT))
        data = Path(self.paths.data)
        data.mkdir(parents=True, exist_ok=True)
        self.st = AppState(data / "journal.db")
        perf.event("startup_state", perf.ms(self._t_start))
        self.font = register_fonts()
        self.dark = PF.dark_mode()
        self.ui = UI(self)
        self.saved_legs = self._load_ui_state()
        self.page_name = "calc"
        self.pages = {}
        self._building = {}     # صفحه‌هایی که ساختنشان (گام به گام) شروع شده
        self._stale = set()     # زبانه‌هایی که هنوز صفحهٔ کهنه (پیش از عوض شدن بازار/زبان) دارند
        self._pump_on = False
        self._pump_delayed = False
        self._bg_ok_at = 0.0
        self._executor = None
        self._icons = {}
        self._pending = 0
        self._quiet = False
        self._ime = False
        self.apply_demo(PF.launch_extra("pargar_demo"))
        L.configure(self.st)
        self.main_window = toga.MainWindow(title=t("app.name"))
        PF.force_ltr_layout()
        self.lang_cmd = toga.Command(self.toggle_lang, text="EN", order=1)
        self.about_cmd = toga.Command(self.about, text="", group=toga.Group.COMMANDS, order=2)
        self.perf_cmd = toga.Command(self.show_perf, text="", group=toga.Group.COMMANDS, order=3)
        self.commands.add(self.about_cmd, self.perf_cmd)
        self.main_window.toolbar.add(self.lang_cmd)
        self.on_exit = self._on_exit
        perf.event("startup_window", perf.ms(self._t_start))
        self._build_shell()
        PF.keep_tabs_attached(self.tabs)
        perf.event("startup_shell", perf.ms(self._t_start))
        self.rebuild()
        self.main_window.show()
        self._install_keyboard()
        perf.event("startup_python", perf.ms(self._t_start))
        PF.after_frame(lambda: PF.after_frame(self._first_frame))

    def _first_frame(self):
        perf.event("startup_first_frame", perf.ms(self._t_start))
        age = perf.process_age_ms()
        if age is not None:
            perf.event("process_to_first_frame", age)

    def _on_exit(self, *_):
        flush_all()
        return True

    # --- حالت نمایشی برای عکس‌گیری خودکار (extra «pargar_demo» در Intent)
    def apply_demo(self, spec: str | None):
        """نمونه: «lang=fa;market=eurex;ccy=IRR;page=strategy;preset=long_straddle;rate=EUR/IRR:1350000»"""
        self.demo_preset = None
        self.demo_focus = None
        self.demo_bench = None
        self.demo_tap = None
        self.demo_switch = None
        self.demo_perf = None
        self.demo_profile = None
        if not spec:
            return
        kv = dict(p.split("=", 1) for p in spec.split(";") if "=" in p)
        st = self.st
        if kv.get("lang") in i18n.LANGS:
            st.set("lang", kv["lang"])
        if kv.get("market") in MK.KEYS:
            st.set("market", kv["market"])
        if kv.get("product") in MK.PRODUCTS[st.market_key]:
            st.set("product", kv["product"])
        if kv.get("ccy") in currency.CURRENCIES:
            st.set("display_ccy", kv["ccy"])
        elif kv.get("ccy") == "native":
            st.display_ccy_set = None
            st.journal.set_setting("display_ccy", "")
        if "rate" in kv:
            pair, val = kv["rate"].split(":")
            a, b = pair.split("/")
            st.set_pair(a, b, float(val))
        if kv.get("page") in PAGES:
            self.page_name = kv["page"]
        self.demo_preset = kv.get("preset")
        self.demo_focus = kv.get("focus")
        self.demo_bench = kv.get("bench")
        self.demo_tap = kv.get("tap")
        self.demo_switch = kv.get("switch")
        self.demo_perf = kv.get("perf")
        self.demo_profile = kv.get("profile")
        if kv.get("whatif"):
            self.demo_whatif = [float(x) for x in kv["whatif"].split(",")]

    # --- حالت رابط (پایه‌های استراتژی) در تنظیمات دفتر ذخیره می‌شود
    def _load_ui_state(self) -> dict:
        try:
            v = json.loads(self.st.journal.get_setting("mobile_legs", "") or "{}")
            return v if isinstance(v, dict) else {}
        except ValueError:
            return {}

    def save_ui_state(self):
        self.st.journal.set_setting("mobile_legs", json.dumps(self.saved_legs))

    # --- ساخت رابط
    def _build_shell(self):
        """سرصفحه، زبانه‌ها و پنج ظرف لغزنده فقط یک بار ساخته می‌شوند؛ با عوض کردن بازار،
        واحد پول یا زبان فقط برچسب‌ها و صفحهٔ باز از نو ساخته می‌شود."""
        ui = self.ui
        st = self.st
        self.m_sel = toga.Selection(items=L.market_names(), style=ui.S(flex=1, font_size=14),
                                    value=t("market." + st.market_key), on_change=self.on_market)
        self.c_sel = toga.Selection(items=L.currency_names(), style=ui.S(width=104, font_size=14),
                                    value=t("ccy_unit." + st.display_ccy), on_change=self.on_ccy)
        self.p_sel = toga.Selection(items=L.product_names(st), style=ui.S(flex=1, font_size=14),
                                    value=t("prod." + st.product), on_change=self.on_product)
        self.top_row = ui.row([self.m_sel, self.c_sel])
        self.p_row = ui.row([self.p_sel])
        self._p_names = L.product_names(st)
        if len(self._p_names) < 2:
            self.p_row.style.display = "none"
        self.header_box = ui.col([self.top_row, self.p_row], margin=(4, 10, 2, 10))
        self.tab_order = self._order()
        # هر زبانه تا آماده شدن صفحه‌اش «در حال بارگذاری…» نشان می‌دهد، هیچ‌گاه صفحهٔ خالی
        # (نشانه‌ها فقط وقتی ساخته می‌شوند که لازم شوند؛ معمولاً زبانه‌ها پیش از باز شدن آماده‌اند)
        self.loading = {}
        self.holders = [toga.ScrollContainer(horizontal=False, style=Pack(flex=1)) for _ in self.tab_order]
        self.tabs = toga.OptionContainer(
            content=[toga.OptionItem(t("page." + n), h, icon=self._tab_icon(n))
                     for n, h in zip(self.tab_order, self.holders)],
            on_select=self.on_tab, style=Pack(flex=1))
        self.root = toga.Box(children=[self.header_box, self.tabs], style=Pack(direction=COLUMN, flex=1))
        self._shell_lang = i18n.lang()
        self.main_window.content = self.root

    def _loading_box(self):
        ui = self.ui
        lbl = ui.label(t("common.loading"), size=15, dim=True, align="center", wrap=None, flex=1)
        spin = toga.ActivityIndicator(running=True, style=Pack(margin=(0, 8)))
        box = ui.row([spin, lbl], margin=(48, 24))
        box._pg_label = lbl
        return box

    def _show_loading(self, name):
        """صفحهٔ کهنه یا خالی جای خود را به نشانهٔ بارگذاری می‌دهد."""
        holder = self.holders[self.tab_order.index(name)]
        box = self.loading.get(name)
        if box is None:
            box = self.loading[name] = self._loading_box()
        self.ui.set_text(box._pg_label, t("common.loading"))
        if holder.content is not box:
            holder.content = box
        self._stale.discard(name)

    def _order(self):
        order = list(PAGES)
        if self.ui.rtl:
            order.reverse()     # در فارسی نخستین زبانه سمت راست است
        return order

    def _sync_shell(self):
        """برچسب‌ها و جهت سرصفحه و زبانه‌ها را با تنظیمات تازه هماهنگ می‌کند (بی‌ساختن دوباره)."""
        ui = self.ui
        st = self.st
        self._quiet = True
        try:
            lang_changed = self._shell_lang != i18n.lang()
            if lang_changed:
                self._shell_lang = i18n.lang()
                self.m_sel.items = L.market_names()
                self.c_sel.items = L.currency_names()
                d = RTL if ui.rtl else LTR
                for w in (self.m_sel, self.c_sel, self.p_sel, self.top_row, self.p_row, self.header_box):
                    w.style.text_direction = d
                old_order = self.tab_order
                self.tab_order = self._order()
                if old_order != self.tab_order:
                    # ظرف‌ها جای خود را نگه می‌دارند؛ نام صفحه‌ها برعکس می‌شود
                    self.loading = {n: self.loading[o] for n, o in zip(self.tab_order, old_order)
                                    if o in self.loading}
                for item, n in zip(self.tabs.content, self.tab_order):
                    item.text = t("page." + n)
                    try:
                        item.icon = self._tab_icon(n)
                    except Exception:  # noqa: BLE001
                        traceback.print_exc()
            want = t("market." + st.market_key)
            if self.m_sel.value != want:
                self.m_sel.value = want
            want = t("ccy_unit." + st.display_ccy)
            if self.c_sel.value != want:
                self.c_sel.value = want
            names = L.product_names(st)
            if names != self._p_names:
                self._p_names = names
                self.p_sel.items = names
            want = t("prod." + st.product)
            if self.p_sel.value != want:
                self.p_sel.value = want
            self.p_row.style.display = "pack" if len(names) > 1 else "none"
        finally:
            self._quiet = False

    # --- ساختن صفحه‌ها: گام به گام، صفحهٔ باز فوری و بقیه در زمان بیکاری
    def _start(self, name):
        b = self._building.get(name)
        if b is None:
            page = PAGE_CLASSES[name](self)
            b = self._building[name] = {"page": page, "gen": page.build(), "cpu": 0.0,
                                        "t0": __import__("time").perf_counter(), "w0": perf.COUNT["widgets"],
                                        "chunks": 0}
        return b

    def _step(self, name, budget_s):
        """چند گام از ساختن صفحه؛ True یعنی تمام شد."""
        import time
        b = self._start(name)
        t0 = time.perf_counter()
        done = False
        try:
            while True:
                next(b["gen"])
                if time.perf_counter() - t0 >= budget_s:
                    break
        except StopIteration:
            done = True
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            page = Page(self)
            page.box.add(self.ui.label(traceback.format_exc(limit=3), size=11))
            b["page"] = page
            done = True
        b["cpu"] += time.perf_counter() - t0
        b["chunks"] += 1
        if done:
            self._finish(name)
        return done

    def _finish(self, name):
        import time
        b = self._building.pop(name)
        page = b["page"]
        holder = self.holders[self.tab_order.index(name)]
        page.scroll = holder
        self.pages[name] = page
        t1 = time.perf_counter()
        holder.content = page.box
        holder.vertical_position = 0
        self._stale.discard(name)
        attach = perf.ms(t1)
        perf.tab(name, build_ms=b["cpu"] * 1000, attach_ms=attach, wall_ms=perf.ms(b["t0"]),
                 widgets=perf.COUNT["widgets"] - b["w0"], chunks=b["chunks"])
        self._phase(f"{name}:{b['cpu'] * 1000 + attach:.0f}")
        page.after_build()

    def build_page(self, name):
        """صفحه را همین حالا (هم‌زمان) کامل می‌سازد؛ برای حالت نمایشی و سنجش."""
        page = self.pages.get(name)
        if page is not None:
            return page
        while not self._step(name, 10.0):
            pass
        return self.pages[name]

    def _want(self):
        """صفحهٔ بعدی برای ساختن: نخست زبانهٔ باز، سپس بقیه به ترتیب (در زمان بیکاری)."""
        import time
        if self.page_name not in self.pages:
            return self.page_name, True
        if self._ime or self._pending or time.perf_counter() < self._bg_ok_at:
            return None, False
        for n in PAGES:
            if n not in self.pages:
                return n, False
        return None, False

    def _pump_soon(self, delay_s: float = 0.0):
        """تکهٔ بعدی ساختن؛ درخواست فوری (رفتن به زبانه) نوبت دیرتر را کنار می‌گذارد."""
        if self._pump_on and (delay_s > 0 or not self._pump_delayed):
            return
        self._pump_on = True
        self._pump_delayed = delay_s > 0
        self._pump_token = getattr(self, "_pump_token", 0) + 1
        token = self._pump_token

        def go():
            if token == self._pump_token:
                self.loop.call_soon(self._pump)
        if delay_s > 0:
            self.loop.call_later(delay_s, lambda: PF.after_frame(go))
        else:
            PF.after_frame(go)

    def _pump(self):
        """یک تکه کار ساختن، سپس فرصت رسم فریم و پاسخ به لمس، و تکهٔ بعدی."""
        import time
        self._pump_on = False
        name, urgent = self._want()
        if name is None:
            if any(n not in self.pages for n in PAGES):
                self._pump_soon(0.3)    # کاربر سرگرم است؛ کمی بعد
            return
        # زبانهٔ باز: تکه‌های بزرگ (کاربر منتظر است، نشانهٔ بارگذاری می‌چرخد)؛ پس‌زمینه: تکه‌های کوچک
        done = self._step(name, 0.08 if urgent else 0.012)
        if done and urgent:
            self._bg_ok_at = time.perf_counter() + 1.5
        if any(n not in self.pages for n in PAGES):
            self._pump_soon(0.05 if (done and not urgent) else 0.0)

    def _phase(self, text):
        self._phases = (getattr(self, "_phases", "") + "," + text).lstrip(",")

    def rebuild(self):
        """پس از عوض شدن بازار، نوع قرارداد، واحد پول یا زبان: صفحه‌ها کنار گذاشته می‌شوند؛
        صفحهٔ باز فوراً (با نشانهٔ بارگذاری) و بقیه گام به گام در زمان بیکاری ساخته می‌شوند."""
        import time
        t0 = time.perf_counter()
        flush_all()     # تایپ نیمه‌کاره پیش از ساختن دوبارهٔ صفحه ذخیره شود
        L.configure(self.st)
        self.main_window.title = t("app.name")
        self.lang_cmd.text = "EN" if i18n.lang() == "fa" else "فا"
        self.about_cmd.text = t("menu.about")
        self.perf_cmd.text = t("perf.menu")
        self._sync_shell()
        self._phase(f"shell:{(time.perf_counter() - t0) * 1000:.0f}")
        self._stale |= set(self.pages)
        self.pages = {}
        self._building = {}
        idx = self.tab_order.index(self.page_name)
        if self.tabs.current_tab.index != idx:
            self._quiet = True
            try:
                self.tabs.current_tab = idx
            finally:
                self._quiet = False
        demo = any((self.demo_preset, getattr(self, "demo_whatif", None), self.demo_switch, self.demo_tap,
                    self.demo_bench, self.demo_focus, getattr(self, "demo_perf", None)))
        if demo:
            self.build_page(self.page_name)
            self._pump_soon(0.5)
        else:
            self._show_loading(self.page_name)
            self._step(self.page_name, 0.03)    # بخش بالای صفحه از همین فریم
            self._pump_soon()
        self._run_demo()

    def _profile(self, name):
        """CI: ساختن یک صفحه زیر cProfile و چاپ پرهزینه‌ترین تابع‌ها در logcat."""
        import cProfile
        import io
        import pstats
        if name not in PAGES or name in self.pages:
            return
        pr = cProfile.Profile()
        pr.runcall(self.build_page, name)
        for key in ("tottime", "cumulative"):
            buf = io.StringIO()
            pstats.Stats(pr, stream=buf).sort_stats(key).print_stats(30)
            for line in buf.getvalue().splitlines():
                if line.strip():
                    print("PARGAR_PROF " + line, flush=True)

    def _run_demo(self):
        if self.demo_profile:
            name, self.demo_profile = self.demo_profile, None
            try:
                self._profile(name)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        if self.demo_preset:
            sp = self.build_page("strategy")
            names = list(L.strategy.PRESETS)
            if self.demo_preset in names:
                sp.set_legs(L.build_preset(self.st, sp.form.values(), names.index(self.demo_preset)))
            self.demo_preset = None
        if getattr(self, "demo_whatif", None):
            sp = self.build_page("strategy")
            for (sl, _v), x in zip(sp.sliders.values(), self.demo_whatif):
                sl.value = x
            sp.recalc()
            self.demo_whatif = None
        if self.demo_perf:
            self.demo_perf = None
            self.loop.create_task(self._demo_perf())
        elif self.demo_switch:
            spec, self.demo_switch = self.demo_switch, None
            self.loop.create_task(self._switch_bench(spec))
        elif self.demo_tap:
            key, self.demo_tap = self.demo_tap, None
            self.loop.call_later(2.0, self._report_tap, key)
        elif self.demo_bench:
            field, text = self.demo_bench.split(":") if ":" in self.demo_bench else ("spot", self.demo_bench)
            self.demo_bench = None
            self.loop.create_task(self._bench(field, text))
        elif self.demo_focus:
            self.loop.call_later(2.5, self._focus, self.demo_focus)
            self.demo_focus = None
        elif not getattr(self, "_benching", False):
            self.loop.call_later(1.0, _ready)

    # --- صفحه‌کلید
    def _install_keyboard(self):
        nav = getattr(self.tabs._impl, "native_navigationview", None)
        if nav is not None:
            from toga_android.container import Container as _C
            impl = self.tabs._impl

            def resize_tab_content():
                lp = impl.native.getLayoutParams()
                h = nav.getHeight() if nav.getVisibility() == 0 else 0     # 0 = View.VISIBLE
                _C.resize_content(impl, lp.width, lp.height - h)
            impl.resize_tab_content = resize_tab_content
        PF.install_ime_handling(nav, self._on_ime)

    def _on_ime(self, visible: bool):
        """هنگام تایپ نوار زبانه‌ها و انتخاب بازار پنهان می‌شوند تا خانهٔ ورودی و نتیجه دیده شوند."""
        if visible == self._ime:
            return
        self._ime = visible
        nav = getattr(self.tabs._impl, "native_navigationview", None)
        if nav is not None:
            PF.set_visible(nav, not visible)
        self.header_box.style.display = "none" if visible else "pack"
        resize = getattr(self.tabs._impl, "resize_tab_content", None)
        if resize is not None:
            try:
                resize()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        if visible:
            PF.reveal_focus()
        else:
            flush_all()     # صفحه‌کلید بسته شد: محاسبه همین حالا
            PF.clear_focus()


    async def _bench(self, field: str, text: str):
        """سنجش تأخیر تایپ (فقط برای CI): عدد را کلید به کلید با فاصلهٔ ۸۰ میلی‌ثانیه در خانه
        می‌نویسد و زمان هر کلید و هر محاسبه را در logcat گزارش می‌کند."""
        import time
        await asyncio.sleep(2.0)
        page = self.pages.get(self.page_name)
        try:
            inp = page.form.inputs[field]
            orig = page.recalc
            times = []

            def timed():
                t0 = time.perf_counter()
                orig()
                times.append((time.perf_counter() - t0) * 1000)
            page.recalc = timed
            n0 = perf.RECALC.get(page.name, {}).get("n", 0)
            inp.value = ""
            await asyncio.sleep(0.6)
            times.clear()
            keys = []
            for i in range(1, len(text) + 1):
                t0 = time.perf_counter()
                inp.value = text[:i]
                keys.append((time.perf_counter() - t0) * 1000)
                await asyncio.sleep(0.08)
            await asyncio.sleep(0.8)
            while self._pending:
                await asyncio.sleep(0.02)
            page.recalc = orig
            d = perf.RECALC.get(page.name, {})
            last = d.get("last", (0.0, 0.0))
            print(f"PARGAR_BENCH page={self.page_name} market={self.st.market_key} keys={len(keys)} "
                  f"key_ms_avg={sum(keys) / len(keys):.1f} key_ms_max={max(keys):.1f} "
                  f"recalcs={d.get('n', 0) - n0} recalc_bg_ms={last[0]:.1f} recalc_apply_ms={last[1]:.1f}",
                  flush=True)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        _ready()

    def _report_tap(self, key: str):
        """جای یک خانهٔ ورودی روی صفحه را در logcat می‌نویسد تا CI با adb روی آن بزند."""
        page = self.pages.get(self.page_name)
        xy = None
        try:
            xy = PF.screen_center(page.form.inputs[key])
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        if xy:
            print(f"PARGAR_TAP {xy[0]} {xy[1]}", flush=True)
        _ready()

    def _frames(self, n: int = 2):
        """منتظر n فریم صفحه می‌ماند (فریم دوم یعنی چیدمان و رسم فریم اول تمام شده)."""
        fut = self.loop.create_future()

        def step(k):
            if k <= 0:
                if not fut.done():
                    fut.set_result(None)
                return
            PF.after_frame(lambda: self.loop.call_soon(step, k - 1))
        step(n)
        return fut

    async def _switch_bench(self, spec: str):
        """سنجش زمان عوض کردن بازار/واحد پول/زبان (فقط برای CI).
        visible_ms: تا نخستین فریم پس از انتخاب؛ done_ms: تا فریم پس از پایان همهٔ کارها."""
        import time
        self._benching = True
        await asyncio.sleep(2.5)
        t_wait = time.perf_counter()
        while any(n not in self.pages for n in PAGES) and time.perf_counter() - t_wait < 15:
            await asyncio.sleep(0.05)
        print(f"PARGAR_SWITCH prebuilt_all_ms={(time.perf_counter() - self._t_start) * 1000:.0f} "
              f"pages={','.join(sorted(self.pages))}", flush=True)
        await asyncio.sleep(0.5)
        for step in spec.split(","):
            kind, _, val = step.partition(":")
            t0 = time.perf_counter()
            try:
                if kind == "market":
                    self.m_sel.value = t("market." + val)
                elif kind == "ccy":
                    self.c_sel.value = t("ccy_unit." + val)
                elif kind == "lang":
                    if i18n.lang() != val:
                        self.toggle_lang()
                elif kind == "tab":
                    self.tabs.current_tab = self.tab_order.index(val)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            t_sync = (time.perf_counter() - t0) * 1000
            await self._frames(2)
            t_vis = (time.perf_counter() - t0) * 1000
            while getattr(self, "_pending", 0) > 0 or self.page_name not in self.pages:
                await asyncio.sleep(0.01)
            await self._frames(2)
            t_done = (time.perf_counter() - t0) * 1000
            print(f"PARGAR_SWITCH step={step} sync_ms={t_sync:.0f} visible_ms={t_vis:.0f} done_ms={t_done:.0f} "
                  f"phases={getattr(self, '_phases', '')}", flush=True)
            self._phases = ""
            await asyncio.sleep(1.0)
        self._benching = False
        _ready()

    def _tab_icon(self, name):
        if name in self._icons:
            return self._icons[name]
        path = RES / f"tab_{name}.png"
        try:
            icon = toga.Icon(str(path)) if path.is_file() else None
        except Exception:  # noqa: BLE001
            icon = None
        self._icons[name] = icon
        return icon

    def _focus(self, what: str):
        """صفحهٔ فعلی را تا بخش خواسته‌شده می‌لغزاند (فقط برای عکس‌گیری خودکار)."""
        page = self.pages.get(self.page_name)
        if page is None:
            _ready()
            return
        target = None
        if what == "results" and hasattr(page, "results"):
            target = page.results.box
        elif what == "chart" and hasattr(page, "chart"):
            target = page.chart.canvas
        elif what == "fx" and getattr(page, "form", None):
            target = next((page.form.rows[k] for k, f in page.form.fields.items() if f.kind == "rate"), None)
        if target is None:
            _ready()
            return
        try:
            y = target.layout.absolute_content_top - page.box.layout.absolute_content_top
            page.scroll.vertical_position = max(int(y) - 8, 0)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        finally:
            self.loop.call_later(1.0, _ready)

    def on_tab(self, widget, **kw):
        """رفتن به زبانه هیچ چیزی را از نو نمی‌سازد؛ اگر صفحه هنوز آماده نیست نشانهٔ بارگذاری
        دیده می‌شود و ساختنش جلو می‌افتد."""
        if self._quiet:
            return
        import time
        t0 = time.perf_counter()
        flush_all()
        try:
            self.page_name = self.tab_order[widget.current_tab.index]
        except Exception:  # noqa: BLE001
            return
        name = self.page_name
        ready = name in self.pages
        if not ready:
            if name in self._stale or name not in self._building:
                self._show_loading(name)
            self._pump_soon()
        PF.after_frame(lambda: PF.after_frame(
            lambda: perf.switch(name + ("" if ready else " (loading)"), perf.ms(t0))))

    def defer(self, fn):
        self._later(fn)

    def run_steps(self, gen, done, budget_s: float = 0.03):
        """یک generator را تکه‌تکه (با فرصت رسم میان تکه‌ها) اجرا می‌کند و در پایان done()."""
        import time

        def chunk():
            t0 = time.perf_counter()
            try:
                while time.perf_counter() - t0 < budget_s:
                    next(gen)
            except StopIteration:
                try:
                    done()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
                return
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                return
            PF.after_frame(lambda: self.loop.call_soon(chunk))
        PF.after_frame(lambda: self.loop.call_soon(chunk))

    def run_bg(self, name, compute, apply):
        """compute در رشتهٔ پس‌زمینه، apply روی رشتهٔ رابط. اگر رشته در دسترس نبود هم‌زمان."""
        import time
        self._pending += 1

        def work():
            t0 = time.perf_counter()
            res = _safe(compute)
            return res, (time.perf_counter() - t0) * 1000

        def finish(res, cms):
            t1 = time.perf_counter()
            try:
                apply(res)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                self._pending -= 1
            perf.recalc(name, cms, perf.ms(t1))

        ex = self._get_executor()
        if ex is None:
            res, cms = work()
            finish(res, cms)
            return
        fut = self.loop.run_in_executor(ex, work)

        def done(f):
            try:
                res, cms = f.result()
            except Exception as e:  # noqa: BLE001
                res, cms = e, 0.0
            finish(res, cms)
        fut.add_done_callback(done)

    def _get_executor(self):
        if self._executor is None:
            import sqlite3
            # اتصال SQLite میان رشته‌ها فقط در حالت serialized امن است
            if sqlite3.threadsafety < 3 or (not PF.is_android() and os.environ.get("PARGAR_THREADS") != "1"):
                self._executor = False
            else:
                from concurrent.futures import ThreadPoolExecutor
                self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pargar-calc")
        return self._executor or None

    def _later(self, fn):
        """کار سنگین پس از رسم فریم بعدی، تا انتخاب کاربر فوراً روی صفحه دیده شود."""
        self._pending += 1

        def run():
            try:
                fn()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                self._pending -= 1
        PF.after_frame(lambda: self.loop.call_soon(run))

    def on_market(self, w):
        if self._quiet:
            return
        try:
            key = MK.KEYS[L.market_names().index(w.value)]
        except ValueError:
            return
        if key != self.st.market_key:
            self.st.set("market", key)
            self._later(self.rebuild)

    def on_product(self, w):
        if self._quiet:
            return
        try:
            prod = list(MK.PRODUCTS[self.st.market_key])[L.product_names(self.st).index(w.value)]
        except (ValueError, IndexError):
            return
        if prod != self.st.product:
            self.st.set("product", prod)
            self._later(self.rebuild)

    def on_ccy(self, w):
        if self._quiet:
            return
        try:
            c = currency.CURRENCIES[L.currency_names().index(w.value)]
        except ValueError:
            return
        if c != self.st.display_ccy:
            self.st.set("display_ccy", c)
            self._later(self.rebuild)

    def toggle_lang(self, *_):
        self.st.set("lang", "en" if i18n.lang() == "fa" else "fa")
        self.lang_cmd.text = "EN" if self.st.lang == "fa" else "فا"
        self._later(self.rebuild)


    def rates_changed(self, source):
        for p in self.pages.values():
            if p is not source:
                p.refresh_rates()

    def journal_changed(self):
        jp = self.pages.get("journal")
        if isinstance(jp, JournalPage):
            jp.reload()

    # --- صفحهٔ «عیب‌یابی سرعت» (منوی اصلی)
    def perf_report(self) -> list[tuple[str, list[tuple[str, str]]]]:
        from . import __version__

        def f(v):
            return "—" if v is None else f"{v:,.0f}"
        ev = perf.EVENTS
        start = [("Pargar", __version__)]
        for k, lbl in (("process_to_startup", "process → Python startup"),
                       ("import_to_startup", "app import → startup()"),
                       ("startup_state", "startup: settings/journal"),
                       ("startup_window", "startup: window"),
                       ("startup_shell", "startup: header + tabs"),
                       ("startup_python", "startup() Python"),
                       ("startup_first_frame", "startup → first frame"),
                       ("process_to_first_frame", "process → first frame")):
            if k in ev:
                start.append((lbl, f(ev[k])))
        tabs = []
        for n in PAGES:
            d = perf.TABS.get(n)
            if d:
                tabs.append((t("page." + n), f"{f(d.get('build_ms'))} + {f(d.get('attach_ms'))}"
                                             f" · {d.get('widgets', 0)} widgets"))
            else:
                tabs.append((t("page." + n), "—"))
        sw = []
        for n, v in perf.SWITCH.items():
            base = n.split(" ")[0]
            label = t("page." + base) + (" (" + t("common.loading").rstrip("…") + ")" if "(" in n else "")
            sw.append((label, f"last {f(v[-1])} · max {f(max(v))}"))
        rc = [(t("page." + n), f"first {f(d['first'][0])}+{f(d['first'][1])} · last {f(d['last'][0])}+"
                               f"{f(d['last'][1])} · max {f(d['max'][0])}+{f(d['max'][1])}")
              for n, d in perf.RECALC.items()]
        wt = [(k, f"{n} × {tot / n:.1f} = {f(tot)}") for k, (n, tot) in
              sorted(perf.WTIME.items(), key=lambda kv: -kv[1][1])[:8] if n]
        c = perf.COUNT
        lay = [("layouts", f(c.get("layouts", 0))), ("set_bounds sent", f(c.get("bounds_set", 0))),
               ("set_bounds skipped", f(c.get("bounds_skipped", 0))), ("widgets created", f(c.get("widgets", 0))),
               ("background thread", "yes" if self._get_executor() else "no")]
        return [(t("perf.startup"), start), (t("perf.tabs"), tabs), (t("perf.switch"), sw or [("—", "")]),
                (t("perf.recalc"), rc or [("—", "")]), (t("perf.layout"), lay),
                (t("perf.widgets"), wt or [("—", "")]),
                (t("perf.device"), perf.device_info())]

    def perf_text(self) -> str:
        out = []
        for title, rows in self.perf_report():
            out.append(f"[{title}]")
            out += [f"{k}: {v}" for k, v in rows]
        return "\n".join(out)

    def show_perf(self, *_):
        """گزارش زمان‌ها: هر بخش یک برچسب چندسطری (ویجت کم)، با دکمهٔ آزمون و رونوشت."""
        ui = self.ui
        flush_all()
        body = ui.col(margin=(4, 14, 24, 14))
        body.add(ui.title(t("perf.title")))
        body.add(ui.label(t("perf.desc"), size=12, dim=True))
        status = ui.label("", size=13, dim=True)
        sections = ui.col()

        def fill():
            sections.clear()
            for title, rows in self.perf_report():
                sections.add(ui.title(title))
                # برچسب و عدد در یک متن چندسطری، چپ‌به‌راست (اعداد و نام‌های فنی لاتین‌اند)
                text = "\n".join(L.wrap_text(f"{k}: {v}" if v else k, ui.content_w, 12.5 * PT) for k, v in rows)
                sections.add(toga.Label(text, style=Pack(font_size=12, text_direction=LTR, text_align=LEFT,
                                                         font_family=self.font)))

        def back(*_):
            self.main_window.content = self.root

        async def run_test(*_):
            ui.set_text(status, t("perf.running"))
            await self.perf_test()
            fill()
            ui.set_text(status, "")
            print("PARGAR_PERF_REPORT\n" + self.perf_text(), flush=True)

        def copy(*_):
            if PF.copy_text("Pargar performance", self.perf_text()):
                ui.set_text(status, t("perf.copied"))

        side = (4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0)
        body.add(ui.row([ui.button(t("perf.run"), lambda w: self.loop.create_task(run_test()), flex=1),
                         ui.button(t("perf.copy"), copy, flex=1, margin=side)]))
        body.add(status)
        body.add(sections)
        body.add(ui.button(t("common.back"), back))
        fill()
        self._perf_screen = (body, run_test)
        self.main_window.content = toga.ScrollContainer(content=body, horizontal=False, style=Pack(flex=1))

    async def _demo_perf(self):
        """CI: آزمون سرعت درون‌برنامه‌ای، سپس صفحهٔ عیب‌یابی برای عکس."""
        self._benching = True
        await asyncio.sleep(3.0)
        self.show_perf()
        await self._frames(2)
        await self._perf_screen[1]()
        await asyncio.sleep(0.5)
        self._benching = False
        _ready()

    async def perf_test(self):
        """همهٔ زبانه‌ها را یکی‌یکی باز می‌کند (تا رسم) و یک محاسبه در هر صفحه انجام می‌دهد."""
        back_to = self.main_window.content
        self.main_window.content = self.root
        await self._frames(2)
        start = self.page_name
        t_wait = __import__("time").perf_counter()
        while any(n not in self.pages for n in PAGES) and perf.ms(t_wait) < 30000:
            self._pump_soon()
            await asyncio.sleep(0.05)
        for n in PAGES + (start,):
            self.tabs.current_tab = self.tab_order.index(n)
            await self._frames(3)
            while n not in self.pages:
                await asyncio.sleep(0.02)
            while self._pending:
                await asyncio.sleep(0.01)
            page = self.pages[n]
            if not isinstance(page, JournalPage):
                page._run()
            while self._pending:
                await asyncio.sleep(0.01)
            await self._frames(2)
        self.main_window.content = back_to
        await self._frames(2)

    async def about(self, *_):
        from . import __version__
        await self.main_window.dialog(toga.InfoDialog(
            t("app.name"), f"{t('app.name')} {fmt.digits(__version__)}\n{t('app.comments')}\n\nGPL-3.0-or-later\n"
            "github.com/Arian-Rostaei/Pargar"))

    # --- ویرایش پایهٔ استراتژی در صفحهٔ جدا
    def edit_leg(self, page: StrategyPage, idx: int | None):
        ui = self.ui
        leg = page.legs[idx] if idx is not None else None
        if leg is None:
            try:
                spot = L.num(page.form.values(), "spot", minimum=1e-9)
                mk = self.st.market()
                leg = L.Leg("call", "long", float(round(spot)) if spot > 100 else spot, 0.0, 1, mk.default_size)
            except ValueError:
                leg = None
        form = Form(ui, L.leg_fields(self.st, leg), lambda k: None)
        msg = ui.label("", size=13, dim=True)

        def back(*_):
            self.main_window.content = self.root

        def save(*_):
            try:
                new = L.leg_from_vals(self.st, form.values())
            except L.FieldError as e:
                form.mark(e.key)
                ui.set_text(msg, t("leg.invalid"))
                return
            legs = list(page.legs)
            if idx is None:
                legs.append(new)
            else:
                legs[idx] = new
            back()
            page.set_legs(legs)

        body = ui.col([ui.title(t("leg.edit") if idx is not None else t("leg.new")), form.box, msg,
                       ui.row([ui.button(t("common.save"), save, flex=1),
                               ui.button(t("common.cancel"), back, flex=1,
                                         margin=(4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0))])],
                      margin=(4, 14, 24, 14))
        self.main_window.content = toga.ScrollContainer(content=body, horizontal=False, style=Pack(flex=1))


def main():
    return PargarApp("Pargar", "io.github.Arian_Rostaei.Pargar")
