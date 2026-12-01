from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "market_v1.0.0"
DB = Path(__file__).resolve().parent / "market.sqlite"
EXPECTED = {
    "prices.csv": "4473e5398f359f0cf2f24f7b28034ea16bd1159835df25ab6c7f80698bff9e5c",
    "calendar.csv": "137caeef2aa775e2c4a09dc03d836f0cd1c96378c1ff2e384fd6d666a6a179e1",
    "universe.csv": "8916ce3e8a7711ef2dda8577ea8fa2cc849eaf528f5412b70fc1ac7f505c9d45",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_input(name: str) -> Path:
    path = INPUT / name
    actual = sha256(path)
    if actual != EXPECTED[name]:
        raise ValueError(f"{name} SHA-256 mismatch: {actual}")
    return path


def bool01(value: str, column: str) -> int:
    normalized = value.strip().lower()
    if normalized in {"true", "1"}:
        return 1
    if normalized in {"false", "0"}:
        return 0
    raise ValueError(f"Invalid boolean in {column}: {value!r}")


def nullable_real(value: str, column: str):
    if value == "":
        return None
    number = float(value)
    return number


def main() -> None:
    if DB.exists():
        raise FileExistsError(f"Refusing to overwrite existing database: {DB}")

    files = {name: checked_input(name) for name in EXPECTED}
    temporary_db = DB.with_suffix(".building.sqlite")
    if temporary_db.exists():
        raise FileExistsError(f"Refusing to overwrite existing build file: {temporary_db}")

    try:
        with sqlite3.connect(temporary_db) as con:
            con.execute("PRAGMA foreign_keys = ON")
            con.executescript("""
                CREATE TABLE trading_calendar (
                    date TEXT PRIMARY KEY NOT NULL
                );
                CREATE TABLE stock_prices (
                    date TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    open REAL NOT NULL CHECK(open > 0),
                    high REAL NOT NULL CHECK(high > 0),
                    low REAL NOT NULL CHECK(low > 0),
                    close REAL NOT NULL CHECK(close > 0),
                    adj_open REAL NOT NULL CHECK(adj_open > 0),
                    adj_close REAL NOT NULL CHECK(adj_close > 0),
                    volume REAL NOT NULL CHECK(volume >= 0),
                    turnover REAL,
                    can_buy INTEGER NOT NULL CHECK(can_buy IN (0,1)),
                    can_sell INTEGER NOT NULL CHECK(can_sell IN (0,1)),
                    status_known INTEGER NOT NULL CHECK(status_known IN (0,1)),
                    PRIMARY KEY (date, symbol),
                    FOREIGN KEY (date) REFERENCES trading_calendar(date)
                );
                CREATE TABLE stock_universe (
                    date TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    eligible INTEGER NOT NULL CHECK(eligible IN (0,1)),
                    PRIMARY KEY (date, symbol),
                    FOREIGN KEY (date) REFERENCES trading_calendar(date)
                );
            """)

            with files["calendar.csv"].open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != ["date"]:
                    raise ValueError(f"Unexpected calendar columns: {reader.fieldnames}")
                con.executemany(
                    "INSERT INTO trading_calendar(date) VALUES (?)",
                    ((row["date"],) for row in reader),
                )

            price_columns = ["date", "symbol", "open", "high", "low", "close", "adj_open", "adj_close", "volume", "turnover", "can_buy", "can_sell", "status_known"]
            with files["prices.csv"].open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != price_columns:
                    raise ValueError(f"Unexpected prices columns: {reader.fieldnames}")
                rows = []
                for row in reader:
                    rows.append((
                        row["date"], row["symbol"], float(row["open"]), float(row["high"]),
                        float(row["low"]), float(row["close"]), float(row["adj_open"]),
                        float(row["adj_close"]), float(row["volume"]),
                        nullable_real(row["turnover"], "turnover"),
                        bool01(row["can_buy"], "can_buy"), bool01(row["can_sell"], "can_sell"),
                        bool01(row["status_known"], "status_known"),
                    ))
                placeholders = ",".join("?" for _ in price_columns)
                con.executemany(f"INSERT INTO stock_prices VALUES ({placeholders})", rows)

            with files["universe.csv"].open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != ["date", "symbol", "eligible"]:
                    raise ValueError(f"Unexpected universe columns: {reader.fieldnames}")
                con.executemany(
                    "INSERT INTO stock_universe VALUES (?, ?, ?)",
                    ((row["date"], row["symbol"], bool01(row["eligible"], "eligible")) for row in reader),
                )

            con.execute("CREATE INDEX idx_stock_prices_symbol_date ON stock_prices(symbol, date)")
            con.execute("CREATE INDEX idx_stock_universe_symbol_date ON stock_universe(symbol, date)")
            con.commit()

            counts = {
                table: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("stock_prices", "stock_universe", "trading_calendar")
            }
            symbols = con.execute("SELECT COUNT(DISTINCT symbol) FROM stock_prices").fetchone()[0]
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            if counts != {"stock_prices": 50927, "stock_universe": 50970, "trading_calendar": 1699}:
                raise ValueError(f"Unexpected imported row counts: {counts}")
            if symbols != 30 or integrity != "ok":
                raise ValueError(f"Import validation failed: symbols={symbols}, integrity={integrity}")
            result = {
                "status": "passed",
                "input_version": "QTP1-MARKET-FILES-1.0.0",
                "input_sha256": {name: sha256(path) for name, path in files.items()},
                "row_counts": counts,
                "symbol_count": symbols,
                "sqlite_integrity_check": integrity,
                "database": str(DB),
            }

        con.close()
        temporary_db.replace(DB)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception:
        if temporary_db.exists():
            temporary_db.unlink()
        raise


if __name__ == "__main__":
    main()



