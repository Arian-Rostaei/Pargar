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
    "app.comments": {"fa": "محاسبه و حساب‌وکتاب اختیار معامله: بورس تهران، آمریکا، اروپا، آسیا و رمزارز",
                     "en": "Options calculator and trade journal for Tehran, US, European, Asian and crypto options"},
    "page.calc": {"fa": "ماشین‌حساب", "en": "Calculator"},
    "page.strategy": {"fa": "استراتژی", "en": "Strategy"},
    "page.journal": {"fa": "دفتر", "en": "Journal"},
    "page.margin": {"fa": "وجه تضمین", "en": "Margin"},
    "page.fees": {"fa": "کارمزد", "en": "Fees"},
    "menu.tooltip": {"fa": "منو", "en": "Menu"},
    "menu.about": {"fa": "دربارهٔ پرگار", "en": "About Pargar"},
    "menu.language": {"fa": "زبان", "en": "Language"},
    "menu.market": {"fa": "بازار", "en": "Market"},
    "menu.currency": {"fa": "واحد پول نمایش", "en": "Display currency"},
    "lang.fa": {"fa": "فارسی", "en": "فارسی (Persian)"},
    "lang.en": {"fa": "English (انگلیسی)", "en": "English"},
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
    "fees.breakeven": {"fa": "نقطهٔ سربه‌سر", "en": "Breakeven"},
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
    "tse": "پرمیوم یا قیمت سهم", "us": "پرمیوم یا قیمت سهم",
    "crypto": "پرمیوم یا قیمت کوین (دلار)"}, {
    "tse": "Premium or stock price", "us": "Premium or stock price",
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


# ===================== نسخهٔ ۰٫۴ =====================
_CCY_FA = {"IRR": ("ریال ایران", "ریال"), "USD": ("دلار آمریکا", "دلار"), "EUR": ("یورو", "یورو"),
           "GBP": ("پوند انگلیس", "پوند"), "JPY": ("ین ژاپن", "ین"), "AUD": ("دلار استرالیا", "دلار استرالیا"),
           "HKD": ("دلار هنگ‌کنگ", "دلار هنگ‌کنگ"), "INR": ("روپیهٔ هند", "روپیه"),
           "CAD": ("دلار کانادا", "دلار کانادا"), "CHF": ("فرانک سوئیس", "فرانک"), "CNY": ("یوآن چین", "یوآن"),
           "AED": ("درهم امارات", "درهم"), "TRY": ("لیرهٔ ترکیه", "لیر"), "GBX": ("پنس انگلیس", "پنس")}
_CCY_EN = {"IRR": "Iranian rial", "USD": "US dollar", "EUR": "Euro", "GBP": "British pound",
           "JPY": "Japanese yen", "AUD": "Australian dollar", "HKD": "Hong Kong dollar", "INR": "Indian rupee",
           "CAD": "Canadian dollar", "CHF": "Swiss franc", "CNY": "Chinese yuan", "AED": "UAE dirham",
           "TRY": "Turkish lira", "GBX": "British pence"}
for _c, (_fa_name, _fa_unit) in _CCY_FA.items():
    STRINGS["ccy." + _c] = {"fa": _fa_name, "en": _CCY_EN[_c]}
    STRINGS["ccy_unit." + _c] = {"fa": _fa_unit, "en": "pence" if _c == "GBX" else _c}

STRINGS.update(_per_market("market.", {
    "eurex": "فرانکفورت (یورکس)", "lse": "لندن (ICE)", "asx": "سیدنی (ASX)", "jpx": "توکیو (OSE / JPX)",
    "hkex": "هنگ‌کنگ (HKEX)", "nse": "هند (NSE)", "mx": "تورنتو و مونترال (MX)"}, {
    "eurex": "Frankfurt (Eurex)", "lse": "London (ICE)", "asx": "Sydney (ASX)", "jpx": "Tokyo (OSE / JPX)",
    "hkex": "Hong Kong (HKEX)", "nse": "India (NSE)", "mx": "Toronto / Montréal (MX)"}))
STRINGS.update(_per_market("market_short.", {
    "eurex": "فرانکفورت", "lse": "لندن", "asx": "سیدنی", "jpx": "توکیو", "hkex": "هنگ‌کنگ", "nse": "هند",
    "mx": "کانادا"}, {
    "eurex": "Frankfurt", "lse": "London", "asx": "Sydney", "jpx": "Tokyo", "hkex": "Hong Kong", "nse": "India",
    "mx": "Canada"}))
STRINGS.update(_per_market("group.", {
    "iran": "ایران", "americas": "آمریکای شمالی", "europe": "اروپا", "asia": "آسیا و اقیانوسیه",
    "crypto": "رمزارز"}, {
    "iran": "Iran", "americas": "North America", "europe": "Europe", "asia": "Asia-Pacific", "crypto": "Crypto"}))
STRINGS.update(_per_market("prod.", {
    "stock": "آپشن سهام", "coin": "آپشن کوین", "oesx": "شاخص یورو استاکس ۵۰", "odax": "شاخص DAX",
    "ukx": "شاخص FTSE 100", "xjo": "شاخص S&P/ASX 200", "n225": "نیکی ۲۲۵", "n225mini": "نیکی ۲۲۵ مینی",
    "hsi": "شاخص هنگ‌سنگ", "nifty": "نیفتی ۵۰", "banknifty": "بانک نیفتی", "sxo": "شاخص S&P/TSX 60"}, {
    "stock": "Stock options", "coin": "Coin options", "oesx": "EURO STOXX 50", "odax": "DAX",
    "ukx": "FTSE 100", "xjo": "S&P/ASX 200", "n225": "Nikkei 225", "n225mini": "Nikkei 225 mini",
    "hsi": "Hang Seng Index", "nifty": "Nifty 50", "banknifty": "Bank Nifty", "sxo": "S&P/TSX 60"}))

# رشته‌های وابسته به نوع محصول بازارهای جهانی (stock = آپشن سهام، index = آپشن شاخص)
_V = {
    "field.spot_": (("قیمت سهم پایه", "سطح شاخص"), ("Stock price", "Index level")),
    "field.size_": (("اندازهٔ قرارداد (سهم)", "ضریب (پول برای هر واحد شاخص)"),
                    ("Contract size (shares)", "Multiplier (money per index point)")),
    "kind.underlying_": (("سهم", "آتی یا پوشش شاخص"), ("stock", "futures / index hedge")),
    "leg.price_": (("پرمیوم یا قیمت سهم", "پرمیوم یا قیمت پوشش"),
                   ("Premium or stock price", "Premium or hedge price")),
    "leg.stock_sub_": (("{units} سهم به قیمت {price}", "{units} واحد شاخص به قیمت {price}"),
                       ("{units} shares at {price}", "{units} index units at {price}")),
    "calc.breakeven_desc_": (("با کمیسیون، کارمزد بورس و هزینه‌های تحویل فیزیکی",
                              "با کمیسیون، کارمزد بورس و مالیات تسویهٔ نقدی"),
                             ("With commission, exchange fees and physical delivery costs",
                              "With commission, exchange fees and cash settlement taxes")),
    "matrix.desc_": (("قیمت سهم در برابر زمان؛ ستون آخر نزدیک‌ترین سررسید با همهٔ هزینه‌ها",
                      "سطح شاخص در برابر زمان؛ ستون آخر تسویهٔ نقدی با همهٔ هزینه‌ها"),
                     ("Stock price against time; last column is the nearest expiry with all costs",
                      "Index level against time; last column is cash settlement with all costs")),
    "summary.delta_": (("دلتای کل (معادل سهم)", "دلتای کل (معادل واحد شاخص)"),
                       ("Total delta (share equivalent)", "Total delta (index-unit equivalent)")),
    "journal.symbol_": (("نماد (مثلاً SAP C200 MAR27)", "نماد (مثلاً OESX C5800 MAR27)"),
                        ("Symbol (e.g. SAP C200 MAR27)", "Symbol (e.g. OESX C5800 MAR27)")),
    "margin.desc_": (("تقریبی: فرمول سادهٔ فروش بدون پوشش؛ وجه تضمین واقعی سبدی است (SPAN یا Prisma)",
                      "تقریبی: فرمول سادهٔ فروش بدون پوشش روی شاخص؛ وجه تضمین واقعی سبدی است (SPAN یا Prisma)"),
                     ("Approximation: simple naked-short formula; real margin is portfolio-based (SPAN / Prisma)",
                      "Approximation: simple naked-short index formula; real margin is portfolio-based (SPAN / Prisma)")),
    "margin.coeffs_desc_": (("پرمیوم + max(A×S − OTM، B×S یا B×K)؛ ضرایب را با عدد کارگزار تنظیم کنید",
                             "پرمیوم + max(A×S − OTM، B×S یا B×K)؛ ضرایب را با عدد کارگزار تنظیم کنید"),
                            ("Premium + max(A×S − OTM, B×S or B×K); tune the coefficients to your broker",
                             "Premium + max(A×S − OTM, B×S or B×K); tune the coefficients to your broker")),
}
for _p, ((_fs, _fi), (_es, _ei)) in _V.items():
    STRINGS[_p + "stock"] = {"fa": _fs, "en": _es}
    STRINGS[_p + "index"] = {"fa": _fi, "en": _ei}

STRINGS.update({
    "menu.appearance": {"fa": "ظاهر", "en": "Appearance"},
    "theme.system": {"fa": "مثل سیستم", "en": "Follow system"},
    "theme.light": {"fa": "روشن", "en": "Light"},
    "theme.dark": {"fa": "تیره", "en": "Dark"},
    "menu.product": {"fa": "نوع قرارداد", "en": "Contract"},
    "menu.search_market": {"fa": "جست‌وجوی بازار", "en": "Search markets"},
    "model.american": {"fa": "دوجمله‌ای آمریکایی", "en": "American binomial"},
    "model.european": {"fa": "بلک‌شولز", "en": "Black-Scholes"},
    "unit.per_point": {"fa": "به ازای هر واحد شاخص", "en": "Per index point"},
    "unit.k_ccy": {"fa": "هزار {ccy}", "en": "thousand {ccy}"},
    "unit.m_ccy": {"fa": "میلیون {ccy}", "en": "million {ccy}"},
    "common.style_info": {"fa": "{style}، {settle}", "en": "{style} · {settle}"},
    "style.american": {"fa": "آمریکایی", "en": "American"},
    "style.european": {"fa": "اروپایی", "en": "European"},
    "settle.cash": {"fa": "تسویهٔ نقدی", "en": "cash settled"},
    "settle.physical": {"fa": "تحویل فیزیکی", "en": "physical delivery"},
    "common.close": {"fa": "بستن", "en": "Close"},
    "common.open": {"fa": "باز کردن", "en": "Open"},
    "common.reset": {"fa": "بازنشانی", "en": "Reset"},
    "common.default_blank": {"fa": "خالی = پیش‌فرض", "en": "blank = default"},
    # --- پایه‌ها با سررسید و نوسان جدا
    "leg.days": {"fa": "روز تا سررسید این پایه", "en": "Days to expiry (this leg)"},
    "leg.vol": {"fa": "نوسان این پایه (٪)", "en": "Volatility % (this leg)"},
    "leg.blank_note": {"fa": "روز و نوسان خالی یعنی همان عدد استراتژی؛ برای اسپرد تقویمی پر کنید.",
                       "en": "Leave days and volatility blank to use the strategy's values; fill them for calendar spreads."},
    "leg.extra": {"fa": "{days} روز، نوسان {vol}", "en": "{days} d · IV {vol}"},
    "leg.extra_days": {"fa": "{days} روز", "en": "{days} d"},
    "leg.extra_vol": {"fa": "نوسان {vol}", "en": "IV {vol}"},
    "strategy.chart_desc_multi": {"fa": "خط پر: نزدیک‌ترین سررسید ({days} روز)، پایه‌های دورتر با {model}؛ خط‌چین آبی: امروز یا «اگر چه می‌شد»",
                                  "en": "Solid: nearest expiry ({days} d), longer legs valued by {model} · dashed blue: today or what-if"},
    # --- اگر چه می‌شد
    "whatif.title": {"fa": "اگر چه می‌شد", "en": "What-if"},
    "whatif.desc": {"fa": "منحنی آبی، ماتریس، یونانی‌ها و آمار با این تغییرها دوباره حساب می‌شوند",
                    "en": "The blue curve, matrix, greeks and stats are recalculated with these changes"},
    "whatif.days": {"fa": "روزهای جلوتر", "en": "Days forward"},
    "whatif.iv": {"fa": "تغییر نوسان (واحد درصد)", "en": "IV shift (vol points)"},
    "whatif.spot": {"fa": "تغییر قیمت پایه (٪)", "en": "Underlying move (%)"},
    "whatif.pnl": {"fa": "سود و زیان در این حالت", "en": "P&L in this scenario"},
    "whatif.state": {"fa": "{days} روز جلوتر، نوسان {iv}، قیمت {spot}", "en": "+{days} d · IV {iv} · price {spot}"},
    # --- یونانی‌های موقعیت
    "pg.title": {"fa": "یونانی‌های موقعیت", "en": "Position greeks"},
    "pg.desc": {"fa": "برای کل موقعیت، به {ccy}", "en": "Whole position, in {ccy}"},
    "pg.delta_money": {"fa": "دلتا به پول (ارزش معادل پایه)", "en": "Delta in money (underlying exposure)"},
    "pg.delta_1pct": {"fa": "سود یا زیان با ۱٪ حرکت قیمت (دلتا)", "en": "P&L for a 1% move (delta)"},
    "pg.gamma_1pct": {"fa": "تغییر دلتای پولی با ۱٪ حرکت (گاما)", "en": "Change in money delta per 1% move (gamma)"},
    "pg.theta": {"fa": "تتا (در روز)", "en": "Theta (per day)"},
    "pg.vega": {"fa": "وگا (برای ۱ واحد نوسان)", "en": "Vega (per 1 vol point)"},
    "pg.table": {"fa": "یونانی‌ها در قیمت‌های مختلف", "en": "Greeks across prices"},
    "pg.col_price": {"fa": "قیمت پایه", "en": "Underlying"},
    "pg.col_delta": {"fa": "دلتا", "en": "Delta"},
    "pg.col_gamma": {"fa": "گامای ۱٪", "en": "Gamma 1%"},
    "pg.col_theta": {"fa": "تتا", "en": "Theta"},
    "pg.col_vega": {"fa": "وگا", "en": "Vega"},
    # --- ذخیرهٔ استراتژی و ارسال به دفتر
    "strat.more": {"fa": "ذخیره، باز کردن و ارسال", "en": "Save, open and send"},
    "strat.save": {"fa": "ذخیرهٔ استراتژی…", "en": "Save strategy…"},
    "strat.open": {"fa": "استراتژی‌های ذخیره‌شده…", "en": "Saved strategies…"},
    "strat.to_journal": {"fa": "ارسال به دفتر معاملات…", "en": "Send to journal…"},
    "strat.name": {"fa": "نام", "en": "Name"},
    "strat.save_title": {"fa": "ذخیرهٔ استراتژی", "en": "Save strategy"},
    "strat.save_body": {"fa": "با همین نام، نسخهٔ قبلی جایگزین می‌شود.", "en": "A strategy with the same name is replaced."},
    "strat.saved": {"fa": "استراتژی ذخیره شد", "en": "Strategy saved"},
    "strat.loaded": {"fa": "استراتژی باز شد", "en": "Strategy loaded"},
    "strat.deleted": {"fa": "استراتژی حذف شد", "en": "Strategy deleted"},
    "strat.none": {"fa": "هنوز استراتژی‌ای برای این بازار ذخیره نشده", "en": "No saved strategies for this market yet"},
    "strat.list_title": {"fa": "استراتژی‌های ذخیره‌شده", "en": "Saved strategies"},
    "strat.list_sub": {"fa": "{legs} پایه، {date}", "en": "{legs} legs · {date}"},
    "strat.err_name": {"fa": "نام را وارد کنید", "en": "Enter a name"},
    "strat.err_empty": {"fa": "استراتژی پایه‌ای ندارد", "en": "The strategy has no legs"},
    "strat.send_title": {"fa": "ارسال به دفتر معاملات", "en": "Send to journal"},
    "strat.send_body": {"fa": "برای هر پایهٔ اختیار یک معامله ثبت می‌شود؛ کارمزد خودکار است. پایهٔ سهم یا پوشش ثبت نمی‌شود.",
                        "en": "One trade is recorded per option leg with automatic fees. Stock or hedge legs are not recorded."},
    "strat.symbol_prefix": {"fa": "پیشوند نماد (مثلاً نماد پایه)", "en": "Symbol prefix (e.g. the underlying)"},
    "strat.sent": {"fa": "{n} معامله در دفتر ثبت شد", "en": "{n} trades added to the journal"},
    # --- دفتر معاملات: ورود CSV
    "journal.import": {"fa": "ورود از CSV", "en": "Import CSV"},
    "journal.import_title": {"fa": "انتخاب فایل CSV", "en": "Choose a CSV file"},
    "journal.imported": {"fa": "{n} معامله وارد شد", "en": "{n} trades imported"},
    "journal.imported_bad": {"fa": "{n} معامله وارد شد؛ ردیف‌های ردشده: {rows}", "en": "{n} trades imported; skipped rows: {rows}"},
    "journal.import_err": {"fa": "فایل قالب درستی ندارد", "en": "The file does not have the expected columns"},
    # --- وجه تضمین
    "margin.coverage": {"fa": "پوشش", "en": "Coverage"},
    "margin.naked": {"fa": "بدون پوشش", "en": "Naked"},
    "margin.covered": {"fa": "پوشش‌دار (کال با سهم، پوت با نقد)", "en": "Covered (call with shares, put with cash)"},
    "margin.cov_call_req": {"fa": "وجه تضمین اضافه (سهم را دارید)", "en": "Extra margin (shares held)"},
    "margin.cov_shares": {"fa": "ارزش سهم نگه‌داشته", "en": "Value of shares held"},
    "margin.cov_put_cash": {"fa": "نقد کنار گذاشته (قیمت اعمال × ضریب)", "en": "Cash set aside (strike × multiplier)"},
    "margin.cov_put_req": {"fa": "نقد لازم پس از پرمیوم دریافتی", "en": "Cash needed after premium received"},
    "margin.cov_premium": {"fa": "پرمیوم دریافتی", "en": "Premium received"},
    "margin.saved_note": {"fa": "ضرایب برای همین بازار ذخیره می‌شوند", "en": "Coefficients are saved for this market"},
    # --- کارمزد و نرخ‌ها
    "fees.gen_trade": {"fa": "کمیسیون، کارمزد بورس و مالیات معامله", "en": "Commission, exchange fees and trade taxes"},
    "fees.gen_ex_cash": {"fa": "مالیات یا هزینهٔ تسویهٔ نقدی", "en": "Cash settlement tax or cost"},
    "fees.gen_ex_phys": {"fa": "کارمزد اعمال و هزینه‌های تحویل سهم", "en": "Exercise fee and share delivery costs"},
    "fees.gen_detail": {"fa": "اجزای کارمزد", "en": "Fee breakdown"},
    "fees.exch_only": {"fa": "سهم بورس، پایاپای و ناظر از کارمزد معامله", "en": "Of which exchange, clearing and regulator fees"},
    "fees.taxes": {"fa": "مالیات‌ها", "en": "Taxes"},
    "fees.commission_part": {"fa": "کمیسیون کارگزار", "en": "Broker commission"},
    "settings.rates": {"fa": "نرخ ارزها (۱ واحد = چند دلار)", "en": "Exchange rates (1 unit = X USD)"},
    "settings.rates_sub": {"fa": "دستی؛ برنامه نرخی از اینترنت نمی‌گیرد", "en": "Typed by hand; nothing is fetched"},
    "settings.rate_row": {"fa": "۱ {ccy} = چند دلار", "en": "1 {ccy} = X USD"},
    "settings.gen_fees": {"fa": "کارمزدها و مالیات‌های {market}", "en": "{market} fees and taxes"},
    "settings.gen_fees_sub": {"fa": "پیش‌فرض‌ها تقریبی و وابسته به کارگزارند؛ ذخیره می‌شوند", "en": "Defaults are broker-dependent estimates; saved"},
    "settings.g_commission": {"fa": "کمیسیون هر قرارداد ({ccy})", "en": "Commission per contract ({ccy})"},
    "settings.g_commission_order": {"fa": "کمیسیون ثابت هر سفارش ({ccy})", "en": "Flat commission per order ({ccy})"},
    "settings.g_commission_pct": {"fa": "کمیسیون درصدی از پرمیوم (٪)", "en": "Commission, % of premium"},
    "settings.g_exch_fee": {"fa": "کارمزد بورس و پایاپای هر قرارداد ({ccy})", "en": "Exchange and clearing fee per contract ({ccy})"},
    "settings.g_exch_pct": {"fa": "کارمزد معاملهٔ بورس (٪ پرمیوم)", "en": "Exchange transaction charge (% of premium)"},
    "settings.g_reg_pct": {"fa": "کارمزد ناظر (٪ پرمیوم)", "en": "Regulator fee (% of premium)"},
    "settings.g_buy_tax_pct": {"fa": "مالیات یا تمبر خرید (٪ پرمیوم)", "en": "Buy-side tax / stamp duty (% of premium)"},
    "settings.g_sell_tax_pct": {"fa": "مالیات فروش (٪ پرمیوم)", "en": "Sell-side tax (% of premium)"},
    "settings.g_gst_pct": {"fa": "مالیات بر ارزش افزوده روی کمیسیون و کارمزدها (٪)", "en": "GST / VAT on commission and fees (%)"},
    "settings.g_exercise_fee": {"fa": "کارمزد اعمال هر قرارداد ({ccy})", "en": "Exercise fee per contract ({ccy})"},
    "settings.g_cash_ex_tax_pct": {"fa": "مالیات اعمال نقدی (٪ ارزش ذاتی، دارنده)", "en": "Cash exercise tax (% of intrinsic, holder)"},
    "settings.g_delivery_buyer_pct": {"fa": "مالیات یا تمبر خریدار سهم در تحویل (٪)", "en": "Share buyer's tax / stamp at delivery (%)"},
    "settings.g_delivery_seller_pct": {"fa": "مالیات یا تمبر فروشندهٔ سهم در تحویل (٪)", "en": "Share seller's tax / stamp at delivery (%)"},
    "settings.g_stock_pct": {"fa": "کمیسیون معامله یا تحویل سهم (٪ ارزش)", "en": "Share trade / delivery commission (% of value)"},
    "settings.cr_spot": {"fa": "کارمزد خرید و فروش کوین (٪)", "en": "Spot coin trading fee (%)"},
    # --- ابزارها
    "page.tools": {"fa": "ابزارها", "en": "Tools"},
    "tools.pick": {"fa": "ابزار", "en": "Tool"},
    "tools.ivr": {"fa": "رتبه و صدک نوسان ضمنی", "en": "IV rank and percentile"},
    "tools.hv": {"fa": "نوسان تاریخی", "en": "Historical volatility"},
    "tools.size": {"fa": "اندازهٔ موقعیت و ریسک", "en": "Position sizing"},
    "tools.prob": {"fa": "احتمال لمس و احتمال بازه", "en": "Probability of touch and range"},
    "tools.parity": {"fa": "برابری کال و پوت", "en": "Put-call parity"},
    "tools.early": {"fa": "اعمال زودهنگام پیش از سود نقدی", "en": "Early exercise before dividend"},
    "tools.roll": {"fa": "محاسبهٔ رول", "en": "Roll calculator"},
    "tools.offline": {"fa": "همهٔ ورودی‌ها دستی‌اند؛ چیزی از اینترنت گرفته نمی‌شود",
                      "en": "Everything is typed by hand; nothing is fetched"},
    "ivr.current": {"fa": "نوسان ضمنی فعلی (٪)", "en": "Current IV (%)"},
    "ivr.high": {"fa": "بیشترین نوسان ضمنی ۵۲ هفته (٪)", "en": "52-week IV high (%)"},
    "ivr.low": {"fa": "کمترین نوسان ضمنی ۵۲ هفته (٪)", "en": "52-week IV low (%)"},
    "ivr.rank": {"fa": "رتبهٔ نوسان ضمنی (IV Rank)", "en": "IV Rank"},
    "ivr.pctl": {"fa": "صدک نوسان ضمنی (از دفتر نوسان)", "en": "IV Percentile (from the IV log)"},
    "ivr.hint": {"fa": "برداشت", "en": "Reading"},
    "ivr.hint_rich": {"fa": "پرمیوم نسبتاً گران است؛ به نفع فروشنده", "en": "Premium is relatively expensive; favours selling"},
    "ivr.hint_cheap": {"fa": "پرمیوم نسبتاً ارزان است؛ به نفع خریدار", "en": "Premium is relatively cheap; favours buying"},
    "ivr.hint_normal": {"fa": "پرمیوم در محدودهٔ معمول است", "en": "Premium is in its usual range"},
    "ivr.log": {"fa": "دفتر نوسان ضمنی", "en": "IV log"},
    "ivr.log_desc": {"fa": "نوسان ضمنی هر روز را دستی ثبت کنید تا صدک از ۵۲ هفتهٔ اخیر حساب شود",
                     "en": "Log each day's IV by hand; the percentile uses the last 52 weeks"},
    "ivr.symbol": {"fa": "نماد", "en": "Symbol"},
    "ivr.date": {"fa": "تاریخ", "en": "Date"},
    "ivr.value": {"fa": "نوسان ضمنی آن روز (٪)", "en": "IV on that day (%)"},
    "ivr.add": {"fa": "ثبت در دفتر", "en": "Add to log"},
    "ivr.count": {"fa": "{n} روز ثبت‌شده برای {sym}", "en": "{n} days logged for {sym}"},
    "ivr.added": {"fa": "نوسان ثبت شد", "en": "IV logged"},
    "ivr.need_symbol": {"fa": "برای صدک، نماد و چند روز نوسان ثبت کنید", "en": "Enter a symbol and log a few days for the percentile"},
    "hv.prices": {"fa": "قیمت‌های پایانی (قدیمی به جدید، با هر جداکننده)", "en": "Closing prices (oldest first, any separator)"},
    "hv.basis": {"fa": "روزهای سال", "en": "Days per year"},
    "hv.b252": {"fa": "۲۵۲ روز معاملاتی", "en": "252 trading days"},
    "hv.b365": {"fa": "۳۶۵ روز تقویمی", "en": "365 calendar days"},
    "hv.result": {"fa": "نوسان تاریخی سالانه", "en": "Annualized historical volatility"},
    "hv.count": {"fa": "تعداد قیمت خوانده‌شده", "en": "Prices read"},
    "hv.use": {"fa": "گذاشتن در خانهٔ نوسان", "en": "Use as volatility"},
    "hv.used": {"fa": "نوسان در ماشین‌حساب و استراتژی گذاشته شد", "en": "Volatility set on the calculator and strategy pages"},
    "hv.too_few": {"fa": "دست‌کم سه قیمت لازم است", "en": "At least three prices are needed"},
    "size.account": {"fa": "اندازهٔ حساب", "en": "Account size"},
    "size.risk": {"fa": "بیشترین ریسک هر معامله (٪ حساب)", "en": "Max risk per trade (% of account)"},
    "size.strategy": {"fa": "استراتژی فعلی", "en": "Current strategy"},
    "size.strategy_sub": {"fa": "بیشترین زیان از صفحهٔ استراتژی خوانده می‌شود", "en": "Max loss is read from the Strategy page"},
    "size.legs": {"fa": "{n} پایه", "en": "{n} legs"},
    "size.budget": {"fa": "بیشترین زیان مجاز", "en": "Risk budget"},
    "size.per_set": {"fa": "بیشترین زیان یک واحد استراتژی", "en": "Max loss of one strategy unit"},
    "size.sets": {"fa": "بیشترین تعداد واحد", "en": "Max number of units"},
    "size.used": {"fa": "زیان در بدترین حالت", "en": "Worst-case loss"},
    "size.unlimited": {"fa": "زیان استراتژی نامحدود است؛ اندازه‌گیری ممکن نیست", "en": "The strategy's loss is unlimited; it cannot be sized"},
    "size.no_strategy": {"fa": "اول در صفحهٔ استراتژی پایه بسازید", "en": "Build legs on the Strategy page first"},
    "size.contracts": {"fa": "{n} واحد (هر واحد = پایه‌های فعلی)", "en": "{n} units (one unit = the current legs)"},
    "prob.target": {"fa": "قیمت هدف", "en": "Target price"},
    "prob.lo": {"fa": "کف بازه", "en": "Range low"},
    "prob.hi": {"fa": "سقف بازه", "en": "Range high"},
    "prob.beyond": {"fa": "احتمال پایان آن سوی هدف", "en": "Probability of finishing beyond the target"},
    "prob.touch": {"fa": "احتمال لمس هدف پیش از سررسید (تقریبی)", "en": "Probability of touching the target (approx.)"},
    "prob.between": {"fa": "احتمال پایان درون بازه", "en": "Probability of finishing inside the range"},
    "prob.desc": {"fa": "توزیع لگ‌نرمال؛ احتمال لمس ≈ ۲ × احتمال پایان آن سوی هدف",
                  "en": "Lognormal model; touch ≈ 2 × probability of finishing beyond"},
    "par.call": {"fa": "قیمت کال", "en": "Call price"},
    "par.put": {"fa": "قیمت پوت", "en": "Put price"},
    "par.gap": {"fa": "عدم برابری (کال − پوت − نظری)", "en": "Mispricing (C − P − theoretical)"},
    "par.lhs": {"fa": "کال − پوت", "en": "Call − put"},
    "par.rhs": {"fa": "S·e^(−qT) − K·e^(−rT)", "en": "S·e^(−qT) − K·e^(−rT)"},
    "par.synth_call": {"fa": "کال مصنوعی", "en": "Synthetic call"},
    "par.synth_put": {"fa": "پوت مصنوعی", "en": "Synthetic put"},
    "par.fwd": {"fa": "قیمت آتی ضمنی", "en": "Implied forward"},
    "par.call_rich": {"fa": "کال گران‌تر از پوت", "en": "Call rich vs put"},
    "par.put_rich": {"fa": "پوت گران‌تر از کال", "en": "Put rich vs call"},
    "par.american": {"fa": "اختیارهای این بازار آمریکایی‌اند؛ برابری فقط تقریبی (نامساوی) برقرار است",
                     "en": "Options here are American; parity holds only approximately (as bounds)"},
    "par.european": {"fa": "برای اختیار اروپایی برابری دقیق است", "en": "Exact for European options"},
    "early.dividend": {"fa": "مبلغ سود نقدی هر سهم", "en": "Dividend per share"},
    "early.ex_days": {"fa": "روز تا تاریخ بدون سود", "en": "Days to ex-dividend date"},
    "early.ex_value": {"fa": "ارزش اعمال (قیمت − اعمال)", "en": "Exercise value (S − K)"},
    "early.hold": {"fa": "ارزش نگه داشتن پس از سود", "en": "Value if held through the dividend"},
    "early.tv": {"fa": "ارزش زمانی باقی‌مانده", "en": "Remaining time value"},
    "early.verdict": {"fa": "نتیجه", "en": "Verdict"},
    "early.yes": {"fa": "اعمال پیش از تاریخ بدون سود به‌صرفه است", "en": "Exercising before the ex-date pays"},
    "early.no": {"fa": "نگه داشتن یا فروش کال بهتر است", "en": "Holding or selling the call is better"},
    "early.na": {"fa": "اختیارهای این بازار اروپایی‌اند و پیش از سررسید اعمال نمی‌شوند",
                 "en": "Options here are European and cannot be exercised early"},
    "early.desc": {"fa": "فرض: قیمت تا تاریخ بدون سود ثابت است و به اندازهٔ سود افت می‌کند",
                   "en": "Assumes the price is flat until the ex-date and drops by the dividend"},
    "roll.current": {"fa": "پایهٔ فعلی", "en": "Current leg"},
    "roll.new": {"fa": "پایهٔ تازه", "en": "New leg"},
    "roll.original": {"fa": "پرمیوم اولیه (اختیاری)", "en": "Original premium (optional)"},
    "roll.close_price": {"fa": "قیمت بستن", "en": "Price to close"},
    "roll.new_strike": {"fa": "قیمت اعمال تازه", "en": "New strike"},
    "roll.new_days": {"fa": "روز تا سررسید تازه", "en": "New days to expiry"},
    "roll.new_price": {"fa": "پرمیوم تازه", "en": "New premium"},
    "roll.fill_model": {"fa": "پرمیوم تازه با مدل", "en": "Model premium for the new leg"},
    "roll.close_cash": {"fa": "بستن پایهٔ فعلی", "en": "Closing the current leg"},
    "roll.open_cash": {"fa": "باز کردن پایهٔ تازه", "en": "Opening the new leg"},
    "roll.fees": {"fa": "کارمزد دو معامله", "en": "Fees for both trades"},
    "roll.net": {"fa": "خالص رول", "en": "Net of the roll"},
    "roll.total": {"fa": "خالص پرمیوم کل هر سهم", "en": "Total net premium per unit"},
    "roll.be": {"fa": "نقطهٔ سربه‌سر تازه", "en": "New breakeven"},
})

# نام الگوهای تازه
STRINGS.update(_per_market("preset.", {
    "call_calendar": "کلندر کال (تقویمی)", "put_calendar": "کلندر پوت (تقویمی)",
    "call_diagonal": "دیاگونال کال (قطری)", "put_diagonal": "دیاگونال پوت (قطری)"}, {
    "call_calendar": "Call calendar", "put_calendar": "Put calendar",
    "call_diagonal": "Call diagonal", "put_diagonal": "Put diagonal"}))
