"""统一 pandas 读取接口；日期按 ISO 文本过滤，股票代码始终作为字符串。"""
from __future__ import annotations

from datetime import date
from pathlib import Path
import pandas as pd

from .config import DATABASE_PATH
from .database import connect_database


def _date_text(value: str | date | pd.Timestamp | None) -> str | None:
    if value is None:
        return None
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def _frame(connection, query: str, params=()) -> pd.DataFrame:
    frame = pd.read_sql_query(query, connection, params=params)
    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d", errors="raise")
    if "symbol" in frame.columns:
        frame["symbol"] = frame["symbol"].astype("string")
    return frame


def load_prices(*, start=None, end=None, symbol: str | None = None,
                symbols: list[str] | tuple[str, ...] | None = None,
                path: str | Path = DATABASE_PATH) -> pd.DataFrame:
    """读取全部行情，或按日期闭区间、单/多个股票代码筛选。"""
    clauses, params = [], []
    for col, value, op in (("date", start, ">="), ("date", end, "<=")):
        text = _date_text(value)
        if text is not None:
            clauses.append(f"{col} {op} ?"); params.append(text)
    if symbol is not None:
        clauses.append("symbol = ?"); params.append(str(symbol))
    if symbols is not None:
        symbols = tuple(str(item) for item in symbols)
        if not symbols:
            return pd.DataFrame()
        clauses.append("symbol IN (" + ",".join("?" for _ in symbols) + ")")
        params.extend(symbols)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connect_database(path) as con:
        return _frame(con, "SELECT * FROM stock_prices" + where + " ORDER BY date, symbol", params)


def load_calendar(*, start=None, end=None, path: str | Path = DATABASE_PATH) -> pd.DataFrame:
    """读取独立交易日历，可按日期闭区间筛选。"""
    clauses, params = [], []
    for value, op in ((start, ">="), (end, "<=")):
        text = _date_text(value)
        if text is not None:
            clauses.append(f"date {op} ?"); params.append(text)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connect_database(path) as con:
        return _frame(con, "SELECT date FROM trading_calendar" + where + " ORDER BY date", params)


def trading_days(*, start=None, end=None, path: str | Path = DATABASE_PATH) -> pd.DatetimeIndex:
    """返回来自独立 trading_calendar 表的升序日期索引。"""
    return pd.DatetimeIndex(load_calendar(start=start, end=end, path=path)["date"], name="date")


def calendar_contains(value, *, path: str | Path = DATABASE_PATH) -> bool:
    """判断日期是否存在于独立交易日历。"""
    text = _date_text(value)
    with connect_database(path) as con:
        return con.execute("SELECT 1 FROM trading_calendar WHERE date = ?", (text,)).fetchone() is not None


def load_universe(*, date_value=None, symbol: str | None = None,
                  path: str | Path = DATABASE_PATH) -> pd.DataFrame:
    """读取股票池，可按一个日期和/或股票代码筛选。"""
    clauses, params = [], []
    text = _date_text(date_value)
    if text is not None:
        clauses.append("date = ?"); params.append(text)
    if symbol is not None:
        clauses.append("symbol = ?"); params.append(str(symbol))
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connect_database(path) as con:
        return _frame(con, "SELECT date, symbol, eligible FROM stock_universe" + where + " ORDER BY date, symbol", params)


def get_eligibility(date_value, symbol: str, *, path: str | Path = DATABASE_PATH) -> bool | None:
    """返回日期-代码资格；键不存在时返回 None。"""
    text = _date_text(date_value)
    with connect_database(path) as con:
        row = con.execute(
            "SELECT eligible FROM stock_universe WHERE date = ? AND symbol = ?",
            (text, str(symbol)),
        ).fetchone()
    return None if row is None else bool(row[0])
