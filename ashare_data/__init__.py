"""统一教学行情数据访问层。默认只读连接 work/market.sqlite。"""
from .loader import (
    calendar_contains,
    get_eligibility,
    load_calendar,
    load_prices,
    load_universe,
    trading_days,
)


def compare_csv_database(*args, **kwargs):
    """延迟加载 CSV/SQLite 全量比较器。"""
    from .validation import compare_csv_database as implementation
    return implementation(*args, **kwargs)


def validate_database(*args, **kwargs):
    """延迟加载数据库结构与数据质量校验器。"""
    from .validation import validate_database as implementation
    return implementation(*args, **kwargs)


__all__ = [
    "calendar_contains", "get_eligibility", "load_calendar", "load_prices",
    "load_universe", "trading_days", "compare_csv_database", "validate_database",
]
