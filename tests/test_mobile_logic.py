"""آزمون منطق نسخهٔ اندروید (android/src/pargar_mobile/logic.py) بدون Toga و بدون GTK."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "android", "src"))

from pargar import i18n  # noqa: E402
from pargar.core import markets as MK  # noqa: E402
from pargar.state import AppState  # noqa: E402
from pargar_mobile import logic as L  # noqa: E402


@pytest.fixture
def st(tmp_path):
    s = AppState(tmp_path / "j.db")
    yield s
    s.journal.close()
    i18n.set_lang("fa")


def _vals(fields):
    return {f.key: f.default for f in fields if f.kind != "rate"}


@pytest.mark.parametrize("key", MK.KEYS)
@pytest.mark.parametrize("lang", ["fa", "en"])
def test_every_market_every_page(st, key, lang):
    st.set("lang", lang)
    st.set("market", key)
    for prod in MK.PRODUCTS[key]:
        st.set("product", prod)
        L.configure(st)
        secs, _ = L.calc(st, _vals(L.calc_fields(st)))
        assert secs[0].rows and all(v for _, v in secs[0].rows)
        assert L.margin_calc(st, _vals(L.margin_fields(st)))[0].rows
        assert L.fees_calc(st, _vals(L.fees_fields(st)))[0].rows
        v = _vals(L.strategy_fields(st))
        legs = L.build_preset(st, v, list(L.strategy.PRESETS).index("long_straddle"))
        res = L.strategy_eval(st, v, legs, 3, 0.02, 0.05)
        assert res.expiry and res.today and res.sections


def test_persian_digits_and_english(st):
    L.configure(st)
    secs, _ = L.calc(st, _vals(L.calc_fields(st)))
    assert any(ch in secs[0].rows[0][1] for ch in "۰۱۲۳۴۵۶۷۸۹")
    st.set("lang", "en")
    L.configure(st)
    secs, _ = L.calc(st, _vals(L.calc_fields(st)))
    assert secs[0].rows[0][1].endswith("IRR") and not any(ch in secs[0].rows[0][1] for ch in "۰۱۲۳۴۵۶۷۸۹")


def test_invalid_field_is_reported(st):
    L.configure(st)
    v = _vals(L.calc_fields(st))
    v["spot"] = "abc"
    with pytest.raises(L.FieldError) as e:
        L.calc(st, v)
    assert e.value.key == "spot"
    v["spot"] = "۱۰۰۰۰"            # رقم فارسی پذیرفته می‌شود
    L.calc(st, v)


def test_today_rate_field_frankfurt_in_rial(st):
    st.set("market", "eurex")
    st.set("display_ccy", "IRR")
    L.configure(st)
    fx = [f for f in L.calc_fields(st) if f.kind == "rate"]
    assert len(fx) == 1 and fx[0].pair == ("EUR", "IRR")
    info = L.set_rate(st, ("EUR", "IRR"), "1350000")
    assert info["how"] == "direct" and not info["placeholder"]
    secs, _ = L.calc(st, _vals(L.calc_fields(st)))
    eur = st.market().price("call", 100, 100, 30, 0.02, 0.25)
    assert secs[0].rows[0][1].startswith(L.fmt.fnum(eur * 1_350_000, 0)[:3])
    # بازار ریالی با نمایش ریال: فیلد نرخ لازم نیست
    st.set("market", "tse")
    L.configure(st)
    assert not [f for f in L.calc_fields(st) if f.kind == "rate"]


def test_calc_expiry_date_fills_days(st):
    import datetime as dt
    L.configure(st)
    v = _vals(L.calc_fields(st))
    v["expiry"] = L.fmt.fdate(dt.date.today() + dt.timedelta(days=45))
    _, upd = L.calc(st, v)
    assert upd["days"] == "45"


def test_journal_roundtrip_and_csv(st):
    L.configure(st)
    v = _vals(L.journal_fields(st))
    v.update(symbol="ضهرم1043", price="600", strike="10000")
    st.journal.add(L.journal_trade(st, v))
    v.update(side="1", price="800")
    st.journal.add(L.journal_trade(st, v))
    assert len(L.journal_trades(st)) == 2
    assert "ضهرم1043" in L.journal_positions(st)[0][0]
    csv = L.journal_csv(st)
    assert csv.startswith("\ufeffid,date,symbol") and csv.count("\n") == 3
    v["symbol"] = " "
    with pytest.raises(L.FieldError):
        L.journal_trade(st, v)


def test_strategy_legs_roundtrip_and_journal(st):
    st.set("market", "us")
    L.configure(st)
    v = _vals(L.strategy_fields(st))
    legs = L.build_preset(st, v, list(L.strategy.PRESETS).index("iron_condor"))
    assert [L.leg_from_dict(L.leg_to_dict(x)) for x in legs] == legs
    lv = _vals(L.leg_fields(st, legs[0]))
    assert L.leg_from_vals(st, lv) == legs[0]
    assert L.legs_to_journal(st, v, legs, "SPY") == 4
    assert len(st.journal.trades("us")) == 4


def test_saved_fees_and_margin_coeffs(st):
    st.set("market", "eurex")
    L.configure(st)
    f = [x for x in L.settings_fee_fields(st) if ":commission:" in x.key][0]
    L.save_fee(st, f.key, "2.5")
    assert st.gen_fees["eurex"].commission == 2.5
    v = _vals(L.margin_fields(st))
    v["coef_a"] = "25"
    L.save_margin_coeffs(st, v)
    assert st.margin_coeffs({"a": 20, "b": 10})["a"] == 25


def test_state_without_gtk(tmp_path):
    """AppState (pargar/state.py) بدون GTK کار می‌کند و نرخ‌ها ذخیره می‌شوند."""
    s = AppState(tmp_path / "x.db")
    s.set_pair("EUR", "IRR", 1_234_567)
    s.journal.close()
    s2 = AppState(tmp_path / "x.db")
    assert s2.rate_status("EUR", "IRR")["how"] == "direct"
    s2.journal.close()


def test_wrap_text_keeps_lines_inside_width():
    text = "The blue curve, matrix, greeks and stats are recalculated with these changes"
    out = L.wrap_text(text, 200, 12)
    lines = out.split("\n")
    assert len(lines) > 1
    assert all(L.text_width(x, 12) <= 200 for x in lines)
    assert out.replace("\n", " ") == text
    fa = "منحنی آبی، ماتریس، یونانی‌ها و آمار با این تغییرها دوباره حساب می‌شوند"
    assert L.wrap_text(fa, 150, 12).replace("\n", " ") == fa
    assert L.wrap_text("short", 300, 14) == "short"


def test_rate_text_ok():
    assert L.rate_text_ok(("EUR", "IRR"), "۱۴۵۰۰۰۰")
    assert L.rate_text_ok(("EUR", "IRR"), "")          # جفت بی‌دلار: خالی یعنی از راه دلار
    assert not L.rate_text_ok(("USD", "IRR"), "")
    assert not L.rate_text_ok(("EUR", "IRR"), "-5")
    assert not L.rate_text_ok(("EUR", "IRR"), "abc")
