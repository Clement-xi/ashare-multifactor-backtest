
"""第06课：计算全部股票的20日动量并进行横截面排名。"""

from pathlib import Path
import pandas as pd

# ==================================================
# 1. 读取个人行情数据
# ==================================================

project_dir = Path(__file__).resolve().parent
data_path = project_dir / "股票每日行情表.xlsx"

prices = pd.read_excel(
    data_path,
    dtype={"symbol": "string"},
    parse_dates=["date"]
)

prices["symbol"] = prices["symbol"].str.strip()
prices["date"] = pd.to_datetime(prices["date"])

# 检查必要字段
required_columns = ["date", "symbol", "adj_close"]

for column in required_columns:
    if column not in prices.columns:
        raise ValueError(f"缺少必要字段：{column}")

prices = prices.dropna(subset=["date", "symbol"]).copy()

# ==================================================
# 2. 设置研究参数
# ==================================================

lookback = 20
signal_date = pd.Timestamp("2020-01-23")
focus_symbol = "000001"

# 股票池
symbols = sorted(prices["symbol"].unique())

print("=" * 65)
print("第06课：同一日期的股票20日动量排名")
print("=" * 65)

print("股票数量：", len(symbols))
print("研究日期：", signal_date.date())
print("回看窗口：", lookback)

# 检查同一股票同一日期是否重复
duplicate_count = prices.duplicated(
    subset=["symbol", "date"]
).sum()

if duplicate_count > 0:
    raise ValueError(
        f"发现 {duplicate_count} 条重复的股票-日期记录，请先检查数据。"
    )

# ==================================================
# 3. 构造共同日期序列
# ==================================================

# 使用Excel中全部股票日期的并集。
# 这不是独立交易所日历，但能避免不同股票日期错位。
calendar = pd.DatetimeIndex(
    sorted(prices["date"].dropna().unique())
)



print("共同日期数量：", len(calendar))

# ==================================================
# 4. 逐只股票计算20日动量
# ==================================================

factor_tables = []

for symbol, stock in prices.groupby("symbol", sort=True):

    stock = stock.sort_values("date").copy()

    # 对齐共同日期，不填补缺失价格
    stock = (
        stock.set_index("date")
        .reindex(calendar)
        .rename_axis("date")
        .reset_index()
    )

    stock["symbol"] = symbol

    # 非正价格视为无效
    close = stock["adj_close"].where(
        stock["adj_close"] > 0
    )

    # 20个共同日期位置之前的价格
    stock["start_date"] = stock["date"].shift(lookback)

    stock["price_20_sessions_ago"] = close.shift(lookback)

    # 检查当前及此前20个日期位置是否全部有效
    valid_price_count = close.rolling(
        window=lookback + 1,
        min_periods=lookback + 1
    ).count()

    # 计算20日动量
    stock["momentum_20"] = (
        close / stock["price_20_sessions_ago"] - 1
    )

    # 要求21个价格全部有效
    stock["momentum_20"] = stock["momentum_20"].where(
        valid_price_count == lookback + 1
    )

    # 百分数展示列
    stock["momentum_20_pct"] = (
        stock["momentum_20"] * 100
    )

    factor_tables.append(
        stock[
            [
                "date",
                "symbol",
                "start_date",
                "adj_close",
                "price_20_sessions_ago",
                "momentum_20",
                "momentum_20_pct"
            ]
        ]
    )

# ==================================================
# 5. 合并所有股票的历史因子
# ==================================================

factor_values = pd.concat(
    factor_tables,
    ignore_index=True
)

print("\n全部历史因子数据：")
print("总记录数：", len(factor_values))
print(
    "缺失动量记录数：",
    int(factor_values["momentum_20"].isna().sum())
)
print(
    "有效动量记录数：",
    int(factor_values["momentum_20"].notna().sum())
)

# ==================================================
# 6. 选择同一个日期进行横截面比较
# ==================================================

snapshot = factor_values.loc[
    factor_values["date"] == signal_date
].copy()

if snapshot.empty:
    raise ValueError(
        f"数据中不存在研究日期 {signal_date.date()}，"
        "请检查日期范围后再选择研究日期。"
    )

ranked = snapshot.dropna(
    subset=["momentum_20"]
).copy()

if ranked.empty:
    raise ValueError("该日期没有有效动量，请检查数据。")

# ==================================================
# 7. 动量降序排名
# ==================================================

# 动量越高，展示位置越靠前。
# 同分时按股票代码升序，保证展示顺序确定。
ranked = ranked.sort_values(
    ["momentum_20", "symbol"],
    ascending=[False, True]
).reset_index(drop=True)

# 展示名次，不是Spearman计算使用的平均秩
ranked["rank"] = range(1, len(ranked) + 1)

ranked["momentum_20_pct"] = (
    ranked["momentum_20"] * 100
)

# ==================================================
# 8. 输出当日截面统计
# ==================================================

print("\n" + "=" * 65)
print("横截面统计")
print("=" * 65)

print("研究日期：", signal_date.date())
print("当日股票记录数：", len(snapshot))
print("有效动量数量：", len(ranked))
print(
    "缺失动量数量：",
    int(snapshot["momentum_20"].isna().sum())
)

print("\n20日动量前10名：")

print(
    ranked[
        ["rank", "symbol", "momentum_20", "momentum_20_pct"]
    ].head(10).to_string(index=False)
)

# ==================================================
# 9. 查看000001的排名
# ==================================================

print("\n" + "=" * 65)
print(f"{focus_symbol} 排名追溯")
print("=" * 65)

focus = ranked.loc[
    ranked["symbol"] == focus_symbol
]

if focus.empty:
    print(
        f"{focus_symbol} 在该日期没有有效动量，"
        "或不属于当前有效股票池。"
    )
else:
    focus = focus.iloc[0]

    print("研究日期：", focus["date"])
    print("展示名次：", int(focus["rank"]))
    print("有效股票数量：", len(ranked))
    print("20日动量：", f"{focus['momentum_20']:.8%}")
    print("动量百分数：", f"{focus['momentum_20_pct']:.6f}%")
    print("窗口起点：", focus["start_date"])
    print("起点价格：", focus["price_20_sessions_ago"])
    print("终点价格：", focus["adj_close"])

# ==================================================
# 10. 保存完整历史因子和当日排名
# ==================================================

history_path = project_dir / "my_momentum_history.csv"

ranking_path = project_dir / "my_cross_section_ranking.csv"

factor_values.to_csv(
    history_path,
    index=False,
    encoding="utf-8-sig"
)

ranked.to_csv(
    ranking_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n文件保存成功：")
print(history_path)
print(ranking_path)

print("\n第06课完成！")
