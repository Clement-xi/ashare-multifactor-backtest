# 统一教学数据接入记录

- 发放版本：`QTP1-MARKET-FILES-1.0.0`
- 固定输入目录：`D:\量化学习\a股多因子\market_v1.0.0`
- 自建 SQLite：`D:\量化学习\a股多因子\work\market.sqlite`
- 建库脚本：`work/import_market.py`
- 日志与核验：`work/logs/input_check.json`、`work/logs/import_market.log`、`work/logs/database_validation.json`

重建命令（目标数据库已存在时脚本会拒绝覆盖）：

```powershell
py -3.13 market_v1.0.0\校验文件.py --expected-manifest-sha256 2bc3d368c5eb9228de256ea228a942374c6e1b9010ebe762b910fe84793482cf
py -3.13 work\import_market.py
```

三张官方 CSV 的字节哈希按发放公告校验；SQLite 表名为 `stock_prices`、`stock_universe`、`trading_calendar`。日期和股票代码存为 TEXT，状态存为 0/1，源空值映射为 SQL NULL；复合键/日期主键由数据库约束。导入与数据库完整性、行数、代码数、缺口统计核对均已完成。个人原始 Excel 未参与本次统一数据导入，未被更改。

此处仅完成统一输入核验与 SQLite 建库，不包含 SQL Q01–Q10、后续因子/回测或研究分析。
