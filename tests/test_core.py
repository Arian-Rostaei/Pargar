import datetime as dt
import math

import pytest

from pargar.core import fees, jalali, margin, pricing, strategy
from pargar.core.journal import Journal, Trade


# --- تاریخ شمسی
@pytest.mark.parametrize("g, j", [
    (dt.date(2026, 12, 28), (1405, 10, 7)),
    (dt.date(2026, 3, 21), (1405, 1, 1)),
    (dt.date(2025, 3, 20), (1403, 12, 30)),   # ۱۴۰۳ کبیسه
    (dt.date(1979, 2, 11), (1357, 11, 22)),
])
def test_jalali(g, j):
    assert jalali.to_jalali(g) == j
    assert jalali.to_gregorian(*j) == g


def test_jalali_parse_and_fmt():
    d = jalali.parse("۱۴۰۵/۱۰/۳۰")
    assert jalali.fmt(d) == "۱۴۰۵/۱۰/۳۰"
    assert jalali.fmt(d, persian_digits=False) == "1405/10/30"
    with pytest.raises(ValueError):
        jalali.parse("1404/12/30")   # ۱۴۰۴ کبیسه نیست


# --- بلک‌شولز
def test_bs_reference():
    assert pricing.bs_price("call", 100, 100, 365, 0.05, 0.2) == pytest.approx(10.4506, abs=1e-3)
    assert pricing.bs_price("put", 100, 100, 365, 0.05, 0.2) == pytest.approx(5.5735, abs=1e-3)


def test_put_call_parity():
    s, k, d, r, v = 9800, 10000, 45, 0.3, 0.45
    c = pricing.bs_price("call", s, k, d, r, v)
    p = pricing.bs_price("put", s, k, d, r, v)
    assert c - p == pytest.approx(s - k * math.exp(-r * d / 365), rel=1e-9)


def test_greeks_signs():
    g = pricing.greeks("call", 100, 100, 30, 0.3, 0.4)
    assert 0 < g.delta < 1 and g.gamma > 0 and g.theta_day < 0 and g.vega_pct > 0
    gp = pricing.greeks("put", 100, 100, 30, 0.3, 0.4)
    assert -1 < gp.delta < 0
    assert g.delta - gp.delta == pytest.approx(1.0, abs=1e-9)


def test_implied_vol_roundtrip():
    price = pricing.bs_price("call", 12000, 13000, 60, 0.3, 0.55)
    assert pricing.implied_vol("call", price, 12000, 13000, 60, 0.3) == pytest.approx(0.55, abs=1e-4)


# --- کارمزد
def test_trade_fee_example():
    # ۱۰ قرارداد ۱٬۰۰۰ سهمی به قیمت ۵۰۰ ریال در بورس تهران → ۵٬۱۵۰ ریال
    assert fees.trade_fee(500 * 1000 * 10, "tse", "buy") == pytest.approx(5150)
    assert fees.trade_rate("ifb", "buy") == pytest.approx(0.00102)


def test_exercise_fee_and_tax():
    # ۱۰ قرارداد، اعمال ۱۰٬۰۰۰ → ارزش ۱۰۰ میلیون، کارمزد ۵۰٬۰۰۰
    assert fees.exercise_costs("call", "long", 10000, 1000, 10) == pytest.approx(50_000)
    assert fees.exercise_costs("call", "short", 10000, 1000, 10) == pytest.approx(550_000)
    assert fees.exercise_costs("call", "short", 10000, 1000, 10, fund=True) == pytest.approx(50_000)


# --- وجه تضمین (مثال‌های ماشین‌حساب بورس تهران)
def test_margin_put_example():
    m = margin.margin("put", spot=9999, strike=8000, price=100)
    assert m.v1 == 810_000 and m.per_contract == 910_000


def test_margin_call_example():
    m = margin.margin("call", spot=10000, strike=10000, price=600)
    assert m.per_contract == 2_610_000


def test_margin_call_far_otm_rule_difference():
    m = margin.margin("call", spot=9999, strike=11000, price=1500)
    assert m.per_contract == 2_500_000
    assert m.alt_text_rule == 2_610_000


def test_margin_exact_multiple_adds_one_step():
    # وقتی max(I1, I2) مضرب C است، باز یک C اضافه می‌شود
    m = margin.margin("put", spot=10000, strike=10000, price=0)
    assert m.v1 == 2_010_000


# --- استراتژی
def test_long_call_summary():
    legs = [strategy.Leg("call", "long", strike=10000, price=500, qty=1)]
    s = strategy.summarize(legs, 10000, 30, 0.3, 0.4)
    assert s.max_profit is None                       # سود نامحدود
    assert s.max_loss == pytest.approx(-(500_000 + fees.trade_fee(500_000, "tse", "buy")))
    assert len(s.breakevens) == 1
    be = fees.breakeven("call", "long", 10000, 500)
    assert s.breakevens[0] == pytest.approx(be, abs=10)


def test_bull_call_spread_bounded():
    legs = [strategy.Leg("call", "long", 10000, 600), strategy.Leg("call", "short", 11000, 250)]
    s = strategy.summarize(legs, 10000, 30, 0.3, 0.4)
    assert s.max_profit is not None and s.max_loss is not None
    assert s.max_profit > 0 > s.max_loss


def test_covered_call_net_delta_positive():
    legs = [strategy.Leg("stock", "long", price=10000, qty=1, size=1000),
            strategy.Leg("call", "short", 11000, 300)]
    s = strategy.summarize(legs, 10000, 30, 0.3, 0.4)
    assert 0 < s.delta < 1000
    assert s.max_profit is not None


# --- دفتر معاملات
def test_journal_round_trip(tmp_path):
    j = Journal(tmp_path / "j.db")
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "ضهرم1043", "call", "buy", qty=2, price=1000, strike=120000))
    j.add(Trade(d, "ضهرم1043", "call", "buy", qty=2, price=2000, strike=120000))
    j.add(Trade(d, "ضهرم1043", "call", "sell", qty=3, price=3000, strike=120000))
    (p,) = j.positions()
    assert p.net_qty == 1
    fee_buy = fees.trade_fee(2_000_000, "tse", "buy") + fees.trade_fee(4_000_000, "tse", "buy")
    cost = 6_000_000 + fee_buy
    sell_cash = 9_000_000 - fees.trade_fee(9_000_000, "tse", "sell")
    assert p.realized == pytest.approx(sell_cash - cost * 3 / 4)
    assert p.cost == pytest.approx(cost / 4)


def test_journal_short_then_expire(tmp_path):
    j = Journal(tmp_path / "j.db")
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "طهرم1043", "put", "sell", qty=5, price=400, strike=100000))
    j.add(Trade(d, "طهرم1043", "put", "buy", qty=5, price=0, strike=100000, action="expire"))
    (p,) = j.positions()
    assert p.net_qty == 0
    assert p.realized == pytest.approx(2_000_000 - fees.trade_fee(2_000_000, "tse", "sell"))
    assert j.totals()["trades"] == 2


def test_journal_flip_direction(tmp_path):
    j = Journal(tmp_path / "j.db")
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "X", "call", "buy", qty=1, price=100, fee=0))
    j.add(Trade(d, "X", "call", "sell", qty=3, price=200, fee=0))
    (p,) = j.positions()
    assert p.net_qty == -2
    assert p.realized == pytest.approx(100_000)
    assert p.cost == pytest.approx(-400_000)


def test_pnl_matrix_shape_and_expiry_column():
    legs = [strategy.Leg("call", "long", 10000, 500, 1000, 1)]
    m = strategy.pnl_matrix(legs, 10000, 30, 0.3, 0.4, step_pct=5, n_each_side=4, n_cols=5)
    assert len(m.prices) == 9 and len(m.days_left) == 5
    assert m.days_left[0] == 30 and m.days_left[-1] == 0
    assert m.prices[0] > m.prices[-1]
    # ستون سررسید باید با منحنی سررسید یکی باشد
    for s, row in zip(m.prices, m.values):
        assert abs(row[-1] - strategy.leg_pnl_expiry(legs[0], s)) < 1e-6
    # کال خریده: با بالا رفتن قیمت، سود بیشتر
    col0 = [row[0] for row in m.values]
    assert col0 == sorted(col0, reverse=True)


def test_stats_probability_and_move():
    # کال خریده در قیمت: احتمال سود کمتر از ۵۰٪ است (باید پرمیوم را جبران کند)
    legs = [strategy.Leg("call", "long", 10000, 500, 1, 1000)]
    st = strategy.stats(legs, 10000, 30, 0.3, 0.4)
    assert 0.2 < st.prob_profit < 0.5
    assert abs(st.move_1sd - 10000 * 0.4 * math.sqrt(30 / 365)) < 1e-6
    assert st.risk_reward is None  # سود نامحدود
    # آیرون کاندور: سود و زیان هر دو محدود
    ic = [strategy.Leg("put", "long", 8000, 50, 1, 1000), strategy.Leg("put", "short", 9000, 200, 1, 1000),
          strategy.Leg("call", "short", 11000, 200, 1, 1000), strategy.Leg("call", "long", 12000, 50, 1, 1000)]
    st2 = strategy.stats(ic, 10000, 30, 0.3, 0.4)
    assert st2.risk_reward is not None and st2.risk_reward > 0
    assert 0.3 < st2.prob_profit < 0.95


# --- نسخهٔ ۰٫۳: بازارهای آمریکا و رمزارز، واحد پول، ترجمه، مهاجرت دفتر
from pargar import i18n  # noqa: E402
from pargar.core import currency, markets  # noqa: E402


def test_binomial_american_call_no_dividend_equals_bs():
    for s, k, d, r, v in [(100, 100, 30, 0.04, 0.25), (100, 90, 180, 0.05, 0.3), (50, 60, 365, 0.02, 0.5)]:
        bs = pricing.bs_price("call", s, k, d, r, v)
        am = pricing.american_price("call", s, k, d, r, v, 0.0, 200)
        assert am == pytest.approx(bs, abs=0.01 * max(1, bs) * 0.5)


def test_binomial_european_converges():
    eu = pricing.crr_price("put", 100, 100, 365, 0.05, 0.2, 0.0, 400, american=False)
    assert eu == pytest.approx(pricing.bs_price("put", 100, 100, 365, 0.05, 0.2), abs=0.01)


def test_american_put_at_least_european():
    for s, k in [(80, 100), (100, 100), (120, 100)]:
        am = pricing.american_price("put", s, k, 180, 0.05, 0.3)
        eu = pricing.bs_price("put", s, k, 180, 0.05, 0.3)
        assert am >= eu - 1e-9
        assert am >= k - s - 1e-9
    # پوت عمیقاً در سود: زودتر اعمال می‌شود و از اروپایی گران‌تر است
    assert pricing.american_price("put", 60, 100, 365, 0.08, 0.2) > pricing.bs_price("put", 60, 100, 365, 0.08, 0.2) + 1


def test_american_call_with_dividend_exceeds_european():
    am = pricing.american_price("call", 120, 100, 365, 0.02, 0.2, q=0.08)
    eu = pricing.crr_price("call", 120, 100, 365, 0.02, 0.2, q=0.08, steps=400, american=False)
    assert am > eu


def test_us_greeks_and_iv_roundtrip():
    mk = markets.make("us", q=0.01)
    g = mk.greeks("put", 100, 105, 60, 0.04, 0.3)
    assert -1 < g.delta < 0 and g.gamma > 0 and g.vega_pct > 0 and g.theta_day < 0
    iv = mk.implied_vol("put", g.price, 100, 105, 60, 0.04)
    assert iv == pytest.approx(0.3, abs=2e-3)


def test_us_fees():
    mk = markets.make("us")
    # ۱۰ قرارداد خرید: ۰٫۶۵ + ۰٫۰۳ برای هر قرارداد
    assert mk.option_fee(2.5, 100, 10, "buy") == pytest.approx(6.8)
    # فروش: به‌علاوهٔ کارمزد SEC روی ارزش فروش (۲٬۵۰۰ دلار)
    assert mk.option_fee(2.5, 100, 10, "sell") == pytest.approx(6.8 + 2500 * 0.0000278)
    # اعمال خودکار اگر دست‌کم یک سنت در سود باشد
    assert mk.exercises("call", 100.01, 100, 100, 1)
    assert not mk.exercises("call", 100.004, 100, 100, 1)
    # فروشندهٔ کال در تخصیص سهم را می‌فروشد: کارمزد SEC روی ارزش اعمال
    assert mk.expiry_cost("call", "short", 100, 100, 1, 110) == pytest.approx(10000 * 0.0000278)
    assert mk.expiry_cost("call", "long", 100, 100, 1, 110) == 0


def test_us_margin_examples():
    m = margin.margin_us("put", spot=100, strike=95, premium=2)
    assert m.per_contract == pytest.approx(1700)       # (2 + max(20 − 5, 9.5)) × 100
    m = margin.margin_us("call", spot=100, strike=105, premium=1.5, qty=2)
    assert m.per_contract == pytest.approx(1650) and m.total == pytest.approx(3300)
    m = margin.margin_us("call", spot=100, strike=150, premium=0.1)
    assert m.per_contract == pytest.approx((0.1 + 10) * 100)   # کف ۱۰٪
    sp = margin.spread_us("call", 100, 105, 3, 1, 100, 1)
    assert sp.credit and sp.requirement == pytest.approx(500) and sp.max_loss == pytest.approx(300)
    sp = margin.spread_us("put", 100, 105, 3, 5, 100, 1)
    assert not sp.credit and sp.requirement == 0 and sp.max_loss == pytest.approx(200)


def test_crypto_fee_caps():
    cf = markets.CryptoFees()
    # ۰٫۰۳٪ × ۱۰۰٬۰۰۰ = ۳۰ دلار، کمتر از ۱۲٫۵٪ × ۳٬۰۰۰
    assert markets.crypto_trade_fee_per_contract(100_000, 3000, cf) == pytest.approx(30)
    # اختیار ارزان: سقف ۱۲٫۵٪ پرمیوم (۱۲٫۵٪ × ۱۰۰ = ۱۲٫۵)
    assert markets.crypto_trade_fee_per_contract(100_000, 100, cf) == pytest.approx(12.5)
    # تسویه: ۰٫۰۱۵٪ × ۱۰۰٬۰۰۰ = ۱۵، یا ۱۲٫۵٪ ارزش اختیار اگر کمتر باشد
    assert markets.crypto_settle_fee_per_contract(100_000, 5000, cf) == pytest.approx(15)
    assert markets.crypto_settle_fee_per_contract(100_000, 40, cf) == pytest.approx(5)
    assert markets.crypto_settle_fee_per_contract(100_000, 0, cf) == 0
    mk = markets.make("crypto", spot=100_000)
    assert mk.option_fee(3000, 1, 0.5, "buy") == pytest.approx(15)
    assert mk.expiry_cost("call", "long", 95_000, 1, 2, 100_000) == pytest.approx(30)


def test_crypto_margin():
    m = margin.margin_crypto("call", 100_000, 110_000, 1000, qty=2)
    assert m.ratio == pytest.approx(0.1)          # max(0.15 − 0.1, 0.1)
    assert m.total == pytest.approx(2 * (10_000 + 1000))
    m = margin.margin_crypto("put", 100_000, 100_000, 3000)
    assert m.per_contract == pytest.approx(18_000)


def test_crypto_strategy_fractional_and_cash_settled():
    mk = markets.make("crypto", spot=100_000)
    legs = strategy.build_preset("bull_call_spread", 100_000, 30, 0.0, 0.5, mk)
    assert all(l.size == 1 for l in legs)
    legs = [strategy.Leg(l.kind, l.side, l.strike, l.price, 0.5, 1) for l in legs]
    s = strategy.summarize(legs, 100_000, 30, 0.0, 0.5, mk)
    width = (legs[1].strike - legs[0].strike) * 0.5
    assert 0 < s.max_profit < width
    assert s.max_loss < 0


def test_presets_every_market():
    for key, spot, size in (("tse", 10000, 1000), ("us", 100, 100), ("crypto", 60000, 1)):
        mk = markets.make(key, spot=spot)
        for name in strategy.PRESETS:
            legs = strategy.build_preset(name, spot, 30, markets.DEFAULT_RATE_PCT[key] / 100, 0.4, mk)
            assert legs and all(l.size == size for l in legs)
            assert all(l.strike > 0 for l in legs if l.kind != "stock")
            strategy.summarize(legs, spot, 30, 0.04, 0.4, mk)
    # ترتیب الگوها عوض نشده (آزمون رابط به اندیس ۵ تکیه دارد)
    assert list(strategy.PRESETS)[4] == "bull_call_spread"


def test_currency_conversion():
    assert currency.convert(1_100_000, "IRR", "USD", 1_100_000) == pytest.approx(1)
    assert currency.convert(2.5, "USD", "IRR", 1_000_000) == pytest.approx(2_500_000)
    assert currency.convert(5, "USD", "USD", 0) == 5
    assert currency.convert(None, "USD", "IRR", 10) is None
    with pytest.raises(ValueError):
        currency.convert(1, "USD", "IRR", 0)


def test_i18n_key_parity_and_placeholders():
    import string
    for key, e in i18n.STRINGS.items():
        assert set(e) == set(i18n.LANGS), key
        for lng in i18n.LANGS:
            assert e[lng].strip(), (key, lng)
        names = [{f for _, f, _, _ in string.Formatter().parse(e[lng]) if f} for lng in i18n.LANGS]
        assert names[0] == names[1], key
    for name in strategy.PRESETS:
        assert "preset." + name in i18n.STRINGS
    for k in markets.KEYS:
        for prefix in ("market.", "market_short."):
            assert prefix + k in i18n.STRINGS, prefix + k
        for p in markets.PRODUCTS[k]:
            assert "prod." + p in i18n.STRINGS, p
    # رشته‌های وابسته به بازار: سه بازار قدیمی و دو گونهٔ بازارهای جهانی (سهام و شاخص)
    for k in ("tse", "us", "crypto", "stock", "index"):
        for prefix in ("field.spot_", "field.size_", "kind.underlying_", "leg.price_", "leg.stock_sub_",
                       "calc.breakeven_desc_", "matrix.desc_", "summary.delta_", "journal.symbol_",
                       "margin.desc_", "margin.coeffs_desc_"):
            assert prefix + k in i18n.STRINGS, prefix + k
    for g, _ in markets.GROUPS:
        assert "group." + g in i18n.STRINGS
    from pargar.core import currency as C
    for c in C.KNOWN:
        assert "ccy." + c in i18n.STRINGS and "ccy_unit." + c in i18n.STRINGS


def test_english_strings_have_no_persian_letters():
    import re
    letters = re.compile("[\u0621-\u064a\u067e\u0686\u0698\u06a9\u06af\u06cc\u06c0]")
    allowed = {"lang.fa"}   # نام زبان فارسی به خط خودش
    for key, e in i18n.STRINGS.items():
        if key not in allowed:
            assert not letters.search(e["en"]), key


def test_ui_has_no_untranslated_literals():
    """هیچ رشتهٔ فارسی مستقیم در کد رابط نیست و هر کلید t(...) وجود دارد."""
    import ast
    import pathlib
    import re
    letters = re.compile("[\u0621-\u064a\u067e\u0686\u0698\u06a9\u06af\u06cc\u06c0]")
    root = pathlib.Path(__file__).resolve().parent.parent / "pargar"
    files = list((root / "ui").glob("*.py")) + [root / "main.py"]
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                    docstrings.add(id(first.value))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                assert not letters.search(node.value), f"{f.name}:{node.lineno}: {node.value!r}"
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t"
                    and node.args and isinstance(node.args[0], ast.Constant)):
                assert node.args[0].value in i18n.STRINGS, f"{f.name}:{node.lineno}: {node.args[0].value}"


def test_i18n_switch():
    i18n.set_lang("en")
    try:
        assert i18n.t("page.calc") == "Calculator"
        assert i18n.t("matrix.step", pct="5%") == "Step 5%"
    finally:
        i18n.set_lang("fa")
    assert i18n.t("page.calc") == "ماشین‌حساب"


def test_journal_migration_from_v02(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE trades (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, symbol TEXT NOT NULL,
      underlying TEXT DEFAULT '', kind TEXT NOT NULL, side TEXT NOT NULL, action TEXT NOT NULL DEFAULT 'trade',
      strike REAL DEFAULT 0, expiry TEXT DEFAULT '', qty INTEGER NOT NULL, size INTEGER NOT NULL DEFAULT 1000,
      price REAL NOT NULL, fee REAL NOT NULL DEFAULT 0, market TEXT NOT NULL DEFAULT 'tse', note TEXT DEFAULT '');
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
    INSERT INTO trades (date, symbol, kind, side, qty, price, fee, market) VALUES
      ('2026-12-20', 'ضهرم1043', 'call', 'buy', 2, 1000, 2060, 'tse'),
      ('2026-12-21', 'طفولا1012', 'put', 'sell', 1, 150, 150, 'ifb');
    INSERT INTO settings VALUES ('rate_pct', '28');
    """)
    db.commit()
    db.close()
    j = Journal(path)
    rows = j.trades()
    assert [r["market"] for r in rows] == ["tse", "tse"]
    assert [r["exchange"] for r in rows] == ["tse", "ifb"]
    assert j.get_setting("rate_pct") == "28"
    assert len(j.positions("tse")) == 2 and j.positions("us") == []
    j.close()
    j = Journal(path)   # بار دوم دوباره مهاجرت نمی‌کند
    assert [r["exchange"] for r in j.trades()] == ["tse", "ifb"]
    j.close()


def test_journal_markets_and_filter(tmp_path):
    j = Journal(tmp_path / "j.db")
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "ضهرم1043", "call", "buy", qty=1, price=1000))
    j.add(Trade(d, "AAPL C200", "call", "buy", qty=2, price=3.0, size=100, market="us"))
    j.add(Trade(d, "AAPL C200", "call", "sell", qty=2, price=4.0, size=100, market="us"))
    j.add(Trade(d, "BTC-C", "call", "buy", qty=0.5, price=3000, size=1, market="crypto", spot=100_000))
    us = j.positions("us")
    assert len(us) == 1 and us[0].net_qty == 0
    buy_fee, sell_fee = 2 * 0.68, 2 * 0.68 + 800 * 0.0000278
    assert us[0].realized == pytest.approx(200 - buy_fee - sell_fee)
    (c,) = j.positions("crypto")
    assert c.net_qty == pytest.approx(0.5)
    assert j.trades("crypto")[0]["fee"] == pytest.approx(15)
    assert j.totals("tse")["trades"] == 1 and j.totals()["trades"] == 4
    with pytest.raises(ValueError):
        j.add(Trade(d, "BTC-C", "call", "buy", qty=0.05, price=3000, size=1, market="crypto"))


# --- نسخهٔ ۰٫۴: بازارهای جهانی، واحدهای پول، چندسررسیدی، ابزارها
from pargar.core import tools  # noqa: E402


def test_market_products_specs():
    assert markets.make("eurex", product="oesx").default_size == 10
    assert markets.make("eurex", product="odax").default_size == 5
    assert markets.make("lse", product="ukx").default_size == 10
    assert markets.make("asx", product="xjo").default_size == 10
    assert markets.make("jpx", product="n225").default_size == 1000
    assert markets.make("jpx", product="n225mini").default_size == 100
    assert markets.make("hkex", product="hsi").default_size == 50
    assert markets.make("nse", product="nifty").default_size == 65
    assert markets.make("nse", product="banknifty").default_size == 30
    assert markets.make("mx", product="sxo").default_size == 100
    # سبک اعمال و تسویه
    for key in ("eurex", "lse", "asx", "hkex", "mx", "us"):
        mk = markets.make(key, product="stock")
        assert mk.american and not mk.cash_settled and not mk.index
    for key, prod in (("eurex", "oesx"), ("lse", "ukx"), ("asx", "xjo"), ("jpx", "n225"), ("hkex", "hsi"),
                      ("nse", "nifty"), ("mx", "sxo")):
        mk = markets.make(key, product=prod)
        assert mk.index and mk.cash_settled and not mk.american
    assert not markets.make("jpx", product="stock").american      # آپشن سهام ژاپن اروپایی
    assert not markets.make("nse", product="stock").american
    assert not markets.make("nse", product="stock").cash_settled
    assert markets.make("lse").currency == "GBX" and markets.make("lse", product="ukx").currency == "GBP"
    assert markets.make("eurex", product="bogus").product == "stock"


def test_american_markets_use_binomial():
    for key in ("eurex", "lse", "asx", "hkex", "mx"):
        mk = markets.make(key, product="stock", q=0.0)
        am = mk.price("put", 60, 100, 365, 0.08, 0.2)
        assert am == pytest.approx(pricing.american_price("put", 60, 100, 365, 0.08, 0.2), rel=1e-12)
        assert am > pricing.bs_price("put", 60, 100, 365, 0.08, 0.2) + 1
    mk = markets.make("eurex", product="oesx", q=0.03)
    assert mk.price("call", 5000, 5000, 90, 0.02, 0.18) == pytest.approx(
        pricing.bs_price("call", 5000, 5000, 90, 0.02, 0.18, 0.03))


def test_bsm_dividend_parity_and_greeks():
    s, k, d, r, v, q = 5000, 5100, 120, 0.02, 0.2, 0.03
    c = pricing.bs_price("call", s, k, d, r, v, q)
    p = pricing.bs_price("put", s, k, d, r, v, q)
    t = d / 365
    assert c - p == pytest.approx(s * math.exp(-q * t) - k * math.exp(-r * t), rel=1e-9)
    g = pricing.greeks("call", s, k, d, r, v, q)
    h = 0.5
    fd = (pricing.bs_price("call", s + h, k, d, r, v, q) - pricing.bs_price("call", s - h, k, d, r, v, q)) / (2 * h)
    assert g.delta == pytest.approx(fd, rel=1e-5)
    assert pricing.implied_vol("call", c, s, k, d, r, q) == pytest.approx(v, abs=1e-4)


def test_eurex_fees():
    mk = markets.make("eurex", product="oesx")
    # ۱۰ قرارداد: کمیسیون ۱٫۵ + کارمزد بورس ۰٫۳۶ یورو برای هر قرارداد
    assert mk.option_fee(100, 10, 10, "buy") == pytest.approx(18.6)
    assert markets.make("eurex", product="odax").option_fee(100, 5, 2, "sell") == pytest.approx(2 * 2.1)
    assert markets.make("eurex").option_fee(3, 100, 1, "buy") == pytest.approx(1.67)
    # شاخص نقدی: هزینهٔ تسویه صفر، اعمال فقط در سود
    assert mk.expiry_cost("call", "long", 5000, 10, 1, 5100) == 0
    assert mk.exercises("call", 5000.5, 5000, 10, 1) and not mk.exercises("put", 5000.5, 5000, 10, 1)


def test_lse_pence_and_stamp_duty():
    mk = markets.make("lse")
    assert mk.fee_scale == 100
    # ۲ قرارداد × ۱۰۰۰ سهم، پرمیوم ۲۰ پنس: کارمزدها به پنس (۱٫۷ + ۰٫۱ پوند هر قرارداد)
    assert mk.option_fee(20, 1000, 2, "buy") == pytest.approx(2 * 180)
    # خریدار سهم در تحویل ۰٫۵٪ ارزش اعمال تمبر می‌دهد (کال خریده، پوت فروخته)
    v = 500 * 1000 * 1
    assert mk.expiry_cost("call", "long", 500, 1000, 1, 520) == pytest.approx(0.005 * v)
    assert mk.expiry_cost("put", "short", 500, 1000, 1, 480) == pytest.approx(0.005 * v)
    assert mk.expiry_cost("call", "short", 500, 1000, 1, 520) == 0
    # پرمیوم به پنس، نمایش به پوند
    assert currency.convert(36000, "GBX", "GBP") == pytest.approx(360)
    ukx = markets.make("lse", product="ukx")
    assert ukx.option_fee(180, 10, 1, "buy") == pytest.approx(2.2)


def test_hkex_fees_and_levies():
    mk = markets.make("hkex", product="hsi")
    assert mk.option_fee(500, 50, 1, "buy") == pytest.approx(0.0025 * 25000 + 10.54)
    st = markets.make("hkex")
    v = 100 * 500 * 2
    # دارنده: کارمزد اعمال ۲ دلار هر قرارداد + کمیسیون و تمبر و عوارض روی ارزش تحویل
    assert st.expiry_cost("call", "long", 100, 500, 2, 110) == pytest.approx(4 + v * (0.0025 + 0.001085))
    assert st.expiry_cost("call", "short", 100, 500, 2, 110) == pytest.approx(v * (0.0025 + 0.001085))


def test_nse_charges():
    mk = markets.make("nse", product="nifty")
    prem = 250 * 65 * 2   # ۳۲٬۵۰۰ روپیه
    base = 20 + prem * (0.0003553 + 0.000001)
    buy = base * 1.18 + prem * 0.00003
    sell = base * 1.18 + prem * 0.0015
    assert mk.option_fee(250, 65, 2, "buy") == pytest.approx(buy)
    assert mk.option_fee(250, 65, 2, "sell") == pytest.approx(sell)
    # STT اعمال: ۰٫۱۵٪ ارزش ذاتی، فقط دارنده
    assert mk.expiry_cost("call", "long", 25000, 65, 1, 25200) == pytest.approx(0.0015 * 200 * 65)
    assert mk.expiry_cost("call", "short", 25000, 65, 1, 25200) == 0
    # آپشن سهام هند: تحویل فیزیکی، STT تحویل هر دو طرف
    st = markets.make("nse", product="stock")
    v = 1500 * 500
    assert st.expiry_cost("call", "long", 1500, 500, 1, 1600) == pytest.approx(v * 0.00115)
    assert st.expiry_cost("call", "short", 1500, 500, 1, 1600) == pytest.approx(v * 0.001)


def test_generic_fees_round_trip_and_editable():
    g = markets.GenericFees.from_dict({"commission": 2, "exch_fee": {"oesx": 0.5}}, markets.gen_default("eurex"))
    assert g.commission == 2 and g.exch_fee["oesx"] == 0.5 and g.exch_fee["odax"] == 0.6
    g2 = markets.GenericFees.from_dict(g.to_dict(), markets.gen_default("eurex"))
    assert g2 == g
    mk = markets.make("eurex", product="oesx", gen=g)
    assert mk.option_fee(100, 10, 1, "buy") == pytest.approx(2.5)
    assert markets.gen_default("eurex").commission == 1.5     # پیش‌فرض دست نخورده


def test_generic_margin_and_covered():
    m = margin.margin_us("put", spot=5000, strike=4800, premium=40, mult=10, a=0.15, b=0.10)
    assert m.per_contract == pytest.approx((40 + max(0.15 * 5000 - 200, 0.10 * 4800)) * 10)
    c = margin.covered("call", 100, 110, 2, 100, 3)
    assert c.requirement == 0 and c.collateral == pytest.approx(30000) and c.premium == pytest.approx(600)
    p = margin.covered("put", 100, 95, 2, 100, 1)
    assert p.collateral == pytest.approx(9500) and p.requirement == pytest.approx(9300)


def test_presets_new_markets():
    for key in markets.GENERIC:
        for prod, spec in markets.PRODUCTS[key].items():
            mk = markets.make(key, product=prod, spot=float(spec.spot))
            for name in strategy.PRESETS:
                legs = strategy.build_preset(name, float(spec.spot), 30, 0.03, 0.2, mk)
                assert all(l.size == spec.size for l in legs)
                strategy.summarize(legs, float(spec.spot), 30, 0.03, 0.2, mk)


def test_currency_via_usd():
    rates = {"EUR": 1.10, "JPY": 0.0068, "INR": 0.0115}
    assert currency.convert(100, "EUR", "USD", rates=rates) == pytest.approx(110)
    assert currency.convert(110, "USD", "EUR", rates=rates) == pytest.approx(100)
    assert currency.convert(100, "EUR", "JPY", rates=rates) == pytest.approx(110 / 0.0068)
    assert currency.convert(1, "EUR", "IRR", usd_irr=1_000_000, rates=rates) == pytest.approx(1_100_000)
    assert currency.convert(1000, "INR", "EUR", rates=rates) == pytest.approx(11.5 / 1.10)
    assert currency.convert(250, "GBX", "USD", rates={"GBP": 1.3}) == pytest.approx(3.25)
    assert currency.decimals("JPY") == 0 and currency.decimals("IRR") == 0 and currency.decimals("EUR") == 2
    for c in currency.CURRENCIES:
        assert c in currency.SYMBOLS
    with pytest.raises(ValueError):
        currency.convert(1, "EUR", "USD", rates={"EUR": 0})
    with pytest.raises(ValueError):
        currency.convert(1, "XXX", "USD")


def test_calendar_spread_per_leg_expiry():
    mk = markets.make("us")
    legs = strategy.build_preset("call_calendar", 100, 30, 0.04, 0.25, mk)
    assert legs[0].days is None and legs[1].days == 60
    assert strategy.first_expiry(legs, 30) == 30 and strategy.multi_expiry(legs, 30)
    # در سررسید نزدیک، پایهٔ دور با مدل ارزش‌گذاری می‌شود
    s_ = 100.0
    near = strategy.leg_pnl_expiry(legs[0], s_, mk)
    far_val = mk.price("call", s_, legs[1].strike, 30, 0.04, 0.25)
    far = (far_val - legs[1].price) * legs[1].units - strategy.open_fee(legs[1], mk)
    assert strategy.pnl_first_expiry(legs, s_, 30, 0.04, 0.25, mk) == pytest.approx(near + far, rel=1e-9)
    s = strategy.summarize(legs, 100, 30, 0.04, 0.25, mk)
    # کلندر: زیان محدود به پرداختی خالص، سود بیشینه نزدیک قیمت اعمال
    assert s.max_profit is not None and s.max_profit > 0 and s.max_loss < 0
    assert len(s.breakevens) == 2 and s.breakevens[0] < 100 < s.breakevens[1]
    m = strategy.pnl_matrix(legs, 100, 30, 0.04, 0.25, mk)
    assert m.days_left[0] == 30 and m.days_left[-1] == 0
    # نوسان جدا برای هر پایه
    legs[1].vol = 0.35
    assert strategy.pnl_first_expiry(legs, 100, 30, 0.04, 0.25, mk) > near + far


def test_what_if_elapsed_and_vol_shift():
    mk = markets.make("eurex", product="oesx")
    legs = [strategy.Leg("call", "long", 5800, 110, 1, 10)]
    v0 = strategy.value_at(legs, 5800, 0, 30, 0.02, 0.16, mk)
    v10 = strategy.value_at(legs, 5800, 10, 30, 0.02, 0.16, mk)
    vup = strategy.value_at(legs, 5800, 0, 30, 0.02, 0.16, mk, vol_shift=0.05)
    assert v10 < v0 < vup
    # پس از ۳۰ روز همان سود و زیان سررسید است
    assert strategy.value_at(legs, 5900, 30, 30, 0.02, 0.16, mk) == pytest.approx(
        strategy.leg_pnl_expiry(legs[0], 5900, mk))
    c = strategy.curve(legs, 5000, 6500, n=11, today=True, days=30, r=0.02, vol=0.16, market=mk,
                       elapsed=10, vol_shift=0.05)
    assert c[5][1] == pytest.approx(strategy.value_at(legs, 5750, 10, 30, 0.02, 0.16, mk, vol_shift=0.05))


def test_position_greeks_table():
    mk = markets.make("us")
    legs = strategy.build_preset("bull_call_spread", 100, 30, 0.04, 0.25, mk)
    rows = strategy.greeks_table(legs, 100, 30, 0.04, 0.25, mk)
    assert len(rows) == 5 and rows[0].price > rows[-1].price
    assert all(r.delta > 0 for r in rows)
    mid = rows[2]
    s = strategy.summarize(legs, 100, 30, 0.04, 0.25, mk)
    assert mid.delta == pytest.approx(s.delta, rel=0.05)


def test_saved_strategies(tmp_path):
    j = Journal(tmp_path / "j.db")
    data = {"legs": [{"kind": "call", "side": "long", "strike": 100, "price": 2.5, "qty": 1, "size": 100,
                      "days": 60, "vol": None}], "spot": 100, "days": 30}
    sid = j.save_strategy("کلندر من", "us", "stock", data)
    assert j.load_strategy(sid) == data
    j.save_strategy("کلندر من", "us", "stock", {**data, "spot": 101})   # جایگزینی با همان نام
    rows = j.strategies("us")
    assert len(rows) == 1 and j.load_strategy(rows[0]["id"])["spot"] == 101
    j.save_strategy("index", "eurex", "oesx", data)
    assert len(j.strategies("eurex", "oesx")) == 1 and j.strategies("eurex", "stock") == []
    j.delete_strategy(rows[0]["id"])
    assert j.strategies("us") == []
    with pytest.raises(ValueError):
        j.save_strategy("  ", "us", "stock", data)


def test_csv_round_trip(tmp_path):
    j = Journal(tmp_path / "a.db")
    d = dt.date(2026, 12, 20)
    j.add(Trade(d, "ضهرم1043", "call", "buy", qty=5, price=26000, strike=120000, expiry=dt.date(2027, 1, 20),
                note="یادداشت، با ویرگول"))
    j.add(Trade(d, "OESX C5800", "call", "sell", qty=2, price=110.5, size=10, strike=5800, market="eurex",
                product="oesx"))
    j.add(Trade(d, "BTC-C", "put", "buy", qty=0.5, price=3000, size=1, market="crypto", spot=100_000, fee=1.25))
    path = tmp_path / "t.csv"
    j.export_csv(path)
    k = Journal(tmp_path / "b.db")
    added, bad = k.import_csv(path)
    assert added == 3 and bad == []
    cols = [c for c in Journal.CSV_FIELDS]
    a = [[r[c] for c in cols] for r in j.trades()]
    b = [[r[c] for c in cols] for r in k.trades()]
    assert a == b
    # ردیف نامعتبر رد می‌شود، بقیه وارد می‌شوند
    path.write_text("date,symbol,kind,side,qty,price,market\n2026-12-01,X,call,buy,1,5,us\n"
                    "bad,Y,call,buy,1,5,us\n2026-12-02,Z,swap,buy,1,5,us\n", encoding="utf-8")
    added, bad = k.import_csv(path)
    assert added == 1 and bad == [3, 4]
    with pytest.raises(ValueError):
        path.write_text("a,b\n1,2\n", encoding="utf-8")
        k.import_csv(path)


def test_journal_migration_v1_adds_product(tmp_path):
    import sqlite3
    path = tmp_path / "v1.db"
    j = Journal(path)
    j.add(Trade(dt.date(2026, 12, 1), "X", "call", "buy", qty=1, price=10, size=100, market="us"))
    j.db.execute("PRAGMA user_version = 1")
    j.db.commit()
    j.close()
    db = sqlite3.connect(path)
    db.executescript("""CREATE TABLE t2 AS SELECT id, date, symbol, underlying, kind, side, action, strike, expiry,
        qty, size, price, fee, market, note, exchange, spot FROM trades; DROP TABLE trades;
        ALTER TABLE t2 RENAME TO trades; DROP TABLE strategies; DROP TABLE iv_log;""")
    db.commit()
    db.close()
    j = Journal(path)
    assert j.trades()[0]["product"] == "" and j.strategies("us") == []
    assert j.db.execute("PRAGMA user_version").fetchone()[0] == 2
    j.add(Trade(dt.date(2026, 12, 2), "Y", "call", "buy", qty=1, price=100, size=65, market="nse", product="nifty"))
    assert j.trades("nse")[0]["fee"] > 20


def test_iv_rank_percentile_and_log(tmp_path):
    assert tools.iv_rank(30, 20, 40) == pytest.approx(50)
    assert tools.iv_rank(50, 20, 40) == 100 and tools.iv_rank(10, 20, 40) == 0
    assert tools.iv_rank(30, 40, 40) is None
    assert tools.iv_percentile(30, [10, 20, 30, 40]) == pytest.approx(50)
    assert tools.premium_hint(80) == "rich" and tools.premium_hint(10) == "cheap"
    assert tools.premium_hint(40) == "normal" and tools.premium_hint(None) is None
    j = Journal(tmp_path / "iv.db")
    today = dt.date.today()
    for i, v in enumerate([20, 25, 30, 35]):
        j.log_iv("SAP", today - dt.timedelta(days=i), v)
    j.log_iv("SAP", today, 22)     # همان روز جایگزین می‌شود
    j.log_iv("SAP", today - dt.timedelta(days=400), 99)   # بیرون از ۵۲ هفته
    hist = [r["iv"] for r in j.iv_history("SAP")]
    assert sorted(hist) == [22, 25, 30, 35] and j.iv_symbols() == ["SAP"]
    with pytest.raises(ValueError):
        j.log_iv("SAP", today, 0)


def test_hist_vol_parsing():
    txt = "۱۰۰٫۵\n101,  99.5؛ 102\t1,250.5 abc"
    assert tools.parse_prices(txt) == [100.5, 101, 99.5, 102, 1250.5]
    assert tools.parse_prices("۱۲٬۳۴۵ ۱۲٬۴۰۰") == [12345, 12400]
    prices = [100 * math.exp(0.01 * (i % 2 * 2 - 1) * (i > 0)) for i in range(11)]
    hv = tools.hist_vol(prices, 252)
    rets = [math.log(b / a) for a, b in zip(prices, prices[1:])]
    m = sum(rets) / len(rets)
    sd = math.sqrt(sum((x - m) ** 2 for x in rets) / (len(rets) - 1))
    assert hv == pytest.approx(sd * math.sqrt(252))
    assert tools.hist_vol(prices, 365) == pytest.approx(sd * math.sqrt(365))
    assert tools.hist_vol([100, 101]) is None


def test_position_sizing():
    s = tools.position_size(100_000, 2, -450)
    assert s.budget == 2000 and s.sets == 4 and s.used == pytest.approx(1800)
    assert s.used_pct == pytest.approx(1.8)
    assert tools.position_size(100_000, 2, None) is None
    assert tools.position_size(1000, 1, -50).sets == 0


def test_probabilities():
    pb = tools.prob_beyond(100, 110, 30, 0.3)
    assert 0 < pb < 0.5 and tools.prob_touch(100, 110, 30, 0.3) == pytest.approx(2 * pb)
    assert tools.prob_beyond(100, 90, 30, 0.3) < 0.5
    assert tools.prob_touch(100, 100.01, 30, 0.3) > 0.9
    between = tools.prob_between(100, 90, 110, 30, 0.3)
    assert between == pytest.approx(1 - tools.prob_beyond(100, 110, 30, 0.3) - tools.prob_beyond(100, 90, 30, 0.3))
    assert tools.prob_between(100, 110, 90, 30, 0.3) == pytest.approx(between)


def test_put_call_parity_tool():
    s, k, d, r, q = 100, 95, 60, 0.04, 0.01
    c = pricing.bs_price("call", s, k, d, r, 0.3, q)
    p = pricing.bs_price("put", s, k, d, r, 0.3, q)
    res = tools.parity(c, p, s, k, d, r, q)
    assert res.gap == pytest.approx(0, abs=1e-9)
    assert res.synth_call == pytest.approx(c) and res.synth_put == pytest.approx(p)
    res = tools.parity(c + 0.5, p, s, k, d, r, q)
    assert res.gap == pytest.approx(0.5)


def test_early_exercise_check():
    # کال عمیقاً در سود با سود نقدی بزرگ پیش از سررسید: اعمال به‌صرفه است
    e = tools.early_exercise_call(150, 100, 30, 5, 3.0, 0.03, 0.2)
    assert e.exercise and e.exercise_value == 50
    # کال نزدیک پول با سود کوچک: نگه داشتن بهتر است
    e = tools.early_exercise_call(100, 100, 60, 10, 0.2, 0.03, 0.3)
    assert not e.exercise and e.time_value_left > e.dividend


def test_roll_calculator():
    # کال فروخته: پرمیوم اول ۲، بستن به ۳، باز کردن کال بالاتر به ۲٫۵
    r = tools.roll("call", "short", 1, 100, close_price=3.0, new_strike=110, new_price=2.5, original=2.0, fees=1.36)
    assert r.close_cash == pytest.approx(-300) and r.open_cash == pytest.approx(250)
    assert r.net == pytest.approx(-51.36)
    assert r.total_premium == pytest.approx((200 - 300 + 250 - 1.36) / 100)
    assert r.breakeven == pytest.approx(110 + r.total_premium)
    p = tools.roll("put", "long", 2, 100, close_price=1.0, new_strike=90, new_price=1.5, original=2.0)
    assert p.net == pytest.approx(200 - 300)
    assert p.breakeven == pytest.approx(90 - (2.0 - 1.0 + 1.5))


# ===================== نسخهٔ ۰٫۴٫۱: نرخ مستقیم جفت ارز و درجه‌بندی محور =====================
def test_direct_pair_overrides_via_usd():
    rates = dict(currency.DEFAULT_RATES)
    via = currency.convert(1, "EUR", "IRR", 1_000_000, rates)
    assert via == pytest.approx(1.10 * 1_000_000)
    assert currency.pair_rate("EUR", "IRR", 1_000_000, rates)[1] == "via_usd"
    pairs = {"EUR/IRR": 1_250_000}
    assert currency.convert(2, "EUR", "IRR", 1_000_000, rates, pairs) == pytest.approx(2_500_000)
    assert currency.pair_rate("EUR", "IRR", 1_000_000, rates, pairs) == (pytest.approx(1_250_000), "direct")
    # جفت‌های دیگر همچنان از راه دلار
    assert currency.convert(1, "GBP", "IRR", 1_000_000, rates, pairs) == pytest.approx(1.30 * 1_000_000)


def test_direct_pair_inverse_direction():
    pairs = {"EUR/IRR": 1_250_000}
    assert currency.convert(2_500_000, "IRR", "EUR", 1_000_000, None, pairs) == pytest.approx(2)
    assert currency.pair_rate("IRR", "EUR", 1_000_000, None, pairs)[0] == pytest.approx(1 / 1_250_000)
    # جهت ذخیره مهم نیست
    assert currency.convert(1, "EUR", "IRR", 1, None, {"IRR/EUR": 1 / 1_250_000}) == pytest.approx(1_250_000)
    # پنس از راه پوند
    assert currency.convert(100, "GBX", "IRR", 1_000_000, None, {"GBP/IRR": 1_500_000}) == pytest.approx(1_500_000)


def test_set_pair_and_canonical():
    assert currency.canonical_pair("IRR", "EUR") == ("EUR", "IRR")
    assert currency.canonical_pair("JPY", "USD") == ("USD", "JPY")
    assert currency.canonical_pair("GBX", "IRR") == ("GBP", "IRR")
    usd_irr, rates, pairs = currency.set_pair("EUR", "IRR", 1_300_000, 1e6, currency.DEFAULT_RATES, {})
    assert pairs == {"EUR/IRR": 1_300_000} and usd_irr == 1e6
    _, _, pairs = currency.set_pair("EUR", "IRR", None, 1e6, rates, pairs)
    assert pairs == {}
    # جفت دلاری نرخ دلاری همان واحد را عوض می‌کند
    _, rates, pairs = currency.set_pair("USD", "JPY", 150, 1e6, currency.DEFAULT_RATES, {})
    assert rates["JPY"] == pytest.approx(1 / 150) and pairs == {}
    usd_irr, _, _ = currency.set_pair("USD", "IRR", 1_050_000, 1e6, currency.DEFAULT_RATES, {})
    assert usd_irr == 1_050_000
    assert currency.clean_pairs({"EUR/IRR": "2", "USD/IRR": 3, "bad": 1, "EUR/JPY": -1}) == {"EUR/IRR": 2.0}


def test_pair_rates_persist(tmp_path):
    pytest.importorskip("gi")
    try:
        from pargar.main import AppState
    except (ImportError, ValueError) as e:  # بدون GTK
        pytest.skip(str(e))
    path = tmp_path / "j.db"
    st = AppState(path)
    s = st.rate_status("EUR", "IRR")
    assert s["how"] == "via_usd" and s["placeholder"] and (s["base"], s["quote"]) == ("EUR", "IRR")
    st.set_pair("EUR", "IRR", 1_234_567)
    st.set_pair("USD", "JPY", 151)
    st.journal.close()
    st2 = AppState(path)
    assert st2.pairs == {"EUR/IRR": 1_234_567}
    s = st2.rate_status("IRR", "EUR")
    assert s["how"] == "direct" and not s["placeholder"] and s["rate"] == pytest.approx(1_234_567)
    assert currency.convert(1, "USD", "JPY", st2.usd_irr, st2.rates, st2.pairs) == pytest.approx(151)
    assert not st2.leg_is_placeholder("JPY") and st2.leg_is_placeholder("GBP")
    st2.set_pair("EUR", "IRR", None)
    assert st2.rate_status("EUR", "IRR")["how"] == "via_usd"
    st2.journal.close()


def test_nice_ticks_include_zero():
    from pargar.core.axis import nice_ticks
    lo, hi, ticks = nice_ticks(-1742, 29000)
    assert 0.0 in ticks and lo <= -1742 and hi >= 29000
    assert all(abs(v / (ticks[1] - ticks[0]) - round(v / (ticks[1] - ticks[0]))) < 1e-9 for v in ticks)
    assert ticks == [-10000, 0.0, 10000, 20000, 30000]
    lo, hi, ticks = nice_ticks(-0.3, 1.7)
    assert 0.0 in ticks and ticks[1] - ticks[0] == pytest.approx(0.5)


def test_inner_ticks_round_and_inside():
    from pargar.core.axis import inner_ticks
    assert inner_ticks(65, 135, 4) == [80, 100, 120]
    assert inner_ticks(7500, 12500, 4) == [8000, 10000, 12000]
    ts = inner_ticks(0.37, 3.9, 6)
    assert all(0.37 <= v <= 3.9 for v in ts) and len(ts) >= 3


def test_american_bbsr_accuracy_against_fine_tree():
    """قیمت آمریکایی سریع (BBSR) باید به درخت ۲۰۰۰ مرحله‌ای نزدیک باشد."""
    for kind, s, k, d, r, v, q in [("put", 90, 100, 45, 0.05, 0.3, 0.0), ("put", 100, 100, 365, 0.08, 0.2, 0.0),
                                   ("call", 120, 100, 180, 0.02, 0.25, 0.06), ("put", 60, 100, 10, 0.3, 0.6, 0.0)]:
        ref = 0.5 * (pricing.crr_price(kind, s, k, d, r, v, q, 2000) + pricing.crr_price(kind, s, k, d, r, v, q, 2001))
        assert pricing.american_price(kind, s, k, d, r, v, q) == pytest.approx(ref, abs=0.01)
        assert pricing.american_price(kind, s, k, d, r, v, q) >= pricing.intrinsic(kind, s, k)
