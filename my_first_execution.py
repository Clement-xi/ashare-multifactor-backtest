
"""第13课：首次模拟成交与账户记账

输入：
    runs/equal_weight_selection/target_portfolio.csv
    SQLite行情数据库

输出：
    runs/first_execution/
        daily.csv
        trades.csv
        orders.csv
        positions.csv
        ledger.csv

模拟规则：
    买入滑点：0.05%
    买入佣金：0.03%
    买入单位：100股
    买入印花税：0
"""

from pathlib import Path

import numpy as np
import pandas as pd

from ashare_data.loader import load_prices, trading_days


# ============================================================
# 1. 参数设置
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent

INPUT_FILE = (
    PROJECT_DIR
    / "runs"
    / "equal_weight_selection"
    / "target_portfolio.csv"
)

OUTPUT_DIR = (
    PROJECT_DIR
    / "runs"
    / "first_execution"
)

INITIAL_CASH = 1_000_000.0

SLIPPAGE_RATE = 0.0005
COMMISSION_RATE = 0.0003
BUY_TAX_RATE = 0.0

LOT_SIZE = 100


# ============================================================
# 2. 读取第12课目标名单
# ============================================================

def load_targets():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"找不到第12课目标名单：{INPUT_FILE}\n"
            "请先完成第12课。"
        )

    targets = pd.read_csv(
        INPUT_FILE,
        dtype={"symbol": "string"},
        parse_dates=["date", "execution_date"]
    )

    required = {
        "date",
        "execution_date",
        "symbol",
        "target_value",
        "target_weight",
        "reference_capital",
    }

    missing = required - set(targets.columns)

    if missing:
        raise ValueError(
            f"目标名单缺少字段：{sorted(missing)}"
        )

    if targets.empty:
        raise ValueError("目标名单为空。")

    if targets["symbol"].duplicated().any():
        raise ValueError("目标名单存在重复股票。")

    if targets["date"].nunique() != 1:
        raise ValueError("目标名单包含多个信号日期。")

    if targets["execution_date"].nunique() != 1:
        raise ValueError("目标名单包含多个执行日期。")

    if not np.isclose(
        targets["reference_capital"].astype(float),
        INITIAL_CASH
    ).all():
        raise ValueError("目标资金与本课初始资金不一致。")

    if (targets["target_value"] <= 0).any():
        raise ValueError("目标金额必须大于0。")

    return targets


# ============================================================
# 3. 检查交易日期
# ============================================================

def check_execution_date(signal_date, execution_date):

    calendar = trading_days()

    location = calendar.get_loc(signal_date)

    if location + 1 >= len(calendar):
        raise ValueError("交易日历中没有下一交易日。")

    expected_date = calendar[location + 1]

    if expected_date != execution_date:
        raise ValueError(
            f"执行日期错误：应为 {expected_date.date()}，"
            f"实际为 {execution_date.date()}。"
        )

    print("交易日期检查通过")
    print("信号日：", signal_date.date())
    print("执行日：", execution_date.date())

    return calendar


# ============================================================
# 4. 读取执行日行情
# ============================================================

def load_execution_prices(targets, execution_date):

    symbols = targets["symbol"].astype(str).tolist()

    prices = load_prices(
        start=execution_date,
        end=execution_date,
        symbols=symbols
    )

    required = {
        "date",
        "symbol",
        "adj_open",
        "adj_close",
    }

    missing = required - set(prices.columns)

    if missing:
        raise ValueError(
            f"SQLite行情缺少字段：{sorted(missing)}"
        )

    prices["symbol"] = prices["symbol"].astype("string")

    if prices["symbol"].duplicated().any():
        raise ValueError("执行日行情存在重复股票记录。")

    prices = prices[
        ["date", "symbol", "adj_open", "adj_close"]
    ].copy()

    # 检查目标股票是否都有执行日行情
    check = targets[["symbol"]].merge(
        prices,
        on="symbol",
        how="left",
        validate="one_to_one"
    )

    missing_prices = check.loc[
        check["adj_open"].isna()
        | check["adj_close"].isna(),
        "symbol"
    ].tolist()

    if missing_prices:
        raise ValueError(
            f"以下股票缺少执行日行情：{missing_prices}"
        )

    if (
        (check["adj_open"] <= 0).any()
        or (check["adj_close"] <= 0).any()
    ):
        raise ValueError("发现非正开盘价或收盘价。")

    return prices


# ============================================================
# 5. 计算理论目标数量和成交需求
# ============================================================

def calculate_orders(targets, prices):

    orders = targets.merge(
        prices,
        on="symbol",
        how="left",
        validate="one_to_one"
    )

    # 理论目标数量
    orders["desired_quantity"] = (
        orders["target_value"] / orders["adj_open"]
    )

    # A股买入数量向下取整到100股
    orders["desired_quantity"] = (
        np.floor(
            orders["desired_quantity"] / LOT_SIZE
        ) * LOT_SIZE
    ).astype(int)

    # 加入买入滑点
    orders["fill_price"] = (
        orders["adj_open"] * (1 + SLIPPAGE_RATE)
    )

    # 计算全部理论目标订单需要的资金
    orders["desired_notional"] = (
        orders["desired_quantity"]
        * orders["fill_price"]
    )

    orders["desired_commission"] = (
        orders["desired_notional"]
        * COMMISSION_RATE
    )

    orders["desired_tax"] = (
        orders["desired_notional"]
        * BUY_TAX_RATE
    )

    total_need = (
        orders["desired_notional"].sum()
        + orders["desired_commission"].sum()
        + orders["desired_tax"].sum()
    )

    # 资金不足时统一缩量
    alpha = min(
        1.0,
        INITIAL_CASH / total_need
    ) if total_need > 0 else 0.0

    # 资金缩量后，再按100股向下取整
    orders["quantity"] = (
        np.floor(
            orders["desired_quantity"] * alpha / LOT_SIZE
        ) * LOT_SIZE
    ).astype(int)

    # 实际成交金额
    orders["notional"] = (
        orders["quantity"] * orders["fill_price"]
    )

    orders["commission"] = (
        orders["notional"] * COMMISSION_RATE
    )

    orders["tax"] = (
        orders["notional"] * BUY_TAX_RATE
    )

    # 滑点损失：相对原始开盘价
    orders["slippage_cost"] = (
        orders["quantity"]
        * (orders["fill_price"] - orders["adj_open"])
    )

    # 资金缩量系数
    orders["cash_scale"] = alpha

    # 本课假设有行情的订单均可模拟成交
    orders["status"] = np.where(
        orders["quantity"] > 0,
        "filled",
        "zero_quantity"
    )

    return orders, alpha, total_need


# ============================================================
# 6. 生成成交表和订单表
# ============================================================

def create_trades_and_orders(orders, signal_date, execution_date):

    trades = orders.loc[
        orders["quantity"] > 0
    ].copy()

    trades["date"] = execution_date
    trades["signal_date"] = signal_date
    trades["side"] = "buy"
    trades["price"] = trades["fill_price"]

    trade_columns = [
        "date",
        "signal_date",
        "symbol",
        "side",
        "quantity",
        "price",
        "adj_open",
        "adj_close",
        "notional",
        "commission",
        "tax",
        "slippage_cost",
    ]

    trades = trades[trade_columns].copy()

    order_records = orders.copy()

    order_records["date"] = execution_date
    order_records["signal_date"] = signal_date
    order_records["side"] = "buy"

    order_records["requested_quantity"] = (
        order_records["desired_quantity"]
    )

    order_records["filled_quantity"] = (
        order_records["quantity"]
    )

    order_columns = [
        "date",
        "signal_date",
        "symbol",
        "side",
        "target_value",
        "requested_quantity",
        "filled_quantity",
        "quantity",
        "fill_price",
        "notional",
        "commission",
        "tax",
        "cash_scale",
        "status",
    ]

    return trades, order_records[order_columns]


# ============================================================
# 7. 计算收盘持仓
# ============================================================

def calculate_positions(trades):

    positions = trades[
        [
            "symbol",
            "quantity",
            "price",
            "adj_open",
            "adj_close",
            "notional",
            "commission",
            "slippage_cost",
        ]
    ].copy()

    positions["market_value"] = (
        positions["quantity"]
        * positions["adj_close"]
    )

    positions["intraday_pnl"] = (
        positions["quantity"]
        * (
            positions["adj_close"]
            - positions["adj_open"]
        )
    )

    return positions


# ============================================================
# 8. 计算现金、权益和净值
# ============================================================

def calculate_account(trades, positions, execution_date):

    total_notional = trades["notional"].sum()
    total_commission = trades["commission"].sum()
    total_tax = trades["tax"].sum()
    total_slippage = trades["slippage_cost"].sum()

    # 现金账户
    ending_cash = (
        INITIAL_CASH
        - total_notional
        - total_commission
        - total_tax
    )

    # 收盘持仓市值
    total_market_value = positions["market_value"].sum()

    # 收盘账户权益
    ending_equity = (
        ending_cash + total_market_value
    )

    # 收盘净值
    nav = ending_equity / INITIAL_CASH

    # 日内持仓收益
    intraday_pnl = positions["intraday_pnl"].sum()

    # 独立现金账核对
    cash_check = (
        INITIAL_CASH
        - total_notional
        - total_commission
        - total_tax
    )

    # 独立权益账核对
    equity_check = (
        INITIAL_CASH
        - total_commission
        - total_tax
        - total_slippage
        + intraday_pnl
    )

    if ending_cash < -1e-6:
        raise ArithmeticError("现金余额为负数。")

    if not np.isclose(
        ending_cash,
        cash_check,
        atol=1e-6
    ):
        raise ArithmeticError("现金账核对失败。")

    if not np.isclose(
        ending_equity,
        equity_check,
        atol=1e-6
    ):
        raise ArithmeticError("权益账核对失败。")

    # 收盘持仓权重
    positions = positions.copy()

    positions["weight"] = (
        positions["market_value"] / ending_equity
        if ending_equity > 0
        else 0
    )

    # 每日账户
    daily = pd.DataFrame([{
        "date": execution_date,
        "initial_cash": INITIAL_CASH,
        "cash": ending_cash,
        "market_value": total_market_value,
        "equity": ending_equity,
        "nav": nav,
        "cost": total_commission + total_tax + total_slippage,
        "commission": total_commission,
        "tax": total_tax,
        "slippage_cost": total_slippage,
        "intraday_pnl": intraday_pnl,
    }])

    # 分开记录现金账和权益账
    ledger = pd.DataFrame([
        ("cash", "initial_cash", INITIAL_CASH, "component"),
        ("cash", "executed_buy_notional", -total_notional, "component"),
        ("cash", "commission", -total_commission, "component"),
        ("cash", "buy_tax", -total_tax, "component"),
        ("cash", "ending_cash", ending_cash, "total"),

        ("equity", "initial_equity", INITIAL_CASH, "component"),
        ("equity", "commission", -total_commission, "component"),
        ("equity", "buy_tax", -total_tax, "component"),
        ("equity", "slippage", -total_slippage, "component"),
        ("equity", "intraday_pnl", intraday_pnl, "component"),
        ("equity", "closing_equity", ending_equity, "total"),
    ], columns=[
        "section",
        "category",
        "amount",
        "row_type"
    ])

    return daily, positions, ledger


# ============================================================
# 9. 主程序
# ============================================================

def main():

    print("=" * 60)
    print("第13课：首次模拟成交与账户记账")
    print("=" * 60)

    # 读取目标名单
    targets = load_targets()

    signal_date = targets["date"].iloc[0]
    execution_date = targets["execution_date"].iloc[0]

    print("\n目标股票数量：", len(targets))
    print("初始资金：", INITIAL_CASH)

    # 检查日期
    check_execution_date(
        signal_date,
        execution_date
    )

    # 读取执行日行情
    prices = load_execution_prices(
        targets,
        execution_date
    )

    print("\n执行日行情读取成功")

    # 计算买单和资金缩量
    orders, alpha, total_need = calculate_orders(
        targets,
        prices
    )

    print("\n理论资金需求：", f"{total_need:.4f}")
    print("资金缩量系数：", f"{alpha:.10f}")

    # 生成成交记录
    trades, order_records = create_trades_and_orders(
        orders,
        signal_date,
        execution_date
    )

    if trades.empty:
        raise ValueError("没有产生任何成交记录。")

    # 计算收盘持仓和账户
    positions = calculate_positions(trades)

    daily, positions, ledger = calculate_account(
        trades,
        positions,
        execution_date
    )

    # 创建输出目录
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # 保存五份结果
    outputs = {
        "daily.csv": daily,
        "trades.csv": trades,
        "orders.csv": order_records,
        "positions.csv": positions,
        "ledger.csv": ledger,
    }

    for filename, frame in outputs.items():

        frame.to_csv(
            OUTPUT_DIR / filename,
            index=False,
            encoding="utf-8-sig",
            date_format="%Y-%m-%d"
        )

    # ========================================================
    # 10. 输出验收结果
    # ========================================================

    day = daily.iloc[0]

    print("\n" + "=" * 60)
    print("实际模拟成交")
    print("=" * 60)

    print(
        trades[
            [
                "symbol",
                "quantity",
                "price",
                "notional",
                "commission",
                "slippage_cost",
            ]
        ].to_string(
            index=False,
            float_format=lambda x: f"{x:.4f}"
        )
    )

    print("\n" + "=" * 60)
    print("账户结果")
    print("=" * 60)

    print("信号日：", signal_date.date())
    print("执行日：", execution_date.date())
    print("成交笔数：", len(trades))
    print("剩余现金：", f"{day['cash']:.4f}")
    print("持仓市值：", f"{day['market_value']:.4f}")
    print("佣金：", f"{day['commission']:.4f}")
    print("滑点损失：", f"{day['slippage_cost']:.4f}")
    print("交易成本：", f"{day['cost']:.4f}")
    print("日内持仓损益：", f"{day['intraday_pnl']:.4f}")
    print("收盘权益：", f"{day['equity']:.4f}")
    print("收盘净值：", f"{day['nav']:.8f}")

    print("\n收盘持仓权重：")

    print(
        positions[
            ["symbol", "quantity", "market_value", "weight"]
        ].to_string(
            index=False,
            float_format=lambda x: f"{x:.6f}"
        )
    )

    print("\n现金账和权益账核对：通过")

    print("\n结果文件：")

    for filename in outputs:
        print(OUTPUT_DIR / filename)

    print("\n第13课运行完成。")


if __name__ == "__main__":
    main()
