# انتشار در AUR

۱. در https://aur.archlinux.org حساب بسازید و کلید SSH عمومی‌تان را در تنظیمات حساب بگذارید.
۲. سپس:

```bash
git clone ssh://aur@aur.archlinux.org/pargar.git aur-pargar
cp PKGBUILD .SRCINFO aur-pargar/
cd aur-pargar
git add PKGBUILD .SRCINFO
git commit -m "Initial import: pargar 0.2.0"
git push
```

برای هر نسخهٔ تازه `pkgver` و `sha256sums` را عوض کنید و `.SRCINFO` را با `makepkg --printsrcinfo > .SRCINFO` بسازید.
