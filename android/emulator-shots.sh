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
adb install -r "$APK" || exit 1
adb shell dumpsys package "$APP_ID" | grep -E "versionName|minSdk|targetSdk" | head -5
# مجوز اینترنت نباید باشد
adb shell dumpsys package "$APP_ID" | grep -i "android.permission.INTERNET" && echo "WARNING: INTERNET permission present"

wait_ready() {
  for i in $(seq 1 120); do
    if adb logcat -d -s python.stdout:I | grep -q "PARGAR_READY"; then return 0; fi
    sleep 1
  done
  echo "app did not report ready"; return 1
}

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
  adb logcat -d -s python.stdout:I | grep PARGAR_BENCH | tee -a "$OUT/typing-bench.txt"
}
bench "lang=en;market=us;ccy=native;page=strategy;preset=iron_condor;bench=spot:102.5"
bench "lang=en;market=us;ccy=native;page=calc;bench=spot:105.25"
bench "lang=fa;market=tse;ccy=native;page=strategy;preset=iron_condor;bench=spot:10500"
adb shell cmd uimode night yes
shot pargar-android-7-fa-dark-strategy "lang=fa;market=tse;ccy=native;page=strategy;preset=long_straddle;whatif=5,0,0;focus=chart"
adb shell cmd uimode night no
rm -f "$OUT/warmup.png"
ls -la "$OUT"
