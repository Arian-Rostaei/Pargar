#!/bin/sh
# ساخت بستهٔ deb (معماری all): build-deb.sh <VERSION>
set -eu
VER="$1"
SRC="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(mktemp -d)"
chmod 755 "$ROOT"
"$SRC/packaging/install-tree.sh" "$ROOT" /usr
# مجوز در دبیان در /usr/share/doc می‌آید
mkdir -p "$ROOT/usr/share/doc/pargar"
mv "$ROOT/usr/share/licenses/pargar/LICENSE" "$ROOT/usr/share/doc/pargar/copyright"
rm -rf "$ROOT/usr/share/licenses"
mkdir -p "$ROOT/DEBIAN"
SIZE=$(du -sk "$ROOT/usr" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<CTRL
Package: pargar
Version: $VER
Section: misc
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0 (>= 4.14), gir1.2-adw-1 (>= 1.5)
Maintainer: Arian Rostaei <Arian-Rostaei@users.noreply.github.com>
Homepage: https://github.com/Arian-Rostaei/Pargar
Description: Options calculator and trade journal for the Tehran Stock Exchange
 Offline tool for Iranian stock options: Black-Scholes price, Greeks,
 implied volatility, strategy payoff chart, seller margin, fees and a
 trade journal with realized profit after fees. Persian interface.
CTRL
dpkg-deb --build --root-owner-group "$ROOT" "pargar_${VER}_all.deb"
rm -rf "$ROOT"
