"""تنظیمات ماندگار برنامه (بدون وابستگی به رابط گرافیکی).

هم برنامهٔ رومیزی (GTK) و هم برنامهٔ اندروید از همین کلاس استفاده می‌کنند.
"""
from __future__ import annotations

import json

from . import i18n
from .core import currency, fees
from .core import markets as MK
from .core.journal import Journal


class AppState:
    """تنظیمات ماندگار (در جدول settings دفتر معاملات) و ساخت قواعد بازار."""

    THEMES = ("system", "light", "dark")

    def __init__(self, path=None):
        self.journal = Journal(path)
        g = self.journal.get_setting
        self.lang = g("lang", "fa") if g("lang", "fa") in i18n.LANGS else "fa"
        self.market_key = g("market", "tse") if g("market", "tse") in MK.KEYS else "tse"
        dc = g("display_ccy")
        self.display_ccy_set = dc if dc in currency.CURRENCIES else None
        try:
            self.usd_irr = float(g("usd_irr", str(currency.DEFAULT_USD_IRR)))
        except ValueError:
            self.usd_irr = currency.DEFAULT_USD_IRR
        self.rates = dict(currency.DEFAULT_RATES)
        for k, v in self._json("ccy_rates").items():
            try:
                if k in self.rates and float(v) > 0:
                    self.rates[k] = float(v)
            except (TypeError, ValueError):
                pass
        # نرخ‌های مستقیم جفت ارز (مثل EUR/IRR) و واحدهایی که کاربر نرخ دلاری‌شان را خودش نوشته
        self.pairs = currency.clean_pairs(self._json("ccy_pairs"))
        self.rates_user = {k for k, v in self._json("ccy_user").items() if v and k in currency.CURRENCIES}
        self.theme = g("theme", "system") if g("theme", "system") in self.THEMES else "system"
        self.products = {k: g("product_" + k, MK.default_product(k)) for k in MK.KEYS}
        for k, v in self.products.items():
            if v not in MK.PRODUCTS[k]:
                self.products[k] = MK.default_product(k)
        self.fs = fees.FeeSettings()
        self.us_fees = MK.USFees.from_dict(self._json("fees_us"))
        self.crypto_fees = MK.CryptoFees.from_dict(self._json("fees_crypto"))
        self.gen_fees = {k: MK.GenericFees.from_dict(self._json("fees_" + k), MK.gen_default(k))
                         for k in MK.GENERIC}
        self.journal.us_fees = self.us_fees
        self.journal.crypto_fees = self.crypto_fees
        self.journal.gen_fees = self.gen_fees

    def _json(self, key):
        try:
            v = json.loads(self.journal.get_setting(key, "") or "{}")
            return v if isinstance(v, dict) else {}
        except ValueError:
            return {}

    @property
    def product(self) -> str:
        return self.products[self.market_key]

    @property
    def native_ccy(self) -> str:
        return MK.product(self.market_key, self.product).ccy

    @property
    def display_ccy(self) -> str:
        """واحد پول نمایش؛ تا کاربر انتخاب نکرده، همان واحد بومی بازار (پنس به پوند)."""
        return self.display_ccy_set or currency.display_default(self.native_ccy)

    def rate_pct(self) -> float:
        k = self.market_key
        legacy = self.journal.get_setting("rate_pct") if k == "tse" else None
        v = self.journal.get_setting("rate_pct_" + k, legacy)
        try:
            return float(v) if v is not None else MK.DEFAULT_RATE_PCT[k]
        except ValueError:
            return MK.DEFAULT_RATE_PCT[k]

    def market(self, **kw) -> MK.Market:
        kw.setdefault("product", self.product)
        return MK.Market(self.market_key, fs=self.fs, us=self.us_fees, crypto=self.crypto_fees,
                         gen=self.gen_fees.get(self.market_key), **kw)

    def set(self, key: str, value: str):
        if key == "lang":
            self.lang = value
        elif key == "market":
            self.market_key = value
        elif key == "display_ccy":
            self.display_ccy_set = value
        elif key == "theme":
            self.theme = value
        elif key == "product":
            self.products[self.market_key] = value
            key = "product_" + self.market_key
        self.journal.set_setting(key, value)

    def _sync_ctx(self):
        """نرخ‌های تازه را به وضعیت نمایش (fmt.CTX) می‌دهد."""
        from . import fmt
        fmt.CTX.usd_irr = self.usd_irr
        fmt.CTX.rates = self.rates
        fmt.CTX.pairs = self.pairs

    def _mark_user(self, codes):
        new = set(codes) - self.rates_user
        if new:
            self.rates_user |= new
            self.journal.set_setting("ccy_user", json.dumps({c: 1 for c in sorted(self.rates_user)}))

    def set_usd_irr(self, rate: float):
        if abs(rate - self.usd_irr) > 1e-9 * max(rate, 1):
            self._mark_user(["IRR"])
        self.usd_irr = rate
        self.journal.set_setting("usd_irr", f"{rate:.10g}")
        self._sync_ctx()

    def set_rates(self, vals: dict):
        self._mark_user([c for c, v in vals.items() if abs(v - self.rates.get(c, 0)) > 1e-12 * max(v, 1)])
        self.rates.update(vals)
        self.journal.set_setting("ccy_rates", json.dumps(self.rates))
        self._sync_ctx()

    def set_pair(self, base: str, quote: str, value: float | None):
        """نرخ «۱ base = value quote» را ذخیره می‌کند؛ None نرخ مستقیم را پاک می‌کند."""
        usd_irr, rates, pairs = currency.set_pair(base, quote, value, self.usd_irr, self.rates, self.pairs)
        if usd_irr != self.usd_irr:
            self.set_usd_irr(usd_irr)
        changed = {c: v for c, v in rates.items() if v != self.rates.get(c)}
        if changed:
            self.set_rates(changed)
        if value is not None and "USD" in (base, quote):
            # نوشتن همان نرخ نمونه هم یعنی کاربر نرخ روز را تأیید کرده است
            self._mark_user([c for c in (currency.major(base), currency.major(quote)) if c != "USD"])
        if pairs != self.pairs:
            self.pairs.clear()
            self.pairs.update(pairs)
            self.journal.set_setting("ccy_pairs", json.dumps(self.pairs))
        self._sync_ctx()

    def leg_is_placeholder(self, ccy: str) -> bool:
        """نرخ دلاری این واحد هنوز همان نرخ نمونهٔ برنامه است؟"""
        ccy = currency.major(ccy)
        if ccy == "USD" or ccy in self.rates_user:
            return False
        if ccy == "IRR":
            return self.usd_irr == currency.DEFAULT_USD_IRR
        return self.rates.get(ccy) == currency.DEFAULT_RATES.get(ccy)

    def rate_status(self, src: str, dst: str) -> dict:
        """نرخ جفت به جهت خواندنی، روش آن و اینکه هنوز نرخ نمونه است یا نه."""
        base, quote = currency.canonical_pair(src, dst)
        rate, how = currency.pair_rate(base, quote, self.usd_irr, self.rates, self.pairs)
        legs = currency.legs_used(base, quote, self.pairs)
        return dict(base=base, quote=quote, rate=rate, how=how,
                    placeholder=any(self.leg_is_placeholder(c) for c in legs), legs=legs)

    def set_fees(self, key: str, vals: dict):
        if key == "us":
            for k, v in vals.items():
                setattr(self.us_fees, k, v)
            self.journal.set_setting("fees_us", json.dumps(self.us_fees.to_dict()))
        elif key == "crypto":
            for k, v in vals.items():
                setattr(self.crypto_fees, k, v)
            self.journal.set_setting("fees_crypto", json.dumps(self.crypto_fees.to_dict()))
        elif key in MK.GENERIC:
            g = self.gen_fees[key]
            for k, v in vals.items():
                if k == "exch_fee":
                    g.exch_fee.update(v)
                else:
                    setattr(g, k, v)
            self.journal.set_setting("fees_" + key, json.dumps(g.to_dict()))

    # --- ضرایب وجه تضمین (برای هر بازار و محصول)
    def margin_coeffs(self, defaults: dict) -> dict:
        saved = self._json(f"margin_{self.market_key}_{self.product}")
        out = dict(defaults)
        for k, v in saved.items():
            if k in out:
                try:
                    out[k] = float(v)
                except (TypeError, ValueError):
                    pass
        return out

    def set_margin_coeffs(self, vals: dict):
        self.journal.set_setting(f"margin_{self.market_key}_{self.product}", json.dumps(vals))
