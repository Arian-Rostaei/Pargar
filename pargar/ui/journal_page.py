"""دفتر معاملات: ثبت، موقعیت‌های باز، سود و زیان محقق‌شده و خروجی CSV."""
from __future__ import annotations

import datetime as dt

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from ..core import jalali  # noqa: E402
from ..core.journal import Trade  # noqa: E402
from .common import choice_row, fnum, frial, num_row, out_row, read, text_row  # noqa: E402
from .pages import KIND_KEYS, KINDS, MARKET_KEYS, MARKET_NAMES  # noqa: E402

ACTIONS = ["معامله", "منقضی شد (بی‌ارزش)", "اعمال شد"]
ACTION_KEYS = ["trade", "expire", "exercise"]


class JournalPage(Gtk.Box):
    def __init__(self, app_state, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app_state = app_state
        self.window = window
        self.page = Adw.PreferencesPage(vexpand=True)
        self.append(self.page)

        tg = Adw.PreferencesGroup(title="جمع‌بندی")
        bar = Gtk.Box(spacing=6)
        add = Gtk.Button(label="ثبت معامله")
        add.add_css_class("suggested-action")
        add.connect("clicked", lambda *_: self.add_dialog())
        exp = Gtk.Button(icon_name="document-save-symbolic", tooltip_text="خروجی CSV")
        exp.add_css_class("flat")
        exp.connect("clicked", lambda *_: self.export())
        bar.append(exp)
        bar.append(add)
        tg.set_header_suffix(bar)
        self.o_real = out_row("سود و زیان محقق‌شده (با کارمزد)")
        self.o_fees = out_row("جمع کارمزدها")
        self.o_open = out_row("موقعیت‌های باز")
        self.o_count = out_row("تعداد معاملات")
        for w in (self.o_real, self.o_fees, self.o_open, self.o_count):
            tg.add(w)
        self.page.add(tg)

        self.pos_group = Adw.PreferencesGroup(title="موقعیت‌ها")
        self.pos_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.pos_list.add_css_class("boxed-list")
        self.pos_group.add(self.pos_list)
        self.page.add(self.pos_group)

        self.tr_group = Adw.PreferencesGroup(title="معاملات")
        self.tr_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.tr_list.add_css_class("boxed-list")
        self.tr_group.add(self.tr_list)
        self.page.add(self.tr_group)
        self.reload()

    @property
    def j(self):
        return self.app_state.journal

    @staticmethod
    def _clear(lb):
        while (c := lb.get_first_child()) is not None:
            lb.remove(c)

    def reload(self):
        t = self.j.totals()
        self.o_real.value.set_label(frial(t["realized"], sign=True))
        self.o_fees.value.set_label(frial(t["fees"]))
        self.o_open.value.set_label(fnum(t["open_positions"]))
        self.o_count.value.set_label(fnum(t["trades"]))

        self._clear(self.pos_list)
        ps = self.j.positions()
        if not ps:
            self.pos_list.append(Adw.ActionRow(title="موقعیتی نیست"))
        for p in sorted(ps, key=lambda p: (p.net_qty == 0, p.symbol)):
            if p.net_qty:
                side = "خرید" if p.net_qty > 0 else "فروش (تعهدی)"
                sub = (f"{side} {fnum(abs(p.net_qty))} قرارداد · میانگین {fnum(p.avg_price, 1)} · "
                       f"محقق‌شده {frial(p.realized, sign=True)}")
            else:
                sub = f"بسته شده · سود و زیان {frial(p.realized, sign=True)}"
            row = Adw.ActionRow(title=p.symbol, subtitle=sub)
            if p.expiry:
                try:
                    row.add_suffix(Gtk.Label(label="سررسید " + jalali.fmt(dt.date.fromisoformat(p.expiry))))
                except ValueError:
                    pass
            self.pos_list.append(row)

        self._clear(self.tr_list)
        rows = self.j.trades()
        if not rows:
            self.tr_list.append(Adw.ActionRow(title="هنوز معامله‌ای ثبت نشده"))
        for r in reversed(rows):
            side = "خرید" if r["side"] == "buy" else "فروش"
            act = {"expire": " · منقضی", "exercise": " · اعمال"}.get(r["action"], "")
            d = jalali.fmt(dt.date.fromisoformat(r["date"]))
            row = Adw.ActionRow(
                title=f"{side} {r['symbol']}{act}",
                subtitle=(f"{d} · {fnum(r['qty'])} × {fnum(r['price'])} · "
                          f"کارمزد {fnum(r['fee'])}" + (f" · {r['note']}" if r["note"] else "")))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text="حذف")
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, tid=r["id"]: self.confirm_delete(tid))
            row.add_suffix(rm)
            self.tr_list.append(row)

    def confirm_delete(self, tid):
        dlg = Adw.AlertDialog(heading="حذف معامله؟", body="این معامله از دفتر پاک می‌شود.")
        dlg.add_response("cancel", "انصراف")
        dlg.add_response("del", "حذف")
        dlg.set_response_appearance("del", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(_d, resp):
            if resp == "del":
                self.j.delete(tid)
                self.reload()

        dlg.connect("response", done)
        dlg.present(self.window)

    def add_dialog(self):
        dlg = Adw.AlertDialog(heading="ثبت معامله", body="کارمزد خودکار حساب می‌شود؛ اگر عدد کارگزاری فرق داشت، آن را بنویسید.")
        grp = Adw.PreferencesGroup()
        date = text_row("تاریخ (شمسی)", jalali.today_str())
        symbol = text_row("نماد (مثلاً ضهرم1043)")
        kind = choice_row("نوع", KINDS)
        side = choice_row("سمت", ["خرید", "فروش"])
        action = choice_row("نوع ثبت", ACTIONS)
        qty = num_row("تعداد قرارداد", "1")
        price = num_row("قیمت هر سهم (ریال)", "")
        size = num_row("اندازهٔ قرارداد", "1000")
        strike = num_row("قیمت اعمال", "")
        expiry = text_row("سررسید (شمسی، اختیاری)")
        market = choice_row("بازار", MARKET_NAMES)
        fee = num_row("کارمزد (خالی = خودکار)", "")
        note = text_row("یادداشت")
        for w in (date, symbol, kind, side, action, qty, price, size, strike, expiry, market, fee, note):
            grp.add(w)
        sc = Gtk.ScrolledWindow(propagate_natural_height=True, max_content_height=420,
                                hscrollbar_policy=Gtk.PolicyType.NEVER)
        sc.set_child(grp)
        dlg.set_extra_child(sc)
        dlg.add_response("cancel", "انصراف")
        dlg.add_response("ok", "ثبت")
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(_d, resp):
            if resp != "ok":
                return
            try:
                act = ACTION_KEYS[action.get_selected()]
                t = Trade(
                    date=jalali.parse(date.get_text()),
                    symbol=symbol.get_text().strip(),
                    kind=KIND_KEYS[kind.get_selected()],
                    side="buy" if side.get_selected() == 0 else "sell",
                    qty=int(read(qty, minimum=1)),
                    price=0.0 if act == "expire" else read(price, minimum=0),
                    size=int(read(size, minimum=1)),
                    strike=read(strike, default=0.0, minimum=0),
                    expiry=jalali.parse(expiry.get_text()) if expiry.get_text().strip() else None,
                    market=MARKET_KEYS[market.get_selected()],
                    action=act,
                    note=note.get_text().strip(),
                    fee=read(fee, minimum=0) if fee.get_text().strip() else None,
                )
                self.j.add(t)
            except ValueError as e:
                msg = str(e) if str(e) and not str(e).startswith(("could not", "خالی")) else "یکی از ورودی‌ها نامعتبر است"
                self.window.toast(msg)
                return
            self.reload()
            self.window.toast("معامله ثبت شد")

        dlg.connect("response", done)
        dlg.present(self.window)

    def export(self):
        fd = Gtk.FileDialog(title="ذخیرهٔ خروجی", initial_name="pargar-trades.csv")

        def done(d, res):
            try:
                f = d.save_finish(res)
            except Exception:
                return
            if f is not None:
                self.j.export_csv(f.get_path())
                self.window.toast("خروجی ذخیره شد")

        fd.save(self.window, None, done)
