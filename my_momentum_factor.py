
"""第05课：计算000001的20日动量因子。"""

from pathlib import Path
import pandas as pd

# 1. 读取个人行情数据
project_dir = Path(__file__).resolve().parent
data_path = project_dir / "股票每日行情表.xlsx"

prices = pd.read_excel(
    data_path,
    dtype={"symbol": "string"},
    parse_dates=["date"]
)

# 2. 筛选股票并按日期排序
symbol = "000001"

stock = prices.loc[prices["symbol"] == symbol].copy()
stock = stock.sort_values("date").reset_index(drop=True)

if stock.empty:
    raise ValueError("没有找到指定股票。")

# 3. 检查复权收盘价
# 非正价格视为无效，不补零、不填充
close = stock["adj_close"].where(stock["adj_close"] > 0)

# 4. 设置20日回看窗口
lookback = 20

# 当前行对应20条行情记录之前的价格
stock["price_20_sessions_ago"] = close.shift(lookback)

# 5. 检查当前及之前20条记录是否全部有效
valid_price_count = close.rolling(
    window=lookback + 1,
    min_periods=lookback + 1
).count()

# 6. 计算20日动量
stock["momentum_20"] = (
    close / stock["price_20_sessions_ago"] - 1
)

# 只有21个价格全部有效时才保留动量
stock["momentum_20"] = stock["momentum_20"].where(
    valid_price_count == lookback + 1
)

# 百分数展示列
stock["momentum_20_pct"] = stock["momentum_20"] * 100

# 7. 输出前23行
print("=" * 60)
print("第05课：20日动量因子")
print("=" * 60)

print("股票代码：", symbol)
print("行情记录数：", len(stock))
print("日期范围：", stock["date"].min(), "至", stock["date"].max())

columns = [
    "date",
    "adj_close",
    "price_20_sessions_ago",
    "momentum_20",
    "momentum_20_pct"
]

print("\n前23行结果：")
print(stock[columns].head(23).to_string(index=True))

# 8. 找到第一个有效窗口
first_index = stock["momentum_20"].first_valid_index()

if first_index is None:
    raise ValueError(
        "没有完整的21个有效价格，请检查数据。"
    )

start_index = first_index - lookback

if start_index < 0:
    raise ValueError("第一个有效窗口的起点索引异常。")

window = stock.loc[
    start_index:first_index,
    ["date", "adj_close"]
]

start = stock.loc[start_index]
first = stock.loc[first_index]

print("\n第一个有效窗口：")
print("首个有效索引：", first_index)
print("起点日期：", start["date"])
print("终点日期：", first["date"])
print("起点复权收盘价：", start["adj_close"])
print("终点复权收盘价：", first["adj_close"])
print("价格记录数：", len(window))
print("相邻收益区间数：", len(window) - 1)
print("20日动量：", f"{first['momentum_20']:.10%}")

# 9. 用20个日收益率连乘进行交叉核对
daily_return = close / close.shift(1) - 1

window_returns = daily_return.iloc[
    start_index + 1:first_index + 1
]

momentum_from_returns = (
    (1 + window_returns).prod(skipna=False) - 1
)

print("\n交叉核对：")
print("价格比计算结果：", first["momentum_20"])
print("日收益连乘结果：", momentum_from_returns)

difference = abs(
    first["momentum_20"] - momentum_from_returns
)

print("两种算法的差异：", difference)

print("直接相加的错误对照：", f"{window_returns.sum():.10%}")

# 10. 缺失与有效数量统计
print("\n动量缺失行数：", int(stock["momentum_20"].isna().sum()))
print("有效动量行数：", int(stock["momentum_20"].notna().sum()))

# 11. 保存个人计算结果，不修改原始Excel
output_path = project_dir / "my_momentum_factor.csv"

stock.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n计算结果已保存：", output_path)

# 12. 基本核验
assert len(window) == lookback + 1
assert len(window_returns) == lookback
assert difference < 1e-10

print("\n第05课完成！")
