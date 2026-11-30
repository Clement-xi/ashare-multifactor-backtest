
from pathlib import Path
import pandas as pd
import matplotlib

# 使用非交互式后端，直接保存图片
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter

# 1. 读取个人行情数据
project_dir = Path(__file__).resolve().parent
data_path = project_dir / "股票每日行情表.xlsx"

prices = pd.read_excel(
    data_path,
    dtype={"symbol": "string"},
    parse_dates=["date"]
)

# 2. 筛选股票并排序
symbol = "000001"

stock = prices.loc[prices["symbol"] == symbol].copy()
stock = stock.sort_values("date").reset_index(drop=True)

# 3. 检查数据
if stock.empty:
    raise ValueError("没有找到指定股票。")

if stock["adj_close"].isna().any():
    raise ValueError("复权收盘价存在缺失值。")

if (stock["adj_close"] <= 0).any():
    raise ValueError("复权收盘价存在非正数。")

# 4. 计算日收益率
stock["daily_return"] = (
    stock["adj_close"] / stock["adj_close"].shift(1) - 1
)

# 5. 计算累计净值
growth_factor = 1 + stock["daily_return"]
growth_factor.iloc[0] = 1.0

stock["nav"] = growth_factor.cumprod(skipna=False)

# 6. 计算截至当日的历史最高净值
stock["running_peak"] = stock["nav"].cummax(skipna=False)

# 7. 计算每日回撤
stock["drawdown"] = (
    stock["nav"] / stock["running_peak"] - 1
)

# 8. 计算最大回撤
max_drawdown_signed = stock["drawdown"].min()
max_drawdown = -max_drawdown_signed

# 9. 找到最深回撤的谷底
trough_index = stock["drawdown"].idxmin()

# 在谷底之前寻找对应的最高净值
peak_index = stock.loc[:trough_index, "nav"].idxmax()

peak = stock.loc[peak_index]
trough = stock.loc[trough_index]

# 10. 计算期末累计收益
final_return = stock["nav"].iloc[-1] - 1

# 11. 输出前六行
print("=" * 55)
print("第04课：净值、回撤与最大回撤")
print("=" * 55)

print("\n前六行结果：")
print(
    stock[
        ["date", "nav", "running_peak", "drawdown"]
    ].head(6).to_string(index=False)
)

# 12. 输出最大回撤信息
print("\n最大回撤分析：")
print("期末累计收益率：", f"{final_return:.2%}")
print("最大回撤（带负号）：", f"{max_drawdown_signed:.2%}")
print("最大回撤幅度：", f"{max_drawdown:.2%}")

print("\n峰值日期：", peak["date"])
print("峰值净值：", peak["nav"])

print("\n谷底日期：", trough["date"])
print("谷底净值：", trough["nav"])

# 13. 绘制净值与回撤图
plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "DejaVu Sans"
]
plt.rcParams["axes.unicode_minus"] = False

fig, (ax_nav, ax_dd) = plt.subplots(
    2, 1,
    figsize=(13, 8),
    sharex=True,
    gridspec_kw={"height_ratios": [2, 1]}
)

fig.suptitle(
    f"{symbol} 净值曲线与最大回撤",
    fontsize=16
)

# 上图：净值与历史最高净值
ax_nav.plot(
    stock["date"],
    stock["nav"],
    label="累计净值",
    linewidth=1.5
)

ax_nav.plot(
    stock["date"],
    stock["running_peak"],
    linestyle="--",
    label="历史最高净值",
    linewidth=1.2
)

ax_nav.scatter(
    peak["date"],
    peak["nav"],
    marker="o",
    label="峰值"
)

ax_nav.scatter(
    trough["date"],
    trough["nav"],
    marker="v",
    label="谷底"
)

ax_nav.annotate(
    f"峰值 {peak['date']:%Y-%m-%d}",
    xy=(peak["date"], peak["nav"]),
    xytext=(10, 15),
    textcoords="offset points"
)

ax_nav.annotate(
    f"谷底 {trough['date']:%Y-%m-%d}",
    xy=(trough["date"], trough["nav"]),
    xytext=(10, -20),
    textcoords="offset points"
)

ax_nav.axhline(1, linestyle=":", linewidth=0.8)
ax_nav.set_ylabel("NAV")
ax_nav.legend()
ax_nav.grid(alpha=0.2)

# 下图：每日回撤
ax_dd.plot(
    stock["date"],
    stock["drawdown"],
    linewidth=1
)

ax_dd.fill_between(
    stock["date"],
    stock["drawdown"],
    0,
    alpha=0.2
)

ax_dd.axhline(0, linewidth=0.8)
ax_dd.yaxis.set_major_formatter(
    PercentFormatter(xmax=1.0)
)

ax_dd.set_ylabel("Drawdown")
ax_dd.set_xlabel("Date")
ax_dd.grid(alpha=0.2)

# 日期格式
ax_dd.xaxis.set_major_locator(
    mdates.YearLocator()
)
ax_dd.xaxis.set_major_formatter(
    mdates.DateFormatter("%Y")
)

plt.tight_layout()

# 14. 保存图表
output_path = project_dir / "my_drawdown.png"

plt.savefig(
    output_path,
    dpi=180,
    bbox_inches="tight"
)

plt.close()

# 15. 保存完整计算结果
csv_path = project_dir / "my_drawdown.csv"

stock.to_csv(
    csv_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n图表已保存：", output_path)
print("计算结果已保存：", csv_path)

print("\n第04课完成！")
