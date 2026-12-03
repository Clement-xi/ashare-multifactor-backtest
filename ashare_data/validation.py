"""统一数据层结构、完整性及 CSV→SQLite 全量内容校验。只读，不写数据库或报告文件。"""
from __future__ import annotations

import csv
from datetime import date
import math
import re
from pathlib import Path
import sqlite3

from .config import CSV_DIR, DATABASE_PATH
from .database import connect_database

EXPECTED = {
    "prices.csv": ("stock_prices", ("date", "symbol")),
    "calendar.csv": ("trading_calendar", ("date",)),
    "universe.csv": ("stock_universe", ("date", "symbol")),
}
BOOL_COLUMNS = {"can_buy", "can_sell", "status_known", "eligible"}


def _parse(value: str, column: str):
    if value == "":
        return None
    if column in BOOL_COLUMNS:
        lowered = value.lower()
        if lowered == "true": return 1
        if lowered == "false": return 0
        if lowered in {"0", "1"}: return int(lowered)
        raise ValueError(f"Invalid boolean value: {column}={value!r}")
    if column in {"date", "symbol"}:
        return value
    return float(value)


def compare_csv_database(csv_dir: str | Path = CSV_DIR,
                         db_path: str | Path = DATABASE_PATH,
                         *, rtol: float = 1e-12, atol: float = 1e-10) -> dict:
    """按主键逐行、逐字段全量比较三张 CSV 与 SQLite；不依赖文件排序。"""
    csv_dir = Path(csv_dir)
    result = {}
    with connect_database(db_path) as con:
        for filename, (table, keys) in EXPECTED.items():
            source = csv_dir / filename
            with source.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                columns = reader.fieldnames
                schema = con.execute(f'PRAGMA table_info("{table}")').fetchall()
                db_columns = [row["name"] for row in schema]
                if columns != db_columns:
                    raise ValueError(f"Column mismatch for {filename}: CSV={columns}, DB={db_columns}")
                db_rows = {}
                select = ",".join(f'"{name}"' for name in columns)
                for row in con.execute(f'SELECT {select} FROM "{table}"'):
                    key = tuple(row[k] for k in keys)
                    if key in db_rows:
                        raise ValueError(f"Duplicate DB key in {table}: {key}")
                    db_rows[key] = tuple(row[name] for name in columns)
                seen, mismatches, blanks = set(), [], {column: 0 for column in columns}
                count = 0
                for row in reader:
                    count += 1
                    key = tuple(row[name] for name in keys)
                    if key in seen:
                        mismatches.append({"key": key, "issue": "duplicate CSV key"})
                        continue
                    seen.add(key)
                    if key not in db_rows:
                        mismatches.append({"key": key, "issue": "missing DB row"})
                        continue
                    expected = tuple(_parse(row[name], name) for name in columns)
                    actual = db_rows[key]
                    for name, left, right in zip(columns, expected, actual):
                        if left is None or right is None:
                            equal = left is None and right is None
                        elif isinstance(left, float):
                            equal = math.isclose(left, float(right), rel_tol=rtol, abs_tol=atol)
                        else:
                            equal = left == right
                        if not equal:
                            mismatches.append({"key": key, "column": name, "csv": left, "sqlite": right})
                            break
                    for name in columns:
                        if row[name] == "": blanks[name] += 1
                extra = set(db_rows) - seen
                mismatches.extend({"key": key, "issue": "extra DB row"} for key in list(extra)[:10])
                result[filename] = {
                    "table": table, "csv_rows": count, "sqlite_rows": len(db_rows),
                    "column_names_match": True, "key_sets_match": seen == set(db_rows),
                    "csv_blank_counts": blanks, "mismatch_count": len(mismatches),
                    "mismatch_examples": mismatches[:10],
                    "all_match": count == len(db_rows) and seen == set(db_rows) and not mismatches,
                }
    return result


def validate_database(db_path: str | Path = DATABASE_PATH) -> dict:
    """核验表结构、主键重复、空值、ISO 日期、代码格式与日历/股票池关系。"""
    report = {"database": str(db_path), "tables": {}, "calendar": {}, "cross_checks": {}}
    with connect_database(db_path) as con:
        for filename, (table, keys) in EXPECTED.items():
            info = con.execute(f'PRAGMA table_info("{table}")').fetchall()
            columns = [row["name"] for row in info]
            total = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            nulls = {name: con.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{name}" IS NULL').fetchone()[0] for name in columns}
            key_sql = ",".join(f'"{k}"' for k in keys)
            duplicates = con.execute(f'SELECT COUNT(*) FROM (SELECT {key_sql} FROM "{table}" GROUP BY {key_sql} HAVING COUNT(*) > 1)').fetchone()[0]
            report["tables"][table] = {
                "columns": [{"name": row["name"], "type": row["type"], "notnull": bool(row["notnull"]), "pk_order": row["pk"]} for row in info],
                "primary_key": [row["name"] for order in range(1, len(keys)+1) for row in info if row["pk"] == order],
                "rows": total, "null_counts": nulls, "duplicate_key_groups": duplicates,
            }
        dates = [row[0] for row in con.execute('SELECT date FROM trading_calendar ORDER BY date')]
        invalid_dates = []
        for text in dates:
            try:
                parsed = date.fromisoformat(text)
                if parsed.isoformat() != text: invalid_dates.append(text)
            except (ValueError, TypeError): invalid_dates.append(text)
        report["calendar"] = {
            "rows": len(dates), "unique": len(set(dates)) == len(dates),
            "sorted": dates == sorted(dates), "null_or_empty": con.execute("SELECT COUNT(*) FROM trading_calendar WHERE date IS NULL OR date = ''").fetchone()[0],
            "invalid_dates": invalid_dates[:10], "date_range": [dates[0], dates[-1]] if dates else None,
        }
        for table in ("stock_prices", "stock_universe"):
            report["cross_checks"][table + "_dates_outside_calendar"] = con.execute(
                f'SELECT COUNT(*) FROM "{table}" x LEFT JOIN trading_calendar c ON x.date=c.date WHERE c.date IS NULL'
            ).fetchone()[0]
        report["cross_checks"]["prices_without_universe_key"] = con.execute(
            "SELECT COUNT(*) FROM stock_prices p LEFT JOIN stock_universe u USING(date,symbol) WHERE u.symbol IS NULL"
        ).fetchone()[0]
        report["cross_checks"]["universe_without_price_key"] = con.execute(
            "SELECT COUNT(*) FROM stock_universe u LEFT JOIN stock_prices p USING(date,symbol) WHERE p.symbol IS NULL"
        ).fetchone()[0]
        report["cross_checks"]["sqlite_integrity"] = con.execute("PRAGMA integrity_check").fetchone()[0]
        report["cross_checks"]["foreign_key_violations"] = [tuple(row) for row in con.execute("PRAGMA foreign_key_check")]
        report["symbol_format"] = {
            "distinct_symbols": con.execute("SELECT COUNT(DISTINCT symbol) FROM stock_prices").fetchone()[0],
            "non_six_digit_codes": con.execute("SELECT COUNT(*) FROM (SELECT DISTINCT symbol FROM stock_prices WHERE symbol NOT GLOB '[0-9][0-9][0-9][0-9][0-9][0-9]')").fetchone()[0],
            "leading_zero_codes": [row[0] for row in con.execute("SELECT DISTINCT symbol FROM stock_prices WHERE symbol LIKE '0%' ORDER BY symbol")],
        }
    return report

if __name__ == "__main__":
    import json
    database_report = validate_database()
    csv_report = compare_csv_database()
    print(json.dumps({"database": database_report, "csv_sqlite_comparison": csv_report}, ensure_ascii=False, indent=2))
