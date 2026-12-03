"""第04课 SQLite 版：净值、历史峰值、回撤与最大回撤。"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter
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
stock["running_peak"]=stock["nav"].cummax(skipna=False)
stock["drawdown"]=stock["nav"]/stock["running_peak"]-1
max_drawdown_signed=stock["drawdown"].min()
trough_index=stock["drawdown"].idxmin()
peak_index=stock.loc[:trough_index,"nav"].idxmax()
peak=stock.loc[peak_index]; trough=stock.loc[trough_index]
final_return=stock["nav"].iloc[-1]-1
print("来源：SQLite；期末累计收益：",f"{final_return:.2%}","最大回撤：",f"{-max_drawdown_signed:.2%}")
print("峰值：",peak.date,"谷底：",trough.date)
out=prepare_lesson_output("lesson04")
stock.to_csv(out/"drawdown.csv",index=False,encoding="utf-8-sig")
plt.rcParams["font.sans-serif"]=["Microsoft YaHei","SimHei","DejaVu Sans"]
plt.rcParams["axes.unicode_minus"]=False
fig,(ax_nav,ax_dd)=plt.subplots(2,1,figsize=(13,8),sharex=True,gridspec_kw={"height_ratios":[2,1]})
ax_nav.plot(stock.date,stock.nav,label="累计净值",linewidth=1.4)
ax_nav.plot(stock.date,stock.running_peak,label="历史峰值",linestyle="--",linewidth=1.1)
ax_nav.scatter(peak.date,peak.nav,marker="o",label="峰值")
ax_nav.scatter(trough.date,trough.nav,marker="v",label="谷底")
ax_nav.set_ylabel("NAV"); ax_nav.legend(); ax_nav.grid(alpha=.2)
ax_dd.plot(stock.date,stock.drawdown,linewidth=1); ax_dd.fill_between(stock.date,stock.drawdown,0,alpha=.2)
ax_dd.yaxis.set_major_formatter(PercentFormatter(xmax=1)); ax_dd.set_ylabel("Drawdown"); ax_dd.set_xlabel("Date"); ax_dd.grid(alpha=.2)
ax_dd.xaxis.set_major_locator(mdates.YearLocator()); ax_dd.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
fig.tight_layout(); fig.savefig(out/"drawdown.png",dpi=180,bbox_inches="tight"); plt.close(fig)
write_provenance(out,lesson="lesson04",research_dates=[stock.date.min(),stock.date.max()],fields=["date","symbol","adj_close","daily_return","nav","running_peak","drawdown"],missing_counts={k:int(stock[k].isna().sum()) for k in ["adj_close","daily_return","nav","drawdown"]},result_files=["drawdown.csv","drawdown.png"],extra={"max_drawdown_signed":float(max_drawdown_signed),"peak_date":str(peak.date.date()),"trough_date":str(trough.date.date()),"calendar_alignment":"independent trading_calendar"})
print("结果目录：",out)
