"""پرگار برای اندروید: رابط Toga روی هستهٔ مشترک پرگار (بدون اینترنت).

فارسی (پیش‌فرض، راست‌به‌چپ، تاریخ شمسی) و انگلیسی (چپ‌به‌راست، میلادی).
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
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
from . import platform as PF
from .chart import PayoffChart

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


class Form:
    """فیلدهای ورودی یک صفحه (از logic.Field)."""

    def __init__(self, ui: UI, fields: list[L.Field], on_change, on_rate=None):
        self.ui = ui
        self.fields = {f.key: f for f in fields}
        self.on_change = on_change
        self.on_rate = on_rate
        self.inputs: dict[str, object] = {}
        self.hints: dict[str, toga.Label] = {}
        self.rows: dict[str, toga.Box] = {}
        self._quiet = False
        self.box = ui.col()
        for f in fields:
            self.box.add(self._build(f))
        # «بعدی» در صفحه‌کلید به خانهٔ بعدی می‌رود، «تمام» صفحه‌کلید را می‌بندد (و محاسبه انجام می‌شود)
        texts = [self.inputs[f.key] for f in fields if f.kind in ("num", "text", "rate") and f.visible]
        for w in texts:
            w.on_lose_focus = lambda _w: flush_all()
        PF.chain_inputs(texts)

    def _build(self, f: L.Field) -> toga.Box:
        ui = self.ui
        if f.kind == "choice":
            w = toga.Selection(items=f.options, style=ui.S(flex=1, font_size=14),
                               on_change=lambda _w, k=f.key: self._changed(k))
            if f.default:
                w.value = f.options[int(f.default)]
            box = ui.col([ui.label(f.label, size=13, dim=True), w], margin=(6, 0))
        elif f.kind == "switch":
            w = toga.Switch("", on_change=lambda _w, k=f.key: self._changed(k), style=ui.S())
            w.value = f.default in ("1", "true")
            box = ui.row([ui.label(f.label, flex=1, wrap=72), w], margin=(6, 0))
        elif f.kind == "rate":
            w = toga.TextInput(value=f.default, style=ui.S(flex=1, font_size=15, text_align=LEFT),
                               on_change=lambda _w, k=f.key: self._changed(k))
            PF.numeric_input(w)
            unit = ui.label(fmt.ccy_name(f.pair[1]), margin=(0, 8), wrap=None)
            box = ui.col([ui.label(f.label, size=13, dim=True), ui.row([w, unit])], margin=(6, 0))
        else:
            w = toga.TextInput(value=f.default, style=ui.S(flex=1, font_size=15,
                                                           text_align=LEFT if f.kind == "num" else ui.start),
                               on_change=lambda _w, k=f.key: self._changed(k))
            if f.kind == "num":
                PF.numeric_input(w)
            box = ui.col([ui.label(f.label, size=13, dim=True), w], margin=(6, 0))
        if f.hint:
            h = ui.label(f.hint, size=12, dim=True)
            self.hints[f.key] = h
            box.add(h)
        self.inputs[f.key] = w
        self.rows[f.key] = box
        if not f.visible:
            box.style.visibility = "hidden"
            box.style.display = "none"
        return box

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

    def set_hint(self, key, text):
        if key in self.hints:
            self.ui.set_text(self.hints[key], text)

    def mark(self, bad: str | None):
        for k, f in self.fields.items():
            if f.kind in ("num", "text", "rate"):
                PF.set_error(self.inputs[k], "!" if k == bad else None)


class Results:
    """بخش‌های خروجی (عنوان، توضیح و ردیف‌های برچسب/مقدار)."""

    def __init__(self, ui: UI):
        self.ui = ui
        self.box = ui.col()
        self._shape = None
        self._values: list[toga.Label] = []
        self._descs: list[toga.Label] = []

    def show(self, sections: list[L.Section]):
        shape = tuple((s.title, tuple(r[0] for r in s.rows)) for s in sections)
        if shape == self._shape:
            vals = [v for s in sections for _, v in s.rows]
            for lbl, v in zip(self._values, vals):
                if lbl.text != v:
                    lbl.text = v
            for lbl, s in zip(self._descs, sections):
                self.ui.set_text(lbl, s.desc)
            return
        self._shape = shape
        ui = self.ui
        self.box.clear()
        self._values, self._descs = [], []
        for s in sections:
            self.box.add(ui.title(s.title))
            d = ui.label(s.desc, size=12, dim=True)
            self._descs.append(d)
            self.box.add(d)
            for k, v in s.rows:
                val = ui.label(v, size=14, bold=True, align=ui.end, flex=1, wrap=None)
                self._values.append(val)
                # جای مقدار (پررنگ) کنار عنوان؛ عنوان بلند در چند سطر می‌شکند
                room = max(L.text_width(v, 14 * PT * 1.05) + 10, 80)
                self.box.add(ui.row([ui.label(k, size=14, flex=1, wrap=room,
                                              margin=(0, 6, 0, 0) if not ui.rtl else (0, 0, 0, 6)),
                                     val], margin=(5, 0), align_items="start"))


class Page:
    """صفحهٔ ساده: فرم ورودی + نتیجه."""

    name = ""

    def __init__(self, app: "PargarApp"):
        self.app = app
        self.st = app.st
        self.ui = app.ui
        self._recalc_later = debouncer(self._run)
        self._rate_later = debouncer(self._commit_rate)
        self._pending_rate = None
        self.box = self.ui.col(margin=(4, 14, 24, 14))
        self.scroll = None      # ظرف لغزندهٔ زبانه (برنامه می‌گذارد)

    def schedule(self, *_):
        """هر کلید فقط زمان‌سنج را از نو شروع می‌کند؛ محاسبه ۲۵۰ میلی‌ثانیه پس از آخرین کلید."""
        self._recalc_later.trigger()

    def _run(self):
        try:
            self.recalc()
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    def recalc(self):
        pass

    def on_rate(self, form: Form, f: L.Field):
        """نرخ روز ارز تایپ شد: فقط بررسی؛ ذخیره در دیسک و به‌روزرسانی صفحه‌های دیگر پس از توقف تایپ."""
        text = form.inputs[f.key].value
        if not L.rate_text_ok(f.pair, text):
            PF.set_error(form.inputs[f.key], "!")
            self._rate_later.cancel()
            return
        PF.set_error(form.inputs[f.key], None)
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
            PF.set_error(form.inputs[f.key], "!")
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


class FormPage(Page):
    fields_fn = None
    calc_fn = None
    desc_fn = None

    def __init__(self, app):
        super().__init__(app)
        ui = self.ui
        if self.desc_fn:
            self.box.add(ui.label(type(self).desc_fn(self.st), size=12, dim=True, margin=(8, 0, 0, 0)))
        self.form = Form(ui, type(self).fields_fn(self.st), self.on_field, self.on_rate)
        self.box.add(self.form.box)
        self.results = Results(ui)
        self.box.add(self.results.box)
        self.recalc()

    def on_field(self, key):
        self.schedule()

    def compute(self, vals):
        return type(self).calc_fn(self.st, vals)

    def recalc(self):
        vals = self.form.values()
        try:
            out = self.compute(vals)
        except L.FieldError as e:
            self.form.mark(e.key)
            return
        except ValueError:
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
        self._save_later = debouncer(self._save_coeffs)
        super().__init__(app)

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
        self._fees_pending = {}
        self._fees_later = debouncer(self._save_fees)
        super().__init__(app)
        ui = self.ui
        self.box.add(ui.divider())
        self.box.add(ui.title(t("settings.title")))
        self.box.add(ui.label(t("settings.desc"), size=12, dim=True))
        usd, direct = L.rate_fields(self.st)
        self.box.add(ui.title(t("settings.rates_usd")))
        self.box.add(ui.label(t("settings.rates_sub"), size=12, dim=True))
        self.rates_usd = Form(ui, usd, self.on_field, self.on_rate)
        self.box.add(self.rates_usd.box)
        self.box.add(ui.title(t("settings.rates_direct")))
        self.box.add(ui.label(t("settings.rates_direct_sub"), size=12, dim=True))
        self.rates_direct = Form(ui, direct, self.on_field, self.on_rate)
        self.box.add(self.rates_direct.box)
        fee_fields = L.settings_fee_fields(self.st)
        if fee_fields:
            title = (t("settings.gen_fees", market=t("market." + self.st.market_key))
                     if self.st.market_key in MK.GENERIC else t("page.fees"))
            self.box.add(ui.title(title))
            if self.st.market_key in MK.GENERIC:
                self.box.add(ui.label(t("settings.gen_fees_sub"), size=12, dim=True))
            self.fee_form = Form(ui, fee_fields, self.on_fee)
            self.box.add(self.fee_form.box)

    def forms(self):
        return [self.form, self.rates_usd, self.rates_direct]

    def after_rate(self, form, f):
        # نرخ یک جفت روی نرخ‌های دیگر (از راه دلار) اثر دارد
        for other in (self.rates_usd, self.rates_direct):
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
            PF.set_error(self.fee_form.inputs[key], None)
        except ValueError:
            PF.set_error(self.fee_form.inputs[key], "!")
            return
        self._fees_pending[key] = text
        self._fees_later.trigger()

    def _save_fees(self):
        pending, self._fees_pending = self._fees_pending, {}
        for key, text in pending.items():
            try:
                L.save_fee(self.st, key, text)
            except ValueError:
                PF.set_error(self.fee_form.inputs[key], "!")
        self._run()


class StrategyPage(Page):
    name = "strategy"

    def __init__(self, app):
        super().__init__(app)
        ui = self.ui
        st = self.st
        self.v = fmt.variant()
        self.legs = [L.leg_from_dict(d) for d in app.saved_legs.get(self.key(), [])]
        self.box.add(ui.label(L.inputs_desc() + t("sep") + L.style_info(st.market()), size=12, dim=True,
                              margin=(8, 0, 0, 0)))
        self.form = Form(ui, L.strategy_fields(st), lambda k: self.schedule(), self.on_rate)
        self.box.add(self.form.box)

        self.box.add(ui.title(t("strategy.legs")))
        self.preset = toga.Selection(items=L.preset_names(), on_change=self.on_preset,
                                     style=ui.S(flex=1, font_size=14))
        self.box.add(ui.row([self.preset], margin=(4, 0)))
        self.legs_box = ui.col()
        self.box.add(self.legs_box)
        self.box.add(ui.row([ui.button("+ " + t("strategy.add_leg"), lambda _w: self.app.edit_leg(self, None), flex=1),
                             ui.button(t("strategy.clear"), lambda _w: self.set_legs([]), flex=1,
                                       margin=(4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0))]))

        self.box.add(ui.title(t("strategy.chart")))
        self.chart_desc = ui.label("", size=12, dim=True)
        self.box.add(self.chart_desc)
        self.chart = PayoffChart(app.font, app.dark)
        self.box.add(ui.row([self.chart.canvas], margin=(6, 0)))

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

        self.box.add(ui.divider())
        self.box.add(ui.title(t("strat.send_title")))
        self.box.add(ui.label(t("strat.send_body"), size=12, dim=True))
        self.prefix = toga.TextInput(placeholder=t("strat.symbol_prefix"), style=ui.S(flex=1, font_size=15))
        self.box.add(self.prefix)
        self.box.add(ui.button(t("strat.to_journal").rstrip("…"), self.send))
        self.status = ui.label("", size=13, dim=True)
        self.box.add(self.status)
        self.rebuild_list()
        self.recalc()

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

    def recalc(self):
        try:
            fwd, ivs, sm = self.whatif()
            res = L.strategy_eval(self.st, self.form.values(), self.legs, fwd, ivs, sm)
        except L.FieldError as e:
            self.form.mark(e.key)
            return
        except ValueError:
            return
        self.form.mark(None)
        sl = self.sliders["days"][0]
        hi = max(res.max_days, 1)
        if sl.max != hi:
            sl.max = hi
            sl.tick_count = hi + 1
        fwd = min(fwd, res.max_days)
        self.sliders["days"][1].text = fmt.fnum(fwd)
        self.sliders["iv"][1].text = ("+" if ivs > 0 else "") + fmt.fnum(ivs * 100)
        self.sliders["spot"][1].text = fmt.fpct(sm * 100, 0)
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

    def __init__(self, app):
        super().__init__(app)
        ui = self.ui
        self.summary = Results(ui)
        self.box.add(self.summary.box)
        self.status = ui.label("", size=13, dim=True)
        self.add_btn = ui.button("+ " + t("journal.add"), self.toggle_form)
        self.box.add(ui.row([self.add_btn, ui.button(t("journal.export"), self.export, flex=1,
                                                     margin=(4, 0, 4, 8) if not ui.rtl else (4, 8, 4, 0))]))
        self.add_btn.style.flex = 1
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
        self.reload()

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

    def reload(self):
        ui = self.ui
        self.summary.show([L.journal_summary(self.st)])
        self.pos_box.clear()
        ps = L.journal_positions(self.st)
        if not ps:
            self.pos_box.add(ui.label(t("journal.no_positions"), dim=True))
        for title, sub in ps:
            self.pos_box.add(ui.col([ui.label(title, bold=True), ui.label(sub, size=12, dim=True)], margin=(4, 0)))
        self.tr_box.clear()
        trs = L.journal_trades(self.st)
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


class PargarApp(toga.App):
    def startup(self):
        data = Path(self.paths.data)
        data.mkdir(parents=True, exist_ok=True)
        self.st = AppState(data / "journal.db")
        self.font = register_fonts()
        self.dark = PF.dark_mode()
        self.ui = UI(self)
        self.saved_legs = self._load_ui_state()
        self.page_name = "calc"
        self.pages = {}
        self._icons = {}
        self._pending = 0
        self._quiet = False
        self._ime = False
        self._prebuild_handle = None
        self.apply_demo(PF.launch_extra("pargar_demo"))
        L.configure(self.st)
        self.main_window = toga.MainWindow(title=t("app.name"))
        PF.force_ltr_layout()
        self.lang_cmd = toga.Command(self.toggle_lang, text="EN", order=1)
        self.about_cmd = toga.Command(self.about, text="", group=toga.Group.COMMANDS, order=2)
        self.commands.add(self.about_cmd)
        self.main_window.toolbar.add(self.lang_cmd)
        self.on_exit = self._on_exit
        self._build_shell()
        self.rebuild()
        self.main_window.show()
        self._install_keyboard()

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
        self.holders = [toga.ScrollContainer(horizontal=False, style=Pack(flex=1)) for _ in PAGES]
        self.tab_order = self._order()
        self.tabs = toga.OptionContainer(
            content=[toga.OptionItem(t("page." + n), h, icon=self._tab_icon(n))
                     for n, h in zip(self.tab_order, self.holders)],
            on_select=self.on_tab, style=Pack(flex=1))
        self.root = toga.Box(children=[self.header_box, self.tabs], style=Pack(direction=COLUMN, flex=1))
        self._shell_lang = i18n.lang()
        self.main_window.content = self.root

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
                self.tab_order = self._order()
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

    def build_page(self, name):
        """صفحه را (اگر هنوز ساخته نشده) می‌سازد و در ظرف زبانه‌اش می‌گذارد."""
        page = self.pages.get(name)
        if page is not None:
            return page
        import time
        t0 = time.perf_counter()
        cls = {c.name: c for c in (CalcPage, StrategyPage, MarginPage, FeesPage, JournalPage)}[name]
        try:
            page = cls(self)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            page = Page(self)
            page.box.add(self.ui.label(traceback.format_exc(limit=3), size=11))
        holder = self.holders[self.tab_order.index(name)]
        page.scroll = holder
        self.pages[name] = page
        holder.content = page.box
        holder.vertical_position = 0
        self._phase(f"{name}:{(time.perf_counter() - t0) * 1000:.0f}")
        return page

    def _phase(self, text):
        self._phases = (getattr(self, "_phases", "") + "," + text).lstrip(",")

    def rebuild(self):
        """پس از عوض شدن بازار، نوع قرارداد، واحد پول یا زبان: صفحه‌ها کنار گذاشته می‌شوند
        و فقط صفحهٔ باز فوراً ساخته می‌شود؛ بقیه هنگام باز شدن (یا در زمان بیکاری)."""
        import time
        t0 = time.perf_counter()
        flush_all()     # تایپ نیمه‌کاره پیش از ساختن دوبارهٔ صفحه ذخیره شود
        L.configure(self.st)
        self.main_window.title = t("app.name")
        self.lang_cmd.text = "EN" if i18n.lang() == "fa" else "فا"
        self.about_cmd.text = t("menu.about")
        self._sync_shell()
        self._phase(f"shell:{(time.perf_counter() - t0) * 1000:.0f}")
        self.pages = {}
        self._cancel_prebuild()
        self.build_page(self.page_name)
        idx = self.tab_order.index(self.page_name)
        if self.tabs.current_tab.index != idx:
            self._quiet = True
            try:
                self.tabs.current_tab = idx
            finally:
                self._quiet = False
        self._run_demo()
        self._schedule_prebuild()

    def _run_demo(self):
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
        if self.demo_switch:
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

    # --- ساختن صفحه‌های دیگر در زمان بیکاری (یکی‌یکی، نه هنگام تایپ یا باز بودن صفحه‌کلید)
    def _cancel_prebuild(self):
        if self._prebuild_handle is not None:
            self._prebuild_handle.cancel()
            self._prebuild_handle = None

    def _schedule_prebuild(self, delay=1.5):
        self._cancel_prebuild()
        if all(n in self.pages for n in PAGES):
            return
        self._prebuild_handle = self.loop.call_later(delay, self._prebuild_one)

    def _prebuild_one(self):
        self._prebuild_handle = None
        from pargar.debounce import _live
        if self._ime or self._pending or any(d.pending for d in list(_live)):
            self._schedule_prebuild(1.0)
            return
        for n in PAGES:
            if n not in self.pages:
                self.build_page(n)
                break
        self._schedule_prebuild(0.4)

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
            page.recalc = orig
            print(f"PARGAR_BENCH page={self.page_name} market={self.st.market_key} keys={len(keys)} "
                  f"key_ms_avg={sum(keys) / len(keys):.1f} key_ms_max={max(keys):.1f} "
                  f"recalcs={len(times)} recalc_ms={max(times) if times else 0:.1f}", flush=True)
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
            while getattr(self, "_pending", 0) > 0:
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
        if self._quiet:
            return
        flush_all()
        try:
            self.page_name = self.tab_order[widget.current_tab.index]
        except Exception:  # noqa: BLE001
            return
        if self.page_name not in self.pages:
            self.build_page(self.page_name)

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
