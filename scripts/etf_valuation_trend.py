#!/usr/bin/env python
"""计算 ETF 的 PE/PB 趋势（只用本地数据，不联网）。

方法：
    设成分股权重 w_i（归一化），个股 PE_i = P_i / EPS_i，PB_i = P_i / BPS_i。

    PE 用整体法（组合总市值 / 总盈利）：
        PE = sum(w_i) / sum(w_i / PE_i) = sum(w_i) / sum(w_i * EPS_i / P_i)

    PB 主口径用市值加权平均（和行情软件/指数页一致）：
        PB = sum(w_i * PB_i) / sum(w_i)
    PB 辅助口径用整体法（组合总市值 / 总净资产）：
        PB_agg = sum(w_i) / sum(w_i / PB_i) = sum(w_i) / sum(w_i * BPS_i / P_i)

数据：
- 成分股权重：data/input/{zzfc,gzfc,gz100}_list_YYYYMMDD.csv
- 不复权收盘价：data/input/backtesting/price/price_{code}_na.csv
- 后复权收盘价：data/input/backtesting/price/price_{code}_hfq.csv（仅用于总回报）
- 财务数据：data/input/backtesting/financial/financial_{code}.csv
  按 ann_available_date 对齐，避免财报前视。

三种口径：
- current：最新成分权重，固定不变，回溯到 start（用户手上的“最新持仓”口径）。
- premay ：5 月前成分权重，固定不变（更接近 5 月真实持仓）。
- spliced：5 月前权重 -> --splice 日（默认 2026-06-15，6 月指数调仓）
            -> 最新权重（时点拼接，最接近真实历史，但含调仓跳变）。
国信价值只有 2026-11-30 一份清单，没有 premay/spliced，只算 current。

用法：
    .venv/bin/python scripts/etf_valuation_trend.py
    .venv/bin/python scripts/etf_valuation_trend.py --start 2026-05-01 --end 2026-11-27
    .venv/bin/python scripts/etf_valuation_trend.py --outdir data/output/etf/my_run
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

# Matplotlib 默认缓存目录可能不可写，先指到临时目录。
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mplconfig-etf"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = ROOT / "data" / "input"
PRICE_DIR = INPUT_DIR / "backtesting" / "price"
FIN_DIR = INPUT_DIR / "backtesting" / "financial"
OUT_ROOT = ROOT / "data" / "output" / "etf"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("etf_valuation_trend")

# 三只 ETF + 国信价值100 与对应指数/权重文件前缀。
# 代码与指数映射已核对：
#   159232 南方中证全指自由现金流ETF -> 中证全指自由现金流（932365，简称中证现金流）
#   159201 华夏国证自由现金流ETF     -> 国证自由现金流（980092）
#   159263 易方达国证价值100ETF      -> 国证价值100（980081）
#   931052 中证国信价值（等权指数）  -> gx100_list_20261130.csv（只有一份清单）
ETFS = [
    {
        "key": "south",
        "name": "南方自由现金流",
        "full_name": "南方中证全指自由现金流ETF",
        "fund_code": "159232",
        "pool": "zzfc",
        "index_code": "932365",
        "index_name": "中证全指自由现金流",
        "color": "#1f77b4",
    },
    {
        "key": "huaxia",
        "name": "华夏自由现金流",
        "full_name": "华夏国证自由现金流ETF",
        "fund_code": "159201",
        "pool": "gzfc",
        "index_code": "980092",
        "index_name": "国证自由现金流",
        "color": "#d62728",
    },
    {
        "key": "efunds",
        "name": "易方达价值100",
        "full_name": "易方达国证价值100ETF",
        "fund_code": "159263",
        "pool": "gz100",
        "index_code": "980081",
        "index_name": "国证价值100",
        "color": "#2ca02c",
    },
    {
        "key": "gx100",
        "name": "国信价值100",
        "full_name": "中证国信价值指数（等权）",
        "fund_code": "931052",
        "pool": "gx100",
        "index_code": "931052",
        "index_name": "中证国信价值",
        "color": "#9467bd",
    },
]


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------
def _parse_list_date(path: Path) -> datetime | None:
    m = re.search(r"_(\d{8})\.csv$", path.name)
    if not m:
        return None
    return datetime.strptime(m.group(1), "%Y%m%d")


def find_list_file(pool: str, before: pd.Timestamp | None = None) -> Path:
    """找 pool 的最新一份清单；before 给定时只找该日期之前的。"""
    files = sorted(INPUT_DIR.glob(f"{pool}_list_*.csv"))
    if not files:
        raise FileNotFoundError(f"找不到 {pool}_list_*.csv")

    candidates = []
    for f in files:
        d = _parse_list_date(f)
        if d is None:
            continue
        if before is not None and pd.Timestamp(d) >= before:
            continue
        candidates.append((pd.Timestamp(d), f))

    if not candidates:
        raise FileNotFoundError(f"{pool} 在 {before} 之前没有清单文件")
    return max(candidates, key=lambda x: x[0])[1]


def load_calendar() -> pd.DatetimeIndex:
    """用 000001 的不复权日线作为交易日历；它停牌极少，且覆盖完整。"""
    path = PRICE_DIR / "price_000001_na.csv"
    df = pd.read_csv(path, parse_dates=["trade_date"], usecols=["trade_date"])
    dates = pd.DatetimeIndex(df["trade_date"].drop_duplicates().sort_values())
    return dates


def load_constituents(path: Path) -> pd.DataFrame:
    """读成分股清单，返回 code/name/weight，权重保留原始百分比。"""
    df = pd.read_csv(path, encoding="utf-8-sig", dtype={"code": str})
    required = {"code", "weight"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{path} 缺列: {missing}")

    df["code"] = df["code"].astype(str).str.strip().str.zfill(6)
    df["name"] = df["name"].astype(str) if "name" in df.columns else df["code"]
    df["weight"] = pd.to_numeric(df["weight"], errors="coerce")
    df = df.dropna(subset=["weight"])
    df = df.drop_duplicates(subset=["code"], keep="last")
    df = df[df["weight"] > 0].copy()
    df = df.sort_values("weight", ascending=False).reset_index(drop=True)

    total = df["weight"].sum()
    logger.info("  %s: %d 只，权重和 %.3f", path.name, len(df), total)
    return df[["code", "name", "weight"]]


def load_price_panel(
    codes: list[str],
    dates: pd.DatetimeIndex,
    suffix: str = "na",
) -> tuple[pd.DataFrame, list[str], list[str]]:
    """读价格面板；suffix='na' 不复权，'hfq' 后复权。"""
    data: dict[str, pd.Series] = {}
    missing: list[str] = []

    for code in codes:
        path = PRICE_DIR / f"price_{code}_{suffix}.csv"
        if not path.exists():
            missing.append(code)
            continue
        df = pd.read_csv(path, parse_dates=["trade_date"])
        if "close" not in df.columns:
            missing.append(code)
            continue
        s = (
            df.drop_duplicates("trade_date", keep="last")
            .set_index("trade_date")["close"]
            .sort_index()
        )
        # 个股停牌/未上市时前向填充；上市前保持 NaN。
        s = s.reindex(dates).ffill()
        if s.notna().sum() == 0:
            missing.append(code)
            continue
        data[code] = s

    panel = pd.DataFrame(data, index=dates)
    return panel, list(data.keys()), missing


def load_fin_panel(
    codes: list[str],
    dates: pd.DatetimeIndex,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """读 EPS_TTM/BPS_TTM，按 ann_available_date 做 point-in-time 对齐。"""
    eps_data: dict[str, pd.Series] = {}
    bps_data: dict[str, pd.Series] = {}
    missing: list[str] = []

    for code in codes:
        path = FIN_DIR / f"financial_{code}.csv"
        if not path.exists():
            missing.append(code)
            continue
        df = pd.read_csv(path, parse_dates=["report_date", "ann_available_date"])
        if not {"eps_ttm", "bps_ttm", "ann_available_date"}.issubset(df.columns):
            missing.append(code)
            continue
        df = df.dropna(subset=["ann_available_date"]).copy()
        df = df.sort_values(["ann_available_date", "report_date"])
        # 同一天披露多期（年报+一季报）时取报告期更晚的那期。
        df = df.drop_duplicates("ann_available_date", keep="last")
        df = df[df["ann_available_date"] <= dates.max()]
        if df.empty:
            missing.append(code)
            continue
        idx = pd.DatetimeIndex(df["ann_available_date"])
        eps = pd.Series(df["eps_ttm"].to_numpy(), index=idx).sort_index()
        bps = pd.Series(df["bps_ttm"].to_numpy(), index=idx).sort_index()
        eps_data[code] = eps.reindex(dates, method="ffill")
        bps_data[code] = bps.reindex(dates, method="ffill")

    eps_panel = pd.DataFrame(eps_data, index=dates)
    bps_panel = pd.DataFrame(bps_data, index=dates)
    return eps_panel, bps_panel, missing


# ---------------------------------------------------------------------------
# 组合估值
# ---------------------------------------------------------------------------
def aggregate(
    weights: pd.Series,
    prices: pd.DataFrame,
    eps: pd.DataFrame,
    bps: pd.DataFrame,
    prices_tr: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """计算组合 PE/PB。

    weights 为原始权重（任意单位），内部归一化。
    返回 PE（整体法）、PB（市值加权平均）、PB_agg（整体法）等。
    """
    codes = [c for c in weights.index if c in prices.columns and c in eps.columns and c in bps.columns]
    if not codes:
        raise ValueError("没有可用的成分股（价格/财务数据交集为空）")

    w = weights.reindex(codes).astype(float)
    w = w / w.sum()
    px = prices[codes]
    ep = eps[codes]
    bp = bps[codes]

    valid = px.notna() & ep.notna() & bp.notna()
    wv = valid.mul(w, axis=1)
    wsum = wv.sum(axis=1).replace(0, np.nan)

    def _yield(
        numerator: pd.DataFrame,
        wmat: pd.DataFrame,
        denom_sum: pd.Series,
        mask: pd.DataFrame,
    ) -> pd.Series:
        ratio = numerator.div(px).replace([np.inf, -np.inf], np.nan)
        # 无效格子的权重是 0；ratio 为 NaN 时按 0 处理，避免 0*NaN。
        ratio = ratio.where(mask, 0.0).fillna(0.0)
        return (wmat * ratio).sum(axis=1) / denom_sum

    earning_yield = _yield(ep, wv, wsum, valid)
    book_yield = _yield(bp, wv, wsum, valid)

    # 市值加权平均 PB（指数/行情软件常见口径）：sum(w_i * PB_i)。
    # 与整体法 PB（组合总市值/总净资产）的区别见报告；低 PB 股权重较大时差异明显。
    pb_ratio = px.div(bp).replace([np.inf, -np.inf], np.nan)
    pb_arith = (wv * pb_ratio.where(valid, 0.0).fillna(0.0)).sum(axis=1) / wsum
    valid_bpos = valid & (bp > 0)
    wv_bpos = valid_bpos.mul(w, axis=1)
    wsum_bpos = wv_bpos.sum(axis=1).replace(0, np.nan)
    pb_arith_pos = (
        wv_bpos * pb_ratio.where(valid_bpos, 0.0).fillna(0.0)
    ).sum(axis=1) / wsum_bpos

    # 剔除亏损股（EPS<=0）的 PE，作为稳健性列。
    valid_pos = valid & (ep > 0)
    wv_pos = valid_pos.mul(w, axis=1)
    wsum_pos = wv_pos.sum(axis=1).replace(0, np.nan)
    earning_yield_pos = _yield(ep, wv_pos, wsum_pos, valid_pos)

    # 固定权重价格指数（首日=1），用于拆解价格/盈利/分红。
    p0 = px.bfill().iloc[0]
    price_ratio = px.div(p0).replace([np.inf, -np.inf], np.nan)
    price_ratio = price_ratio.where(valid, 1.0).fillna(1.0)
    basket_price = (wv * price_ratio).sum(axis=1) / wsum

    out = pd.DataFrame(
        {
            "pe": 1.0 / earning_yield,
            "pe_pos": 1.0 / earning_yield_pos,
            "pb": pb_arith,
            "pb_agg": 1.0 / book_yield,
            "pb_pos": pb_arith_pos,
            "earning_yield": earning_yield,
            "book_yield": book_yield,
            "coverage": wsum,
            "n_valid": valid.sum(axis=1),
            "basket_price": basket_price,
        }
    )

    if prices_tr is not None:
        tr_codes = [c for c in codes if c in prices_tr.columns]
        if tr_codes:
            ptr = prices_tr[tr_codes]
            valid_tr = ptr.notna() & valid[tr_codes]
            wv_tr = valid_tr.mul(w[tr_codes], axis=1)
            wsum_tr = wv_tr.sum(axis=1).replace(0, np.nan)
            p0_tr = ptr.bfill().iloc[0]
            tr_ratio = ptr.div(p0_tr).replace([np.inf, -np.inf], np.nan)
            tr_ratio = tr_ratio.where(valid_tr, 1.0).fillna(1.0)
            out["basket_tr"] = (wv_tr * tr_ratio).sum(axis=1) / wsum_tr

    return out


def link_spliced(
    early: pd.DataFrame,
    late: pd.DataFrame,
    dates: pd.DatetimeIndex,
    splice: pd.Timestamp,
) -> pd.DataFrame:
    """在 splice 处把 early 篮子切换到 late 篮子，并链接价格/总回报指数。"""
    idx = int(dates.searchsorted(splice, side="left"))
    if idx >= len(dates):
        return early.copy()
    if idx == 0:
        return late.copy()

    out = early.copy()
    cols = [
        "pe", "pe_pos", "pb", "pb_agg", "pb_pos",
        "earning_yield", "book_yield", "coverage", "n_valid",
    ]
    for col in cols:
        out.loc[splice:, col] = late.loc[splice:, col]

    # 链式价格指数：切换日按两个篮子的相对点位衔接，避免跳变被误读成收益。
    anchor = dates[idx]
    for col, src_col in [("basket_price", "basket_price"), ("basket_tr", "basket_tr")]:
        if src_col not in early.columns or src_col not in late.columns:
            continue
        early_anchor = early.loc[anchor, src_col]
        late_anchor = late.loc[anchor, src_col]
        linked = early[src_col].copy()
        if pd.notna(early_anchor) and pd.notna(late_anchor) and late_anchor != 0:
            linked.loc[splice:] = early_anchor * late.loc[splice:, src_col] / late_anchor
        out[col] = linked

    return out


# ---------------------------------------------------------------------------
# 汇总与作图
# ---------------------------------------------------------------------------
def summarize(df: pd.DataFrame, etf: dict, mode: str) -> dict:
    d = df.dropna(subset=["pe", "pb"])
    if d.empty:
        raise ValueError(f"{etf['name']} {mode} 没有有效估值")
    first = d.iloc[0]
    last = d.iloc[-1]

    pe0, pe1 = float(first["pe"]), float(last["pe"])
    pb0, pb1 = float(first["pb"]), float(last["pb"])
    pba0 = float(first["pb_agg"]) if pd.notna(first.get("pb_agg")) else np.nan
    pba1 = float(last["pb_agg"]) if pd.notna(last.get("pb_agg")) else np.nan
    bp0, bp1 = float(first["basket_price"]), float(last["basket_price"])
    price_return = bp1 / bp0 - 1.0 if bp0 else np.nan

    # E = earnings_yield * price_index；B = book_yield * price_index。
    e0, e1 = float(first["earning_yield"] * first["basket_price"]), float(last["earning_yield"] * last["basket_price"])
    b0, b1 = float(first["book_yield"] * first["basket_price"]), float(last["book_yield"] * last["basket_price"])
    earnings_growth = e1 / e0 - 1.0 if e0 else np.nan
    book_growth = b1 / b0 - 1.0 if b0 else np.nan

    total_return = np.nan
    if "basket_tr" in d.columns and pd.notna(first.get("basket_tr")) and pd.notna(last.get("basket_tr")):
        tr0, tr1 = float(first["basket_tr"]), float(last["basket_tr"])
        total_return = tr1 / tr0 - 1.0 if tr0 else np.nan

    # spliced 在 6/15 换了篮子，盈利/净资产增速和 PE 拆解不再可比；
    # 价格/总回报用链式指数衔接，仍可解释为“按调仓日切换”的组合回报。
    same_basket = mode != "spliced"
    if not same_basket:
        earnings_growth = np.nan
        book_growth = np.nan

    return {
        "etf": etf["name"],
        "fund_code": etf["fund_code"],
        "index_code": etf["index_code"],
        "mode": mode,
        "start": d.index[0].date().isoformat(),
        "end": d.index[-1].date().isoformat(),
        "n_constituents": int(last["n_valid"]),
        "coverage_min": float(d["coverage"].min()),
        "pe_start": pe0,
        "pe_end": pe1,
        "pe_change_pct": (pe1 / pe0 - 1.0) * 100 if pe0 else np.nan,
        "pe_min": float(d["pe"].min()),
        "pe_max": float(d["pe"].max()),
        "pe_pctile_end": float((d["pe"] <= pe1).mean() * 100),
        "pb_start": pb0,
        "pb_end": pb1,
        "pb_change_pct": (pb1 / pb0 - 1.0) * 100 if pb0 else np.nan,
        "pb_min": float(d["pb"].min()),
        "pb_max": float(d["pb"].max()),
        "pb_pctile_end": float((d["pb"] <= pb1).mean() * 100),
        "pb_agg_end": pba1,
        "pb_agg_change_pct": (pba1 / pba0 - 1.0) * 100 if pd.notna(pba0) and pba0 else np.nan,
        "price_return_pct": price_return * 100,
        "earnings_growth_pct": earnings_growth * 100,
        "book_growth_pct": book_growth * 100,
        "total_return_pct": total_return * 100 if pd.notna(total_return) else np.nan,
        "dividend_effect_pct": (total_return - price_return) * 100 if pd.notna(total_return) else np.nan,
        "same_basket": same_basket,
        "pe_change_check_pct": ((1 + price_return) / (1 + earnings_growth) - 1) * 100
        if same_basket and pd.notna(price_return) and pd.notna(earnings_growth) and earnings_growth != -1
        else np.nan,
    }


def top_holdings_table(
    etf: dict,
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    eps: pd.DataFrame,
    bps: pd.DataFrame,
    asof: pd.Timestamp,
    n: int = 10,
) -> pd.DataFrame:
    rows = []
    for _, r in weights.head(n).iterrows():
        code = r["code"]
        pe = pb = np.nan
        if code in prices.columns and pd.notna(prices.loc[asof, code]) and code in eps.columns:
            e = eps.loc[asof, code]
            b = bps.loc[asof, code] if code in bps.columns else np.nan
            if pd.notna(e) and e != 0:
                pe = prices.loc[asof, code] / e
            if pd.notna(b) and b != 0:
                pb = prices.loc[asof, code] / b
        rows.append(
            {
                "etf": etf["name"],
                "fund_code": etf["fund_code"],
                "rank": len(rows) + 1,
                "code": code,
                "name": r["name"],
                "weight_pct": r["weight"],
                "close_na": prices.loc[asof, code] if code in prices.columns else np.nan,
                "pe_ttm": pe,
                "pb_ttm": pb,
            }
        )
    return pd.DataFrame(rows)


def _setup_matplotlib() -> None:
    plt.rcParams["font.sans-serif"] = ["Heiti TC", "PingFang HK", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def _plot_metric(
    ax,
    series_by_etf: dict[str, pd.Series],
    metric: str,
    title: str,
    etfs: list[dict] | None = None,
    annotate: bool = True,
) -> None:
    etfs = ETFS if etfs is None else etfs
    for etf in etfs:
        s = series_by_etf[etf["key"]]
        ax.plot(s.index, s.values, label=etf["name"], color=etf["color"], lw=1.8)
        if annotate and len(s.dropna()):
            last = s.dropna()
            # 国信价值与南方在 PE 末端很接近，错开一点，避免标签重叠。
            dy = 6 if etf["key"] == "gx100" else (-6 if etf["key"] == "south" else 0)
            ax.annotate(
                f"{last.iloc[-1]:.2f}",
                xy=(last.index[-1], last.iloc[-1]),
                xytext=(5, dy),
                textcoords="offset points",
                color=etf["color"],
                fontsize=9,
                va="center",
            )
    ax.set_title(title, fontsize=11)
    ax.set_ylabel("PE (TTM, 整体法)" if metric == "pe" else "PB (市值加权平均)")
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d"))
    ax.margins(x=0.06)
    ax.legend(loc="best", fontsize=8, frameon=False)


def make_trend_figure(
    current: dict[str, pd.DataFrame],
    spliced: dict[str, pd.DataFrame],
    start: pd.Timestamp,
    end: pd.Timestamp,
    splice: pd.Timestamp,
    outpath: Path,
) -> None:
    _setup_matplotlib()
    fig, axes = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    # 时点拼接需要 5 月前清单；国信价值只有 2026-11-30 一份清单，不参与。
    plot_etfs = [e for e in ETFS if e.get("premay_available", True) and e["key"] in current]

    for col, (mode_name, data) in enumerate([("最新持仓回溯", current), ("时点拼接（含 6 月调仓）", spliced)]):
        for row, metric in enumerate(["pe", "pb"]):
            ax = axes[row, col]
            series = {k: v[metric] for k, v in data.items()}
            _plot_metric(
                ax, series, metric, f"{mode_name} · {'PE' if metric == 'pe' else 'PB'}", etfs=plot_etfs
            )
            if mode_name.startswith("时点"):
                ax.axvline(splice, color="0.45", ls="--", lw=1)
                ax.text(
                    splice,
                    ax.get_ylim()[1],
                    " 6/15 调仓",
                    color="0.35",
                    fontsize=8,
                    va="top",
                    ha="left",
                )

    fig.suptitle(f"三只 ETF 估值趋势：{start:%Y-%m-%d} 至 {end:%Y-%m-%d}", fontsize=14)
    fig.text(
        0.5,
        0.005,
        "注：右列 6/15 跳变为调仓换股，非单日市场下跌。",
        ha="center",
        fontsize=9,
        color="0.35",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    fig.savefig(outpath, dpi=160, bbox_inches="tight")
    plt.close(fig)
    logger.info("已保存 %s", outpath)


def make_sensitivity_figure(
    current: dict[str, pd.DataFrame],
    premay: dict[str, pd.DataFrame],
    start: pd.Timestamp,
    end: pd.Timestamp,
    outpath: Path,
) -> None:
    _setup_matplotlib()
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), sharex=True)
    plot_etfs = [e for e in ETFS if e.get("premay_available", True) and e["key"] in current]
    for col, metric in enumerate(["pe", "pb"]):
        ax = axes[col]
        for etf in plot_etfs:
            key = etf["key"]
            ax.plot(
                current[key].index,
                current[key][metric],
                color=etf["color"],
                lw=1.8,
                label=f"{etf['name']} · 最新持仓",
            )
            ax.plot(
                premay[key].index,
                premay[key][metric],
                color=etf["color"],
                lw=1.3,
                ls="--",
                alpha=0.85,
                label=f"{etf['name']} · 5月前持仓",
            )
        ax.set_title(f"{'PE' if metric == 'pe' else 'PB'}：两种持仓口径", fontsize=11)
        ax.set_ylabel("PE (TTM, 整体法)" if metric == "pe" else "PB (市值加权平均)")
        ax.grid(alpha=0.3)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d"))
        ax.legend(loc="best", fontsize=7, ncol=2, frameon=False)

    fig.suptitle(f"口径敏感性：最新持仓（实线） vs 5月前持仓（虚线），{start:%Y-%m-%d} 至 {end:%Y-%m-%d}", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(outpath, dpi=160, bbox_inches="tight")
    plt.close(fig)
    logger.info("已保存 %s", outpath)


def make_current_comparison_figure(
    current: dict[str, pd.DataFrame],
    start: pd.Timestamp,
    end: pd.Timestamp,
    outpath: Path,
) -> None:
    """四只标的的当前持仓回溯对比（国信价值无 5 月前清单，只能做这一种）。"""
    _setup_matplotlib()
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.6), sharex=True)
    for col, metric in enumerate(["pe", "pb"]):
        ax = axes[col]
        series = {k: v[metric] for k, v in current.items()}
        _plot_metric(
            ax,
            series,
            metric,
            f"当前持仓回溯 · {'PE' if metric == 'pe' else 'PB'}",
            etfs=ETFS,
            annotate=False,
        )
    fig.suptitle(f"当前持仓回溯：三只 ETF + 国信价值100（{start:%Y-%m-%d} 至 {end:%Y-%m-%d}）", fontsize=13)
    fig.text(
        0.5,
        0.005,
        "注：国信价值100为等权指数；其 PB 为等权平均，\n与公开指数页的市值加权口径不同。",
        ha="center",
        fontsize=8.5,
        color="0.35",
        linespacing=1.3,
    )
    fig.tight_layout(rect=[0, 0.07, 1, 0.94])
    fig.savefig(outpath, dpi=160, bbox_inches="tight")
    plt.close(fig)
    logger.info("已保存 %s", outpath)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2026-05-01", help="起始日（默认 2026-05-01，首个交易日为 05-06）")
    parser.add_argument("--end", default=None, help="结束日（默认用本地最新交易日）")
    parser.add_argument("--splice", default="2026-06-15", help="时点拼接日（默认 2026-06-15，6 月指数调仓）")
    parser.add_argument("--outdir", default=None, help="输出目录（默认 data/output/etf/valuation_trend_<end>）")
    parser.add_argument("--topn", type=int, default=10, help="报告里展示的前 N 大持仓")
    args = parser.parse_args()

    calendar = load_calendar()
    start = pd.Timestamp(args.start)
    end = pd.Timestamp(args.end) if args.end else calendar.max()
    dates = calendar[(calendar >= start) & (calendar <= end)]
    if len(dates) < 2:
        logger.error("区间内交易日不足：%s ~ %s", start, end)
        return 1

    splice = pd.Timestamp(args.splice)
    outdir = Path(args.outdir) if args.outdir else OUT_ROOT / f"valuation_trend_{dates[-1]:%Y%m%d}"
    outdir.mkdir(parents=True, exist_ok=True)
    logger.info("区间 %s ~ %s，共 %d 个交易日", dates[0].date(), dates[-1].date(), len(dates))
    logger.info("输出目录 %s", outdir)

    current_all: dict[str, pd.DataFrame] = {}
    premay_all: dict[str, pd.DataFrame] = {}
    spliced_all: dict[str, pd.DataFrame] = {}
    summary_rows: list[dict] = []
    holdings_rows: list[pd.DataFrame] = []

    for etf in ETFS:
        logger.info("[%s] %s（%s）", etf["name"], etf["full_name"], etf["fund_code"])
        # 允许清单日期略晚于价格截止日（例如 gx100 清单 11/30、价格截至 11/27），最多 7 天。
        latest_path = find_list_file(etf["pool"], before=end + timedelta(days=7))
        try:
            premay_path = find_list_file(etf["pool"], before=start)
            premay_available = True
        except FileNotFoundError:
            premay_path = latest_path
            premay_available = False
            logger.warning("  %s 没有5月前清单，只算 current（最新持仓回溯）", etf["name"])
        etf["premay_available"] = premay_available
        logger.info("  最新清单: %s", latest_path.name)
        if premay_available:
            logger.info("  5月前清单: %s", premay_path.name)

        latest_w = load_constituents(latest_path)
        premay_w = load_constituents(premay_path) if premay_available else latest_w

        all_codes = sorted(set(latest_w["code"]) | set(premay_w["code"]))
        prices, price_codes, price_missing = load_price_panel(all_codes, dates, suffix="na")
        prices_tr, _, tr_missing = load_price_panel(all_codes, dates, suffix="hfq")
        eps, bps, fin_missing = load_fin_panel(all_codes, dates)

        missing = sorted(set(price_missing) | set(fin_missing) | set(tr_missing))
        if missing:
            logger.warning("  缺价格/财务数据，已剔除: %s", ",".join(missing))
        if not price_codes:
            logger.error("  %s 没有可用价格数据", etf["name"])
            return 2

        latest_weights = latest_w.set_index("code")["weight"]

        current = aggregate(latest_weights, prices, eps, bps, prices_tr)
        current_all[etf["key"]] = current

        modes = [("current", current)]
        if premay_available:
            premay_weights = premay_w.set_index("code")["weight"]
            premay = aggregate(premay_weights, prices, eps, bps, prices_tr)
            spliced = link_spliced(premay, current, dates, splice)
            premay_all[etf["key"]] = premay
            spliced_all[etf["key"]] = spliced
            modes += [("premay", premay), ("spliced", spliced)]

        for mode_name, frame in modes:
            row = summarize(frame, etf, mode_name)
            row["premay_available"] = premay_available
            summary_rows.append(row)

        holdings_rows.append(
            top_holdings_table(etf, latest_w, prices, eps, bps, dates[-1], n=args.topn)
        )

        # 打印关键数字，便于命令行快速核对。
        s_cur = summarize(current, etf, "current")
        logger.info(
            "  当前持仓：PE %.2f -> %.2f (%.1f%%)，PB %.2f -> %.2f (%.1f%%)",
            s_cur["pe_start"], s_cur["pe_end"], s_cur["pe_change_pct"],
            s_cur["pb_start"], s_cur["pb_end"], s_cur["pb_change_pct"],
        )
        if premay_available:
            s_spl = summarize(spliced, etf, "spliced")
            logger.info(
                "  时点拼接：PE %.2f -> %.2f (%.1f%%)，PB %.2f -> %.2f (%.1f%%)",
                s_spl["pe_start"], s_spl["pe_end"], s_spl["pe_change_pct"],
                s_spl["pb_start"], s_spl["pb_end"], s_spl["pb_change_pct"],
            )

    # 长表：date, etf, mode, ...
    long_frames = []
    for etf in ETFS:
        for mode_name, data in [("current", current_all), ("premay", premay_all), ("spliced", spliced_all)]:
            if etf["key"] not in data:
                continue
            d = data[etf["key"]].copy()
            d.insert(0, "etf", etf["name"])
            d.insert(1, "fund_code", etf["fund_code"])
            d.insert(2, "mode", mode_name)
            d.index.name = "date"
            long_frames.append(d.reset_index())
    long_df = pd.concat(long_frames, ignore_index=True)
    long_df.to_csv(outdir / "etf_valuation_trend_long.csv", index=False, encoding="utf-8-sig")
    logger.info("已保存 %s", outdir / "etf_valuation_trend_long.csv")

    # 宽表：current 口径，方便 Excel 直接看。
    wide = pd.DataFrame(index=dates)
    for etf in ETFS:
        d = current_all[etf["key"]]
        wide[f"{etf['name']}_PE"] = d["pe"]
        wide[f"{etf['name']}_PB"] = d["pb"]
    wide.index.name = "date"
    wide.to_csv(outdir / "etf_valuation_current_wide.csv", encoding="utf-8-sig", float_format="%.4f")
    logger.info("已保存 %s", outdir / "etf_valuation_current_wide.csv")

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(outdir / "etf_valuation_summary.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
    logger.info("已保存 %s", outdir / "etf_valuation_summary.csv")

    holdings_df = pd.concat(holdings_rows, ignore_index=True)
    holdings_df.to_csv(outdir / "etf_top_holdings.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
    logger.info("已保存 %s", outdir / "etf_top_holdings.csv")

    make_current_comparison_figure(current_all, dates[0], dates[-1], outdir / "etf_pe_pb_current_4.png")
    make_trend_figure(current_all, spliced_all, dates[0], dates[-1], splice, outdir / "etf_pe_pb_trend.png")
    make_sensitivity_figure(current_all, premay_all, dates[0], dates[-1], outdir / "etf_pe_pb_sensitivity.png")

    # 终端摘要
    print("\n=== 当前估值（%s） ===" % dates[-1].date())
    cur = summary_df[summary_df["mode"] == "current"].set_index("etf")
    for etf in ETFS:
        r = cur.loc[etf["name"]]
        print(f"{etf['name']:<12s} PE {r['pe_end']:.2f}  PB {r['pb_end']:.2f}  "
              f"5月来 PE {r['pe_change_pct']:+.1f}%  PB {r['pb_change_pct']:+.1f}%")

    return 0


if __name__ == "__main__":
    sys.exit(main())
