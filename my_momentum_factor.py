"""第05课 SQLite 版：按独立交易日历对齐的20期动量。"""
from ashare_data import load_prices, trading_days
from lesson_output import prepare_lesson_output, write_provenance

symbol="000001"; lookback=20
calendar=trading_days()
source=load_prices(symbol=symbol).sort_values(["symbol","date"])
stock=source.set_index("date").reindex(calendar).rename_axis("date").reset_index()
stock["symbol"]=symbol
close=stock["adj_close"].where(stock["adj_close"]>0)
stock["start_date"]=stock["date"].shift(lookback)
stock["price_20_sessions_ago"]=close.shift(lookback)
valid_count=close.rolling(lookback+1,min_periods=lookback+1).count()
stock["momentum_20"]=close/stock["price_20_sessions_ago"]-1
stock["momentum_20"]=stock["momentum_20"].where(valid_count==lookback+1)
stock["momentum_20_pct"]=stock["momentum_20"]*100
first=stock["momentum_20"].first_valid_index()
if first is None: raise ValueError("无完整21个有效价格点")
start=stock.loc[first-lookback]; end=stock.loc[first]
daily_return=close/close.shift(1)-1
window_returns=daily_return.iloc[first-lookback+1:first+1]
check=(1+window_returns).prod(skipna=False)-1
difference=abs(stock.loc[first,"momentum_20"]-check)
print("来源：SQLite；20期动量记录数：",len(stock),"缺失：",int(stock.momentum_20.isna().sum()))
print(stock[["date","adj_close","price_20_sessions_ago","momentum_20","momentum_20_pct"]].head(23).to_string(index=False))
print("首个有效窗口：",start.date,"至",end.date,"；连乘核验差异：",difference)
out=prepare_lesson_output("lesson05")
stock.to_csv(out/"momentum_factor.csv",index=False,encoding="utf-8-sig")
write_provenance(out,lesson="lesson05",research_dates=[stock.date.min(),stock.date.max()],fields=["date","symbol","adj_close","price_20_sessions_ago","momentum_20","momentum_20_pct"],missing_counts={k:int(stock[k].isna().sum()) for k in ["adj_close","momentum_20"]},result_files=["momentum_factor.csv"],extra={"lookback_sessions":lookback,"first_valid_window":[str(start.date.date()),str(end.date.date())],"return_compound_check_difference":float(difference),"calendar_alignment":"independent trading_calendar; no price fill"})
print("结果目录：",out)
