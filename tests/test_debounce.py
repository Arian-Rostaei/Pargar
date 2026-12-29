"""آزمون منطق تأخیر محاسبه هنگام تایپ (بی‌رابط)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pargar.debounce import Debouncer, flush_all  # noqa: E402


class FakeClock:
    """زمان‌بند ساختگی: زمان را دستی جلو می‌بریم."""

    def __init__(self):
        self.now = 0
        self.timers = {}
        self.next_id = 1

    def schedule(self, ms, fn):
        h = self.next_id
        self.next_id += 1
        self.timers[h] = (self.now + ms, fn)
        return h

    def cancel(self, h):
        self.timers.pop(h, None)

    def advance(self, ms):
        self.now += ms
        for h, (due, fn) in sorted(self.timers.items(), key=lambda x: x[1][0]):
            if due <= self.now and h in self.timers:
                del self.timers[h]
                fn()


def test_burst_of_keys_runs_once_after_pause():
    clk, calls = FakeClock(), []
    d = Debouncer(lambda: calls.append(clk.now), clk.schedule, clk.cancel, 250)
    for _ in range(8):           # هشت کلید با فاصلهٔ ۸۰ میلی‌ثانیه
        d.trigger()
        clk.advance(80)
    assert calls == []           # هنوز در حال تایپ
    assert d.pending
    clk.advance(169)             # آخرین کلید در ۵۶۰؛ موعد ۸۱۰
    assert calls == []
    clk.advance(1)
    assert len(calls) == 1       # یک محاسبه، ۲۵۰ میلی‌ثانیه پس از آخرین کلید
    assert calls[0] == 7 * 80 + 250
    assert not d.pending
    assert len(clk.timers) == 0  # زمان‌سنج‌های قبلی لغو شده‌اند


def test_separate_pauses_run_separately():
    clk, calls = FakeClock(), []
    d = Debouncer(lambda: calls.append(1), clk.schedule, clk.cancel, 250)
    d.trigger()
    clk.advance(300)
    d.trigger()
    clk.advance(300)
    assert len(calls) == 2


def test_flush_runs_now_and_only_once():
    clk, calls = FakeClock(), []
    d = Debouncer(lambda: calls.append(1), clk.schedule, clk.cancel, 250)
    d.flush()                    # چیزی در انتظار نیست
    assert calls == []
    d.trigger()
    d.flush()                    # مثلاً ترک خانه یا Enter
    assert calls == [1]
    clk.advance(1000)
    assert calls == [1]          # زمان‌سنج لغو شده بود


def test_cancel_and_flush_all():
    clk, calls = FakeClock(), []
    a = Debouncer(lambda: calls.append("a"), clk.schedule, clk.cancel)
    b = Debouncer(lambda: calls.append("b"), clk.schedule, clk.cancel)
    a.trigger()
    b.trigger()
    a.cancel()
    flush_all()                  # پیش از بستن برنامه
    assert calls == ["b"]
    clk.advance(1000)
    assert calls == ["b"]


def test_glib_style_return_value():
    clk = FakeClock()
    d = Debouncer(lambda: None, clk.schedule, clk.cancel)
    d.trigger()
    (_, fn), = clk.timers.values()
    assert fn() is False         # GLib.timeout_add نباید تکرار کند
