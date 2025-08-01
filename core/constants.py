"""
WHAD Constants - Centralized configuration values
"""

from colorama import Fore, Style
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
import random

# --- Global Application Constants ---
DEFAULT_MAX_WORKERS = 15  # Increased from 10 to 15
DEFAULT_MAX_RETRIES = 3
DEFAULT_TIMEOUT = 300  # Increased to 5 minutes to prevent timeouts
DEFAULT_DELAY_BETWEEN_PAGES = 0.3  # Reduced from 0.8 to 0.3 for faster pagination

# --- API Configuration ---
def generate_device_id_fetcher():
    """Generate a random device ID for API requests"""
    return f"{random.randint(1000000, 9999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"

def generate_device_id_analyzer() -> str:
    """Generate a random device ID for analysis requests"""
    return f"{random.randint(1000000, 9999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"

COMMON_HEADERS_FETCHER = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://gmgn.ai/",
    "Origin": "https://gmgn.ai",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# --- Token Discovery Configuration ---
COMMON_PARAMS_FETCHER_BASE = {
    "device_id": generate_device_id_fetcher(),
    "client_id": "gmgn_web_2025.0413.163956",
    "from_app": "gmgn",
    "app_ver": "2025.0413.163956",
    "tz_name": "Asia/Calcutta",
    "tz_offset": "19800",
    "app_lang": "en",
    "limit": "50"
}

TOKEN_PARAMS_FETCHER = {
    **COMMON_PARAMS_FETCHER_BASE,
    "orderby": "swaps",
    "direction": "desc",
    "filters[]": ["renounced", "frozen", "not_wash_trading"]
}

TRADER_PARAMS_FETCHER = {
    **COMMON_PARAMS_FETCHER_BASE,
    "orderby": "realized_profit",
    "direction": "desc",
    "limit": "20"
}

HOLDER_PARAMS_FETCHER = {
    **COMMON_PARAMS_FETCHER_BASE,
    "cost": "20",
    "orderby": "amount_percentage",
    "direction": "desc",
    "limit": "20"
}

TOKEN_ENDPOINTS_FETCHER = [
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/1h",
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/6h",
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/24h",
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/1m"
]

TRADER_URL_TEMPLATE = "https://gmgn.ai/vas/api/v1/token_traders/sol/{contract_address}"
HOLDER_URL_TEMPLATE = "https://gmgn.ai/vas/api/v1/token_holders/sol/{contract_address}"

# --- Excel Style Definitions ---
EXCEL_HEADER_FILL = PatternFill(start_color="7FB3D5", end_color="7FB3D5", fill_type="solid")
EXCEL_SUBHEADER_FILL = PatternFill(start_color="85C1E9", end_color="85C1E9", fill_type="solid")
EXCEL_GREEN_FILL_LIGHT = PatternFill(start_color="E8F8F5", end_color="E8F8F5", fill_type="solid")
EXCEL_GREEN_FILL_MEDIUM = PatternFill(start_color="D5F5E3", end_color="D5F5E3", fill_type="solid")
EXCEL_GREEN_FILL_STRONG = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
EXCEL_RED_FILL_LIGHT = PatternFill(start_color="FFEBEE", end_color="FFEBEE", fill_type="solid")
EXCEL_RED_FILL_MEDIUM = PatternFill(start_color="FADBD8", end_color="FADBD8", fill_type="solid")
EXCEL_RED_FILL_STRONG = PatternFill(start_color="FFCDD2", end_color="FFCDD2", fill_type="solid")
EXCEL_YELLOW_FILL_LIGHT = PatternFill(start_color="FEF9E7", end_color="FEF9E7", fill_type="solid")
EXCEL_YELLOW_FILL_BRIGHT = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
EXCEL_ORANGE_FILL_LIGHT = PatternFill(start_color="FDEBD0", end_color="FDEBD0", fill_type="solid")
EXCEL_ROW_FILL_EVEN = PatternFill(start_color="F8F9FA", end_color="F8F9FA", fill_type="solid")
EXCEL_ROW_FILL_ODD = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

EXCEL_FONT_WHITE_BOLD_DEFAULT = Font(name='Calibri', size=11, bold=True, color="FFFFFF")
EXCEL_FONT_WHITE_BOLD_LARGE = Font(name='Calibri', size=12, bold=True, color="FFFFFF")
EXCEL_FONT_DARK_BOLD_DEFAULT = Font(name='Calibri', size=11, bold=True, color="2C3E50")
EXCEL_FONT_BLACK_NORMAL_DEFAULT = Font(name='Calibri', size=11, bold=False, color="000000")
EXCEL_FONT_BLACK_BOLD_DEFAULT = Font(name='Calibri', size=11, bold=True, color="000000")
EXCEL_FONT_GREEN_BOLD_DARK = Font(name='Calibri', size=11, bold=True, color="006100")
EXCEL_FONT_RED_BOLD_DARK = Font(name='Calibri', size=11, bold=True, color="9C0006")
EXCEL_FONT_ORANGE_BOLD_DARK = Font(name='Calibri', size=11, bold=True, color="9C5700")

EXCEL_ALIGN_CENTER_CENTER_WRAP = Alignment(horizontal="center", vertical="center", wrap_text=True)
EXCEL_ALIGN_LEFT_CENTER_WRAP = Alignment(horizontal="left", vertical="center", wrap_text=True)
EXCEL_ALIGN_RIGHT_CENTER_NOWRAP = Alignment(horizontal="right", vertical="center", wrap_text=False)
EXCEL_ALIGN_CENTER_CENTER_NOWRAP = Alignment(horizontal="center", vertical="center", wrap_text=False)
EXCEL_ALIGN_LEFT_CENTER_NOWRAP = Alignment(horizontal="left", vertical="center", wrap_text=False)

EXCEL_BORDER_THIN_ALL_SIDES = Border(
    left=Side(style='thin', color="D0D0D0"),
    right=Side(style='thin', color="D0D0D0"),
    top=Side(style='thin', color="D0D0D0"),
    bottom=Side(style='thin', color="D0D0D0")
)

# --- Column Mappings ---
COLUMN_MAPPING_EXCEL = {
    'wallet_address': 'Wallet Address',
    'time_period': 'Time Period',
    'analysis_date': 'Analysis Date',
    'total_tokens_traded': 'Positions',
    'winning_trades': 'Wins',
    'losing_trades': 'Losses',
    'winrate': 'Winrate (%)',
    'total_investment': 'Investment ($)',
    'total_return': 'Return ($)',
    'overall_roi': 'ROI (%)',
    'avg_trade_roi': 'Avg ROI (%)',
    'median_trade_roi': 'Median ROI (%)',
    'roi_p10': 'ROI P10 (%)',
    'roi_p25': 'ROI P25 (%)',
    'roi_p50': 'ROI P50 (%)',
    'roi_p75': 'ROI P75 (%)',
    'roi_p90': 'ROI P90 (%)',
    'roi_p95': 'ROI P95 (%)',
    'profit_p10_usd': 'P/L P10 ($)',
    'profit_p25_usd': 'P/L P25 ($)',
    'profit_p50_usd': 'P/L P50 ($)',
    'profit_p75_usd': 'P/L P75 ($)',
    'profit_p90_usd': 'P/L P90 ($)',
    'profit_p95_usd': 'P/L P95 ($)',
    'avg_hold_time_mins': 'Avg Hold (min)',
    'median_hold_time_mins': 'Median Hold (min)',
    'avg_liquidity': 'Avg Liquidity ($)',
    'total_buys': 'Buy TXs',
    'total_sells': 'Sell TXs',
    'sells_buys_ratio': 'Sell/Buy Ratio',
    'median_market_cap': 'Entry MCAP ($)',
    'max_winning_streak': 'Win Streak',
    'max_losing_streak': 'Loss Streak',
    'last_trade': 'Last Activity',
    'copyability_score': 'Copy Score',
    'profile_label': 'Type',
    'risk_label': 'Risk',
    'activity_label': 'Activity',
    'warnings': 'Warnings',
    'total_realized_pnl_usd': 'Realized P/L ($)',
    'total_unrealized_pnl_usd': 'Unrealized P/L ($)',
    'net_pnl_sum_components_usd': 'Net P/L ($)',
    'num_open_positions': 'Open Positions'
}

TRADES_COLUMNS_EXCEL = [
    'status', 'symbol', 'name', 'contract_address',
    'num_buys_30d', 'num_sells_30d',
    'history_bought_cost_total', 'current_value_plus_sold_income',
    'position_pnl_roi_percent', 'position_pnl_usd',
    'avg_buy_price', 'current_or_avg_sell_price',
    'tokens_bought_total', 'tokens_sold_total',
    'first_buy_time', 'last_activity_or_sell_time',
    'hold_time_minutes_current_or_final', 'hold_time_readable',
    'entry_market_cap', 'exit_or_current_market_cap',
    'first_entry_market_cap', 'last_exit_market_cap',
    'roundtrip_ath_market_cap', 'roundtrip_missed_profit_percent', 'actual_missed_profit_percent'
]

TRADES_DISPLAY_NAMES_EXCEL = {
    'status': 'Status',
    'symbol': 'Token',
    'name': 'Name',
    'contract_address': 'Contract',
    'num_buys_30d': 'Buys',
    'num_sells_30d': 'Sells',
    'history_bought_cost_total': 'Buy Cost ($)',
    'current_value_plus_sold_income': 'Total Value ($)',
    'position_pnl_roi_percent': 'ROI (%)',
    'position_pnl_usd': 'P/L ($)',
    'avg_buy_price': 'Buy Price',
    'current_or_avg_sell_price': 'Sell/Current Price',
    'tokens_bought_total': 'Bought',
    'tokens_sold_total': 'Sold',
    'first_buy_time': 'First Buy',
    'last_activity_or_sell_time': 'Last Activity',
    'hold_time_minutes_current_or_final': 'Hold (min)',
    'hold_time_readable': 'Hold Time',
    'entry_market_cap': 'Avg Entry MC',
    'exit_or_current_market_cap': 'Avg Sell MC',
    'first_entry_market_cap': 'First Entry MC',
    'last_exit_market_cap': 'Last Exit MC',
    'roundtrip_ath_market_cap': 'ATH MCAP',
    'roundtrip_missed_profit_percent': 'MAX Potential (%)',
    'actual_missed_profit_percent': 'Actual Missed Profit (%)'
}

OPEN_POSITIONS_COLUMNS_EXCEL = [
    'symbol', 'name', 'contract_address', 'amount_held', 'cost_basis_usd', 'avg_buy_price_open',
    'current_value_usd', 'unrealized_pnl_usd_open', 'unrealized_roi_percent_open',
    'last_active_at'
]

OPEN_POSITIONS_DISPLAY_NAMES_EXCEL = {
    'symbol': 'Token',
    'name': 'Name',
    'contract_address': 'Contract',
    'amount_held': 'Amount',
    'cost_basis_usd': 'Cost ($)',
    'avg_buy_price_open': 'Buy Price',
    'current_value_usd': 'Value ($)',
    'unrealized_pnl_usd_open': 'P/L ($)',
    'unrealized_roi_percent_open': 'ROI (%)',
    'last_active_at': 'Last Active'
}

# --- Enhanced Scoring System Constants ---
RECENCY_WEIGHTS = {
    "7d": 1.5,
    "14d": 1.2,
    "30d": 1.0,
    "max": 0.8
}

DEFAULT_RECENCY_WEIGHT = 1.0

MARKET_CYCLE_WEIGHTS = {
    "pre_hype": 1.3,
    "hype": 1.0,
    "post_hype": 1.2,
    "accumulation": 1.1
}

# --- Default Values ---
DEFAULT_WEBHOOK_CONFIG = {
    "webhooks": [
        {
            "name": "Main Channel",
            "url": "YOUR_WEBHOOK_URL_HERE",
            "enabled": True,
            "filters": {
                "overall_roi": {"enabled": True, "min": 20, "max": None},
                "winrate": {"enabled": True, "min": 60, "max": None},
                "total_tokens_traded": {"enabled": True, "min": 5, "max": None}
            }
        }
    ]
} 