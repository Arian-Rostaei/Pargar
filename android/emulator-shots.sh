#!/bin/bash
# نصب APK در شبیه‌ساز، اجرای چند حالت نمایشی و گرفتن عکس صفحه (برای CI).
# کاربرد: emulator-shots.sh path/to/app.apk out_dir
set -u
APK="$1"
OUT="$2"
APP_ID="${APP_ID:-io.github.Arian_Rostaei.Pargar}"
ACT="$APP_ID/org.beeware.android.MainActivity"
mkdir -p "$OUT"
adb wait-for-device
# پنجرهٔ «Pixel Launcher isn't responding» شبیه‌ساز کند CI نباید روی عکس‌ها بیفتد
adb shell settings put secure anr_show_background 0
adb shell settings put global hide_error_dialogs 1

wait_ready() {
  for i in $(seq 1 120); do
    if adb logcat -d -s python.stdout:I | grep -q "PARGAR_READY"; then return 0; fi
    sleep 1
  done
  echo "app did not report ready"; return 1
}

# سنجش نسخهٔ پیشین با همان سناریو (برای مقایسهٔ پیش/پس)؛ سپس نسخهٔ تازه روی آن نصب می‌شود
if [ -n "${BEFORE_APK:-}" ] && [ -f "$BEFORE_APK" ]; then
  adb install -r "$BEFORE_APK" && {
    for spec in "lang=fa" \
      "lang=fa;market=tse;ccy=native;page=calc;switch=tab:strategy,tab:margin,tab:fees,tab:journal,tab:calc,tab:strategy,tab:journal" \
      "lang=en;market=us;ccy=native;page=strategy;preset=iron_condor;bench=spot:102.5"; do
      adb shell am force-stop "$APP_ID"; adb logcat -c
      adb shell am start -W -n "$ACT" --es pargar_demo "'$spec'"
      wait_ready
      adb logcat -d -s python.stdout:I | grep -E "PARGAR_BENCH|PARGAR_SWITCH" | tee -a "$OUT/before-bench.txt"
    done
  }
fi
adb install -r "$APK" || exit 1
adb shell dumpsys package "$APP_ID" | grep -E "versionName|minSdk|targetSdk" | head -5
# مجوز اینترنت نباید باشد
adb shell dumpsys package "$APP_ID" | grep -i "android.permission.INTERNET" && echo "WARNING: INTERNET permission present"

shot() {
  local name="$1" spec="$2"
  adb shell am force-stop "$APP_ID"
  adb logcat -c
  adb shell am start -W -n "$ACT" --es pargar_demo "'$spec'"
  wait_ready
  sleep 4
  adb exec-out screencap -p > "$OUT/$name.png"
  adb logcat -d > "$OUT/$name.log"
  grep -E "python.stderr|Traceback|Error" "$OUT/$name.log" | head -20
  echo "shot $name: $(stat -c %s "$OUT/$name.png") bytes"
}

adb shell cmd uimode night no
# نخستین اجرا کتابخانهٔ پایتون را باز می‌کند و کندتر است
shot warmup "lang=fa"

# آزمون سرعت درون‌برنامه‌ای (همان دکمهٔ صفحهٔ «عیب‌یابی سرعت») و عکس آن صفحه
perf_shot() {
  shot "$1" "$2"
  adb logcat -d -s python.stdout:I | sed -n '/PARGAR_PERF_REPORT/,$p' | sed 's/^.*python.stdout: //' > "$OUT/$1.txt"
  adb logcat -d -s python.stdout:I | grep -o "PARGAR_PERF .*" >> "$OUT/perf-events.txt"
  adb logcat -d -s python.stdout:I | grep -o "PARGAR_PROF .*" >> "$OUT/profile.txt"
  cat "$OUT/$1.txt"
}
perf_shot pargar-android-12-en-performance "lang=en;market=tse;ccy=native;page=calc;profile=fees;perf=1"
if [ "${PERF_ONLY:-0}" = "1" ]; then
  perf_shot pargar-android-13-fa-performance "lang=fa;market=us;ccy=native;page=strategy;preset=iron_condor;perf=1"
  bench() {
    adb shell am force-stop "$APP_ID"; adb logcat -c
    adb shell am start -W -n "$ACT" --es pargar_demo "'$1'"
    wait_ready
    adb logcat -d -s python.stdout:I | grep -E "PARGAR_BENCH|PARGAR_SWITCH" | tee -a "$OUT/typing-bench.txt"
  }
  bench "lang=fa;market=tse;ccy=native;page=calc;switch=tab:strategy,tab:margin,tab:fees,tab:journal,tab:calc,tab:strategy,market:us,tab:calc"
  bench "lang=en;market=us;ccy=native;page=strategy;preset=iron_condor;bench=spot:102.5"
  rm -f "$OUT/warmup.png"
  ls -la "$OUT"
  exit 0
fi
shot pargar-android-1-fa-tehran-calc "lang=fa;market=tse;ccy=native;page=calc"
shot pargar-android-2-fa-tehran-calc-results "lang=fa;market=tse;ccy=native;page=calc;focus=results"
shot pargar-android-3-en-us-strategy-chart "lang=en;market=us;ccy=native;page=strategy;preset=iron_condor;focus=chart"
shot pargar-android-4-fa-frankfurt-rial-rate "lang=fa;market=eurex;product=stock;ccy=IRR;page=calc;rate=EUR/IRR:1350000;focus=fx"
shot pargar-android-5-en-margin "lang=en;market=eurex;product=odax;ccy=native;page=margin;focus=results"
shot pargar-android-6-fa-journal "lang=fa;market=tse;ccy=native;page=journal"
# سنجش تأخیر تایپ (کلید به کلید) در استراتژی چهارپایهٔ آمریکایی و ماشین‌حساب آمریکایی
bench() {
  adb shell am force-stop "$APP_ID"
  adb logcat -c
  adb shell am start -W -n "$ACT" --es pargar_demo "'$1'"
  wait_ready
  adb logcat -d -s python.stdout:I | grep -E "PARGAR_BENCH|PARGAR_SWITCH" | tee -a "$OUT/typing-bench.txt"
}
bench "lang=en;market=us;ccy=native;page=strategy;preset=iron_condor;bench=spot:102.5"
bench "lang=en;market=us;ccy=native;page=calc;bench=spot:105.25"
bench "lang=fa;market=tse;ccy=native;page=strategy;preset=iron_condor;bench=spot:10500"
# صفحه‌کلید نرم‌افزاری حتی با صفحه‌کلید سخت‌افزاری شبیه‌ساز نشان داده شود
adb shell settings put secure show_ime_with_hard_keyboard 1
# پنجرهٔ «Pixel Launcher isn't responding» شبیه‌ساز کند CI نباید جلوی زدن روی خانه را بگیرد
adb shell settings put secure anr_show_background 0
ensure_front() {
  for i in 1 2 3 4 5; do
    if adb shell dumpsys window | grep -E "mCurrentFocus" | grep -q "$APP_ID"; then return 0; fi
    echo "focus is elsewhere, closing system dialogs"
    adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS > /dev/null
    sleep 2
  done
}
# عکس با صفحه‌کلید باز: برنامه جای خانه را می‌گوید، adb روی آن می‌زند
kbd_shot() {
  local name="$1" spec="$2"
  adb shell am force-stop "$APP_ID"
  adb logcat -c
  adb shell am start -W -n "$ACT" --es pargar_demo "'$spec'"
  wait_ready
  sleep 2
  local xy
  xy=$(adb logcat -d -s python.stdout:I | grep -o "PARGAR_TAP [0-9]* [0-9]*" | tail -1 | cut -d" " -f2,3)
  echo "tap at: $xy"
  ensure_front
  # برنامه تازه باز شده و هنوز لمسی نشده؛ یک لمس بی‌اثر روی نوار عنوان حالت لمسی را روشن می‌کند
  adb shell input tap 540 190
  sleep 1
  if [ -n "$xy" ]; then adb shell input tap $xy; fi
  sleep 3
  adb exec-out screencap -p > "$OUT/$name.png"
  adb shell dumpsys input_method | grep -E "mInputShown|mIsInputViewShown" | head -3
  adb logcat -d > "$OUT/$name.log"
  echo "shot $name: $(stat -c %s "$OUT/$name.png") bytes"
}
kbd_shot pargar-android-8-fa-calc-keyboard "lang=fa;market=tse;ccy=native;page=calc;tap=spot"
kbd_shot pargar-android-9-en-calc-keyboard "lang=en;market=us;ccy=native;page=calc;tap=strike"
# «بعدی» در صفحه‌کلید: پس از تایپ قیمت پایه و Enter، مکان‌نما باید در قیمت اعمال باشد
adb shell input text 12500
adb shell input keyevent KEYCODE_ENTER
sleep 2
adb exec-out screencap -p > "$OUT/pargar-android-11-en-calc-keyboard-next.png"
adb shell dumpsys window | grep -E "mCurrentFocus|mInputMethodTarget" | head -3
# سنجش زمان عوض کردن بازار، واحد پول و زبان
bench "lang=fa;market=tse;ccy=native;page=calc;switch=market:us,market:eurex,ccy:USD,ccy:IRR,lang:en,lang:fa,tab:strategy"
bench "lang=fa;market=tse;ccy=native;page=strategy;switch=market:us,ccy:IRR,lang:en,tab:calc"
# رفتن میان زبانه‌ها (پس از ساخته شدن همه در زمان بیکاری)
bench "lang=fa;market=tse;ccy=native;page=calc;switch=tab:strategy,tab:margin,tab:fees,tab:journal,tab:calc,tab:strategy,tab:journal"
grep PARGAR_SWITCH "$OUT/typing-bench.txt" > "$OUT/switch-bench.txt" || true
shot pargar-android-10-fa-after-switch "lang=fa;market=tse;ccy=native;page=calc;switch=market:us"
adb shell cmd uimode night yes
shot pargar-android-7-fa-dark-strategy "lang=fa;market=tse;ccy=native;page=strategy;preset=long_straddle;whatif=5,0,0;focus=chart"
adb shell cmd uimode night no
rm -f "$OUT/warmup.png"
ls -la "$OUT"
