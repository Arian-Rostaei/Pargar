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
