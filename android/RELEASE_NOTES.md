First Android build of Pargar (پرگار): the same offline calculation core as the desktop app (v0.4.2) with a phone-first interface built with BeeWare Toga.

**Install:** download `Pargar-0.5.0-android.apk` on the phone and open it. Allow *Install unknown apps* for your browser/file manager when asked; Play Protect may warn because the app is not on Google Play (*More details → Install anyway*). Android 7.0+ (API 24), 64-bit ARM or x86_64. No permissions requested, not even internet.

**Included**
- Persian (default, right-to-left, Shamsi dates) and English (left-to-right, Gregorian); switch with the button in the top bar.
- All ten markets and their products (Tehran TSE/IFB, US, Eurex, London ICE, ASX, JPX, HKEX, NSE, Montréal, crypto).
- 13 display currencies with a "Today's rate" field on Calculator, Strategy and Margin; direct pair rates (e.g. 1 EUR = … IRR) and USD rates on the Fees page, same logic as desktop 0.4.2.
- Calculator: theoretical price (Black-Scholes or American binomial), Greeks, implied volatility from market price, breakevens with all costs.
- Strategy builder: 23 presets, editable legs (per-leg expiry/IV), payoff chart, what-if sliders, summary, probability of profit, position Greeks, send to journal.
- Margin (Tehran formula, Reg T style, crypto approximation, covered and spreads), fees with editable, saved fee settings.
- Trade journal in the app's private SQLite database, positions and realized P&L, CSV export through the Android share sheet.
- Dark mode follows the system.
- Typing stays smooth: results and the chart are recalculated a quarter second after you stop typing, and rates, fees and margin coefficients are saved then, not on every key.

**Not yet on Android:** Tools page (IV rank, HV, sizing, parity, roll…), P&L matrix, saved strategies, CSV import.

**Signing:** signed with the public sideload key in `android/signing` (not a secret; it only keeps updates installable over this version). Not a Play Store or developer-identity signature.
