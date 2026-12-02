
"""
第07课：原始动量与未来收益的配对（个人A股数据版）

研究目标：
检验过去20个交易日动量较高的股票，
在随后一个持有期内，未来收益排名是否也相对靠前。

注意：
1. 使用个人股票每日行情表.xlsx。
2. 使用2020-01-23作为信号日。
3. 使用2020-02-03开盘价作为理论入场价。
4. 使用2020-03-02开盘价作为理论退出价。
5. 未来收益只用于事后检验，不参与历史动量计算。
"""

from pathlib import Path
import pandas as pd


# ============================================================
# 1. 文件路径与研究参数
# ============================================================

project_dir = Path(__file__).resolve().parent

data_path = project_dir / "股票每日行情表.xlsx"

output_path = project_dir / "my_forward_returns_rank_ic.csv"

lookback = 20

# 个人数据中2020年1月最后一个可用交易日
signal_date = pd.Timestamp("2020-01-23")

# 理论入场日和退出日
entry_date = pd.Timestamp("2020-02-03")
next_signal_date = pd.Timestamp("2020-02-28")
exit_date = pd.Timestamp("2020-03-02")

focus_symbol = "000001"


# ============================================================
# 2. 读取个人行情数据
# ============================================================

prices = pd.read_excel(
    data_path,
    dtype={"symbol": "string"},
    parse_dates=["date"]
)

prices["symbol"] = prices["symbol"].str.strip()
prices["date"] = pd.to_datetime(prices["date"])

# 检查必要字段
required_columns = {
    "date",
    "symbol",
    "adj_close",
    "adj_open"
}

missing_columns = required_columns - set(prices.columns)

if missing_columns:
    raise ValueError(
        f"行情文件缺少必要字段：{missing_columns}"
    )

# 检查股票代码和日期
if prices["symbol"].isna().any():
    raise ValueError("股票代码存在缺失值，请检查原始数据。")

if prices["date"].isna().any():
    raise ValueError("日期存在缺失值，请检查原始数据。")

# 检查同一股票同一日期是否有重复记录
duplicates = prices.duplicated(
    subset=["symbol", "date"]
)

if duplicates.any():
    raise ValueError(
        f"发现 {duplicates.sum()} 条重复的股票-日期记录，"
        "请先检查原始行情数据。"
    )

prices = prices.sort_values(
    ["symbol", "date"]
).copy()

symbols = sorted(prices["symbol"].unique())

print("=" * 65)
print("第07课：原始动量与未来收益的配对")
print("=" * 65)

print("股票数量：", len(symbols))
print("研究日期：", signal_date.date())
print("入场日期：", entry_date.date())
print("下一信号日期：", next_signal_date.date())
print("退出日期：", exit_date.date())


# ============================================================
# 3. 检查研究日期是否存在
# ============================================================

calendar = pd.DatetimeIndex(
    sorted(prices["date"].dropna().unique())
)

required_dates = [
    signal_date,
    entry_date,
    next_signal_date,
    exit_date
]

for date in required_dates:
    if date not in calendar:
        raise ValueError(
            f"行情数据中不存在日期 {date.date()}，"
            "请检查个人数据的日期范围。"
        )

print("\n四个研究日期均存在于个人行情数据中。")


# ============================================================
# 4. 按股票分别计算20日原始动量
# ============================================================

factor_tables = []

for symbol, stock in prices.groupby(
    "symbol",
    sort=True
):
    # 按日期排序
    stock = stock.sort_values("date").copy()

    # 对齐共同日期序列，缺失交易日保留为空
    stock = (
        stock.set_index("date")
        .reindex(calendar)
        .rename_axis("date")
        .reset_index()
    )

    stock["symbol"] = symbol

    # 只保留正数价格
    close = stock["adj_close"].where(
        stock["adj_close"] > 0
    )

    # 计算20个交易日之前的价格
    previous_close = close.shift(lookback)

    # 检查21个价格是否全部有效
    valid_count = close.rolling(
        lookback + 1,
        min_periods=lookback + 1
    ).count()

    # 计算原始20日动量
    stock["momentum_20"] = (
        close / previous_close - 1
    ).where(valid_count == lookback + 1)

    factor_tables.append(
        stock[["date", "symbol", "momentum_20"]]
    )

factor_values = pd.concat(
    factor_tables,
    ignore_index=True
)

print("\n历史动量计算完成")
print("历史因子记录数：", len(factor_values))
print(
    "有效动量记录数：",
    factor_values["momentum_20"].notna().sum()
)
print(
    "缺失动量记录数：",
    factor_values["momentum_20"].isna().sum()
)


# ============================================================
# 5. 提取信号日的股票动量
# ============================================================

snapshot = factor_values.loc[
    factor_values["date"] == signal_date
].copy()

print("\n信号日股票数量：", len(snapshot))


# ============================================================
# 6. 提取理论入场价格和退出价格
# ============================================================

# 入场价格：2020-02-03复权开盘价
entry_prices = prices.loc[
    prices["date"] == entry_date,
    ["symbol", "adj_open"]
].rename(
    columns={"adj_open": "entry_open"}
)

# 退出价格：2020-03-02复权开盘价
exit_prices = prices.loc[
    prices["date"] == exit_date,
    ["symbol", "adj_open"]
].rename(
    columns={"adj_open": "exit_open"}
)


# ============================================================
# 7. 按股票代码匹配历史动量和未来价格
# ============================================================

paired = snapshot.merge(
    entry_prices,
    on="symbol",
    how="left",
    validate="one_to_one"
)

paired = paired.merge(
    exit_prices,
    on="symbol",
    how="left",
    validate="one_to_one"
)

# 删除缺失价格或缺失动量
paired = paired.dropna(
    subset=[
        "momentum_20",
        "entry_open",
        "exit_open"
    ]
).copy()

# 只保留正数价格
paired = paired.loc[
    (paired["entry_open"] > 0)
    & (paired["exit_open"] > 0)
].copy()

excluded_count = len(snapshot) - len(paired)

print("\n有效配对股票数：", len(paired))
print("因缺失或无效数据排除的股票数：", excluded_count)

if len(paired) < 5:
    raise ValueError(
        "有效配对股票不足5只，无法进行可靠的Rank IC计算。"
    )


# ============================================================
# 8. 计算未来收益
# ============================================================

paired["forward_return"] = (
    paired["exit_open"] / paired["entry_open"] - 1
)

# 检查数据是否存在变化
if paired["momentum_20"].nunique() < 2:
    raise ValueError("动量数据没有足够的差异，无法计算Rank IC。")

if paired["forward_return"].nunique() < 2:
    raise ValueError("未来收益没有足够的差异，无法计算Rank IC。")


# ============================================================
# 9. 分别计算动量排名和未来收益排名
# ============================================================

# 两者都按照从大到小排名
# method="average"：并列数值使用平均排名

paired["factor_rank"] = paired[
    "momentum_20"
].rank(
    method="average",
    ascending=False
)

paired["return_rank"] = paired[
    "forward_return"
].rank(
    method="average",
    ascending=False
)


# ============================================================
# 10. 计算Rank IC
# ============================================================

rank_ic = paired["factor_rank"].corr(
    paired["return_rank"]
)


# ============================================================
# 11. 转换百分比，仅用于展示
# ============================================================

paired["momentum_pct"] = (
    paired["momentum_20"] * 100
)

paired["forward_return_pct"] = (
    paired["forward_return"] * 100
)

# 按历史动量排名排序
view = paired.sort_values(
    ["factor_rank", "symbol"]
).reset_index(drop=True)


# ============================================================
# 12. 输出结果
# ============================================================

print("\n" + "=" * 65)
print("未来收益与原始动量配对结果")
print("=" * 65)

print("信号日收盘：", signal_date.date())
print("理论入场日开盘：", entry_date.date())
print("下一信号日收盘：", next_signal_date.date())
print("理论退出日开盘：", exit_date.date())

print("\n原始动量前10名及其未来表现：")

display_columns = [
    "symbol",
    "momentum_pct",
    "factor_rank",
    "forward_return_pct",
    "return_rank"
]

print(
    view[display_columns]
    .head(10)
    .to_string(index=False)
)

print("\n" + "=" * 65)
print("Rank IC统计")
print("=" * 65)

print("有效配对股票数：", len(paired))
print(f"原始动量 Rank IC：{rank_ic:.6f}")

if rank_ic > 0:
    print("结果解释：历史动量排名与未来收益排名呈正向关系。")
elif rank_ic < 0:
    print("结果解释：历史动量排名与未来收益排名呈反向关系。")
else:
    print("结果解释：两者的排名相关性为零。")


# ============================================================
# 13. 追踪000001
# ============================================================

focus = paired.loc[
    paired["symbol"] == focus_symbol
]

print("\n" + "=" * 65)
print(f"{focus_symbol} 排名追踪")
print("=" * 65)

if not focus.empty:
    row = focus.iloc[0]

    print("入场价格：", row["entry_open"])
    print("退出价格：", row["exit_open"])

    print(
        f"未来收益：{row['forward_return']:.6%}"
    )

    print(
        "历史动量："
        f"{row['momentum_20']:.6%}"
    )

    print(
        "动量排名：",
        row["factor_rank"]
    )

    print(
        "未来收益排名：",
        row["return_rank"]
    )
else:
    print(
        f"{focus_symbol} 没有有效的完整配对数据。"
    )


# ============================================================
# 14. 保存配对结果
# ============================================================

paired.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n" + "=" * 65)
print("文件保存成功：")
print(output_path)

print("\n第07课运行完成！")
print("注意：未来收益是事后理论毛收益，不是策略净收益。")
