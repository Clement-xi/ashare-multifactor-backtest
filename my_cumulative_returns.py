"""第03课 SQLite 版：累计收益、理论净值和财富。"""
from ashare_data import load_prices, trading_days
from lesson_output import prepare_lesson_output, write_provenance

symbol="000001"
calendar=trading_days()
stock=load_prices(symbol=symbol).set_index("date").reindex(calendar).rename_axis("date").reset_index()
stock["symbol"]=symbol
stock["daily_return"]=stock["adj_close"]/stock["adj_close"].shift(1)-1
growth_factor=1+stock["daily_return"]
growth_factor.iloc[0]=1.0
stock["nav"]=growth_factor.cumprod(skipna=False)
stock["cumulative_return"]=stock["nav"]-1
initial_capital=10000.0
stock["wealth"]=initial_capital*stock["nav"]
stock["wrong_sum_of_returns"]=stock["daily_return"].cumsum()
nav_from_price=stock["adj_close"]/stock["adj_close"].iloc[0]
max_difference=(stock["nav"]-nav_from_price).abs().max()
print("来源：SQLite；记录数：",len(stock)); print(stock[["date","adj_close","daily_return","nav","cumulative_return","wealth"]].head(6).to_string(index=False))
print("净值与价格比最大差异：",max_difference,"期末净值：",stock.nav.iloc[-1])
out=prepare_lesson_output("lesson03")
stock.to_csv(out/"cumulative_returns.csv",index=False,encoding="utf-8-sig")
write_provenance(out,lesson="lesson03",research_dates=[stock.date.min(),stock.date.max()],fields=["date","symbol","adj_close","daily_return","nav","cumulative_return","wealth","wrong_sum_of_returns"],missing_counts={k:int(stock[k].isna().sum()) for k in ["adj_close","daily_return","nav"]},result_files=["cumulative_returns.csv"],extra={"nav_start":1.0,"initial_capital":initial_capital,"calendar_alignment":"independent trading_calendar"})
print("结果目录：",out)
