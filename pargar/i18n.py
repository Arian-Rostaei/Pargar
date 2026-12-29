"""ترجمهٔ ساده بر پایهٔ دیکشنری: فارسی (پیش‌فرض) و انگلیسی.

هر رشتهٔ دیدنی رابط از t(key) می‌آید. جای‌نگه‌دارها با {name} مشخص می‌شوند.
"""
from __future__ import annotations

LANGS = ("fa", "en")
_lang = "fa"


def set_lang(lang: str):
    global _lang
    _lang = lang if lang in LANGS else "fa"


def lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    entry = STRINGS.get(key)
    if entry is None:
        return key
    s = entry.get(_lang) or entry["fa"]
    return s.format(**kw) if kw else s


def _per_market(prefix: str, fa: dict, en: dict) -> dict:
    return {f"{prefix}{k}": {"fa": fa[k], "en": en[k]} for k in fa}


STRINGS: dict[str, dict[str, str]] = {
    # --- برنامه و پنجره
    "app.name": {"fa": "پرگار", "en": "Pargar"},
    "app.comments": {"fa": "محاسبه و حساب‌وکتاب اختیار معامله: بورس تهران، آپشن سهام آمریکا و آپشن رمزارز",
                     "en": "Options calculator and trade journal for Tehran, US equity and crypto options"},
    "page.calc": {"fa": "ماشین‌حساب", "en": "Calculator"},
    "page.strategy": {"fa": "استراتژی", "en": "Strategy"},
    "page.journal": {"fa": "دفتر معاملات", "en": "Journal"},
    "page.margin": {"fa": "وجه تضمین", "en": "Margin"},
    "page.fees": {"fa": "کارمزد", "en": "Fees"},
    "menu.tooltip": {"fa": "منو", "en": "Menu"},
    "menu.about": {"fa": "دربارهٔ پرگار", "en": "About Pargar"},
    "menu.language": {"fa": "زبان", "en": "Language"},
    "menu.market": {"fa": "بازار", "en": "Market"},
    "menu.currency": {"fa": "واحد پول نمایش", "en": "Display currency"},
    "lang.fa": {"fa": "فارسی", "en": "فارسی (Persian)"},
    "lang.en": {"fa": "English (انگلیسی)", "en": "English"},
    "ccy.irr": {"fa": "ریال", "en": "Iranian rial"},
    "ccy.usd": {"fa": "دلار آمریکا", "en": "US dollar"},
    "ccy.irr_unit": {"fa": "ریال", "en": "IRR"},
    "ccy.usd_unit": {"fa": "دلار", "en": "USD"},
    "unlimited": {"fa": "نامحدود", "en": "Unlimited"},
    "profit": {"fa": "سود", "en": "Profit"},
    "loss": {"fa": "زیان", "en": "Loss"},
    "list_sep": {"fa": "، ", "en": ", "},
    "sep": {"fa": "، ", "en": " · "},
    # --- واحدها
    "unit.irr_m": {"fa": "میلیون ریال", "en": "million IRR"},
    "unit.irr_k": {"fa": "هزار ریال", "en": "thousand IRR"},
    "unit.usd_m": {"fa": "میلیون دلار", "en": "million USD"},
    "unit.usd_k": {"fa": "هزار دلار", "en": "thousand USD"},
    "unit.b_word": {"fa": "میلیارد", "en": "bn"},
    "unit.m_word": {"fa": "م", "en": "M"},
    "unit.k_word": {"fa": "هزار", "en": "k"},
    "unit.m_short": {"fa": " م", "en": "M"},
    "unit.k_short": {"fa": " هزار", "en": "k"},
    "unit.per_share": {"fa": "به ازای هر سهم", "en": "Per share"},
    "unit.per_coin": {"fa": "به ازای هر کوین", "en": "Per coin"},
    # --- مشترک
    "common.result": {"fa": "نتیجه", "en": "Result"},
    "common.inputs_in": {"fa": "همهٔ قیمت‌ها به {ccy}", "en": "All prices in {ccy}"},
    "common.outputs_in": {"fa": "مبالغ به {ccy}", "en": "Amounts in {ccy}"},
    "common.inputs_outputs": {"fa": "قیمت‌ها به {ccy}، نتیجه‌ها به {out}",
                              "en": "Prices in {ccy} · results in {out}"},
    "common.cancel": {"fa": "انصراف", "en": "Cancel"},
    "common.save": {"fa": "ذخیره", "en": "Save"},
    "common.delete": {"fa": "حذف", "en": "Delete"},
    # --- فیلدها
    "field.kind": {"fa": "نوع", "en": "Type"},
    "field.strike": {"fa": "قیمت اعمال", "en": "Strike"},
    "field.days": {"fa": "روز تا سررسید", "en": "Days to expiry"},
    "field.vol": {"fa": "نوسان سالانه (٪)", "en": "Annual volatility (%)"},
    "field.rate": {"fa": "نرخ بهرهٔ بدون ریسک (٪)", "en": "Risk-free rate (%)"},
    "field.rate_short": {"fa": "نرخ بهره (٪)", "en": "Interest rate (%)"},
    "field.div_yield": {"fa": "بازده سود نقدی سالانه (٪)", "en": "Dividend yield (%)"},
    "field.qty": {"fa": "تعداد قرارداد", "en": "Contracts"},
    "field.exchange": {"fa": "بازار", "en": "Exchange"},
    "field.fund": {"fa": "دارایی پایه صندوق است", "en": "Underlying is a fund"},
    "exchange.tse": {"fa": "بورس تهران", "en": "Tehran Stock Exchange"},
    "exchange.ifb": {"fa": "فرابورس", "en": "Iran Fara Bourse"},
    "kind.call_long": {"fa": "اختیار خرید (کال)", "en": "Call"},
    "kind.put_long": {"fa": "اختیار فروش (پوت)", "en": "Put"},
    "kind.call": {"fa": "اختیار خرید", "en": "call"},
    "kind.put": {"fa": "اختیار فروش", "en": "put"},
    "side.long": {"fa": "خرید", "en": "Long"},
    "side.short": {"fa": "فروش", "en": "Short"},
    "side.buy": {"fa": "خرید", "en": "Buy"},
    "side.sell": {"fa": "فروش", "en": "Sell"},
    # --- ماشین‌حساب
    "calc.contract": {"fa": "قرارداد", "en": "Contract"},
    "calc.expiry_date": {"fa": "تاریخ سررسید (شمسی، اختیاری)", "en": "Expiry date (YYYY-MM-DD, optional)"},
    "calc.market_price": {"fa": "قیمت بازار قرارداد (اختیاری، برای نوسان ضمنی)",
                          "en": "Option market price (optional, for implied volatility)"},
    "calc.price_bs": {"fa": "قیمت نظری (بلک‌شولز)", "en": "Theoretical price (Black-Scholes)"},
    "calc.price_crr": {"fa": "قیمت نظری (دوجمله‌ای آمریکایی)", "en": "Theoretical price (American, binomial)"},
    "calc.intrinsic": {"fa": "ارزش ذاتی", "en": "Intrinsic value"},
    "calc.time_value": {"fa": "ارزش زمانی", "en": "Time value"},
    "calc.iv": {"fa": "نوسان ضمنی از قیمت بازار", "en": "Implied volatility from market price"},
    "calc.iv_na": {"fa": "محاسبه‌پذیر نیست", "en": "Not computable"},
    "calc.bubble": {"fa": "اختلاف قیمت بازار با نظری", "en": "Market vs. theoretical"},
    "calc.dearer": {"fa": "گران‌تر", "en": "Richer by"},
    "calc.cheaper": {"fa": "ارزان‌تر", "en": "Cheaper by"},
    "calc.greeks": {"fa": "یونانی‌ها", "en": "Greeks"},
    "greek.delta": {"fa": "دلتا", "en": "Delta"},
    "greek.gamma": {"fa": "گاما", "en": "Gamma"},
    "greek.theta": {"fa": "تتا (هر روز)", "en": "Theta (per day)"},
    "greek.vega": {"fa": "وگا (هر ۱٪ نوسان)", "en": "Vega (per 1% vol)"},
    "greek.rho": {"fa": "رو (هر ۱٪ نرخ بهره)", "en": "Rho (per 1% rate)"},
    "calc.breakeven": {"fa": "نقطهٔ سربه‌سر در سررسید", "en": "Breakeven at expiry"},
    "calc.buyer": {"fa": "خریدار", "en": "Buyer"},
    "calc.seller": {"fa": "فروشنده", "en": "Seller"},
    # --- استراتژی
    "strategy.market": {"fa": "بازار", "en": "Market"},
    "strategy.fund_sub": {"fa": "مالیات تسویهٔ فیزیکی ندارد", "en": "No physical settlement tax"},
    "strategy.legs": {"fa": "پایه‌ها", "en": "Legs"},
    "strategy.preset": {"fa": "الگوی آماده…", "en": "Preset…"},
    "strategy.add_leg": {"fa": "افزودن پایه", "en": "Add leg"},
    "strategy.clear": {"fa": "پاک کردن همه", "en": "Clear all"},
    "strategy.no_legs": {"fa": "هنوز پایه‌ای نیست", "en": "No legs yet"},
    "strategy.no_legs_sub": {"fa": "یک الگوی آماده انتخاب کنید یا با + پایه اضافه کنید",
                             "en": "Pick a preset or add a leg with +"},
    "strategy.chart": {"fa": "نمودار سود و زیان", "en": "Profit and loss chart"},
    "strategy.chart_desc": {"fa": "خط پر: سررسید با همهٔ هزینه‌ها، خط‌چین آبی: امروز ({model})، نوار آبی: حرکت مورد انتظار",
                            "en": "Solid: at expiry with all costs · dashed blue: today ({model}) · blue band: expected move"},
    "chart.empty": {"fa": "پایه‌ای اضافه کنید", "en": "Add a leg"},
    "chart.band": {"fa": "±۱σ", "en": "±1σ"},
    "leg.label": {"fa": "{side} {kind}", "en": "{side} {kind}"},
    "leg.option_sub": {"fa": "اعمال {strike}، پرمیوم {price}، {qty} قرارداد × {size}",
                       "en": "Strike {strike} · premium {price} · {qty} × {size}"},
    "leg.edit": {"fa": "ویرایش پایه", "en": "Edit leg"},
    "leg.new": {"fa": "پایهٔ تازه", "en": "New leg"},
    "leg.direction": {"fa": "جهت", "en": "Direction"},
    "leg.invalid": {"fa": "ورودی پایه نامعتبر بود", "en": "Invalid leg input"},
    "matrix.title": {"fa": "ماتریس سود و زیان", "en": "Profit and loss matrix"},
    "matrix.step": {"fa": "گام {pct}", "en": "Step {pct}"},
    "matrix.save": {"fa": "ذخیرهٔ ماتریس (CSV)", "en": "Save matrix (CSV)"},
    "matrix.save_title": {"fa": "ذخیرهٔ ماتریس سود و زیان", "en": "Save profit and loss matrix"},
    "matrix.head": {"fa": "قیمت پایه\nسود و زیان به {unit}", "en": "Underlying\nP&L in {unit}"},
    "matrix.expiry": {"fa": "سررسید", "en": "Expiry"},
    "matrix.today": {"fa": "امروز ({days} روز)", "en": "Today ({days} d)"},
    "matrix.days_left": {"fa": "{days} روز مانده", "en": "{days} d left"},
    "matrix.above": {"fa": "({pct} بالاتر)", "en": "(+{pct})"},
    "matrix.below": {"fa": "({pct} پایین‌تر)", "en": "(−{pct})"},
    "summary.title": {"fa": "خلاصهٔ موقعیت", "en": "Position summary"},
    "summary.net": {"fa": "پرمیوم خالص", "en": "Net premium"},
    "summary.received": {"fa": "دریافتی", "en": "Credit"},
    "summary.paid": {"fa": "پرداختی", "en": "Debit"},
    "summary.fees": {"fa": "کارمزد باز کردن", "en": "Opening fees"},
    "summary.maxp": {"fa": "بیشترین سود در سررسید", "en": "Max profit at expiry"},
    "summary.maxl": {"fa": "بیشترین زیان در سررسید", "en": "Max loss at expiry"},
    "summary.be": {"fa": "نقطه‌های سربه‌سر", "en": "Breakevens"},
    "summary.none": {"fa": "ندارد", "en": "None"},
    "summary.rr": {"fa": "نسبت سود به زیان", "en": "Reward to risk"},
    "summary.rr_fmt": {"fa": "{one} به {x}", "en": "{x} : {one}"},
    "summary.no_profit": {"fa": "بدون سود", "en": "No profit"},
    "summary.pop": {"fa": "احتمال سود در سررسید", "en": "Probability of profit at expiry"},
    "summary.ev": {"fa": "سود و زیان مورد انتظار", "en": "Expected P&L"},
    "summary.move": {"fa": "حرکت مورد انتظار تا سررسید (۱σ)", "en": "Expected move to expiry (1σ)"},
    "summary.move_fmt": {"fa": "{move}، بین {lo} تا {hi}", "en": "{move}, from {lo} to {hi}"},
    "summary.theta": {"fa": "تتای کل ({ccy} در روز)", "en": "Total theta ({ccy} per day)"},
    "summary.vega": {"fa": "وگای کل ({ccy} برای ۱٪ نوسان)", "en": "Total vega ({ccy} per 1% vol)"},
    # --- دفتر معاملات
    "journal.summary": {"fa": "جمع‌بندی", "en": "Summary"},
    "journal.summary_desc": {"fa": "{market}، مبالغ به {ccy}", "en": "{market} · amounts in {ccy}"},
    "journal.add": {"fa": "ثبت معامله", "en": "Add trade"},
    "journal.add_body": {"fa": "کارمزد خودکار حساب می‌شود؛ اگر عدد کارگزاری فرق داشت، آن را بنویسید.",
                         "en": "Fees are calculated automatically; enter your broker's figure if it differs."},
    "journal.export": {"fa": "خروجی CSV", "en": "Export CSV"},
    "journal.export_title": {"fa": "ذخیرهٔ خروجی", "en": "Save export"},
    "journal.exported": {"fa": "خروجی ذخیره شد", "en": "Export saved"},
    "journal.realized": {"fa": "سود و زیان محقق‌شده (با کارمزد)", "en": "Realized P&L (after fees)"},
    "journal.fees": {"fa": "جمع کارمزدها", "en": "Total fees"},
    "journal.open": {"fa": "موقعیت‌های باز", "en": "Open positions"},
    "journal.count": {"fa": "تعداد معاملات", "en": "Trades"},
    "journal.positions": {"fa": "موقعیت‌ها", "en": "Positions"},
    "journal.trades": {"fa": "معاملات", "en": "Trades"},
    "journal.no_positions": {"fa": "موقعیتی نیست", "en": "No positions"},
    "journal.no_trades": {"fa": "هنوز معامله‌ای ثبت نشده", "en": "No trades yet"},
    "journal.pos_long": {"fa": "خرید", "en": "Long"},
    "journal.pos_short": {"fa": "فروش (تعهدی)", "en": "Short (written)"},
    "journal.pos_sub": {"fa": "{side} {qty} قرارداد، میانگین {avg}، محقق‌شده {realized}",
                        "en": "{side} {qty} contracts · avg {avg} · realized {realized}"},
    "journal.pos_closed": {"fa": "بسته شده، نتیجه {result}", "en": "Closed · result {result}"},
    "journal.expiry": {"fa": "سررسید {date}", "en": "Expires {date}"},
    "journal.tag_expire": {"fa": "، منقضی", "en": " · expired"},
    "journal.tag_exercise": {"fa": "، اعمال", "en": " · exercised"},
    "journal.trade_sub": {"fa": "{date}، {qty} × {price}، کارمزد {fee}",
                          "en": "{date} · {qty} × {price} · fee {fee}"},
    "journal.del_q": {"fa": "حذف معامله؟", "en": "Delete trade?"},
    "journal.del_body": {"fa": "این معامله از دفتر پاک می‌شود.", "en": "This trade will be removed from the journal."},
    "journal.date": {"fa": "تاریخ (شمسی)", "en": "Date (YYYY-MM-DD)"},
    "journal.side": {"fa": "سمت", "en": "Side"},
    "journal.action": {"fa": "نوع ثبت", "en": "Entry type"},
    "journal.act_trade": {"fa": "معامله", "en": "Trade"},
    "journal.act_expire": {"fa": "منقضی شد (بی‌ارزش)", "en": "Expired worthless"},
    "journal.act_exercise": {"fa": "اعمال شد", "en": "Exercised / assigned"},
    "journal.price": {"fa": "قیمت هر سهم ({ccy})", "en": "Price per unit ({ccy})"},
    "journal.spot": {"fa": "قیمت پایه هنگام معامله (برای کارمزد)", "en": "Underlying price at trade (for fees)"},
    "journal.expiry_opt": {"fa": "سررسید (شمسی، اختیاری)", "en": "Expiry (YYYY-MM-DD, optional)"},
    "journal.fee": {"fa": "کارمزد به {ccy} (خالی = خودکار)", "en": "Fee in {ccy} (blank = automatic)"},
    "journal.note": {"fa": "یادداشت", "en": "Note"},
    "journal.ok": {"fa": "ثبت", "en": "Add"},
    "journal.added": {"fa": "معامله ثبت شد", "en": "Trade added"},
    "journal.err_input": {"fa": "یکی از ورودی‌ها نامعتبر است", "en": "One of the inputs is invalid"},
    "journal.err_symbol": {"fa": "نماد را وارد کنید", "en": "Enter a symbol"},
    # --- وجه تضمین
    "margin.short_position": {"fa": "موقعیت فروش", "en": "Short position"},
    "margin.what_sell": {"fa": "چه می‌فروشید", "en": "What you sell"},
    "margin.spot_close": {"fa": "قیمت پایانی سهم پایه", "en": "Underlying price"},
    "margin.sell_price": {"fa": "قیمت قرارداد (سفارش فروش)", "en": "Option price (premium)"},
    "margin.coeffs": {"fa": "ضرایب", "en": "Coefficients"},
    "margin.coef_a": {"fa": "ضریب A (٪)", "en": "Coefficient A (%)"},
    "margin.coef_b": {"fa": "ضریب B (٪)", "en": "Coefficient B (%)"},
    "margin.coef_c": {"fa": "ضریب گرد کردن C (ریال)", "en": "Rounding step C (IRR)"},
    "margin.min_ratio": {"fa": "حداقل وجه تضمین (٪ وجه تضمین لازم)", "en": "Maintenance minimum (% of required)"},
    "margin.loss_l": {"fa": "مقدار در زیان بودن (L)", "en": "Out-of-the-money amount (L)"},
    "margin.v1": {"fa": "V1 (پس از گرد کردن)", "en": "V1 (after rounding)"},
    "margin.v2": {"fa": "V2 (ارزش قرارداد)", "en": "V2 (option value)"},
    "margin.per_contract": {"fa": "وجه تضمین هر قرارداد", "en": "Margin per contract"},
    "margin.total": {"fa": "وجه تضمین کل", "en": "Total margin"},
    "margin.minimum": {"fa": "حداقل وجه تضمین (آستانهٔ اخطاریه)", "en": "Minimum margin (call threshold)"},
    "margin.alt": {"fa": "عدد متن دستورالعمل (B×K)", "en": "Figure under the rulebook text (B×K)"},
    "margin.us_a": {"fa": "درصد از قیمت پایه (٪)", "en": "Percent of underlying (%)"},
    "margin.us_b": {"fa": "حداقل درصد (٪)", "en": "Minimum percent (%)"},
    "margin.otm": {"fa": "مقدار خارج از پول بودن (هر سهم)", "en": "Out-of-the-money amount (per unit)"},
    "margin.us_a_part": {"fa": "A × قیمت پایه منهای خارج از پول (هر سهم)",
                         "en": "A × underlying − OTM (per share)"},
    "margin.us_b_part": {"fa": "کف: B × قیمت پایه برای کال، B × قیمت اعمال برای پوت (هر سهم)",
                         "en": "Floor: B × underlying for calls, B × strike for puts (per share)"},
    "margin.total_naked": {"fa": "وجه تضمین کل (فروش بدون پوشش)", "en": "Total margin (naked short)"},
    "margin.spread": {"fa": "اسپرد (اختیاری)", "en": "Spread (optional)"},
    "margin.spread_desc": {"fa": "اگر همان نوع اختیار را با سررسید یکسان خریده‌اید، قیمت اعمال آن را بنویسید؛ ریسک محدود است",
                           "en": "If you also bought the same type with the same expiry, enter its strike; risk is defined"},
    "margin.long_strike": {"fa": "قیمت اعمال پایهٔ خرید", "en": "Long leg strike"},
    "margin.long_price": {"fa": "پرمیوم پایهٔ خرید", "en": "Long leg premium"},
    "margin.spread_type": {"fa": "نوع اسپرد", "en": "Spread type"},
    "margin.credit": {"fa": "اعتباری (دریافتی)", "en": "Credit spread"},
    "margin.debit": {"fa": "بدهی (پرداختی، بدون وجه تضمین)", "en": "Debit spread (paid in full, no margin)"},
    "margin.spread_req": {"fa": "وجه تضمین اسپرد (فاصلهٔ قیمت‌های اعمال)", "en": "Spread requirement (strike width)"},
    "margin.spread_loss": {"fa": "بیشترین زیان اسپرد", "en": "Spread max loss"},
    "margin.crypto_base": {"fa": "درصد پایه (٪)", "en": "Base percent (%)"},
    "margin.crypto_min": {"fa": "حداقل درصد (٪)", "en": "Minimum percent (%)"},
    "margin.crypto_ratio": {"fa": "نسبت به کار رفته", "en": "Ratio applied"},
    "margin.total_approx": {"fa": "وجه تضمین کل (تقریبی)", "en": "Total margin (approximate)"},
    # --- کارمزد
    "fees.trade": {"fa": "معامله", "en": "Trade"},
    "fees.trade_desc": {"fa": "کارمزد خرید و فروش و هزینهٔ اعمال برای یک طرف",
                        "en": "Trading fees and exercise costs for one side"},
    "fees.position": {"fa": "موقعیت", "en": "Position"},
    "fees.long_holder": {"fa": "خرید (دارنده)", "en": "Long (holder)"},
    "fees.short_writer": {"fa": "فروش (متعهد)", "en": "Short (writer)"},
    "fees.option_price": {"fa": "قیمت قرارداد", "en": "Option price"},
    "fees.fund_sub": {"fa": "مالیات نقل‌وانتقال ندارد", "en": "No transfer tax"},
    "fees.settle_spot": {"fa": "قیمت پایه (معامله و تسویه)", "en": "Underlying price (trade and settlement)"},
    "fees.trade_fee": {"fa": "کارمزد معامله", "en": "Trading fee"},
    "fees.ex_fee_tse": {"fa": "کارمزد اعمال (۰٫۰۵٪)", "en": "Exercise fee (0.05%)"},
    "fees.tax_tse": {"fa": "مالیات تسویهٔ فیزیکی (۰٫۵٪)", "en": "Physical settlement tax (0.5%)"},
    "fees.total_physical": {"fa": "جمع در صورت اعمال فیزیکی", "en": "Total if physically exercised"},
    "fees.us_trade": {"fa": "کمیسیون و کارمزدهای نظارتی (و SEC در فروش)",
                      "en": "Commission and regulatory fees (plus SEC fee on sales)"},
    "fees.us_ex": {"fa": "کارمزد اعمال یا تخصیص", "en": "Exercise / assignment fee"},
    "fees.us_sec_delivery": {"fa": "کارمزد SEC فروش سهم هنگام تحویل", "en": "SEC fee on the stock sale at delivery"},
    "fees.total_exercised": {"fa": "جمع در صورت اعمال", "en": "Total if exercised"},
    "fees.crypto_trade": {"fa": "کارمزد معامله", "en": "Trading fee"},
    "fees.crypto_settle": {"fa": "کارمزد تسویه در سررسید", "en": "Settlement fee at expiry"},
    "fees.crypto_cap_used": {"fa": "مبنای کارمزد معامله", "en": "Trading fee basis"},
    "fees.cap_premium": {"fa": "سقف ۱۲٫۵٪ پرمیوم", "en": "Capped at 12.5% of premium"},
    "fees.cap_underlying": {"fa": "۰٫۰۳٪ قیمت پایه", "en": "0.03% of underlying"},
    "fees.otm_no_fee": {"fa": "بی‌ارزش منقضی می‌شود؛ کارمزدی ندارد", "en": "Expires worthless; no fee"},
    "fees.total_settled": {"fa": "جمع با تسویه", "en": "Total with settlement"},
    "fees.breakeven": {"fa": "نقطهٔ سربه‌سر هر سهم", "en": "Breakeven per unit"},
    "settings.title": {"fa": "تنظیمات", "en": "Settings"},
    "settings.desc": {"fa": "نرخ دلار برای تبدیل مبالغ و کارمزدهای قابل تغییر؛ ذخیره می‌شوند",
                      "en": "Dollar rate for converting amounts, and editable fees; saved automatically"},
    "settings.usd_irr": {"fa": "نرخ دلار (ریال برای هر دلار)", "en": "Dollar rate (rials per US dollar)"},
    "settings.us_commission": {"fa": "کمیسیون هر قرارداد (دلار)", "en": "Commission per contract ($)"},
    "settings.us_regulatory": {"fa": "کارمزد نظارتی و دیگر، هر قرارداد (دلار)",
                               "en": "Regulatory and other fees per contract ($)"},
    "settings.us_exercise": {"fa": "کارمزد اعمال یا تخصیص، هر قرارداد (دلار)",
                             "en": "Exercise / assignment fee per contract ($)"},
    "settings.us_sec": {"fa": "کارمزد SEC (دلار برای هر میلیون دلار فروش)",
                        "en": "SEC fee ($ per million $ of sales)"},
    "settings.us_stock": {"fa": "کمیسیون هر معاملهٔ سهم (دلار)", "en": "Stock commission per trade ($)"},
    "settings.cr_trade": {"fa": "کارمزد معامله (٪ قیمت پایه)", "en": "Trading fee (% of underlying)"},
    "settings.cr_trade_cap": {"fa": "سقف کارمزد معامله (٪ پرمیوم)", "en": "Trading fee cap (% of premium)"},
    "settings.cr_settle": {"fa": "کارمزد تسویه (٪ قیمت پایه)", "en": "Settlement fee (% of underlying)"},
    "settings.cr_settle_cap": {"fa": "سقف کارمزد تسویه (٪ ارزش اختیار)", "en": "Settlement fee cap (% of option value)"},
}

# --- رشته‌های وابسته به بازار
STRINGS.update(_per_market("market.", {
    "tse": "بورس تهران و فرابورس", "us": "آپشن سهام آمریکا", "crypto": "آپشن رمزارز"}, {
    "tse": "Tehran (TSE / IFB)", "us": "US equity options", "crypto": "Crypto options"}))
STRINGS.update(_per_market("market_short.", {
    "tse": "تهران", "us": "آمریکا", "crypto": "رمزارز"}, {
    "tse": "Tehran", "us": "US", "crypto": "Crypto"}))
STRINGS.update(_per_market("model.", {
    "tse": "بلک‌شولز", "us": "دوجمله‌ای آمریکایی", "crypto": "بلک‌شولز"}, {
    "tse": "Black-Scholes", "us": "American binomial", "crypto": "Black-Scholes"}))
STRINGS.update(_per_market("field.spot_", {
    "tse": "قیمت سهم پایه", "us": "قیمت سهم پایه", "crypto": "قیمت پایه (BTC یا ETH)"}, {
    "tse": "Underlying price", "us": "Stock price", "crypto": "Underlying price (BTC or ETH)"}))
STRINGS.update(_per_market("field.size_", {
    "tse": "اندازهٔ قرارداد", "us": "ضریب قرارداد (سهم)", "crypto": "اندازهٔ قرارداد (کوین)"}, {
    "tse": "Contract size", "us": "Multiplier (shares)", "crypto": "Contract size (coins)"}))
STRINGS.update(_per_market("kind.underlying_", {
    "tse": "سهم", "us": "سهم", "crypto": "کوین (نقدی)"}, {
    "tse": "stock", "us": "stock", "crypto": "spot coin"}))
STRINGS.update(_per_market("leg.price_", {
    "tse": "پرمیوم یا قیمت سهم (هر سهم)", "us": "پرمیوم یا قیمت سهم (هر سهم)",
    "crypto": "پرمیوم یا قیمت کوین (دلار)"}, {
    "tse": "Premium or stock price (per share)", "us": "Premium or stock price (per share)",
    "crypto": "Premium or coin price (USD)"}))
STRINGS.update(_per_market("leg.stock_sub_", {
    "tse": "{units} سهم به قیمت {price}", "us": "{units} سهم به قیمت {price}",
    "crypto": "{units} کوین به قیمت {price}"}, {
    "tse": "{units} shares at {price}", "us": "{units} shares at {price}",
    "crypto": "{units} coins at {price}"}))
STRINGS.update(_per_market("calc.breakeven_desc_", {
    "tse": "با کارمزد معامله، کارمزد اعمال و مالیات تسویهٔ فیزیکی",
    "us": "با کمیسیون، کارمزدهای نظارتی و اعمال خودکار در سود",
    "crypto": "با کارمزد معامله و کارمزد تسویهٔ نقدی"}, {
    "tse": "With trading fees, exercise fee and physical settlement tax",
    "us": "With commission, regulatory fees and automatic exercise in the money",
    "crypto": "With trading and cash settlement fees"}))
STRINGS.update(_per_market("matrix.desc_", {
    "tse": "قیمت سهم پایه در برابر زمان؛ ستون آخر سررسید با همهٔ هزینه‌ها",
    "us": "قیمت سهم در برابر زمان (مدل آمریکایی)؛ ستون آخر سررسید با همهٔ هزینه‌ها",
    "crypto": "قیمت پایه در برابر زمان؛ ستون آخر تسویهٔ نقدی با همهٔ هزینه‌ها"}, {
    "tse": "Underlying price against time; last column is expiry with all costs",
    "us": "Stock price against time (American model); last column is expiry with all costs",
    "crypto": "Underlying price against time; last column is cash settlement with all costs"}))
STRINGS.update(_per_market("summary.delta_", {
    "tse": "دلتای کل (معادل سهم)", "us": "دلتای کل (معادل سهم)", "crypto": "دلتای کل (معادل کوین)"}, {
    "tse": "Total delta (share equivalent)", "us": "Total delta (share equivalent)",
    "crypto": "Total delta (coin equivalent)"}))
STRINGS.update(_per_market("journal.symbol_", {
    "tse": "نماد (مثلاً ضهرم1043)", "us": "نماد (مثلاً AAPL 250117C200)", "crypto": "نماد (مثلاً BTC-27MAR26-100000-C)"}, {
    "tse": "Symbol (as listed on the exchange)", "us": "Symbol (e.g. AAPL 250117C200)",
    "crypto": "Symbol (e.g. BTC-27MAR26-100000-C)"}))
STRINGS.update(_per_market("margin.desc_", {
    "tse": "فرمول ماشین‌حساب بورس تهران و فرابورس",
    "us": "سبک Cboe / Reg T برای فروش بدون پوشش",
    "crypto": "تقریبی از وجه تضمین اولیه به سبک دریبیت؛ عدد صرافی را ببینید"}, {
    "tse": "Formula of the Tehran Stock Exchange and IFB calculator",
    "us": "Cboe / Reg T style for naked short options",
    "crypto": "Approximation of Deribit-style initial margin; check your exchange"}))
STRINGS.update(_per_market("margin.coeffs_desc_", {
    "tse": "پیش‌فرض‌ها از اطلاعیه‌های آبان ۱۴۰۵؛ برای هر نماد اطلاعیهٔ همان نماد را ببینید",
    "us": "کال: پرمیوم + max(A×S − OTM، B×S)؛ پوت: پرمیوم + max(A×S − OTM، B×K)",
    "crypto": "max(پایه − OTM/S، حداقل) × S + پرمیوم"}, {
    "tse": "Defaults from the November 2026 notices; check the notice for each symbol",
    "us": "Call: premium + max(A×S − OTM, B×S) · put: premium + max(A×S − OTM, B×K)",
    "crypto": "max(base − OTM/S, minimum) × S + premium"}))

# نام الگوهای آماده
STRINGS.update(_per_market("preset.", {
    "long_call": "خرید کال", "long_put": "خرید پوت", "covered_call": "کاورد کال",
    "protective_put": "بیمهٔ سهام (پوت محافظ)", "bull_call_spread": "اسپرد صعودی کال",
    "bear_put_spread": "اسپرد نزولی پوت", "long_straddle": "استرادل خرید", "long_strangle": "استرنگل خرید",
    "call_butterfly": "پروانهٔ کال", "bear_call_spread": "اسپرد نزولی کال", "bull_put_spread": "اسپرد صعودی پوت",
    "short_straddle": "استرادل فروش", "short_strangle": "استرنگل فروش", "iron_condor": "آیرون کاندور",
    "iron_butterfly": "آیرون پروانه", "collar": "کالر (سهم + پوت + فروش کال)", "put_butterfly": "پروانهٔ پوت",
    "call_ratio_spread": "ریشیو اسپرد کال (۱×۲)", "risk_reversal": "ریسک ریورسال"}, {
    "long_call": "Long call", "long_put": "Long put", "covered_call": "Covered call",
    "protective_put": "Protective put", "bull_call_spread": "Bull call spread",
    "bear_put_spread": "Bear put spread", "long_straddle": "Long straddle", "long_strangle": "Long strangle",
    "call_butterfly": "Call butterfly", "bear_call_spread": "Bear call spread", "bull_put_spread": "Bull put spread",
    "short_straddle": "Short straddle", "short_strangle": "Short strangle", "iron_condor": "Iron condor",
    "iron_butterfly": "Iron butterfly", "collar": "Collar (stock + put − call)", "put_butterfly": "Put butterfly",
    "call_ratio_spread": "Call ratio spread (1×2)", "risk_reversal": "Risk reversal"}))
