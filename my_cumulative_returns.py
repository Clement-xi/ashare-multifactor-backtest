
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

# 3. 检查价格数据
if stock.empty:
    raise ValueError("没有找到指定股票，请检查股票代码。")

if stock["adj_close"].isna().any():
    raise ValueError("复权收盘价存在缺失值，请先检查数据。")

if (stock["adj_close"] <= 0).any():
    raise ValueError("复权收盘价存在非正数，请检查数据。")

# 4. 计算简单日收益率
stock["daily_return"] = (
    stock["adj_close"] / stock["adj_close"].shift(1) - 1
)

# 5. 计算财富增长倍数
growth_factor = 1 + stock["daily_return"]

# 第一天作为净值起点，净值设为1
# 不修改第一天原本缺失的日收益率
growth_factor.iloc[0] = 1.0

# 6. 计算累计净值
stock["nav"] = growth_factor.cumprod(skipna=False)

# 7. 计算累计收益率
stock["cumulative_return"] = stock["nav"] - 1

# 8. 假设初始资金为10000元，计算理论财富
initial_capital = 10000.0
stock["wealth"] = initial_capital * stock["nav"]

# 9. 错误示范：直接累计相加日收益率
stock["wrong_sum_of_returns"] = stock["daily_return"].cumsum()

# 10. 用价格比验证累计净值
nav_from_price = (
    stock["adj_close"] / stock["adj_close"].iloc[0]
)

max_difference = (
    stock["nav"] - nav_from_price
).abs().max()

# 11. 输出前六行结果
print("=" * 55)
print("第03课：累计收益与理论持有净值")
print("=" * 55)

print("\n股票代码：", symbol)
print("行情记录数：", len(stock))
print("日期范围：", stock["date"].min(), "至", stock["date"].max())

print("\n前六行累计净值：")

columns = [
    "date",
    "adj_close",
    "daily_return",
    "nav",
    "cumulative_return",
    "wealth"
]

print(
    stock[columns].head(6).to_string(index=False)
)

# 12. 对比正确复利与错误直接相加
print("\n复利计算与直接相加对比：")

print(
    stock[
        [
            "date",
            "daily_return",
            "nav",
            "wrong_sum_of_returns"
        ]
    ].head(6).to_string(index=False)
)

# 13. 输出核验结果
print("\n计算核验：")
print("第一天日收益是否为NaN：",
      pd.isna(stock["daily_return"].iloc[0]))

print("第一天净值：", stock["nav"].iloc[0])
print("累计净值与价格比的最大差异：", max_difference)

# 14. 输出期末结果
last = stock.iloc[-1]

print("\n期末结果：")
print("期末日期：", last["date"])
print("期末复权收盘价：", last["adj_close"])
print("期末净值：", last["nav"])
print("累计收益率：", f"{last['cumulative_return']:.2%}")
print("10000元理论财富：", f"{last['wealth']:.2f}")
print("直接相加日收益率：",
      f"{last['wrong_sum_of_returns']:.2%}")

# 15. 保存结果
output_path = project_dir / "my_cumulative_returns.csv"

stock.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n结果已保存：", output_path)
print("\n第03课完成！")
