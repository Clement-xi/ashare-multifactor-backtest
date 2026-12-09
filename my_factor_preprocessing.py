
"""第11课：同日MAD截断、Z-score标准化与方向统一。

输入：
    runs/raw_factors/raw_factors.csv

输出：
    runs/factor_preprocessing/
        processed_snapshot.csv
        factor_steps.csv
        cross_section_stats.csv
        factor_preprocessing.png

注意：
    只处理同一观察日的股票横截面。
    方向属于预设研究假设，不代表因子已经有效。
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


# ============================================================
# 1. 路径与参数
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent

INPUT_FILE = (
    PROJECT_DIR
    / "runs"
    / "raw_factors"
    / "raw_factors.csv"
)

OUTPUT_DIR = (
    PROJECT_DIR
    / "runs"
    / "factor_preprocessing"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 与第10课使用同一个观察日
SIGNAL_DATE = pd.Timestamp("2020-01-23")

MAD_SCALE = 3.0
MAD_NORMAL_CONSTANT = 1.4826

# 因子名称、原始数据字段、预设方向
FACTOR_SPECS = {
    "momentum": {
        "column": "momentum_20",
        "direction": 1,
    },
    "volatility": {
        "column": "volatility_20",
        "direction": -1,
    },
    "activity": {
        "column": "activity_5_20",
        "direction": -1,
    },
}


# ============================================================
# 2. 定义单个因子的预处理函数
# ============================================================

def preprocess_factor(values, direction):
    """
    对同一天的一个因子进行：
    1. 清理无穷值和缺失值
    2. MAD截断
    3. Z-score标准化
    4. 方向统一

    返回：
        stages：每只股票的各阶段结果
        stats：该因子的截面统计信息
    """

    # --------------------------------------------------------
    # 第一步：清理无效数值
    # --------------------------------------------------------

    clean = (
        values
        .replace([np.inf, -np.inf], np.nan)
        .astype(float)
    )

    valid = clean.dropna()

    # 初始化截断后的数据
    clipped = clean.copy()

    lower = np.nan
    upper = np.nan
    median = np.nan
    mad = np.nan

    # --------------------------------------------------------
    # 第二步：MAD截断
    # --------------------------------------------------------

    if len(valid) > 0:

        median = valid.median()

        mad = (
            valid - median
        ).abs().median()

        # MAD大于0才计算截断边界
        if mad > 0:

            distance = (
                MAD_SCALE
                * MAD_NORMAL_CONSTANT
                * mad
            )

            lower = median - distance
            upper = median + distance

            clipped = clean.clip(
                lower=lower,
                upper=upper
            )

    # --------------------------------------------------------
    # 第三步：Z-score标准化
    # --------------------------------------------------------

    mean = clipped.mean()
    std = clipped.std(ddof=0)

    z_before_direction = pd.Series(
        np.nan,
        index=values.index,
        dtype=float
    )

    status = "insufficient_valid"

    if len(valid) >= 2:

        tolerance = (
            np.finfo(float).eps
            * max(1.0, abs(float(mean)))
        )

        # 如果截面没有实际分散度
        if std <= tolerance:

            z_before_direction.loc[
                valid.index
            ] = 0.0

            status = "constant_cross_section"

        else:

            z_before_direction.loc[
                valid.index
            ] = (
                clipped.loc[valid.index] - mean
            ) / std

            status = "ok"

    # --------------------------------------------------------
    # 第四步：方向统一
    # --------------------------------------------------------

    score = direction * z_before_direction

    # --------------------------------------------------------
    # 第五步：保存各阶段数据
    # --------------------------------------------------------

    stages = pd.DataFrame({
        "raw": clean,
        "clipped": clipped,
        "z_before_direction": z_before_direction,
        "score": score,
    })

    stats = {
        "n_valid": len(valid),
        "median": median,
        "mad": mad,
        "lower_bound": lower,
        "upper_bound": upper,
        "n_clipped": int(
            (
                clean.notna()
                & clean.ne(clipped)
            ).sum()
        ),
        "clipped_mean": mean,
        "clipped_std": std,
        "direction": direction,
        "score_mean": score.mean(),
        "score_std": score.std(ddof=0),
        "status": status,
    }

    return stages, stats


# ============================================================
# 3. 读取第10课原始因子数据
# ============================================================

if not INPUT_FILE.exists():

    raise FileNotFoundError(
        f"找不到第10课输出文件：{INPUT_FILE}\n"
        "请先运行 my_raw_factors.py。"
    )

raw = pd.read_csv(
    INPUT_FILE,
    dtype={"symbol": "string"},
    parse_dates=["date"]
)

required_columns = {
    "date",
    "symbol",
    "momentum_20",
    "volatility_20",
    "activity_5_20",
}

missing_columns = (
    required_columns - set(raw.columns)
)

if missing_columns:

    raise ValueError(
        f"输入文件缺少字段：{sorted(missing_columns)}"
    )

# 只取指定观察日
snapshot = (
    raw.loc[raw["date"] == SIGNAL_DATE]
    .sort_values("symbol")
    .reset_index(drop=True)
)

if snapshot.empty:

    raise ValueError(
        f"没有找到观察日 {SIGNAL_DATE.date()} 的数据。"
    )

if snapshot["symbol"].duplicated().any():

    raise ValueError(
        "观察日股票代码重复，请检查第10课输出。"
    )

print("第10课原始因子读取成功")
print("观察日期：", SIGNAL_DATE.date())
print("观察日股票数量：", len(snapshot))


# ============================================================
# 4. 分别处理三个因子
# ============================================================

processed = snapshot[
    [
        "date",
        "symbol",
        "momentum_20",
        "volatility_20",
        "activity_5_20",
    ]
].copy()

stage_tables = []
statistic_rows = []

for factor, spec in FACTOR_SPECS.items():

    column = spec["column"]
    direction = spec["direction"]

    stages, stats = preprocess_factor(
        snapshot[column],
        direction=direction
    )

    # 保留截断结果
    processed[f"clipped_{factor}"] = (
        stages["clipped"]
    )

    # 保留方向处理前Z-score
    processed[f"z_before_{factor}"] = (
        stages["z_before_direction"]
    )

    # 最终方向统一后的得分
    processed[f"z_{factor}"] = (
        stages["score"]
    )

    # 保存逐股票、逐因子的步骤表
    stage_table = stages.copy()

    stage_table["date"] = SIGNAL_DATE
    stage_table["symbol"] = (
        snapshot["symbol"].to_numpy()
    )
    stage_table["factor"] = factor
    stage_table["direction"] = direction

    stage_tables.append(stage_table)

    statistic_rows.append({
        "factor": factor,
        **stats
    })


# ============================================================
# 5. 汇总中间过程与统计结果
# ============================================================

factor_steps = pd.concat(
    stage_tables,
    ignore_index=True
)

cross_section_stats = pd.DataFrame(
    statistic_rows
)

# 三个最终方向分数
score_columns = [
    "z_momentum",
    "z_volatility",
    "z_activity",
]

# 保留完整性标记
processed["all_scores_valid"] = (
    processed[score_columns]
    .notna()
    .all(axis=1)
)


# ============================================================
# 6. 保存CSV
# ============================================================

processed.to_csv(
    OUTPUT_DIR / "processed_snapshot.csv",
    index=False,
    date_format="%Y-%m-%d"
)

factor_steps.to_csv(
    OUTPUT_DIR / "factor_steps.csv",
    index=False,
    date_format="%Y-%m-%d"
)

cross_section_stats.to_csv(
    OUTPUT_DIR / "cross_section_stats.csv",
    index=False
)


# ============================================================
# 7. 绘图：动量截断前后比较 + 三因子最终得分
# ============================================================

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "DejaVu Sans",
]

plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 10

fig, (ax_raw, ax_score) = plt.subplots(
    1,
    2,
    figsize=(12, 5),
    layout="constrained"
)

# ------------------------------------------------------------
# 左图：动量截断前后
# ------------------------------------------------------------

ordered = (
    processed.sort_values("momentum_20")
    .reset_index(drop=True)
)

positions = np.arange(
    1,
    len(ordered) + 1
)

momentum_upper = cross_section_stats.loc[
    cross_section_stats["factor"] == "momentum",
    "upper_bound"
].iloc[0]

ax_raw.plot(
    positions,
    ordered["momentum_20"],
    color="#747D86",
    marker="o",
    markersize=3,
    linestyle="--",
    linewidth=1,
    label="原始动量"
)

ax_raw.plot(
    positions,
    ordered["clipped_momentum"],
    color="#3268A8",
    marker="o",
    markersize=3,
    linewidth=1.4,
    label="MAD截断后"
)

if pd.notna(momentum_upper):

    ax_raw.axhline(
        momentum_upper,
        color="#B46A31",
        linestyle=":",
        linewidth=1,
        label=f"截断上限 {momentum_upper:.4f}"
    )

ax_raw.axhline(
    0,
    color="#AEB7BF",
    linewidth=0.8
)

ax_raw.set_title(
    "动量因子：截断前后比较"
)

ax_raw.set_xlabel(
    "按原始动量从低到高排序的股票序号"
)

ax_raw.set_ylabel(
    "20日动量"
)

ax_raw.legend(
    frameon=False
)

ax_raw.grid(
    axis="y",
    alpha=0.25
)


# ------------------------------------------------------------
# 右图：选取第一只股票展示三个方向分数
# ------------------------------------------------------------

focus_symbol = "000001"

focus = processed.loc[
    processed["symbol"] == focus_symbol
]

# 如果股票代码不是000001，自动选取第一只股票
if focus.empty:

    focus = processed.iloc[[0]]

    focus_symbol = str(
        focus["symbol"].iloc[0]
    )

focus = focus.iloc[0]

score_values = [
    focus["z_momentum"],
    focus["z_volatility"],
    focus["z_activity"],
]

score_labels = [
    "动量",
    "波动率",
    "活跃度",
]

ax_score.bar(
    score_labels,
    score_values,
    color="#3268A8",
    width=0.6
)

ax_score.axhline(
    0,
    color="#747D86",
    linewidth=0.9
)

for index, value in enumerate(score_values):

    if pd.notna(value):

        ax_score.annotate(
            f"{value:+.4f}",
            xy=(index, value),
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
        )

valid_scores = [
    value
    for value in score_values
    if pd.notna(value)
]

if valid_scores:

    ax_score.set_ylim(
        min(valid_scores) - 0.5,
        max(valid_scores) + 0.5
    )

ax_score.set_title(
    f"{focus_symbol}：方向统一后的分数"
)

ax_score.set_ylabel(
    "无量纲分数，不是收益率"
)

ax_score.set_xlabel(
    "动量 +1；波动率 -1；活跃度 -1"
)

ax_score.grid(
    axis="y",
    alpha=0.25
)

for ax in (ax_raw, ax_score):

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

fig.suptitle(
    f"{SIGNAL_DATE.date()} 同日因子预处理",
    fontsize=15
)

fig.savefig(
    OUTPUT_DIR / "factor_preprocessing.png",
    dpi=180
)

plt.close(fig)


# ============================================================
# 8. 输出运行结果
# ============================================================

print("\n截面统计：")

print(
    cross_section_stats.to_string(index=False)
)

print("\n选定股票的各因子处理结果：")

print(
    factor_steps.loc[
        factor_steps["symbol"] == focus_symbol,
        [
            "factor",
            "raw",
            "clipped",
            "z_before_direction",
            "direction",
            "score",
        ]
    ].to_string(index=False)
)

print("\n发生截断的股票：")

for factor in FACTOR_SPECS:

    mask = processed[
        f"clipped_{factor}"
    ].ne(
        processed[
            FACTOR_SPECS[factor]["column"]
        ]
    )

    affected = processed.loc[
        mask,
        [
            "symbol",
            FACTOR_SPECS[factor]["column"],
            f"clipped_{factor}",
        ]
    ]

    print(f"\n{factor}：")

    if affected.empty:
        print("没有股票发生截断")
    else:
        print(affected.to_string(index=False))


print("\n最终分数统计：")

print(
    processed[score_columns]
    .agg(["mean", "std"])
    .to_string()
)

print("\n三个最终分数均有效的股票数：")

print(
    int(processed["all_scores_valid"].sum()),
    "/",
    len(processed)
)

print("\n第11课运行完成。")
print("结果目录：", OUTPUT_DIR)
