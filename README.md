# Stock Trend Tracker

A Python-based stock analysis tool that queries financial and price data, calculates valuation metrics, and identifies undervalued stocks based on PE, PB, PR, and ROE indicators.

## Features

- **Incremental Data Query**: Only fetches new data since last update, significantly reducing query time
- **Multi-Source Support**: Query data for different stock lists (HS300, ZZ500, Hongli, Honglidibo, Portfolio)
- **Valuation Analysis**: Calculate PE-TTM, PB-TTM, PR-TTM, and ROE-TTM metrics
- **Stock Screening**: Filter stocks based on quantile thresholds
- **Visualization**: Generate distribution plots for selected stocks
- **Email Reports**: Send analysis results with inline charts via email
- **Individual Stock Query**: Query and visualize valuation data for a specific stock
- **Top Stocks Ranking**: Find top N stocks based on valuation indicators

**2026-12-31 全量回测已完成**：3 池 × 225 组 = **675/675，0 失败**；**价格口径已修正为不复权成交 + 现金分红入账**；推荐矩阵（税后）：股息 12.91% / 14.54% / 14.54%，非股息 8.14% / 9.87% / 10.58%（932/1052/1134）。[全量 2×3 汇总](docs/grid-v1-3x2-summary-2026-12-31.md) · [HTML](docs/html/grid-v1-3x2-2026-12.html) · [价格审计](docs/price-audit-2026-12-31.md) · [计划](docs/grid-v1-3x2-full-plan-2026-12.md)。注意：2026-04-30 年度筛选的最新财报是 2026Q1，不是 FY2025 年报。

**1134 快速（2026-12-18，税后；价格修正前 HFQ 历史）**：非股息 11.97%、股息 ROE65 15.72%；1052 为 11.34%/15.73%，932 为 10.87%/15.29%。**1071 已删除**（与 1134 持仓相同、收益更低）；主矩阵固定为 932/1052/1134（2×3）。详见 [2×3 快速矩阵](docs/grid-v1-2x3-quick-2026-12.md)。

**当前推荐（2026-11，grid_v1，税后）**：1052 **PB10/ROE65 + 股息率**（税后 15.45%，税前 15.53%，paid 税后 12.12%）；932 全期最高 **PB15/ROE65 + N6**（税后 15.01%，税前 15.07%，paid 税后 9.34%），稳健优先 **PB10/ROE60**（税后 14.76%，ex-2021 15.34%、剔自身最高年 15.03% 为税前口径）。2023-2026 无股息版反超，需监控。**默认已开启红利税**；详见 [股息口径审计](docs/dividend-audit-2026-11.md)。

## 报告体系演变

- **2026-11 初**：M1 为主，1052/932 各一份全量报告；M1/M2/M3 并列展示。
- **2026-11 中**：确认 M3b 最贴近真实建仓，改为 M3b 主口径，M1/M2/M3 只做辅助。
- **2026-11 末**：固定为 **grid_v1 2×2 标准网格 + 五份报告**（1052/932 × 股息/非股息）；股息 138 distinct/池、非股息 87 distinct/池、两池 450 distinct；股息率版成为 1052 默认候选。
- **稳健性**：股息格必须同时看全期 M3b、剔除 2021、剔除自身最高年；后两项**只针对股息模式**，非股息格不适用。
- **股息口径**：`declared` 是“预案日 + 最终金额”；决策同时看 `paid`。**红利税默认开启**（按卖出批次/持股期结算，保留/加仓不触发；旧结果用 `--no_dividend_tax` 复现）。
- **以后**：M3b 是唯一主指标；M1/M2/M3 不要求计算。股票清单变成 3×2/4×2 时加池子；长期明显更差的池子（如 932）可以移除，类似不再把 M1/M2/M3 当主指标。
- **报告验收清单**：见 playbook §2.0.2（每份子报告必须有净值/回撤、股息格子必须有股息率数据，总报告必须有四格持仓对比）。

## Documentation Map（文档索引）

Start here if you are new to this repository, or if you are starting a new agent session:

| Document | What it covers |
|---|---|
| [docs/index-update-and-full-backtest-playbook.md](docs/index-update-and-full-backtest-playbook.md) | **年度/季度操作手册**：更新指数清单、补齐新股票数据、跑全量回测、生成调仓计划 |
| [docs/m3b-backtest-2026-11.md](docs/m3b-backtest-2026-11.md) | **主报告（M3b 主口径）**：1052 vs 932 全量排名、核心网格、裁尾/N/阈值、池间对比 |
| [docs/1052-best-yearly-holdings-2026-11.md](docs/1052-best-yearly-holdings-2026-11.md) | 1052 最佳策略逐年收益、持仓、每只股票的当年收益 |
| [docs/dividend-yield-strategy-2026-11.md](docs/dividend-yield-strategy-2026-11.md) | **股息率排名候选补丁**：M3b 15.53%，两段样本均改善（待前视审计） |
| [docs/strategy-matrix-2026-11.md](docs/strategy-matrix-2026-11.md) | 2×2 过渡版总览（旧） |
| [docs/grid-v1-summary-2026-11.md](docs/grid-v1-summary-2026-11.md) | **grid_v1 2×2 汇总（2026-11 历史）**：股息 138/池 + 非股息 87/池，450 distinct |
| [docs/grid-v1-1052-nodiv-2026-11.md](docs/grid-v1-1052-nodiv-2026-11.md) | grid_v1 · 1052 × 非股息 |
| [docs/grid-v1-1052-div-2026-11.md](docs/grid-v1-1052-div-2026-11.md) | grid_v1 · 1052 × 股息 |
| [docs/grid-v1-932-nodiv-2026-11.md](docs/grid-v1-932-nodiv-2026-11.md) | grid_v1 · 932 × 非股息 |
| [docs/grid-v1-932-div-2026-11.md](docs/grid-v1-932-div-2026-11.md) | grid_v1 · 932 × 股息 |
| [docs/grid-v1-2x3-quick-2026-12.md](docs/grid-v1-2x3-quick-2026-12.md) | **grid_v1 2×3 快速矩阵（1134）**：932/1052/1134；1071 已删除 |
| [docs/grid-v1-3x2-full-plan-2026-12.md](docs/grid-v1-3x2-full-plan-2026-12.md) | **2026-12-31 全量回测计划**：675 组清单、步骤、耗时 |
| [docs/price-audit-2026-12-31.md](docs/price-audit-2026-12-31.md) | **价格口径审计**：HFQ/不复权用价、现金分红、修正结果 |
| [docs/backtest-method-audit-2026-12-31.md](docs/backtest-method-audit-2026-12-31.md) | **回测方法审计与防复现清单**：全方法、检查表、剩余风险 |
| [docs/meta-vote-2026-12-31.md](docs/meta-vote-2026-12-31.md) | **元策略**：六推荐投票 / 三股息投票 |
| [docs/meta-variants-2026-12-31.md](docs/meta-variants-2026-12-31.md) | **元策略变体实验**：风险加权 / consensus6 / vol target |
| [docs/1134-div-holdings-heatmap-2026-12-31.md](docs/1134-div-holdings-heatmap-2026-12-31.md) | **1134 股息推荐历史持仓热力图**：35 只股票、5月到5月 |
| [docs/strategy-holdings-heatmaps-2026-12-31.md](docs/strategy-holdings-heatmaps-2026-12-31.md) | **8 个策略历史持仓热力图（行业→年化收益排序）** |
| [docs/stock-strategy-appearances-2026-12-31.md](docs/stock-strategy-appearances-2026-12-31.md) | **股票在各策略中的出现次数** |
| [docs/grid-v1-3x2-summary-2026-12-31.md](docs/grid-v1-3x2-summary-2026-12-31.md) | **grid_v1 3×2 全量汇总（2026-12-31）**：675 组、6 格报告 |
| [docs/grid-v1-3x2-932-div-2026-12-31.md](docs/grid-v1-3x2-932-div-2026-12-31.md) | 932 × 股息（2026-12-31 全量） |
| [docs/grid-v1-3x2-932-nodiv-2026-12-31.md](docs/grid-v1-3x2-932-nodiv-2026-12-31.md) | 932 × 非股息（2026-12-31 全量） |
| [docs/grid-v1-3x2-1052-div-2026-12-31.md](docs/grid-v1-3x2-1052-div-2026-12-31.md) | 1052 × 股息（2026-12-31 全量） |
| [docs/grid-v1-3x2-1052-nodiv-2026-12-31.md](docs/grid-v1-3x2-1052-nodiv-2026-12-31.md) | 1052 × 非股息（2026-12-31 全量） |
| [docs/grid-v1-3x2-1134-div-2026-12-31.md](docs/grid-v1-3x2-1134-div-2026-12-31.md) | 1134 × 股息（2026-12-31 全量） |
| [docs/grid-v1-3x2-1134-nodiv-2026-12-31.md](docs/grid-v1-3x2-1134-nodiv-2026-12-31.md) | 1134 × 非股息（2026-12-31 全量） |
| [docs/html/grid-v1-3x2-2026-12.html](docs/html/grid-v1-3x2-2026-12.html) | **3×2 全量报告合订 HTML（2026-12-31）** |
| [docs/html/grid-v1-reports-2026-11.html](docs/html/grid-v1-reports-2026-11.html) | **五份报告合订 HTML**（自包含、移动端适配、带目录、可打印） |
| [docs/dividend-audit-2026-11.md](docs/dividend-audit-2026-11.md) | **股息口径审计**：declared 前视、paid 对照、幸存者偏差 |
| [docs/matrix-1052-nodiv-2026-11.md](docs/matrix-1052-nodiv-2026-11.md) | 1052 × 非股息：121 组标准网格 |
| [docs/matrix-1052-div-2026-11.md](docs/matrix-1052-div-2026-11.md) | 1052 × 股息：121 组标准网格 |
| [docs/matrix-932-nodiv-2026-11.md](docs/matrix-932-nodiv-2026-11.md) | 932 × 非股息：121 组标准网格 |
| [docs/matrix-932-div-2026-11.md](docs/matrix-932-div-2026-11.md) | 932 × 股息：121 组标准网格 |
| [docs/universe-backtest-2026-11.md](docs/universe-backtest-2026-11.md) | 1052 只并集池的全角度回测与最佳选股方案（2026-11） |
| [docs/universe-backtest-932-2026-11.md](docs/universe-backtest-932-2026-11.md) | 932 只旧池的同口径对比（2026-11） |
| [docs/within-basket-rebalance-2026-11.md](docs/within-basket-rebalance-2026-11.md) | 固定年度篮子内的再平衡频率与权重实验（2026-11） |
| [docs/earnings-outlier-filter-2026-11.md](docs/earnings-outlier-filter-2026-11.md) | 妖股/峰值业绩过滤实验：2022 归因、规则、回测（默认不启用） |
| [docs/three-start-metrics-2026-11.md](docs/three-start-metrics-2026-11.md) | M1/M2/M3 三个起点口径：2015 空仓、首次建仓、2015 起投 |
| [docs/consolidated-metrics-2026-11.md](docs/consolidated-metrics-2026-11.md) | 1052 vs 932 全量合并：M1/M2/M3/M3b 横向对比 |
| [docs/etf-valuation-trend-2026-11.md](docs/etf-valuation-trend-2026-11.md) | 三只 ETF + 国信价值100（南方/华夏自由现金流、易方达价值100、国信价值100）的 PE/PB 趋势、口径与敏感性 |
| [docs/backtesting-operations-qa.md](docs/backtesting-operations-qa.md) | 日常回测 Q&A、命令速查、故障排查 |
| [backtesting/README.md](backtesting/README.md) | 回测引擎结构、CLI、输出说明 |
| [AGENTS.md](AGENTS.md) | Agent 工作约定、目录结构、策略逻辑 |

**Current state (2026-12-31):** stock pool = **1134** (union of index-list files across 8 pools, `689009` excluded); backtest data through **2026-12-31**; last annual rebalance = 2026-04-30 cutoff → 2026-05-06; **next annual rebalance = 2027-04-30 cutoff → first trading day of May 2027**.

## Project Structure

```
stock-trend-tracker/
├── data/
│   ├── input/
│   │   ├── financial-indicators/all/    # Financial data (EPS, BPS, ROE)
│   │   ├── price-data/all/              # Daily price data (OHLC)
│   │   ├── query_metadata.json          # Tracks last update times
│   │   └── *.csv                        # Stock lists
│   └── processed/
│       └── stock-valuation/all/         # Calculated valuations
├── img/                                  # Generated visualization plots
├── notebooks/                            # Jupyter notebooks for analysis
├── src/
│   ├── query_data_new.py                # Incremental data query
│   ├── calculation_and_visualization_new.py  # Valuation calculation
│   ├── send_emails_new.py               # Email reporting
│   ├── query_stock_valuation.py         # Query individual stock valuation
│   ├── query_top_stocks.py              # Find top stocks by indicator
│   └── run_new.sh                       # Pipeline runner
├── pyproject.toml
└── README.md
```

## Installation

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager

### Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/stock-trend-tracker.git
cd stock-trend-tracker

# Install dependencies
uv sync
```

### Environment Variables

Create a `.env` file in the project root for email functionality:

```env
SMTP_SERVER=smtp.example.com
SENDER_EMAIL=your_email@example.com
EMAIL_AUTH_CODE=your_auth_code
RECEIVER_EMAIL=recipient@example.com
```

## Usage

Practical backtesting instructions, the annual index-list refresh workflow, the full parameter-sweep
pipeline, and troubleshooting are collected in
[`docs/index-update-and-full-backtest-playbook.md`](docs/index-update-and-full-backtest-playbook.md)
and [`docs/backtesting-operations-qa.md`](docs/backtesting-operations-qa.md).

### Static Portfolio Dashboard

The GitHub Pages dashboard is generated from the latest local portfolio and
screening data. It publishes only derived values such as returns, weights, and
valuation metrics; share counts, cost basis, transaction amounts, and cash are
excluded.

The held portfolio is derived from the fixed 932-stock universe used for the
2026-04-30 rebalance. Weekly threshold checks and new candidates use the
current dynamic stock pool, and the dashboard labels both universe sizes.

The personal-holdings comparison reads quantities from the Git-ignored
`data/input/personal_holdings.csv` file and starts from the `2026-05-06`
rebalance date. The published JSON includes derived weights, returns and
valuation metrics only; quantities, cost and market value stay local.

Build the public dashboard data:

```bash
.venv/bin/python scripts/build_dashboard.py
```

The build writes `docs/data/dashboard.json` and also generates a standalone
`docs/index.html` with the CSS, JavaScript and sanitized payload embedded.
The page therefore works when opened directly without a local HTTP server and
does not issue any data `fetch` request.

Open `docs/index.html` to view the dashboard. The build source is stored at
`scripts/dashboard-index.template.html`; it is not a viewable dashboard page.

Preview the static site locally:

```bash
python3 -m http.server 8000 --directory docs
```

Then open `http://localhost:8000/`.

Build, commit only the dashboard files, and push:

```bash
./scripts/publish_dashboard.sh --publish
```

In GitHub, configure **Settings → Pages → Deploy from a branch**, select the
branch you use for the dashboard, and choose the `/docs` folder.

### Quick Start

Run the complete pipeline:

```bash
cd src
chmod +x run_new.sh
./run_new.sh
```

### Individual Scripts

#### 1. Query Data

```bash
# Query price data (daily incremental)
python query_data_new.py --data_type price --stock_type hs300

# Query financial data (monthly incremental)
python query_data_new.py --data_type financial --stock_type hs300

# Force query all stocks
python query_data_new.py --data_type price --stock_type hs300 --force

# Query with price adjustment (for backtesting)
python query_data_new.py --data_type price --stock_type hs300 --adjust hfq
```

**Parameters:**

| Parameter | Values | Description |
|-----------|--------|-------------|
| `--data_type` | `financial`, `price` | Type of data to query |
| `--stock_type` | `hs300`, `zz500`, `hongli`, `honglidibo`, `portfolio`, `all` | Stock list to query |
| `--force` | - | Force query all stocks |
| `--season_end` | `YYYY-MM-DD` | End date for financial data (default: `2025-12-31`) |
| `--adjust` | `''`, `qfq`, `hfq` | Price adjustment method |

#### 2. Calculate Valuations & Visualize

```bash
# Run both calculation and visualization
python calculation_and_visualization_new.py --step all --threshold 0.26

# Run only calculation
python calculation_and_visualization_new.py --step value

# Run only visualization
python calculation_and_visualization_new.py --step visualize --threshold 0.26
```

**Parameters:**

| Parameter | Values | Description |
|-----------|--------|-------------|
| `--step` | `value`, `visualize`, `all` | Which step to run |
| `--threshold` | `0.0` - `1.0` | Quantile threshold for filtering (default: `0.26`) |

#### 3. Send Email Report

```bash
# Send today's results
python send_emails_new.py

# Send results for a specific date
python send_emails_new.py --date 20250307
```

#### 4. Query Individual Stock Valuation

```bash
# Query a specific stock
python query_stock_valuation.py --stock_code 600519

# Query without plotting
python query_stock_valuation.py --stock_code 000858 --no_plot
```

**Parameters:**

| Parameter | Description |
|-----------|-------------|
| `--stock_code` | Stock code to query (e.g., `600519`, `000858`) |
| `--no_plot` | Skip plotting distribution charts |

**Output includes:**
- Latest metrics (PE-TTM, PB-TTM, PR-TTM, ROE-TTM) with quantiles across all stocks
- Last 24 report dates with EPS, BPS, ROE
- Price information with target prices based on PR percentiles
- Distribution plots showing historical values

#### 5. Query Top Stocks

```bash
# Top 10 stocks by PE-TTM (lowest PE)
python query_top_stocks.py --indicator pe_ttm --top_n 10

# Top 20 stocks by ROE-TTM (highest ROE)
python query_top_stocks.py --indicator roe_ttm --top_n 20

# Top 15 stocks by PR-TTM (lowest PR)
python query_top_stocks.py --indicator pr_ttm --top_n 15
```

**Parameters:**

| Parameter | Default | Choices | Description |
|-----------|---------|---------|-------------|
| `--top_n` | 10 | - | Number of top stocks to display |
| `--indicator` | `pe_ttm` | `pe_ttm`, `pb_ttm`, `pr_ttm`, `roe_ttm` | Indicator to sort by |

**Sorting Logic:**
- `pe_ttm`, `pb_ttm`, `pr_ttm`: Lower is better (smallest values first)
- `roe_ttm`: Higher is better (largest values first)

**Filters:**
- Stocks with negative or zero PE-TTM, PR-TTM, or ROE-TTM are excluded

## Incremental Query Logic

The new incremental query system significantly reduces data fetching time:

### Financial Data (Monthly)
- Only queries stocks not updated in 30+ days
- Metadata tracked in `query_metadata.json`

### Price Data (Daily)
- Only queries stocks not updated today
- New data is appended to existing files
- No need to re-download historical data

### Performance Comparison

| Scenario | Stocks | Time |
|----------|--------|------|
| First run (full query) | 300 stocks | ~7 minutes |
| Subsequent run (incremental) | 0-1 stocks | ~2 seconds |

## Stock Screening Criteria

Stocks are filtered based on the following criteria:

- **PE-TTM** < threshold percentile (default: 26th)
- **PB-TTM** < threshold percentile (default: 26th)
- **PR-TTM** < threshold percentile (default: 26th)
- **ROE-TTM** > (1 - threshold) percentile (default: 74th)

Lower threshold = stricter filtering = fewer stocks selected.

## Indicators Explained

| Indicator | Name | Description | Interpretation |
|-----------|------|-------------|----------------|
| PE-TTM | Price-to-Earnings | Stock price / EPS (TTM) | Lower = cheaper valuation |
| PB-TTM | Price-to-Book | Stock price / BPS (TTM) | Lower = cheaper valuation |
| PR-TTM | PE/ROE Ratio | PE-TTM / ROE-TTM | Lower = better value relative to profitability |
| ROE-TTM | Return on Equity | Net income / Shareholders' equity (TTM) | Higher = better profitability |
| EPS | Earnings Per Share | Net income / Shares outstanding | Higher = more profitable |
| BPS | Book Value Per Share | Equity / Shares outstanding | Higher = more assets per share |

## Data Sources

- **Financial Data**: [Akshare](https://github.com/akfamily/akshare) - Tushare financial indicators
- **Price Data**: [Akshare](https://github.com/akfamily/akshare) - Sina finance daily prices

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
