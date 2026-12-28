"""دفتر معاملات: ثبت معامله در SQLite، موقعیت‌های باز و سود و زیان محقق‌شده.

روش بهای تمام‌شده: میانگین موزون. کارمزد باز کردن به بهای موقعیت اضافه می‌شود
و کارمزد بستن از درآمد بستن کم می‌شود.
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from . import fees as F

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,            -- میلادی، YYYY-MM-DD
    symbol TEXT NOT NULL,          -- مثلاً ضهرم1043
    underlying TEXT DEFAULT '',
    kind TEXT NOT NULL,            -- call / put
    side TEXT NOT NULL,            -- buy / sell
    action TEXT NOT NULL DEFAULT 'trade',  -- trade / expire / exercise
    strike REAL DEFAULT 0,
    expiry TEXT DEFAULT '',
    qty INTEGER NOT NULL,
    size INTEGER NOT NULL DEFAULT 1000,
    price REAL NOT NULL,
    fee REAL NOT NULL DEFAULT 0,
    market TEXT NOT NULL DEFAULT 'tse',
    note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


def default_path() -> Path:
    base = os.environ.get("XDG_DATA_HOME")
    if not base and os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.join(Path.home(), "AppData", "Roaming")
    base = base or os.path.join(Path.home(), ".local", "share")
    p = Path(base) / "pargar"
    p.mkdir(parents=True, exist_ok=True)
    return p / "journal.db"


@dataclass
class Trade:
    date: dt.date
    symbol: str
    kind: str
    side: str
    qty: int
    price: float
    size: int = 1000
    strike: float = 0.0
    expiry: dt.date | None = None
    market: str = "tse"
    action: str = "trade"
    underlying: str = ""
    note: str = ""
    fee: float | None = None   # None = خودکار
    id: int | None = None


@dataclass
class Position:
    symbol: str
    kind: str
    strike: float
    expiry: str
    size: int
    net_qty: int          # مثبت = خرید، منفی = فروش (تعهدی)
    avg_price: float      # میانگین قیمت هر سهم، با کارمزد
    cost: float           # بهای کل موقعیت باز (ریال)
    realized: float


class Journal:
    def __init__(self, path: str | Path | None = None, fee_settings: F.FeeSettings = F.DEFAULT):
        self.path = str(path or default_path())
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.fs = fee_settings

    def close(self):
        self.db.close()

    # --- تنظیمات ساده‌ی کلید/مقدار
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))
        self.db.commit()

    # --- معاملات
    def auto_fee(self, t: Trade) -> float:
        if t.action == "expire":
            return 0.0
        if t.action == "exercise":
            side = "long" if t.side == "sell" else "short"   # بستن خرید = دارنده
            return F.exercise_costs(t.kind, side, t.strike, t.size, t.qty, True, False, self.fs)
        return F.trade_fee(t.price * t.size * t.qty, t.market, t.side, self.fs)

    def add(self, t: Trade) -> int:
        if t.qty <= 0 or t.size <= 0 or t.price < 0:
            raise ValueError("تعداد، اندازه و قیمت نامعتبر است")
        if not t.symbol.strip():
            raise ValueError("نماد را وارد کنید")
        fee = self.auto_fee(t) if t.fee is None else t.fee
        cur = self.db.execute(
            "INSERT INTO trades (date, symbol, underlying, kind, side, action, strike, expiry,"
            " qty, size, price, fee, market, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (t.date.isoformat(), t.symbol.strip(), t.underlying, t.kind, t.side, t.action,
             t.strike, t.expiry.isoformat() if t.expiry else "", t.qty, t.size, t.price,
             fee, t.market, t.note))
        self.db.commit()
        return cur.lastrowid

    def delete(self, trade_id: int):
        self.db.execute("DELETE FROM trades WHERE id=?", (trade_id,))
        self.db.commit()

    def trades(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM trades ORDER BY date, id").fetchall()

    # --- موقعیت‌ها
    def positions(self) -> list[Position]:
        book: dict[str, dict] = {}
        for r in self.trades():
            key = r["symbol"]
            p = book.setdefault(key, dict(kind=r["kind"], strike=r["strike"], expiry=r["expiry"],
                                          size=r["size"], qty=0, cost=0.0, realized=0.0))
            q = r["qty"] if r["side"] == "buy" else -r["qty"]
            units = r["qty"] * r["size"]
            # جریان نقدی این معامله با کارمزد (خرید منفی، فروش مثبت)
            cash = (-r["price"] * units if r["side"] == "buy" else r["price"] * units) - r["fee"]
            if p["qty"] == 0 or (p["qty"] > 0) == (q > 0):
                # باز کردن یا افزودن به موقعیت
                p["cost"] += -cash
                p["qty"] += q
                continue
            # کاستن یا بستن (و شاید برگشت جهت)
            closing = min(abs(q), abs(p["qty"]))
            frac_open = closing / abs(p["qty"])
            frac_trade = closing / abs(q)
            released = p["cost"] * frac_open
            p["realized"] += cash * frac_trade - released
            p["cost"] -= released
            p["qty"] += (closing if p["qty"] < 0 else -closing)
            rest = abs(q) - closing
            if rest:
                p["cost"] += -cash * (rest / abs(q))
                p["qty"] += rest if q > 0 else -rest
        out = []
        for sym, p in book.items():
            units = abs(p["qty"]) * p["size"]
            avg = (abs(p["cost"]) / units) if units else 0.0
            out.append(Position(sym, p["kind"], p["strike"], p["expiry"], p["size"],
                                p["qty"], avg, p["cost"], p["realized"]))
        return out

    def totals(self) -> dict:
        ps = self.positions()
        rows = self.trades()
        return dict(realized=sum(p.realized for p in ps),
                    fees=sum(r["fee"] for r in rows),
                    open_positions=sum(1 for p in ps if p.net_qty != 0),
                    trades=len(rows))

    def export_csv(self, path: str | Path):
        import csv
        rows = self.trades()
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            if rows:
                w.writerow(rows[0].keys())
                for r in rows:
                    w.writerow(list(r))
