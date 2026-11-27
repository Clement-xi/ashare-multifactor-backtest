# 第 00 步：环境准备与项目路线验收记录

日期：2026-11-27（Asia/Shanghai）
个人项目目录：`D:\量化学习\a股多因子`
参考项目：`C:\Users\yangx\Documents\Codex\reference-QuantitativeTeamProject1`（独立目录）
参考仓库：`https://github.com/ThreshoLdnnis/QuantitativeTeamProject1`
个人远程：`https://github.com/Clement-xi/ashare-multifactor-backtest`

## Python 环境与依赖

参考项目使用现有 Python 3.13.5 创建独立 `.venv`，未下载或安装 Python 3.12。解释器：`C:\Users\yangx\Documents\Codex\reference-QuantitativeTeamProject1\.venv\Scripts\python.exe`；pip 25.1.1。教程固定依赖安装成功并可导入：NumPy 2.3.5、pandas 3.0.1、Matplotlib 3.11.2、`ashare_lab` 0.1.0。项目声明 `requires-python >=3.11`。环境创建、安装和导入核验在参考项目目录完成。

## 快照恢复

通过参考仓库 `publication/restore_snapshot.py` 恢复 Release `v1.0.0` 的 `data/` 与 `runs/`。归档 SHA-256 与 Release `.sha256` 文件一致：`d8013d7559bed2499b050c3b069284a9b01608736d315325c68ecea0e9b134f5`。脚本报告恢复 257 个文件。恢复后 `data/market_teaching/metadata.json` 和 `runs/first_demo_20261107/input/metadata.json` 均存在。恢复前参考目录 `data/`、`runs/` 中 233 个既有文件有 1 个哈希改变：`runs/lesson19_delivery/project_manifest.json`，由脚本按快照内容覆盖；未改动参考源码或个人原始数据。

## 固定人工数据主流水线

命令：

```powershell
.\.venv\Scripts\python.exe -m ashare_lab demo --config configs/baseline.json --out runs/first_demo_20261107 --seed 20261102
```

退出码 0，五阶段全部完成：计算因子与截面得分、构造未来标签和时间分区、运行基准/单因子/多因子/成本对照、保存 SQLite 与 manifest、生成 HTML 报告。输入 `prices.csv` 实际核验为 73,080 行、13 列、40 个股票代码；`SYN001` 1,827 行；日期 2019-01-01 至 2025-12-31。输入元数据与 manifest 均记载种子 20261102。

预期成果已生成：`report.html`（浏览报告）、`research.sqlite`（查询结果库）、`factors.csv`、`labels.csv`、`ic_summary.csv`、`metrics.csv`、`manifest.json`，以及 daily/trades/orders/positions 系列 CSV。manifest 记录输入文件、配置、源码、metrics 哈希，以及 Python 3.13.5、NumPy 2.3.5、pandas 3.0.1。

## 测试与第一个示例

`python -m unittest discover -s tests -v`：35 项测试运行，全部通过，失败 0，结果 `OK`。覆盖因子公式、未来数据扰动、下一开盘执行、受限买卖和现金/财富核算等行为。

`python examples/01_read_prices.py`：退出码 0；读取行情整体形状 `(73080, 13)`，SYN001 为 `(1827, 13)`，显示前五行、字段类型及首行字段。

## 日志与证据

本目录 `docs/lesson00_evidence/` 保存本次收到的 unittest 和示例完整输出日志。主流水线日志 `reference-demo-run.log` 未能在日志保存位置找到，故未复制；主流水线结果由退出码、终端阶段输出、输出文件及 manifest 核验。快照恢复前哈希清单保存在参考项目之外，不纳入本仓库。

## 解释与边界

人工数据是程序验证用的合成教学样本，不是 A 股观测，不能证明任何 A 股因子有效，也不构成真实市场策略结论。本记录仅覆盖第 00 步；未执行第 01 步后续练习或第 19 步交付任务。

## Git 与忽略规则

个人目录最初不是 Git 仓库，远程仓库网页显示为空；本次只纳入 `.gitignore`、本验收记录和两份实际存在的验收日志，不纳入原有三个 Excel 数据文件、参考项目运行结果或 `.venv`。`.gitignore` 排除虚拟环境、缓存、本地环境变量、数据库/列式数据和压缩归档。
