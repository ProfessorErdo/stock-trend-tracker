# 价格口径审计（2026-12-31）

> 触发：复盘时发现主回测用 HFQ 价成交，报告里的“股数/成交价”是复权份额；红利税也按复权股数计算，可能低估。
> 目标：成交用不复权价、实际股数和现金，分红按现金入账，税收按真实股数；然后重跑全量。

## 0. 审计结论

**主回测的价格口径有误，已改为：成交/止损/持仓估值/涨跌停检查用 `close_na`（及 `open_na/high_na/low_na`）；估值/股息率继续用 `close_na`；现金分红在除权日入账；卖出时按实际股数结算红利税。**

- 旧口径：成交、持仓市值、每日权益、止损、涨跌停使用后复权 `close/open/high/low`；估值和股息率用 `close_na`；现金分红没有单独入账，而是隐含在 HFQ 价里。
- 旧口径的直接问题：
  1. 股数不是实际股数：HFQ 价更高，导致持有份额偏小；
  2. 红利税按这些偏小的复权份额计算，税被低估；
  3. 报告里的“买入价/股数”不能作为真实交易清单；
  4. 真实年度策略收到现金分红后，要等下一次调仓才能再投资，HFQ 立即再投资会高估收益。

## 1. 全量价格字段审计

| 用途 | 文件/位置 | 修复前 | 修复后 |
|---|---|---|---|
| PE/PB/PR 估值 | `stock_selector.calculate_valuation` | `close_na`（正确） | `close_na` |
| 股息率 TTM | `stock_selector.get_dividend_yield` | `close_na`（正确） | `close_na` |
| 价格暴跌过滤 | `stock_selector.select_stocks` | `close`（HFQ） | `close_na` |
| 涨跌停检查 | `backtest_engine.check_limit_up_down` | `open/high/low`（HFQ） | `open_na/high_na/low_na`，前收 `close_na` |
| 调仓买入/卖出成交价 | `run_backtest` 调仓块 | `close`（HFQ） | `close_na` |
| 止损日价格 | `check_inter_rebalance_stop_loss` | `close`（HFQ） | `close_na`（STOP_LOSS_ENABLED=False） |
| 调仓后总权益/权重 | 调仓块 `total_equity` | HFQ | 不复权市值 + 现金 + 现金分红 |
| 每日权益曲线 | Step 7 | HFQ | 不复权市值 + 现金 + 现金分红 |
| 持仓快照/股数/成本 | `Portfolio.snapshot_holdings` | HFQ 复权份额 | 真实股数、真实买入价 |
| 红利税 | `dividend_tax.tax_for_lot` | `shares (HFQ) × dps × rate` | 真实股数 × dps × rate |
| 现金分红 | 新逻辑 | 没有单独入账（HFQ 隐含） | 除权日现金分红入账 |
| Benchmark | `compute_benchmark_equity_curve` | HFQ | 保留 HFQ，作为 total-return 参考；不用于策略资金 |

## 2. 新现金分红逻辑

- 读取 `dividend_panel`（`cash_div_per_10`）。
- 在每个调仓周期，对持有股票统计 `(上次执行日, 本次执行日]` 内的除权日分红，按真实持股数入账：
  `现金 = shares × cash_div_per_10 / 10`。
- 调仓时现金增加，可参与下一次目标仓位；每日权益也把除权日现金分红计入。
- 卖出时红利税仍按 FIFO 批次、持股期税率、真实持股数计算。
- 部分样本中分红在除权日直接进现金；不再依赖 HFQ 价格中的隐含再投资。

## 3. 影响（同 spec 对照）

| 口径 | M3b | M1 | 税合计 |
|---|---:|---:|---:|
| 旧 HFQ | 11.18% | 10.86% | — |
| 新 不复权+现金分红（税后） | **8.06%** | 7.82% | 27,370 元 |
| 新 不复权+现金分红（不计税） | 8.27% | 8.02% | 0 |

上表是 **932 非股息旧推荐 spec `nodiv_core_pe_pb`** 的同 spec 对照；修正后 932 非股息的推荐 spec 变为 `nodiv_thr_pb_15_roe65_pe`（M3b 8.14%）。

差异主要不是税，而是 **HFQ 假设分红立即再投资；真实年度策略的现金分红要等到下一次调仓才再投资**。因此新口径更接近实际交易，但也会更低。

全量 675 组修正后推荐矩阵（税后）：股息 932 12.91% / 1052 14.54% / 1134 14.54%；非股息 932 8.14% / 1052 9.87% / 1134 10.58%。

## 4. 已知残留边界

- **送股/转增/拆股**：当前分红面板只有现金分红，没有送转股数据；不复权价格发生送转除权时，实际股数也应增加。当前实现未自动调整送转股，存在残余风险。若后续要彻底严谨，应接入送转股公告/交易所除权数据；本次全量报告中的结果需注意这一点。
- **stop-loss 日分红**：`STOP_LOSS_ENABLED=False`；如以后开启，需把分红按日计入止损期间的权益和现金，不能只在调仓日一次性入账。
- **旧比较脚本**：`compare_*.py`、`test_*.py`、`simulate_survivorship.py` 等仍有 HFQ 成交的旧实现，不参与本次 675 组全量；若复用需迁移同样的修复。当前全量主路径是 `run_matrix_cell_fast → run_backtest`。
- Benchmark 保留 HFQ total-return 价格作为参考，不进入策略 P&L；策略本身现在用 raw + cash。

## 5. 验证

- `backtesting/test_dividend_tax.py` 7 项测试通过。
- 全量 675 组重新跑（见 [全量 3×2 汇总](grid-v1-3x2-summary-2026-12-31.md)）后更新结果。
