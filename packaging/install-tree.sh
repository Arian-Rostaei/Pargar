#!/bin/sh
# نصب فایل‌های پرگار در یک ریشهٔ دلخواه: install-tree.sh <DESTDIR> [PREFIX]
# برای ساخت بسته‌های deb، rpm و PKGBUILD مشترک است.
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$1"
PREFIX="${2:-/usr}"
APP=io.github.Arian_Rostaei.Pargar
install -Dm755 "$SRC/bin/pargar" "$DEST$PREFIX/bin/pargar"
mkdir -p "$DEST$PREFIX/share/pargar"
( cd "$SRC" && find pargar \( -name '*.py' -o -name '*.ttf' -o -name 'OFL.txt' \) -exec install -Dm644 {} "$DEST$PREFIX/share/pargar/{}" \; )
install -Dm644 "$SRC/data/$APP.desktop" "$DEST$PREFIX/share/applications/$APP.desktop"
install -Dm644 "$SRC/data/$APP.metainfo.xml" "$DEST$PREFIX/share/metainfo/$APP.metainfo.xml"
install -Dm644 "$SRC/data/icons/$APP.svg" "$DEST$PREFIX/share/icons/hicolor/scalable/apps/$APP.svg"
install -Dm644 "$SRC/LICENSE" "$DEST$PREFIX/share/licenses/pargar/LICENSE"
