"""第06课 SQLite 版：独立日历和股票池匹配后的横截面20日动量排名。"""
import pandas as pd
from ashare_data import load_prices, load_universe, trading_days
from lesson_output import prepare_lesson_output, write_provenance

lookback=20; signal_date=pd.Timestamp("2020-01-23"); focus_symbol="000001"
calendar=trading_days()
prices=load_prices().sort_values(["date","symbol"])
universe=load_universe().sort_values(["date","symbol"])
symbols=sorted(universe["symbol"].astype(str).unique())
grid=pd.MultiIndex.from_product([calendar,symbols],names=["date","symbol"]).to_frame(index=False)
if grid.duplicated(["date","symbol"]).any(): raise ValueError("日历×股票代码网格出现重复键")
panel=grid.merge(prices,on=["date","symbol"],how="left",validate="one_to_one",indicator="price_match")
panel=panel.merge(universe,on=["date","symbol"],how="left",validate="one_to_one",indicator="universe_match")
if panel["universe_match"].ne("both").any(): raise ValueError("官方股票池未覆盖完整日历×代码网格")
panel["has_price"]=panel["price_match"].eq("both")
panel["eligible"]=panel["eligible"].astype("Int64")
factor_tables=[]
for symbol,stock in panel.groupby("symbol",sort=True):
    stock=stock.sort_values("date").copy()
    close=stock["adj_close"].where(stock["adj_close"]>0)
    stock["start_date"]=stock["date"].shift(lookback)
    stock["price_20_sessions_ago"]=close.shift(lookback)
    valid_count=close.rolling(lookback+1,min_periods=lookback+1).count()
    stock["momentum_20"]=(close/stock["price_20_sessions_ago"]-1).where(valid_count==lookback+1)
    stock["momentum_20_pct"]=stock["momentum_20"]*100
    factor_tables.append(stock[["date","symbol","eligible","has_price","start_date","adj_close","price_20_sessions_ago","momentum_20","momentum_20_pct"]])
history=pd.concat(factor_tables,ignore_index=True)
if signal_date not in calendar: raise ValueError(f"研究日 {signal_date.date()} 不在独立交易日历")
snapshot=history.loc[history.date.eq(signal_date)].copy()
if snapshot.empty: raise ValueError("研究日无截面记录")
rank_pool=snapshot.loc[snapshot.eligible.eq(1)].dropna(subset=["momentum_20"]).copy()
ranked=rank_pool.sort_values(["momentum_20","symbol"],ascending=[False,True]).reset_index(drop=True)
ranked["rank"]=range(1,len(ranked)+1)
print("数据来源：SQLite；版本：QTP1-MARKET-FILES-1.0.0")
print("代码数：",len(symbols),"共同日历数：",len(calendar),"研究日：",signal_date.date())
print("研究日股票池记录：",len(snapshot),"合格记录：",int(snapshot.eligible.eq(1).sum()),"有效动量：",len(ranked),"缺失动量：",int(snapshot.momentum_20.isna().sum()))
print(ranked[["rank","symbol","momentum_20","momentum_20_pct"]].head(10).to_string(index=False))
focus=ranked.loc[ranked.symbol.eq(focus_symbol)]
if not focus.empty: print(focus[["symbol","rank","momentum_20","start_date","date"]].to_string(index=False))
out=prepare_lesson_output("lesson06")
history.to_csv(out/"momentum_history.csv",index=False,encoding="utf-8-sig")
ranked.to_csv(out/"cross_section_ranking.csv",index=False,encoding="utf-8-sig")
write_provenance(out,lesson="lesson06",research_dates=[history.date.min(),signal_date,history.date.max()],fields=["date","symbol","eligible","adj_close","price_20_sessions_ago","momentum_20","rank"],missing_counts={k:int(history[k].isna().sum()) for k in ["adj_close","momentum_20"]},result_files=["momentum_history.csv","cross_section_ranking.csv"],extra={"signal_date":str(signal_date.date()),"lookback_sessions":lookback,"symbols":len(symbols),"signal_snapshot_rows":len(snapshot),"eligible_ranked_rows":len(ranked),"missing_price_grid_rows":int((~history.has_price).sum()),"calendar_alignment":"independent trading_calendar","universe_join":"one-to-one on (date,symbol); only eligible=1 ranked"})
print("结果目录：",out)
