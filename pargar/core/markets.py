"""قواعد هر بازار: بورس تهران، آمریکا، رمزارز و هفت بازار جهانی.

همه چیز آفلاین است و کاربر قیمت‌ها و نرخ‌ها را خودش وارد می‌کند.

- tse:    اروپایی، تسویهٔ فیزیکی، اندازهٔ پیش‌فرض ۱۰۰۰، بلک‌شولز، ریال
- us:     آمریکایی (درخت دوجمله‌ای CRR با بازده سود نقدی q)، ضریب ۱۰۰،
          تسویهٔ فیزیکی، اعمال خودکار اگر دست‌کم ۰٫۰۱ دلار در سود باشد، دلار
- crypto: اروپایی (بلک‌شولز)، تسویهٔ نقدی، هر قرارداد یک کوین (تعداد کسری، حداقل ۰٫۱)، دلار
- بازارهای جهانی (eurex, lse, asx, jpx, hkex, nse, mx): هر بازار یک یا چند «محصول»
  دارد (آپشن سهام یا آپشن شاخص) با ضریب، سبک اعمال و نوع تسویهٔ خودش.
  مشخصات از صفحه‌های رسمی بورس‌ها (دی ۱۴۰۵ / دسامبر ۲۰۲۶)؛ کارمزدها به کارگزار
  بستگی دارند و همه در برنامه قابل تغییرند.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields, replace

from . import fees as F
from . import pricing as P

KEYS = ("tse", "us", "crypto", "eurex", "lse", "asx", "jpx", "hkex", "nse", "mx")
GENERIC = ("eurex", "lse", "asx", "jpx", "hkex", "nse", "mx")
# گروه‌بندی برای فهرست بازارها
GROUPS = (("iran", ("tse",)), ("americas", ("us", "mx")), ("europe", ("eurex", "lse")),
          ("asia", ("jpx", "hkex", "nse", "asx")), ("crypto", ("crypto",)))
# نرخ بهرهٔ پیش‌فرض هر بازار (٪)؛ فقط نقطهٔ شروع، کاربر عوض می‌کند
DEFAULT_RATE_PCT = {"tse": 30.0, "us": 4.0, "crypto": 0.0, "eurex": 2.0, "lse": 4.0, "asx": 3.6,
                    "jpx": 0.75, "hkex": 3.0, "nse": 6.0, "mx": 2.5}


@dataclass(frozen=True)
class Product:
    """یک نوع قرارداد در یک بازار."""
    key: str
    index: bool          # آپشن شاخص (تسویهٔ نقدی، پایهٔ سهمی ندارد)
    size: float          # اندازه یا ضریب پیش‌فرض قرارداد
    american: bool       # آمریکایی (درخت دوجمله‌ای) یا اروپایی (بلک‌شولز)
    cash: bool           # تسویهٔ نقدی
    ccy: str             # واحد قیمت قرارداد (GBX یعنی پنس)
    spot: str            # قیمت نمونهٔ پایه برای پر کردن فرم
    strike: str
    price: str
    vol: str = "25"


# منبع‌ها (همه دسامبر ۲۰۲۶):
#  Eurex: eurex.com مشخصات قراردادها — سهام ۱۰۰ سهم، آمریکایی، تحویل فیزیکی؛
#         OESX ده یورو و ODAX پنج یورو برای هر واحد شاخص، اروپایی، نقدی.
#  ICE Futures Europe: آپشن سهام انگلیس ۱۰۰۰ سهم، قیمت به پنس، اعمال در هر روز کاری؛
#         FTSE 100 (ESX) ده پوند برای هر واحد، اروپایی، نقدی.
#  ASX: آپشن سهام معمولاً ۱۰۰ سهم، آمریکایی، فیزیکی؛ XJO ده دلار استرالیا، اروپایی، نقدی.
#  JPX/OSE: نیکی ۲۲۵ ضریب ۱۰۰۰ ین و مینی ۱۰۰ ین، اروپایی، نقدی؛
#         آپشن سهام اروپایی، اندازه = واحد معاملهٔ سهم (معمولاً ۱۰۰).
#  HKEX: آپشن سهام آمریکایی، فیزیکی، اندازه بسته به سهم؛ HSI پنجاه دلار هنگ‌کنگ، اروپایی، نقدی.
#  NSE: نیفتی ۶۵ و بانک‌نیفتی ۳۰ (بخشنامهٔ NSE/FAOP/70616)، اروپایی، نقدی؛ آپشن سهام اروپایی، فیزیکی.
#  Montréal Exchange: سهام ۱۰۰ سهم، آمریکایی، فیزیکی؛ SXO صد دلار کانادا، اروپایی، نقدی.
PRODUCTS: dict[str, dict[str, Product]] = {
    "tse": {"stock": Product("stock", False, 1000, False, False, "IRR", "10000", "10000", "600", "40")},
    "us": {"stock": Product("stock", False, 100, True, False, "USD", "100", "100", "2.5")},
    "crypto": {"coin": Product("coin", False, 1, False, True, "USD", "100000", "100000", "3500", "50")},
    "eurex": {
        "stock": Product("stock", False, 100, True, False, "EUR", "100", "100", "3"),
        "oesx": Product("oesx", True, 10, False, True, "EUR", "5800", "5800", "110", "16"),
        "odax": Product("odax", True, 5, False, True, "EUR", "25000", "25000", "450", "17"),
    },
    "lse": {
        "stock": Product("stock", False, 1000, True, False, "GBX", "500", "500", "20"),
        "ukx": Product("ukx", True, 10, False, True, "GBP", "10500", "10500", "180", "14"),
    },
    "asx": {
        "stock": Product("stock", False, 100, True, False, "AUD", "40", "40", "1.2"),
        "xjo": Product("xjo", True, 10, False, True, "AUD", "8600", "8600", "120", "14"),
    },
    "jpx": {
        "n225": Product("n225", True, 1000, False, True, "JPY", "50000", "50000", "1000", "20"),
        "n225mini": Product("n225mini", True, 100, False, True, "JPY", "50000", "50000", "1000", "20"),
        "stock": Product("stock", False, 100, False, False, "JPY", "3000", "3000", "90", "28"),
    },
    "hkex": {
        "stock": Product("stock", False, 500, True, False, "HKD", "100", "100", "4", "30"),
        "hsi": Product("hsi", True, 50, False, True, "HKD", "22000", "22000", "500", "22"),
    },
    "nse": {
        "nifty": Product("nifty", True, 65, False, True, "INR", "25400", "25400", "250", "12"),
        "banknifty": Product("banknifty", True, 30, False, True, "INR", "63000", "63000", "800", "14"),
        "stock": Product("stock", False, 500, False, False, "INR", "1500", "1500", "40", "25"),
    },
    "mx": {
        "stock": Product("stock", False, 100, True, False, "CAD", "50", "50", "1.5"),
        "sxo": Product("sxo", True, 100, False, True, "CAD", "1700", "1700", "25", "13"),
    },
}
# سازگاری با نسخهٔ پیشین
CURRENCY = {k: next(iter(v.values())).ccy for k, v in PRODUCTS.items()}
DEFAULT_SIZE = {k: next(iter(v.values())).size for k, v in PRODUCTS.items()}


def default_product(key: str) -> str:
    return next(iter(PRODUCTS[key]))


def product(key: str, prod: str | None = None) -> Product:
    ps = PRODUCTS[key]
    return ps.get(prod or "", next(iter(ps.values())))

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
class GenericFees:
    """کارمزد و مالیات بازارهای جهانی. مبالغ ثابت به واحد اصلی پول بازار
    (یورو، پوند، ...) و نرخ‌ها به صورت کسر. همه قابل تغییرند و ذخیره می‌شوند."""
    commission: float = 0.0           # کمیسیون کارگزار، هر قرارداد
    commission_order: float = 0.0     # کمیسیون ثابت هر سفارش (هر پایه)
    commission_pct: float = 0.0       # کمیسیون درصدی از ارزش پرمیوم
    exch_fee: dict = field(default_factory=dict)   # کارمزد بورس و پایاپای، هر قرارداد، به تفکیک محصول
    exch_pct: float = 0.0             # کارمزد بورس درصدی از پرمیوم (هند)
    reg_pct: float = 0.0              # کارمزد ناظر درصدی از پرمیوم (SEBI)
    buy_tax_pct: float = 0.0          # مالیات خرید روی پرمیوم (تمبر هند)
    sell_tax_pct: float = 0.0         # مالیات فروش روی پرمیوم (STT هند)
    gst_pct: float = 0.0              # مالیات بر ارزش افزوده روی کمیسیون و کارمزدها
    exercise_fee: float = 0.0         # کارمزد اعمال، هر قرارداد (تحویل فیزیکی)
    cash_ex_tax_pct: float = 0.0      # مالیات اعمال نقدی روی ارزش ذاتی، دارنده (STT هند)
    delivery_buyer_pct: float = 0.0   # مالیات/تمبر خریدار سهم هنگام تحویل
    delivery_seller_pct: float = 0.0  # مالیات/تمبر فروشندهٔ سهم هنگام تحویل
    stock_pct: float = 0.0            # کمیسیون معاملهٔ سهم (و تحویل) درصدی از ارزش

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d, base: "GenericFees | None" = None):
        base = base or cls()
        if not d:
            return replace(base, exch_fee=dict(base.exch_fee))
        names = {f.name for f in fields(cls)}
        kw = {}
        for k, v in d.items():
            if k not in names:
                continue
            if k == "exch_fee":
                ex = dict(base.exch_fee)
                ex.update({p: float(x) for p, x in (v or {}).items()})
                kw[k] = ex
            else:
                kw[k] = float(v)
        out = replace(base, **kw)
        if "exch_fee" not in kw:
            out.exch_fee = dict(base.exch_fee)
        return out


# پیش‌فرض‌ها. کارمزد بورس/پایاپای و مالیات‌ها از منبع رسمی؛ کمیسیون کارگزار تخمینی است.
#  Eurex: فهرست قیمت Eurex Clearing (۲۰۲۶/۱۱/۱۶) حساب A: سهام آلمان ۰٫۱۷، OESX ۰٫۳۶، ODAX ۰٫۶۰ یورو.
#  ICE: FTSE 100 ۰٫۵۰ پوند (فهرست کارمزد ICE)؛ SDRT انگلیس ۰٫۵٪ برای خریدار سهم هنگام تحویل.
#  HKEX: آپشن سهام ردهٔ ۱ سه دلار، HSI ده دلار + ۰٫۵۴ عوارض SFC؛ کارمزد اعمال ۲ دلار؛
#        تمبر ۰٫۱٪ هر طرف + عوارض SFC ۰٫۰۰۲۷٪ + AFRC ۰٫۰۰۰۱۵٪ + کارمزد معامله ۰٫۰۰۵۶۵٪.
#  NSE: STT ۰٫۱۵٪ پرمیوم فروش و ۰٫۱۵٪ ارزش ذاتی در اعمال (از ۱ آوریل ۲۰۲۶)، کارمزد معامله
#        ۰٫۰۳۵۵۳٪ پرمیوم (از ۱ مارس ۲۰۲۶)، SEBI ده روپیه در هر کرور، تمبر ۰٫۰۰۳٪ خرید، GST ۱۸٪.
def _gen_defaults() -> dict[str, GenericFees]:
    return {
        "eurex": GenericFees(commission=1.5, exch_fee={"stock": 0.17, "oesx": 0.36, "odax": 0.60}),
        "lse": GenericFees(commission=1.7, exch_fee={"stock": 0.10, "ukx": 0.50}, delivery_buyer_pct=0.005),
        "asx": GenericFees(commission_order=15.0, exch_fee={"stock": 0.13, "xjo": 0.45}),
        "jpx": GenericFees(commission_pct=0.002, exch_fee={"n225": 0.0, "n225mini": 0.0, "stock": 0.0}),
        "hkex": GenericFees(commission_pct=0.0025, exch_fee={"stock": 3.0, "hsi": 10.54}, exercise_fee=2.0,
                            delivery_buyer_pct=0.001085, delivery_seller_pct=0.001085, stock_pct=0.0025),
        "nse": GenericFees(commission_order=20.0, exch_pct=0.0003553, reg_pct=0.000001, buy_tax_pct=0.00003,
                           sell_tax_pct=0.0015, gst_pct=0.18, cash_ex_tax_pct=0.0015,
                           delivery_buyer_pct=0.00115, delivery_seller_pct=0.001,
                           exch_fee={"nifty": 0.0, "banknifty": 0.0, "stock": 0.0}),
        "mx": GenericFees(commission=1.25, exch_fee={"stock": 0.10, "sxo": 0.25}),
    }


DEFAULT_GEN = _gen_defaults()


def gen_default(key: str) -> GenericFees:
    d = DEFAULT_GEN.get(key, GenericFees())
    return replace(d, exch_fee=dict(d.exch_fee))


@dataclass
class Market:
    key: str = "tse"
    exchange: str = "tse"             # برای بورس تهران: tse یا ifb
    fund: bool = False                # دارایی پایه صندوق است (بورس تهران)
    fs: F.FeeSettings = field(default_factory=F.FeeSettings)
    us: USFees = field(default_factory=USFees)
    crypto: CryptoFees = field(default_factory=CryptoFees)
    q: float = 0.0                    # بازده سود نقدی پیوسته
    spot: float = 0.0                 # قیمت پایه هنگام معامله (مبنای کارمزد رمزارز)
    steps: int = 200                  # مراحل درخت دوجمله‌ای
    product: str = ""                 # محصول (مثلاً stock یا oesx)؛ خالی = پیش‌فرض بازار
    gen: GenericFees | None = None    # کارمزدهای بازارهای جهانی

    def __post_init__(self):
        if self.key not in KEYS:
            self.key = "tse"
        if self.product not in PRODUCTS[self.key]:
            self.product = default_product(self.key)
        if self.gen is None and self.key in GENERIC:
            self.gen = gen_default(self.key)

    def with_(self, **kw) -> "Market":
        return replace(self, **kw)

    # --- ویژگی‌ها
    @property
    def spec(self) -> Product:
        return PRODUCTS[self.key][self.product]

    @property
    def currency(self) -> str:
        return self.spec.ccy

    @property
    def default_size(self) -> float:
        return self.spec.size

    @property
    def american(self) -> bool:
        return self.spec.american

    @property
    def cash_settled(self) -> bool:
        return self.spec.cash

    @property
    def index(self) -> bool:
        return self.spec.index

    @property
    def generic(self) -> bool:
        return self.key in GENERIC

    @property
    def fee_scale(self) -> float:
        """مبالغ ثابت کارمزد به واحد اصلی پول‌اند؛ قیمت آپشن سهام لندن به پنس است."""
        return 100.0 if self.currency == "GBX" else 1.0

    @property
    def min_qty(self) -> float:
        return 0.1 if self.key == "crypto" else 1

    @property
    def fractional(self) -> bool:
        return self.key == "crypto"

    # --- قیمت‌گذاری
    def price(self, kind, s, k, days, r, vol, steps: int | None = None) -> float:
        if self.american:
            return P.american_price(kind, s, k, days, r, vol, self.q, steps or self.steps)
        return P.bs_price(kind, s, k, days, r, vol, self.q)

    def greeks(self, kind, s, k, days, r, vol) -> P.Greeks:
        if self.american:
            n = self.steps
            return P.fd_greeks(kind, s, k, days, r, vol,
                               lambda s_, d_, r_, v_: P.american_price(kind, s_, k, d_, r_, v_, self.q, n))
        return P.greeks(kind, s, k, days, r, vol, self.q)

    def implied_vol(self, kind, market, s, k, days, r) -> float | None:
        if self.american:
            n = min(self.steps, 100)
            return P.implied_vol_bisect(kind, market, s, k, days, r,
                                        lambda v: P.american_price(kind, s, k, days, r, v, self.q, n))
        return P.implied_vol(kind, market, s, k, days, r, self.q)

    # --- کارمزد بازارهای جهانی
    def _gen_trade(self, value: float, qty: float, side: str) -> float:
        g, sc = self.gen, self.fee_scale
        base = (g.commission * qty + g.commission_order) * sc + g.commission_pct * value
        charges = g.exch_fee.get(self.product, 0.0) * qty * sc + (g.exch_pct + g.reg_pct) * value
        fee = base + charges + g.gst_pct * (base + charges)
        fee += value * (g.buy_tax_pct if side == "buy" else g.sell_tax_pct)
        return fee

    def _gen_expiry(self, kind: str, side: str, strike: float, size: float, qty: float, s: float) -> float:
        g, sc = self.gen, self.fee_scale
        if self.cash_settled:
            if side != "long":
                return 0.0
            return g.cash_ex_tax_pct * P.intrinsic(kind, s, strike) * size * qty
        value = strike * size * qty
        cost = value * g.stock_pct
        if side == "long":
            cost += g.exercise_fee * qty * sc
        buys_stock = (kind == "call" and side == "long") or (kind == "put" and side == "short")
        cost += value * (g.delivery_buyer_pct if buys_stock else g.delivery_seller_pct)
        return cost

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
        if self.generic:
            return self._gen_trade(price * size * qty, qty, side)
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
        if self.generic:
            g = self.gen
            if self.index:   # پوشش با آتی شاخص: فقط کمیسیون سفارش
                return g.commission_order * self.fee_scale
            fee = g.commission_order * self.fee_scale + value * g.stock_pct
            return fee + value * (g.delivery_buyer_pct if side == "buy" else g.delivery_seller_pct)
        return value * self.crypto.spot_rate

    def exercises(self, kind: str, s: float, strike: float, size: float, qty: float) -> bool:
        """آیا در قیمت s در سررسید، دارنده اعمال می‌کند (یا تسویه می‌شود)؟"""
        intr = P.intrinsic(kind, s, strike)
        if self.key == "tse":
            cost = F.exercise_costs(kind, "long", strike, size, qty, True, self.fund, self.fs)
            return intr * size * qty > cost
        if self.key == "us":
            return intr >= self.us.itm_threshold - 1e-12
        if self.generic:
            return intr > 0 and intr * size * qty > self._gen_expiry(kind, "long", strike, size, qty, s)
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
        if self.generic:
            return self._gen_expiry(kind, side, strike, size, qty, s)
        value = P.intrinsic(kind, s, strike)
        return crypto_settle_fee_per_contract(s, value, self.crypto) * size * qty


def make(key: str = "tse", **kw) -> Market:
    if key not in KEYS:
        key = "tse"
    return Market(key=key, **kw)
