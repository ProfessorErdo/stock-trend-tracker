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
META='../data/processed/backtesting/meta_vote_20261231'
OUT='../data/processed/backtesting/holdings_heatmap_20261231'
IMG='../docs/img/grid-2026-12-31'
os.makedirs(OUT,exist_ok=True); os.makedirs(IMG,exist_ok=True)
names=pd.read_csv('../data/input/stock_names_full.csv',dtype={'code':str}).set_index('code')['name'].to_dict()
indmap=pd.read_csv('../docs/data/stock_industry_map_2026-12-31.csv',dtype={'code':str}).set_index('code')['industry'].to_dict()
_ind_counts=pd.Series(indmap).value_counts()
INDUSTRY_ORDER={k:i for i,k in enumerate(sorted(_ind_counts.index,key=lambda k:(-_ind_counts[k],k)))}
def industry_short(x):
    for suf in ['Ⅱ','Ⅲ']:
        if x.endswith(suf): return x[:-1]
    return x
def cleanname(c):
    n=names.get(c,c)
    if n.startswith('XD'): n=n[2:]
    return {'建设银':'建设银行','中国银':'中国银行'}.get(n,n)
POOL={'932':'legacy','1052':'union1052','1134':'union'}
STRATS=[('932_div','932 股息','source'),('932_nodiv','932 非股息','source'),('1052_div','1052 股息','source'),('1052_nodiv','1052 非股息','source'),('1134_div','1134 股息','source'),('1134_nodiv','1134 非股息','source'),('vote6','vote6 元策略','meta'),('vote3_div','vote3_div 元策略','meta')]
def rec(p,m):
    d=pd.read_csv(f'{BASE}/{p}_{m}/summary.csv').sort_values('M3b',ascending=False)
    return d.iloc[0] if m=='nodiv' else d[d.roe_thr.astype(float)==0.65].iloc[0]
def set_src(p,m,r):
    uc.set_pool(POOL[p]); filters=[x for x in str(r.filters).split('+') if x]; config.FILTER_INDICATORS=filters
    config.PE_THRESHOLD=float(r.pe_thr); config.PB_THRESHOLD=float(r.pb_thr); config.PR_THRESHOLD=float(r.pr_thr); config.ROE_THRESHOLD=float(r.roe_thr); config.MAX_POSITIONS=int(r.max_positions)
    trim=str(r.trim); config.WINSORIZE_ENABLED=trim!='raw'; config.THRESHOLD_TRIM_RATIO=float(trim) if trim!='raw' else .01
    config.DIVIDEND_MODE='declared'; config.DIVIDEND_TAX_ENABLED=True
    return filters,str(r.ranking)
def snapshot_years(r):
    out={}
    for x in r.get('holding_snapshots',[]):
        if x is not None and len(x): out[pd.Timestamp(x.rebalance_date.iloc[0]).year]=list(x.stock_code.astype(str).str.zfill(6))
    return out
def build_rows(hold,date_by_year,title):
    panel=_load_dividend_panel(); years=sorted(hold)
    rows=[]; price_cache={}
    for i,y in enumerate(years):
        start=date_by_year[y]; end=date_by_year[years[i+1]] if i+1<len(years) else pd.Timestamp('2026-12-31')
        full=(end-start).days>=350; label=f'{start.year}–{end.year}' if full else f'{start.year}*'
        for c in hold[y]:
            if c not in price_cache: price_cache[c]=load_price_data(c).sort_values('trade_date')
            p=price_cache[c]; sr=p[p.trade_date<=start].iloc[-1]; er=p[p.trade_date<=end].iloc[-1]
            sp=float(sr.close_na); ep=float(er.close_na); g=panel.get(c); div=float(g[(g.ex_date>start)&(g.ex_date<=end)]['cash_div_per_10'].sum()/10) if g is not None else 0.0
            rows.append(dict(year_label=label,year_status='full' if full else 'partial',year=y,start_date=str(start.date()),end_date=str(end.date()),code=c,name=cleanname(c),industry=indmap.get(c,'未分类'),start_price=sp,end_price=ep,cash_div=div,price_return=ep/sp-1,total_return=(ep+div)/sp-1))
    return pd.DataFrame(rows)
def stock_stats(df):
    d=df.copy(); d['days']=(pd.to_datetime(d.end_date)-pd.to_datetime(d.start_date)).dt.days
    out=[]
    for (code,name,ind),g in d.groupby(['code','name','industry']):
        # Compounded annualized return over all held periods for this strategy.
        # Actual day counts; 2026* is partial and annualized by its 8-month window.
        ann=np.expm1(np.log1p(g.total_return).sum()*365/max(int(g.days.sum()),1))
        out.append(dict(code=code,name=name,industry=ind,annualized_return=ann,n_hold_years=len(g),win_rate=float((g.total_return>0).mean()),worst_year=float(g.total_return.min()),best_year=float(g.total_return.max())))
    st=pd.DataFrame(out); st['industry_order']=st.industry.map(INDUSTRY_ORDER)
    return st.sort_values(['industry_order','annualized_return','n_hold_years','code'],ascending=[True,False,False,True]).reset_index(drop=True)

def plot(df,stats,title,fn):
    stocks=list(stats.code); labels=list(dict.fromkeys(df.year_label.tolist()))
    mat=np.full((len(labels),len(stocks)),np.nan)
    for r in df.itertuples(): mat[labels.index(r.year_label),stocks.index(r.code)]=r.total_return*100
    fig,ax=plt.subplots(figsize=(15,max(6.5,.4*len(stocks)+2.8)))
    cmap=matplotlib.colormaps['RdYlGn'].copy(); cmap.set_bad('#f1f5f9')
    im=ax.imshow(mat.T,aspect='auto',cmap=cmap,vmin=-40,vmax=60)
    ax.set_xticks(range(len(labels)),labels,rotation=45,ha='right',fontsize=9)
    ylabels=[f'{industry_short(r.industry)} · {r.name}' for r in stats.itertuples()]
    ax.set_yticks(range(len(stocks)),ylabels,fontsize=7.3)
    for i in range(len(stocks)):
        for j in range(len(labels)):
            if np.isfinite(mat[j,i]): ax.text(j,i,f'{mat[j,i]:.0f}',ha='center',va='center',fontsize=8 if len(stocks)<30 else 6.2)
    # thick separators between industry groups
    for i in range(1,len(stats)):
        if stats.industry.iloc[i]!=stats.industry.iloc[i-1]: ax.axhline(i-.5,color='white',lw=2.8)
    ax.set_title(title+'（含现金分红，未扣税；2026* 为未满12月）')
    ax.set_xlabel('持仓年度（5月→次年5月）；空白=未持有'); ax.set_ylabel('股票（先行业；组内按持有期年化收益↓）')
    ax.set_xticks(np.arange(-.5,len(labels),1),minor=True); ax.set_yticks(np.arange(-.5,len(stocks),1),minor=True); ax.grid(which='minor',color='white',lw=.5); ax.tick_params(which='minor',length=0)
    fig.colorbar(im,ax=ax,shrink=.75,label='持有期涨跌（%）'); fig.tight_layout(); fig.savefig(fn,dpi=150); plt.close(fig)
    print(fn,len(stocks),'stocks',len(df),'rows')

def main():
    meta=pd.read_csv(f'{META}/meta_selections.csv',dtype={'code':str}); date_by_year=None; results=[]
    for key,label,kind in STRATS:
        print('strategy',key,flush=True)
        if kind=='source':
            p,m=key.split('_'); r0=rec(p,m); f,rnk=set_src(p,m,r0)
            rr=run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method=rnk,filter_indicators=f,ignore_first_cutoff_new_stock=True)
            hold=snapshot_years(rr)
            if date_by_year is None:
                date_by_year={pd.Timestamp(x.rebalance_date.iloc[0]).year:pd.Timestamp(x.rebalance_date.iloc[0]) for x in rr['holding_snapshots'] if x is not None and len(x)}
            title=f'{label}推荐'
        else:
            hold={int(y): list(g.sort_values('rank').code) for y,g in meta[meta.version==key].groupby('year')}
            title=f'{label}'
        df=build_rows(hold,date_by_year,title); df.to_csv(f'{OUT}/{key}_12m_returns.csv',index=False)
        st=stock_stats(df); st.to_csv(f'{OUT}/{key}_stock_ranking.csv',index=False)
        plot(df,st,title,f'{IMG}/{key}_holdings_heatmap.png')
        results.append(dict(strategy=key,label=label,kind=kind,unique_stocks=df.code.nunique(),rows=len(df),first=df.year.min(),last=df.year.max(),partial=df[df.year_status!='full'].year_label.nunique()))
    pd.DataFrame(results).to_csv(f'{OUT}/gallery_summary.csv',index=False)
    print(pd.DataFrame(results).to_string(index=False))
if __name__=='__main__': main()
