#!/usr/bin/env python3
import sys, os
sys.path.insert(0,'.')
import pandas as pd, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif']=['Arial Unicode MS','Heiti TC','STHeiti','DejaVu Sans']
import config, universe_compare as uc
from backtest_engine import run_backtest
from stock_selector import _load_dividend_panel
from data_loader import load_price_data

BASE='../data/processed/backtesting/grid_v1_full_20261231'
OUT='../data/processed/backtesting/1134_div_holdings_heatmap_20261231'
IMG='../docs/img/grid-2026-12-31/1134_div_holdings_heatmap.png'
os.makedirs(OUT,exist_ok=True)
names=pd.read_csv('../data/input/stock_names_full.csv',dtype={'code':str}).set_index('code')['name'].to_dict()
def name(c):
    n=names.get(c,c)
    if n.startswith('XD'): n=n[2:]
    return {'建设银':'建设银行','中国银':'中国银行'}.get(n,n)

d=pd.read_csv(f'{BASE}/1134_div/summary.csv').sort_values('M3b',ascending=False)
r0=d[d.roe_thr.astype(float)==0.65].iloc[0]
uc.set_pool('union'); filters=[x for x in str(r0.filters).split('+') if x]; config.FILTER_INDICATORS=filters
config.PE_THRESHOLD=float(r0.pe_thr); config.PB_THRESHOLD=float(r0.pb_thr); config.PR_THRESHOLD=float(r0.pr_thr); config.ROE_THRESHOLD=float(r0.roe_thr); config.MAX_POSITIONS=int(r0.max_positions)
trim=str(r0.trim); config.WINSORIZE_ENABLED=trim!='raw'; config.THRESHOLD_TRIM_RATIO=float(trim) if trim!='raw' else .01
config.DIVIDEND_MODE='declared'; config.DIVIDEND_TAX_ENABLED=True
r=run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method=str(r0.ranking),filter_indicators=filters,ignore_first_cutoff_new_stock=True)
snapshots=[]
for x in r['holding_snapshots']:
    if x is not None and len(x):
        dt=pd.Timestamp(x.rebalance_date.iloc[0]); snapshots.append((dt,list(x.stock_code.astype(str).str.zfill(6))))
snapshots=sorted(snapshots)
panel=_load_dividend_panel()
rows=[]
for i,(start,codes) in enumerate(snapshots):
    end=snapshots[i+1][0] if i+1<len(snapshots) else pd.Timestamp('2026-12-31')
    full=(end-start).days>=350
    label=f'{start.year}–{end.year}' if full else f'{start.year}*'
    for c in codes:
        p=load_price_data(c); p=p.sort_values('trade_date')
        srow=p[p.trade_date<=start].iloc[-1]; erow=p[p.trade_date<=end].iloc[-1]
        sp=float(srow['close_na']); ep=float(erow['close_na'])
        g=panel.get(c); div=0.0
        if g is not None: div=float(g[(g.ex_date>start)&(g.ex_date<=end)]['cash_div_per_10'].sum()/10.0)
        rows.append(dict(year_label=label,year=int(start.year),start_date=str(start.date()),end_date=str(end.date()),full_12m=full,code=c,name=name(c),hold=True,start_price=sp,end_price=ep,cash_div=div,price_return=ep/sp-1,total_return=(ep+div)/sp-1))
df=pd.DataFrame(rows); df.to_csv(f'{OUT}/holdings_12m_returns.csv',index=False)
print('unique',df.code.nunique(),'rows',len(df),'range',df.total_return.min(),df.total_return.max())
# order columns by first appearance, then frequency descending
first={}; count={}
for rrow in df.itertuples():
    first[rrow.name]=min(first.get(rrow.name,9999),rrow.year); count[rrow.name]=count.get(rrow.name,0)+1
stocks=sorted(first,key=lambda n:(first[n],-count[n],n))
labels=list(dict.fromkeys(df.year_label.tolist()))
mat=np.full((len(labels),len(stocks)),np.nan)
for rrow in df.itertuples():
    mat[labels.index(rrow.year_label),stocks.index(rrow.name)]=rrow.total_return*100
fig,ax=plt.subplots(figsize=(15,13.5))
cmap=matplotlib.colormaps['RdYlGn'].copy(); cmap.set_bad('#f1f5f9')
im=ax.imshow(mat.T,aspect='auto',cmap=cmap,vmin=-40,vmax=60)
ax.set_xticks(range(len(labels)),labels,rotation=45,ha='right',fontsize=9)
ax.set_yticks(range(len(stocks)),stocks,fontsize=8)
for i in range(len(stocks)):
    for j in range(len(labels)):
        if np.isfinite(mat[j,i]): ax.text(j,i,f'{mat[j,i]:.0f}',ha='center',va='center',fontsize=7.5)
ax.set_title('1134 股息推荐（PB10/ROE65/N5）持仓期间涨跌（含现金分红，未扣税；2026* 为未满12月）')
ax.set_xlabel('持仓年度（5月→次年5月）；空白=未持有'); ax.set_ylabel('股票（按首次进入持仓年份排序）')
ax.set_xticks(np.arange(-.5,len(labels),1),minor=True); ax.set_yticks(np.arange(-.5,len(stocks),1),minor=True); ax.grid(which='minor',color='white',lw=.5); ax.tick_params(which='minor',length=0)
fig.colorbar(im,ax=ax,shrink=.75,label='持有期涨跌（%）')
fig.tight_layout(); fig.savefig(IMG,dpi=170); plt.close(fig)
print('saved',IMG); print(labels); print(stocks)
