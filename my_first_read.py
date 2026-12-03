"""第01课 SQLite 版：读取统一行情并检查字段、类型与缺失值。"""
import pandas as pd
from ashare_data import load_prices
from lesson_output import prepare_lesson_output, write_provenance

symbol = "000001"
prices = load_prices()
stock = prices.loc[prices["symbol"] == symbol].copy().sort_values("date").reset_index(drop=True)
if stock.empty:
    raise ValueError(f"统一 SQLite 中不存在股票代码 {symbol}")
print("数据来源：SQLite；版本：QTP1-MARKET-FILES-1.0.0")
print("全部行情形状：", prices.shape, "；", symbol, "形状：", stock.shape)
print("列名：", prices.columns.tolist())
print("数据类型：\n", prices.dtypes.to_string())
print("缺失值：\n", prices.isna().sum().to_string())
print("前五行：\n", stock.head().to_string(index=False))
print("第一行全部字段：\n", stock.iloc[0].to_string())
out = prepare_lesson_output("lesson01")
stock.to_csv(out / "stock_000001.csv", index=False, encoding="utf-8-sig")
write_provenance(out, lesson="lesson01", research_dates=[stock.date.min(), stock.date.max()],
                 fields=stock.columns, missing_counts={k:int(v) for k,v in stock.isna().sum().items()},
                 result_files=["stock_000001.csv"])
print("结果目录：", out)
