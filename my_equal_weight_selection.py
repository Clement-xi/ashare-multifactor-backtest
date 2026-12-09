
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ashare_data.loader import trading_days


# =========================
# 1. 参数设置
# =========================

PROJECT_DIR = Path(__file__).resolve().parent

INPUT_FILE = (
    PROJECT_DIR
    / "runs"
    / "factor_preprocessing"
    / "processed_snapshot.csv"
)

OUTPUT_DIR = PROJECT_DIR / "runs" / "equal_weight_selection"

SIGNAL_DATE = pd.Timestamp("2020-01-23")

TOP_N = 10
INITIAL_CASH = 1_000_000

# 第11课已经完成方向统一，不要再次乘负号
SCORE_COLUMNS = [
    "z_momentum",
    "z_volatility",
    "z_activity",
]


# =========================
# 2. 三因子等权合成
# =========================

def equal_weight_score(frame):
    """
    三个因子各占1/3。
    任意一个因子缺失，该股票就不生成综合得分。
    """
    clean = frame[SCORE_COLUMNS].replace(
        [np.inf, -np.inf],
        np.nan
    )

    return clean.mean(axis=1, skipna=False)


# =========================
# 3. 主程序
# =========================

def main():

    # 检查输入文件
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"找不到第11课结果文件：{INPUT_FILE}"
        )

    processed = pd.read_csv(
        INPUT_FILE,
        dtype={"symbol": "string"},
        parse_dates=["date"]
    )

    if processed.empty:
        raise ValueError("第11课结果文件为空。")

    required_columns = [
        "date",
        "symbol",
        "momentum_20",
        *SCORE_COLUMNS,
    ]

    missing_columns = [
        col for col in required_columns
        if col not in processed.columns
    ]

    if missing_columns:
        raise ValueError(
            f"输入文件缺少必要字段：{missing_columns}"
        )

    # 本课只处理一个观察日
    if processed["date"].nunique() != 1:
        raise ValueError(
            "本课要求输入文件只包含一个观察日。"
        )

    if processed["date"].iloc[0] != SIGNAL_DATE:
        raise ValueError(
            f"观察日不是预设的 {SIGNAL_DATE.date()}，"
            "请检查第11课的输出。"
        )

    # 每只股票只能出现一次
    if processed["symbol"].duplicated().any():
        raise ValueError(
            "发现重复股票代码，不能直接进行横截面排名。"
        )

    signal_date = processed["date"].iloc[0]

    print("信号日期：", signal_date.date())
    print("输入股票数量：", len(processed))

    # =========================
    # 4. 计算综合得分
    # =========================

    scored = processed.copy()

    scored["composite"] = equal_weight_score(scored)

    # 保存每个因子对总分的贡献
    scored["contribution_momentum"] = (
        scored["z_momentum"] / 3
    )

    scored["contribution_volatility"] = (
        scored["z_volatility"] / 3
    )

    scored["contribution_activity"] = (
        scored["z_activity"] / 3
    )

    # =========================
    # 5. 排名
    # =========================

    ranked = (
        scored
        .dropna(subset=["composite"])
        .sort_values(
            ["composite", "symbol"],
            ascending=[False, True]
        )
        .reset_index(drop=True)
    )

    if ranked.empty:
        raise ValueError(
            "没有三个因子均有效的股票，无法生成综合排名。"
        )

    ranked["composite_rank"] = (
        np.arange(1, len(ranked) + 1)
    )

    # =========================
    # 6. 对比原始动量排名
    # =========================

    momentum_order = (
        ranked
        .sort_values(
            ["momentum_20", "symbol"],
            ascending=[False, True]
        )
        [["symbol"]]
        .reset_index(drop=True)
    )

    momentum_order["momentum_rank"] = (
        np.arange(1, len(momentum_order) + 1)
    )

    ranked = ranked.merge(
        momentum_order,
        on="symbol",
        how="left",
        validate="one_to_one"
    )

    # =========================
    # 7. 选出综合排名前十
    # =========================

    targets = ranked.head(TOP_N).copy()

    if targets.empty:
        raise ValueError("没有股票进入目标名单。")

    # 如果有效股票不足10只，就按实际数量分配
    targets["target_weight"] = 1 / len(targets)

    targets["reference_capital"] = INITIAL_CASH

    targets["target_value"] = (
        targets["reference_capital"]
        * targets["target_weight"]
    )

    # =========================
    # 8. 查询下一交易日
    # =========================

    days = trading_days()

    position = days.get_loc(signal_date)

    if position + 1 >= len(days):
        raise ValueError("交易日历中没有下一交易日。")

    execution_date = days[position + 1]

    targets["execution_date"] = execution_date

    # 是否入选
    ranked["selected"] = ranked["symbol"].isin(
        targets["symbol"]
    )

    # =========================
    # 9. 保存 CSV
    # =========================

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    ranking_file = OUTPUT_DIR / "composite_ranking.csv"
    portfolio_file = OUTPUT_DIR / "target_portfolio.csv"

    ranked.to_csv(
        ranking_file,
        index=False,
        date_format="%Y-%m-%d",
        encoding="utf-8-sig"
    )

    targets.to_csv(
        portfolio_file,
        index=False,
        date_format="%Y-%m-%d",
        encoding="utf-8-sig"
    )

    # =========================
    # 10. 绘制综合得分前十名
    # =========================

    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "DejaVu Sans"
    ]
    plt.rcParams["axes.unicode_minus"] = False

    plot_data = targets.sort_values(
        "composite",
        ascending=True
    )

    fig, ax = plt.subplots(figsize=(9, 6))

    labels = [
        f"{int(row.composite_rank)}. {row.symbol}"
        for row in plot_data.itertuples()
    ]

    ax.barh(
        labels,
        plot_data["composite"]
    )

    ax.axvline(0, linewidth=0.8)

    ax.set_title(
        f"{signal_date:%Y-%m-%d} 三因子综合得分前十名"
    )

    ax.set_xlabel("综合得分（无量纲）")

    ax.set_ylabel("股票")

    ax.grid(
        axis="x",
        alpha=0.25
    )

    fig.tight_layout()

    fig.savefig(
        OUTPUT_DIR / "composite_selection.png",
        dpi=180
    )

    plt.close(fig)

    # =========================
    # 11. 输出检查结果
    # =========================

    print("\n========== 综合排名前十 ==========")

    print(
        ranked[
            [
                "composite_rank",
                "symbol",
                "momentum_20",
                "z_momentum",
                "z_volatility",
                "z_activity",
                "composite",
                "momentum_rank",
            ]
        ]
        .head(TOP_N)
        .to_string(index=False)
    )

    print("\n========== 目标组合 ==========")

    print(
        targets[
            [
                "symbol",
                "composite_rank",
                "target_weight",
                "target_value",
                "execution_date",
            ]
        ].to_string(index=False)
    )

    print("\n========== 验收结果 ==========")

    print("有效综合评分数：", len(ranked))
    print("入选股票数：", len(targets))
    print("目标权重合计：", targets["target_weight"].sum())
    print("每只股票目标权重：", targets["target_weight"].iloc[0])
    print("每只股票目标金额：", targets["target_value"].iloc[0])
    print("计划执行日：", execution_date.date())

    overlap = (
        set(momentum_order.head(TOP_N)["symbol"])
        & set(targets["symbol"])
    )

    print("与原始动量前十名重合数量：", len(overlap))

    print("\n结果保存目录：", OUTPUT_DIR)


if __name__ == "__main__":
    main()
