Pargar (پرگار) for Android 0.5.1: typing with the keyboard open and switching market, currency or language are now smooth.

**Install / update:** download `Pargar-0.5.1-android.apk` on the phone and open it; it installs over 0.5.0 and keeps your journal and settings. Android 7.0+ (API 24), 64-bit ARM or x86_64. No permissions requested, not even internet.

**Fixed**
- **Keyboard covering the screen.** Tapping a number field no longer pushes the tab bar up over the page and squeezes the form into a thin strip. While the keyboard is open the tab bar and the market/currency pickers step aside, the page fills the space above the keyboard and the field you are typing in (plus a little below it) is scrolled into view. The stray text-selection handle over the tab bar is gone, and the extra gap under the tab bar is removed.
- **Next / Done on the keyboard.** Number fields use the numeric keyboard; *Next* jumps to the next field and *Done* on the last one closes the keyboard. Leaving a field or closing the keyboard recalculates right away.
- **Freeze when switching market, currency or language** (1–1.5 s on the test emulator). The app no longer rebuilds all five tabs and the header on every switch: the header and tab bar stay in place and only their labels change, the open tab is rebuilt after the picker has closed, and the other tabs are built the first time you open them (or quietly when the app is idle, never while you type).

Everything else is as in 0.5.0: ten markets, 13 display currencies, calculator, strategy builder, margin, fees and trade journal, fully offline.

**Not yet on Android:** Tools page (IV rank, HV, sizing, parity, roll…), P&L matrix, saved strategies, CSV import.

**Signing:** signed with the public sideload key in `android/signing` (not a secret; it only keeps updates installable over earlier versions). Not a Play Store or developer-identity signature.
