#!/usr/bin/env python3
import sys; sys.path.insert(0,'.')
import pandas as pd, numpy as np
import config, universe_compare as uc
from backtest_engine import run_backtest
BASE='../data/processed/backtesting/grid_v1_full_20261231'
OUT='../data/processed/backtesting/meta_vote_20261231'
POOL={'932':'legacy','1052':'union1052','1134':'union'}
def run_div(p):
    d=pd.read_csv(f'{BASE}/{p}_div/summary.csv').sort_values('M3b',ascending=False); r=d[d.roe_thr.astype(float)==0.65].iloc[0]
    uc.set_pool(POOL[p]); filters=[x for x in str(r.filters).split('+') if x]; config.FILTER_INDICATORS=filters
    config.PE_THRESHOLD=float(r.pe_thr); config.PB_THRESHOLD=float(r.pb_thr); config.PR_THRESHOLD=float(r.pr_thr); config.ROE_THRESHOLD=float(r.roe_thr); config.MAX_POSITIONS=int(r.max_positions)
    trim=str(r.trim); config.WINSORIZE_ENABLED=trim!='raw'; config.THRESHOLD_TRIM_RATIO=float(trim) if trim!='raw' else .01
    config.DIVIDEND_MODE='declared'; config.DIVIDEND_TAX_ENABLED=True
    return run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method=str(r.ranking),filter_indicators=filters,ignore_first_cutoff_new_stock=True)
def yearly_mdd(e):
    e=pd.DataFrame(e); e['date']=pd.to_datetime(e['date']); e['year']=e.date.dt.year
    out={}
    for y,g in e.groupby('year'):
        s=g.sort_values('date')['strategy_equity'].astype(float)
        dd=s/s.cummax()-1
        out[int(y)]=float(dd.min())
    return pd.Series(out)
series={}
for p in ['932','1052','1134']:
    r=run_div(p); series[f'{p}_div']=yearly_mdd(r['equity_curve']); print('ran',p,flush=True)
for v in ['vote6','vote3_div']:
    eq=pd.read_csv(f'{OUT}/{v}_equity.csv'); series[v]=yearly_mdd(eq); print('loaded',v,flush=True)
df=pd.DataFrame(series).sort_index(); df.to_csv(f'{OUT}/meta_annual_max_drawdown.csv')
print((df*100).round(2).to_string())
# wins vs each / average
v='vote3_div'
for c in ['932_div','1052_div','1134_div','vote6']:
    print('meta3 lower mdd than',c,int((df[v]>df[c]).sum()),'/12; equal',int((df[v]==df[c]).sum()))
print('avg', (df.mean()*100).round(2).to_string())
