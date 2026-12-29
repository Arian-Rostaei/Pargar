"""منطق صفحه‌های نسخهٔ اندروید، بدون وابستگی به Toga.

هر صفحه فهرستی از «فیلد» (ورودی) دارد و تابعی که مقدارهای خام فیلدها را می‌گیرد و
«بخش»های خروجی (عنوان + ردیف‌های برچسب/مقدار) برمی‌گرداند. همهٔ محاسبه‌ها از هستهٔ مشترک
pargar.core است، همان که برنامهٔ رومیزی استفاده می‌کند.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from pargar import fmt, i18n
from pargar.core import currency, fees, margin, strategy
from pargar.core import markets as MK
from pargar.core.journal import Trade
from pargar.core.jalali import to_latin_digits
from pargar.core.pricing import intrinsic
from pargar.core.strategy import Leg
from pargar.fmt import CTX, ccy_name, fmoney, fnum, fpct, fprice, fqty, t, variant

# مراحل درخت دوجمله‌ای در گوشی (کمی کمتر از رومیزی تا محاسبه سریع بماند)
MOBILE_STEPS = 100

KIND_KEYS = ["call", "put"]
LEG_KIND_KEYS = ["call", "put", "stock"]
EXCHANGE_KEYS = list(fees.MARKETS)
ACTION_KEYS = ["trade", "expire", "exercise"]


class FieldError(ValueError):
    """ورودی نامعتبر؛ key نام فیلدی است که باید قرمز شود."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


@dataclass
class Field:
    key: str
    label: str
    kind: str = "num"          # num / text / choice / switch / rate
    default: str = ""
    options: list[str] = field(default_factory=list)
    visible: bool = True
    hint: str = ""             # متن کمکی زیر فیلد
    pair: tuple[str, str] | None = None   # برای kind="rate": (پایه، مقابل)


@dataclass
class Section:
    title: str
    desc: str = ""
    rows: list[tuple[str, str]] = field(default_factory=list)


# ---------------------------------------------------------------- پیکربندی
def configure(st) -> None:
    """زبان و وضعیت نمایش (بازار، واحد پول، نرخ‌ها) را از تنظیمات اعمال می‌کند."""
    i18n.set_lang(st.lang)
    spec = MK.product(st.market_key, st.product)
    fmt.configure(st.market_key, spec.ccy, st.display_ccy, st.usd_irr, st.rates,
                  st.product, spec.index, pairs=st.pairs)


def market(st, **kw) -> MK.Market:
    kw.setdefault("steps", MOBILE_STEPS)
    return st.market(**kw)


def latin(s: str) -> str:
    """رقم و جداکنندهٔ فارسی را برای خانهٔ ورودی لاتین می‌کند (صفحه‌کلید عددی گوشی)."""
    return to_latin_digits(s).replace("٬", "").replace("٫", ".").replace(",", "")


def inp(x: float) -> str:
    """عدد برای پر کردن خانهٔ ورودی، با رقم لاتین و بدون جداکننده."""
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return f"{x:.6f}".rstrip("0").rstrip(".")


def rate_text(x: float) -> str:
    return latin(fmt.frate(x))


def num(vals: dict, key: str, default: float | None = None, minimum: float | None = None) -> float:
    """مقدار عددی یک فیلد؛ اگر نامعتبر باشد FieldError با نام همان فیلد."""
    text = str(vals.get(key, "") or "").strip()
    if not text:
        if default is not None:
            return default
        raise FieldError(key)
    try:
        v = fmt.pnum(text)
    except ValueError:
        raise FieldError(key) from None
    if v != v or v in (float("inf"), float("-inf")):
        raise FieldError(key)
    if minimum is not None and v < minimum:
        raise FieldError(key)
    return v


def defaults(st) -> dict:
    spec = MK.product(st.market_key, st.product)
    d = dict(spot=spec.spot, strike=spec.strike, vol=spec.vol, price=spec.price,
             fee_price=spec.price, qty="1" if spec.index else "10", size=inp(spec.size))
    d.update({"tse": dict(fee_price="500", qty="10"), "us": dict(fee_price="2.5", qty="10"),
              "crypto": dict(fee_price="3500", qty="1")}.get(st.market_key, {}))
    return d


def kinds() -> list[str]:
    return [t("kind.call_long"), t("kind.put_long")]


def exchange_names() -> list[str]:
    return [t("exchange." + k) for k in EXCHANGE_KEYS]


def style_info(mk: MK.Market) -> str:
    return t("common.style_info", style=t("style.american" if mk.american else "style.european"),
             settle=t("settle.cash" if mk.cash_settled else "settle.physical"))


def unit_word(st) -> str:
    if st.market_key == "crypto":
        return t("unit.per_coin")
    if MK.product(st.market_key, st.product).index:
        return t("unit.per_point")
    return t("unit.per_share")


def inputs_desc() -> str:
    if CTX.native == CTX.display:
        return t("common.inputs_in", ccy=ccy_name(CTX.native))
    return t("common.inputs_outputs", ccy=ccy_name(CTX.native), out=ccy_name(CTX.display))


def fx_field(st) -> Field | None:
    """فیلد «نرخ روز: ۱ یورو = … ریال» وقتی واحد بازار با واحد نمایش فرق دارد."""
    if currency.major(CTX.native) == currency.major(CTX.display):
        return None
    base, quote = currency.canonical_pair(CTX.native, CTX.display)
    return rate_field(st, base, quote, today=True)


def rate_field(st, base: str, quote: str, today: bool = False) -> Field:
    info = st.rate_status(base, quote)
    return Field("fx:" + base + "/" + quote,
                 t("rate.today" if today else "rate.pair", base=ccy_name(base)) + " … " + ccy_name(quote),
                 kind="rate", default=rate_text(info["rate"]), hint=rate_hint(info), pair=(base, quote))


def rate_hint(info: dict) -> str:
    if info["how"] == "via_usd":
        s = t("rate.via_usd")
        if info["placeholder"]:
            s += t("sep") + t("rate.placeholder")
        return s
    return t("rate.placeholder") if info["placeholder"] else t("rate.direct")


def rate_text_ok(pair: tuple[str, str], text: str) -> bool:
    """نرخ تایپ‌شده درست است؟ (بدون ذخیره؛ برای بررسی همان لحظهٔ هر کلید)"""
    text = (text or "").strip()
    if not text:
        return "USD" not in pair
    try:
        v = fmt.pnum(text)
    except ValueError:
        return False
    return v > 0 and v != float("inf")


def set_rate(st, pair: tuple[str, str], text: str) -> dict:
    """نرخ نوشته‌شده را ذخیره می‌کند و وضعیت تازه را برمی‌گرداند. خالی = حذف نرخ مستقیم (جفت بی‌دلار)."""
    base, quote = pair
    text = (text or "").strip()
    if not text:
        if "USD" in (base, quote):
            raise ValueError("empty")
        value = None
    else:
        value = fmt.pnum(text)
        if not value > 0 or value == float("inf"):
            raise ValueError("rate")
    st.set_pair(base, quote, value)
    fmt.CTX.usd_irr, fmt.CTX.rates, fmt.CTX.pairs = st.usd_irr, st.rates, st.pairs
    return st.rate_status(base, quote)


def _greek_num(x: float) -> str:
    v = fmt.to_display(x)
    if currency.decimals(CTX.display) == 0:
        return fnum(v, 1 if abs(v) < 100 else 0)
    return fnum(v, 2 if abs(v) >= 1 else 4)


def days_until(text: str) -> int:
    return (fmt.parse_date(text) - dt.date.today()).days


# ---------------------------------------------------------------- ماشین‌حساب
def calc_fields(st) -> list[Field]:
    d = defaults(st)
    v = variant()
    fs = [
        Field("kind", t("field.kind"), "choice", options=kinds()),
        Field("spot", t("field.spot_" + v), default=d["spot"]),
        Field("strike", t("field.strike"), default=d["strike"]),
        Field("expiry", t("calc.expiry_date"), "text"),
        Field("days", t("field.days"), default="30"),
        Field("vol", t("field.vol"), default=d["vol"]),
        Field("rate", t("field.rate"), default=inp(st.rate_pct())),
        Field("q", t("field.div_yield"), default="0", visible=st.market_key not in ("tse", "crypto")),
        Field("market", t("calc.market_price")),
    ]
    fx = fx_field(st)
    if fx:
        fs.append(fx)
    return fs


def calc(st, vals: dict) -> tuple[list[Section], dict]:
    """خروجی ماشین‌حساب و فیلدهایی که باید به‌روز شوند (مثلاً روز از تاریخ سررسید)."""
    updates = {}
    kind = KIND_KEYS[int(vals.get("kind") or 0)]
    s = num(vals, "spot", minimum=1e-9)
    k = num(vals, "strike", minimum=1e-9)
    if str(vals.get("expiry") or "").strip():
        try:
            d = max(days_until(vals["expiry"]), 0)
        except ValueError:
            raise FieldError("expiry") from None
        updates["days"] = inp(d)
        days = float(d)
    else:
        days = num(vals, "days", minimum=0)
    vol = num(vals, "vol", minimum=0) / 100
    r = num(vals, "rate", minimum=-100) / 100
    q = num(vals, "q", default=0.0) / 100 if st.market_key not in ("tse", "crypto") else 0.0
    mk = market(st, q=q, spot=s)
    g = mk.greeks(kind, s, k, days, r, vol)
    mkt = num(vals, "market", default=0.0, minimum=0)
    res = [(t("calc.price_crr") if mk.american else t("calc.price_bs"), fmoney(g.price)),
           (t("calc.intrinsic"), fmoney(g.intrinsic)),
           (t("calc.time_value"), fmoney(g.time_value))]
    if mkt:
        iv = mk.implied_vol(kind, mkt, s, k, days, r)
        res.append((t("calc.iv"), t("calc.iv_na") if iv is None else fpct(iv * 100, 1)))
        diff = mkt - g.price
        pct = abs(diff / g.price * 100) if g.price else 0
        res.append((t("calc.bubble"),
                    f"{fmoney(diff, sign=True, pos=t('calc.dearer'), neg=t('calc.cheaper'))} ({fpct(pct, 1)})"))
        prem = mkt
    else:
        prem = g.price
    greeks = [(t("greek.delta"), fnum(g.delta, 3)), (t("greek.gamma"), fnum(g.gamma, 6)),
              (t("greek.theta"), _greek_num(g.theta_day)), (t("greek.vega"), _greek_num(g.vega_pct)),
              (t("greek.rho"), _greek_num(g.rho_pct))]
    if st.market_key == "tse":
        be_l = fees.breakeven(kind, "long", k, prem)
        be_s = fees.breakeven(kind, "short", k, prem)
    else:
        be_l = strategy.single_leg_breakeven(kind, "long", k, prem, mk)
        be_s = strategy.single_leg_breakeven(kind, "short", k, prem, mk)
    be = [(t("calc.buyer"), "—" if be_l is None else fmoney(be_l, convert=False)),
          (t("calc.seller"), "—" if be_s is None else fmoney(be_s, convert=False))]
    v = variant()
    return [Section(t("common.result"), t("common.outputs_in", ccy=ccy_name(CTX.display)), res),
            Section(t("calc.greeks"), unit_word(st), greeks),
            Section(t("calc.breakeven"), t("calc.breakeven_desc_" + v), be)], updates


def calc_desc(st) -> str:
    return t("common.inputs_in", ccy=ccy_name(CTX.native)) + t("sep") + style_info(market(st))


# ---------------------------------------------------------------- وجه تضمین
def _margin_kind(st) -> str:
    mk = st.market()
    if st.market_key == "tse":
        return "tse"
    if st.market_key == "us" or mk.generic:
        return "us_like"
    return "crypto"


def margin_coeff_defaults(st) -> tuple[dict, list[tuple[str, str]]]:
    mk = st.market()
    mode = _margin_kind(st)
    if mode == "tse":
        return dict(a=20, b=10, c=10000, minr=70), [("a", "margin.coef_a"), ("b", "margin.coef_b"),
                                                     ("c", "margin.coef_c"), ("minr", "margin.min_ratio")]
    if mode == "us_like":
        return (dict(a=15, b=10) if mk.index else dict(a=20, b=10)), [("a", "margin.us_a"), ("b", "margin.us_b")]
    return dict(a=15, b=10), [("a", "margin.crypto_base"), ("b", "margin.crypto_min")]


def margin_fields(st) -> list[Field]:
    d = defaults(st)
    v = variant()
    mk = st.market()
    mode = _margin_kind(st)
    fs = [
        Field("kind", t("margin.what_sell"), "choice", options=kinds()),
        Field("coverage", t("margin.coverage"), "choice", options=[t("margin.naked"), t("margin.covered")],
              visible=mode == "us_like" and not mk.index),
        Field("spot", t("margin.spot_close"), default=d["spot"]),
        Field("strike", t("field.strike"), default=d["strike"]),
        Field("price", t("margin.sell_price"), default=d["price"]),
        Field("size", t("field.size_" + v), default=inp(mk.default_size), visible=st.market_key != "crypto"),
        Field("qty", t("field.qty"), default="1"),
    ]
    if mode == "us_like":
        fs += [Field("long_strike", t("margin.long_strike"), hint=t("margin.spread_desc")),
               Field("long_price", t("margin.long_price"))]
    dflt, labels = margin_coeff_defaults(st)
    saved = st.margin_coeffs(dflt)
    for name, label in labels:
        fs.append(Field("coef_" + name, t(label), default=inp(saved[name]),
                        hint=t("margin.saved_note") if name == labels[-1][0] else ""))
    fx = fx_field(st)
    if fx:
        fs.append(fx)
    return fs


def margin_desc(st) -> str:
    return t("margin.desc_" + variant())


def save_margin_coeffs(st, vals: dict) -> None:
    dflt, labels = margin_coeff_defaults(st)
    out = {name: num(vals, "coef_" + name) for name, _ in labels}
    st.set_margin_coeffs(out)


def margin_calc(st, vals: dict) -> list[Section]:
    mode = _margin_kind(st)
    mk = st.market()
    kind = KIND_KEYS[int(vals.get("kind") or 0)]
    s = num(vals, "spot", minimum=1e-9)
    k = num(vals, "strike", minimum=1e-9)
    p = num(vals, "price", minimum=0)
    if st.market_key == "crypto":
        size = 1.0
        qty = num(vals, "qty", minimum=0.1)
    else:
        size = num(vals, "size", minimum=1e-9)
        qty = int(num(vals, "qty", minimum=1))
    a = num(vals, "coef_a") / 100
    b = num(vals, "coef_b") / 100
    out = t("common.outputs_in", ccy=ccy_name(CTX.display))
    if mode == "tse":
        m = margin.margin(kind, s, k, p, int(size), qty, a, b, num(vals, "coef_c", minimum=1),
                          num(vals, "coef_minr") / 100)
        rows = [(t("margin.loss_l"), fmoney(m.loss)), ("I1", fmoney(m.i1)), ("I2", fmoney(m.i2)),
                (t("margin.v1"), fmoney(m.v1)), (t("margin.v2"), fmoney(m.v2)),
                (t("margin.per_contract"), fmoney(m.per_contract)), (t("margin.total"), fmoney(m.total)),
                (t("margin.minimum"), fmoney(m.minimum))]
        if m.alt_text_rule is not None:
            rows.append((t("margin.alt"), fmoney(m.alt_text_rule)))
        return [Section(t("common.result"), out, rows)]
    if mode == "us_like":
        covered = not mk.index and int(vals.get("coverage") or 0) == 1
        secs = []
        if covered:
            cv = margin.covered(kind, s, k, p, size, qty)
            rows = [(t("margin.cov_call_req" if kind == "call" else "margin.cov_put_req"), fmoney(cv.requirement)),
                    (t("margin.cov_shares" if kind == "call" else "margin.cov_put_cash"), fmoney(cv.collateral)),
                    (t("margin.cov_premium"), fmoney(cv.premium))]
        else:
            m = margin.margin_us(kind, s, k, p, size, qty, a, b)
            rows = [(t("margin.otm"), fmoney(m.otm)), (t("margin.us_a_part"), fmoney(m.a_part)),
                    (t("margin.us_b_part"), fmoney(m.b_part)), (t("margin.per_contract"), fmoney(m.per_contract)),
                    (t("margin.total_naked") if st.market_key == "us" else t("margin.total_approx"),
                     fmoney(m.total))]
        secs.append(Section(t("common.result"), out, rows))
        if str(vals.get("long_strike") or "").strip():
            lk = num(vals, "long_strike", minimum=1e-9)
            lp = num(vals, "long_price", default=0.0, minimum=0)
            sp = margin.spread_us(kind, k, lk, p, lp, size, qty)
            secs.append(Section(t("margin.spread"), "", [
                (t("margin.spread_type"), t("margin.credit") if sp.credit else t("margin.debit")),
                (t("margin.spread_req"), fmoney(sp.requirement)),
                (t("margin.spread_loss"), fmoney(sp.max_loss))]))
        return secs
    m = margin.margin_crypto(kind, s, k, p, qty, a, b)
    return [Section(t("common.result"), out, [
        (t("margin.otm"), fmoney(m.otm)), (t("margin.crypto_ratio"), fpct(m.ratio * 100, 1)),
        (t("margin.per_contract"), fmoney(m.per_contract)), (t("margin.total_approx"), fmoney(m.total))])]


# ---------------------------------------------------------------- کارمزد
GEN_FIELDS = (
    ("commission", "settings.g_commission", 1, True),
    ("commission_order", "settings.g_commission_order", 1, True),
    ("commission_pct", "settings.g_commission_pct", 100, False),
    ("exch_fee", "settings.g_exch_fee", 1, True),
    ("exch_pct", "settings.g_exch_pct", 100, False),
    ("reg_pct", "settings.g_reg_pct", 100, False),
    ("buy_tax_pct", "settings.g_buy_tax_pct", 100, False),
    ("sell_tax_pct", "settings.g_sell_tax_pct", 100, False),
    ("gst_pct", "settings.g_gst_pct", 100, False),
    ("exercise_fee", "settings.g_exercise_fee", 1, True),
    ("cash_ex_tax_pct", "settings.g_cash_ex_tax_pct", 100, False),
    ("delivery_buyer_pct", "settings.g_delivery_buyer_pct", 100, False),
    ("delivery_seller_pct", "settings.g_delivery_seller_pct", 100, False),
    ("stock_pct", "settings.g_stock_pct", 100, False),
)


def fees_fields(st) -> list[Field]:
    d = defaults(st)
    v = variant()
    mk = st.market()
    key = st.market_key
    cash_spot = key == "crypto" or (mk.generic and mk.cash_settled)
    return [
        Field("exchange", t("field.exchange"), "choice", options=exchange_names(), visible=key == "tse"),
        Field("kind", t("field.kind"), "choice", options=kinds()),
        Field("side", t("fees.position"), "choice", options=[t("fees.long_holder"), t("fees.short_writer")]),
        Field("price", t("fees.option_price"), default=d["fee_price"]),
        Field("strike", t("field.strike"), default=d["strike"]),
        Field("spot", t("fees.settle_spot") if cash_spot else t("field.spot_" + v), default=d["spot"],
              visible=cash_spot),
        Field("size", t("field.size_" + v), default=inp(mk.default_size), visible=key != "crypto"),
        Field("qty", t("field.qty"), default=d["qty"]),
        Field("fund", t("field.fund"), "switch", hint=t("fees.fund_sub"), visible=key == "tse"),
    ]


def fees_calc(st, vals: dict) -> list[Section]:
    key = st.market_key
    mk0 = st.market()
    ex = EXCHANGE_KEYS[int(vals.get("exchange") or 0)]
    kind = KIND_KEYS[int(vals.get("kind") or 0)]
    side = "long" if int(vals.get("side") or 0) == 0 else "short"
    p = num(vals, "price", minimum=0)
    k = num(vals, "strike", minimum=1e-9)
    cash_spot = key == "crypto" or (mk0.generic and mk0.cash_settled)
    if key == "crypto":
        s = num(vals, "spot", minimum=1e-9)
        size = 1.0
        qty = num(vals, "qty", minimum=0.1)
    else:
        s = num(vals, "spot", minimum=1e-9) if cash_spot else k
        size = num(vals, "size", minimum=1e-9)
        qty = int(num(vals, "qty", minimum=1))
    fund = bool(vals.get("fund"))
    trade_side = "buy" if side == "long" else "sell"
    out = t("common.outputs_in", ccy=ccy_name(CTX.display))
    if key == "tse":
        size = int(size)
        tf = fees.trade_fee(p * size * qty, ex, trade_side, st.fs)
        exf = k * size * qty * st.fs.exercise_rate
        total_ex = fees.exercise_costs(kind, side, k, size, qty, True, fund, st.fs)
        rows = [(t("fees.trade_fee"), fmoney(tf)), (t("fees.ex_fee_tse"), fmoney(exf)),
                (t("fees.tax_tse"), fmoney(total_ex - exf)), (t("fees.total_physical"), fmoney(tf + total_ex)),
                (t("fees.breakeven"), fmoney(fees.breakeven(kind, side, k, p, ex, fund, st.fs), convert=False))]
        return [Section(t("common.result"), out, rows)]
    mk = market(st, spot=s)
    tf = mk.option_fee(p, size, qty, trade_side, s)
    if key == "us":
        exf = qty * mk.us.exercise
        total_ex = mk.expiry_cost(kind, side, k, size, qty, k)
        rows = [(t("fees.us_trade"), fmoney(tf)), (t("fees.us_ex"), fmoney(exf)),
                (t("fees.us_sec_delivery"), fmoney(total_ex - exf)), (t("fees.total_exercised"), fmoney(tf + total_ex))]
    elif mk.generic:
        settle_s = s if mk.cash_settled else k
        total_ex = mk.expiry_cost(kind, side, k, size, qty, settle_s)
        exch = (mk.gen.exch_fee.get(mk.product, 0.0) * qty * mk.fee_scale
                + (mk.gen.exch_pct + mk.gen.reg_pct) * p * size * qty)
        ex_txt = t("fees.otm_no_fee") if mk.cash_settled and intrinsic(kind, s, k) <= 0 else fmoney(total_ex)
        rows = [(t("fees.gen_trade"), fmoney(tf)),
                (t("fees.gen_ex_cash") if mk.cash_settled else t("fees.gen_ex_phys"), ex_txt),
                (t("fees.exch_only"), fmoney(exch)),
                (t("fees.total_settled") if mk.cash_settled else t("fees.total_exercised"), fmoney(tf + total_ex))]
    else:
        per_trade = MK.crypto_trade_fee_per_contract(s, p, mk.crypto)
        capped = mk.crypto.trade_cap * p < mk.crypto.trade_rate * s
        value = intrinsic(kind, s, k)
        settle = mk.expiry_cost(kind, side, k, size, qty, s)
        rows = [(t("fees.crypto_trade"), fmoney(per_trade * qty)),
                (t("fees.crypto_settle"), fmoney(settle) if value > 0 else t("fees.otm_no_fee")),
                (t("fees.crypto_cap_used"), t("fees.cap_premium") if capped else t("fees.cap_underlying")),
                (t("fees.total_settled"), fmoney(tf + settle))]
    be = strategy.single_leg_breakeven(kind, side, k, p, mk, size, qty)
    rows.append((t("fees.breakeven"), "—" if be is None else (fprice(be) if mk.index else fmoney(be, convert=False))))
    return [Section(t("common.result"), out, rows)]


def settings_fee_fields(st) -> list[Field]:
    """کارمزدهای قابل تغییر بازار فعلی (ذخیره می‌شوند)."""
    key = st.market_key
    out = []
    if key == "us":
        f = st.us_fees
        for name, label, val, scale in (("commission", "settings.us_commission", f.commission, 1),
                                        ("regulatory", "settings.us_regulatory", f.regulatory, 1),
                                        ("exercise", "settings.us_exercise", f.exercise, 1),
                                        ("sec_rate", "settings.us_sec", f.sec_rate, 1e6),
                                        ("stock_commission", "settings.us_stock", f.stock_commission, 1)):
            out.append(Field(f"fee:{name}:{scale:g}", t(label), default=f"{val * scale:.6g}"))
    elif key == "crypto":
        f = st.crypto_fees
        for name, label, val, scale in (("trade_rate", "settings.cr_trade", f.trade_rate, 100),
                                        ("trade_cap", "settings.cr_trade_cap", f.trade_cap, 100),
                                        ("settle_rate", "settings.cr_settle", f.settle_rate, 100),
                                        ("settle_cap", "settings.cr_settle_cap", f.settle_cap, 100),
                                        ("spot_rate", "settings.cr_spot", f.spot_rate, 100)):
            out.append(Field(f"fee:{name}:{scale:g}", t(label), default=f"{val * scale:.6g}"))
    elif key in MK.GENERIC:
        gf = st.gen_fees[key]
        ccy_major = currency.display_default(st.market().currency)
        for name, label, scale, money in GEN_FIELDS:
            val = gf.exch_fee.get(st.product, 0.0) if name == "exch_fee" else getattr(gf, name)
            title = t(label, ccy=ccy_name(ccy_major)) if money else t(label)
            out.append(Field(f"fee:{name}:{scale:g}", title, default=f"{val * scale:.6g}"))
    return out


def save_fee(st, field_key: str, text: str) -> None:
    _, name, scale = field_key.split(":")
    v = fmt.pnum(text) / float(scale)
    if v < 0:
        raise ValueError("negative")
    vals = {name: v}
    if st.market_key in MK.GENERIC and name == "exch_fee":
        vals = {"exch_fee": {st.product: v}}
    st.set_fees(st.market_key, vals)


def rate_fields(st) -> tuple[list[Field], list[Field]]:
    """نرخ‌ها در برابر دلار، و نرخ‌های مستقیم در برابر ریال (و جفت بازار فعلی)."""
    usd = [rate_field(st, "USD", "IRR")]
    direct = []
    for c in currency.CURRENCIES:
        if c in ("IRR", "USD"):
            continue
        base, quote = currency.canonical_pair(c, "USD")
        usd.append(rate_field(st, base, quote))
        base, quote = currency.canonical_pair(c, "IRR")
        direct.append(rate_field(st, base, quote))
    nat, disp = currency.major(st.market().currency), st.display_ccy
    if nat != disp and "USD" not in (nat, disp) and "IRR" not in (nat, disp):
        base, quote = currency.canonical_pair(nat, disp)
        direct.append(rate_field(st, base, quote))
    return usd, direct


# ---------------------------------------------------------------- استراتژی
def leg_kinds(v: str) -> list[str]:
    return [t("kind.call_long"), t("kind.put_long"), t("kind.underlying_" + v)]


def leg_label(leg: Leg, v: str) -> str:
    names = {"call": t("kind.call"), "put": t("kind.put"), "stock": t("kind.underlying_" + v)}
    return t("leg.label", side=t("side." + leg.side), kind=names[leg.kind])


def leg_sub(leg: Leg, v: str) -> str:
    if leg.kind == "stock":
        return t("leg.stock_sub_" + v, units=fqty(leg.units), price=fprice(leg.price))
    sub = t("leg.option_sub", strike=fprice(leg.strike), price=fprice(leg.price), qty=fqty(leg.qty),
            size=fqty(leg.size))
    extra = []
    if leg.days is not None:
        extra.append(t("leg.extra_days", days=fnum(leg.days)))
    if leg.vol is not None:
        extra.append(t("leg.extra_vol", vol=fpct(leg.vol * 100, 0)))
    if extra:
        sub += t("sep") + t("list_sep").join(extra)
    return sub


def leg_fields(st, leg: Leg | None) -> list[Field]:
    v = variant()
    mk = st.market()
    leg = leg or Leg("call", "long", 0.0, 0.0, 1, mk.default_size)
    return [
        Field("kind", t("field.kind"), "choice", options=leg_kinds(v), default=str(LEG_KIND_KEYS.index(leg.kind))),
        Field("side", t("leg.direction"), "choice", options=[t("side.long"), t("side.short")],
              default="0" if leg.side == "long" else "1"),
        Field("strike", t("field.strike"), default=inp(leg.strike) if leg.strike else ""),
        Field("price", t("leg.price_" + v), default=inp(leg.price) if leg.price else ""),
        Field("qty", t("field.qty"), default=inp(leg.qty)),
        Field("size", t("field.size_" + v), default=inp(leg.size), visible=st.market_key != "crypto"),
        Field("days", t("leg.days"), default="" if leg.days is None else inp(leg.days), hint=t("leg.blank_note")),
        Field("vol", t("leg.vol"), default="" if leg.vol is None else inp(round(leg.vol * 100, 4))),
    ]


def leg_from_vals(st, vals: dict) -> Leg:
    kind = LEG_KIND_KEYS[int(vals.get("kind") or 0)]
    side = "long" if int(vals.get("side") or 0) == 0 else "short"
    mk = st.market()
    strike = 0.0 if kind == "stock" else num(vals, "strike", minimum=1e-9)
    price = num(vals, "price", minimum=0)
    qty = num(vals, "qty", minimum=mk.min_qty)
    size = 1.0 if st.market_key == "crypto" else num(vals, "size", minimum=1e-9)
    days = num(vals, "days", minimum=0) if str(vals.get("days") or "").strip() else None
    vol = num(vals, "vol", minimum=0) / 100 if str(vals.get("vol") or "").strip() else None
    return Leg(kind, side, strike, price, qty if mk.fractional else int(qty), size, days, vol)


def strategy_fields(st) -> list[Field]:
    d = defaults(st)
    v = variant()
    fs = [
        Field("spot", t("field.spot_" + v), default=d["spot"]),
        Field("days", t("field.days"), default="30"),
        Field("vol", t("field.vol"), default=d["vol"]),
        Field("rate", t("field.rate_short"), default=inp(st.rate_pct())),
        Field("q", t("field.div_yield"), default="0", visible=st.market_key not in ("tse", "crypto")),
        Field("exchange", t("field.exchange"), "choice", options=exchange_names(), visible=st.market_key == "tse"),
        Field("fund", t("field.fund"), "switch", hint=t("strategy.fund_sub"), visible=st.market_key == "tse"),
    ]
    fx = fx_field(st)
    if fx:
        fs.append(fx)
    return fs


def strategy_params(st, vals: dict):
    spot = num(vals, "spot", minimum=1e-9)
    days = num(vals, "days", minimum=0)
    vol = num(vals, "vol", minimum=0) / 100
    r = num(vals, "rate", minimum=-100) / 100
    q = num(vals, "q", default=0.0) / 100 if st.market_key not in ("tse", "crypto") else 0.0
    mk = market(st, exchange=EXCHANGE_KEYS[int(vals.get("exchange") or 0)], fund=bool(vals.get("fund")),
                q=q, spot=spot)
    return spot, days, vol, r, mk


def preset_names() -> list[str]:
    return [t("strategy.preset")] + [t("preset." + k) for k in strategy.PRESETS]


def build_preset(st, vals: dict, index: int) -> list[Leg]:
    name = list(strategy.PRESETS)[index]
    spot, days, vol, r, mk = strategy_params(st, vals)
    return strategy.build_preset(name, spot, days, r, vol, mk)


@dataclass
class StrategyResult:
    expiry: list = field(default_factory=list)   # [(قیمت، سود و زیان به واحد نمایش)]
    today: list = field(default_factory=list)
    spot: float | None = None
    band: tuple[float, float] | None = None
    sections: list[Section] = field(default_factory=list)
    chart_desc: str = ""
    max_days: int = 0
    whatif_state: str = ""


def model_name(mk) -> str:
    return t("model.american" if mk.american else "model.european")


def strategy_eval(st, vals: dict, legs: list[Leg], fwd: float = 0.0, ivs: float = 0.0,
                  sm: float = 0.0) -> StrategyResult:
    """سود و زیان، نمودار، خلاصه و یونانی‌های موقعیت. fwd روز جلوتر، ivs تغییر نوسان (کسر)،
    sm تغییر قیمت پایه (کسر) برای «اگر چه می‌شد»."""
    spot, days, vol, r, mk = strategy_params(st, vals)
    res = StrategyResult()
    if not legs:
        res.chart_desc = t("strategy.chart_desc", model=model_name(mk))
        return res
    t0 = strategy.first_expiry(legs, days)
    res.max_days = max(int(t0), 0)
    fwd = min(max(fwd, 0.0), t0)
    s_eff = spot * (1 + sm)
    multi = strategy.multi_expiry(legs, days)
    res.chart_desc = (t("strategy.chart_desc_multi", days=fnum(t0), model=model_name(mk)) if multi
                      else t("strategy.chart_desc", model=model_name(mk)))
    lo, hi = strategy.price_range(legs, spot)
    conv = fmt.to_display
    res.expiry = [(x, conv(y)) for x, y in strategy.curve(legs, lo, hi, n=161 if not multi else 101,
                                                         days=days, r=r, vol=vol, market=mk)]
    if t0 - fwd > 0:
        res.today = [(x, conv(y)) for x, y in strategy.curve(
            legs, lo, hi, n=61 if (mk.american or multi) else 121, today=True, days=days, r=r, vol=vol,
            market=mk, elapsed=fwd, vol_shift=ivs)]
    s = strategy.summarize(legs, spot, days, r, vol, mk, elapsed=fwd, vol_shift=ivs)
    stt = strategy.stats(legs, s_eff, days, r, vol, mk, summary=s, elapsed=fwd, vol_shift=ivs)
    res.spot = s_eff
    res.band = stt.range_1sd if t0 - fwd > 0 else None
    if stt.risk_reward is None:
        rr = t("unlimited")
    elif stt.risk_reward > 0:
        rr = t("summary.rr_fmt", one=fnum(1), x=fnum(stt.risk_reward, 2))
    else:
        rr = t("summary.no_profit")
    summary = [
        (t("summary.net"), fmoney(s.net_premium, sign=True, pos=t("summary.received"), neg=t("summary.paid"))),
        (t("summary.fees"), fmoney(s.total_fees_open)),
        (t("summary.maxp"), fmoney(s.max_profit)),
        (t("summary.maxl"), fmoney(s.max_loss)),
        (t("summary.be"), t("list_sep").join(fprice(b) for b in s.breakevens) or t("summary.none")),
        (t("summary.rr"), rr),
        (t("summary.pop"), fpct(stt.prob_profit * 100, 1)),
        (t("summary.ev"), fmoney(stt.expected_pnl, sign=True)),
        (t("summary.move"), t("summary.move_fmt", move=fmoney(stt.move_1sd, convert=False),
                              lo=fprice(stt.range_1sd[0]), hi=fprice(stt.range_1sd[1]))),
    ]
    mk_fast = mk.with_(steps=min(mk.steps, 50)) if mk.american else mk
    g = strategy.position_greeks(legs, s_eff, days, r, vol, mk_fast, fwd, ivs)
    wpnl = strategy.value_at(legs, s_eff, fwd, days, r, vol, mk_fast, vol_shift=ivs)
    v = variant()
    res.whatif_state = t("whatif.state", days=fnum(fwd), iv=fpct((vol + ivs) * 100, 0), spot=fprice(s_eff))
    greeks = [
        (t("summary.delta_" + v), fnum(g["delta"], 2 if st.market_key == "crypto" else 1)),
        (t("pg.delta_money"), fmoney(g["delta"] * s_eff)),
        (t("pg.delta_1pct"), fmoney(g["delta"] * s_eff * 0.01)),
        (t("pg.gamma_1pct"), fmoney(g["gamma"] * s_eff * s_eff * 0.01)),
        (t("pg.theta"), fmoney(g["theta_day"])),
        (t("pg.vega"), fmoney(g["vega_pct"])),
    ]
    out = t("common.outputs_in", ccy=ccy_name(CTX.display))
    res.sections = [
        Section(t("whatif.pnl"), res.whatif_state, [(t("whatif.pnl"), fmoney(wpnl, sign=True))]),
        Section(t("summary.title"), out, summary),
        Section(t("pg.title"), t("pg.desc", ccy=ccy_name(CTX.display)), greeks),
    ]
    return res


def legs_to_journal(st, vals: dict, legs: list[Leg], prefix: str) -> int:
    spot, days, _vol, _r, mk = strategy_params(st, vals)
    today = dt.date.today()
    n = 0
    for leg in legs:
        if leg.kind == "stock":
            continue
        d = days if leg.days is None else leg.days
        sym = f"{prefix} {'C' if leg.kind == 'call' else 'P'}{latin(fprice(leg.strike))}".strip()
        if not prefix:
            sym = sym.replace(" ", "")
        st.journal.add(Trade(
            date=today, symbol=sym, kind=leg.kind, side="buy" if leg.side == "long" else "sell",
            qty=leg.qty, price=leg.price, size=leg.size, strike=leg.strike,
            expiry=today + dt.timedelta(days=round(d)), market=st.market_key,
            exchange=mk.exchange if st.market_key == "tse" else "tse",
            spot=spot if st.market_key == "crypto" else 0.0, product=st.product))
        n += 1
    return n


def leg_to_dict(leg: Leg) -> dict:
    return dict(kind=leg.kind, side=leg.side, strike=leg.strike, price=leg.price, qty=leg.qty, size=leg.size,
                days=leg.days, vol=leg.vol)


def leg_from_dict(d: dict) -> Leg:
    return Leg(d["kind"], d["side"], float(d.get("strike", 0)), float(d.get("price", 0)),
               float(d.get("qty", 1)), float(d.get("size", 1)),
               None if d.get("days") is None else float(d["days"]),
               None if d.get("vol") is None else float(d["vol"]))


# ---------------------------------------------------------------- دفتر معاملات
def journal_fields(st) -> list[Field]:
    v = variant()
    mk = st.market()
    key = st.market_key
    return [
        Field("date", t("journal.date"), "text", default=fmt.today_str()),
        Field("symbol", t("journal.symbol_" + v), "text"),
        Field("kind", t("field.kind"), "choice", options=kinds()),
        Field("side", t("journal.side"), "choice", options=[t("side.buy"), t("side.sell")]),
        Field("action", t("journal.action"), "choice",
              options=[t("journal.act_trade"), t("journal.act_expire"), t("journal.act_exercise")]),
        Field("qty", t("field.qty"), default="1"),
        Field("price", t("journal.price", ccy=ccy_name(CTX.native))),
        Field("size", t("field.size_" + v), default=inp(mk.default_size), visible=key != "crypto"),
        Field("strike", t("field.strike")),
        Field("spot", t("journal.spot"), visible=key == "crypto"),
        Field("expiry", t("journal.expiry_opt"), "text"),
        Field("exchange", t("field.exchange"), "choice", options=exchange_names(), visible=key == "tse"),
        Field("fee", t("journal.fee", ccy=ccy_name(CTX.native)), hint=t("journal.add_body")),
        Field("note", t("journal.note"), "text"),
    ]


def journal_trade(st, vals: dict) -> Trade:
    key = st.market_key
    mk = st.market()
    act = ACTION_KEYS[int(vals.get("action") or 0)]
    symbol = str(vals.get("symbol") or "").strip()
    if not symbol:
        raise FieldError("symbol")
    try:
        date = fmt.parse_date(str(vals.get("date") or ""))
    except ValueError:
        raise FieldError("date") from None
    exp_txt = str(vals.get("expiry") or "").strip()
    try:
        expiry = fmt.parse_date(exp_txt) if exp_txt else None
    except ValueError:
        raise FieldError("expiry") from None
    frac = key == "crypto"
    q = num(vals, "qty", minimum=mk.min_qty)
    return Trade(
        date=date, symbol=symbol, kind=KIND_KEYS[int(vals.get("kind") or 0)],
        side="buy" if int(vals.get("side") or 0) == 0 else "sell",
        qty=q if frac else int(q),
        price=0.0 if act == "expire" else num(vals, "price", minimum=0),
        size=1.0 if frac else num(vals, "size", minimum=1e-9),
        strike=num(vals, "strike", default=0.0, minimum=0),
        expiry=expiry, market=key,
        exchange=EXCHANGE_KEYS[int(vals.get("exchange") or 0)] if key == "tse" else "tse",
        spot=num(vals, "spot", default=0.0, minimum=0) if frac else 0.0,
        action=act, product=st.product, note=str(vals.get("note") or "").strip(),
        fee=num(vals, "fee", minimum=0) if str(vals.get("fee") or "").strip() else None)


def bidi(s: str) -> str:
    return fmt.bidi(s)


def journal_summary(st) -> Section:
    tot = st.journal.totals(st.market_key)
    return Section(t("journal.summary"),
                   t("journal.summary_desc", market=t("market." + st.market_key), ccy=ccy_name(CTX.display)), [
                       (t("journal.realized"), fmoney(tot["realized"], sign=True)),
                       (t("journal.fees"), fmoney(tot["fees"])),
                       (t("journal.open"), fnum(tot["open_positions"])),
                       (t("journal.count"), fnum(tot["trades"]))])


def journal_positions(st) -> list[tuple[str, str]]:
    out = []
    for p in sorted(st.journal.positions(st.market_key), key=lambda p: (abs(p.net_qty) < 1e-9, p.symbol)):
        if abs(p.net_qty) > 1e-9:
            side = t("journal.pos_long") if p.net_qty > 0 else t("journal.pos_short")
            sub = t("journal.pos_sub", side=side, qty=fqty(abs(p.net_qty)), avg=fprice(p.avg_price),
                    realized=fmoney(p.realized, sign=True))
        else:
            sub = t("journal.pos_closed", result=fmoney(p.realized, sign=True))
        if p.expiry:
            try:
                sub += t("sep") + t("journal.expiry", date=fmt.fdate(dt.date.fromisoformat(p.expiry)))
            except ValueError:
                pass
        out.append((bidi(p.symbol), sub))
    return out


def journal_trades(st) -> list[tuple[int, str, str]]:
    out = []
    for r in reversed(st.journal.trades(st.market_key)):
        side = t("side.buy") if r["side"] == "buy" else t("side.sell")
        act = {"expire": t("journal.tag_expire"), "exercise": t("journal.tag_exercise")}.get(r["action"], "")
        d = fmt.fdate(dt.date.fromisoformat(r["date"]))
        note = t("sep") + bidi(r["note"]) if r["note"] else ""
        out.append((r["id"], f"{side} {bidi(r['symbol'])}{act}",
                    t("journal.trade_sub", date=d, qty=fqty(r["qty"]), price=fprice(r["price"]),
                      fee=fmoney(r["fee"])) + note))
    return out


def journal_csv(st) -> str:
    """همهٔ معاملات (همهٔ بازارها) به قالب CSV همان خروجی رومیزی."""
    import csv
    import io
    rows = st.journal.trades()
    buf = io.StringIO()
    w = csv.writer(buf)
    if rows:
        w.writerow(rows[0].keys())
        for r in rows:
            w.writerow(list(r))
    else:
        w.writerow(st.journal.CSV_FIELDS)
    return "\ufeff" + buf.getvalue()


# ---------------------------------------------------------------- سربرگ
def market_names() -> list[str]:
    return [t("market." + k) for k in MK.KEYS]


def product_names(st) -> list[str]:
    return [t("prod." + p) for p in MK.PRODUCTS[st.market_key]]


def currency_names() -> list[str]:
    return [t("ccy_unit." + c) for c in currency.CURRENCIES]


# --- شکستن متن بلند به چند سطر (برچسب Toga در اندروید خودش نمی‌شکند و بیرون می‌زند)
_NARROW = set(" .,:;'|!iljft()[]-/،٫٬")
_WIDE = set("MWmw@%—")


def text_width(text: str, font_size: float) -> float:
    """پهنای تقریبی متن (dp) برای فونت وزیرمتن/روبوتو؛ کمی بیشتر از واقعی تا بیرون نزند."""
    w = 0.0
    for ch in text:
        if ch in _NARROW:
            w += 0.32
        elif ch in _WIDE:
            w += 0.85
        elif ch.isupper():
            w += 0.64
        elif ch.isdigit():
            w += 0.58
        elif ch in "\u200c\u200d\u200e\u200f" or "\u064b" <= ch <= "\u065f" or ch == "\u0670":
            continue      # نیم‌فاصله، نشانه‌های جهت و اعراب پهنا ندارند
        elif "\u0600" <= ch <= "\u06ff":
            w += 0.45     # حروف پیوستهٔ فارسی در وزیرمتن (اندازه‌گیری‌شده در عکس شبیه‌ساز)
        else:
            w += 0.5
    return w * font_size


def wrap_text(text: str, width: float, font_size: float) -> str:
    """متن را در مرز واژه‌ها می‌شکند تا هر سطر از width (dp) پهن‌تر نشود."""
    if not text or width <= 0:
        return text or ""
    out = []
    for para in str(text).split("\n"):
        line = ""
        for word in para.split(" "):
            cand = word if not line else line + " " + word
            if line and text_width(cand, font_size) > width:
                out.append(line)
                line = word
            else:
                line = cand
        out.append(line)
    return "\n".join(out)
