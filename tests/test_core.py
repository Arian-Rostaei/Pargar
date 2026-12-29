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
        for prefix in ("market.", "market_short.", "model.", "field.spot_", "field.size_", "kind.underlying_",
                       "leg.price_", "leg.stock_sub_", "calc.breakeven_desc_", "matrix.desc_", "summary.delta_",
                       "journal.symbol_", "margin.desc_", "margin.coeffs_desc_"):
            assert prefix + k in i18n.STRINGS, prefix + k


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
