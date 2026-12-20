"""
回测系统全局配置模块
定义所有可配置参数，便于后续调整
"""

from datetime import datetime
import os

# ============== 基础路径配置 ==============
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_INPUT_DIR = os.path.join(BASE_DIR, "data", "input", "backtesting")
DATA_OUTPUT_DIR = os.path.join(BASE_DIR, "data", "processed", "backtesting")
UPDATE_METADATA_FILE = os.path.join(DATA_INPUT_DIR, "query_metadata.json")

# 增量数据更新间隔（与 src/query_data_new.py 保持一致）
FINANCIAL_UPDATE_INTERVAL_DAYS = 30
PRICE_UPDATE_INTERVAL_DAYS = 1
FINANCIAL_SEASON_END = f"{datetime.now().year}-12-31"

# 价格数据目录
PRICE_DATA_DIR = os.path.join(DATA_INPUT_DIR, "price")
DIVIDEND_DATA_DIR = os.path.join(DATA_INPUT_DIR, "dividend")
DIVIDEND_DATA_FILE = os.path.join(DIVIDEND_DATA_DIR, "fhps_all.csv")
# declared: 预案公告日 + 最终金额；paid: 除权日已派息；final_known: 最终公告日已知
DIVIDEND_MODE = "declared"
# 财务数据目录
FINANCIAL_DATA_DIR = os.path.join(DATA_INPUT_DIR, "financial")
# 股票池目录
STOCK_POOL_DIR = os.path.join(DATA_INPUT_DIR, "stock_pool")

# 输出目录
HOLDINGS_DIR = os.path.join(DATA_OUTPUT_DIR, "holdings")
TRADES_DIR = os.path.join(DATA_OUTPUT_DIR, "trades")
PERFORMANCE_DIR = os.path.join(DATA_OUTPUT_DIR, "performance")
CHARTS_DIR = os.path.join(DATA_OUTPUT_DIR, "charts")


# ============== 回测全局参数 ==============
INITIAL_CAPITAL = 1_000_000  # 初始资金（元）
START_DATE = "2015-01-01"   # 回测起始日期
END_DATE = None              # 回测结束日期（None表示使用最新交易日）
RISK_FREE_RATE = 0.02        # 无风险利率（用于夏普比率）


# ============== 选股参数 ==============
# Step 2 估值过滤使用的指标（支持任意组合: ["pe"], ["pe","pb"], ["pe","pb","pr"] 等）
FILTER_INDICATORS = ["pe", "pb", "pr"]  # 默认三者 AND 过滤

# 分位数阈值
PE_THRESHOLD = 0.25          # PE分位数阈值（保留最低25%）
PB_THRESHOLD = 0.25          # PB分位数阈值（保留最低25%）
PR_THRESHOLD = 0.25          # PR分位数阈值（保留最低25%）
ROE_THRESHOLD = 0.75

# 盈利异常过滤（可选）：当前 EPS_TTM 相对过去最多 5 年年度 EPS 中位数的倍数
# 用于排除疫情/景气峰值业绩股（如 2021-2022 的英科医疗）
EXCLUDE_EARNINGS_OUTLIERS = False
EARNINGS_RATIO_MIN = 0.5
EARNINGS_RATIO_MAX = 2.0

# ROE 峰值过滤：当前 ROE_TTM / 过去 5 年年度 ROE 中位数
EXCLUDE_ROE_OUTLIERS = False
ROE_RATIO_MAX = 1.5

# 价格先崩过滤：当年 1-4 月跌幅超过阈值
EXCLUDE_PRICE_CRASH = False
PRICE_CRASH_SOFT = False
PRICE_CRASH_THRESHOLD = -0.20         # ROE分位数阈值（保留最高75%分位以上）

# 分位阈值处理
# 启用后分别裁掉各指标的不利尾部，再计算分位阈值：
# PE/PB/PR 去掉最低 1%，ROE 去掉最高 1%；股票本身不会被删除。
WINSORIZE_ENABLED = True     # 兼容旧参数名；实际控制分位阈值裁尾
THRESHOLD_TRIM_RATIO = 0.01  # 每条指标阈值计算的单边裁尾比例
WINSORIZE_LOWER = 0.01       # 保留给其他分析脚本的标准 winsorization
WINSORIZE_UPPER = 0.99       # 保留给其他分析脚本的标准 winsorization

# 新股排除
NEW_STOCK_EXCLUDE_DAYS = 120  # 排除上市不足120天的股票
MAX_POSITIONS = 5             # 最大持仓股票数量


# ============== 调仓参数 ==============
REBALANCE_FREQUENCY = "weekly"   # 调仓频率: "weekly", "monthly", or "quarterly"
MIN_FULL_POSITION_STOCKS = 5  # N>=5时满仓，N<5启用集中度控制
MAX_SINGLE_POSITION = 0.20    # 单股最大仓位（20%）
LOT_SIZE = 100                # 每手股数（A股100股/手）


# ============== 交易成本参数 ==============
COMMISSION_RATE = 0.0003      # 佣金率（0.03%）
COMMISSION_MIN = 5            # 最低佣金（元）
STAMP_TAX_RATE = 0.001        # 印花税率（卖出0.1%）

# ============== 红利税（A股差别化个人所得税） ==============
# 分红时先不扣；卖出（换股）时按持股期限结算：
#   <= 1 个月        20%
#   1 个月 ~ 1 年    10%
#   > 1 年           0%
# 只对“被卖出的股份”对应的、持有期间收到的分红征税；
# 同一只股票保留/加仓不卖出，不触发红利税。
DIVIDEND_TAX_ENABLED = True
DIVIDEND_TAX_SHORT_RATE = 0.20
DIVIDEND_TAX_MEDIUM_RATE = 0.10
DIVIDEND_TAX_LONG_RATE = 0.0
SLIPPAGE_RATE = 0.001         # 滑点率（0.1%，买入加价、卖出减价）


# ============== 止损参数 ==============
STOP_LOSS_ENABLED = False       # 是否启用止损
STOP_LOSS_HALF_DRAWDOWN = 0.15  # 回撤15%，减半仓位
STOP_LOSS_FULL_DRAWDOWN = 0.25  # 回撤25%，清仓离场


# ============== 涨跌停参数 ==============
LIMIT_TOLERANCE = 0.001       # 涨跌停判断容差（0.1%）
DEFAULT_LIMIT_RATIO = 0.10    # 默认涨跌幅（10%）

# 涨跌幅规则映射表
# 格式: (代码前缀列表, 涨跌幅, 开始日期, 结束日期)
# None表示全期适用
LIMIT_RATIO_RULES = [
    # 主板（上海）
    (["600", "601", "603", "605"], 0.10, None, None),
    # 主板（深圳）
    (["000", "001", "002", "003"], 0.10, None, None),
    # 科创板（20%，全期）
    (["688"], 0.20, None, None),
    # 创业板（10%，2020-08-23及之前）
    (["300", "301", "302"], 0.10, None, "2020-08-23"),
    # 创业板（20%，2020-08-24及之后）
    (["300", "301", "302"], 0.20, "2020-08-24", None),
    # 北交所（30%，全期）
    (["830", "831", "832", "833", "834", "835", "836", "837", "838", "839",
      "870", "871", "872", "873", "874", "875", "876", "877", "878", "879",
      "920"], 0.30, None, None),
]


# ============== 股票池配置 ==============
STOCK_POOLS = [
    "hs300",       # 沪深300
    "zz500",       # 中证500
    "hongli",      # 红利
    "honglidibo",  # 红利低波
    "gz100",       # 国证价值100（980081，历史命名保留）
    "gx100",       # 国信价值100（931052）
    "gzfc",        # 国证自由现金流
    "zzfc",        # 中证自由现金流
]

# 现有股票池文件映射（使用data/input/下的现有文件）
# 每个池子对应多个文件：历史各期清单 + 最新一期，回测时取并集，
# 这样被调出指数的股票仍保留在池子里，避免幸存者偏差。
EXISTING_STOCK_POOL_FILES = {
    "hs300": [
        os.path.join(BASE_DIR, "data", "input", "hs300_list_20251213.csv"),
        os.path.join(BASE_DIR, "data", "input", "hs300_list_20261030.csv"),
        os.path.join(BASE_DIR, "data", "input", "hs300_list_20261218.csv"),
    ],
    "zz500": [
        os.path.join(BASE_DIR, "data", "input", "zz500_list_20251216.csv"),
        os.path.join(BASE_DIR, "data", "input", "zz500_list_20261030.csv"),
        os.path.join(BASE_DIR, "data", "input", "zz500_list_20261218.csv"),
    ],
    "hongli": [
        os.path.join(BASE_DIR, "data", "input", "hongli_list_20251213.csv"),
        os.path.join(BASE_DIR, "data", "input", "hongli_list_20260930.csv"),
        os.path.join(BASE_DIR, "data", "input", "hongli_list_20261218.csv"),
    ],
    "honglidibo": [
        os.path.join(BASE_DIR, "data", "input", "honglidibo_list_20251213.csv"),
        os.path.join(BASE_DIR, "data", "input", "honglidibo_list_20260930.csv"),
        os.path.join(BASE_DIR, "data", "input", "honglidibo_list_20261218.csv"),
    ],
    "gz100": [
        os.path.join(BASE_DIR, "data", "input", "gz100_list_20260227.csv"),
        os.path.join(BASE_DIR, "data", "input", "gz100_list_20261030.csv"),
        os.path.join(BASE_DIR, "data", "input", "gz100_list_20261130.csv"),
    ],
    "gx100": [
        os.path.join(BASE_DIR, "data", "input", "gx100_list_20261130.csv"),
        os.path.join(BASE_DIR, "data", "input", "gx100_list_20261218.csv"),
    ],
    "gzfc": [
        os.path.join(BASE_DIR, "data", "input", "gzfc_list_20260227.csv"),
        os.path.join(BASE_DIR, "data", "input", "gzfc_list_20261030.csv"),
        os.path.join(BASE_DIR, "data", "input", "gzfc_list_20261130.csv"),
    ],
    "zzfc": [
        os.path.join(BASE_DIR, "data", "input", "zzfc_list_20260316.csv"),
        os.path.join(BASE_DIR, "data", "input", "zzfc_list_20260930.csv"),
        os.path.join(BASE_DIR, "data", "input", "zzfc_list_20261218.csv"),
    ],
}

# True: 每个池子只用最新一期清单（= 当前成分股，存在幸存者偏差，适合"看看按当下
#       指数成分选股会怎样"）
# False: 合并历史各期清单（默认，避免幸存者偏差）
# 命令行可用 --latest_pools_only 临时打开。
STOCK_POOL_LATEST_ONLY = False


# ============== 财报披露延迟规则 ==============
# 根据报告期月份判断可用日期
REPORT_AVAILABLE_MONTHS = {
    3: 1,   # 一季报：报告期+1个月（4月底可用）
    6: 2,   # 半年报：报告期+2个月（8月底可用）
    9: 1,   # 三季报：报告期+1个月（10月底可用）
    12: 4,  # 年报：报告期+4个月（次年4月底可用）
}


# ============== 辅助函数 ==============
def get_limit_ratio(stock_code: str, trade_date: str) -> float:
    """
    根据股票代码和交易日期获取涨跌幅限制

    Args:
        stock_code: 股票代码（如 600519）
        trade_date: 交易日期（如 2024-01-15）

    Returns:
        涨跌幅比例（如 0.10 表示10%）
    """
    prefix = stock_code[:3]
    trade_dt = datetime.strptime(trade_date, "%Y-%m-%d") if isinstance(trade_date, str) else trade_dt

    # 查找匹配规则
    for prefixes, ratio, start, end in LIMIT_RATIO_RULES:
        if prefix in prefixes:
            # 检查日期范围
            if start is None or trade_dt >= datetime.strptime(start, "%Y-%m-%d"):
                if end is None or trade_dt <= datetime.strptime(end, "%Y-%m-%d"):
                    return ratio

    # 默认返回10%
    return DEFAULT_LIMIT_RATIO


def ensure_dirs():
    """确保所有必要目录存在"""
    dirs = [
        PRICE_DATA_DIR, FINANCIAL_DATA_DIR, STOCK_POOL_DIR,
        HOLDINGS_DIR, TRADES_DIR, PERFORMANCE_DIR, CHARTS_DIR
    ]
    for d in dirs:
        os.makedirs(d, exist_ok=True)


if __name__ == "__main__":
    # 测试配置模块
    ensure_dirs()

    # 测试涨跌幅获取
    print(f"600519 在 2020-08-20 涨跌幅: {get_limit_ratio('600519', '2020-08-20')}")
    print(f"300001 在 2020-08-20 涨跌幅: {get_limit_ratio('300001', '2020-08-20')}")
    print(f"300001 在 2020-08-24 涨跌幅: {get_limit_ratio('300001', '2020-08-24')}")
    print(f"688001 在 2024-01-15 涨跌幅: {get_limit_ratio('688001', '2024-01-15')}")
