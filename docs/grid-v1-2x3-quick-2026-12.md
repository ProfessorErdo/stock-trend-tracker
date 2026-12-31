# grid_v1 · 2×3 快速矩阵（2026-12，价格修正前历史）

> **历史报告**：此页基于 HFQ 成交口径（价格修正前）；当前全量请用 [2026-12-31 全量汇总](grid-v1-3x2-summary-2026-12-31.md)。

> 维度：**2 种排名（股息 / 非股息）× 3 个池（932 / 1052 / 1134）**。
>
> 1134 是当前 union；1052 是历史基线；932 是固定旧池。**1071 已从主矩阵删除**（只作为历史对照保留在下面）。

> 四个版本都已统一拉到 **2026-12-18** 数据；所有数字均为**税后 M3b**。这是 10 组 mini-grid 快速版，不是 1134 的 225 组全量网格。
>
> 下一次全量：**2026-12-31 收盘后**，3 池 × 225 = 675 组；见 [全量回测计划](grid-v1-3x2-full-plan-2026-12.md)。

## 0. 2×3 矩阵（2026-12-18，税后）

| 排名 | 932 | 1052 | 1134 |
|---|---:|---:|---:|
| **股息** | 15.29% | **15.73%** | 15.72% |
| **非股息** | 10.87% | 11.34% | **11.97%** |

![matrix](img/matrix-2026-11/summary_2x3_quick.png)

> 1134 股息推荐仍是 **PB10/ROE65/N5**：15.72%；ROE60 版 16.59% 但回撤 -40.6%，不默认。

## 1. 四个版本最新对照（含已删除的 1071）

| 版本 | 非股息 | 股息 ROE65 |
|---|---:|---:|
| 932 | 10.87% | 15.29% |
| 1052 | 11.34% | 15.73% |
| 1071（已删除） | 11.39% | 15.35% |
| **1134** | **11.97%** | **15.72%** |

- 1134 对比 1071：非股息 **+0.58pp**，股息 **+0.37pp**，没有下降；
- 1134 对比 1052：非股息 **+0.63pp**，股息 **-0.01pp**，股息基本持平；
- 1071 对比 1052：非股息 +0.05pp、股息 -0.38pp，确实只是中间版本，删除合理。

## 2. 1134 最新 Top 5（2026-12-18）

### 非股息

| # | 配置 | M3b（税后） | M1 | 夏普 | 回撤 |
|---:|---|---:|---:|---:|---:|
| 1 | pb PB10/ROE70 pe 1% N5 | **11.97%** | 11.62% | 0.443 | -32.6% |
| 2 | pb PB15/ROE70 pe 1% N5 | 10.96% | 10.64% | 0.385 | -37.0% |
| 3 | pb PB15/ROE65 pe 1% N5 | 9.52% | 9.24% | 0.326 | -36.5% |
| 4 | pb PB25/ROE70 pe 1% N5 | 8.96% | 8.70% | 0.303 | -37.1% |
| 5 | pe PE25/ROE75 pb 1% N5 | 8.12% | 7.88% | 0.268 | -33.2% |

### 股息

| # | 配置 | M3b（税后） | M1 | 夏普 | 回撤 |
|---:|---|---:|---:|---:|---:|
| 1 | pb PB10/ROE60 div 1% N5 | **16.59%** | 16.10% | 0.619 | -40.6% |
| 2 | pb PB10/ROE60 div 1% N6 | 16.14% | 15.66% | 0.631 | -35.9% |
| 3 | pb PB10/ROE65 div 1% N5 | **15.72%** | 15.25% | 0.614 | -32.8% |
| 4 | pb PB10/ROE55 div 1% N6 | 14.89% | 14.45% | 0.579 | -34.2% |
| 5 | pb PB10/ROE55 div 1% N5 | 14.05% | 13.63% | 0.548 | -32.8% |

## 3. 2026-05-06 股息持仓

| 版本 | 持仓 |
|---|---|
| 1052 | 江苏银行 22.5%、南京银行 19.4%、齐鲁银行 18.3%、招商银行 19.8%、成都银行 20.0% |
| 932 | 成都银行 16.7%、江苏银行 17.3%、南京银行 16.6%、杭州银行 16.4%、齐鲁银行 16.7%、招商银行 16.3% |
| 1071（历史） | 江苏银行 22.5%、杭州银行 20.3%、招商银行 19.8%、常熟银行 20.0%、成都银行 17.4% |
| **1134** | 江苏银行 22.5%、杭州银行 20.4%、招商银行 19.6%、常熟银行 20.0%、成都银行 17.5% |

- 1134 和 1071 持仓几乎相同；相较 1052，都是把 **南京、齐鲁** 换成 **杭州、常熟**。

### 按 2026-12-18 最新价漂移后的权重

| 版本 | 最新权重（仅持仓市值归一化，未计现金） |
|---|---|
| 932 | 成都 17.0%、江苏 18.4%、南京 17.1%、杭州 15.4%、齐鲁 15.8%、招商 16.3% |
| 1052 | 江苏 23.5%、南京 19.8%、齐鲁 17.1%、招商 19.5%、成都 20.1% |
| 1134 | 江苏 24.4%、杭州 19.7%、招商 20.1%、常熟 17.5%、成都 18.3% |

## 4. 复现

```bash
cd backtesting
# 932 最新
../.venv/bin/python run_matrix_cell_fast.py --pool legacy --mode nodiv --workers 1 --end_date 2026-12-18 \
  --specs ../data/processed/backtesting/grid_v1_1071_quick_20261213/1071_nodiv_top10.csv \
  --out ../data/processed/backtesting/grid_v1_4versions_20261220/932_nodiv
../.venv/bin/python run_matrix_cell_fast.py --pool legacy --mode div --workers 1 --end_date 2026-12-18 \
  --specs ../data/processed/backtesting/grid_v1_1071_quick_20261213/1071_div_top10.csv \
  --out ../data/processed/backtesting/grid_v1_4versions_20261220/932_div
# 1052 / 1071 历史池 / 1134 当前
../.venv/bin/python run_matrix_cell_fast.py --pool union1052 --mode nodiv --workers 1 --end_date 2026-12-18 \
  --specs ../data/processed/backtesting/grid_v1_1071_quick_20261213/1071_nodiv_top10.csv \
  --out ../data/processed/backtesting/grid_v1_4versions_20261220/1052_nodiv
../.venv/bin/python run_matrix_cell_fast.py --pool union1071 --mode nodiv --workers 1 --end_date 2026-12-18 \
  --specs ../data/processed/backtesting/grid_v1_1071_quick_20261213/1071_nodiv_top10.csv \
  --out ../data/processed/backtesting/grid_v1_4versions_20261220/1071_nodiv
../.venv/bin/python run_matrix_cell_fast.py --pool union --mode div --workers 1 --end_date 2026-12-18 \
  --specs ../data/processed/backtesting/grid_v1_1071_quick_20261213/1071_div_top10.csv \
  --out ../data/processed/backtesting/grid_v1_4versions_20261220/1134_div
```

> `--pool union` = 1134；`union1052` / `union1071` 是历史池复原（去掉 20261218 清单；1052 再去掉 GX100 池）。
