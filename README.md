# A股多因子选股与回测

**A-Share Multi-Factor Stock Selection & Backtesting**

Python · Pandas · NumPy · SQLite · 因子研究 · 组合回测

数据处理 · 因子构建 · 因子检验 · 组合构建 · 策略回测 · 绩效评估

---

## 项目简介

本项目围绕 A 股市场开展多因子量化选股与策略回测研究，尝试从基础行情数据出发，逐步搭建完整的量化研究流程。

项目以 Python 为主要开发工具，通过历史股票行情数据进行数据清洗、因子计算、有效性检验和组合构建，并利用历史回测评估选股策略的收益与风险表现。

项目不仅关注策略最终收益，也关注因子是否具有解释能力、组合表现是否稳定，以及交易成本和风险因素对回测结果的影响。

**研究目标：** 搭建一套结构清晰、过程可复现、结果可检验的 A 股多因子选股与回测框架。

## 项目路线

整个项目计划分为五个阶段：

| 阶段 | 主要内容 |
|---|---|
| 01 数据处理 | 行情读取、数据清洗、缺失值检查、收益率计算 |
| 02 因子研究 | 量价因子构建、因子计算与指标分析 |
| 03 因子检验 | IC、Rank IC、ICIR、分组收益分析 |
| 04 组合构建 | 因子标准化、权重配置、综合评分与股票筛选 |
| 05 策略回测 | 调仓模拟、交易成本、基准比较与绩效评估 |

## 数据说明

第 01–07 课统一使用官方固定教学数据包，并通过本地 SQLite 数据库读取。个人原始文件和官方 CSV 数据不随课程代码发布；数据版本、范围和限制见下方“统一教学数据与 SQLite 数据层”。

| 字段 | 含义 |
|---|---|
| date | 交易日期 |
| symbol | 股票代码 |
| open / high / low / close | 开盘价、最高价、最低价、收盘价 |
| adj_open / adj_close | 复权开盘价、复权收盘价 |
| volume | 成交量 |
| turnover | 换手率 |
| can_buy / can_sell | 交易许可状态 |
| status_known | 交易状态是否已知 |

## 技术栈

- **Python：** 主要开发语言
- **Pandas / NumPy：** 数据处理与计算
- **Matplotlib：** 行情与策略结果可视化
- **SQLite：** 数据存储与查询
- **Scikit-learn：** 数据分析与模型研究
- **Jupyter Notebook：** 研究实验与过程记录
- **Git / GitHub：** 代码版本管理

## 项目结构

```text
ashare-multifactor-backtest/
│
├── data/                  # 原始数据与处理后数据
├── notebooks/             # 研究笔记与实验记录
├── src/                   # 核心代码
│   ├── data/              # 数据读取与处理
│   ├── factors/           # 因子计算与分析
│   ├── portfolio/         # 投资组合构建
│   └── backtest/          # 策略回测
│
├── configs/               # 参数与配置文件
├── tests/                 # 单元测试
├── results/               # 研究结果与回测输出
├── reports/               # 阶段性研究报告
├── requirements.txt       # 项目依赖
└── README.md
```

注：项目结构将根据实际开发进度逐步完善。

## 当前研究进度

<details>
<summary>已完成内容</summary>

- Python 开发环境配置
- 参考项目基础流程学习与运行
- A 股日频行情数据读取
- 行情数据字段与数据类型检查
- 股票代码、日期、缺失值和 OHLC 价格关系核验

</details>

<details>
<summary>正在进行</summary>

- K 线与成交量分析
- 行情数据特征理解
- 收益率与累计净值计算

</details>

<details>
<summary>后续计划</summary>

- 常见量价因子构建
- 因子有效性检验
- 多因子综合评分
- 选股与调仓策略设计
- 历史回测与绩效分析
- 交易成本与风险控制研究

</details>

## 研究评价指标

后续研究将重点关注以下指标：

| 指标 | 研究用途 |
|---|---|
| IC / Rank IC | 衡量因子与未来收益的相关性 |
| ICIR | 衡量因子预测能力的稳定性 |
| 分组收益 | 检验因子不同分位组的收益差异 |
| 累计收益率 | 衡量策略整体收益表现 |
| 年化收益率 | 衡量策略年化回报 |
| 最大回撤 | 衡量策略下行风险 |
| Sharpe Ratio | 衡量风险调整后的收益 |

## 研究原则与局限

- 严格区分历史数据、模拟假设与真实交易结果。
- 避免未来函数和数据泄漏，确保因子计算与调仓时点合理。
- 将交易成本纳入策略评价，避免高估回测收益。
- 关注因子有效性的稳定性，不仅依据单一时间区间的收益表现判断策略优劣。
- 当前项目处于研究与开发阶段，历史回测结果不代表未来收益，也不构成投资建议。

## 项目目标

最终希望实现从原始行情数据到多因子选股、组合构建和策略回测的完整流程，形成一套能够独立运行、重复验证和持续扩展的 A 股量化研究框架。

**从读懂一行行情开始，逐步理解因子、策略与市场。**

## 统一教学数据与 SQLite 数据层

项目正式教学数据来自官方固定发放包 `market_v1.0.0/`（版本 `QTP1-MARKET-FILES-1.0.0`），本地 SQLite 数据库是课程的统一读取来源。官方发放文件必须保留原字节并按公告 SHA-256 清单核验。

| CSV | SQLite 表 | 内容 | 行数 | 主键 |
|---|---|---|---:|---|
| `prices.csv` | `stock_prices` | 日行情 | 50,927 | `(date, symbol)` |
| `calendar.csv` | `trading_calendar` | 独立冻结交易日历 | 1,699 | `date` |
| `universe.csv` | `stock_universe` | 每日股票池资格，保留不合格记录 | 50,970 | `(date, symbol)` |

数据库位于 `work/market.sqlite`。日期和代码存为 `TEXT`（代码保留前导零），价格/量值存为 `REAL`，状态/资格存为 `INTEGER` 0/1；原始空字段映射为 SQL `NULL`，不等同于 0。行情和股票池日期外键引用独立日历；双键表有复合主键和按 `(symbol,date)` 查询索引。

行情字段为 `date, symbol, open, high, low, close, adj_open, adj_close, volume, turnover, can_buy, can_sell, status_known`。`volume` 单位为股，`turnover` 为比例；`status_known=0` 表示历史执行状态未知。股票池字段为 `date, symbol, eligible`；日历字段为 `date`。

### 导入与核验

固定源文件在 `market_v1.0.0/`，个人建库脚本为 `work/import_market.py`。脚本先校验三张官方 CSV 的公告哈希，再从源文件建立 `work/market.sqlite`；数据库已存在时拒绝覆盖。数据层的只读校验接口可全量按主键比较 CSV 和 SQLite：

```powershell
py -3.13 -m ashare_data.validation
py -3.13 -m unittest discover -s tests_data -v
```

代码可从 `ashare_data` 使用 `load_prices()`、`load_calendar()`、`trading_days()`、`calendar_contains()`、`load_universe()`、`get_eligibility()`。连接默认只读并自动关闭。例如：

```python
from ashare_data import load_prices, trading_days

prices = load_prices(start="2020-01-01", end="2020-12-31", symbol="000001")
calendar = trading_days(start="2020-01-01", end="2020-12-31")
```

`load_prices` 可按日期闭区间、一个或多个代码过滤；股票代码始终保留为字符串。日期对齐应使用 `trading_days()` 返回的独立日历，不要由单只股票已有行情日期重建。

### 数据限制

固定样本为 30 只教学股票，日期范围 2019-01-02 至 2025-12-31。全交易日×股票网格有 43 个缺行情格子，其中合格成员缺行情 37 个；全库 `status_known=0` 共 50,927 行。缺失行情保留为缺失，不补零、不造价。该固定股票池及执行标记不能代表完整 A 股市场或历史真实可成交状态。

## 课程数据源迁移说明

第 01–07 课的根目录脚本是唯一正式课程版本，从 `work/market.sqlite` 读取官方固定数据，数据版本为 `QTP1-MARKET-FILES-1.0.0`。课程通过 `ashare_data` 读取行情、独立交易日历和股票池，不在课程脚本中自行连接 SQLite。例如：

```python
from ashare_data import load_prices, load_universe, trading_days

prices = load_prices(symbol="000001")
calendar = trading_days()
membership = load_universe(date_value="2020-01-23")
```

课程运行命令（使用已配置的 Python 3.13 环境）：

```powershell
py -3.13 my_first_read.py
py -3.13 my_daily_returns
py -3.13 my_cumulative_returns.py
py -3.13 my_drawdown.py
py -3.13 my_momentum_factor.py
py -3.13 my_cross_section_ranking.py
py -3.13 my_forward_returns_rank_ic.py
```

每课结果保存在本地 `runs/sqlite_lessons/lesson01/` 至 `lesson07/`，不纳入 GitHub 发布。每课的 `metadata.json` 记录数据来源、数据库路径、官方版本、研究日期、使用字段和缺失数量。官方教学数据用于验证读取和计算流程，不代表全市场事实，也不能证明任何 A 股因子有效。
