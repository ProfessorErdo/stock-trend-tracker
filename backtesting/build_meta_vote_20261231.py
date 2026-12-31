#!/usr/bin/env python3
"""Meta vote strategy: 6 recommendations (or 3 dividend-only), top 5 annually.
Tie-break only uses each source strategy's cumulative return through the prior year-end.
"""
import os, sys
sys.path.insert(0, '.')
from collections import Counter
import numpy as np, pandas as pd, copy
import config
import universe_compare as uc
from backtest_engine import run_backtest
from performance import calculate_performance

BASE='../data/processed/backtesting/grid_v1_full_20261231'
OUT='../data/processed/backtesting/meta_vote_20261231'
os.makedirs(OUT, exist_ok=True)
NAMES = pd.read_csv('../data/input/stock_names_full.csv', dtype={'code':str}).set_index('code')['name'].to_dict()
POOL_MODE={'932':'legacy','1052':'union1052','1134':'union'}
SOURCE = [(p,m) for p in ['932','1052','1134'] for m in ['div','nodiv']]
LABEL = {(p,m): f'{p}_{m}' for p,m in SOURCE}
ORDER = [LABEL[x] for x in SOURCE]

def load_summary(p,m):
    return pd.read_csv(f'{BASE}/{p}_{m}/summary.csv').sort_values('M3b', ascending=False).reset_index(drop=True)

def rec_row(p,m):
    d=load_summary(p,m)
    return d.iloc[0] if m=='nodiv' else d[d.roe_thr.astype(float)==0.65].iloc[0]

def configure_source(p,m,row):
    uc.set_pool(POOL_MODE[p])
    filters=[x for x in str(row['filters']).split('+') if x]
    config.FILTER_INDICATORS=filters
    config.PE_THRESHOLD=float(row['pe_thr']); config.PB_THRESHOLD=float(row['pb_thr']); config.PR_THRESHOLD=float(row['pr_thr'])
    config.ROE_THRESHOLD=float(row['roe_thr']); config.MAX_POSITIONS=int(row['max_positions'])
    trim=str(row['trim']); config.WINSORIZE_ENABLED=trim!='raw'; config.THRESHOLD_TRIM_RATIO=float(trim) if trim!='raw' else .01
    config.DIVIDEND_MODE='declared'; config.DIVIDEND_TAX_ENABLED=True
    return filters, str(row['ranking'])

def run_source(p,m,row):
    filters, ranking = configure_source(p,m,row)
    return run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method=ranking,
                        filter_indicators=filters, ignore_first_cutoff_new_stock=True)

def holdings_by_year(r):
    out={}
    for x in r.get('holding_snapshots',[]):
        if x is None or len(x)==0: continue
        y=pd.Timestamp(x.rebalance_date.iloc[0]).year
        out[y]=list(x.stock_code.astype(str).str.zfill(6))
    return out

def prior_returns(eq, years):
    eq=eq.copy(); eq['date']=pd.to_datetime(eq['date'])
    eq=eq.sort_values('date')
    out={}
    for y in years:
        dec=pd.Timestamp(f'{y-1}-12-31')
        prev=eq[eq.date<=dec]
        out[y]=(float(prev.iloc[-1]['strategy_equity'])/config.INITIAL_CAPITAL-1) if len(prev) else np.nan
    return out

def choose(votes, support, prior, allowed, fallback_order):
    # higher votes; then higher prior return of the best supporting strategy; then stable order
    scored=[]
    for code,v in votes.items():
        labels=support.get(code,[])
        pv=[prior[L] for L in labels if L in prior and pd.notna(prior[L])]
        best=max(pv) if pv else 0.0
        bestlab=max(labels, key=lambda L:(prior.get(L, -999) if pd.notna(prior.get(L,np.nan)) else -999)) if labels else ''
        scored.append((code,v,best,bestlab))
    scored.sort(key=lambda x:(-x[1],-x[2],fallback_order.index(x[3]) if x[3] in fallback_order else 99,x[0]))
    return scored[:5]

def performance(r):
    p=calculate_performance(r['equity_curve'], r['cutoff_dates'], r['trade_records'])
    return dict(M3b=float(p['annual_return_since_first_investment']),M1=float(p['annual_return']),
                sharpe=float(p['sharpe_ratio']),mdd=float(p['max_drawdown']))

def main():
    src_rows={x:rec_row(*x) for x in SOURCE}
    src_runs={}; snap={}; prior={}
    for x in SOURCE:
        lab=LABEL[x]; print('source',lab,flush=True)
        r=run_source(*x,src_rows[x]); src_runs[lab]=r; snap[lab]=holdings_by_year(r)
        years=sorted(snap[lab]); prior[lab]=prior_returns(r['equity_curve'], years)
    years=sorted(set().union(*[set(v) for v in snap.values()]))
    print('years',years)
    cutoffs={pd.Timestamp(c).year:pd.Timestamp(c) for c in src_runs[ORDER[0]]['cutoff_dates']}
    selection_rows=[]; meta_cases={}
    for version,labels in [('vote6',ORDER),('vote3_div',[LABEL[x] for x in SOURCE if x[1]=='div'])]:
        sels={}
        for y in years:
            votes=Counter(); support={}
            for lab in labels:
                for code in snap[lab].get(y,[]):
                    votes[code]+=1; support.setdefault(code,[]).append(lab)
            top=choose(votes,support,{L:prior[L].get(y,np.nan) for L in labels},labels,labels)
            sels[cutoffs[y]]=[x[0] for x in top]
            for i,(code,v,pv,bestlab) in enumerate(top,1):
                selection_rows.append(dict(version=version,year=y,rank=i,code=code,name=NAMES.get(code,code),votes=v,
                                           prior_best=pv,support=';'.join(support.get(code,[])),best_support=bestlab))
        meta_cases[version]=sels
    pd.DataFrame(selection_rows).to_csv(f'{OUT}/meta_selections.csv',index=False)
    # run meta backtests
    results=[]
    for version,sels in meta_cases.items():
        uc.set_pool('union')
        # combine all three pools so every voted stock has prices (benchmark is irrelevant here)
        allfiles=copy.deepcopy(config.EXISTING_STOCK_POOL_FILES)
        for nm,paths in uc.LEGACY_POOL_FILES.items(): allfiles.setdefault(nm,[]).extend(paths)
        config.EXISTING_STOCK_POOL_FILES=allfiles
        config.MAX_POSITIONS=5; config.DIVIDEND_MODE='declared'; config.DIVIDEND_TAX_ENABLED=True
        r=run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method='pb',filter_indicators=[],
                       ignore_first_cutoff_new_stock=True,preselected_by_cutoff=sels)
        m=performance(r); m['version']=version; results.append(m)
        a=[]
        p=calculate_performance(r['equity_curve'],r['cutoff_dates'],r['trade_records'])
        for _,x in p['annual_returns'].iterrows(): a.append(dict(version=version,year=int(x['year']),return_=float(x['strategy_return'])))
        pd.DataFrame(a).to_csv(f'{OUT}/{version}_annual.csv',index=False)
        pd.DataFrame(r['trade_records']).to_csv(f'{OUT}/{version}_trades.csv',index=False)
        pd.DataFrame(r['equity_curve'])[['date','strategy_equity']].to_csv(f'{OUT}/{version}_equity.csv',index=False)
        for hx in r.get('holding_snapshots',[]):
            if hx is not None and len(hx) and pd.Timestamp(hx.rebalance_date.iloc[0])==pd.Timestamp('2026-05-06'):
                hx.to_csv(f'{OUT}/{version}_holdings_2026.csv',index=False)
        print(version,m,flush=True)
    res=pd.DataFrame(results); res.to_csv(f'{OUT}/meta_summary.csv',index=False)
    # source summary for reference
    refs=[]
    for x in SOURCE:
        lab=LABEL[x]; r=src_rows[x]
        refs.append(dict(source=lab,M3b=float(r.M3b),M1=float(r.M1),sharpe=float(r.sharpe),mdd=float(r.mdd)))
    pd.DataFrame(refs).to_csv(f'{OUT}/source_summary.csv',index=False)
    print(res.to_string(index=False))
    print('saved',OUT)

if __name__=='__main__':
    main()
