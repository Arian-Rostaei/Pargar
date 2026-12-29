"""قواعد هر بازار: بورس تهران، آپشن سهام آمریکا و آپشن رمزارز.

همه چیز آفلاین است و کاربر قیمت‌ها را خودش وارد می‌کند.

- tse:    اروپایی، تسویهٔ فیزیکی، اندازهٔ پیش‌فرض ۱۰۰۰، بلک‌شولز، ریال
- us:     آمریکایی (درخت دوجمله‌ای CRR با بازده سود نقدی q)، ضریب ۱۰۰،
          تسویهٔ فیزیکی، اعمال خودکار اگر دست‌کم ۰٫۰۱ دلار در سود باشد، دلار
- crypto: اروپایی (بلک‌شولز)، تسویهٔ نقدی، هر قرارداد یک کوین (تعداد کسری، حداقل ۰٫۱)، دلار
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields, replace

from . import fees as F
from . import pricing as P

KEYS = ("tse", "us", "crypto")
CURRENCY = {"tse": "IRR", "us": "USD", "crypto": "USD"}
DEFAULT_SIZE = {"tse": 1000, "us": 100, "crypto": 1}
DEFAULT_RATE_PCT = {"tse": 30.0, "us": 4.0, "crypto": 0.0}

STOCK_BUY_RATE = 0.003712   # کارمزد خرید سهم در بورس تهران
STOCK_SELL_RATE = 0.0088    # کارمزد و مالیات فروش سهم


def _from_dict(cls, d):
    base = cls()
    if not d:
        return base
    names = {f.name for f in fields(cls)}
    return replace(base, **{k: float(v) for k, v in d.items() if k in names})


@dataclass
class USFees:
    commission: float = 0.65          # دلار برای هر قرارداد
    regulatory: float = 0.03          # کارمزدهای نظارتی و دیگر، هر قرارداد
    exercise: float = 0.0             # کارمزد اعمال یا تخصیص، هر قرارداد
    sec_rate: float = 0.0000278       # کارمزد SEC روی ارزش فروش
    stock_commission: float = 0.0     # کارمزد هر معاملهٔ سهم
    itm_threshold: float = 0.01       # اعمال خودکار در سررسید

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return _from_dict(cls, d)


@dataclass
class CryptoFees:
    trade_rate: float = 0.0003        # ۰٫۰۳٪ قیمت پایه برای هر قرارداد
    trade_cap: float = 0.125          # سقف: ۱۲٫۵٪ پرمیوم
    settle_rate: float = 0.00015      # ۰٫۰۱۵٪ قیمت پایه در تسویه
    settle_cap: float = 0.125         # سقف: ۱۲٫۵٪ ارزش اختیار در تسویه
    spot_rate: float = 0.0            # کارمزد خرید و فروش کوین (پایهٔ نقدی)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return _from_dict(cls, d)


def crypto_trade_fee_per_contract(underlying: float, premium: float, cf: CryptoFees = CryptoFees()) -> float:
    """min(0.03%·underlying, 12.5%·premium) برای یک قرارداد یک‌کوینی."""
    return min(cf.trade_rate * underlying, cf.trade_cap * premium)


def crypto_settle_fee_per_contract(underlying: float, value: float, cf: CryptoFees = CryptoFees()) -> float:
    """min(0.015%·underlying, 12.5%·option value) برای قرارداد در سود در سررسید."""
    if value <= 0:
        return 0.0
    return min(cf.settle_rate * underlying, cf.settle_cap * value)


@dataclass
class Market:
    key: str = "tse"
    exchange: str = "tse"             # برای بورس تهران: tse یا ifb
    fund: bool = False                # دارایی پایه صندوق است (بورس تهران)
    fs: F.FeeSettings = field(default_factory=F.FeeSettings)
    us: USFees = field(default_factory=USFees)
    crypto: CryptoFees = field(default_factory=CryptoFees)
    q: float = 0.0                    # بازده سود نقدی پیوسته (آمریکا)
    spot: float = 0.0                 # قیمت پایه هنگام معامله (مبنای کارمزد رمزارز)
    steps: int = 200                  # مراحل درخت دوجمله‌ای

    def with_(self, **kw) -> "Market":
        return replace(self, **kw)

    # --- ویژگی‌ها
    @property
    def currency(self) -> str:
        return CURRENCY[self.key]

    @property
    def default_size(self) -> int:
        return DEFAULT_SIZE[self.key]

    @property
    def american(self) -> bool:
        return self.key == "us"

    @property
    def cash_settled(self) -> bool:
        return self.key == "crypto"

    @property
    def min_qty(self) -> float:
        return 0.1 if self.key == "crypto" else 1

    @property
    def fractional(self) -> bool:
        return self.key == "crypto"

    # --- قیمت‌گذاری
    def price(self, kind, s, k, days, r, vol, steps: int | None = None) -> float:
        if self.key == "us":
            return P.american_price(kind, s, k, days, r, vol, self.q, steps or self.steps)
        return P.bs_price(kind, s, k, days, r, vol)

    def greeks(self, kind, s, k, days, r, vol) -> P.Greeks:
        if self.key == "us":
            n = self.steps
            return P.fd_greeks(kind, s, k, days, r, vol,
                               lambda s_, d_, r_, v_: P.american_price(kind, s_, k, d_, r_, v_, self.q, n))
        return P.greeks(kind, s, k, days, r, vol)

    def implied_vol(self, kind, market, s, k, days, r) -> float | None:
        if self.key == "us":
            n = min(self.steps, 100)
            return P.implied_vol_bisect(kind, market, s, k, days, r,
                                        lambda v: P.american_price(kind, s, k, days, r, v, self.q, n))
        return P.implied_vol(kind, market, s, k, days, r)

    # --- کارمزد
    def option_fee(self, price: float, size: float, qty: float, side: str,
                   underlying: float | None = None) -> float:
        """کارمزد خرید (buy) یا فروش (sell) اختیار، برای کل معامله."""
        if self.key == "tse":
            return F.trade_fee(price * size * qty, self.exchange, side, self.fs)
        if self.key == "us":
            fee = qty * (self.us.commission + self.us.regulatory)
            if side == "sell":
                fee += self.us.sec_rate * price * size * qty
            return fee
        u = underlying if underlying else self.spot
        return crypto_trade_fee_per_contract(u, price, self.crypto) * size * qty

    def stock_fee(self, price: float, units: float, side: str) -> float:
        value = price * units
        if self.key == "tse":
            return value * (STOCK_BUY_RATE if side == "buy" else STOCK_SELL_RATE)
        if self.key == "us":
            fee = self.us.stock_commission
            if side == "sell":
                fee += self.us.sec_rate * value
            return fee
        return value * self.crypto.spot_rate

    def exercises(self, kind: str, s: float, strike: float, size: float, qty: float) -> bool:
        """آیا در قیمت s در سررسید، دارنده اعمال می‌کند (یا تسویه می‌شود)؟"""
        intr = P.intrinsic(kind, s, strike)
        if self.key == "tse":
            cost = F.exercise_costs(kind, "long", strike, size, qty, True, self.fund, self.fs)
            return intr * size * qty > cost
        if self.key == "us":
            return intr >= self.us.itm_threshold - 1e-12
        return intr > 0

    def expiry_cost(self, kind: str, side: str, strike: float, size: float, qty: float,
                    s: float) -> float:
        """هزینهٔ اعمال یا تسویه برای یک طرف ('long' یا 'short') وقتی اعمال انجام شود."""
        if self.key == "tse":
            return F.exercise_costs(kind, side, strike, size, qty, True, self.fund, self.fs)
        if self.key == "us":
            cost = qty * self.us.exercise
            sells_stock = (kind == "call" and side == "short") or (kind == "put" and side == "long")
            if sells_stock:
                cost += self.us.sec_rate * strike * size * qty
            return cost
        value = P.intrinsic(kind, s, strike)
        return crypto_settle_fee_per_contract(s, value, self.crypto) * size * qty


def make(key: str = "tse", **kw) -> Market:
    if key not in KEYS:
        key = "tse"
    return Market(key=key, **kw)
