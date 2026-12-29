"""دفتر معاملات: ثبت، موقعیت‌های باز، سود و زیان محقق‌شده و خروجی CSV."""
from __future__ import annotations

import datetime as dt

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from ..core.journal import Trade  # noqa: E402
from ..i18n import t  # noqa: E402
from .common import (CTX, action_row, bidi, ccy_name, choice_row, fdate, fmoney, fnum, fprice, fqty, num_row,  # noqa: E402
                     num_text, out_row, parse_date, rate_row_for_display, read, text_row, today_str, variant)
from .pages import EXCHANGE_KEYS, KIND_KEYS, exchange_names, kinds  # noqa: E402

ACTION_KEYS = ["trade", "expire", "exercise"]


class JournalPage(Gtk.Box):
    def __init__(self, app_state, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app_state = app_state
        self.window = window
        self.page = Adw.PreferencesPage(vexpand=True)
        self.append(self.page)

        self.key = app_state.market_key
        tg = Adw.PreferencesGroup(title=t("journal.summary"),
                                  description=t("journal.summary_desc", market=t("market." + self.key),
                                                ccy=ccy_name(CTX.display)))
        bar = Gtk.Box(spacing=6)
        add = Gtk.Button(label=t("journal.add"))
        add.add_css_class("suggested-action")
        add.connect("clicked", lambda *_: self.add_dialog())
        exp = Gtk.Button(icon_name="document-save-symbolic", tooltip_text=t("journal.export"))
        exp.add_css_class("flat")
        exp.connect("clicked", lambda *_: self.export())
        imp = Gtk.Button(icon_name="document-open-symbolic", tooltip_text=t("journal.import"))
        imp.add_css_class("flat")
        imp.connect("clicked", lambda *_: self.import_csv())
        bar.append(imp)
        bar.append(exp)
        bar.append(add)
        tg.set_header_suffix(bar)
        self.o_real = out_row(t("journal.realized"))
        self.o_fees = out_row(t("journal.fees"))
        self.o_open = out_row(t("journal.open"))
        self.o_count = out_row(t("journal.count"))
        for w in (self.o_real, self.o_fees, self.o_open, self.o_count):
            tg.add(w)
        # نرخ روز ارز وقتی جمع‌ها به واحد دیگری نشان داده می‌شوند
        self.fx = rate_row_for_display(app_state, self.reload)
        if self.fx is not None:
            tg.add(self.fx)
        self.page.add(tg)

        self.pos_group = Adw.PreferencesGroup(title=t("journal.positions"))
        self.pos_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.pos_list.add_css_class("boxed-list")
        self.pos_group.add(self.pos_list)
        self.page.add(self.pos_group)

        self.tr_group = Adw.PreferencesGroup(title=t("journal.trades"))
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
        tot = self.j.totals(self.key)
        self.o_real.value.set_label(fmoney(tot["realized"], sign=True))
        self.o_fees.value.set_label(fmoney(tot["fees"]))
        self.o_open.value.set_label(fnum(tot["open_positions"]))
        self.o_count.value.set_label(fnum(tot["trades"]))

        self._clear(self.pos_list)
        ps = self.j.positions(self.key)
        if not ps:
            self.pos_list.append(action_row(t("journal.no_positions")))
        for p in sorted(ps, key=lambda p: (abs(p.net_qty) < 1e-9, p.symbol)):
            if abs(p.net_qty) > 1e-9:
                side = t("journal.pos_long") if p.net_qty > 0 else t("journal.pos_short")
                sub = t("journal.pos_sub", side=side, qty=fqty(abs(p.net_qty)),
                        avg=fprice(p.avg_price), realized=fmoney(p.realized, sign=True))
            else:
                sub = t("journal.pos_closed", result=fmoney(p.realized, sign=True))
            row = action_row(bidi(p.symbol), sub)
            if p.expiry:
                try:
                    row.add_suffix(Gtk.Label(label=t("journal.expiry", date=fdate(dt.date.fromisoformat(p.expiry)))))
                except ValueError:
                    pass
            self.pos_list.append(row)

        self._clear(self.tr_list)
        rows = self.j.trades(self.key)
        if not rows:
            self.tr_list.append(action_row(t("journal.no_trades")))
        for r in reversed(rows):
            side = t("side.buy") if r["side"] == "buy" else t("side.sell")
            act = {"expire": t("journal.tag_expire"), "exercise": t("journal.tag_exercise")}.get(r["action"], "")
            d = fdate(dt.date.fromisoformat(r["date"]))
            note = t("sep") + bidi(r["note"]) if r["note"] else ""
            row = action_row(
                f"{side} {bidi(r['symbol'])}{act}",
                t("journal.trade_sub", date=d, qty=fqty(r["qty"]), price=fprice(r["price"]),
                  fee=fmoney(r["fee"])) + note)
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=t("common.delete"))
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, tid=r["id"]: self.confirm_delete(tid))
            row.add_suffix(rm)
            self.tr_list.append(row)

    def confirm_delete(self, tid):
        dlg = Adw.AlertDialog(heading=t("journal.del_q"), body=t("journal.del_body"))
        dlg.add_response("cancel", t("common.cancel"))
        dlg.add_response("del", t("common.delete"))
        dlg.set_response_appearance("del", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(_d, resp):
            if resp == "del":
                self.j.delete(tid)
                self.reload()

        dlg.connect("response", done)
        dlg.present(self.window)

    def add_dialog(self):
        key = self.key
        mk = self.app_state.market()
        dlg = Adw.AlertDialog(heading=t("journal.add"), body=t("journal.add_body"))
        grp = Adw.PreferencesGroup()
        date = text_row(t("journal.date"), today_str())
        v = variant()
        symbol = text_row(t("journal.symbol_" + v))
        kind = choice_row(t("field.kind"), kinds())
        side = choice_row(t("journal.side"), [t("side.buy"), t("side.sell")])
        action = choice_row(t("journal.action"), [t("journal.act_trade"), t("journal.act_expire"),
                                                  t("journal.act_exercise")])
        qty = num_row(t("field.qty"), "1")
        price = num_row(t("journal.price", ccy=ccy_name(CTX.native)), "")
        size = num_row(t("field.size_" + v), num_text(mk.default_size))
        strike = num_row(t("field.strike"), "")
        spot = num_row(t("journal.spot"), "")
        expiry = text_row(t("journal.expiry_opt"))
        market = choice_row(t("field.exchange"), exchange_names())
        fee = num_row(t("journal.fee", ccy=ccy_name(CTX.native)), "")
        note = text_row(t("journal.note"))
        market.set_visible(key == "tse")
        spot.set_visible(key == "crypto")
        size.set_visible(key != "crypto")
        for w in (date, symbol, kind, side, action, qty, price, size, strike, spot, expiry, market, fee, note):
            grp.add(w)
        sc = Gtk.ScrolledWindow(propagate_natural_height=True, max_content_height=420,
                                hscrollbar_policy=Gtk.PolicyType.NEVER)
        sc.set_child(grp)
        dlg.set_extra_child(sc)
        dlg.add_response("cancel", t("common.cancel"))
        dlg.add_response("ok", t("journal.ok"))
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(_d, resp):
            if resp != "ok":
                return
            try:
                act = ACTION_KEYS[action.get_selected()]
                if not symbol.get_text().strip():
                    self.window.toast(t("journal.err_symbol"))
                    return
                frac = key == "crypto"
                q = read(qty, minimum=mk.min_qty)
                tr = Trade(
                    date=parse_date(date.get_text()),
                    symbol=symbol.get_text().strip(),
                    kind=KIND_KEYS[kind.get_selected()],
                    side="buy" if side.get_selected() == 0 else "sell",
                    qty=q if frac else int(q),
                    price=0.0 if act == "expire" else read(price, minimum=0),
                    size=1.0 if frac else read(size, minimum=1e-9),
                    strike=read(strike, default=0.0, minimum=0),
                    expiry=parse_date(expiry.get_text()) if expiry.get_text().strip() else None,
                    market=key,
                    exchange=EXCHANGE_KEYS[market.get_selected()] if key == "tse" else "tse",
                    spot=read(spot, default=0.0, minimum=0) if frac else 0.0,
                    action=act,
                    product=self.app_state.product,
                    note=note.get_text().strip(),
                    fee=read(fee, minimum=0) if fee.get_text().strip() else None,
                )
                self.j.add(tr)
            except ValueError:
                self.window.toast(t("journal.err_input"))
                return
            self.reload()
            self.window.toast(t("journal.added"))

        dlg.connect("response", done)
        dlg.present(self.window)

    def import_csv(self):
        fd = Gtk.FileDialog(title=t("journal.import_title"))

        def done(d, res):
            try:
                f = d.open_finish(res)
            except Exception:
                return
            if f is None:
                return
            self.import_path(f.get_path())

        fd.open(self.window, None, done)

    def import_path(self, path: str):
        try:
            n, bad = self.j.import_csv(path)
        except (ValueError, OSError, UnicodeDecodeError):
            self.window.toast(t("journal.import_err"))
            return
        self.reload()
        if bad:
            self.window.toast(t("journal.imported_bad", n=fnum(n), rows=t("list_sep").join(fnum(b) for b in bad[:8])))
        else:
            self.window.toast(t("journal.imported", n=fnum(n)))

    def export(self):
        fd = Gtk.FileDialog(title=t("journal.export_title"), initial_name="pargar-trades.csv")

        def done(d, res):
            try:
                f = d.save_finish(res)
            except Exception:
                return
            if f is not None:
                self.j.export_csv(f.get_path())
                self.window.toast(t("journal.exported"))

        fd.save(self.window, None, done)
