"""کارهای وابسته به اندروید (Chaquopy). روی رایانه (پشتیبان آزمایشی Toga) بی‌اثرند."""
from __future__ import annotations

import os

import toga

# باید با android:authorities در AndroidManifest (bundle_identifier + ".fileprovider") یکی باشد
FILE_PROVIDER = "io.github.Arian-Rostaei.pargar-mobile.fileprovider"


def is_android() -> bool:
    return toga.platform.current_platform == "android"


def activity():
    try:
        return toga.App.app._impl.native
    except AttributeError:
        return None


def force_ltr_layout() -> None:
    """جای ویجت‌ها را خود Toga حساب می‌کند و در چیدمان راست‌به‌چپ اندروید (گوشی فارسی)
    همه به لبهٔ راست می‌چسبیدند؛ پس چیدمان پنجره همیشه چپ‌به‌راست است و راست‌به‌چپ بودن
    متن و ترتیب ردیف‌ها را خود برنامه (Pack.text_direction) انجام می‌دهد."""
    if not is_android():
        return
    try:
        from android.view import View
        activity().getWindow().getDecorView().setLayoutDirection(View.LAYOUT_DIRECTION_LTR)
    except Exception:  # noqa: BLE001
        pass


def dark_mode() -> bool:
    if not is_android():
        return os.environ.get("PARGAR_DARK") == "1"
    try:
        from android.content.res import Configuration
        cfg = activity().getResources().getConfiguration()
        return (cfg.uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
    except Exception:  # noqa: BLE001
        return False


_SCREEN_W = None


def screen_width_dp() -> float:
    """پهنای صفحه به dp (همان واحد پیکسل Toga در اندروید)؛ روی رایانه ۴۱۱."""
    global _SCREEN_W
    if _SCREEN_W is None:
        _SCREEN_W = 411.0
        if is_android():
            try:
                dm = activity().getResources().getDisplayMetrics()
                _SCREEN_W = dm.widthPixels / dm.density
            except Exception:  # noqa: BLE001
                pass
    return _SCREEN_W


def numeric_input(widget) -> None:
    """صفحه‌کلید عددی (با ممیز و منفی) برای خانه‌های عددی."""
    if not is_android():
        return
    try:
        from android.text import InputType
        widget._impl.native.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL
                                         | InputType.TYPE_NUMBER_FLAG_SIGNED)
    except Exception:  # noqa: BLE001
        pass


def set_error(widget, message: str | None) -> None:
    """نشانهٔ خطای خود اندروید روی خانهٔ ورودی."""
    try:
        native = widget._impl.native
        native.setError(message if message else None)
    except Exception:  # noqa: BLE001
        pass


def launch_extra(name: str) -> str | None:
    """مقدار یک extra رشته‌ای در Intent شروع برنامه (برای عکس‌گیری خودکار در CI)."""
    if not is_android():
        return os.environ.get(name.upper())
    try:
        intent = activity().getIntent()
        v = intent.getStringExtra(name) if intent is not None else None
        return str(v) if v is not None else None
    except Exception:  # noqa: BLE001
        return None


def share_file(filename: str, text: str, mime: str, title: str) -> str:
    """فایل را در پوشهٔ موقت برنامه می‌نویسد و صفحهٔ «اشتراک‌گذاری» اندروید را باز می‌کند.
    مسیر فایل را برمی‌گرداند. روی رایانه فقط فایل را در پوشهٔ داده می‌نویسد."""
    if not is_android():
        path = os.path.join(str(toga.App.app.paths.data), filename)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return path
    from android.content import Intent
    from androidx.core.content import FileProvider
    from java.io import File

    act = activity()
    folder = File(act.getCacheDir(), "shared")
    folder.mkdirs()
    out = File(folder, filename)
    with open(out.getAbsolutePath(), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    uri = FileProvider.getUriForFile(act, FILE_PROVIDER, out)
    intent = Intent(Intent.ACTION_SEND)
    intent.setType(mime)
    intent.putExtra(Intent.EXTRA_STREAM, uri)
    intent.putExtra(Intent.EXTRA_SUBJECT, filename)
    intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    act.startActivity(Intent.createChooser(intent, title))
    return str(out.getAbsolutePath())


_FC_CLS = None


def after_frame(cb) -> None:
    """cb را در آغاز فریم بعدی صفحه اجرا می‌کند (Choreographer)؛ روی رایانه بی‌درنگ."""
    global _FC_CLS
    if not is_android():
        cb()
        return
    try:
        from android.view import Choreographer
        from java import dynamic_proxy
        if _FC_CLS is None:
            class _FC(dynamic_proxy(Choreographer.FrameCallback)):
                def __init__(self, fn):
                    super().__init__()
                    self.fn = fn

                def doFrame(self, _nanos):
                    self.fn()
            _FC_CLS = _FC
        Choreographer.getInstance().postFrameCallback(_FC_CLS(cb))
    except Exception:  # noqa: BLE001
        cb()


def screen_center(widget) -> tuple[int, int] | None:
    """مرکز ویجت روی صفحه به پیکسل (برای adb input tap در CI)."""
    if not is_android():
        return None
    try:
        from java import jarray, jint
        v = widget._impl.native
        loc = jarray(jint)([0, 0])
        v.getLocationOnScreen(loc)
        return int(loc[0] + v.getWidth() / 2), int(loc[1] + v.getHeight() / 2)
    except Exception:  # noqa: BLE001
        traceback_print()
        return None


def traceback_print():
    import traceback
    traceback.print_exc()
