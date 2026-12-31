#!/usr/bin/env python3
"""Test three causal meta-strategy directions using only the 3 dividend sources."""
import os, sys, copy
sys.path.insert(0, '.')
from collections import Counter
import numpy as np, pandas as pd
import config, universe_compare as uc
import data_loader
from backtest_engine import run_backtest
from performance import calculate_performance

BASE='../data/processed/backtesting/grid_v1_full_20261231'
META='../data/processed/backtesting/meta_vote_20261231'
OUT='../data/processed/backtesting/meta_variants_20261231'
os.makedirs(OUT,exist_ok=True)
POOL_MODE={'932':'legacy','1052':'union1052','1134':'union'}
POOLS=['932','1052','1134']
ORDER=[f'{p}_div' for p in POOLS]
NAMES=pd.read_csv('../data/input/stock_names_full.csv',dtype={'code':str}).set_index('code')['name'].to_dict()

def rec_row(p):
    d=pd.read_csv(f'{BASE}/{p}_div/summary.csv').sort_values('M3b',ascending=False)
    return d[d.roe_thr.astype(float)==0.65].iloc[0]

def set_source(p,row):
    uc.set_pool(POOL_MODE[p]); filters=[x for x in str(row.filters).split('+') if x]
    config.FILTER_INDICATORS=filters; config.PE_THRESHOLD=float(row.pe_thr); config.PB_THRESHOLD=float(row.pb_thr); config.PR_THRESHOLD=float(row.pr_thr)
    config.ROE_THRESHOLD=float(row.roe_thr); config.MAX_POSITIONS=int(row.max_positions)
    trim=str(row.trim); config.WINSORIZE_ENABLED=trim!='raw'; config.THRESHOLD_TRIM_RATIO=float(trim) if trim!='raw' else .01
    config.DIVIDEND_MODE='declared'; config.DIVIDEND_TAX_ENABLED=True
    return filters, str(row.ranking)

def run_source(p,row):
    filters,ranking=set_source(p,row)
    return run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method=ranking,filter_indicators=filters,ignore_first_cutoff_new_stock=True)

def hold_by_year(r):
    out={}
    for x in r.get('holding_snapshots',[]):
        if x is not None and len(x): out[pd.Timestamp(x.rebalance_date.iloc[0]).year]=list(x.stock_code.astype(str).str.zfill(6))
    return out

def perf(r):
    p=calculate_performance(r['equity_curve'],r['cutoff_dates'],r['trade_records'])
    return dict(M3b=float(p['annual_return_since_first_investment']),M1=float(p['annual_return']),sharpe=float(p['sharpe_ratio']),mdd=float(p['max_drawdown']))

def combine_pool():
    uc.set_pool('union')
    files=copy.deepcopy(config.EXISTING_STOCK_POOL_FILES)
    for nm,paths in uc.LEGACY_POOL_FILES.items(): files.setdefault(nm,[]).extend(paths)
    config.EXISTING_STOCK_POOL_FILES=files

def prior_source_weights(annual, year):
    # annual: {source: Series indexed by year}; trailing up to 3 years prior
    ys=[y for y in range(2015,year)][-3:]
    vols={}
    for p in POOLS:
        vals=annual[p].reindex(ys).dropna()
        vols[p]=float(vals.std(ddof=1)) if len(vals)>=2 else np.nan
    if any(np.isnan(v) or v<=0 for v in vols.values()):
        return {p:1/3 for p in POOLS}, vols
    inv={p:1/v for p,v in vols.items()}; s=sum(inv.values())
    return {p:inv[p]/s for p in POOLS}, vols

def capped_weights(base, cap=.20):
    base={k:float(v) for k,v in base.items() if v>0}; w=base.copy(); total=sum(w.values())
    if total<=0: return {}
    w={k:v/total for k,v in w.items()}
    for _ in range(20):
        over=[k for k,v in w.items() if v>cap+1e-12]
        if not over: break
        fixed={k:cap for k in over}; rest=[k for k in w if k not in fixed]
        remaining=1-len(fixed)*cap
        s=sum(base[k] for k in rest)
        w={**fixed, **({k:remaining*base[k]/s for k in rest} if rest and s>0 else {})}
    return w

def choose_consensus(votes, support, prior_cum, fallback_order, n=6):
    scored=[]
    for code,v in votes.items():
        labs=support.get(code,[]); vals=[prior_cum.get(l,np.nan) for l in labs]
        best=max([x for x in vals if pd.notna(x)] or [0.0])
        bestlab=max(labs,key=lambda l:(prior_cum.get(l,-999) if pd.notna(prior_cum.get(l,np.nan)) else -999)) if labs else ''
        scored.append((code,v,best,bestlab))
    scored.sort(key=lambda x:(-x[1],-x[2],fallback_order.index(x[3]) if x[3] in fallback_order else 99,x[0]))
    return scored[:n]

def main():
    recs={p:rec_row(p) for p in POOLS}
    annual={}; src_hold={}; src_runs={}
    for p in POOLS:
        print('source',p,flush=True); r=run_source(p,recs[p]); src_runs[p]=r; src_hold[p]=hold_by_year(r)
        a=pd.read_csv(f'{BASE}/{p}_div/annual.csv'); a=a[a.spec_id==recs[p].spec_id].set_index('year')['return_']
        annual[p]=a
    cutoffs={pd.Timestamp(c).year:pd.Timestamp(c) for c in src_runs['932']['cutoff_dates']}
    years=sorted(set(cutoffs)&set.intersection(*[set(v) for v in src_hold.values()]))
    # inverse-vol source weights and union weights
    risk_sel={}; risk_weights={}; risk_log=[]
    for y in years:
        w,vols=prior_source_weights(annual,y)
        union={}
        for p in POOLS:
            for c in src_hold[p].get(y,[]): union[c]=union.get(c,0)+w[p]/len(src_hold[p][y])
        union=capped_weights(union,.20)
        risk_sel[cutoffs[y]]=list(union); risk_weights[cutoffs[y]]=union
        risk_log.append(dict(year=y,**{f'w_{p}':w[p] for p in POOLS},**{f'vol_{p}':vols[p] for p in POOLS}))
    pd.DataFrame(risk_log).to_csv(f'{OUT}/source_risk_weights.csv',index=False)
    # consensus 6 + stock inverse vol (prior 252 trading days)
    cons_sel={}; cons_weights={}; cons_log=[]
    prices={}
    for y in years:
        votes=Counter(); support={}
        for p in POOLS:
            for c in src_hold[p].get(y,[]): votes[c]+=1; support.setdefault(c,[]).append(p)
        prior_cum={p:float(np.prod(1+annual[p].reindex([x for x in range(2015,y) if x in annual[p].index]).fillna(0).values)-1) for p in POOLS}
        top=choose_consensus(votes,support,prior_cum,POOLS,6)
        codes=[x[0] for x in top]; vol={}
        for c in codes:
            if c not in prices: prices[c]=data_loader.load_price_data(c)
            df=prices[c]; df=df[df.trade_date<=cutoffs[y]].sort_values('trade_date').tail(253)
            ret=df['close_na'].pct_change().dropna() if 'close_na' in df else df['close'].pct_change().dropna()
            vol[c]=float(ret.std()*np.sqrt(252)) if len(ret)>=20 else np.nan
        valid=[v for v in vol.values() if pd.notna(v) and v>0]
        median=float(np.median(valid)) if valid else .20
        base={c:1/(vol[c] if pd.notna(vol[c]) and vol[c]>0 else median) for c in codes}
        w=capped_weights(base,.20)
        cons_sel[cutoffs[y]]=codes; cons_weights[cutoffs[y]]=w
        cons_log.append(dict(year=y,codes=','.join(codes),votes=','.join(str(votes[c]) for c in codes),weights=','.join(f'{w[c]:.4f}' for c in codes),vols=','.join(f'{vol[c]:.4f}' if pd.notna(vol[c]) else 'NA' for c in codes)))
    pd.DataFrame(cons_log).to_csv(f'{OUT}/consensus6_weights.csv',index=False)
    # volatility target using vote3 base holdings; prior calendar-year daily vol of vote3
    meta_sel=pd.read_csv(f'{META}/meta_selections.csv',dtype={'code':str}); meta_sel=meta_sel[meta_sel.version=='vote3_div']
    eq=pd.read_csv(f'{META}/vote3_div_equity.csv',parse_dates=['date']); eq['ret']=eq.strategy_equity.pct_change()
    base_sel={cutoffs[int(y)]: list(g.sort_values('rank').code) for y,g in meta_sel.groupby('year')}
    vt={}; vt_log=[]
    for target in [0.15,0.20]:
        sel={}; ws={}
        for y in years:
            if y==2015:
                exposure=1.0; vol=np.nan
            else:
                prev=eq[eq.date.dt.year==(y-1)].ret.dropna()
                vol=float(prev.std()*np.sqrt(252)) if len(prev)>=20 else np.nan
                exposure=min(1.0, target/vol) if pd.notna(vol) and vol>0 else 1.0
            codes=base_sel[cutoffs[y]]; w={c:exposure/len(codes) for c in codes}
            sel[cutoffs[y]]=codes; ws[cutoffs[y]]=w
            vt_log.append(dict(target=target,year=y,prior_vol=vol,exposure=exposure,codes=','.join(codes)))
        vt[f'vote3_vol{int(target*100)}']=(sel,ws)
    pd.DataFrame(vt_log).to_csv(f'{OUT}/voltarget_exposure.csv',index=False)
    # run all variants
    variants={'risk_weighted':(risk_sel,risk_weights),'consensus6_invvol':(cons_sel,cons_weights)}
    variants.update(vt)
    results=[]
    for name,(sel,ws) in variants.items():
        print('run',name,flush=True); combine_pool()
        r=run_backtest('2015-01-01','2026-12-31',frequency='annual',ranking_method='pb',filter_indicators=[],
                       ignore_first_cutoff_new_stock=True,preselected_by_cutoff=sel,weights_by_cutoff=ws)
        m=perf(r); m['variant']=name; results.append(m)
        pd.DataFrame(r['equity_curve'])[['date','strategy_equity']].to_csv(f'{OUT}/{name}_equity.csv',index=False)
        pd.DataFrame(r['trade_records']).to_csv(f'{OUT}/{name}_trades.csv',index=False)
        # annual
        p=calculate_performance(r['equity_curve'],r['cutoff_dates'],r['trade_records'])
        pd.DataFrame(p['annual_returns']).to_csv(f'{OUT}/{name}_annual.csv',index=False)
        print(name,m,flush=True)
    pd.DataFrame(results).to_csv(f'{OUT}/variants_summary.csv',index=False)
    # reference
    base=pd.read_csv(f'{META}/meta_summary.csv'); base=base[base.version=='vote3_div']
    print('base',base.to_dict('records'))
    print(pd.DataFrame(results).to_string(index=False)); print('saved',OUT)

if __name__=='__main__': main()
