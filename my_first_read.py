
from pathlib import Path
import pandas as pd

# ==============================
# 1. 读取行情数据
# ==============================

data_path = Path(r"D:\量化学习\a股多因子\股票每日行情表.xlsx")

prices = pd.read_excel(
    data_path,
    dtype={"symbol": "string"},
    parse_dates=["date"]
)

print("========== 1. 数据基本信息 ==========")
print("数据规模：", prices.shape)
print("列名：", prices.columns.tolist())
print("\n数据类型：")
print(prices.dtypes)
print("\n前五行：")
print(prices.head())


# ==============================
# 2. 筛选单只股票
# ==============================

symbol = "000001"

stock = prices.loc[prices["symbol"] == symbol].copy()
stock = stock.sort_values("date").reset_index(drop=True)

print("\n========== 2. 股票筛选 ==========")
print("股票代码：", symbol)
print("记录数量：", len(stock))
print("日期是否升序：", stock["date"].is_monotonic_increasing)
print("\n前五行：")
print(stock.head())


# ==============================
# 3. 查看第一条行情
# ==============================

row = stock.iloc[0]

print("\n========== 3. 第一条行情 ==========")
print("日期：", row["date"])
print("股票代码：", row["symbol"])
print("开盘价：", row["open"])
print("最高价：", row["high"])
print("最低价：", row["low"])
print("收盘价：", row["close"])
print("成交量：", row["volume"])
print("换手率：", row["turnover"])


# ==============================
# 4. OHLC 关系检查
# ==============================

print("\n========== 4. 行情关系检查 ==========")

print(
    "最高价检查：",
    row["high"] >= max(row["open"], row["close"])
)

print(
    "最低价检查：",
    row["low"] <= min(row["open"], row["close"])
)

print(
    "最高价不低于最低价：",
    row["high"] >= row["low"]
)


# ==============================
# 5. 判断当天价格表现
# ==============================

print("\n========== 5. 当日价格表现 ==========")

if row["close"] > row["open"]:
    print("收盘价高于开盘价")
elif row["close"] < row["open"]:
    print("收盘价低于开盘价")
else:
    print("收盘价等于开盘价")


# ==============================
# 6. 检查数据类型和缺失值
# ==============================

print("\n========== 6. 数据质量检查 ==========")

print("股票代码类型：", stock["symbol"].dtype)
print("成交量类型：", stock["volume"].dtype)
print("缺失值数量：")
print(stock.isna().sum())

print("\n第一条成交量：", stock["volume"].iloc[0])
print("最后五条行情：")
print(stock.tail())


# ==============================
# 7. 完成提示
# ==============================

print("\n========== 练习完成 ==========")
print("股票代码是否保留前导零：", stock["symbol"].iloc[0] == "000001")
print("行情读取与基础检查完成！")
