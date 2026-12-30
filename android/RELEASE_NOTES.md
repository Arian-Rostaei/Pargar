Pargar (پرگار) for Android 0.5.2: speed release. Switching tabs no longer shows a blank page, and results update without freezing the screen.

**Install / update:** download `Pargar-0.5.2-android.apk` on the phone and open it. It installs over 0.5.1 and keeps your journal and settings. Needs Android 7.0+ (API 24), 64-bit ARM or x86_64. It asks for no permissions, not even internet.

**Fixed**
- **Blank page for several seconds when switching tabs.** The cause was the UI toolkit: every small change (one result value, one added row) laid out the whole page again and moved every widget on it. The app built its results row by row, so one recalculation on the Strategy tab sent about 2,000 widget moves to Android. Now:
  - all changes in one step share a single layout;
  - widgets that didn't move are left alone, so a recalculation now moves 0 widgets instead of about 2,000;
  - pages use about 40% fewer widgets (a results table is now two text columns instead of a box and two labels per row);
  - each tab is built once. After the first screen appears, the other tabs are built in small pieces while the app is idle. Switching tabs only shows or hides a page that already exists, and nothing is rebuilt;
  - if a tab isn't ready yet, you see "Loading…" with a spinner instead of an empty page.
- **Calculations run in the background.** Pricing, Greeks, the payoff chart data and journal reads happen off the screen thread. Only the finished results are put on screen, in one batch.
- **Faster chart.** The chart uses a handful of drawing calls instead of hundreds: profit and loss areas are two shapes, lines are simplified, and the chart is redrawn once per update and only when the data changed.

**New: Performance screen** (main menu ⋮ → *Performance* / *عیب‌یابی سرعت*). It shows timings measured on your phone: app start, building each tab, tab switches, the last calculation (background + display), layout counts and device info. *Run speed test* opens every tab and recalculates it. *Copy as text* copies the report. Everything stays offline.

Everything else is the same as 0.5.1.

**Signing:** signed with the public sideload key in `android/signing`. That key is not a secret: it only lets updates install over earlier versions. It is not a Play Store or developer-identity signature.
