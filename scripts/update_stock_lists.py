#!/usr/bin/env python
"""按原有格式更新 data/input 下的 7 个指数成分股清单。

数据源
------
- 中证指数公司（官方）：000300 沪深300、000905 中证500、000922 中证红利、
  H30269 红利低波、932365 中证现金流 —— 通过 akshare 的 csindex 接口获取。
- 国证指数公司（官方）：980081 国证价值100、980092 国证自由现金流 ——
  通过 akshare 的 cni 接口获取。
- 东方财富「业绩报表」：每股收益 / 每股净资产 / 净资产收益率 / 所属行业
  （与原有 hs300、zz500 文件中 eps、bps、roe 的口径一致：取最近一期累计报表）。
- 腾讯行情：最新价 / 总市值 / 流通市值（用于 price、shares、sub_shares、
  market_cap）。

输出
----
每个池子写一个 ``{pool}_list_{YYYYMMDD}.csv``，列名与旧文件完全一致：

- hs300 / zz500（zz500 保持 TAB 分隔）:
  code,name,price,domain,eps,bps,roe,shares,sub_shares,market_cap
- hongli / honglidibo: date,index_code,code,name,weight
- zzfc: date,index_code,index_name,index_name_en,code,name,code_name,exchange,
  exchange_en,weight
- gx100: date,index_code,index_name,index_name_en,code,name,code_name,exchange,
  exchange_en,weight
- gz100 / gzfc: date,code,name,domain,market_cap,weight

文件名中的日期取该文件内部 ``date`` 字段的数据日期（中证/国证的最新成分日期），
而不是脚本运行日期。

用法
----
    .venv/bin/python scripts/update_stock_lists.py            # 下载、写文件并更新 config
    .venv/bin/python scripts/update_stock_lists.py --dry-run  # 只打印，不落盘
    .venv/bin/python scripts/update_stock_lists.py --no-config-update
"""

from __future__ import annotations

import argparse
import glob
import os
import queue
import re
import sys
import threading
import time
from datetime import datetime
from typing import Iterable

import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_DIR = os.path.join(ROOT, "data", "input")
CONFIG_PATH = os.path.join(ROOT, "backtesting", "config.py")

# 池子 -> (数据源, 指数代码)
CSI_POOLS = {
    "hs300": "000300",
    "zz500": "000905",
    "hongli": "000922",
    "honglidibo": "H30269",
    "gx100": "931052",
    "zzfc": "932365",
}
# 带权重的池子（使用 weight 接口）
CSI_WEIGHT_POOLS = {"hongli", "honglidibo", "gx100", "zzfc"}

CNI_POOLS = {
    "gz100": "980081",   # 国证价值100
    "gzfc": "980092",    # 国证自由现金流
}

POOL_ORDER = ["hs300", "zz500", "hongli", "honglidibo", "gz100", "gx100", "gzfc", "zzfc"]

# 与 backtesting/data_loader.py 中的 SKIP_STOCKS 保持一致（仅用于统计提示）
SKIP_STOCKS = {"689009"}


# --------------------------------------------------------------------------
# HTTP 辅助
# --------------------------------------------------------------------------
_session = requests.Session()
_session.trust_env = False  # 国内行情站点不走系统代理


def _get(url: str, **params) -> requests.Response:
    last = None
    for attempt in range(3):
        try:
            resp = _session.get(url, params=params or None, timeout=30)
            resp.raise_for_status()
            return resp
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"请求失败: {url} {params} -> {last}")


def _call_with_timeout(func, *args, timeout: float = 90, **kwargs):
    """在线程里跑 func，超时即放弃。

    akshare 内部的 requests 调用没有超时，遇到 oss-ch/cnindex 卡住会永久挂起；
    用守护线程 + 队列可以保证脚本不会卡死（泄漏的线程随进程退出）。
    """
    box: queue.Queue = queue.Queue()

    def _run():
        try:
            box.put(("ok", func(*args, **kwargs)))
        except BaseException as exc:  # noqa: BLE001
            box.put(("err", exc))

    worker = threading.Thread(target=_run, daemon=True)
    worker.start()
    try:
        status, payload = box.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError(f"{getattr(func, '__name__', func)} 超时 {timeout}s")
    if status == "err":
        raise payload
    return payload


def _retry(func, *args, attempts: int = 3, timeout: float = 90, **kwargs):
    """带超时 + 重试的下载调用；任一次成功即返回。"""
    errors = []
    for attempt in range(1, attempts + 1):
        try:
            return _call_with_timeout(func, *args, timeout=timeout, **kwargs)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"第{attempt}次: {exc}")
            print(f"     ! {getattr(func, '__name__', func)} 失败（{exc}），重试 ...")
            time.sleep(2 * attempt)
    raise RuntimeError(f"{getattr(func, '__name__', func)} 连续 {attempts} 次失败: {errors}")


# --------------------------------------------------------------------------
# 1. 成分股
# --------------------------------------------------------------------------
def fetch_csi_cons(symbol: str) -> pd.DataFrame:
    import akshare as ak

    df = ak.index_stock_cons_csindex(symbol=symbol)
    df = df.rename(
        columns={
            "日期": "date",
            "指数代码": "index_code",
            "指数名称": "index_name",
            "指数英文名称": "index_name_en",
            "成分券代码": "code",
            "成分券名称": "name",
            "成分券英文名称": "code_name",
            "交易所": "exchange",
            "交易所英文名称": "exchange_en",
        }
    )
    df["code"] = df["code"].astype(str).str.zfill(6)
    return df


def fetch_csi_weight(symbol: str) -> pd.DataFrame:
    import akshare as ak

    df = ak.index_stock_cons_weight_csindex(symbol=symbol)
    df = df.rename(
        columns={
            "日期": "date",
            "指数代码": "index_code",
            "指数名称": "index_name",
            "指数英文名称": "index_name_en",
            "成分券代码": "code",
            "成分券名称": "name",
            "成分券英文名称": "code_name",
            "交易所": "exchange",
            "交易所英文名称": "exchange_en",
            "权重": "weight",
        }
    )
    df["code"] = df["code"].astype(str).str.zfill(6)
    return df


def fetch_cni_detail(symbol: str) -> pd.DataFrame:
    import akshare as ak

    df = ak.index_detail_cni(symbol=symbol)
    df = df.rename(
        columns={
            "日期": "date",
            "样本代码": "code",
            "样本简称": "name",
            "所属行业": "domain",
            "总市值": "market_cap",
            "权重": "weight",
        }
    )
    df["code"] = df["code"].astype(str).str.zfill(6)
    return df


# --------------------------------------------------------------------------
# 2. 基本面快照（东财业绩报表）
# --------------------------------------------------------------------------
def fetch_fundamentals(period: str) -> pd.DataFrame:
    """返回 index=code，列: eps, bps, roe, domain(所属行业)。"""
    import akshare as ak

    df = ak.stock_yjbb_em(date=period)
    df = df.rename(
        columns={
            "股票代码": "code",
            "每股收益": "eps",
            "每股净资产": "bps",
            "净资产收益率": "roe",
            "所处行业": "domain",
        }
    )
    df["code"] = df["code"].astype(str).str.zfill(6)
    for col in ("eps", "bps", "roe"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.set_index("code")[["eps", "bps", "roe", "domain"]]


def latest_report_period(today: datetime | None = None) -> str:
    """按 A 股披露节奏挑选已披露的最近一期报告。"""
    today = today or datetime.now()
    y, m = today.year, today.month
    if m >= 11:                      # 10/31 前三季报披露完毕
        return f"{y}0930"
    if m >= 9:                       # 8/31 前中报披露完毕
        return f"{y}0630"
    if m >= 5:                       # 4/30 前一季报披露完毕
        return f"{y}0331"
    return f"{y - 1}0930"            # 年初：上一年三季报


def previous_periods(period: str, n: int = 3) -> list[str]:
    """返回 period 之前的 n 个报告期（从近到远）。"""
    year, md = int(period[:4]), int(period[4:])
    order = [1231, 930, 630, 331]
    idx = order.index(md)
    out: list[str] = []
    while len(out) < n:
        idx += 1
        if idx == len(order):
            idx = 0
            year -= 1
        out.append(f"{year}{order[idx]:04d}")
    return out


def fetch_fundamentals_with_fallback(
    primary: str, codes: Iterable[str], max_periods: int = 3
) -> pd.DataFrame:
    """个别公司（如部分科创板）最新一季报披露较晚，向前回退到上一期。"""
    codes = set(codes)
    frames = [_retry(fetch_fundamentals, primary, timeout=180)]

    def still_missing(df: pd.DataFrame) -> set[str]:
        return codes - set(df.dropna(subset=["eps", "bps", "roe"]).index)

    for period in previous_periods(primary, max_periods - 1):
        missing = still_missing(frames[-1])
        if not missing:
            break
        print(f"   回退到 {period} 补齐 {len(missing)} 只缺失股票的财务数据 ...")
        frames.append(_retry(fetch_fundamentals, period, timeout=180))

    combined = frames[0].copy()
    for extra in frames[1:]:
        combined = combined.combine_first(extra)
    return combined


# --------------------------------------------------------------------------
# 3. 行情快照（腾讯）
# --------------------------------------------------------------------------
def _tencent_prefix(code: str) -> str:
    if code.startswith(("60", "68", "50", "51", "58", "11", "90")):
        return "sh"
    if code.startswith(("00", "30", "12", "15", "16", "18", "20", "39")):
        return "sz"
    return "bj"


def fetch_quotes(codes: Iterable[str], batch_size: int = 60) -> pd.DataFrame:
    """返回 index=code，列: price, total_mv, float_mv, quote_time。"""
    codes = sorted(set(codes))
    rows: dict[str, tuple] = {}
    for i in range(0, len(codes), batch_size):
        chunk = codes[i : i + batch_size]
        symbols = ",".join(f"{_tencent_prefix(c)}{c}" for c in chunk)
        resp = _get(f"https://qt.gtimg.cn/q={symbols}")
        resp.encoding = "gbk"
        for line in resp.text.split(";"):
            line = line.strip()
            if "=" not in line or '~' not in line:
                continue
            payload = line.split('="', 1)[-1].rstrip('"')
            parts = payload.split("~")
            if len(parts) < 46:
                continue
            code = parts[2].zfill(6)
            try:
                rows[code] = (
                    float(parts[3]),    # 最新价
                    float(parts[45]),   # 总市值（亿元）
                    float(parts[44]),   # 流通市值（亿元）
                    parts[30],          # 行情时间 YYYYMMDDHHMMSS
                )
            except ValueError:
                continue
        time.sleep(0.3)

    df = pd.DataFrame.from_dict(
        rows, orient="index", columns=["price", "total_mv", "float_mv", "quote_time"]
    )
    df.index.name = "code"
    return df


# --------------------------------------------------------------------------
# 4. 组装各池子
# --------------------------------------------------------------------------
def _price_shares(quotes: pd.DataFrame, codes: list[str]) -> pd.DataFrame:
    q = quotes.reindex(codes)
    out = pd.DataFrame(index=pd.Index(codes, name="code"))
    out["price"] = q["price"].round(2)
    out["shares"] = (q["total_mv"] / q["price"]).round(2)
    out["sub_shares"] = (q["float_mv"] / q["price"]).round(2)
    out["market_cap"] = q["float_mv"].round(2)
    return out


def build_hs300_like(
    pool: str, cons: pd.DataFrame, fundamentals: pd.DataFrame, quotes: pd.DataFrame
) -> pd.DataFrame:
    codes = cons["code"].tolist()
    names = dict(zip(cons["code"], cons["name"]))
    df = pd.DataFrame({"code": codes})
    df["name"] = df["code"].map(names)
    df = df.join(_price_shares(quotes, codes), on="code")
    df = df.join(fundamentals.reindex(codes), on="code")
    df["domain"] = df["domain"].fillna("")
    df = df[["code", "name", "price", "domain", "eps", "bps", "roe",
             "shares", "sub_shares", "market_cap"]]
    for col in ("price", "eps", "bps", "roe", "shares", "sub_shares", "market_cap"):
        df[col] = pd.to_numeric(df[col], errors="coerce").round(
            {"price": 2, "eps": 4, "bps": 4, "roe": 2,
             "shares": 2, "sub_shares": 2, "market_cap": 2}[col]
        )
    # 旧文件里 bps 固定 4 位小数，保持一致
    df["bps"] = df["bps"].map(lambda v: f"{v:.4f}" if pd.notna(v) else "")
    return df


def build_weighted(pool: str, cons: pd.DataFrame, weights: pd.DataFrame | None = None) -> pd.DataFrame:
    """以最新成分清单为准，权重按代码从权重文件匹配。

    中证的权重文件（closeweight）更新比成分清单（cons）慢，调仓后一段时间内
    权重文件还是调仓前的。此时成分以 cons 为准，权重只对仍在权重文件里的股票
    有值，新成分留空，等中证发布新权重后再刷。
    """
    out = cons.copy()
    out["code"] = out["code"].astype(str).str.zfill(6)
    if weights is not None and "code" in weights.columns:
        w = weights.copy()
        w["code"] = w["code"].astype(str).str.zfill(6)
        out["weight"] = out["code"].map(w.set_index("code")["weight"])
    else:
        out["weight"] = pd.NA

    if pool in {"gx100", "zzfc"}:
        cols = ["date", "index_code", "index_name", "index_name_en", "code",
                "name", "code_name", "exchange", "exchange_en", "weight"]
    else:  # hongli / honglidibo
        cols = ["date", "index_code", "code", "name", "weight"]
    out = out[cols].copy()
    out["date"] = out["date"].astype(str).str.replace("-", "", regex=False)
    out["weight"] = pd.to_numeric(out["weight"], errors="coerce").round(3)
    return out


def build_cni(raw: pd.DataFrame) -> pd.DataFrame:
    out = raw[["date", "code", "name", "domain", "market_cap", "weight"]].copy()
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    out["market_cap"] = pd.to_numeric(out["market_cap"], errors="coerce").round(2)
    out["weight"] = pd.to_numeric(out["weight"], errors="coerce").round(3)
    return out


# --------------------------------------------------------------------------
# 5. 落盘 + 更新 config
# --------------------------------------------------------------------------
def write_csv(df: pd.DataFrame, pool: str, data_date: str, out_dir: str) -> str:
    sep = "\t" if pool == "zz500" else ","
    # 旧文件：gz100/gx100/gzfc/zzfc 带 UTF-8 BOM，其余不带
    encoding = "utf-8-sig" if pool in {"gz100", "gx100", "gzfc", "zzfc"} else "utf-8"
    path = os.path.join(out_dir, f"{pool}_list_{data_date}.csv")
    df.to_csv(path, sep=sep, index=False, encoding=encoding)
    return path


def update_config(new_files: dict[str, str]) -> None:
    """把新文件追加进对应池子的文件列表，保留历史各期（回测取并集），按日期排序。"""
    with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
        text = fh.read()

    for pool, path in new_files.items():
        new_name = os.path.basename(path)
        block = re.search(rf'"{pool}":\s*\[(.*?)\n    \]', text, re.S)
        if block is None:
            raise RuntimeError(f"config.py 中找不到 {pool} 的文件列表")

        names = set(re.findall(r'"([^"\\/]+_list_\d{8}\.csv)"', block.group(1)))
        names.add(new_name)
        names = sorted(names, key=lambda n: re.search(r"_(\d{8})\.csv$", n).group(1))

        body = "\n".join(
            f'        os.path.join(BASE_DIR, "data", "input", "{name}"),' for name in names
        )
        text = text[: block.start()] + f'"{pool}": [\n{body}\n    ]' + text[block.end() :]

    with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)


def _encoding_for(pool: str) -> str:
    return "utf-8-sig" if pool in {"gz100", "gx100", "gzfc", "zzfc"} else "utf-8"


def backfill_weights(out_dir: str = INPUT_DIR) -> int:
    """把最新清单里的空权重用当前中证权重文件补上（只改 weight 列，不改成分/日期）。

    中证 closeweight（权重）比 cons（成分）慢：调仓后新成分的权重要等到月底
    中证发布新一期权重文件才有。平时跑更新脚本时会提示空权重数量，等权重文件
    更新后再跑 ``--backfill-weights`` 即可。
    """
    print("→ 补空权重（只改最新清单的 weight 列）...")
    remaining = {}
    for pool in ("hongli", "honglidibo", "gx100", "zzfc"):
        files = sorted(glob.glob(os.path.join(out_dir, f"{pool}_list_*.csv")))
        if not files:
            print(f"   {pool:10s} 无清单文件")
            continue
        path = files[-1]
        enc = _encoding_for(pool)
        df = pd.read_csv(path, dtype=str, sep=",", engine="python", encoding=enc)
        if "weight" not in df.columns:
            continue
        blank = df["weight"].isna() | (df["weight"].astype(str).str.strip() == "")
        n_blank = int(blank.sum())
        if n_blank == 0:
            print(f"   {pool:10s} {os.path.basename(path)} 权重齐全")
            continue

        weights = _retry(fetch_csi_weight, CSI_POOLS[pool], timeout=120)
        w = weights.copy()
        w["code"] = w["code"].astype(str).str.zfill(6)
        wmap = w.set_index("code")["weight"].astype(float).round(3)
        codes = df.loc[blank, "code"].astype(str).str.zfill(6)
        fill = codes.map(wmap)
        filled = int(fill.notna().sum())
        df.loc[blank, "weight"] = fill.map(lambda v: f"{v:.3f}" if pd.notna(v) else "")
        df.to_csv(path, index=False, sep=",", encoding=enc)
        left = n_blank - filled
        print(f"   {pool:10s} {os.path.basename(path)} 空 {n_blank} → 补 {filled}，"
              f"仍空 {left}（权重日期 {weights['date'].iloc[0]}）")
        if left:
            remaining[pool] = left

    if remaining:
        print(f"\n仍有空权重 {remaining}：中证权重文件还没更新，等发布后再跑一次 --backfill-weights。")
        return 1
    print("\n全部权重已补齐。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=INPUT_DIR)
    ap.add_argument("--dry-run", action="store_true", help="只打印结果，不写文件")
    ap.add_argument("--no-config-update", action="store_true")
    ap.add_argument("--backfill-weights", action="store_true",
                    help="只补最新清单里空白的 weight 列（等中证权重文件更新后跑），不拉成分、不建新文件")
    args = ap.parse_args()

    if args.backfill_weights:
        return backfill_weights(args.out_dir)

    os.makedirs(args.out_dir, exist_ok=True)

    print("→ 拉取中证指数成分股 ...")
    csi_cons, csi_weight = {}, {}
    for pool, symbol in CSI_POOLS.items():
        cons = _retry(fetch_csi_cons, symbol, timeout=120)
        csi_cons[pool] = cons
        msg = f"   {pool:10s} {symbol:8s} {len(cons):4d} 只 (成分日期 {cons['date'].iloc[0]})"
        if pool in CSI_WEIGHT_POOLS:
            weights = _retry(fetch_csi_weight, symbol, timeout=120)
            csi_weight[pool] = weights
            uncovered = len(set(cons["code"]) - set(weights["code"]))
            msg += f" 权重日期 {weights['date'].iloc[0]}"
            if uncovered:
                msg += f"（{uncovered} 只新成分暂无权重）"
        print(msg)

    print("→ 拉取国证指数成分股 ...")
    cni = {}
    for pool, symbol in CNI_POOLS.items():
        cni[pool] = _retry(fetch_cni_detail, symbol, timeout=120)
        print(f"   {pool:10s} {symbol:8s} {len(cni[pool]):4d} 只")

    all_codes = set()
    for df in list(csi_cons.values()) + list(csi_weight.values()) + list(cni.values()):
        all_codes |= set(df["code"])

    period = latest_report_period()
    print(f"→ 拉取基本面快照（东财业绩报表 {period}）...")
    fundamentals = fetch_fundamentals_with_fallback(period, all_codes)

    print(f"→ 拉取行情快照（腾讯，共 {len(all_codes)} 只）...")
    quotes = _retry(fetch_quotes, all_codes, timeout=180)

    built: dict[str, tuple[pd.DataFrame, str]] = {}
    for pool in ("hs300", "zz500"):
        built[pool] = (
            build_hs300_like(pool, csi_cons[pool], fundamentals, quotes),
            csi_cons[pool]["date"].astype(str).str.replace("-", "", regex=False).max(),
        )
    for pool in ("hongli", "honglidibo", "gx100", "zzfc"):
        cons = csi_cons[pool]
        built[pool] = (
            build_weighted(pool, cons, csi_weight.get(pool)),
            cons["date"].astype(str).str.replace("-", "", regex=False).max(),
        )
    for pool in ("gz100", "gzfc"):
        raw = cni[pool]
        built[pool] = (
            build_cni(raw),
            pd.to_datetime(raw["date"]).max().strftime("%Y%m%d"),
        )

    new_files: dict[str, str] = {}
    print("\n池子       文件                              行数  数据日期")
    print("-" * 66)
    for pool in POOL_ORDER:
        df, data_date = built[pool]
        path = write_csv(df, pool, data_date, args.out_dir) if not args.dry_run else \
            os.path.join(args.out_dir, f"{pool}_list_{data_date}.csv")
        new_files[pool] = path
        print(f"{pool:10s} {os.path.basename(path):34s} {len(df):4d}  {data_date}")

    if args.dry_run:
        print("\n[dry-run] 未写入任何文件")
        return 0

    if not args.no_config_update:
        update_config(new_files)
        print(f"\n✓ 已更新 {os.path.relpath(CONFIG_PATH, ROOT)}")

    union = set()
    for pool in POOL_ORDER:
        df, _ = built[pool]
        union |= set(df["code"])
    effective = union - SKIP_STOCKS
    print(f"\n去重合计 {len(union)} 只；扣除 SKIP_STOCKS {sorted(SKIP_STOCKS)} 后 "
          f"{len(effective)} 只（与 backtest 日志一致）")

    blanks = {
        pool: int(built[pool][0]["weight"].isna().sum())
        for pool in ("hongli", "honglidibo", "gx100", "zzfc")
        if pool in built
    }
    blanks = {k: v for k, v in blanks.items() if v}
    if blanks:
        print(f"\n⚠ 权重文件滞后，以下池子新成分权重为空: {blanks}")
        print("  中证发布新权重后运行: "
              ".venv/bin/python scripts/update_stock_lists.py --backfill-weights")
    return 0


if __name__ == "__main__":
    sys.exit(main())
