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


# --- صفحه‌کلید نرم‌افزاری
# پنجرهٔ Briefcase لبه‌به‌لبه است (EdgeToEdge.enable)، پس باز شدن صفحه‌کلید پنجره را کوچک
# نمی‌کند؛ BottomNavigationView متریال هم فاصلهٔ پایین را به اندازهٔ صفحه‌کلید به خودش می‌داد
# و جای محتوا به نواری ۵۰ پیکسلی می‌رسید. اینجا حاشیهٔ پایین محتوا را خودمان برابر صفحه‌کلید
# (یا نوار سیستم) می‌کنیم و insets را مصرف‌شده برمی‌گردانیم تا نوار پایین چیزی اضافه نکند.
_KEEP = []


def _runnable(fn):
    from toga_android.libs.events import PythonRunnable
    r = PythonRunnable(fn)
    _KEEP.append(r)
    del _KEEP[:-64]
    return r


def install_ime_handling(nav_view, on_ime) -> bool:
    """on_ime(True/False) هنگام باز و بسته شدن صفحه‌کلید (روی رشتهٔ رابط) صدا زده می‌شود."""
    if not is_android():
        return False
    try:
        from android import R
        from android.view import WindowManager
        from androidx.core.view import OnApplyWindowInsetsListener, ViewCompat, WindowInsetsCompat
        from java import dynamic_proxy

        act = activity()
        act.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        content = act.findViewById(R.id.content)
        parent = content.getParent()
        status_bg = None
        for i in range(parent.getChildCount()):
            c = parent.getChildAt(i)
            if not c.equals(content) and str(c.getClass().getName()) == "android.view.View":
                status_bg = c
        state = {"ime": None}

        class Insets(dynamic_proxy(OnApplyWindowInsetsListener)):
            def onApplyWindowInsets(self, v, insets):
                try:
                    T = WindowInsetsCompat.Type
                    sb = insets.getInsets(T.systemBars() | T.displayCutout())
                    ime = insets.getInsets(T.ime())
                    bottom = max(sb.bottom, ime.bottom)
                    lp = v.getLayoutParams()
                    if (lp.leftMargin, lp.topMargin, lp.rightMargin, lp.bottomMargin) != (
                            sb.left, sb.top, sb.right, bottom):
                        lp.setMargins(sb.left, sb.top, sb.right, bottom)
                        v.setLayoutParams(lp)
                    if status_bg is not None:
                        slp = status_bg.getLayoutParams()
                        if slp.height != sb.top:
                            slp.height = sb.top
                            slp.setMargins(sb.left, 0, sb.right, 0)
                            status_bg.setLayoutParams(slp)
                    visible = bool(insets.isVisible(T.ime())) or ime.bottom > sb.bottom
                    if visible != state["ime"]:
                        state["ime"] = visible
                        v.post(_runnable(lambda vis=visible: on_ime(vis)))
                except Exception:  # noqa: BLE001
                    traceback_print()
                return WindowInsetsCompat.CONSUMED

        class NoPad(dynamic_proxy(OnApplyWindowInsetsListener)):
            def onApplyWindowInsets(self, v, insets):
                if v.getPaddingBottom() != 0:
                    v.setPadding(v.getPaddingLeft(), v.getPaddingTop(), v.getPaddingRight(), 0)
                return insets

        a, b = Insets(), NoPad()
        _KEEP.extend([a, b])
        ViewCompat.setOnApplyWindowInsetsListener(content, a)
        if nav_view is not None:
            ViewCompat.setOnApplyWindowInsetsListener(nav_view, b)
            nav_view.setPadding(nav_view.getPaddingLeft(), nav_view.getPaddingTop(),
                                nav_view.getPaddingRight(), 0)
        ViewCompat.requestApplyInsets(content)
        return True
    except Exception:  # noqa: BLE001
        traceback_print()
        return False


def set_visible(native_view, visible: bool) -> None:
    try:
        from android.view import View
        want = View.VISIBLE if visible else View.GONE
        if native_view.getVisibility() != want:
            native_view.setVisibility(want)
    except Exception:  # noqa: BLE001
        traceback_print()


def reveal_focus(delay_ms: int = 180, below_dp: int = 96) -> None:
    """خانهٔ ورودیِ فعال (و کمی زیر آن) را درون ناحیهٔ لغزنده به دید می‌آورد."""
    if not is_android():
        return
    try:
        act = activity()
        v = act.getCurrentFocus()
        if v is None:
            return
        density = act.getResources().getDisplayMetrics().density

        def go():
            try:
                from android.graphics import Rect
                f = act.getCurrentFocus()
                if f is not None:
                    f.requestRectangleOnScreen(Rect(0, -int(24 * density), f.getWidth(),
                                                    f.getHeight() + int(below_dp * density)), False)
            except Exception:  # noqa: BLE001
                traceback_print()
        v.postDelayed(_runnable(go), delay_ms)
    except Exception:  # noqa: BLE001
        traceback_print()


def clear_focus() -> None:
    """پس از بسته شدن صفحه‌کلید، مکان‌نما و دستگیره‌های انتخاب متن روی صفحه نمانند."""
    if not is_android():
        return
    try:
        from android.os import Build
        if Build.VERSION.SDK_INT < 28:
            return
        v = activity().getCurrentFocus()
        if v is not None:
            v.clearFocus()
    except Exception:  # noqa: BLE001
        traceback_print()


def chain_inputs(widgets) -> None:
    """دکمهٔ «بعدی» صفحه‌کلید به خانهٔ بعدی می‌رود و در آخرین خانه «تمام» صفحه‌کلید را می‌بندد."""
    if not is_android():
        return
    try:
        from android.view import View
        from android.view.inputmethod import EditorInfo
        natives = [w._impl.native for w in widgets]
        for n in natives:
            if n.getId() == View.NO_ID:
                n.setId(View.generateViewId())
        for i, n in enumerate(natives):
            last = i == len(natives) - 1
            n.setImeOptions((EditorInfo.IME_ACTION_DONE if last else EditorInfo.IME_ACTION_NEXT)
                            | EditorInfo.IME_FLAG_NO_EXTRACT_UI)
            if not last:
                n.setNextFocusForwardId(natives[i + 1].getId())
                n.setNextFocusDownId(natives[i + 1].getId())
    except Exception:  # noqa: BLE001
        traceback_print()


def keep_tabs_attached(tabs) -> bool:
    """Toga با هر عوض شدن زبانه ظرف صفحهٔ قبلی را از درخت نما جدا و صفحهٔ تازه را دوباره
    وصل می‌کند (اندروید همهٔ نماهای آن را از نو اندازه می‌گیرد). اینجا هر صفحه یک بار وصل
    می‌شود و پس از آن فقط پیدا/پنهان (VISIBLE/GONE) می‌شود."""
    if not is_android():
        return False
    try:
        from android.view import View
        impl = tabs._impl

        def set_current_tab_index(index, programmatic=True):
            if index >= impl.max_items:
                return
            option = impl.options[index]
            w = option.widget
            for o in impl.options:
                ow = o.widget
                if ow is not w and ow.container is impl and ow.native_toplevel.getVisibility() != View.GONE:
                    ow.native_toplevel.setVisibility(View.GONE)
            if w.container is impl:
                impl.content = w
                if w.native_toplevel.getVisibility() != View.VISIBLE:
                    w.native_toplevel.setVisibility(View.VISIBLE)
            else:
                impl.content = w
                w.container = impl
            w.interface.refresh()
            if programmatic and option.menu_item is not None:
                option.menu_item.setChecked(True)
            impl.interface.on_select()
        impl.set_current_tab_index = set_current_tab_index
        return True
    except Exception:  # noqa: BLE001
        traceback_print()
        return False


def copy_text(label: str, text: str) -> bool:
    """متن را در کلیپ‌بورد اندروید می‌گذارد."""
    if not is_android():
        return False
    try:
        from android.content import ClipData, Context
        cm = activity().getSystemService(Context.CLIPBOARD_SERVICE)
        cm.setPrimaryClip(ClipData.newPlainText(label, text))
        return True
    except Exception:  # noqa: BLE001
        traceback_print()
        return False
