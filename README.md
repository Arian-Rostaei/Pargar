<div dir="rtl">

# پرگار

<img src="data/icons/io.github.Arian_Rostaei.Pargar.svg" width="96" align="left">

ابزار آفلاین برای لینوکس، ویندوز و مک برای محاسبه و حساب‌وکتاب **اختیار معامله (آپشن) در بورس تهران و فرابورس**. همهٔ قیمت‌ها به ریال و تاریخ‌ها شمسی است و هیچ داده‌ای از کامپیوترتان بیرون نمی‌رود.

## تصویرها

| استراتژی | دفتر معاملات |
| --- | --- |
| ![استراتژی](docs/2-strategy.png) | ![دفتر معاملات](docs/3-journal.png) |
| ![ماشین‌حساب](docs/1b-calc-iv.png) | ![وجه تضمین](docs/4-margin.png) |

<p align="center"><img src="docs/6-narrow.png" width="260" alt="نمای موبایل"></p>

این تصویرها را خود گیت‌هاب در هر بار ساخت از برنامهٔ واقعی می‌گیرد.

## امکانات

| بخش | چه می‌کند |
| --- | --- |
| ماشین‌حساب | قیمت نظری بلک‌شولز، ارزش ذاتی و زمانی، یونانی‌ها (دلتا، گاما، تتای روزانه، وگا، رو)، نوسان ضمنی از قیمت بازار و نقطهٔ سربه‌سر خریدار و فروشنده |
| استراتژی | ساخت استراتژی چندپایه (کال، پوت، سهم) با ۱۹ الگوی آماده (از جمله آیرون کاندور، کالر و ریشیو اسپرد)، نمودار سود و زیان در سررسید و امروز با نوار حرکت مورد انتظار، بیشترین سود و زیان، نسبت سود به زیان، نقاط سربه‌سر و یونانی‌های کل |
| ماتریس سود و زیان | جدول رنگی سود و زیان در قیمت‌های مختلف سهم پایه (گام ۲، ۵ یا ۱۰ درصد) و روزهای مختلف تا سررسید با تاریخ شمسی؛ خروجی CSV |
| آمار احتمالاتی | احتمال سود در سررسید، سود و زیان مورد انتظار و حرکت مورد انتظار یک انحراف معیار (با فرض توزیع لگ‌نرمال) |
| دفتر معاملات | ثبت خرید و فروش، انقضا و اعمال؛ موقعیت‌های باز با میانگین قیمت، سود و زیان محقق‌شده پس از کارمزد، خروجی CSV |
| وجه تضمین | فرمول ماشین‌حساب بورس تهران (V1 + V2) با گرد کردن درست و حداقل وجه تضمین؛ ضرایب قابل تغییر |
| کارمزد | کارمزد معامله، کارمزد اعمال، مالیات تسویهٔ فیزیکی و نقطهٔ سربه‌سر پس از هزینه‌ها |

## فونت

رابط برنامه با فونت [وزیرمتن](https://github.com/rastikerdar/vazirmatn) اثر صابر راستی‌کردار نمایش داده می‌شود که با مجوز SIL Open Font License همراه برنامه آمده است.

## نصب

### دبیان و اوبونتو (۲۴.۰۴ به بالا)

فایل `pargar_*_all.deb` را از [Releases](https://github.com/Arian-Rostaei/Pargar/releases) بگیرید:

```bash
sudo apt install ./pargar_0.2.0_all.deb
```

### فدورا

```bash
sudo dnf install ./pargar-0.2.0-1.fc45.noarch.rpm
```

### آرچ

```bash
git clone https://github.com/Arian-Rostaei/Pargar.git
cd Pargar/packaging/aur && makepkg -si
```

### فلت‌پک (هر توزیع لینوکس، با به‌روزرسانی خودکار)

```bash
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak remote-add --user --if-not-exists --no-gpg-verify pargar https://arian-rostaei.github.io/Pargar/repo
flatpak install --user pargar io.github.Arian_Rostaei.Pargar
```

### ویندوز

فایل `Pargar-windows-x64.zip` را از بخش Releases دانلود کنید، از حالت فشرده دربیاورید و `Pargar.exe` را اجرا کنید. نصب لازم نیست. ویندوز ممکن است بار اول هشدار SmartScreen بدهد، چون فایل امضای دیجیتال ندارد؛ «More info» و بعد «Run anyway» را بزنید.

### مک (اپل سیلیکون)

فایل `Pargar-macos-arm64.zip` را از Releases بگیرید، باز کنید و `Pargar.app` را به Applications بکشید. چون برنامه امضای اپل ندارد، بار اول روی آن راست‌کلیک کنید و «Open» را بزنید (یا در ترمینال: `xattr -dr com.apple.quarantine /Applications/Pargar.app`).

### اجرای مستقیم از کد

نیاز: پایتون ۳، GTK 4.14 به بالا و libadwaita 1.5 به بالا.

```bash
# آرچ
sudo pacman -S python-gobject gtk4 libadwaita
# دبیان و اوبونتو ۲۴.۰۴ به بالا
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
# فدورا
sudo dnf install python3-gobject gtk4 libadwaita

git clone https://github.com/Arian-Rostaei/pargar.git
cd pargar && ./bin/pargar
```

## مبنای محاسبه‌ها

- **کارمزد معامله**: بورس تهران ۰٫۱۰۳٪ خرید و فروش؛ فرابورس ۰٫۱۰۲٪ خرید و ۰٫۱۰۳٪ فروش (جدول آبان ۱۴۰۵)، با سقف ۲۰۰ میلیون ریال برای هر جزء.
- **کارمزد اعمال**: ۰٫۰۵٪ ارزش اعمال برای هر دو طرف. **مالیات تسویهٔ فیزیکی**: ۰٫۵٪ ارزش اعمال برای طرف تحویل‌دهندهٔ سهم (فروشندهٔ کال و خریدار پوت)؛ برای صندوق‌ها صفر.
- **وجه تضمین**: `V1 = (⌊max(I1, I2) ÷ C⌋ + 1) × C` و `V2 = P × size`؛ پیش‌فرض A=۲۰٪، B=۱۰٪، C=۱۰٬۰۰۰ ریال، حداقل ۷۰٪.
- **بلک‌شولز**: اختیار اروپایی بدون سود نقدی، سال ۳۶۵ روزه؛ نرخ بهرهٔ پیش‌فرض ۳۰٪.
- **دفتر معاملات**: روش میانگین موزون؛ کارمزد باز کردن به بهای موقعیت و کارمزد بستن به درآمد بستن حساب می‌شود.

نرخ‌ها و ضرایب ممکن است عوض شوند. پیش از سفارش واقعی، عدد سامانهٔ کارگزاری و اطلاعیهٔ همان نماد را ببینید. این برنامه پیشنهاد خرید یا فروش نیست.

دادهٔ دفتر معاملات در `~/.local/share/pargar/journal.db` (یا در فلت‌پک `~/.var/app/io.github.Arian_Rostaei.Pargar/data/pargar/`) ذخیره می‌شود.

## توسعه

```bash
python3 -m pytest -q tests                  # آزمون‌های هسته
xvfb-run -a python3 tests/smoke_ui.py shots  # آزمون رابط و عکس صفحه‌ها
flatpak-builder --user --install --force-clean build io.github.Arian_Rostaei.Pargar.yml
```

هستهٔ محاسباتی (`pargar/core`) به رابط کاربری وابسته نیست و جدا آزمون می‌شود.

## مجوز

[GPL-3.0-or-later](LICENSE)

</div>
