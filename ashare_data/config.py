"""统一数据路径和固定发放版本配置。"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_VERSION = "QTP1-MARKET-FILES-1.0.0"
CSV_DIR = PROJECT_ROOT / "market_v1.0.0"
DATABASE_PATH = PROJECT_ROOT / "work" / "market.sqlite"
TABLES = {
    "prices": "stock_prices",
    "calendar": "trading_calendar",
    "universe": "stock_universe",
}
