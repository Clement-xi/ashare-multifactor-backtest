
"""第10课：计算原始三因子
1. 20日动量
2. 20日收益波动率
3. 5日均量 / 20日均量

数据来源：个人项目 SQLite 数据库
"""

from pathlib import Path

import numpy as np
import pandas as pd

from ashare_data.loader import load_prices, trading_days


# ============================================================
# 1. 参数设置
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = PROJECT_DIR / "runs" / "raw_factors"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LOOKBACK = 20
SHORT_WINDOW = 5
LONG_WINDOW = 20

# 2020年春节前最后一个A股交易日
SIGNAL_DATE = pd.Timestamp("2020-01-23")


# ============================================================
# 2. 读取SQLite行情和交易日历
# ============================================================

prices = load_prices()
days = trading_days()

if prices.empty:
    raise ValueError("行情数据为空，请检查SQLite数据库。")

if len(days) == 0:
    raise ValueError("交易日历为空，请检查数据层。")

required_columns = {
    "date",
    "symbol",
    "adj_close",
    "volume",
}

missing_columns = required_columns - set(prices.columns)

if missing_columns:
    raise ValueError(
        f"行情数据缺少字段：{sorted(missing_columns)}"
    )

prices["date"] = pd.to_datetime(prices["date"])
prices["symbol"] = prices["symbol"].astype(str)

days = pd.DatetimeIndex(days).sort_values()

if prices.duplicated(["date", "symbol"]).any():
    raise ValueError("行情数据存在重复的日期和股票代码。")

if SIGNAL_DATE not in days:
    raise ValueError(
        f"{SIGNAL_DATE.date()} 不在交易日历中，"
        "请检查交易日历或更换观察日期。"
    )

symbols = sorted(prices["symbol"].dropna().unique())

print("行情读取成功")
print("行情记录数：", len(prices))
print("股票数量：", len(symbols))
print("交易日数量：", len(days))
print("行情日期：", prices["date"].min(), "至", prices["date"].max())


# ============================================================
# 3. 逐只股票计算三个原始因子
# ============================================================

factor_tables = []

for symbol, stock in prices.groupby("symbol", sort=True):

    # 按股票独立计算，不能把不同股票混在一起rolling
    stock = (
        stock.sort_values("date")
        .set_index("date")
        .reindex(days)
        .rename_axis("date")
        .reset_index()
    )

    stock["symbol"] = symbol

    # 价格必须大于0，否则不能计算有效收益
    close = pd.to_numeric(
        stock["adj_close"],
        errors="coerce"
    ).where(stock["adj_close"] > 0)

    # 成交量允许为0，但不允许负数
    volume = pd.to_numeric(
        stock["volume"],
        errors="coerce"
    ).where(stock["volume"] >= 0)

    # --------------------------------------------------------
    # 因子1：20日动量
    # --------------------------------------------------------

    price_count = close.rolling(
        window=LOOKBACK + 1,
        min_periods=LOOKBACK + 1
    ).count()

    stock["momentum_20"] = (
        close / close.shift(LOOKBACK) - 1
    ).where(
        price_count == LOOKBACK + 1
    )

    # --------------------------------------------------------
    # 因子2：20日收益波动率
    # --------------------------------------------------------

    stock["daily_return"] = (
        close / close.shift(1) - 1
    )

    stock["volatility_20"] = (
        stock["daily_return"]
        .rolling(
            window=LOOKBACK,
            min_periods=LOOKBACK
        )
        .std(ddof=1)
    )

    # --------------------------------------------------------
    # 因子3：5/20日相对成交量
    # --------------------------------------------------------

    stock["volume_mean_5"] = (
        volume.rolling(
            window=SHORT_WINDOW,
            min_periods=SHORT_WINDOW
        ).mean()
    )

    stock["volume_mean_20"] = (
        volume.rolling(
            window=LONG_WINDOW,
            min_periods=LONG_WINDOW
        ).mean()
    )

    stock["activity_5_20"] = (
        stock["volume_mean_5"]
        /
        stock["volume_mean_20"].where(
            stock["volume_mean_20"] > 0
        )
    )

    # 保留中间计算结果，方便之后核对
    factor_tables.append(
        stock[
            [
                "date",
                "symbol",
                "daily_return",
                "momentum_20",
                "volatility_20",
                "volume_mean_5",
                "volume_mean_20",
                "activity_5_20",
            ]
        ]
    )


# ============================================================
# 4. 合并全部股票的因子数据
# ============================================================

raw_factors = pd.concat(
    factor_tables,
    ignore_index=True
)

factor_columns = [
    "momentum_20",
    "volatility_20",
    "activity_5_20",
]

# 三个因子同时有效才标记为True
raw_factors["all_factors_valid"] = (
    raw_factors[factor_columns]
    .notna()
    .all(axis=1)
)

raw_factors = raw_factors.sort_values(
    ["date", "symbol"]
).reset_index(drop=True)


# ============================================================
# 5. 提取观察日股票截面
# ============================================================

snapshot = raw_factors.loc[
    raw_factors["date"] == SIGNAL_DATE
].copy()

snapshot = snapshot.sort_values(
    "symbol"
).reset_index(drop=True)

if snapshot.empty:
    raise ValueError(
        f"观察日 {SIGNAL_DATE.date()} 没有行情记录。"
    )


# ============================================================
# 6. 输出预热期检查结果
# ============================================================

print("\n各因子首次有效日期：")

for symbol in symbols:

    stock = raw_factors.loc[
        raw_factors["symbol"] == symbol
    ].sort_values("date")

    print(f"\n股票：{symbol}")

    for factor in factor_columns:

        valid = stock.loc[
            stock[factor].notna(),
            "date"
        ]

        if valid.empty:
            print(f"{factor}：没有有效值")
        else:
            print(
                f"{factor}：{valid.iloc[0].date()}"
            )


# ============================================================
# 7. 保存结果
# ============================================================

raw_factors.to_csv(
    OUTPUT_DIR / "raw_factors.csv",
    index=False,
    date_format="%Y-%m-%d"
)

snapshot.to_csv(
    OUTPUT_DIR / "snapshot_2020-01-23.csv",
    index=False,
    date_format="%Y-%m-%d"
)


# ============================================================
# 8. 输出观察日统计
# ============================================================

print("\n" + "=" * 60)
print("第10课：原始三因子计算完成")
print("=" * 60)

print("观察日期：", SIGNAL_DATE.date())
print("观察日股票数：", len(snapshot))

print(
    "三个因子同时有效的股票数：",
    int(snapshot["all_factors_valid"].sum())
)

print("\n观察日三因子统计：")

print(
    snapshot[
        [
            "momentum_20",
            "volatility_20",
            "activity_5_20",
        ]
    ].describe().to_string()
)

print("\n观察日股票因子数据：")

print(
    snapshot[
        [
            "symbol",
            "momentum_20",
            "volatility_20",
            "volume_mean_5",
            "volume_mean_20",
            "activity_5_20",
            "all_factors_valid",
        ]
    ].to_string(index=False)
)

print("\n全部因子数据行数：", len(raw_factors))

print("\n因子缺失情况：")

print(
    raw_factors[factor_columns]
    .isna()
    .sum()
    .to_string()
)

print("\n结果保存目录：", OUTPUT_DIR)
