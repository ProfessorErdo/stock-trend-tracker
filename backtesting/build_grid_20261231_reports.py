#!/usr/bin/env python3
"""Build 6 cell reports + 2x3 summary for grid_v1 full run 2026-12-31."""
import os, sys
sys.path.insert(0, '.')
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif']=['Arial Unicode MS','Heiti TC','STHeiti','DejaVu Sans']
import config
import universe_compare as uc
from backtest_engine import run_backtest

BASE = '../data/processed/backtesting/grid_v1_full_20261231'
IMG = '../docs/img/grid-2026-12-31'
os.makedirs(IMG, exist_ok=True)
names = pd.read_csv('../data/input/stock_names_full.csv', dtype={'code':str}).set_index('code')['name'].to_dict()
POOL_MODE = {'932':'legacy','1052':'union1052','1134':'union'}
POOLS = ['932','1052','1134']
MODES = ['div','nodiv']
META_DIR = '../data/processed/backtesting/meta_vote_20261231'
META = {'vote6':'6策略投票','vote3_div':'3股息投票'}


def meta_hold_text(v):
    h = pd.read_csv(f'{META_DIR}/{v}_holdings_2026.csv')
    return ', '.join(f'{names.get(str(c).zfill(6), c)} {w*100:.1f}%' for c, w in zip(h.stock_code, h.weight))


def load(pool, mode):
    d = pd.read_csv(f'{BASE}/{pool}_{mode}/summary.csv')
    return d.sort_values('M3b', ascending=False).reset_index(drop=True)

def short(r):
    trim = 'raw' if str(r['trim']) == 'raw' else f"{float(r['trim'])*100:g}%"
    parts = []
    f = str(r['filters']).split('+')
    if 'pe' in f: parts.append(f"PE{int(float(r['pe_thr'])*100)}")
    if 'pb' in f: parts.append(f"PB{int(float(r['pb_thr'])*100)}")
    if 'pr' in f: parts.append(f"PR{int(float(r['pr_thr'])*100)}")
    label = f"{r['filters']} {'/'.join(parts)}/ROE{int(float(r['roe_thr'])*100)} {r['ranking']} {trim} N{int(r['max_positions'])}"
    return label

def rec_row(d, mode):
    if mode == 'div':
        x = d[d['roe_thr'].astype(float) == 0.65]
        return (x if len(x) else d).iloc[0]
    return d.iloc[0]

def run_rec(pool, mode, row):
    uc.set_pool(POOL_MODE[pool])
    filters = [x for x in str(row['filters']).split('+') if x]
    config.FILTER_INDICATORS = filters
    config.PE_THRESHOLD = float(row['pe_thr']); config.PB_THRESHOLD = float(row['pb_thr']); config.PR_THRESHOLD = float(row['pr_thr'])
    config.ROE_THRESHOLD = float(row['roe_thr']); config.MAX_POSITIONS = int(row['max_positions'])
    trim = str(row['trim']); config.WINSORIZE_ENABLED = trim != 'raw'; config.THRESHOLD_TRIM_RATIO = float(trim) if trim != 'raw' else 0.01
    config.DIVIDEND_MODE = 'declared'; config.DIVIDEND_TAX_ENABLED = True
    return run_backtest('2015-01-01', '2026-12-31', frequency='annual', ranking_method=str(row['ranking']),
                        filter_indicators=filters, ignore_first_cutoff_new_stock=True)

def annual_of(pool, mode, ids):
    a = pd.read_csv(f'{BASE}/{pool}_{mode}/annual.csv')
    return a[a.spec_id.isin(ids)].pivot(index='spec_id', columns='year', values='return_')

def heatmap(pool, mode, top):
    a = annual_of(pool, mode, list(top.spec_id))
    data = a.values * 100
    labels = [short(r) for _, r in top.iterrows()]
    fig, ax = plt.subplots(figsize=(12, .55*len(labels)+1.8))
    im = ax.imshow(data, cmap='RdYlGn', aspect='auto', vmin=-40, vmax=60)
    ax.set_xticks(range(a.shape[1]), a.columns, rotation=45)
    ax.set_yticks(range(len(labels)), labels, fontsize=7)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            ax.text(j, i, f'{data[i,j]:.0f}', ha='center', va='center', fontsize=7)
    ax.set_title(f'{pool} × {mode}: top5 annual returns (%)')
    fig.colorbar(im, ax=ax, shrink=.8); fig.tight_layout()
    fn = f'{IMG}/{pool}_{mode}_annual_top5.png'; fig.savefig(fn, dpi=160); plt.close(fig); return fn

def bars(pool, mode, d):
    t = d.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, .45*len(t)+1.6))
    ax.barh([short(r) for _, r in t.iterrows()], t['M3b']*100, color='#4C72B0')
    for i, v in enumerate(t['M3b']*100): ax.text(v+.05, i, f'{v:.2f}', va='center', fontsize=7)
    ax.set_xlabel('M3b (%)'); ax.set_title(f'{pool} × {mode}: top15 by M3b (tax)')
    fig.tight_layout(); fn = f'{IMG}/{pool}_{mode}_top15.png'; fig.savefig(fn, dpi=160); plt.close(fig); return fn

def equity_charts(pool, mode, r):
    e = r['equity_curve'].copy()
    e['date'] = pd.to_datetime(e['date'])
    norm = e['strategy_equity'] / e['strategy_equity'].iloc[0]
    bench = e['benchmark_equity'] / e['benchmark_equity'].iloc[0]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(e.date, norm, label='strategy', lw=1.4); ax.plot(e.date, bench, label='benchmark (pool)', lw=1.0, alpha=.8)
    ax.set_yscale('log'); ax.set_ylabel('net value (log, start=1)'); ax.set_title(f'{pool} × {mode}: recommended equity'); ax.legend(); fig.tight_layout()
    fn1 = f'{IMG}/{pool}_{mode}_equity.png'; fig.savefig(fn1, dpi=160); plt.close(fig)
    dd = e['strategy_equity'] / e['strategy_equity'].cummax() - 1
    fig, ax = plt.subplots(figsize=(9, 3.4)); ax.plot(e.date, dd*100, color='#b91c1c', lw=1.1)
    ax.fill_between(e.date, dd*100, 0, color='#b91c1c', alpha=.18); ax.set_ylabel('drawdown (%)'); ax.set_title(f'{pool} × {mode}: recommended drawdown'); fig.tight_layout()
    fn2 = f'{IMG}/{pool}_{mode}_drawdown.png'; fig.savefig(fn2, dpi=160); plt.close(fig)
    return fn1, fn2

def holdings_of(r):
    for x in r.get('holding_snapshots', []):
        if x is None or len(x) == 0: continue
        if pd.Timestamp(x.rebalance_date.iloc[0]) == pd.Timestamp('2026-05-06'):
            return ', '.join(f'{names.get(c,c)} {w*100:.1f}%' for c, w in zip(x.stock_code, x.weight))
    return '—'

def robust(d, annual, mode):
    annual = annual.pivot(index='spec_id', columns='year', values='return_')
    rows=[]
    for _, r in d.iterrows():
        a = annual.loc[r.spec_id]
        ex = a[[y for y in a.index if 2016 <= y <= 2026 and y != 2021]].dropna()
        ex_ann = np.prod(1 + ex.values) ** (1/len(ex)) - 1 if len(ex) else np.nan
        aw = a[[y for y in a.index if 2016 <= y <= 2026]].dropna()
        drop = aw.drop(aw.idxmax()).dropna() if len(aw) else aw
        drop_ann = np.prod(1 + drop.values) ** (1/len(drop)) - 1 if len(drop) else np.nan
        rows.append((r.spec_id, ex_ann, drop_ann))
    z = pd.DataFrame(rows, columns=['spec_id','ex2021','dropbest'])
    m = d.merge(z, on='spec_id', how='left')
    m = m.sort_values('M3b', ascending=False)
    exbest = m.sort_values('ex2021', ascending=False).iloc[0]
    dropbest = m.sort_values('dropbest', ascending=False).iloc[0]
    return m, exbest, dropbest

def main():
    summaries = {(p,m): load(p,m) for p in POOLS for m in MODES}
    recs = {}; equity = {}; hold = {}
    for p in POOLS:
        for m in MODES:
            d = summaries[(p,m)]; r = rec_row(d,m); recs[(p,m)] = r
            rr = run_rec(p,m,r); equity[(p,m)] = rr
            hold[(p,m)] = holdings_of(rr)
    meta_summary = pd.read_csv(f'{META_DIR}/meta_summary.csv').set_index('version')
    meta_annual = {v: pd.read_csv(f'{META_DIR}/{v}_annual.csv').set_index('year')['return_'] for v in META}
    meta_equity = {v: pd.read_csv(f'{META_DIR}/{v}_equity.csv') for v in META}
    meta_hold = {v: meta_hold_text(v) for v in META}
    # images + cell reports
    for p in POOLS:
        for m in MODES:
            d = summaries[(p,m)]; r = recs[(p,m)]; top = d.head(5)
            h = heatmap(p,m,top); b = bars(p,m,d); e,dd = equity_charts(p,m,equity[(p,m)])
            top10 = d.head(10).copy(); top10['label'] = top10.apply(short, axis=1)
            lines = [f'# grid_v1 · {p} × {"股息" if m=="div" else "非股息"}（2026-12-31 全量）\n',
                     f'> 池：{p}；首买：2015-05；网格：grid_v1，{len(d)} 组；主指标：税后 M3b；数据截止 2026-12-31。\n',
                     f'> 报告导航：[汇总](grid-v1-3x2-summary-2026-12-31.md) · [932 非股息](grid-v1-3x2-932-nodiv-2026-12-31.md) · [932 股息](grid-v1-3x2-932-div-2026-12-31.md) · [1052 非股息](grid-v1-3x2-1052-nodiv-2026-12-31.md) · [1052 股息](grid-v1-3x2-1052-div-2026-12-31.md) · [1134 非股息](grid-v1-3x2-1134-nodiv-2026-12-31.md) · [1134 股息](grid-v1-3x2-1134-div-2026-12-31.md)\n']
            lines += ['## 0. 结论\n',
                      f'- **推荐（{"ROE65" if m=="div" else "网格最高"}）：{short(r)}**，税后 M3b **{r.M3b*100:.2f}%**，M1 {r.M1*100:.2f}%，夏普 {r.sharpe:.3f}，回撤 {r.mdd*100:.1f}%。',
                      f'- 网格最高：{short(d.iloc[0])}，M3b {d.iloc[0].M3b*100:.2f}%，回撤 {d.iloc[0].mdd*100:.1f}%。']
            if m=='div' and d.iloc[0].roe_thr <= 0.60:
                lines.append('- **最高组在 ROE 下边界附近，边界最优不作默认；继续用 ROE65 作为推荐。**')
            lines += ['', '## 1. Top 10（税后，按 M3b）\n', '| # | 配置 | M3b | M1 | 夏普 | 回撤 |', '|---:|---|---:|---:|---:|---:|']
            for i, row in top10.iterrows():
                lines.append(f"| {i+1} | {row.label} | {row.M3b*100:.2f}% | {row.M1*100:.2f}% | {row.sharpe:.3f} | {row.mdd*100:.1f}% |")
            lines += ['', '## 2. 图表\n', f'![annual]({h.replace("../docs/","")})', '', f'![top15]({b.replace("../docs/","")})', '',
                      f'![equity]({e.replace("../docs/","")})', '', f'![drawdown]({dd.replace("../docs/","")})', '',
                      'Top5 年度热力图是税后全量网格结果；Top15 柱图按 M3b 排序。', '', '## 3. 2026-05-06 持仓\n', hold[(p,m)], '']
            if m == 'div':
                lines += ['## 4. 股息口径提醒\n',
                          '- 本页为税后 `declared`（预案日 + 最终实施金额），不等于 paid；paid 是保守下界。',
                          '- ROE65 是默认推荐，ROE55 的网格最高值可能由边界/单年行情驱动。', '']
            lines += ['## 5. 复现\n', '```bash', 'cd backtesting',
                      f"../.venv/bin/python run_matrix_cell_fast.py --pool {POOL_MODE[p]} --mode {m} --workers 1 --end_date 2026-12-31 --specs grids/grid_v1_{m}.csv --out ../data/processed/backtesting/grid_v1_full_20261231/{p}_{m}",
                      '```', '', '> 复现命令需用本页已冻结的数据；本次主跑税后。']
            open(f'../docs/grid-v1-3x2-{p}-{m}-2026-12-31.md','w').write('\n'.join(lines))
    # matrix + summary charts
    vals = np.array([[recs[(p,m)].M3b for p in POOLS] for m in MODES]) * 100
    fig, ax = plt.subplots(figsize=(7.4, 3.9)); im = ax.imshow(vals, cmap='RdYlGn', vmin=8, vmax=17)
    ax.set_xticks(range(3), POOLS); ax.set_yticks(range(2), ['dividend','no dividend'])
    for i in range(2):
        for j in range(3): ax.text(j,i,f'{vals[i,j]:.2f}%',ha='center',va='center',fontsize=13)
    ax.set_title('grid_v1 3x2 recommended (after tax, 2026-12-31)'); fig.colorbar(im,ax=ax,shrink=.8); fig.tight_layout()
    fig.savefig(f'{IMG}/summary_matrix.png',dpi=160); plt.close(fig)
    # 6 annual heatmap
    ann6 = []
    for p in POOLS:
        for m in MODES:
            r=recs[(p,m)]; a=pd.read_csv(f'{BASE}/{p}_{m}/annual.csv'); a=a[a.spec_id==r.spec_id].set_index('year')['return_']; a.name=f'{p} {"div" if m=="div" else "nodiv"}'; ann6.append(a)
    for v in META:
        a = meta_annual[v]; a.name = META[v]; ann6.append(a)
    ann6 = pd.DataFrame(ann6)
    fig, ax = plt.subplots(figsize=(13, 5.0)); im=ax.imshow(ann6.values*100,cmap='RdYlGn',aspect='auto',vmin=-40,vmax=60)
    ax.set_xticks(range(ann6.shape[1]),ann6.columns,rotation=45); ax.set_yticks(range(len(ann6)),ann6.index,fontsize=8)
    for i in range(len(ann6)):
        for j in range(ann6.shape[1]): ax.text(j,i,f'{ann6.values[i,j]*100:.0f}',ha='center',va='center',fontsize=7)
    ax.set_title('Recommended cells + meta: annual returns (%)'); fig.colorbar(im,ax=ax,shrink=.8); fig.tight_layout(); fig.savefig(f'{IMG}/summary_annual.png',dpi=160); plt.close(fig)
    # summary equity/drawdown
    fig, ax = plt.subplots(figsize=(10, 5))
    for p in POOLS:
        for m in MODES:
            e=equity[(p,m)]['equity_curve']; e['date']=pd.to_datetime(e['date']); ax.plot(e.date,e.strategy_equity/e.strategy_equity.iloc[0],label=f'{p} {"div" if m=="div" else "no-div"}',lw=1.1)
    for v in META:
        e=meta_equity[v]; e['date']=pd.to_datetime(e['date']); ax.plot(e.date,e.strategy_equity/e.strategy_equity.iloc[0],label=META[v],lw=1.4,ls='--')
    ax.set_yscale('log'); ax.legend(fontsize=8,ncol=3); ax.set_title('Recommended cells + meta equity'); fig.tight_layout(); fig.savefig(f'{IMG}/summary_equity.png',dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for p in POOLS:
        for m in MODES:
            e=equity[(p,m)]['equity_curve']; e['date']=pd.to_datetime(e['date']); dd=e.strategy_equity/e.strategy_equity.cummax()-1; ax.plot(e.date,dd*100,label=f'{p} {"div" if m=="div" else "no-div"}',lw=1.0)
    for v in META:
        e=meta_equity[v]; e['date']=pd.to_datetime(e['date']); dd=e.strategy_equity/e.strategy_equity.cummax()-1; ax.plot(e.date,dd*100,label=META[v],lw=1.4,ls='--')
    ax.legend(fontsize=8,ncol=3); ax.set_ylabel('drawdown (%)'); ax.set_title('Recommended cells + meta drawdown'); fig.tight_layout(); fig.savefig(f'{IMG}/summary_drawdown.png',dpi=160); plt.close(fig)
    # summary md
    lines=['# grid_v1 · 3×2 全量汇总（2026-12-31）\n',
           '> 主指标：税后 M3b；首买 2015-05；数据截止 2026-12-31；3 池 × 2 排名 × 225 组 = **675 组**；税后 declared；**价格口径：不复权成交 + 现金分红入账**；详见 [价格审计](price-audit-2026-12-31.md)。\n',
           '> 1071 已退役；当前池为 932（legacy）/ 1052（union1052）/ 1134（union）。\n',
           '## 0. 推荐矩阵（股息用 ROE65，非股息用网格最高）\n',
           '| 排名 | 932 | 1052 | 1134 |','|---|---:|---:|---:|']
    for i,m in enumerate(MODES):
        lines.append(f"| {'股息' if m=='div' else '非股息'} | " + ' | '.join(f'{recs[(p,m)].M3b*100:.2f}%' for p in POOLS) + ' |')
    lines += ['', '![matrix](img/grid-2026-12-31/summary_matrix.png)', '', '### 0.1 8 个策略指标对比（6 个推荐组 + 2 个元策略，按 M3b 排序）\n',
              '| 类型 | 池/版本 | 配置 | M3b | 夏普 | 最大回撤 |',
              '|---|---|---|---:|---:|---:|']
    all_rows = [('股息' if m=='div' else '非股息', p, short(rr), rr) for (p,m), rr in recs.items()]
    for v in META:
        mr = meta_summary.loc[v]
        all_rows.append(('元策略', v, META[v], mr))
    for kind, pool, cfg, rr in sorted(all_rows, key=lambda x: -x[3].M3b):
        lines.append(f"| {kind} | {pool} | {cfg} | {rr.M3b*100:.2f}% | {rr.sharpe:.3f} | {rr.mdd*100:.1f}% |")
    lines += ['', '> 元策略：六个推荐组年度持仓投票，票数相同用截至上一年年末累计回测收益 tie-break；投票/tie-break 只使用当年及以前数据。', '', '## 1. 网格最高 vs 推荐\n',
              '| 格子 | 网格最高 | M3b | 推荐 | M3b |','|---|---|---:|---|---:|']
    for p in POOLS:
        for m in MODES:
            b=summaries[(p,m)].iloc[0]; r=recs[(p,m)]
            lines.append(f"| {p} {'股息' if m=='div' else '非股息'} | {short(b)} | {b.M3b*100:.2f}% | {short(r)} | {r.M3b*100:.2f}% |")
    lines += ['', '### 为什么网格最高不是推荐？\n',
              '- 股息格的网格最高都在 **ROE55/ROE60 下边界**：932 PB10/ROE55 N5（15.24%）、1052 PB10/ROE55 N5（16.70%）、1134 PB10/ROE60 N5（15.89%）。',
              '- 这些最高组剔除 2021 或剔除自身最高年后，M3b 只剩 **10.12% / 11.71% / 10.93%**；推荐组（ROE65）仍有 **14.03% / 15.80% / 15.79%**。',
              '- 1134 最高组最大回撤 **-39.5%**，推荐组 **-31.8%**；932 最高组夏普 0.591，推荐组 0.485，但最高组仍是边界策略，不默认。',
              '- 推荐规则是：股息在 **ROE65 内部非边界**里选最优；非股息因为不涉及 ROE 边界，取网格最高。推荐不是“M3b 最大”，而是“边界 + 稳健性 + 回撤”的规则化折中。', '',
              '## 2. 推荐组 + 元策略年度收益 / 净值 / 回撤\n', '![annual](img/grid-2026-12-31/summary_annual.png)', '', '![equity](img/grid-2026-12-31/summary_equity.png)', '', '![drawdown](img/grid-2026-12-31/summary_drawdown.png)', '', '## 3. 2026-05-06 持仓（推荐组 + 元策略）\n', '| 格子 | 持仓 |','|---|---|']
    for p in POOLS:
        for m in MODES: lines.append(f"| {p} × {'股息' if m=='div' else '非股息'} | {hold[(p,m)]} |")
    for v in META: lines.append(f"| {v} | {meta_hold[v]} |")
    lines += ['', '![holdings](img/grid-2026-12-31/summary_holdings_heatmap.png)', '', '> 持仓热力图：行是 8 个策略（6 个推荐组 + 2 个元策略），列是当前实际出现过的股票；点亮=持有，数字=2026-05-06 调仓权重。', '', '### 3.1 各策略历史持仓涨跌热力图（5月→次年5月）\n\n全部 8 个策略的历史持仓热力图已生成：横轴是持仓年度，纵轴先按行业分组、行业内部按该策略持有期年化收益从高到低排序；颜色是持有期含现金分红总回报（不复权价、未扣税；2026* 为未满12月的部分区间）。\n\n| 策略 | 曾进入持仓股票数 | 热力图 |\n|---|---:|---|\n| 932 股息 | 41 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| 932 非股息 | 36 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| 1052 股息 | 35 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| 1052 非股息 | 34 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| 1134 股息 | 35 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| 1134 非股息 | 34 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| vote6 元策略 | 39 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n| vote3_div 元策略 | 34 | [查看](strategy-holdings-heatmaps-2026-12-31.md) |\n\n> 图集入口：[8 个策略历史持仓涨跌热力图](strategy-holdings-heatmaps-2026-12-31.md)。1134 股息单策略的年度持仓文字表见 [1134 股息持仓热力图](1134-div-holdings-heatmap-2026-12-31.md)。  股票出现次数汇总表：[股票在各策略中的出现次数](stock-strategy-appearances-2026-12-31.md)。', '', '## 4. 股息稳健性（仅股息；税后年度收益）\n',
              '| 池 | 推荐 | 推荐 ex-2021 | 推荐 剔除自身最高年 | ex-2021 最优 | 剔除最高年最优 |','|---|---|---:|---:|---|---|']
    robust_rows=[]
    for p in POOLS:
        d=summaries[(p,'div')]; a=pd.read_csv(f'{BASE}/{p}_div/annual.csv')
        m,ex,drop=robust(d,a,'div'); r=recs[(p,'div')]
        rex=m[m.spec_id==r.spec_id].iloc[0]; rdrop=rex
        lines.append(f"| {p} | {short(r)} | {rex.ex2021*100:.2f}% | {rdrop.dropbest*100:.2f}% | {short(ex)} | {short(drop)} |")
    lines += ['', '> 稳健性是从 2016-2026 年度收益做几何年化后处理，不增加回测组数；2021 剔除和自身最高年剔除均已标注。', '', '## 5. 子报告\n', '| 报告 | 内容 |','|---|---|']
    for p in POOLS:
        for m in MODES:
            lines.append(f"| [{p} × {'股息' if m=='div' else '非股息'}](grid-v1-3x2-{p}-{m}-2026-12-31.md) | {p} 池，{'138' if m=='div' else '87'} 组 |")
    lines += ['', '## 6. 数据与口径\n',
              '- 价格：2026-12-31；财务：截至 2026Q3（12/31 时点最新可用；FY2026 年报 2027-04-30 才披露）。',
              '- 年度筛选：最后一次为 2026-04-30 截面（当时最新报告为 2026Q1）；实际 2027 调仓为 2027-04-30。',
              '- 红利税：默认 ON，只对卖出批次按持有期征；declared 口径；paid 未在本轮全量重跑。',
              '- 成本：佣金 0.03%（最低 5 元）、印花税 0.1%（卖出）、滑点 0.1%、100 股整手。',
              '- 运行：675 组；675/675 完成，0 失败（QA：无缺失 summary，annual 2015-2026 完整）。',
              '- 数据 caveat：601198 东兴证券、601059 信达证券价格止于 2026-09-14（在 1134 池内）；回测按最后可得价处理，需进一步核对停牌/合并；当前 6 个推荐组持仓不含这两只。']

    open('../docs/grid-v1-3x2-summary-2026-12-31.md','w').write('\n'.join(lines))
    open('../docs/grid-v1-3x2-summary-2026-12-31.md','w').write('\n'.join(lines))
    print('reports written')

if __name__=='__main__':
    main()
