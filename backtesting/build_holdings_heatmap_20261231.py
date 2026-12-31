#!/usr/bin/env python3
import re
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif']=['Arial Unicode MS','Heiti TC','STHeiti','DejaVu Sans']

base=Path(__file__).resolve().parent
summary=base.parent/'docs/grid-v1-3x2-summary-2026-12-31.md'
img=base.parent/'docs/img/grid-2026-12-31/summary_holdings_heatmap.png'
text=summary.read_text()
# parse the holdings table in section 3
rows=[]
for line in text.splitlines():
    if line.startswith('| ') and '持仓' not in line and '---' not in line:
        parts=[x.strip() for x in line.strip('|').split('|')]
        if len(parts)!=2: continue
        label=parts[0]; body=parts[1]
        if not re.match(r'^(932|1052|1134) × (股息|非股息)$',label) and label not in ('vote6','vote3_div'): continue
        items=[]
        for name,w in re.findall(r'([^,，]+?)\s+([0-9.]+)%',body):
            items.append((name.strip(),float(w)))
        if items: rows.append((label,items))
# de-dupe labels preserving order
seen=set(); rows=[(l,it) for l,it in rows if not (l in seen or seen.add(l))]
assert len(rows)==8, rows
# fixed readable order
order=['成都银行','江苏银行','南京银行','杭州银行','齐鲁银行','招商银行','常熟银行','中国人保','中国太保']
held={n for _,it in rows for n,_ in it}
order=[s for s in order if s in held]
stocks=order+[s for s in sorted(held) if s not in order]
mat=np.zeros((len(rows),len(stocks)))
for i,(label,items) in enumerate(rows):
    for name,w in items:
        j=stocks.index(name); mat[i,j]=1
fig,ax=plt.subplots(figsize=(13,4.5))
cmap=matplotlib.colors.ListedColormap(['#f1f5f9','#86efac'])
ax.imshow(mat,cmap=cmap,aspect='auto',vmin=0,vmax=1)
ax.set_xticks(range(len(stocks)),stocks,rotation=35,ha='right')
ax.set_yticks(range(len(rows)),[x[0] for x in rows])
for i,(label,items) in enumerate(rows):
    for j,name in enumerate(stocks):
        if mat[i,j]:
            w=dict(items)[name]; ax.text(j,i,f'{w:.1f}%',ha='center',va='center',fontsize=8,color='#14532d')
        else:
            ax.text(j,i,'·',ha='center',va='center',fontsize=9,color='#cbd5e1')
ax.set_title('推荐组合持仓对比：2026-05-06 调仓时权重（点亮=持有）')
ax.set_xlabel('股票'); ax.set_ylabel('策略')
for s in ax.spines.values(): s.set_visible(False)
fig.tight_layout(); fig.savefig(img,dpi=160); plt.close(fig)
print('saved',img)
