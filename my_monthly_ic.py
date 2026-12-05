
"""月度 Rank IC 研究：基于个人 A 股 SQLite 数据库。

计算内容：
1. 20 日原始动量
2. 月末信号日
3. 下一交易日开盘入场、下一个月末后的交易日开盘退出
4. 月度 Rank IC
5. 分区平均 IC、IC 标准差、未年化 ICIR
6. 年度 IC 汇总及月度 IC 图

数据来源：个人项目 ashare_data 数据层
"""

from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from ashare_data.loader import load_prices, trading_days


# ============================================================
# 1. 项目路径与研究参数
# ============================================================

project_dir = Path(__file__).resolve().parent

output_dir = project_dir / "runs" / "monthly_ic"
output_dir.mkdir(parents=True, exist_ok=True)

# 20 日动量
lookback = 20

# 研究区间
study_start = pd.Timestamp("2020-01-01")
study_end = pd.Timestamp("2025-12-31")

# 样本划分：暂时沿用参考教程的时间划分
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
# 2. 从 SQLite 读取行情和独立交易日历
# ============================================================

# 不只读取 2020 年之后的数据。
# 2019 年数据用于计算 2020 年初的 20 日动量。
prices = load_prices()

calendar = load_prices  # 不读取行情表来代替交易日历

days = trading_days()

if prices.empty:
    raise ValueError("SQLite 行情表没有读取到数据。")

if len(days) == 0:
    raise ValueError("SQLite 交易日历没有读取到数据。")

required_columns = {
    "date",
    "symbol",
    "adj_open",
    "adj_close",
}

missing_columns = required_columns - set(prices.columns)

if missing_columns:
    raise ValueError(f"行情表缺少必要字段：{sorted(missing_columns)}")

if prices.duplicated(["date", "symbol"]).any():
    raise ValueError("行情表存在重复的 date-symbol 记录，请先检查数据。")

prices = prices.sort_values(["symbol", "date"]).copy()

days = pd.DatetimeIndex(days).sort_values()

print("SQLite 数据读取成功")
print("行情记录数：", len(prices))
print("股票数量：", prices["symbol"].nunique())
print("交易日数量：", len(days))
print("行情日期范围：", prices["date"].min(), "至", prices["date"].max())
print("交易日历范围：", days.min(), "至", days.max())


# ============================================================
# 3. 计算每只股票的 20 日原始动量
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

    # 使用复权收盘价
    close = stock["adj_close"].where(stock["adj_close"] > 0)

    # 确保窗口内有完整的 21 个价格观察点
    count = close.rolling(
        lookback + 1,
        min_periods=lookback + 1,
    ).count()

    stock["momentum_20"] = (
        close / close.shift(lookback) - 1
    ).where(count == lookback + 1)

    factor_tables.append(
        stock[["date", "symbol", "momentum_20"]]
    )

factor_values = pd.concat(factor_tables, ignore_index=True)

print("\n20 日动量计算完成")


# ============================================================
# 4. 确定每个月最后一个交易日
# ============================================================

month_ends = (
    pd.Series(days, index=days)
    .groupby(days.to_period("M"))
    .last()
)

signal_dates = pd.DatetimeIndex(month_ends.to_numpy())


def next_session(date):
    """返回指定交易日的下一交易日；不存在则返回 NaT。"""

    if pd.isna(date):
        return pd.NaT

    position = days.get_loc(date)

    if position + 1 >= len(days):
        return pd.NaT

    return days[position + 1]


# ============================================================
# 5. 逐月计算 Forward Return 和 Rank IC
# ============================================================

records = []

for i, signal_date in enumerate(signal_dates):

    if not study_start <= signal_date <= study_end:
        continue

    # 判断当前信号日所属样本区间
    split = next(
        (
            name
            for name, bounds in splits.items()
            if bounds[0] <= signal_date <= bounds[1]
        ),
        None,
    )

    # 下一个月末信号日
    next_signal = (
        signal_dates[i + 1]
        if i + 1 < len(signal_dates)
        else pd.NaT
    )

    # 信号日之后的下一交易日开盘入场
    entry_date = next_session(signal_date)

    # 下一个月末之后的下一交易日开盘退出
    exit_date = next_session(next_signal)

    record = {
        "date": signal_date,
        "entry_date": entry_date,
        "exit_date": exit_date,
        "split": split,
        "ic": float("nan"),
        "n": 0,
        "status": "ok",
    }

    # 检查标签是否完整
    if pd.isna(entry_date):
        record["status"] = "incomplete_entry"

    elif pd.isna(exit_date):
        record["status"] = "incomplete_exit"

    elif split is None:
        record["status"] = "outside_split"

    else:
        begin, end = splits[split]

        # 信号、入场、退出三个日期必须处于同一个样本区间
        if not begin <= signal_date <= entry_date <= exit_date <= end:
            record["status"] = "cross_split"

    if record["status"] != "ok":
        records.append(record)
        continue

    # 取得当前月末的因子截面
    snapshot = factor_values.loc[
        factor_values["date"] == signal_date
    ].copy()

    # 入场日复权开盘价
    entry = (
        prices.loc[
            prices["date"] == entry_date,
            ["symbol", "adj_open"],
        ]
        .rename(columns={"adj_open": "entry_open"})
    )

    # 退出日复权开盘价
    exit_ = (
        prices.loc[
            prices["date"] == exit_date,
            ["symbol", "adj_open"],
        ]
        .rename(columns={"adj_open": "exit_open"})
    )

    # 将因子、入场价格、退出价格配对
    paired = snapshot.merge(
        entry,
        on="symbol",
        how="left",
        validate="one_to_one",
    )

    paired = paired.merge(
        exit_,
        on="symbol",
        how="left",
        validate="one_to_one",
    )

    # 删除缺失值和非正价格
    paired = paired.dropna(
        subset=["momentum_20", "entry_open", "exit_open"]
    ).copy()

    paired = paired.loc[
        (paired["entry_open"] > 0)
        & (paired["exit_open"] > 0)
    ].copy()

    # 计算未来开盘到开盘收益率
    paired["forward_return"] = (
        paired["exit_open"] / paired["entry_open"] - 1
    )

    record["n"] = len(paired)

    # 样本不足
    if len(paired) < 5:
        record["status"] = "insufficient_pairs"

    # 因子或未来收益没有横截面差异
    elif (
        paired["momentum_20"].nunique() < 2
        or paired["forward_return"].nunique() < 2
    ):
        record["status"] = "constant_rank"

    else:
        factor_rank = paired["momentum_20"].rank(
            method="average",
            ascending=False,
        )

        return_rank = paired["forward_return"].rank(
            method="average",
            ascending=False,
        )

        record["ic"] = factor_rank.corr(return_rank)

    records.append(record)


ic_table = (
    pd.DataFrame(records)
    .sort_values("date")
    .reset_index(drop=True)
)


# ============================================================
# 6. 分样本区间计算平均 IC、标准差和 ICIR
# ============================================================

summary_records = []

for split in splits:

    values = (
        ic_table.loc[ic_table["split"] == split, "ic"]
        .dropna()
    )

    mean_ic = values.mean()

    # 样本标准差
    ic_std = values.std(ddof=1)

    # 未年化 ICIR
    icir = (
        mean_ic / ic_std
        if pd.notna(ic_std) and ic_std > 0
        else float("nan")
    )

    summary_records.append({
        "split": split,
        "n_months": len(values),
        "mean_ic": mean_ic,
        "ic_std": ic_std,
        "icir": icir,
        "positive_months": int((values > 0).sum()),
        "positive_share": (values > 0).mean(),
    })

summary = pd.DataFrame(summary_records)


# ============================================================
# 7. 按信号年份统计 IC
# ============================================================

annual_summary = (
    ic_table.groupby(ic_table["date"].dt.year)["ic"]
    .agg(
        n_months="count",
        mean_ic="mean",
        ic_std="std",
    )
    .reset_index()
    .rename(columns={"date": "signal_year"})
)


# ============================================================
# 8. 保存结果
# ============================================================

ic_table.to_csv(
    output_dir / "monthly_ic.csv",
    index=False,
    date_format="%Y-%m-%d",
)

summary.to_csv(
    output_dir / "ic_summary.csv",
    index=False,
)

annual_summary.to_csv(
    output_dir / "annual_ic_summary.csv",
    index=False,
)


# ============================================================
# 9. 绘制月度 Rank IC 图
# ============================================================

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "DejaVu Sans",
]

plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 11

fig, ax = plt.subplots(
    figsize=(11.5, 5.8),
    layout="constrained",
)

ax.plot(
    ic_table["date"],
    ic_table["ic"],
    color="#3268A8",
    linewidth=1.3,
    marker="o",
    markersize=3.3,
    label="每月 Rank IC",
)

ax.axhline(
    0,
    color="#747D86",
    linewidth=1.0,
    label="零线",
)

valid_ic = ic_table["ic"].dropna()

if not valid_ic.empty:

    lower = min(-0.4, valid_ic.min() - 0.12)
    upper = max(0.4, valid_ic.max() + 0.10)

else:

    lower, upper = -0.4, 0.4

ax.set_ylim(lower, upper)

split_labels = {
    "development": "开发期",
    "validation": "验证期",
    "test": "测试期",
}

for index, (split, bounds) in enumerate(splits.items()):

    block = ic_table.loc[
        ic_table["split"] == split
    ]

    if block.empty:
        continue

    mean = summary.loc[
        summary["split"] == split,
        "mean_ic",
    ].iloc[0]

    if pd.notna(mean):

        ax.hlines(
            mean,
            block["date"].min(),
            block["date"].max(),
            color="#B46A31",
            linewidth=1.5,
            linestyle="--",
            label="分区平均 IC" if index == 0 else None,
        )

    begin, end = bounds

    if index > 0:
        ax.axvline(
            begin,
            color="#AEB7BF",
            linewidth=0.8,
            linestyle=":",
        )

    if split == "validation":
        ax.axvspan(
            begin,
            end,
            color="#747D86",
            alpha=0.06,
        )

    ax.text(
        begin + (end - begin) / 2,
        lower + (upper - lower) * 0.035,
        split_labels.get(split, split),
        ha="center",
        va="bottom",
        color="#59636D",
    )

if not ic_table.empty:

    tick_indices = sorted({
        0,
        len(ic_table) // 3,
        len(ic_table) * 2 // 3,
        len(ic_table) - 1,
    })

    ax.set_xticks(
        ic_table["date"].iloc[tick_indices]
    )

    ax.set_xlim(
        ic_table["date"].iloc[0],
        ic_table["date"].iloc[-1],
    )

ax.xaxis.set_major_formatter(
    mdates.DateFormatter("%Y-%m")
)

ax.set_title(
    "A 股原始 20 日动量：月度 Rank IC",
    fontsize=16,
    pad=15,
)

ax.set_ylabel("Rank IC（无量纲）")
ax.set_xlabel("信号月份（不完整或跨区间月份留空）")

ax.legend(
    loc="upper left",
    frameon=False,
    fontsize=10,
    ncols=3,
)

ax.grid(
    axis="y",
    color="#DCE2E8",
    linewidth=0.7,
)

ax.spines[["top", "right"]].set_visible(False)

ax.spines[["left", "bottom"]].set_color("#B5BDC5")

fig.savefig(
    output_dir / "monthly_ic.png",
    dpi=180,
)

plt.close(fig)


# ============================================================
# 10. 输出运行结果
# ============================================================

print("\nA 股数据；原始 20 日动量；月度开盘到开盘标签；ICIR 未年化。")

print("\n前 12 个信号月：")
print(
    ic_table.head(12).to_string(index=False)
)

print("\n分区汇总（positive_share 是正 IC 月份占比，不是交易胜率）：")

print(
    summary.to_string(
        index=False,
        formatters={
            "positive_share": "{:.2%}".format
        },
    )
)

print("\n按信号年份汇总：")
print(
    annual_summary.to_string(index=False)
)

print("\n月份状态计数：")
print(
    ic_table["status"].value_counts().to_string()
)

print("\n结果目录：", output_dir)
