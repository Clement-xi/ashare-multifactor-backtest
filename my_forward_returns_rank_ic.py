"""第07课 SQLite 版：历史20期动量与指定未来开盘收益的单期 Rank IC。"""
import pandas as pd
from ashare_data import load_prices, trading_days
from lesson_output import prepare_lesson_output, write_provenance

lookback=20
signal_date=pd.Timestamp("2020-01-23")
entry_date=pd.Timestamp("2020-02-03")
next_signal_date=pd.Timestamp("2020-02-28")
exit_date=pd.Timestamp("2020-03-02")
focus_symbol="000001"
calendar=trading_days()
for value,label in [(signal_date,"信号日"),(entry_date,"入场日"),(next_signal_date,"下一信号日"),(exit_date,"退出日")]:
    if value not in calendar: raise ValueError(f"{label} {value.date()} 不在独立交易日历，研究设计不自动替换")
if calendar[calendar.get_loc(signal_date)+1] != entry_date:
    raise ValueError("入场日不是信号日后的下一交易日开盘，停止以避免改变时点定义")
if calendar[calendar.get_loc(next_signal_date)+1] != exit_date:
    raise ValueError("退出日不是下一信号日后的下一交易日开盘，停止以避免改变原定口径")
prices=load_prices().sort_values(["symbol","date"])
symbols=sorted(prices.symbol.astype(str).unique())
factor_tables=[]
for symbol,stock in prices.groupby("symbol",sort=True):
    stock=stock.sort_values("date").set_index("date").reindex(calendar).rename_axis("date").reset_index()
    stock["symbol"]=symbol
    close=stock["adj_close"].where(stock["adj_close"]>0)
    previous=close.shift(lookback)
    count=close.rolling(lookback+1,min_periods=lookback+1).count()
    stock["momentum_20"]=(close/previous-1).where(count==lookback+1)
    factor_tables.append(stock[["date","symbol","momentum_20"]])
factors=pd.concat(factor_tables,ignore_index=True)
snapshot=factors.loc[factors.date.eq(signal_date)].copy()
entry=prices.loc[prices.date.eq(entry_date),["symbol","adj_open"]].rename(columns={"adj_open":"entry_open"})
exit_=prices.loc[prices.date.eq(exit_date),["symbol","adj_open"]].rename(columns={"adj_open":"exit_open"})
paired=snapshot.merge(entry,on="symbol",how="left",validate="one_to_one")
paired=paired.merge(exit_,on="symbol",how="left",validate="one_to_one")
paired=paired.dropna(subset=["momentum_20","entry_open","exit_open"]).copy()
paired=paired.loc[(paired.entry_open>0)&(paired.exit_open>0)].copy()
paired["forward_return"]=paired.exit_open/paired.entry_open-1
if len(paired)<5: raise ValueError("有效配对少于5只，停止计算")
if paired.momentum_20.nunique()<2 or paired.forward_return.nunique()<2: raise ValueError("动量或未来收益无足够变异，无法计算 Rank IC")
paired["factor_rank"]=paired.momentum_20.rank(method="average",ascending=False)
paired["return_rank"]=paired.forward_return.rank(method="average",ascending=False)
rank_ic=paired.factor_rank.corr(paired.return_rank)
paired["momentum_pct"]=paired.momentum_20*100
paired["forward_return_pct"]=paired.forward_return*100
paired=paired.sort_values(["factor_rank","symbol"]).reset_index(drop=True)
excluded=len(snapshot)-len(paired)
print("来源：SQLite；版本：QTP1-MARKET-FILES-1.0.0")
print("信号日：",signal_date.date(),"入场日：",entry_date.date(),"退出日：",exit_date.date())
print("原始截面：",len(snapshot),"有效配对：",len(paired),"缺失/无效排除：",excluded,"Rank IC：",rank_ic)
print(paired[["symbol","momentum_20","entry_open","exit_open","forward_return","factor_rank","return_rank"]].head(10).to_string(index=False))
out=prepare_lesson_output("lesson07")
paired.to_csv(out/"forward_returns_rank_ic.csv",index=False,encoding="utf-8-sig")
write_provenance(out,lesson="lesson07",research_dates=[signal_date,entry_date,next_signal_date,exit_date],fields=["date","symbol","adj_close","momentum_20","adj_open","forward_return","factor_rank","return_rank"],missing_counts={"snapshot_momentum_missing":int(snapshot.momentum_20.isna().sum()),"excluded_missing_or_invalid":int(excluded),"paired_missing":int(paired[["momentum_20","entry_open","exit_open","forward_return"]].isna().sum().sum())},result_files=["forward_returns_rank_ic.csv"],extra={"signal_date":str(signal_date.date()),"entry_date":str(entry_date.date()),"next_signal_date":str(next_signal_date.date()),"exit_date":str(exit_date.date()),"lookback_sessions":lookback,"rank_method":"average","rank_ic":float(rank_ic),"calendar_alignment":"independent trading_calendar; signal precedes future labels"})
print("结果目录：",out)
