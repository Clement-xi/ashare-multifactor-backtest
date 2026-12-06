
"""第九课：A股原始20日动量五分组收益检验。

数据来源：个人项目 SQLite 数据库
研究内容：
1. 20日原始动量
2. 月末五分组
3. 理论持有期组收益
4. G5-G1收益差
5. 分区、年度统计及可视化

注意：组收益是理论等权毛收益，不代表真实多空策略净收益。
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter

from ashare_data.loader import load_prices, trading_days


# ============================================================
# 1. 项目路径与研究参数
# ============================================================

project_dir = Path(__file__).resolve().parent

output_dir = project_dir / "runs" / "quintile_returns"
output_dir.mkdir(parents=True, exist_ok=True)

lookback = 20
n_groups = 5

study_start = pd.Timestamp("2020-01-01")
study_end = pd.Timestamp("2025-12-31")

splits = {
    "development": (
        pd.Timestamp("2020-01-01"),
        pd.Timestamp("2022-12-31"),
    ),
    "validation": (
        pd.Timestamp("2023-01-01"),
        pd.Timestamp("2023-12-31"),
    ),
    "test": (
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2025-12-31"),
    ),
}


# ============================================================
# 2. 从SQLite读取行情和交易日历
# ============================================================

prices = load_prices()
days = trading_days()

if prices.empty:
    raise ValueError("SQLite行情表没有读取到数据。")

if len(days) == 0:
    raise ValueError("SQLite交易日历为空。")

required_columns = {
    "date", "symbol", "adj_open", "adj_close"
}

missing_columns = required_columns - set(prices.columns)

if missing_columns:
    raise ValueError(
        f"行情表缺少字段：{sorted(missing_columns)}"
    )

if prices.duplicated(["date", "symbol"]).any():
    raise ValueError("行情表存在重复的 date-symbol 记录。")

prices = prices.sort_values(
    ["symbol", "date"]
).copy()

days = pd.DatetimeIndex(days).sort_values()

symbols = sorted(prices["symbol"].dropna().unique())

print("SQLite数据读取成功")
print("行情记录数：", len(prices))
print("股票数量：", len(symbols))
print("交易日数量：", len(days))
print("行情日期范围：", prices["date"].min(), "至", prices["date"].max())


# ============================================================
# 3. 计算每只股票的20日原始动量
# ============================================================

factor_tables = []

for symbol, stock in prices.groupby("symbol", sort=True):

    # 按独立交易日历对齐
    stock = (
        stock.sort_values("date")
        .set_index("date")
        .reindex(days)
        .rename_axis("date")
        .reset_index()
    )

    stock["symbol"] = symbol

    close = stock["adj_close"].where(
        stock["adj_close"] > 0
    )

    # 需要连续完整的21个价格观察点
    count = close.rolling(
        lookback + 1,
        min_periods=lookback + 1
    ).count()

    stock["momentum_20"] = (
        close / close.shift(lookback) - 1
    ).where(count == lookback + 1)

    factor_tables.append(
        stock[["date", "symbol", "momentum_20"]]
    )

factor_values = pd.concat(
    factor_tables,
    ignore_index=True
)

print("\n20日动量计算完成")


# ============================================================
# 4. 确定每个月最后一个交易日
# ============================================================

month_ends = (
    pd.Series(days, index=days)
    .groupby(days.to_period("M"))
    .last()
)

signal_dates = pd.DatetimeIndex(
    month_ends.to_numpy()
)


def next_session(date):
    """获取指定交易日的下一交易日。"""

    if pd.isna(date):
        return pd.NaT

    position = days.get_loc(date)

    if position + 1 >= len(days):
        return pd.NaT

    return days[position + 1]


# ============================================================
# 5. 构建未来收益标签
# ============================================================

# 注意：
# 标签只负责事后评价。
# 分组时不会使用未来收益。

label_tables = []

for i, signal_date in enumerate(signal_dates):

    if not study_start <= signal_date <= study_end:
        continue

    split = next(
        (
            name
            for name, bounds in splits.items()
            if bounds[0] <= signal_date <= bounds[1]
        ),
        None
    )

    if split is None:
        continue

    next_signal = (
        signal_dates[i + 1]
        if i + 1 < len(signal_dates)
        else pd.NaT
    )

    entry_date = next_session(signal_date)
    exit_date = next_session(next_signal)

    # 不完整持有期不生成有效标签
    if pd.isna(entry_date) or pd.isna(exit_date):
        continue

    split_start, split_end = splits[split]

    # 信号、入场、退出日期必须处于同一分区
    if not (
        split_start
        <= signal_date
        <= entry_date
        <= exit_date
        <= split_end
    ):
        continue

    # 以全部股票代码为基础保留成员
    labels = pd.DataFrame({
        "date": signal_date,
        "symbol": symbols,
        "entry_date": entry_date,
        "exit_date": exit_date,
        "split": split,
    })

    # 取得入场日复权开盘价
    entry = (
        prices.loc[
            prices["date"] == entry_date,
            ["symbol", "adj_open"]
        ]
        .rename(columns={
            "adj_open": "entry_open"
        })
    )

    # 取得退出日复权开盘价
    exit_ = (
        prices.loc[
            prices["date"] == exit_date,
            ["symbol", "adj_open"]
        ]
        .rename(columns={
            "adj_open": "exit_open"
        })
    )

    labels = labels.merge(
        entry,
        on="symbol",
        how="left",
        validate="one_to_one"
    )

    labels = labels.merge(
        exit_,
        on="symbol",
        how="left",
        validate="one_to_one"
    )

    valid_price = (
        labels["entry_open"].notna()
        & labels["exit_open"].notna()
        & (labels["entry_open"] > 0)
        & (labels["exit_open"] > 0)
    )

    labels["forward_return"] = np.nan

    labels.loc[valid_price, "forward_return"] = (
        labels.loc[valid_price, "exit_open"]
        / labels.loc[valid_price, "entry_open"]
        - 1
    )

    label_tables.append(
        labels[
            [
                "date",
                "symbol",
                "entry_date",
                "exit_date",
                "split",
                "forward_return",
            ]
        ]
    )

if not label_tables:
    raise ValueError("没有生成有效未来收益标签，请检查研究区间。")

labels = pd.concat(
    label_tables,
    ignore_index=True
)

print("未来收益标签生成完成")
print("标签记录数：", len(labels))


# ============================================================
# 6. 先分组，再关联未来收益
# ============================================================

member_tables = []
group_records = []

for signal_date, period_labels in labels.groupby(
    "date",
    sort=True
):

    split = period_labels["split"].iloc[0]

    # 只使用信号日已经知道的动量
    cross = factor_values.loc[
        factor_values["date"] == signal_date
    ].dropna(
        subset=["momentum_20"]
    ).copy()

    # 有效股票不足5只，无法完成五分组
    if (
        len(cross) < n_groups
        or cross["momentum_20"].nunique() < 2
    ):

        for group in range(1, n_groups + 1):

            group_records.append({
                "date": signal_date,
                "split": split,
                "group": group,
                "n_assigned": 0,
                "n_valid": 0,
                "group_return": np.nan,
                "status": "insufficient_factor",
            })

        continue

    # 低动量排在前面
    rank_low_to_high = cross[
        "momentum_20"
    ].rank(
        method="average",
        ascending=True
    )

    # 计算五分组
    cross["group"] = (
        np.floor(
            (rank_low_to_high - 1)
            * n_groups
            / len(cross)
        ) + 1
    ).astype(int)

    # 防止浮点边界或异常排名造成超出分组范围
    cross["group"] = cross["group"].clip(
        lower=1,
        upper=n_groups
    )

    # 分组确定后，才关联未来收益
    paired = cross.merge(
        period_labels,
        on=["date", "symbol"],
        how="left",
        validate="one_to_one"
    )

    member_tables.append(paired)

    # ========================================================
    # 7. 计算每组收益
    # ========================================================

    for group in range(1, n_groups + 1):

        members = paired.loc[
            paired["group"] == group
        ]

        n_assigned = len(members)

        n_valid = int(
            members["forward_return"].notna().sum()
        )

        # 必须组内所有成员都有完整标签
        status = (
            "ok"
            if n_assigned > 0 and n_valid == n_assigned
            else "incomplete_group"
        )

        group_return = (
            members["forward_return"].mean()
            if status == "ok"
            else np.nan
        )

        group_records.append({
            "date": signal_date,
            "split": split,
            "group": group,
            "n_assigned": n_assigned,
            "n_valid": n_valid,
            "group_return": group_return,
            "status": status,
        })


if member_tables:
    membership = pd.concat(
        member_tables,
        ignore_index=True
    )
else:
    membership = pd.DataFrame()

group_table = pd.DataFrame(group_records)


# ============================================================
# 8. 只保留五组收益都完整的共同月份
# ============================================================

wide = group_table.pivot(
    index=["date", "split"],
    columns="group",
    values="group_return"
)

wide = wide.reindex(
    columns=range(1, n_groups + 1)
)

comparison = (
    wide.dropna(
        subset=[1, 2, 3, 4, 5]
    )
    .reset_index()
)

if comparison.empty:
    raise ValueError(
        "没有完整的五分组持有期，请检查数据覆盖和标签完整性。"
    )

# G5减G1
comparison["spread"] = (
    comparison[5] - comparison[1]
)


# ============================================================
# 9. 计算各阶段五组平均收益
# ============================================================

used_groups = group_table.loc[
    group_table["date"].isin(comparison["date"])
].copy()

group_summary = (
    used_groups.groupby(
        ["split", "group"],
        sort=False
    )
    .agg(
        n_months=("group_return", "count"),
        mean_return=("group_return", "mean")
    )
    .reset_index()
)


# ============================================================
# 10. 计算G5-G1收益差及单调性
# ============================================================

spread_records = []

for split in splits:

    values = comparison.loc[
        comparison["split"] == split,
        "spread"
    ]

    means = (
        group_summary.loc[
            group_summary["split"] == split
        ]
        .set_index("group")["mean_return"]
    )

    ordered_means = means.reindex(
        range(1, n_groups + 1)
    )

    # 判断五组平均收益是否逐级不下降
    monotonic = (
        bool(
            (ordered_means.diff().dropna() >= 0).all()
        )
        if ordered_means.notna().all()
        else None
    )

    spread_records.append({
        "split": split,
        "n_months": len(values),
        "mean_spread": values.mean(),
        "spread_std": values.std(ddof=1),
        "positive_months": int((values > 0).sum()),
        "positive_share": (values > 0).mean(),
        "increasing_group_means": monotonic,
    })

spread_summary = pd.DataFrame(
    spread_records
)

# 按年份统计
yearly_spread = (
    comparison.groupby(
        comparison["date"].dt.year
    )["spread"]
    .agg(
        n_months="count",
        mean_spread="mean"
    )
    .reset_index()
    .rename(columns={
        "date": "signal_year"
    })
)


# ============================================================
# 11. 保留全部月份，包括被排除月份
# ============================================================

review_dates = signal_dates[
    (signal_dates >= study_start)
    & (signal_dates <= study_end)
]

monthly = (
    comparison.rename(
        columns={
            group: f"G{group}"
            for group in range(1, n_groups + 1)
        }
    )
    .set_index("date")
    .reindex(review_dates)
    .rename_axis("date")
    .reset_index()
)

# 恢复全部信号月份对应的样本区间
def get_split(date):
    for name, bounds in splits.items():
        if bounds[0] <= date <= bounds[1]:
            return name
    return None


monthly["split"] = monthly["date"].map(
    get_split
)

monthly["status"] = np.where(
    monthly["spread"].notna(),
    "ok",
    "excluded_label_or_group"
)


# ============================================================
# 12. 保存六份CSV结果
# ============================================================

output_files = {
    "group_membership.csv": membership,
    "monthly_group_returns.csv": group_table,
    "group_summary.csv": group_summary,
    "monthly_spread.csv": monthly,
    "spread_summary.csv": spread_summary,
    "yearly_spread.csv": yearly_spread,
}

for filename, frame in output_files.items():

    frame.to_csv(
        output_dir / filename,
        index=False,
        date_format="%Y-%m-%d"
    )


# ============================================================
# 13. 绘制五分组收益与月度收益差
# ============================================================

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "DejaVu Sans",
]

plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 11

fig = plt.figure(
    figsize=(12, 8.4),
    layout="constrained"
)

grid = fig.add_gridspec(
    2,
    3,
    height_ratios=[1, 1.15]
)

split_labels = {
    "development": "开发期",
    "validation": "验证期",
    "test": "测试期",
}

means_all = group_summary["mean_return"]

lower = min(
    -0.005,
    means_all.min() - 0.005
)

upper = max(
    0.005,
    means_all.max() + 0.006
)

# 上排：三个阶段的五组平均收益
for column, split in enumerate(splits):

    ax = fig.add_subplot(
        grid[0, column]
    )

    block = (
        group_summary.loc[
            group_summary["split"] == split
        ]
        .set_index("group")
    )

    values = block["mean_return"].reindex(
        range(1, n_groups + 1)
    )

    count = spread_summary.loc[
        spread_summary["split"] == split,
        "n_months"
    ].iloc[0]

    ax.bar(
        range(1, n_groups + 1),
        values,
        color="#3268A8",
        width=0.65
    )

    ax.axhline(
        0,
        color="#747D86",
        linewidth=0.8
    )

    for group, value in values.items():

        if pd.notna(value):

            ax.annotate(
                f"{value:.2%}",
                xy=(group, value),
                xytext=(
                    0,
                    5 if value >= 0 else -6
                ),
                textcoords="offset points",
                ha="center",
                va=(
                    "bottom"
                    if value >= 0
                    else "top"
                ),
                fontsize=9
            )

    ax.set_title(
        f"{split_labels[split]}：{count} 个有效持有期",
        fontsize=12
    )

    ax.set_xticks(
        range(1, n_groups + 1),
        [f"G{g}" for g in range(1, n_groups + 1)]
    )

    ax.set_xlabel("低动量 G1 → 高动量 G5")
    ax.set_ylim(lower, upper)

    ax.yaxis.set_major_formatter(
        PercentFormatter(
            xmax=1,
            decimals=1
        )
    )

    if column == 0:
        ax.set_ylabel("平均持有期收益（非年化）")

    ax.grid(
        axis="y",
        color="#DCE2E8",
        linewidth=0.7
    )

    ax.set_axisbelow(True)

    ax.spines[["top", "right"]].set_visible(False)


# 下排：每个月G5-G1收益差
ax = fig.add_subplot(
    grid[1, :]
)

ax.plot(
    monthly["date"],
    monthly["spread"] * 100,
    color="#3268A8",
    marker="o",
    markersize=3,
    linewidth=1.2,
    label="每期 G5-G1"
)

ax.axhline(
    0,
    color="#747D86",
    linewidth=0.9
)

for index, (split, bounds) in enumerate(splits.items()):

    block = monthly.loc[
        monthly["split"] == split
    ]

    mean = spread_summary.loc[
        spread_summary["split"] == split,
        "mean_spread"
    ].iloc[0]

    if pd.notna(mean) and not block.empty:

        ax.hlines(
            mean * 100,
            block["date"].min(),
            block["date"].max(),
            color="#B46A31",
            linestyle="--",
            linewidth=1.3,
            label="分区平均差值" if index == 0 else None
        )

    if index > 0:
        ax.axvline(
            bounds[0],
            color="#AEB7BF",
            linestyle=":",
            linewidth=0.8
        )

tick_indices = sorted({
    0,
    len(monthly) // 3,
    len(monthly) * 2 // 3,
    len(monthly) - 1
})

ax.set_xticks(
    monthly["date"].iloc[tick_indices]
)

ax.xaxis.set_major_formatter(
    mdates.DateFormatter("%Y-%m")
)

ax.set_xlim(
    monthly["date"].iloc[0],
    monthly["date"].iloc[-1]
)

ax.set_ylabel(
    "高组减低组的收益差（百分点）"
)

ax.set_xlabel(
    "信号月份（空缺未补零；理论开盘到开盘毛收益）"
)

ax.legend(
    loc="upper left",
    frameon=False,
    fontsize=10,
    ncols=2
)

ax.grid(
    axis="y",
    color="#DCE2E8",
    linewidth=0.7
)

ax.spines[["top", "right"]].set_visible(False)

fig.suptitle(
    "A股原始20日动量五分组收益检验",
    fontsize=17
)

fig.savefig(
    output_dir / "quintile_returns.png",
    dpi=180
)

plt.close(fig)


# ============================================================
# 14. 输出运行结果
# ============================================================

print("\nA股数据；原始20日动量；五分组理论收益；未扣交易成本。")

print("\n完整持有期数：", len(comparison))

print("组收益记录数：", len(group_table))

print(
    "每组股票数量分布：",
    group_table["n_assigned"].value_counts().to_dict()
)

print("\n首期五分组：")
first_date = comparison["date"].min()

print(
    group_table.loc[
        group_table["date"] == first_date
    ].to_string(index=False)
)

print("\n各分区、各组平均持有期收益：")
print(
    group_summary.to_string(index=False)
)

print("\nG5-G1收益差汇总：")
print(
    spread_summary.to_string(index=False)
)

print("\n按信号年份统计G5-G1：")
print(
    yearly_spread.to_string(index=False)
)

print("\n月份状态计数：")
print(
    monthly["status"].value_counts().to_string()
)

print("\n结果目录：", output_dir)

print(
    "\n注意：G5-G1是理论收益差，"
    "没有模拟卖空、保证金、资金占用及交易成本。"
)
