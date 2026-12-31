# AGENTS.md

This file provides guidance to coding agents (DeepSeek Harness, Codex, and other coding agents) when working in this repository.

## Project Overview

A Python-based stock analysis tool for A-share market investing. Two main components:
1. **`src/`** — Data ingestion, valuation calculation, and daily reporting pipeline
2. **`backtesting/`** — Backtesting engine for low-valuation + high-ROE stock selection strategy (active development on `dev/backtest` branch)

## Current State & Docs (2026-11)

- Stock pool: current union is **1134** (`gx100_list_20261130.csv` + the 2026-12-18 lists;
  the 8-pool current-snapshot union is 984). Historical reports use 1052; `--pool legacy`
  (932) is fixed. `--pool union` now means 1134.
- Index-list weights: after a CSI rebalance the closeweight (weights) file lags the cons
  (membership) file. New constituents get a blank `weight` until CSI publishes the next
  weight file (usually month-end). When it is out, run
  `.venv/bin/python scripts/update_stock_lists.py --backfill-weights` — it fills only the
  blank `weight` column of the latest per-pool file (no new files, no membership change).
  **Pending as of 2026-12-20** in the 20261218 files: hongli 20 / honglidibo 10 / gx100 28 /
  zzfc 36 blank weights (the update run prints this reminder automatically).
- 1134 quick 2x3 (2026-12-18, after tax; **pre-price-fix HFQ historical**): nodiv 11.97%, div ROE65 15.72%; 1052 11.34%/15.73%,
  932 10.87%/15.29%. 10-spec mini-grid, not full 225.
- **1071 retired** from the active matrix: 1071 vs 1052 is small and 1134 has the same 2026
  dividend holdings with better returns. Final matrix: 932/1052/1134 (2x3).
- 2026-12-31 full sweep COMPLETED: 3 pools x 225 = 675 specs, tax on, end 2026-12-31; 675/675, 0 errors.
  **Price-accounting fix applied 2026-12-31**: raw `close_na` trading, cash dividends at ex-date, actual shares/tax;
  current rec matrix: div 932 12.91% / 1052 14.54% / 1134 14.54%; nodiv 8.14% / 9.87% / 10.58%.
  Pre-fix HFQ results are in `data/processed/backtesting/grid_v1_full_20261231_hfq_pre_fix/` and git history;
  audit docs `docs/price-audit-2026-12-31.md` and `docs/backtest-method-audit-2026-12-31.md`.
  New reports: docs/grid-v1-3x2-summary-2026-12-31.md + 6 cells, HTML docs/html/grid-v1-3x2-2026-12.html.
  Plan/manifest still:
  manifest `backtesting/grids/full_20261231/manifest_675.csv`, runner
  `backtesting/run_full_grid_20261231.sh`, plan `docs/grid-v1-3x2-full-plan-2026-12.md`.
  FY2026 annual reports are not available until 2027-04-30, so the real rebalance rerun is then.
  Note: 2026-04-30 selection uses 2026Q1 (latest report_date); FY2025 annual is also available that day.
- Decision recorded 2026-12-31: do NOT make meta3 the 2027 primary; primary remains 1134 dividend, 1052 dividend as historical reference; meta3 is a shadow candidate. Re-run 2027-04-30 with FY2026 data before changing. See docs/meta-variants-2026-12-31.md §6.
- Backtest data: prices/financials through **2026-12-31** in `data/input/backtesting/`.
- Last annual rebalance: 2026-04-30 cutoff → 2026-05-06.
- **Next annual rebalance: 2027-04-30 cutoff → first trading day of May 2027.**
- Read first: [`docs/index-update-and-full-backtest-playbook.md`](docs/index-update-and-full-backtest-playbook.md)
  (annual/quarterly workflow), then the **M3b-primary report**
  [`docs/m3b-backtest-2026-11.md`](docs/m3b-backtest-2026-11.md), and the
  2×2 five-report summary [`docs/grid-v1-summary-2026-11.md`](docs/grid-v1-summary-2026-11.md)
  (older transition: `docs/matrix-summary-2026-11.md`). M1/M2/M3 are auxiliary metrics.
- M3b = annualized return since the first 2015-05-04 entry (2014 annual report available).
- Recommended 1052 strategy (2026-11): PB10/ROE65 + dividend-yield ranking (after tax M3b 15.45%,
  pre-tax 15.53%, paid after tax 12.12%).
  Recent 2023-2026 OOS favors the no-dividend version, so keep monitoring.
- Report history: M1-primary (early 2026-11) -> M3b-primary (mid) -> 2x2 five-report
  standard grid (late 2026-11). Future 3x2/4x2 may add pools; weak pools can be retired
  the same way M1/M2/M3 stopped being primary.
- Report system: M3b is the only primary metric; grid_v1 is 138/87 per pool (225/pool).
  Current full sweep = 3x2: 675 runs; 6 cell reports + summary at run date; old 2x2 reports are historical.
  Full sweep 2026-12-31: 675/675, report `docs/grid-v1-3x2-summary-2026-12-31.md`; HTML `docs/html/grid-v1-3x2-2026-12.html`.
  Meta vote: `docs/meta-vote-2026-12-31.md` (vote6 10.65%, vote3_div 14.71% after raw fix).
- grid_v1 finding: dividend max is at ROE55 boundary (after tax 1052 17.85%, 932 16.56%), so the
  default stays at ROE65 (after tax 1052 15.45%, 932 15.01%); ROE55 is a boundary case, not a plateau.
- Ex-2021 check: ROE55's edge is 2021-driven (both +123.6% in 2021; ex-2021 only 12.14%/10.89%).
  Ex-2021 best (pre-tax grid): 1052 `pe+pb` PB35/ROE75 (16.65%); 932 PB10/ROE60 (15.34%).
- All ex-2021 / drop-own-best robustness checks are **dividend-only** (`ranking=div`); do not
  apply them to the non-dividend cells.
- Drop-own-best check (pre-tax grid): each strategy drops its own best 2016-2025 year. Best: 1052 PB10/ROE65
  (13.56%; own best 2017), 932 PB10/ROE60 (15.03%; own best 2017). The two robustness tests disagree
  for 1052 because PB35/ROE75's best year is 2025, not 2021; ROE65 is the only one strong in both.
  Always report full-period, ex-2021, and drop-own-best together.
- Dividend audit: `declared` uses the proposal date (realistic) but the **final implemented amount**;
  it is a valid approximation if proposal≈final, otherwise it overstates. Paid is a conservative
  lower bound, not the true proposal strategy. Paid after tax: 1052 div M3b 12.12%, 2020+ 13.73%;
  932 div M3b 9.34%, 2020+ 12.27%. True value is likely between paid and declared; need initial
  proposal amounts to settle.
- 1134 quick (2026-12-18, pre-price-fix HFQ historical): nodiv PB10/ROE70 11.97%; div ROE65 15.72%, ROE60 16.59% (MDD -40.6%);
  1071 is deleted from the active matrix.
- 932 (grid_v1): full-period max PB15/ROE65 + N6, after-tax M3b 15.01%, MDD -34.2%;
  robustness-first PB10/ROE60/N5, after-tax 14.76% (pre-tax 14.79%); ex-2021 15.34% and
  drop-own-best 15.03% are pre-tax grid metrics.
- Dividend tax module (2026-11): `backtesting/dividend_tax.py` + `portfolio.py` lots/FIFO.
  Only sold shares are taxed: <=1 month 20%, <=1 year 10%, >1 year 0%. Retained/added shares
  do not trigger tax. **Tax is ON by default**; use `--no_dividend_tax` to reproduce old results.
  Tax drag is small (1052 declared 15.53->15.45, 2020+ 18.62->18.50) because exits are the
  only taxable events.
- Full-sweep scripts: `backtesting/universe_compare.py`, `build_universe_report.py`,
  `build_pool_report.py`, `analyze_holdings_diff.py`, `test_within_basket.py`,
  `enrich_summary_metrics.py`, `compare_three_metrics.py`,
  `build_consolidated_metrics.py`, `build_consolidated_report.py`,
  `build_m3b_dataset.py`, `build_m3b_report.py`, `fetch_dividend_data.py`.

## Report Content Requirements (2026-11)

Every five-report run must follow the checklist in playbook §2.0.2. At minimum:

- 4 cell reports + 1 summary; M3b is the only primary metric.
- Each cell: top10, top5 annual heatmap, top15, **equity + drawdown**, 2026 holdings
  (grid-best and recommended), cell-specific caveats.
- Dividend cells: **dividend-yield history, 2026 holdings yields, yield bar**; default
  recommendation is ROE65; ROE55 is the grid_v1 boundary (do not default to it).
  ROE60 is an interior robust choice (not a boundary) and is the 932 robustness candidate.
  The ROE60 pilot's 2021 +118% was 中绿电 +365%.
- Summary: recommended 2x2 table, matrix, annual heatmap, **holdings comparison**,
  **equity/drawdown comparison**, dividend-yield history, links to 4 cell reports.
- Summary structure: §4 is a **link table** to the four cell reports; §5 is robustness
  (5.1 ex-2021, 5.2 drop-own-best). Each cell report starts with a nav block linking
  summary + all four cells.
- `build_matrix_reports.py` produces only the base tables/charts; the extra sections
  are mandatory and must be added/checked before delivery.
- Report bundle: `scripts/build_report_bundle.py` builds a self-contained, mobile-friendly
  HTML (`docs/html/grid-v1-reports-2026-11.html`) with all five reports, TOC/navigation,
  embedded images, and print CSS. No PDF artifact by default; use browser print if needed.

## Documentation Map Maintenance

- **Any new, renamed, or removed backtest document must be reflected in the doc map.**
  Update both in the same change:
  - `docs/index-update-and-full-backtest-playbook.md` §0.1 文档地图
  - the documentation table in `README.md`
- Keep the M3b report (`docs/m3b-backtest-2026-11.md`) as the primary entry; M1/M2/M3
  reports are supporting detail.
- Before finishing a doc change, check that all relative markdown links resolve.

## Environment Setup

Uses [uv](https://docs.astral.sh/uv/) for package management:
```bash
uv sync
```

Python 3.12+ required. Dependencies managed in `pyproject.toml`. PyPI mirror: `mirrors.aliyun.com`.

All backtesting scripts run from a `.venv` virtual environment via `backtesting/run.sh`.

## Directory Structure

```
stock-trend-tracker/
├── src/                          # Data pipeline (production)
│   ├── query_data_new.py         # Incremental price/financial data fetch from AkShare
│   ├── calculation_and_visualization_new.py  # Valuation calc + distribution plots
│   ├── query_stock_valuation.py  # Single stock valuation query
│   ├── query_top_stocks.py       # Top N stocks by PE/PB/PR/ROE
│   ├── send_emails_new.py        # Daily email report with inline charts
│   └── run_new.sh                # Pipeline runner
├── backtesting/                  # Backtesting engine (active dev)
│   ├── config.py                 # Centralized config: thresholds, costs, limits
│   ├── data_loader.py            # Data fetching (AkShare API + CSV caching)
│   ├── trading_calendar.py       # Trading calendar, cutoff/rebalance date generation
│   ├── stock_selector.py         # 4-step stock selection + ranking
│   ├── portfolio.py              # Portfolio state, position sizing, trade execution
│   ├── backtest_engine.py        # Core orchestrator: selection → trade → equity curve
│   ├── performance.py            # Metrics: Sharpe, drawdown, win rate, turnover
│   ├── visualizer.py             # Equity curve plot + annual returns heatmap
│   ├── run_backtest.py           # Main CLI entry point
│   ├── run.sh                    # Interactive menu for all backtest variants
│   ├── next_rebalance.py         # Calculate next rebalance allocation plan
│   ├── compare_*.py              # Cross-strategy comparison scripts
│   ├── universe_compare.py       # Full parameter sweep (filters × rankings × trim × N × thresholds × frequency)
│   ├── build_universe_report.py  # Build the union-pool report + charts
│   ├── build_pool_report.py      # Build a single-pool report and compare it with another pool
│   ├── analyze_selection.py      # Per-step stock count analysis
│   ├── analyze_rebalance_cycles.py  # Rebalance cycle + DCA simulation
│   └── test_thresholds.py        # Parameter sweep for PE/PB/PR/ROE thresholds
├── data/
│   ├── input/                    # Raw data (CSV stock lists, price, financial)
│   │   ├── backtesting/          # Backtesting-specific input data
│   │   │   ├── price/            # Per-stock price CSVs
│   │   │   └── financial/        # Per-stock financial CSVs
│   │   └── *.csv                 # Index constituent lists (HS300, ZZ500, etc.)
│   └── processed/                # Backtest output
│       └── backtesting/          # Holdings, trades, performance metrics, charts
└── notebooks/                    # Jupyter analysis notebooks
```

## Common Commands

### Backtesting (primary workflow)

```bash
cd backtesting
./run.sh                        # Interactive menu (9 options)
```

Non-interactive mode (pass any arguments to skip the menu):
```bash
./run.sh --frequency annual --ranking pb --full
./run.sh --frequency weekly --max_positions 5 --pe_threshold 0.3
./run.sh --results_only           # Recompute performance from saved intermediate
./run.sh --incremental            # Only run new dates since last backtest
./run.sh --update_price --update_only      # Incremental price update only
./run.sh --update_all --full --update_only # Full re-download only
```

Direct script execution (bypass run.sh):
```bash
cd backtesting
../.venv/bin/python run_backtest.py --frequency annual --ranking pb
../.venv/bin/python next_rebalance.py
../.venv/bin/python compare_frequency_ranking.py
../.venv/bin/python analyze_rebalance_cycles.py
```

### Data Pipeline (src/)

```bash
cd src
./run_new.sh                      # Complete pipeline

# Individual steps
python query_data_new.py --data_type price --stock_type hs300
python calculation_and_visualization_new.py --step all --threshold 0.26
python query_stock_valuation.py --stock_code 600519
python query_top_stocks.py --indicator roe_ttm --top_n 20
```

## 数据抓取：同一份数据，akshare 有多家源，卡住就换源

akshare 里价格、财务这些常用数据几乎都有多家供应商的接口（文档：
<https://akshare.akfamily.xyz/data/stock/stock.html>）。**任何一个接口卡住或报错，
不要一直重试同一条链路**——先超时，再换一家，这才是这类脚本的正确写法。

常用等价接口（按优先顺序）：

| 数据 | 首选 | 备选 1 | 备选 2 |
|---|---|---|---|
| A 股日线（含后复权） | `stock_zh_a_daily`（新浪，`adjust="hfq"` / `""`） | `stock_zh_a_hist`（东财，`adjust="hfq"`，中文列名） | `stock_zh_a_hist_tx`（腾讯，`adjust="hfq"`） |
| 财务摘要 | `stock_financial_abstract_ths`（同花顺，`indicator="按单季度"`） | `stock_financial_abstract`（新浪） | `stock_financial_analysis_indicator`（新浪）/ `..._em`（东财） |
| 指数成分 | `index_stock_cons_csindex`（中证） | `index_detail_cni`（国证） | 交易所/官网静态文件 |

落地规则：

1. **必须带超时**。akshare 内部多数 `requests` 调用没有 timeout，会无限挂起。
   用守护线程 + `queue` 包一层（现成实现见 `scripts/update_stock_lists.py` 的
   `_call_with_timeout()` / `_retry()`），或给支持 `timeout` 参数的接口显式传入。
2. **超时就换源，不换就等于没超时**。同一家最多重试 1 次（抖动），之后立刻切下一家；
   换源要写日志（用了哪家、为什么切）。
3. **换源后必须校验**：行数、日期区间是否覆盖预期、最新交易日是否为最近交易日、
   关键列非空。校验不过就继续换下一家。
4. **后复权基准各家不同**：同一只股票的整段价格序列必须来自同一家源，不能把新浪的
   前一天和东财的后一天拼在一起。切换源后要重下该股票的完整历史，而不是只补增量。
5. **不复权价**（`close_na`）用于估值、**后复权价**（`close`）用于收益，两者都要拿到
   且日期对齐；缺一边就不要入库。
6. 抓取结果尽量记下数据来源（日志或 metadata），事后能解释"这段数据是谁给的"。

## Backtesting Architecture

### Strategy Logic

The backtest implements a **low-valuation + high-ROE** stock selection strategy:

1. **Stock pool**: ~1052 stocks — union of the current and historical members of 7 indices (HS300, ZZ500, Hongli, HongliDibo, GZ100, GZFC, ZZFC); every file matching `EXISTING_STOCK_POOL_FILES` is merged to avoid survivorship bias
2. **4-step filter** (each cutoff date):
   - Step 1: Basic filter — exclude suspended stocks, missing financial data, negative valuations
   - Step 2: Valuation filter — PE/PB/PR all below 25th percentile (AND logic)
   - Step 3: ROE filter — ROE above 75th percentile (computed on ALL candidates, not Step 2 survivors)
   - Step 4: New stock filter — exclude stocks with <120 trading days since listing
3. **Ranking**: When filtered stocks > max_positions (default 5), rank by PB-lowest and take top N
4. **Position sizing**: Equal weight, full investment when N >= 5; 20% cap per stock when N < 5
5. **Rebalance**: Annual (after annual report, April cutoff), with alternatives: weekly/monthly/quarterly/annual+Q3

### Execution Flow

```
run_backtest.py
  → load_stock_pool()              # 7 pools × all list files → ~1052 codes
  → build_trading_calendar()       # From price data, filtered by date range
  → get_*_cutoff_dates()           # (cutoff, rebalance) pairs per frequency
  → pre-load all price data
  → compute_benchmark_equity_curve()  # Equal-weight pool, weekly rebalance
  → For each cutoff:
      select_stocks()              # 4-step filter → rank_and_limit()
  → For each rebalance:
      check_limit_up_down()        # Skip if sealed at limit
      calculate_target_positions() # Sell all non-targets, buy targets
      execute sells first, then buys with costs
  → Build daily equity curve from portfolio states
  → calculate_performance()        # 19 metrics
  → generate_visualizations()      # Equity curve + annual heatmap
```

### Trading Costs

| Cost | Rate | Notes |
|------|------|-------|
| Commission | 0.03% | Min 5 RMB per trade |
| Stamp tax | 0.1% | Sell-side only |
| Slippage | 0.1% | Buy +0.1%, Sell -0.1% |
| Lot size | 100 shares | Floor-rounded |

### Key Config Defaults (`backtesting/config.py`)

| Parameter | Default |
|-----------|---------|
| PE_THRESHOLD | 0.25 |
| PB_THRESHOLD | 0.25 |
| PR_THRESHOLD | 0.25 |
| ROE_THRESHOLD | 0.75 |
| MAX_POSITIONS | 5 |
| WINSORIZE_ENABLED | True (compatibility flag for threshold-tail trimming) |
| THRESHOLD_TRIM_RATIO | 0.01 (PE/PB/PR trim low tail; ROE trims high tail) |
| REBALANCE_FREQUENCY | "weekly" |
| INITIAL_CAPITAL | 1,000,000 RMB |
| COMMISSION_RATE | 0.0003 |
| STAMP_TAX_RATE | 0.001 |
| SLIPPAGE_RATE | 0.001 |

### Data Model

- **Price data**: Per-stock CSVs with `trade_date`, `open`, `high`, `low`, `close` (HFQ/post-adjusted) + `close_na` (non-adjusted)
- **Financial data**: Per-stock CSVs with `report_date`, `ann_available_date`, `eps_ttm`, `bps_ttm`, `roe_ttm`
- **Valuation uses non-adjusted close** (`close_na`); **trading/portfolio valuation now uses `close_na` + cash dividends**; benchmark intentionally uses HFQ total-return close.
- **Financial data respects disclosure delay**: annual reports available end of April, semi-annual end of August, Q3 end of October

### Important Design Decisions

- `stock_selector.py` line 250: ROE threshold uses `config.ROE_THRESHOLD` (0.75), computed on the full candidate pool, not just Step 2 survivors
- `backtest_engine.py`: Fill prices use `close_na` and include slippage — buy = close_na × (1 + 0.001), sell = close_na × (1 - 0.001); cash dividends at ex-date are credited to cash.
- Benchmark is equal-weight ALL pool stocks with weekly rebalancing
- Before first rebalance, strategy equity = INITIAL_CAPITAL (100% cash)
- Suspended stocks use most recent available price for valuation
- Incremental mode uses `intermediate.pkl` to skip already-processed cutoff dates

## Branches

- `main` — Stable version
- `dev/backtest` — Active development branch (current)
