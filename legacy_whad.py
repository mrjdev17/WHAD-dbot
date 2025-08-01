"""
WHAD Common Module - Shared functionality for wallet analysis
Contains all common functions, classes, and constants used by the web application
"""

import json
import time
import random
import sys
import re
import math
from datetime import datetime, timedelta, timezone as dt_timezone
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass, field
from enum import Enum
import os
import asyncio
from io import BytesIO
import ssl
import certifi

os.environ['SSL_CERT_FILE'] = certifi.where()

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter

from curl_cffi.requests import Session, BrowserType, RequestsError
from curl_cffi.curl import CurlError
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from colorama import Fore, Style, init

init(autoreset=True)

# Enhanced TP service will be imported lazily to avoid circular imports
USE_ENHANCED_TP = True  # Set to True to attempt using enhanced TP
enhanced_tp_service = None  # Will be initialized on first use

# --- Logging Configuration ---
LOG_LEVEL_INFO = Fore.GREEN
LOG_LEVEL_DEBUG = Fore.CYAN
LOG_LEVEL_VERBOSE = Fore.LIGHTBLACK_EX
LOG_LEVEL_WARN = Fore.YELLOW
LOG_LEVEL_ERROR = Fore.RED
LOG_BRIGHT = Style.BRIGHT
LOG_RESET = Style.RESET_ALL

WALLET_ANALYSIS_VERBOSE = False  # Disabled by default for cleaner output

def log_info(message): 
    # Filter out overly verbose messages for cleaner output
    skip_phrases = ["Fetching data", "Fetched", "Using Enhanced Scoring", "Calculating metrics"]
    if not any(phrase in message for phrase in skip_phrases):
        print(f"{LOG_LEVEL_INFO}✓ {message}{LOG_RESET}")

def log_debug(message): 
    if WALLET_ANALYSIS_VERBOSE:
        print(f"{LOG_LEVEL_DEBUG}🔧 {message}{LOG_RESET}")

def log_verbose(message):
    if WALLET_ANALYSIS_VERBOSE: 
        print(f"{LOG_LEVEL_VERBOSE}📝 {message}{LOG_RESET}")

def log_warn(message): 
    print(f"{LOG_LEVEL_WARN}⚠️  {message}{LOG_RESET}")

def log_error(message): 
    print(f"{LOG_LEVEL_ERROR}{LOG_BRIGHT}❌ {message}{LOG_RESET}")

# --- Import Roundtripped ATH Analyzer ---
try:
    from legacy.ath_analyzer import RoundtripATHAnalyzer, format_market_cap_display
    ROUNDTRIP_ATH_AVAILABLE = True
    # Test instantiation to ensure it works
    test_analyzer = RoundtripATHAnalyzer()
except ImportError as e:
    ROUNDTRIP_ATH_AVAILABLE = False
    import traceback
    traceback.print_exc()
except Exception as e:
    ROUNDTRIP_ATH_AVAILABLE = False
    import traceback
    traceback.print_exc()
    
    # Fallback function for format_market_cap_display
    def format_market_cap_display(market_cap: float) -> str:
        """Fallback function to format market cap display"""
        if market_cap <= 0:
            return "N/A"
        
        if market_cap >= 1_000_000_000:
            return f"${market_cap / 1_000_000_000:.2f}B"
        elif market_cap >= 1_000_000:
            return f"${market_cap / 1_000_000:.2f}M"
        elif market_cap >= 1_000:
            return f"${market_cap / 1_000:.2f}K"
        else:
            return f"${market_cap:.2f}"

# --- JSON Parsing Configuration ---
try:
    import orjson
    use_orjson = True
    def parse_json(data): return orjson.loads(data)
    def dumps_json(data): return orjson.dumps(data).decode('utf-8')
except ImportError:
    import json as default_json
    use_orjson = False
    def parse_json(data): return default_json.loads(data)
    def dumps_json(data): return default_json.dumps(data)

# --- Global Constants ---
def generate_device_id_fetcher():
    return f"{random.randint(1000000, 9999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"

def generate_device_id_analyzer() -> str:
    return f"{random.randint(1000000, 9999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"

COMMON_HEADERS_FETCHER = {
    "Accept": "application/json", "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://gmgn.ai/", "Origin": "https://gmgn.ai",
    "Sec-Fetch-Dest": "empty", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# Log initialization status of modules
if USE_ENHANCED_TP:
    log_info(f"✓ Enhanced TP service enabled (will load on first use)")
else:
    log_warn(f"❌ Enhanced TP service disabled")

if ROUNDTRIP_ATH_AVAILABLE:
    log_info("✓ Roundtripped ATH analysis enabled")
else:
    log_warn("❌ Roundtripped ATH analysis disabled")

if use_orjson:
    log_info("✓ Using orjson for faster JSON parsing")
else:
    log_warn("⚠ Using standard json library (slower)")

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
    left=Side(style='thin', color="D0D0D0"), right=Side(style='thin', color="D0D0D0"),
    top=Side(style='thin', color="D0D0D0"), bottom=Side(style='thin', color="D0D0D0")
)

# --- Column Mappings ---
COLUMN_MAPPING_EXCEL = {
    'wallet_address': 'Wallet Address', 'time_period': 'Time Period', 'analysis_date': 'Analysis Date',
    'total_tokens_traded': 'Positions', 'winning_trades': 'Wins', 'losing_trades': 'Losses',
    'winrate': 'Winrate (%)', 'total_investment': 'Investment ($)', 'total_return': 'Return ($)',
    'overall_roi': 'ROI (%)', 'avg_trade_roi': 'Avg ROI (%)', 'median_trade_roi': 'Median ROI (%)',
    'roi_p10': 'ROI P10 (%)', 'roi_p25': 'ROI P25 (%)', 'roi_p50': 'ROI P50 (%)',
    'roi_p75': 'ROI P75 (%)', 'roi_p90': 'ROI P90 (%)', 'roi_p95': 'ROI P95 (%)',
    'profit_p10_usd': 'P/L P10 ($)', 'profit_p25_usd': 'P/L P25 ($)',
    'profit_p50_usd': 'P/L P50 ($)', 'profit_p75_usd': 'P/L P75 ($)',
    'profit_p90_usd': 'P/L P90 ($)', 'profit_p95_usd': 'P/L P95 ($)',
    'avg_hold_time_mins': 'Avg Hold (min)', 'median_hold_time_mins': 'Median Hold (min)',
    'avg_liquidity': 'Avg Liquidity ($)', 'total_buys': 'Buy TXs', 'total_sells': 'Sell TXs',
    'sells_buys_ratio': 'Sell/Buy Ratio', 'median_market_cap': 'Entry MCAP ($)',
    'max_winning_streak': 'Win Streak', 'max_losing_streak': 'Loss Streak',
    'last_trade': 'Last Activity', 'copyability_score': 'Copy Score',
    'profile_label': 'Type', 'risk_label': 'Risk', 'activity_label': 'Activity', 'warnings': 'Warnings',
    'total_realized_pnl_usd': 'Realized P/L ($)',
    'total_unrealized_pnl_usd': 'Unrealized P/L ($)',
    'net_pnl_sum_components_usd': 'Net P/L ($)',
    'num_open_positions': 'Open Positions'
}

# --- Priority Column Mapping for Multi-Wallet Analysis ---
PRIORITY_COLUMN_MAPPING_EXCEL = {
    'wallet_address': 'Wallet Address',
    'copyability_score': 'Copy Score', 
    'overall_roi': 'ROI (%)',
    'median_trade_roi': 'Median ROI (%)',
    'avg_trade_roi': 'Avg ROI (%)',
    'total_realized_pnl_usd': 'Realized P/L ($)',
    'total_unrealized_pnl_usd': 'Unrealized P/L ($)',
    'net_pnl_sum_components_usd': 'Net P/L ($)',
    'winrate': 'Winrate (%)',
    'total_tokens_traded': 'Positions',
    'winning_trades': 'Wins',
    'losing_trades': 'Losses',
    'total_investment': 'Investment ($)',
    'total_return': 'Return ($)',
    'max_winning_streak': 'Win Streak',
    'max_losing_streak': 'Loss Streak',
    'time_period': 'Time Period',
    'last_trade': 'Last Activity',
    'median_market_cap': 'Entry MCAP ($)',
    'avg_hold_time_mins': 'Avg Hold (min)',
    'median_hold_time_mins': 'Median Hold (min)',
    'sells_buys_ratio': 'Sell/Buy Ratio',
    'num_open_positions': 'Open Positions',
    'activity_label': 'Activity',
    'profile_label': 'Type',
    'risk_label': 'Risk',
    'analysis_date': 'Analysis Date',
    'warnings': 'Warnings',
    'avg_missed_profit': 'Missed Profit Avg (%)',
    'median_missed_profit': 'Missed Profit Median (%)',
    'trader_profile': 'Trader Profile',
    'strategy_recommendation': 'TP Strategy',
    # --- Dynamic TP levels (Aggressive) ---
    'dynamic_tp1': 'Dyn TP1',
    'dynamic_tp2': 'Dyn TP2',
    'dynamic_tp3': 'Dyn TP3',
    'dynamic_tp4': 'Dyn TP4',
    'dynamic_tp5': 'Dyn TP5',
    'dynamic_tp6': 'Dyn TP6',
    'moonbag_dynamic': 'Dyn Moonbag (%)',
    # --- Conservative TP levels (Secure) ---
    'conservative_tp1': 'Cons TP1',
    'conservative_tp2': 'Cons TP2',
    'conservative_tp3': 'Cons TP3',
    'conservative_tp4': 'Cons TP4',
    'conservative_tp5': 'Cons TP5',
    'conservative_tp6': 'Cons TP6',
    'moonbag_conservative': 'Cons Moonbag (%)',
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
    'roundtrip_ath_market_cap', 'roundtrip_missed_profit_percent',
    'actual_missed_profit_percent'
]

TRADES_DISPLAY_NAMES_EXCEL = {
    'status': 'Status', 'symbol': 'Token', 'name': 'Name', 'contract_address': 'Contract',
    'num_buys_30d': 'Buys', 'num_sells_30d': 'Sells',
    'history_bought_cost_total': 'Buy Cost ($)',
    'current_value_plus_sold_income': 'Total Value ($)',
    'position_pnl_roi_percent': 'ROI (%)', 'position_pnl_usd': 'P/L ($)',
    'avg_buy_price': 'Buy Price', 'current_or_avg_sell_price': 'Sell/Current Price',
    'tokens_bought_total': 'Bought', 'tokens_sold_total': 'Sold',
    'first_buy_time': 'First Buy', 'last_activity_or_sell_time': 'Last Activity',
    'hold_time_minutes_current_or_final': 'Hold (min)', 'hold_time_readable': 'Hold Time',
    'entry_market_cap': 'Avg Entry MC', 'exit_or_current_market_cap': 'Avg Sell MC',
    'first_entry_market_cap': 'First Entry MC', 'last_exit_market_cap': 'Last Exit MC',
    'roundtrip_ath_market_cap': 'ATH MCAP', 'roundtrip_missed_profit_percent': 'MAX Potential (%)',
    'actual_missed_profit_percent': 'Actual Missed (%)'
}

OPEN_POSITIONS_COLUMNS_EXCEL = [
    'symbol', 'name', 'contract_address', 'amount_held', 'cost_basis_usd', 'avg_buy_price_open',
    'current_value_usd', 'unrealized_pnl_usd_open', 'unrealized_roi_percent_open',
    'last_active_at'
]

OPEN_POSITIONS_DISPLAY_NAMES_EXCEL = {
    'symbol': 'Token', 'name': 'Name', 'contract_address': 'Contract',
    'amount_held': 'Amount', 'cost_basis_usd': 'Cost ($)', 'avg_buy_price_open': 'Buy Price',
    'current_value_usd': 'Value ($)', 'unrealized_pnl_usd_open': 'P/L ($)',
    'unrealized_roi_percent_open': 'ROI (%)',
    'last_active_at': 'Last Active'
}

# --- Enhanced Scoring System ---
RECENCY_WEIGHTS = {"7d": 1.5, "14d": 1.2, "30d": 1.0, "max": 0.8}
DEFAULT_RECENCY_WEIGHT = 1.0
MARKET_CYCLE_WEIGHTS = {
    "pre_hype": 1.3, "hype": 1.0, "post_hype": 1.2, "accumulation": 1.1
}

@dataclass
class WalletScore:
    total_score: float
    alpha_score: float
    authenticity_score: float
    consistency_score: float
    timing_score: float
    risk_score: float
    confidence_interval: Tuple[float, float]
    classification: str
    explanation: Dict[str, str]
    warnings: List[str]
    signal_strength: float

class WalletClassification(Enum):
    DEGEN_ALPHA_FARMER = "Alpha Farmer"
    EARLY_SIGNAL_HUNTER = "Signal Hunter"
    CONSISTENT_PERFORMER = "Consistent Performer"
    MOMENTUM_CHASER = "Momentum Chaser"
    NOISE_TRADER = "Noise Trader"
    PROBABLE_BOT = "Probable Bot"
    INSIDER_SUSPICIOUS = "Insider Suspicious"
    PORTFOLIO_HOLDER = "Portfolio Holder"
    INACTIVE = "Inactive"

class EnhancedWalletScorer:
    def __init__(self, market_cycle: str = "hype"):
        self.market_cycle = market_cycle
        self.cycle_weight = MARKET_CYCLE_WEIGHTS.get(market_cycle, 1.0)

    def _parse_time_ago(self, time_str: Optional[str]) -> float:
        if not isinstance(time_str, str) or time_str == "N/A" or not time_str:
            return -1.0
        try:
            parts = time_str.lower().split(" ")
            if len(parts) >= 2:
                value = float(parts[0])
                unit = parts[1]
                if "min" in unit: return value / 60.0
                elif "hr" in unit or "hour" in unit: return value
                elif "day" in unit: return value * 24.0
                elif "week" in unit: return value * 168.0
            return -1.0
        except:
            return -1.0

    def _extract_metrics(self, analysis_dict: Dict) -> Dict:
        metrics = {}
        def get_metric(key: str, default_value=0.0):
            val = analysis_dict.get(key)
            if val is None: return default_value
            if isinstance(val, (int, float)): return float(val)
            if isinstance(val, str):
                if val.lower() == "n/a" or not val: return default_value
                try: return float(val.replace('%', '').replace('$', '').replace(',', ''))
                except ValueError: return default_value
            return default_value

        for k in ['winrate', 'overall_roi', 'median_trade_roi', 'avg_hold_time_mins', 'median_market_cap', 'sells_buys_ratio', 'roi_p75', 'roi_p25', 'roi_p90', 'roi_p10']:
            metrics[k] = get_metric(k)
        for k_int in ['total_tokens_traded', 'max_winning_streak', 'max_losing_streak', 'num_open_positions']:
            metrics[k_int] = int(get_metric(k_int, 0))
        for k_enh, def_val in [
            ('avg_entry_market_cap', metrics['median_market_cap']), ('avg_exit_market_cap', 0), ('early_entry_rate', 0),
            ('peak_timing_accuracy', 0), ('unique_token_discovery', 0), ('avg_slippage_impact', 5), ('dex_diversity', 1),
            ('volume_concentration', 50), ('trade_interval_variance', 1.0), ('round_number_frequency', 0),
            ('gas_optimization_score', 50), ('mev_interaction_frequency', 0), ('follower_copy_rate', 0),
            ('influencer_correlation', 50), ('dev_wallet_interactions', 0), ('bridge_usage_frequency', 0),
            ('pre_announcement_trades', 0), ('low_liquidity_performance', 0), ('market_correlation', 50)
        ]:
            metrics[k_enh] = get_metric(k_enh, def_val)
        metrics['last_trade_hours_ago'] = self._parse_time_ago(analysis_dict.get('last_trade'))
        return metrics

    def _calculate_alpha_score(self, metrics: Dict) -> float:
        if metrics['total_tokens_traded'] == 0 and metrics['num_open_positions'] == 0: return 0.0
        alpha_score, roi_score, early_entry_score, discovery_score, timing_accuracy_score = 0.0, 0.0, 0.0, 0.0, 0.0
        capped_roi = min(metrics['overall_roi'], 3000)
        if capped_roi >= 1000: roi_score += 20
        elif capped_roi >= 500: roi_score += 15
        elif capped_roi >= 200: roi_score += 12
        elif capped_roi >= 100: roi_score += 8
        elif capped_roi >= 50: roi_score += 4
        elif capped_roi > 0: roi_score += 1
        if metrics['roi_p90'] >= 500: roi_score += 10
        elif metrics['roi_p90'] >= 200: roi_score += 6
        elif metrics['roi_p90'] >= 100: roi_score += 3
        if metrics['median_trade_roi'] >= 100: roi_score += 10
        elif metrics['median_trade_roi'] >= 50: roi_score += 6
        elif metrics['median_trade_roi'] >= 25: roi_score += 3
        alpha_score += min(roi_score, 40)

        if metrics['early_entry_rate'] >= 70: early_entry_score += 15
        elif metrics['early_entry_rate'] >= 50: early_entry_score += 10
        elif metrics['early_entry_rate'] >= 30: early_entry_score += 5
        if 0 < metrics['avg_entry_market_cap'] < 100000: early_entry_score += 10
        elif 0 < metrics['avg_entry_market_cap'] < 500000: early_entry_score += 7
        elif 0 < metrics['avg_entry_market_cap'] < 1000000: early_entry_score += 3
        alpha_score += min(early_entry_score, 25)

        if metrics['unique_token_discovery'] >= 80: discovery_score += 20
        elif metrics['unique_token_discovery'] >= 60: discovery_score += 15
        elif metrics['unique_token_discovery'] >= 40: discovery_score += 10
        elif metrics['unique_token_discovery'] >= 20: discovery_score += 5
        alpha_score += min(discovery_score, 20)

        if metrics['peak_timing_accuracy'] >= 70: timing_accuracy_score += 15
        elif metrics['peak_timing_accuracy'] >= 50: timing_accuracy_score += 10
        elif metrics['peak_timing_accuracy'] >= 30: timing_accuracy_score += 5
        alpha_score += min(timing_accuracy_score, 15)
        return min(100, alpha_score)

    def _calculate_authenticity_score(self, metrics: Dict, market_data: Optional[Dict] = None) -> float:
        authenticity_score = 100.0
        if metrics['total_tokens_traded'] == 0 and metrics['num_open_positions'] == 0: return 50.0
        bot_penalties, insider_penalties, authenticity_bonuses = 0.0, 0.0, 0.0

        if 0 < metrics['avg_hold_time_mins'] < 2: bot_penalties += 30
        elif 0 < metrics['avg_hold_time_mins'] < 5: bot_penalties += 15
        if metrics['round_number_frequency'] > 50: bot_penalties += 20
        elif metrics['round_number_frequency'] > 30: bot_penalties += 10
        if metrics['trade_interval_variance'] < 0.1 and metrics['total_tokens_traded'] > 5: bot_penalties += 25
        elif metrics['trade_interval_variance'] < 0.3 and metrics['total_tokens_traded'] > 5: bot_penalties += 10
        if metrics['mev_interaction_frequency'] > 30: bot_penalties += 20
        elif metrics['mev_interaction_frequency'] > 15: bot_penalties += 10
        if metrics['gas_optimization_score'] > 95: bot_penalties += 15

        if metrics['pre_announcement_trades'] > 20: insider_penalties += 40
        elif metrics['pre_announcement_trades'] > 10: insider_penalties += 20
        if metrics['dev_wallet_interactions'] > 30: insider_penalties += 25
        elif metrics['dev_wallet_interactions'] > 15: insider_penalties += 10
        if metrics['winrate'] > 85 and metrics['total_tokens_traded'] > 20 and metrics['avg_slippage_impact'] < 1: insider_penalties += 20

        if metrics['dex_diversity'] >= 5: authenticity_bonuses += 10
        elif metrics['dex_diversity'] >= 3: authenticity_bonuses += 5
        if 60 <= metrics['gas_optimization_score'] <= 85: authenticity_bonuses += 5
        if 0.5 <= metrics['trade_interval_variance'] <= 2.0: authenticity_bonuses += 10
        if metrics['influencer_correlation'] < 20: authenticity_bonuses += 10
        elif metrics['influencer_correlation'] < 40: authenticity_bonuses += 5
        return max(0, min(100, authenticity_score - bot_penalties - insider_penalties + authenticity_bonuses))

    def _calculate_consistency_score(self, metrics: Dict) -> float:
        if metrics['total_tokens_traded'] == 0: return 0.0
        consistency_score, winrate_score, streak_score, roi_dist_score, completion_score, volume_consistency = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

        if metrics['winrate'] >= 75: winrate_score += 25
        elif metrics['winrate'] >= 65: winrate_score += 20
        elif metrics['winrate'] >= 55: winrate_score += 15
        elif metrics['winrate'] >= 45: winrate_score += 10
        elif metrics['winrate'] >= 35: winrate_score += 5
        consistency_score += winrate_score

        if metrics['max_losing_streak'] == 0 and metrics['max_winning_streak'] >= metrics['total_tokens_traded'] and metrics['total_tokens_traded'] > 1: streak_score += 20
        elif metrics['max_losing_streak'] == 0 and metrics['max_winning_streak'] > 0: streak_score += 10 + min(10, metrics['max_winning_streak'])
        elif metrics['max_winning_streak'] > 0 and metrics['max_losing_streak'] > 0:
            streak_ratio = metrics['max_winning_streak'] / metrics['max_losing_streak']
            if streak_ratio >= 4: streak_score += 15
            elif streak_ratio >= 2: streak_score += 10
            elif streak_ratio >= 1: streak_score += 5
        consistency_score += min(streak_score, 20)

        if metrics['median_trade_roi'] > 20: roi_dist_score += 10
        elif metrics['median_trade_roi'] > 0: roi_dist_score += 5
        if metrics['roi_p25'] > -30: roi_dist_score += 10
        elif metrics['roi_p25'] > -50: roi_dist_score += 5
        if metrics['roi_p75'] > 100: roi_dist_score += 5
        elif metrics['roi_p75'] > 50: roi_dist_score += 3
        consistency_score += min(roi_dist_score, 25)

        if metrics['sells_buys_ratio'] >= 0.9: completion_score += 15
        elif metrics['sells_buys_ratio'] >= 0.7: completion_score += 10
        elif metrics['sells_buys_ratio'] >= 0.5: completion_score += 5
        consistency_score += min(completion_score, 15)

        if 0 < metrics['volume_concentration'] < 30: volume_consistency += 15
        elif 0 < metrics['volume_concentration'] < 50: volume_consistency += 10
        elif 0 < metrics['volume_concentration'] < 70: volume_consistency += 5
        consistency_score += min(volume_consistency, 15)
        return min(100, consistency_score)

    def _calculate_timing_score(self, metrics: Dict, market_data: Optional[Dict] = None) -> float:
        if metrics['total_tokens_traded'] == 0: return 0.0
        timing_score, entry_score, exit_score, hold_time_opt_score = 0.0, 0.0, 0.0, 0.0

        if metrics['early_entry_rate'] >= 60: entry_score += 20
        elif metrics['early_entry_rate'] >= 40: entry_score += 15
        elif metrics['early_entry_rate'] >= 25: entry_score += 10
        elif metrics['early_entry_rate'] >= 10: entry_score += 5
        if 0 < metrics['avg_entry_market_cap'] < 50000: entry_score += 20
        elif 0 < metrics['avg_entry_market_cap'] < 200000: entry_score += 15
        elif 0 < metrics['avg_entry_market_cap'] < 500000: entry_score += 10
        elif 0 < metrics['avg_entry_market_cap'] < 1000000: entry_score += 5
        timing_score += min(entry_score, 40)

        if metrics['peak_timing_accuracy'] >= 70: exit_score += 25
        elif metrics['peak_timing_accuracy'] >= 50: exit_score += 20
        elif metrics['peak_timing_accuracy'] >= 30: exit_score += 15
        elif metrics['peak_timing_accuracy'] >= 15: exit_score += 10
        elif metrics['peak_timing_accuracy'] >= 5: exit_score += 5
        if metrics['avg_exit_market_cap'] > 0 and metrics['avg_entry_market_cap'] > 0:
            mc_appreciation = metrics['avg_exit_market_cap'] / metrics['avg_entry_market_cap']
            if mc_appreciation >= 10: exit_score += 15
            elif mc_appreciation >= 5: exit_score += 10
            elif mc_appreciation >= 2: exit_score += 5
        timing_score += min(exit_score, 40)

        avg_hold_mins = metrics['avg_hold_time_mins']
        if avg_hold_mins > 0:
            if 30 <= avg_hold_mins <= 240: hold_time_opt_score += 20
            elif 15 <= avg_hold_mins <= 480: hold_time_opt_score += 15
            elif 5 <= avg_hold_mins <= 720: hold_time_opt_score += 10
            else: hold_time_opt_score += 5
        timing_score += min(hold_time_opt_score, 20)
        return min(100, timing_score)

    def _calculate_risk_score(self, metrics: Dict) -> float:
        if metrics['total_tokens_traded'] == 0: return 50.0
        risk_score, downside_protection, position_sizing_score, diversification_score, risk_adj_returns_score = 0.0, 0.0, 0.0, 0.0, 0.0

        if metrics['roi_p25'] > -20: downside_protection += 15
        elif metrics['roi_p25'] > -40: downside_protection += 10
        elif metrics['roi_p25'] > -60: downside_protection += 5
        if metrics['roi_p10'] > -50: downside_protection += 10
        elif metrics['roi_p10'] > -70: downside_protection += 5
        elif metrics['roi_p10'] > -85: downside_protection += 2
        if metrics['max_losing_streak'] <= 3: downside_protection += 5
        elif metrics['max_losing_streak'] <= 5: downside_protection += 3
        elif metrics['max_losing_streak'] <= 7: downside_protection += 1
        risk_score += min(downside_protection, 30)

        if 0 < metrics['volume_concentration'] < 20: position_sizing_score += 15
        elif 0 < metrics['volume_concentration'] < 35: position_sizing_score += 10
        elif 0 < metrics['volume_concentration'] < 50: position_sizing_score += 5
        if metrics['avg_slippage_impact'] < 2: position_sizing_score += 10
        elif metrics['avg_slippage_impact'] < 5: position_sizing_score += 6
        elif metrics['avg_slippage_impact'] < 10: position_sizing_score += 3
        risk_score += min(position_sizing_score, 25)

        if metrics['total_tokens_traded'] >= 50: diversification_score += 10
        elif metrics['total_tokens_traded'] >= 20: diversification_score += 7
        elif metrics['total_tokens_traded'] >= 10: diversification_score += 4
        elif metrics['total_tokens_traded'] >= 5: diversification_score += 2
        if metrics['dex_diversity'] >= 4: diversification_score += 10
        elif metrics['dex_diversity'] >= 3: diversification_score += 6
        elif metrics['dex_diversity'] >= 2: diversification_score += 3
        risk_score += min(diversification_score, 20)

        if metrics['overall_roi'] > 0 and metrics['roi_p25'] > -50:
            if metrics['winrate'] > 60 and metrics['median_trade_roi'] > 20: risk_adj_returns_score += 25
            elif metrics['winrate'] > 50 and metrics['median_trade_roi'] > 10: risk_adj_returns_score += 20
            elif metrics['winrate'] > 40 and metrics['median_trade_roi'] > 5: risk_adj_returns_score += 15
            elif metrics['overall_roi'] > 20: risk_adj_returns_score += 10
        risk_score += min(risk_adj_returns_score, 25)
        return min(100, risk_score)

    def _calculate_signal_strength(self, metrics: Dict, market_data: Optional[Dict] = None) -> float:
        if metrics['total_tokens_traded'] == 0: return 0.0
        signal_strength = 0.0
        signal_strength += min(metrics['follower_copy_rate'], 50)
        if metrics['unique_token_discovery'] > 50: signal_strength += 20
        elif metrics['unique_token_discovery'] > 30: signal_strength += 10
        if metrics['overall_roi'] > 200 and metrics['winrate'] > 60: signal_strength += 20
        elif metrics['overall_roi'] > 100 and metrics['winrate'] > 50: signal_strength += 10
        if metrics['early_entry_rate'] > 60: signal_strength += 10
        return min(100, signal_strength)

    def _combine_scores(self, alpha: float, authenticity: float, consistency: float, timing: float, risk: float, time_period: str) -> float:
        weights = {'alpha': 0.35, 'authenticity': 0.25, 'consistency': 0.20, 'timing': 0.15, 'risk': 0.05}
        if self.market_cycle == "pre_hype":
            weights['timing'] = min(1.0, weights['timing'] + 0.05)
            weights['risk'] = max(0.0, weights['risk'] - 0.05)
        elif self.market_cycle == "post_hype":
            weights['risk'] = min(1.0, weights['risk'] + 0.05)
            weights['alpha'] = max(0.0, weights['alpha'] - 0.05)

        current_total_weight = sum(weights.values())
        if abs(current_total_weight - 1.0) > 1e-6:
            weights = {k: v / current_total_weight for k, v in weights.items()}

        weighted_score = sum(score * weights[comp] for comp, score in zip(['alpha', 'authenticity', 'consistency', 'timing', 'risk'], [alpha, authenticity, consistency, timing, risk]))
        final_score = weighted_score * RECENCY_WEIGHTS.get(time_period, DEFAULT_RECENCY_WEIGHT) * self.cycle_weight
        return max(0, min(100, round(final_score, 1)))

    def _classify_wallet(self, metrics: Dict, scores: Dict) -> WalletClassification:
        if metrics['total_tokens_traded'] == 0:
            return WalletClassification.INACTIVE if metrics['num_open_positions'] == 0 else WalletClassification.PORTFOLIO_HOLDER
        if (scores.get('authenticity', 0) < 30 or (0 < metrics.get('avg_hold_time_mins', 10) < 2) or metrics.get('round_number_frequency', 0) > 60):
            return WalletClassification.PROBABLE_BOT
        if (scores.get('authenticity', 0) < 50 and metrics.get('pre_announcement_trades', 0) > 15 and metrics.get('winrate', 0) > 80):
            return WalletClassification.INSIDER_SUSPICIOUS
        if (scores.get('alpha', 0) >= 80 and scores.get('authenticity', 0) >= 70 and metrics.get('early_entry_rate', 0) > 50 and metrics.get('unique_token_discovery', 0) > 40):
            return WalletClassification.DEGEN_ALPHA_FARMER
        if (scores.get('timing', 0) >= 75 and scores.get('alpha', 0) >= 60 and metrics.get('early_entry_rate', 0) > 60):
            return WalletClassification.EARLY_SIGNAL_HUNTER
        if (scores.get('consistency', 0) >= 75 and scores.get('alpha', 0) >= 50 and metrics.get('winrate', 0) > 60):
            return WalletClassification.CONSISTENT_PERFORMER
        if (scores.get('timing', 0) < 40 and metrics.get('early_entry_rate', 0) < 20 and 0 < metrics.get('avg_entry_market_cap', 0) > 1000000):
            return WalletClassification.MOMENTUM_CHASER
        return WalletClassification.NOISE_TRADER

    def _calculate_confidence_interval(self, total_score: float, metrics: Dict, time_period: str) -> Tuple[float, float]:
        n_trades = metrics.get('total_tokens_traded', 0)
        if n_trades == 0: return (0.0, 0.0)

        base_margin = 25.0
        if n_trades >= 50: base_margin = 5.0
        elif n_trades >= 20: base_margin = 8.0
        elif n_trades >= 10: base_margin = 12.0
        elif n_trades >= 5: base_margin = 18.0

        margin = base_margin * {"7d": 0.8, "14d": 0.9, "30d": 1.0, "max": 1.2}.get(time_period, 1.2)
        if metrics.get('roi_p90', 0) - metrics.get('roi_p10', 0) > 500: margin *= 1.3
        if metrics.get('max_losing_streak', 0) > 5: margin *= 1.2
        return (max(0, round(total_score - margin, 1)), min(100, round(total_score + margin, 1)))

    def _generate_explanation(self, metrics: Dict, scores: Dict) -> Dict[str, str]:
        explanations = {}
        for comp_name, score_val in scores.items():
            factors = []
            if comp_name == 'alpha':
                if score_val >= 80: factors.append(f"Exceptional ROI (Overall: {metrics.get('overall_roi', 0):.0f}%, Median: {metrics.get('median_trade_roi', 0):.0f}%).")
                if metrics.get('early_entry_rate', 0) > 50: factors.append(f"Strong early entry ({metrics.get('early_entry_rate', 0):.0f}%).")
                if metrics.get('unique_token_discovery', 0) > 40: factors.append(f"High discovery ({metrics.get('unique_token_discovery', 0):.0f}%).")
            elif comp_name == 'authenticity':
                if score_val >= 80: factors.append("High authenticity.")
                if metrics.get('trade_interval_variance', 0) >= 0.5: factors.append("Natural timing.")
                if 0 < metrics.get('avg_hold_time_mins', 0) < 5: factors.append("❗ Short holds.")
            elif comp_name == 'consistency':
                if metrics.get('winrate', 0) >= 65: factors.append(f"High winrate ({metrics.get('winrate', 0):.0f}%).")
                if metrics.get('max_losing_streak', 10) <= 3: factors.append("Controlled losses.")
            elif comp_name == 'timing':
                if metrics.get('early_entry_rate', 0) > 40: factors.append(f"Good early entry ({metrics.get('early_entry_rate', 0):.0f}%).")
                if 0 < metrics.get('avg_entry_market_cap', 10e6) < 500000: factors.append("Prefers early projects.")
            elif comp_name == 'risk':
                if score_val >= 70: factors.append("Strong risk management.")
                if metrics.get('roi_p25', -100) > -30: factors.append("Good downside protection.")
            explanations[comp_name] = "; ".join(factors) if factors else "Moderate performance or insufficient specific data."
        return explanations

    def _generate_warnings(self, metrics: Dict, market_data: Optional[Dict] = None) -> List[str]:
        warnings = []
        if metrics.get('total_tokens_traded', 0) < 5 and metrics.get('num_open_positions', 0) == 0: warnings.append(f"Low trade count ({metrics.get('total_tokens_traded', 0)}).")
        if 0 < metrics.get('avg_hold_time_mins', 10) < 2: warnings.append("Extremely short holds - bot?.")
        if metrics.get('pre_announcement_trades', 0) > 20: warnings.append("High pre-announcement trades - insider?.")
        if metrics.get('roi_p25', 0) < -70: warnings.append("High downside risk (P25).")
        if metrics.get('overall_roi', 0) < -30 and metrics.get('total_tokens_traded', 0) >= 10: warnings.append("Overall negative ROI.")
        if 0 < metrics.get('last_trade_hours_ago', 0) > 168 and metrics.get('total_tokens_traded', 0) > 0: warnings.append(f"Inactive {metrics.get('last_trade_hours_ago', 0)/24.0:.1f}d.")
        return warnings

    def calculate_enhanced_wallet_score(self, analysis_dict: Dict, time_period: str, market_data: Optional[Dict] = None) -> WalletScore:
        metrics = self._extract_metrics(analysis_dict)
        scores_comp = {
            'alpha': self._calculate_alpha_score(metrics),
            'authenticity': self._calculate_authenticity_score(metrics, market_data),
            'consistency': self._calculate_consistency_score(metrics),
            'timing': self._calculate_timing_score(metrics, market_data),
            'risk': self._calculate_risk_score(metrics)
        }
        signal_strength = self._calculate_signal_strength(metrics, market_data)
        total_score = self._combine_scores(scores_comp['alpha'], scores_comp['authenticity'], scores_comp['consistency'], scores_comp['timing'], scores_comp['risk'], time_period)
        classification = self._classify_wallet(metrics, scores_comp)
        return WalletScore(
            total_score=total_score,
            alpha_score=scores_comp['alpha'],
            authenticity_score=scores_comp['authenticity'],
            consistency_score=scores_comp['consistency'],
            timing_score=scores_comp['timing'],
            risk_score=scores_comp['risk'],
            confidence_interval=self._calculate_confidence_interval(total_score, metrics, time_period),
            classification=classification.value,
            explanation=self._generate_explanation(metrics, scores_comp),
            warnings=self._generate_warnings(metrics, market_data),
            signal_strength=signal_strength
        )

# --- WalletPaginator class (for individual wallet analysis) ---
class WalletPaginator:
    def __init__(self, wallet_address, time_period="max", max_retries=3, delay_between_pages=0.4, verbose=False):
        self.wallet_address = wallet_address
        self.max_retries = max_retries
        self.delay_between_pages = delay_between_pages
        self.verbose = verbose
        self.total_estimated_records = 0
        self.session = None
        self.time_period_str = time_period
        self.cutoff_timestamp = 0
        if time_period != "max":
            try:
                days = int(time_period.replace("d", ""))
                self.cutoff_timestamp = int(time.time()) - (days * 24 * 60 * 60)
            except:
                pass
        self.header_configs = [
            {
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "Referer": "https://gmgn.ai/",
                "Origin": "https://gmgn.ai",
                "Sec-Ch-Ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
                "Sec-Ch-Ua-Mobile": "?0",
                "Sec-Ch-Ua-Platform": '"Windows"',
                "Sec-Fetch-Dest": "empty",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Site": "same-site",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            },
            {
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.8",
                "Accept-Encoding": "gzip, deflate, br",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "Referer": "https://gmgn.ai/",
                "Origin": "https://gmgn.ai",
                "Sec-Ch-Ua": '"Not_A Brand";v="8", "Chromium";v="119", "Google Chrome";v="119"',
                "Sec-Ch-Ua-Mobile": "?0",
                "Sec-Ch-Ua-Platform": '"macOS"',
                "Sec-Fetch-Dest": "empty",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Site": "same-site",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
            },
        ]
        self.current_header_index = random.randint(0, len(self.header_configs) - 1)
        self.headers = self.header_configs[self.current_header_index]
        self.base_url = f"https://gmgn.ai/api/v1/wallet_holdings/sol/{wallet_address}"
        client_ver = f"2025.{random.randint(100, 999)}.{random.randint(100000, 999999)}"
        self.base_params = {
            "device_id": generate_device_id_analyzer(), "client_id": f"gmgn_web_{client_ver}",
            "from_app": "gmgn", "app_ver": client_ver,
            "tz_name": random.choice(["America/New_York", "Europe/London", "Asia/Singapore"]),
            "tz_offset": str(random.choice(["0", "-14400", "28800"])),
            "app_lang": random.choice(["en", "en-US"]), "limit": str(random.randint(40, 45)),
            "orderby": "last_active_timestamp", "direction": "desc",
            "showsmall": "true", "sellout": "true", "tx30d": "true"
        }

    def _rotate_headers(self):
        self.current_header_index = (self.current_header_index + 1) % len(self.header_configs)
        self.headers = self.header_configs[self.current_header_index]
        if self.session:
            self.session.headers.update(self.headers)
        log_verbose(f"Rotated headers to set {self.current_header_index} for {self.wallet_address}")

    def _create_session(self):
        if self.session is None:
            # Try to get proxy configuration
            proxies = None
            try:
                from config.proxy_config import get_proxy_config
                proxy_config = get_proxy_config()
                proxy_list = proxy_config.get_proxies()
                if proxy_list:
                    # Use round-robin proxy selection
                    import random
                    proxies = random.choice(proxy_list)
                    log_info(f"Using proxy for GMGN requests: {list(proxies.values())[0][:30]}...")
            except Exception as e:
                log_verbose(f"No proxy configuration available: {e}")
            
            self.session = Session(impersonate=BrowserType.chrome120, headers=self.headers, proxies=proxies)
            self.session.timeout = (6, 14)  # Optimized from (10, 20) to (6, 14)
            log_verbose(f"Created new curl_cffi session for wallet {self.wallet_address}.")
        return self.session

    def fetch_all(self):
        all_data, cursor, page_count, has_more_data, reached_time_cutoff = [], None, 0, True, False
        log_info(f"Fetching data for wallet: {self.wallet_address} (period: {self.time_period_str}).")
        session = self._create_session()
        start_time = time.time()
        rate_limited_count = 0
        try:
            while has_more_data and not reached_time_cutoff:
                params = self.base_params.copy()
                params["device_id"] = generate_device_id_analyzer()
                params["limit"] = str(random.randint(75, 100) if page_count > 2 else random.randint(50, 60))
                if cursor:
                    params["cursor"] = cursor

                log_verbose(f"Fetching page {page_count + 1} | Tokens: {len(all_data)} | Limit: {params['limit']} | Cursor: {cursor}")

                if page_count > 0:
                    delay = (self.delay_between_pages * 0.7) * min(2.0, 1.0 + rate_limited_count * 0.5) * random.uniform(0.7, 1.0)
                    log_verbose(f"Waiting {delay:.2f}s before next page...")
                    time.sleep(delay)

                retry_count, success_this_page = 0, False
                while not success_this_page and retry_count < self.max_retries:
                    try:
                        if random.random() < 0.3:
                            self._rotate_headers()
                        log_verbose(f"Attempting API request page {page_count + 1}, try {retry_count + 1}...")
                        response = session.get(self.base_url, params=params, timeout=(10, 20))
                        log_verbose(f"Response status: {response.status_code}")

                        if response.status_code == 200:
                            data = parse_json(response.content)
                            if "data" in data and "holdings" in data["data"]:
                                page_results = data["data"]["holdings"]
                                log_verbose(f"Page {page_count + 1} raw results sample: {str(page_results[0])[:100] if page_results else 'No items'}")

                                if self.time_period_str != "max" and self.cutoff_timestamp > 0 and page_results:
                                    oldest_ts_on_page = min((e.get('last_active_timestamp', float('inf')) for e in page_results if e.get('last_active_timestamp')), default=float('inf'))
                                    log_verbose(f"Oldest timestamp on page: {oldest_ts_on_page}, Cutoff: {self.cutoff_timestamp}")
                                    filtered_page_results = [e for e in page_results if e.get('last_active_timestamp', 0) >= self.cutoff_timestamp]
                                    if len(filtered_page_results) < len(page_results):
                                        reached_time_cutoff = True
                                        log_info(f"Reached time cutoff ({self.time_period_str}).")
                                    all_data.extend(filtered_page_results)
                                    log_verbose(f"Page {page_count + 1}: Added {len(filtered_page_results)} (filtered from {len(page_results)}) items.")
                                    if reached_time_cutoff:
                                        has_more_data = False
                                        success_this_page = True
                                        continue
                                else:
                                    all_data.extend(page_results)
                                    log_verbose(f"Page {page_count + 1}: Retrieved {len(page_results)} items.")

                                if page_count == 0 and "total" in data["data"]:
                                    self.total_estimated_records = int(data["data"]["total"])
                                if "next" in data["data"] and data["data"]["next"]:
                                    cursor = data["data"]["next"]
                                    page_count += 1
                                else:
                                    log_info("All data retrieved - no more pages.")
                                    has_more_data = False
                                success_this_page = True
                            else:
                                log_error(f"Unexpected API data format. Response: {str(response.content)[:200]}")
                                has_more_data = False
                                success_this_page = True
                        elif response.status_code == 429:
                            rate_limited_count += 1
                            wait_time = min(30, 2 ** retry_count) + random.uniform(0, 1)
                            log_warn(f"Rate limited (429), waiting {wait_time:.2f}s (attempt {retry_count + 1})")
                            time.sleep(wait_time)
                        else:
                            log_error(f"HTTP {response.status_code} on page {page_count + 1}, retry {retry_count + 1}. Resp: {str(response.content)[:200]}")
                            time.sleep(min(20, (1.5 ** retry_count) + random.uniform(0, 1)))
                        retry_count += 1
                    except (CurlError, RequestsError) as e_req:
                        log_error(f"Request/Curl error page {page_count + 1}, retry {retry_count + 1}: {type(e_req).__name__}")
                        retry_count += 1
                        time.sleep(min(30, (2 ** retry_count)))
                    except Exception as e:
                        log_error(f"Unexpected error page {page_count + 1}, retry {retry_count + 1}: {type(e).__name__} - {e}")
                        import traceback
                        traceback.print_exc()
                        retry_count += 1
                        time.sleep(min(15, (1.5 ** retry_count)))
                if not success_this_page:
                    log_error(f"Failed all {self.max_retries} retries for page {page_count + 1}. Stopping.")
                    has_more_data = False
        except Exception as fetch_err:
            log_error(f"Fatal error during fetch: {type(fetch_err).__name__} - {fetch_err}")
            import traceback
            traceback.print_exc()
        finally:
            if self.session:
                self.session.close()
                self.session = None
        log_info(f"Fetched {len(all_data)} entries in {time.time() - start_time:.2f}s for {self.wallet_address}.")
        return all_data

# --- Core Wallet Analysis Functions ---
def calculate_metrics(all_wallet_data: List[Dict]) -> Dict:
    log_info(f"Calculating metrics for {len(all_wallet_data)} raw token entries...")
    
    # Import trade analysis fix, metrics correction, data validation, and initial investment tracker
    from services.trade_analysis_fix import TradeAnalyzer
    from services.metrics_correction_service import MetricsCorrector
    from services.data_validation_service import DataValidator
    from services.initial_investment_tracker import initial_investment_tracker
    
    metrics = {
        'total_token_positions': 0,
        'winning_positions': 0,
        'losing_positions': 0,
        'overall_total_investment': 0.0,
        'overall_total_return_value': 0.0,
        'position_pnl_usd_list': [],
        'position_roi_ratio_list': [],
        'current_streak': 0,
        'max_winning_streak': 0,
        'max_losing_streak': 0,
        'entry_market_caps_list': [],
        'hold_times_minutes_list': [],
        'total_buy_txs_30d': 0,
        'total_sell_txs_30d': 0,
        'current_liquidity_sum': 0.0,
        'liquidity_data_points': 0,
        'last_activity_timestamp': 0,
        'roi_buckets': {'500+': 0, '100-500': 0, '50-100': 0, '0-50': 0, '-50-0': 0, '-100--50': 0, '<-100': 0, 'Inf': 0},
        'total_realized_pnl_api': 0.0,
        'total_unrealized_pnl_api': 0.0,
        'num_open_positions_with_cost': 0
    }
    percentile_keys_roi = ['roi_p10', 'roi_p25', 'roi_p50', 'roi_p75', 'roi_p90', 'roi_p95']
    percentile_keys_profit = ['profit_p10_usd', 'profit_p25_usd', 'profit_p50_usd', 'profit_p75_usd', 'profit_p90_usd', 'profit_p95_usd']
    for k in percentile_keys_roi + percentile_keys_profit:
        metrics[k] = 0.0

    if not all_wallet_data:
        log_warn("No wallet data provided to calculate_metrics.")
        return metrics
    
    # Validate wallet data
    valid_trades, invalid_trades = DataValidator.validate_wallet_data_batch(all_wallet_data)
    
    if invalid_trades:
        log_warn(f"Found {len(invalid_trades)} invalid trades during validation")
        metrics['invalid_trades_count'] = len(invalid_trades)
        metrics['invalid_trades'] = invalid_trades
    
    # Use validated data
    all_wallet_data_sorted = sorted(
        valid_trades,
        key=lambda x: x.get('last_active_timestamp', 0) or 0
    )

    trade_events_for_streak = []
    current_time = time.time()

    for entry in all_wallet_data_sorted:
        try:
            token_symbol = entry.get('token', {}).get('symbol', 'N/A')
            # Removed verbose token processing message for cleaner output

            api_history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
            api_cost_of_current_holding = float(entry.get('cost', '0') or '0')
            api_realized_profit = float(entry.get('realized_profit', '0') or '0')
            api_unrealized_profit = float(entry.get('unrealized_profit', '0') or '0')
            api_history_sold_income = float(entry.get('history_sold_income', '0') or '0')
            api_current_usd_value = float(entry.get('usd_value', '0') or '0')
            api_balance = float(entry.get('balance', '0') or '0')

            metrics['total_buy_txs_30d'] += int(entry.get('buy_30d', 0))
            metrics['total_sell_txs_30d'] += int(entry.get('sell_30d', 0))
            current_liq = float(entry.get('liquidity', '0') or '0')
            if current_liq > 0:
                metrics['current_liquidity_sum'] += current_liq
                metrics['liquidity_data_points'] += 1
            
            entry_last_active_ts = entry.get('last_active_timestamp', 0) or 0
            if entry_last_active_ts > metrics['last_activity_timestamp']:
                metrics['last_activity_timestamp'] = entry_last_active_ts

            # More lenient filtering - accept positions with any meaningful activity
            is_relevant_position = (api_history_bought_cost > 1e-12 or \
                                   api_cost_of_current_holding > 1e-12 or \
                                   api_history_sold_income > 1e-12 or \
                                   api_balance > 1e-12 or \
                                   api_current_usd_value > 1e-12 or \
                                   api_realized_profit != 0 or \
                                   api_unrealized_profit != 0
                                   )

            if not is_relevant_position:
                log_debug(f"[DEBUG] Skipping {token_symbol} - no relevant PnL activity. Bought: ${api_history_bought_cost:.6f}, Cost: ${api_cost_of_current_holding:.6f}, Sold: ${api_history_sold_income:.6f}, Balance: {api_balance:.6f}, USD: ${api_current_usd_value:.6f}")
                continue
            else:
                log_debug(f"[DEBUG] Processing {token_symbol} - Bought: ${api_history_bought_cost:.2f}, Cost: ${api_cost_of_current_holding:.2f}, Sold: ${api_history_sold_income:.2f}, Realized P/L: ${api_realized_profit:.2f}, Unrealized P/L: ${api_unrealized_profit:.2f}")

            metrics['total_token_positions'] += 1
            metrics['total_realized_pnl_api'] += api_realized_profit

            position_pnl = api_realized_profit + api_unrealized_profit
            metrics['position_pnl_usd_list'].append(position_pnl)

            # Use initial investment tracker for more accurate ROI
            roi_correction = initial_investment_tracker.correct_roi_calculation(entry)
            
            # Use initial investment if available, otherwise fallback to total investment
            position_investment_for_roi = roi_correction['initial_investment'] if roi_correction['initial_investment'] > 1e-9 else api_history_bought_cost
            if position_investment_for_roi < 1e-9 and api_cost_of_current_holding > 1e-9 and api_history_sold_income < 1e-9:
                 position_investment_for_roi = api_cost_of_current_holding
            
            position_roi_ratio = 0.0
            if position_investment_for_roi > 1e-9:
                position_roi_ratio = position_pnl / position_investment_for_roi
                metrics['position_roi_ratio_list'].append(position_roi_ratio)
            elif position_pnl > 0:
                metrics['position_roi_ratio_list'].append(float('inf'))

            if position_pnl > 1e-9:
                metrics['winning_positions'] += 1
            else:
                metrics['losing_positions'] += 1
            
            streak_ts = entry.get('end_holding_at') if entry.get('end_holding_at') else entry.get('last_active_timestamp', current_time)
            if streak_ts:
                 trade_events_for_streak.append({'profit': position_pnl, 'timestamp': streak_ts})

            metrics['overall_total_investment'] += position_investment_for_roi
            metrics['overall_total_return_value'] += (api_history_sold_income + api_current_usd_value)
            
            roi_pct = position_roi_ratio * 100
            if position_roi_ratio == float('inf'): metrics['roi_buckets']['Inf'] += 1
            elif roi_pct > 500: metrics['roi_buckets']['500+'] += 1
            elif roi_pct > 100: metrics['roi_buckets']['100-500'] += 1
            elif roi_pct > 50: metrics['roi_buckets']['50-100'] += 1
            elif roi_pct > 0: metrics['roi_buckets']['0-50'] += 1
            elif roi_pct > -50: metrics['roi_buckets']['-50-0'] += 1
            elif roi_pct > -100: metrics['roi_buckets']['-100--50'] += 1
            else: metrics['roi_buckets']['<-100'] += 1

            start_ts = entry.get('start_holding_at')
            if start_ts:
                end_ts = entry.get('end_holding_at') if entry.get('end_holding_at') else current_time
                if end_ts > start_ts:
                    metrics['hold_times_minutes_list'].append((end_ts - start_ts) / 60.0)
            
            avg_buy_price_token = float(entry.get('avg_cost', '0') or '0')
            token_details = entry.get('token', {})
            total_supply_str = token_details.get('total_supply', entry.get('total_supply'))
            if total_supply_str is not None:
                try:
                    total_supply_token = float(total_supply_str)
                    if avg_buy_price_token > 1e-9 and total_supply_token > 0:
                        metrics['entry_market_caps_list'].append(avg_buy_price_token * total_supply_token)
                except ValueError:
                    log_warn(f"Could not parse total_supply '{total_supply_str}' for {token_symbol}")
            
            if api_balance > 1e-9 and api_cost_of_current_holding > 1e-9 :
                metrics['num_open_positions_with_cost'] += 1
                metrics['total_unrealized_pnl_api'] += api_unrealized_profit
        
        except ValueError as ve:
            log_error(f"ValueError processing entry for token {entry.get('token', {}).get('symbol', 'N/A')}: {ve}. Entry: {str(entry)[:200]}")
        except TypeError as te:
            log_error(f"TypeError processing entry for token {entry.get('token', {}).get('symbol', 'N/A')}: {te}. Entry: {str(entry)[:200]}")
        except Exception as e:
            log_error(f"Unexpected error processing entry for token {entry.get('token', {}).get('symbol', 'N/A')}: {e}. Entry: {str(entry)[:200]}")
            import traceback
            traceback.print_exc()

    # Streak Calculation
    if trade_events_for_streak:
        trade_events_for_streak.sort(key=lambda x: x['timestamp'])
        current_run = 0
        for event in trade_events_for_streak:
            if event['profit'] > 1e-9:
                current_run = current_run + 1 if current_run >= 0 else 1
                metrics['max_winning_streak'] = max(metrics['max_winning_streak'], current_run)
            else:
                current_run = current_run - 1 if current_run <= 0 else -1
                metrics['max_losing_streak'] = max(metrics['max_losing_streak'], abs(current_run))
        metrics['current_streak'] = current_run
    
    # Calculate Percentiles
    finite_roi_ratios = [r for r in metrics['position_roi_ratio_list'] if r != float('inf') and r != float('-inf')]
    
    percentiles_to_calc = [10, 25, 50, 75, 90, 95]
    if finite_roi_ratios:
        roi_percentile_values = np.percentile(np.array(finite_roi_ratios), percentiles_to_calc)
        for i, p_val in enumerate(percentiles_to_calc):
            metrics[f'roi_p{p_val}'] = roi_percentile_values[i]
    
    if metrics['position_pnl_usd_list']:
        pnl_percentile_values = np.percentile(np.array(metrics['position_pnl_usd_list']), percentiles_to_calc)
        for i, p_val in enumerate(percentiles_to_calc):
            metrics[f'profit_p{p_val}_usd'] = pnl_percentile_values[i]

    # Apply trade analysis fix
    trade_analysis = TradeAnalyzer.analyze_all_trades(all_wallet_data_sorted)
    
    # Override winning/losing counts with corrected values (only closed trades count)
    original_wins = metrics['winning_positions']
    original_losses = metrics['losing_positions']
    metrics['winning_positions'] = trade_analysis['winning_trades']
    metrics['losing_positions'] = trade_analysis['losing_trades']
    metrics['num_open_positions_with_cost'] = len(trade_analysis['open_positions'])
    
    # Add detailed breakdown
    metrics['open_positions_detail'] = trade_analysis['open_positions']
    metrics['closed_positions_detail'] = trade_analysis['closed_positions']
    metrics['positions_by_category'] = trade_analysis['positions_by_category']
    
    # Apply metrics corrections
    corrected_metrics = MetricsCorrector.apply_corrections(metrics, all_wallet_data_sorted)
    
    # Update metrics with corrections if significant differences found
    if 'overall_roi_corrected' in corrected_metrics:
        if abs(metrics.get('overall_roi', 0) - corrected_metrics['overall_roi_corrected']) > 1.0:
            log_info(f"[Metrics Correction] Applying corrected ROI calculation")
            # Store both original and corrected for transparency
            metrics['overall_roi_original'] = metrics.get('overall_roi', 0)
            metrics['overall_roi'] = corrected_metrics['overall_roi_corrected']
    
    # Add validation results
    if 'validation_issues' in corrected_metrics:
        metrics['validation_issues'] = corrected_metrics['validation_issues']
    
    log_info(f"[DEBUG] Final Metrics - Analyzed {metrics['total_token_positions']} positions (Wins: {metrics['winning_positions']}, Losses: {metrics['losing_positions']})")
    log_info(f"[DEBUG] Trade Analysis Fix - Original wins/losses: {original_wins}/{original_losses}, Corrected: {metrics['winning_positions']}/{metrics['losing_positions']}")
    log_info(f"[DEBUG] Final Metrics - Investment: ${metrics['overall_total_investment']:.2f}, Return: ${metrics['overall_total_return_value']:.2f}")
    log_info(f"[DEBUG] Final Metrics - Realized P/L: ${metrics['total_realized_pnl_api']:.2f}, Unrealized P/L: ${metrics['total_unrealized_pnl_api']:.2f}")
    log_info(f"[DEBUG] Final Metrics - PnL list: {len(metrics['position_pnl_usd_list'])} entries, ROI list: {len(metrics['position_roi_ratio_list'])} entries")
    
    # Show sample of raw data for debugging
    if len(metrics['position_pnl_usd_list']) > 0:
        log_info(f"[DEBUG] Sample PnL values: {metrics['position_pnl_usd_list'][:5]}")
    if len(metrics['position_roi_ratio_list']) > 0:
        log_info(f"[DEBUG] Sample ROI values: {metrics['position_roi_ratio_list'][:5]}")
    
    return metrics 

def format_results_as_dict(metrics: Dict, wallet_address: str, time_period_str_param: str) -> Dict:
    analysis_date_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Initialize result dict with N/A or 0.0 for all expected keys
    result = {key: "N/A" for key in COLUMN_MAPPING_EXCEL.keys()}
    for key in result:
        if "($)" in COLUMN_MAPPING_EXCEL[key] or "(%)" in COLUMN_MAPPING_EXCEL[key] or "ROI" in key or "Pnl" in key or "profit" in key :
            result[key] = 0.0
        elif "Positions" in COLUMN_MAPPING_EXCEL[key] or "Trades" in COLUMN_MAPPING_EXCEL[key] or "Streak" in key or "Count" in key or "TXs" in key:
            result[key] = 0
        elif "Score" in COLUMN_MAPPING_EXCEL[key]:
             result[key] = 0

    result.update({
        'wallet_address': wallet_address,
        'time_period': time_period_str_param,
        'analysis_date': analysis_date_str,
        'total_tokens_traded': metrics.get('total_token_positions', 0),
        'winning_trades': metrics.get('winning_positions', 0),
        'losing_trades': metrics.get('losing_positions', 0),
        'total_investment': round(metrics.get('overall_total_investment', 0.0), 2),
        'total_return': round(metrics.get('overall_total_return_value', 0.0), 2),
        'max_winning_streak': metrics.get('max_winning_streak', 0),
        'max_losing_streak': metrics.get('max_losing_streak', 0),
        'total_buys': metrics.get('total_buy_txs_30d', 0),
        'total_sells': metrics.get('total_sell_txs_30d', 0),
        'roi_buckets': metrics.get('roi_buckets', {}),
        'total_realized_pnl_usd': round(metrics.get('total_realized_pnl_api', 0.0), 2),
        'total_unrealized_pnl_usd': round(metrics.get('total_unrealized_pnl_api', 0.0), 2),
        'num_open_positions': metrics.get('num_open_positions_with_cost', 0)
    })
    result['net_pnl_sum_components_usd'] = round(result['total_realized_pnl_usd'] + result['total_unrealized_pnl_usd'], 2)

    log_info(f"[DEBUG] format_results_as_dict - total_tokens_traded: {result['total_tokens_traded']}")
    log_info(f"[DEBUG] format_results_as_dict - winning_trades: {result['winning_trades']}, losing_trades: {result['losing_trades']}")
    log_info(f"[DEBUG] format_results_as_dict - total_investment: {result['total_investment']}, total_return: {result['total_return']}")
    
    if result['total_tokens_traded'] > 0:
        # Calculate winrate based on closed trades only
        total_closed_trades = result['winning_trades'] + result['losing_trades']
        if total_closed_trades > 0:
            result['winrate'] = round((result['winning_trades'] / total_closed_trades) * 100, 2)
        else:
            result['winrate'] = 0.0
        
        if result['total_investment'] > 1e-9:
            roi_calc = ((result['total_return'] - result['total_investment']) / result['total_investment']) * 100
            # Cap extremely high ROI values to prevent display issues
            if roi_calc > 999999:
                result['overall_roi'] = 999999.0
            elif roi_calc < -999999:
                result['overall_roi'] = -999999.0
            else:
                result['overall_roi'] = round(roi_calc, 2)
        else:
            # Handle case where investment is very small
            profit = result['total_return'] - result['total_investment']
            if profit > 0:
                result['overall_roi'] = 999999.0  # Very high positive return
            elif profit < 0:
                result['overall_roi'] = -100.0  # Complete loss
            else:
                result['overall_roi'] = 0.0
        
        log_info(f"[DEBUG] format_results_as_dict - Calculated winrate: {result['winrate']}, overall_roi: {result['overall_roi']}")

        finite_roi_ratios = [r for r in metrics.get('position_roi_ratio_list', []) if r != float('inf') and r != float('-inf') and not np.isnan(r)]
        if finite_roi_ratios:
            avg_roi_calc = np.mean(finite_roi_ratios) * 100
            result['avg_trade_roi'] = round(avg_roi_calc, 2) if not np.isnan(avg_roi_calc) else 0.0
            median_roi_raw = metrics.get('roi_p50', 0.0)
            if np.isnan(median_roi_raw) or median_roi_raw is None:
                result['median_trade_roi'] = 0.0
            else:
                median_roi_calc = median_roi_raw * 100
                result['median_trade_roi'] = round(median_roi_calc, 2) if not np.isnan(median_roi_calc) else 0.0
        else:
            result['avg_trade_roi'] = 0.0
            result['median_trade_roi'] = 0.0

        for p_val_iter in [10, 25, 50, 75, 90, 95]:
            roi_percentile = metrics.get(f'roi_p{p_val_iter}', 0.0)
            if np.isnan(roi_percentile) or roi_percentile is None:
                result[f'roi_p{p_val_iter}'] = 0.0
            else:
                result[f'roi_p{p_val_iter}'] = round(roi_percentile * 100, 2)
            
            profit_percentile = metrics.get(f'profit_p{p_val_iter}_usd', 0.0)
            if np.isnan(profit_percentile) or profit_percentile is None:
                result[f'profit_p{p_val_iter}_usd'] = 0.0
            else:
                result[f'profit_p{p_val_iter}_usd'] = round(profit_percentile, 2)
        if 'roi_p50' in metrics and result['median_trade_roi'] == 0.0 and finite_roi_ratios:
            roi_p50_raw = metrics.get('roi_p50', 0.0)
            if not np.isnan(roi_p50_raw) and roi_p50_raw is not None:
                roi_p50_calc = roi_p50_raw * 100
                result['median_trade_roi'] = round(roi_p50_calc, 2) if not np.isnan(roi_p50_calc) else 0.0

        if metrics.get('hold_times_minutes_list'):
            avg_hold_time = np.mean(metrics['hold_times_minutes_list'])
            median_hold_time = np.median(metrics['hold_times_minutes_list'])
            result['avg_hold_time_mins'] = round(avg_hold_time, 2) if not np.isnan(avg_hold_time) else 0.0
            result['median_hold_time_mins'] = round(median_hold_time, 2) if not np.isnan(median_hold_time) else 0.0
        
        if metrics.get('entry_market_caps_list'):
            median_market_cap = np.median(metrics['entry_market_caps_list'])
            result['median_market_cap'] = round(median_market_cap, 0) if not np.isnan(median_market_cap) else 0.0
        
        # For first entry market cap, we need the trades data which isn't available here
        # It will be calculated later when Excel file is generated
        result['median_first_entry_market_cap'] = result.get('median_market_cap', 0.0)  # Default to avg for now

        if metrics.get('liquidity_data_points', 0) > 0:
            result['avg_liquidity'] = round(metrics['current_liquidity_sum'] / metrics['liquidity_data_points'], 2)
        
        if result['total_buys'] > 0:
            result['sells_buys_ratio'] = round(result['total_sells'] / result['total_buys'], 2)
        else:
            result['sells_buys_ratio'] = 0.0

        last_trade_ts = metrics.get('last_activity_timestamp', 0)
        if last_trade_ts > 0:
            diff_s = int(time.time()) - last_trade_ts
            if diff_s < 3600: result['last_trade'] = f"{max(1, round(diff_s / 60))} mins ago"
            elif diff_s < 86400: result['last_trade'] = f"{round(diff_s / 3600, 1)} hrs ago"
            else: result['last_trade'] = f"{round(diff_s / 86400, 1)} days ago"
        else:
            result['last_trade'] = "N/A"
        
        result['warnings'] = ""
    else:
        log_warn(f"[DEBUG] format_results_as_dict - No tokens traded, skipping ROI/winrate calculation")
        result['warnings'] = "No token positions with PnL-relevant activity found."
        if result['num_open_positions'] > 0:
             result['profile_label'] = "Portfolio Holder (No PnL-Tracked Trades)"
             result['activity_label'] = f"Holding ({result['num_open_positions']} open)"
             result['warnings'] = "No PnL-tracked trades; analysis based on open positions only."
        else:
             result['profile_label'] = "Inactive/No Trades"
             result['activity_label'] = "Dormant"

    result['alt_winrate'] = 0.0
    if finite_roi_ratios:
        positive_trades = sum(1 for r in finite_roi_ratios if r > 0)
        result['alt_winrate'] = round((positive_trades / len(finite_roi_ratios)) * 100, 2)

    return result

def calculate_wallet_score_and_labels(summary_dict_from_formatting: Dict, time_period: str) -> Dict:
    log_info(f"Using Enhanced Scoring for wallet {summary_dict_from_formatting.get('wallet_address')} ({time_period})")
    metrics_for_new_scorer = {
        'winrate': summary_dict_from_formatting.get('winrate'),
        'overall_roi': summary_dict_from_formatting.get('overall_roi'),
        'median_trade_roi': summary_dict_from_formatting.get('median_trade_roi'),
        'total_tokens_traded': summary_dict_from_formatting.get('total_tokens_traded'),
        'avg_hold_time_mins': summary_dict_from_formatting.get('avg_hold_time_mins'),
        'median_market_cap': summary_dict_from_formatting.get('median_market_cap'),
        'max_winning_streak': summary_dict_from_formatting.get('max_winning_streak'),
        'max_losing_streak': summary_dict_from_formatting.get('max_losing_streak'),
        'sells_buys_ratio': summary_dict_from_formatting.get('sells_buys_ratio'),
        'num_open_positions': summary_dict_from_formatting.get('num_open_positions'),
        'roi_p75': summary_dict_from_formatting.get('roi_p75'),
        'roi_p25': summary_dict_from_formatting.get('roi_p25'),
        'roi_p90': summary_dict_from_formatting.get('roi_p90'),
        'roi_p10': summary_dict_from_formatting.get('roi_p10'),
        'last_trade': summary_dict_from_formatting.get('last_trade'),
        'avg_entry_market_cap': summary_dict_from_formatting.get('median_market_cap'),
        'avg_exit_market_cap': None, 'early_entry_rate': None, 'peak_timing_accuracy': None,
        'unique_token_discovery': None, 'avg_slippage_impact': None, 'dex_diversity': None,
        'volume_concentration': None, 'trade_interval_variance': None, 'round_number_frequency': None,
        'gas_optimization_score': None, 'mev_interaction_frequency': None, 'follower_copy_rate': None,
        'influencer_correlation': None, 'dev_wallet_interactions': None, 'bridge_usage_frequency': None,
        'pre_announcement_trades': None, 'low_liquidity_performance': None, 'market_correlation': None
    }
    
    # Handle any remaining infinite values (should be rare now)
    if metrics_for_new_scorer['overall_roi'] == float('inf') or metrics_for_new_scorer['overall_roi'] == float('-inf'):
        metrics_for_new_scorer['overall_roi'] = 999999 if metrics_for_new_scorer['overall_roi'] > 0 else -999999

            # Removed verbose metrics output for cleaner logs

    enhanced_scorer = EnhancedWalletScorer(market_cycle="hype")
    wallet_score_details = enhanced_scorer.calculate_enhanced_wallet_score(
        analysis_dict=metrics_for_new_scorer,
        time_period=time_period
    )

    # Clean output: only show final score and classification
    log_info(f"Score: {wallet_score_details.total_score:.0f}/100 ({wallet_score_details.classification})")
    log_debug(f"Detailed scores - Alpha: {wallet_score_details.alpha_score:.1f}, Auth: {wallet_score_details.authenticity_score:.1f}, Cons: {wallet_score_details.consistency_score:.1f}, Time: {wallet_score_details.timing_score:.1f}, Risk: {wallet_score_details.risk_score:.1f}")
    if wallet_score_details.warnings:
        log_warn(f"  Warnings: {'; '.join(wallet_score_details.warnings)}")

    risk_label_derived = "Balanced"
    activity_label_derived = "Moderate"

    if wallet_score_details.risk_score >= 70: risk_label_derived = "Low Risk"
    elif wallet_score_details.risk_score >= 45: risk_label_derived = "Medium Risk"
    elif wallet_score_details.risk_score > 0: risk_label_derived = "High Risk"
    else: risk_label_derived = "Unknown Risk"

    total_positions_val = metrics_for_new_scorer.get('total_tokens_traded', 0)
    num_open_pos_val = metrics_for_new_scorer.get('num_open_positions', 0)

    if total_positions_val == 0:
        activity_label_derived = f"Holding ({num_open_pos_val} open)" if num_open_pos_val > 0 else "Dormant"
    elif "7d" in time_period:
        activity_label_derived = "Hyperactive" if total_positions_val >= 15 else ("Active" if total_positions_val >= 5 else "Selective")
    elif "30d" in time_period:
        activity_label_derived = "Hyperactive" if total_positions_val >= 45 else ("Active" if total_positions_val >= 15 else "Selective")
    else:
        activity_label_derived = "Hyperactive" if total_positions_val >= 100 else ("Active" if total_positions_val >= 20 else "Selective")

    profile_label_final = wallet_score_details.classification
    copyability_score_final = round(wallet_score_details.total_score) if not np.isnan(wallet_score_details.total_score) else 0
    warnings_final = "; ".join(wallet_score_details.warnings) if wallet_score_details.warnings else "None"

    if total_positions_val == 0 and num_open_pos_val == 0:
        profile_label_final = WalletClassification.INACTIVE.value
        risk_label_derived = "N/A"
        activity_label_derived = "Dormant"
        copyability_score_final = 0
        warnings_final = "No PnL-tracked trades or holdings with cost basis."
    elif total_positions_val == 0 and num_open_pos_val > 0:
        if profile_label_final != WalletClassification.PORTFOLIO_HOLDER.value:
             profile_label_final = WalletClassification.PORTFOLIO_HOLDER.value
        if warnings_final.lower() == "none" or not warnings_final :
            warnings_final = "No PnL-tracked trades; analysis primarily on open positions with cost basis."

    # Return both the summary data and the WalletScore data
    result = {
        'copyability_score': copyability_score_final,
        'profile_label': profile_label_final,
        'risk_label': risk_label_derived,
        'activity_label': activity_label_derived,
        'warnings': warnings_final
    }
    
    # Add WalletScore fields to the result (manually since WalletScore doesn't have to_dict method)
    result.update({
        'total_score': wallet_score_details.total_score,
        'alpha_score': wallet_score_details.alpha_score,
        'authenticity_score': wallet_score_details.authenticity_score,
        'consistency_score': wallet_score_details.consistency_score,
        'timing_score': wallet_score_details.timing_score,
        'risk_score': wallet_score_details.risk_score,
        'confidence_interval': wallet_score_details.confidence_interval,
        'classification': wallet_score_details.classification,
        'explanation': wallet_score_details.explanation,
        'signal_strength': wallet_score_details.signal_strength
    })
    
    return result 

def generate_daily_pnl_chart(trades_data_raw, wallet_address, time_period):
    if not trades_data_raw:
        log_warn("No trade data for PnL chart.")
        return None
    plt.style.use('ggplot')
    matplotlib.rcParams['font.family'] = 'DejaVu Sans'

    pnl_entries = []
    for entry in trades_data_raw:
        try:
            realized_profit_val = float(entry.get('realized_profit', '0') or '0')
            
            if realized_profit_val != 0 and (entry.get('sells', 0) > 0 or entry.get('sell_30d', 0) > 0):
                activity_ts = entry.get('end_holding_at') 
                if not activity_ts or activity_ts == 0:
                    activity_ts = entry.get('last_active_timestamp')

                if activity_ts and activity_ts > 0:
                     pnl_entries.append({'date': datetime.fromtimestamp(activity_ts).date(), 'profit': realized_profit_val})
                else:
                    log_verbose(f"Skipping PnL entry for {entry.get('token',{}).get('symbol','N/A')} due to missing timestamp for realized profit.")
        except ValueError:
            log_warn(f"Could not parse PnL data for chart entry: {str(entry)[:100]}")

    if not pnl_entries:
        log_warn("No PnL entries with valid dates/profits for chart generation.")
        return None

    df = pd.DataFrame(pnl_entries)
    if df.empty:
        log_warn("PnL DataFrame for chart is empty after processing.")
        return None

    daily_pnl = df.groupby('date')['profit'].sum().reset_index().sort_values('date')
    daily_pnl_to_plot = daily_pnl.tail(30) if len(daily_pnl) > 30 else daily_pnl

    if daily_pnl_to_plot.empty:
        log_warn("No PnL data points to plot after grouping for chart.")
        return None

    fig, ax = plt.subplots(figsize=(10, 5.5))
    bar_colors = ['#2ecc71' if p >= 0 else '#e74c3c' for p in daily_pnl_to_plot['profit']]
    ax.bar(daily_pnl_to_plot['date'], daily_pnl_to_plot['profit'], color=bar_colors, width=0.8)
    ax.grid(axis='y', linestyle='--', alpha=0.7)

    ax.set_xlabel('Date (of activity contributing to Realized PnL)', fontsize=12, fontweight='bold', labelpad=10)
    ax.set_ylabel('Daily Realized PnL ($) (from API)', fontsize=12, fontweight='bold', labelpad=10)
    ax.xaxis.set_major_formatter(DateFormatter('%m/%d'))
    plt.xticks(rotation=45, ha="right")

    short_wallet = f"{wallet_address[:6]}...{wallet_address[-4:]}" if len(wallet_address) > 10 else wallet_address
    title_str = f"{short_wallet} Daily Realized PnL ({time_period})" + \
                (f" - Last {len(daily_pnl_to_plot)} Activity Days" if len(daily_pnl) > 30 else "")
    plt.title(title_str, fontsize=14, fontweight='bold', pad=15)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'${x:,.0f}'))
    plt.tight_layout(pad=1.5)

    img_bytes = BytesIO()
    try:
        plt.savefig(img_bytes, format='png', dpi=100, bbox_inches='tight')
        img_bytes.seek(0)
    except Exception as e_save:
        log_error(f"Error saving chart to BytesIO: {e_save}")
        plt.close(fig); return None
    finally:
        plt.close(fig)

    log_info(f"Realized PnL chart generated for {short_wallet}.")
    return img_bytes

def _process_trades_for_excel(raw_wallet_data: List[Dict], wallet_address: str = '') -> List[Dict]:
    """Process trades for Excel with ultra-fast batch ATH analysis"""
    # Check cache first
    from services.request_deduplication_service import processed_trades_cache
    from services.memory_management_service import track_memory
    
    cached_result = processed_trades_cache.get(wallet_address, raw_wallet_data)
    if cached_result is not None:
        return cached_result
    
    # Track memory usage for this heavy operation
    @track_memory
    def _process_trades_inner():
        return _process_trades_for_excel_impl(raw_wallet_data, wallet_address)
    
    return _process_trades_inner()

def _process_trades_for_excel_impl(raw_wallet_data: List[Dict], wallet_address: str = '') -> List[Dict]:
    """Actual implementation of trade processing"""
    log_info(f"🚀 Processing {len(raw_wallet_data)} trades with ultra-fast batch ATH analysis...")
    log_info(f"🔍 Wallet address provided: {wallet_address[:8] if wallet_address else 'NONE'}... (full: {wallet_address if wallet_address else 'NONE'})")
    
    # Import garbage collection for memory management
    import gc
    
    # Step 1: Process all trades first (without ATH analysis)
    processed_positions = []
    roundtrip_data_list = []  # Collect all roundtrip data for batch processing
    current_time_ts = time.time()

    for entry in raw_wallet_data:
        try:
            token_data = entry.get('token', {})
            token_symbol = token_data.get('symbol', 'N/A')

            api_history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
            api_cost_of_current_holding = float(entry.get('cost', '0') or '0')
            api_realized_profit = float(entry.get('realized_profit', '0') or '0')
            api_unrealized_profit = float(entry.get('unrealized_profit', '0') or '0')
            api_history_sold_income = float(entry.get('history_sold_income', '0') or '0')
            api_current_usd_value = float(entry.get('usd_value', '0') or '0')
            api_balance = float(entry.get('balance', '0') or '0')
            
            is_relevant_position = (api_history_bought_cost > 1e-9 or \
                                   api_cost_of_current_holding > 1e-9 or \
                                   api_history_sold_income > 1e-9 or \
                                   (api_balance > 1e-9 and api_current_usd_value > 1e-9 and api_realized_profit !=0)
                                   )
            if not is_relevant_position:
                continue

            pt = {}
            pt['symbol'] = token_symbol
            pt['name'] = token_data.get('name', 'N/A')
            pt['contract_address'] = token_data.get('address', 'N/A')

            pt['num_buys_30d'] = entry.get('buy_30d', 0)
            pt['num_sells_30d'] = entry.get('sell_30d', 0)

            pt['history_bought_cost_total'] = api_history_bought_cost
            pt['current_value_plus_sold_income'] = api_history_sold_income + api_current_usd_value
            
            position_pnl = api_realized_profit + api_unrealized_profit
            pt['position_pnl_usd'] = position_pnl

            position_investment_for_roi = api_history_bought_cost
            if position_investment_for_roi < 1e-9 and api_cost_of_current_holding > 1e-9 and api_history_sold_income < 1e-9:
                 position_investment_for_roi = api_cost_of_current_holding

            if position_investment_for_roi > 1e-9:
                pt['position_pnl_roi_percent'] = (position_pnl / position_investment_for_roi) * 100
            elif position_pnl > 0:
                pt['position_pnl_roi_percent'] = float('inf')
            else:
                pt['position_pnl_roi_percent'] = 0.0

            avg_buy_price_api = float(entry.get('avg_cost', '0') or '0')
            pt['avg_buy_price'] = avg_buy_price_api
            
            if api_balance > 1e-9:
                pt['status'] = "Open"
                pt['current_or_avg_sell_price'] = float(entry.get('price', '0') or '0')
            else:
                pt['status'] = "Closed"
                pt['current_or_avg_sell_price'] = float(entry.get('avg_sold', '0') or '0')

            pt['tokens_bought_total'] = api_history_bought_cost / avg_buy_price_api if avg_buy_price_api > 1e-18 else 0
            avg_sold_price_api = float(entry.get('avg_sold', '0') or '0')
            pt['tokens_sold_total'] = api_history_sold_income / avg_sold_price_api if avg_sold_price_api > 1e-18 else 0

            start_ts = entry.get('start_holding_at')
            pt['first_buy_time'] = datetime.fromtimestamp(start_ts).strftime('%Y-%m-%d %H:%M:%S') if start_ts else "N/A"
            
            end_ts = entry.get('end_holding_at')
            last_active_ts = entry.get('last_active_timestamp')
            
            relevant_end_ts = current_time_ts
            if pt['status'] == "Closed" and end_ts:
                relevant_end_ts = end_ts
                pt['last_activity_or_sell_time'] = datetime.fromtimestamp(end_ts).strftime('%Y-%m-%d %H:%M:%S')
            elif last_active_ts:
                relevant_end_ts = last_active_ts
                pt['last_activity_or_sell_time'] = datetime.fromtimestamp(last_active_ts).strftime('%Y-%m-%d %H:%M:%S')
            else:
                pt['last_activity_or_sell_time'] = "N/A" if pt['status'] == "Closed" else "Open (Ongoing)"

            hold_duration_seconds = 0
            if start_ts and relevant_end_ts >= start_ts :
                hold_duration_seconds = relevant_end_ts - start_ts
                pt['hold_time_minutes_current_or_final'] = round(hold_duration_seconds / 60, 2)
            else:
                pt['hold_time_minutes_current_or_final'] = 0

            if pt.get('hold_time_minutes_current_or_final', 0) > 0:
                h_mins = pt['hold_time_minutes_current_or_final']
                days, rem_mins = divmod(h_mins, 1440)
                hours, minutes_final = divmod(rem_mins, 60)
                pt['hold_time_readable'] = (f"{int(days)}d " if days > 0 else "") + \
                                         (f"{int(hours)}h " if hours > 0 or days > 0 else "") + \
                                         f"{int(minutes_final)}m"
            elif pt.get('hold_time_minutes_current_or_final') == 0 and start_ts :
                 pt['hold_time_readable'] = "0m"
            else:
                pt['hold_time_readable'] = "N/A"

            total_supply_str = token_data.get('total_supply', entry.get('total_supply'))
            total_supply_val = 0
            if total_supply_str is not None:
                try: total_supply_val = float(total_supply_str)
                except ValueError: pass

            # Calculate entry market cap and format it (using average for display)
            entry_mcap_raw = total_supply_val * avg_buy_price_api if total_supply_val > 0 and avg_buy_price_api > 0 else 0.0
            pt['entry_market_cap'] = format_market_cap_display(entry_mcap_raw) if entry_mcap_raw > 0 else "N/A"
            pt['avg_entry_market_cap'] = pt['entry_market_cap']  # Store average-based MC for clarity
            
            # Store for later use in first buy calculation
            pt['_avg_entry_mcap_raw'] = entry_mcap_raw

            # Calculate exit/current market cap and format it
            if pt['status'] == "Open":
                current_price = float(entry.get('price', '0') or '0')
                exit_mcap_raw = total_supply_val * current_price if total_supply_val > 0 and current_price > 0 else 0.0
            else:
                avg_sell_val = float(entry.get('avg_sold', '0') or '0')
                exit_mcap_raw = total_supply_val * avg_sell_val if total_supply_val > 0 and avg_sell_val > 0 else 0.0
            
            pt['exit_or_current_market_cap'] = format_market_cap_display(exit_mcap_raw) if exit_mcap_raw > 0 else "N/A"
            
            # Initialize first entry and last exit market caps to defaults
            pt['first_entry_market_cap'] = "N/A"
            pt['last_exit_market_cap'] = "N/A"
            
            # Store wallet address for trade fetching (if available)
            # Use the passed wallet_address parameter directly since entry data doesn't contain wallet address
            if wallet_address and pt['contract_address'] != 'N/A':
                # Store data for batch trade fetching
                pt['_needs_trade_data'] = True
                pt['_wallet_address'] = wallet_address
                pt['_total_supply'] = total_supply_val
                log_info(f"✅ Marked {pt['symbol']} for trade fetching with wallet {wallet_address[:8]}... (contract: {pt['contract_address'][:8]}..., supply: {total_supply_val})")
            else:
                pt['_needs_trade_data'] = False
                # Set default values for new columns
                pt['first_entry_market_cap'] = 'N/A'
                pt['last_exit_market_cap'] = 'N/A'
                if not wallet_address:
                    log_warn(f"❌ No wallet address available for {pt['symbol']} - cannot fetch trades for MC calculation")
                if pt['contract_address'] == 'N/A':
                    log_warn(f"❌ Contract address is N/A for {pt['symbol']} - cannot fetch trades for MC calculation")

            internal_sort_ts = entry.get('last_active_timestamp', 0) or 0
            if entry.get('end_holding_at') and (entry.get('end_holding_at') or 0) > internal_sort_ts:
                 internal_sort_ts = entry.get('end_holding_at') or 0
            pt['internal_sort_timestamp'] = internal_sort_ts
            
            # Add Roundtripped ATH analysis
            if ROUNDTRIP_ATH_AVAILABLE:
                # Skip roundtrip analysis if we don't have valid timestamps
                if start_ts is None or (not isinstance(start_ts, (int, float))) or start_ts <= 0:
                    pt['roundtrip_ath_market_cap'] = "N/A"
                    pt['roundtrip_missed_profit_percent'] = 0.0
                    pt['actual_missed_profit_percent'] = 0.0
                else:
                    # Prepare data for roundtrip analysis (use raw values for calculations)
                    roundtrip_data = {
                        'contract_address': pt['contract_address'],
                        'start_holding_at': start_ts,
                        'end_holding_at': end_ts,
                        'entry_market_cap': entry_mcap_raw,  # Will be updated with first_entry_mcap_raw after trades are fetched
                        'exit_or_current_market_cap': exit_mcap_raw,
                        'position_pnl_roi_percent': pt['position_pnl_roi_percent'],  # Add realized ROI for actual missed profit calculation
                        'trade_index': len(processed_positions),  # Track which trade this belongs to
                        '_uses_avg_mc': True  # Flag to indicate this needs updating
                    }
                    roundtrip_data_list.append(roundtrip_data)
                    
                    # Set placeholder values - will be updated after batch processing
                    pt['roundtrip_ath_market_cap'] = "Processing..."
                    pt['roundtrip_missed_profit_percent'] = 0.0
                    pt['actual_missed_profit_percent'] = 0.0
            else:
                pt['roundtrip_ath_market_cap'] = "N/A"
                pt['roundtrip_missed_profit_percent'] = 0.0
                pt['actual_missed_profit_percent'] = 0.0
            
            processed_positions.append(pt)
        except ValueError as ve:
            log_error(f"ValueError processing entry for Excel Trade History: {ve}. Entry: {str(entry)[:100]}")
        except Exception as e:
            log_error(f"Unexpected error processing entry for Excel Trade History: {e}. Entry: {str(entry)[:100]}")

    # Step 2: Fetch token trades FIRST for first entry and last exit MC calculation
    # This must happen BEFORE ATH analysis to ensure first entry MC is available
    # Create a mapping of positions with their original indices
    positions_needing_trades = []
    position_index_map = {}
    
    for idx, p in enumerate(processed_positions):
        if p.get('_needs_trade_data', False):
            positions_needing_trades.append(p)
            position_index_map[len(positions_needing_trades) - 1] = idx
    
    if positions_needing_trades:
        log_info(f"📊 Fetching token trades for {len(positions_needing_trades)} positions with wallet {wallet_address[:8] if wallet_address else 'NO WALLET'}...")
        # Log first few positions for debugging
        for i, p in enumerate(positions_needing_trades[:3]):
            log_info(f"  - {p['symbol']} ({p['contract_address'][:8]}...) with supply: {p.get('_total_supply', 0)}")
        if len(positions_needing_trades) > 3:
            log_info(f"  ... and {len(positions_needing_trades) - 3} more positions")
        try:
            import asyncio
            from services.gmgn_api_service import get_gmgn_service
            
            async def fetch_trades_for_positions():
                gmgn_service = get_gmgn_service()
                
                # Use parallel fetcher for better performance
                from services.parallel_token_fetcher import parallel_token_fetcher
                
                # Reset stats for this run
                parallel_token_fetcher.reset_stats()
                
                # Fetch all token data in parallel
                position_results = await parallel_token_fetcher.fetch_all_token_data(
                    positions_needing_trades,
                    gmgn_service,
                    position_index_map
                )
                
                # Flatten results for compatibility with existing code
                all_results = []
                for trades_result, info_result in position_results:
                    all_results.append(trades_result)
                    all_results.append(info_result)
                
                # Process results in pairs (trades, info)
                for i in range(0, len(all_results), 2):
                    try:
                        position_idx = i // 2
                        position = positions_needing_trades[position_idx]
                        
                        # Get the original index in processed_positions
                        original_index = position_index_map[position_idx]
                        
                        trades_result = all_results[i]
                        info_result = all_results[i + 1]
                        
                        # Handle trade results
                        if isinstance(trades_result, Exception):
                            log_warn(f"Failed to fetch trades for {position['symbol']}: {trades_result}")
                            position['_fetch_error'] = f"Trade fetch failed: {str(trades_result)}"
                        elif trades_result is None:
                            log_error(f"❌ Trade fetch returned None for {position['symbol']} - API call failed")
                            position['_fetch_error'] = "Trade fetch returned None"
                            position['first_entry_market_cap'] = 'N/A (API Error)'
                            position['last_exit_market_cap'] = 'N/A (API Error)'
                            processed_positions[original_index]['first_entry_market_cap'] = 'N/A (API Error)'
                            processed_positions[original_index]['last_exit_market_cap'] = 'N/A (API Error)'
                        elif not trades_result.get('success'):
                            error_msg = trades_result.get('error', 'Unknown error')
                            log_error(f"❌ Trade fetch FAILED for {position['symbol']} (wallet: {position.get('_wallet_address', 'N/A')[:8]}...): {error_msg}")
                            position['_fetch_error'] = f"Trade fetch unsuccessful: {error_msg}"
                            position['first_entry_market_cap'] = 'N/A (API Error)'
                            position['last_exit_market_cap'] = 'N/A (API Error)'
                        elif trades_result.get('trades') is not None:
                            trades = trades_result['trades']
                            log_info(f"📦 {position['symbol']}: Received {len(trades)} trades from GMGN API")
                            
                            if len(trades) == 0:
                                log_warn(f"⚠️ {position['symbol']}: API returned empty trades array - no trades found for wallet {position.get('_wallet_address', 'N/A')[:8]}...")
                                position['first_entry_market_cap'] = 'N/A (No trades)'
                                position['last_exit_market_cap'] = 'N/A (No trades)'
                                continue
                            
                            # Get total supply from token info or fallback to wallet data
                            total_supply = 0
                            if not isinstance(info_result, Exception) and info_result is not None and info_result.get('success'):
                                total_supply = info_result.get('total_supply', 0)
                                log_info(f"{position['symbol']}: Using fresh total_supply: {total_supply}")
                            else:
                                # Fallback to wallet data supply
                                total_supply = position.get('_total_supply', 0)
                                error_msg = 'info_result is None' if info_result is None else (info_result.get('error', 'unknown error') if isinstance(info_result, dict) else str(info_result))
                                log_info(f"{position['symbol']}: Using fallback total_supply: {total_supply} (token info failed: {error_msg})")
                            
                            if total_supply > 0:
                                # Sort trades by timestamp
                                sorted_trades = sorted(trades, key=lambda x: x.get('timestamp', 0))
                                
                                # Find first buy and last sell
                                first_buy = None
                                last_sell = None
                                
                                buy_count = 0
                                sell_count = 0
                                
                                for trade in sorted_trades:
                                    if trade.get('event') == 'buy':
                                        buy_count += 1
                                        if first_buy is None:
                                            first_buy = trade
                                    elif trade.get('event') == 'sell':
                                        sell_count += 1
                                        last_sell = trade
                                
                                log_info(f"📊 {position['symbol']}: Found {buy_count} buys and {sell_count} sells")
                                
                                if buy_count == 0:
                                    log_warn(f"⚠️ {position['symbol']}: No buy trades found - cannot calculate first entry MC")
                                if sell_count == 0:
                                    log_info(f"ℹ️ {position['symbol']}: No sell trades found - last exit MC will be N/A")
                                
                                # Calculate first entry MC
                                if first_buy:
                                    try:
                                        first_price = float(first_buy.get('price_usd', 0))
                                        if first_price > 0:
                                            first_entry_mc = total_supply * first_price
                                            position['first_entry_market_cap'] = format_market_cap_display(first_entry_mc)
                                            # Update the original position in processed_positions
                                            processed_positions[original_index]['first_entry_market_cap'] = position['first_entry_market_cap']
                                            processed_positions[original_index]['_first_entry_mcap_raw'] = first_entry_mc  # Store raw value for roundtrip
                                        else:
                                            log_warn(f"⚠️ {position['symbol']}: First buy price is 0 or invalid: {first_buy.get('price_usd')}")
                                            position['first_entry_market_cap'] = 'N/A (Price=0)'
                                            processed_positions[original_index]['first_entry_market_cap'] = 'N/A (Price=0)'
                                            
                                            # CRITICAL: Update roundtrip data BEFORE ATH analysis
                                            for rd in roundtrip_data_list:
                                                if rd['trade_index'] == original_index:
                                                    rd['entry_market_cap'] = first_entry_mc  # Use first buy MC for MAX profit
                                                    rd['_uses_avg_mc'] = False
                                                    log_info(f"{position['symbol']}: Updated roundtrip data to use first entry MC: {format_market_cap_display(first_entry_mc)} (was {format_market_cap_display(rd.get('_original_avg_mc', 0))})")
                                                    # Store original for comparison
                                                    rd['_original_avg_mc'] = position.get('_avg_entry_mcap_raw', 0)
                                            
                                            log_info(f"✅ {position['symbol']}: First entry MC calculated - price: ${first_price:.8f}, supply: {total_supply}, MC: {position['first_entry_market_cap']}")
                                    except Exception as e:
                                        log_error(f"❌ Error calculating first entry MC for {position['symbol']}: {e}")
                                        position['first_entry_market_cap'] = 'N/A (Calc error)'
                                        processed_positions[original_index]['first_entry_market_cap'] = 'N/A (Calc error)'
                                
                                # Calculate last exit MC
                                if last_sell:
                                    try:
                                        last_price = float(last_sell.get('price_usd', 0))
                                        if last_price > 0:
                                            last_exit_mc = total_supply * last_price
                                            position['last_exit_market_cap'] = format_market_cap_display(last_exit_mc)
                                            # Update the original position in processed_positions
                                            processed_positions[original_index]['last_exit_market_cap'] = position['last_exit_market_cap']
                                            log_info(f"✅ {position['symbol']}: Last exit MC calculated - price: ${last_price:.8f}, supply: {total_supply}, MC: {position['last_exit_market_cap']}")
                                        else:
                                            log_warn(f"⚠️ {position['symbol']}: Last sell price is 0 or invalid: {last_sell.get('price_usd')}")
                                            position['last_exit_market_cap'] = 'N/A (Price=0)'
                                            processed_positions[original_index]['last_exit_market_cap'] = 'N/A (Price=0)'
                                    except Exception as e:
                                        log_error(f"❌ Error calculating last exit MC for {position['symbol']}: {e}")
                                        position['last_exit_market_cap'] = 'N/A (Calc error)'
                                        processed_positions[original_index]['last_exit_market_cap'] = 'N/A (Calc error)'
                            else:
                                log_error(f"❌ {position['symbol']}: No valid total_supply available (got: {total_supply}) - cannot calculate MC")
                                position['_fetch_error'] = "No valid total_supply"
                                position['first_entry_market_cap'] = 'N/A (No supply)'
                                position['last_exit_market_cap'] = 'N/A (No supply)'
                    except Exception as e:
                        log_error(f"❌ Critical error processing position {position_idx}: {e}")
                        try:
                            # Try to at least set N/A values
                            if 'position' in locals() and 'original_index' in locals():
                                position['first_entry_market_cap'] = 'N/A (Processing error)'
                                position['last_exit_market_cap'] = 'N/A (Processing error)'
                                processed_positions[original_index]['first_entry_market_cap'] = 'N/A (Processing error)'
                                processed_positions[original_index]['last_exit_market_cap'] = 'N/A (Processing error)'
                        except:
                            pass
            
            # Run the async function
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(fetch_trades_for_positions())
            finally:
                loop.close()
            
            log_info(f"✅ Token trades fetching completed!")
            
        except Exception as e:
            log_error(f"Error fetching token trades: {e}")
    
    # Step 3: NOW perform ultra-fast batch ATH analysis with correct first entry MC
    if roundtrip_data_list:
        # Import ATH cache manager
        from services.ath_cache_manager import ath_cache_manager
        
        # Check cache first
        cached_results = ath_cache_manager.get_cached_ath_results(roundtrip_data_list, wallet_address)
        
        if cached_results:
            log_info(f"✓ Using cached ATH analysis results for {len(roundtrip_data_list)} trades")
            ath_results = cached_results
        else:
            log_info(f"⚡ Starting ultra-fast batch ATH analysis for {len(roundtrip_data_list)} trades...")
            
            # Mark analysis as started
            cache_key = ath_cache_manager.mark_analysis_started(roundtrip_data_list, wallet_address)
            
            try:
                # Initialize analyzer if not already done
                if not hasattr(_process_trades_for_excel, 'ath_analyzer'):
                    _process_trades_for_excel.ath_analyzer = RoundtripATHAnalyzer()
                
                # Use ultra-fast batch processing
                if hasattr(_process_trades_for_excel.ath_analyzer, 'add_roundtrip_ath_to_trades_ultra_fast'):
                    ath_results = _process_trades_for_excel.ath_analyzer.add_roundtrip_ath_to_trades_ultra_fast(roundtrip_data_list)
                else:
                    # Fallback to regular batch processing
                    ath_results = _process_trades_for_excel.ath_analyzer.add_roundtrip_ath_to_trades(roundtrip_data_list)
                
                # Cache the results
                ath_cache_manager.set_cached_ath_results(roundtrip_data_list, ath_results, wallet_address)
            except Exception as e:
                # Mark analysis as failed
                ath_cache_manager.mark_analysis_failed(cache_key)
                raise
        
        # Step 3: Update processed positions with ATH analysis results
        try:
            for i, ath_result in enumerate(ath_results):
                if i < len(roundtrip_data_list):
                    trade_index = roundtrip_data_list[i]['trade_index']
                    if trade_index < len(processed_positions):
                        # Update the trade with ATH analysis results
                        raw_ath_mcap = ath_result.get('roundtrip_ath_market_cap', 0)
                        processed_positions[trade_index]['roundtrip_ath_market_cap'] = format_market_cap_display(raw_ath_mcap) if raw_ath_mcap > 0 else "N/A"
                        processed_positions[trade_index]['roundtrip_missed_profit_percent'] = ath_result.get('roundtrip_missed_profit_percent', 0)
                        
                        # Calculate actual_missed_profit_percent if not provided by ATH analyzer
                        actual_missed_from_ath = ath_result.get('actual_missed_profit_percent')
                        if actual_missed_from_ath is None or (isinstance(actual_missed_from_ath, str) and actual_missed_from_ath == 'N/A'):
                            # Fallback calculation
                            max_potential = ath_result.get('roundtrip_missed_profit_percent', 0)
                            realized_roi = processed_positions[trade_index].get('position_pnl_roi_percent', 0)
                            if isinstance(max_potential, (int, float)) and isinstance(realized_roi, (int, float)):
                                actual_missed = max_potential - max(0, realized_roi)
                                processed_positions[trade_index]['actual_missed_profit_percent'] = max(0, round(actual_missed, 2))
                                # Debug log
                                if trade_index == 0:  # Log first trade only
                                    symbol = processed_positions[trade_index].get('symbol', 'Unknown')
                                    log_info(f"Calculated actual_missed for {symbol}: {max_potential} - {max(0, realized_roi)} = {processed_positions[trade_index]['actual_missed_profit_percent']}")
                            else:
                                processed_positions[trade_index]['actual_missed_profit_percent'] = 0.0
                                if trade_index == 0:
                                    log_warn(f"Could not calculate actual_missed - max_potential: {type(max_potential)}, realized_roi: {type(realized_roi)}")
                        else:
                            processed_positions[trade_index]['actual_missed_profit_percent'] = actual_missed_from_ath
                            if trade_index == 0:
                                symbol = processed_positions[trade_index].get('symbol', 'Unknown')
                                log_info(f"Using ATH actual_missed for {symbol}: {actual_missed_from_ath}")
                        
                        # Debug logging for missed profit
                        if processed_positions[trade_index]['roundtrip_missed_profit_percent'] > 0:
                            symbol = processed_positions[trade_index].get('symbol', 'Unknown')
                            log_debug(f"Trade {symbol}: Missed profit {processed_positions[trade_index]['roundtrip_missed_profit_percent']:.1f}%")
            
            log_info(f"🎯 Ultra-fast batch ATH analysis completed successfully!")
            
            # Clean up ATH analysis data
            del ath_results
            gc.collect()
            
        except Exception as e:
            log_error(f"Error in batch ATH analysis: {e}")
            # Set fallback values for all trades
            for roundtrip_data in roundtrip_data_list:
                trade_index = roundtrip_data['trade_index']
                if trade_index < len(processed_positions):
                    processed_positions[trade_index]['roundtrip_ath_market_cap'] = "Error"
                    processed_positions[trade_index]['roundtrip_missed_profit_percent'] = 0.0
                    processed_positions[trade_index]['actual_missed_profit_percent'] = 0.0
    
    # Step 3.5 removed - trades are now fetched BEFORE ATH analysis in Step 2
    
    # Clean up temporary fields
    for position in processed_positions:
        position.pop('_needs_trade_data', None)
        position.pop('_wallet_address', None)
        position.pop('_total_supply', None)

    # Step 4: Calculate actual missed profit for all trades
    processed_positions_with_actual_missed = calculate_actual_missed_profit_for_trades(processed_positions)
    
    # Final validation to ensure actual_missed_profit_percent is always present
    for i, position in enumerate(processed_positions_with_actual_missed):
        if 'actual_missed_profit_percent' not in position or position.get('actual_missed_profit_percent') is None:
            # Emergency fallback calculation
            max_pot = position.get('roundtrip_missed_profit_percent', 0)
            roi = position.get('position_pnl_roi_percent', 0)
            if isinstance(max_pot, (int, float)) and isinstance(roi, (int, float)):
                position['actual_missed_profit_percent'] = max(0, round(max_pot - max(0, roi), 2))
            else:
                position['actual_missed_profit_percent'] = 0.0
            
            if i == 0:  # Log first position only
                symbol = position.get('symbol', 'Unknown')
                log_warn(f"Emergency fallback for {symbol}: actual_missed set to {position['actual_missed_profit_percent']}")

    # Sort the result
    sorted_result = sorted(processed_positions_with_actual_missed, key=lambda x: x.get('internal_sort_timestamp', 0), reverse=True)
    
    # Cache the result (import at function level to avoid circular import)
    from services.request_deduplication_service import processed_trades_cache
    processed_trades_cache.set(wallet_address, raw_wallet_data, sorted_result)
    
    # Clean up intermediate data structures to reduce memory usage
    del processed_positions
    del roundtrip_data_list
    del positions_needing_trades
    del processed_positions_with_actual_missed
    
    # Clear any large strings or objects
    for position in sorted_result:
        # Clear any temporary fields that are not needed
        for key in list(position.keys()):
            if key.startswith('_'):
                del position[key]
    
    # Force garbage collection to free memory
    gc.collect(0)  # Collect youngest generation first
    gc.collect(1)  # Then older generations
    gc.collect(2)
    
    return sorted_result

def _process_open_positions_for_excel(raw_wallet_data: List[Dict]) -> List[Dict]:
            # Removed verbose processing message for cleaner output
    open_positions = []
    for entry in raw_wallet_data:
        try:
            balance_str = entry.get('balance')
            if balance_str is None: continue
            amount_held = float(balance_str)

            cost_of_current_holding = float(entry.get('cost', '0') or '0')

            if amount_held > 1e-9 and cost_of_current_holding > 1e-9:
                op = {}
                token_data = entry.get('token', {})
                op['symbol'] = token_data.get('symbol', 'N/A')
                op['name'] = token_data.get('name', 'N/A')
                op['contract_address'] = token_data.get('address', 'N/A')
                op['amount_held'] = amount_held

                op['current_value_usd'] = float(entry.get('usd_value', 0.0))
                op['cost_basis_usd'] = cost_of_current_holding
                op['avg_buy_price_open'] = float(entry.get('avg_cost', 0.0))

                op['unrealized_pnl_usd_open'] = float(entry.get('unrealized_profit', 0.0))
                op['unrealized_roi_percent_open'] = (float(entry.get('unrealized_pnl', 0.0)) * 100) if entry.get('unrealized_pnl') is not None else 0.0
                
                op['last_active_at'] = datetime.fromtimestamp(int(entry.get('last_active_timestamp', 0))).strftime('%Y-%m-%d %H:%M:%S') if entry.get('last_active_timestamp') else 'N/A'
                open_positions.append(op)
        except (ValueError, TypeError) as e:
            log_warn(f"Skipping entry for open position due to data error: {e} - Entry: {str(entry)[:100]}")
            continue
    log_info(f"Processed {len(open_positions)} open positions with cost basis for Excel.")
    return sorted(open_positions, key=lambda x: x.get('current_value_usd', 0), reverse=True)

def generate_excel_analysis_file(summary_dict, trades_data_raw, filename):
    """Generate comprehensive Excel analysis file with enhanced aesthetics and professional structure"""
    from services.concurrency_manager import thread_lock_manager
    
    # Limit concurrent Excel generation to prevent memory issues
    with thread_lock_manager.acquire('excel_generation', timeout=30):
        return _generate_excel_analysis_file_impl(summary_dict, trades_data_raw, filename)

def _generate_excel_analysis_file_impl(summary_dict, trades_data_raw, filename):
    """Actual implementation of Excel generation"""
    # Pass wallet address to trades processing for token trades fetching
    wallet_address = summary_dict.get('wallet_address', '')
    processed_all_trades_for_sheet = _process_trades_for_excel(trades_data_raw, wallet_address)
    
    # Calculate first entry market cap from trades data
    first_entry_mcaps = []
    for trade in processed_all_trades_for_sheet:
        if trade.get('first_entry_market_cap') and trade['first_entry_market_cap'] != 'N/A':
            # Parse the formatted market cap back to number
            mc_str = trade['first_entry_market_cap'].replace('K', '000').replace('M', '000000').replace('B', '000000000').replace('$', '').replace(',', '')
            try:
                mc_val = float(mc_str)
                if mc_val > 0:
                    first_entry_mcaps.append(mc_val)
            except:
                pass
    
    # Calculate median first entry market cap
    if first_entry_mcaps:
        median_first_entry_mc = np.median(first_entry_mcaps)
        summary_dict['median_first_entry_market_cap'] = round(median_first_entry_mc, 0)
    else:
        summary_dict['median_first_entry_market_cap'] = summary_dict.get('median_market_cap', 0.0)
    processed_open_positions_for_sheet = _process_open_positions_for_excel(trades_data_raw)

    if not os.path.isabs(filename) and not os.path.dirname(filename):
        script_dir = os.path.dirname(__file__) if '__file__' in locals() else os.getcwd()
        filename = os.path.join(script_dir, filename)

    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        workbook = writer.book

        # Map old variable names to new enhanced styling for compatibility
        DEFAULT_CENTER_ALIGNMENT_WRAP = EXCEL_ALIGN_CENTER_CENTER_WRAP
        SUMMARY_LABEL_ALIGNMENT = EXCEL_ALIGN_LEFT_CENTER_WRAP
        TRADES_HEADER_FONT = EXCEL_FONT_WHITE_BOLD_DEFAULT
        TRADES_HEADER_FILL = EXCEL_HEADER_FILL
        TRADES_HEADER_ALIGNMENT = EXCEL_ALIGN_CENTER_CENTER_WRAP
        TRADES_TOKEN_NAME_ALIGNMENT = EXCEL_ALIGN_LEFT_CENTER_WRAP
        TRADES_CONTRACT_ADDRESS_ALIGNMENT = EXCEL_ALIGN_LEFT_CENTER_WRAP
        TRADES_DATA_ALIGNMENT = EXCEL_ALIGN_CENTER_CENTER_WRAP
        
        # Enhanced color mapping for scoring and performance
        SCORE_EXCELLENT_FILL = EXCEL_GREEN_FILL_STRONG
        SCORE_GOOD_FILL = EXCEL_GREEN_FILL_MEDIUM
        SCORE_AVERAGE_FILL = EXCEL_YELLOW_FILL_LIGHT
        SCORE_POOR_FILL = EXCEL_RED_FILL_MEDIUM
        SCORE_EXCELLENT_FONT = EXCEL_FONT_GREEN_BOLD_DARK
        SCORE_GOOD_FONT = EXCEL_FONT_GREEN_BOLD_DARK
        SCORE_AVERAGE_FONT = EXCEL_FONT_BLACK_NORMAL_DEFAULT
        SCORE_POOR_FONT = EXCEL_FONT_RED_BOLD_DARK
        WINRATE_GOOD_FONT = EXCEL_FONT_GREEN_BOLD_DARK
        WINRATE_POOR_FONT = EXCEL_FONT_RED_BOLD_DARK
        
        # ROI and performance color mapping
        ROI_BUCKET_FILLS = [EXCEL_GREEN_FILL_STRONG, EXCEL_GREEN_FILL_MEDIUM, EXCEL_GREEN_FILL_LIGHT, EXCEL_YELLOW_FILL_LIGHT, EXCEL_RED_FILL_MEDIUM, EXCEL_RED_FILL_STRONG]
        PERCENTILE_POSITIVE_HIGH_FILL = EXCEL_GREEN_FILL_STRONG
        PERCENTILE_POSITIVE_LOW_FILL = EXCEL_GREEN_FILL_LIGHT
        PERCENTILE_NEGATIVE_FILL = EXCEL_RED_FILL_MEDIUM
        
        # Trading performance colors
        TRADE_POSITIVE_HIGH_FILL = EXCEL_GREEN_FILL_STRONG
        TRADE_POSITIVE_MEDIUM_FILL = EXCEL_GREEN_FILL_MEDIUM
        TRADE_POSITIVE_LOW_FILL = EXCEL_GREEN_FILL_LIGHT
        TRADE_NEGATIVE_HIGH_FILL = EXCEL_RED_FILL_STRONG
        TRADE_NEGATIVE_LOW_FILL = EXCEL_RED_FILL_MEDIUM
        
        # Status and row colors
        STATUS_OPEN_FILL = EXCEL_YELLOW_FILL_LIGHT 
        STATUS_CLOSED_FILL = EXCEL_ROW_FILL_EVEN
        ROW_FILL_EVEN = EXCEL_ROW_FILL_EVEN
        ROW_FILL_ODD = EXCEL_ROW_FILL_ODD

        # Better border and font mappings
        THIN_BORDER = EXCEL_BORDER_THIN_ALL_SIDES
        BOLD_FONT = EXCEL_FONT_BLACK_BOLD_DEFAULT
        DATA_FONT = EXCEL_FONT_BLACK_NORMAL_DEFAULT
        
        # Section styling mappings
        SECTION_FONT = EXCEL_FONT_WHITE_BOLD_DEFAULT
        SECTION_FILL = EXCEL_SUBHEADER_FILL
        WARNING_FONT = EXCEL_FONT_RED_BOLD_DARK



        # === ENHANCED SUMMARY SHEET ===
        summary_sheet = workbook.create_sheet("Executive Summary", 0)
        
        # Title Section with Enhanced Styling
        summary_sheet.append(["WALLET TRADING ANALYSIS REPORT"])
        title_cell = summary_sheet["A1"]
        title_cell.font = EXCEL_FONT_DARK_BOLD_DEFAULT
        title_cell.fill = EXCEL_HEADER_FILL
        title_cell.alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
        title_cell.border = EXCEL_BORDER_THIN_ALL_SIDES
        summary_sheet.merge_cells("A1:F1")
        summary_sheet.row_dimensions[1].height = 35

        summary_sheet.append([])  # Empty row for spacing
        
        # Wallet Information Section
        row_start_info = summary_sheet.max_row + 1
        info_data = [
            ("Wallet Address:", summary_dict.get('wallet_address','N/A')), 
            ("Time Period:", summary_dict.get('time_period','N/A')), 
            ("Analysis Date:", summary_dict.get('analysis_date','N/A'))
        ]
        for r_offset, (label, value) in enumerate(info_data):
            current_row = row_start_info + r_offset
            summary_sheet.cell(row=current_row, column=1, value=label)
            summary_sheet.cell(row=current_row, column=2, value=value)
            summary_sheet[f"A{current_row}"].font = EXCEL_FONT_BLACK_BOLD_DEFAULT
            summary_sheet[f"A{current_row}"].alignment = SUMMARY_LABEL_ALIGNMENT
            summary_sheet[f"B{current_row}"].font = EXCEL_FONT_BLACK_NORMAL_DEFAULT
            summary_sheet[f"B{current_row}"].alignment = SUMMARY_LABEL_ALIGNMENT if r_offset == 0 else DEFAULT_CENTER_ALIGNMENT_WRAP
            summary_sheet[f"A{current_row}"].border = EXCEL_BORDER_THIN_ALL_SIDES
            summary_sheet[f"B{current_row}"].border = EXCEL_BORDER_THIN_ALL_SIDES
        summary_sheet.append([])
        
        def _format_excel_time(minutes_val):
            if minutes_val is None or not isinstance(minutes_val, (int, float)) or minutes_val == "N/A" or math.isnan(minutes_val):
                return "N/A"
            minutes_val = float(minutes_val)
            if minutes_val == 0: return "0 mins"
            elif minutes_val < 1: return f"{minutes_val*60:.0f} secs"
            elif minutes_val < 60: return f"{minutes_val:.1f} mins"
            elif minutes_val < 1440: return f"{minutes_val/60:.1f} hrs"
            else: return f"{minutes_val/1440:.1f} days"

        avg_hold_time_formatted = _format_excel_time(summary_dict.get('avg_hold_time_mins'))
        median_hold_time_formatted = _format_excel_time(summary_dict.get('median_hold_time_mins'))

        # Calculate Advanced TP Recommendations (Dynamic + Conservative)
        tp_recommendations = calculate_advanced_tp_recommendations(summary_dict, trades_data_raw, wallet_address)
        
        sections_data = [
            ("Profile", [("Copy Score:", summary_dict.get('copyability_score',0), "Type:", summary_dict.get('profile_label','N/A')), ("Risk:", summary_dict.get('risk_label','N/A'), "Activity:", summary_dict.get('activity_label','N/A')),]),
            ("Trading Performance", [
                ("Positions:", summary_dict.get('total_tokens_traded',0), "Winrate:", f"{summary_dict.get('winrate',0):.2f}%" if summary_dict.get('total_tokens_traded',0) > 0 else "N/A"), 
                ("Wins:", summary_dict.get('winning_trades',0), "Losses:", summary_dict.get('losing_trades',0)), 
                ("ROI:", f"{summary_dict.get('overall_roi',0):.2f}%" if summary_dict.get('overall_roi') != float('inf') else "Inf", "Median ROI:", f"{summary_dict.get('median_trade_roi',0):.2f}%" if summary_dict.get('total_tokens_traded',0) > 0 else "N/A"), 
                ("Avg ROI:", f"{summary_dict.get('avg_trade_roi',0):.2f}%" if summary_dict.get('total_tokens_traded',0) > 0 else "N/A", "", ""), 
                ("Investment:", f"${summary_dict.get('total_investment',0):,.2f}", "Return:", f"${summary_dict.get('total_return',0):,.2f}"), 
                ("Realized P/L:", f"${summary_dict.get('total_realized_pnl_usd',0):,.2f}", "Unrealized P/L:", f"${summary_dict.get('total_unrealized_pnl_usd',0):,.2f}"), 
                ("Net P/L:", f"${summary_dict.get('net_pnl_sum_components_usd',0):,.2f}", "Open Positions:", summary_dict.get('num_open_positions',0)), 
                ("Win Streak:", summary_dict.get('max_winning_streak',0), "Loss Streak:", summary_dict.get('max_losing_streak',0)), 
                ("Last Activity:", summary_dict.get('last_trade','N/A'), "Sell/Buy Ratio:", f"{summary_dict.get('sells_buys_ratio',0):.2f}" if summary_dict.get('total_buys',0) > 0 else "N/A")
            ]),
            ("Dynamic TP Strategy (Aggressive)", [
                ("Trader Profile:", tp_recommendations['trader_profile'], "Avg Missed:", f"{tp_recommendations.get('raw_avg_missed_profit', 100):.1f}%"),
                ("", "", "Median Missed:", f"{tp_recommendations.get('median_missed_profit', 100):.1f}%"),
                ("TP1:", tp_recommendations['dynamic']['formatted_tps'][0] if len(tp_recommendations['dynamic']['formatted_tps']) > 0 else "N/A", 
                 "TP4:", tp_recommendations['dynamic']['formatted_tps'][3] if len(tp_recommendations['dynamic']['formatted_tps']) > 3 else "N/A"),
                ("TP2:", tp_recommendations['dynamic']['formatted_tps'][1] if len(tp_recommendations['dynamic']['formatted_tps']) > 1 else "N/A", 
                 "TP5:", tp_recommendations['dynamic']['formatted_tps'][4] if len(tp_recommendations['dynamic']['formatted_tps']) > 4 else "N/A"),
                ("TP3:", tp_recommendations['dynamic']['formatted_tps'][2] if len(tp_recommendations['dynamic']['formatted_tps']) > 2 else "N/A", 
                 "TP6:", tp_recommendations['dynamic']['formatted_tps'][5] if len(tp_recommendations['dynamic']['formatted_tps']) > 5 else "N/A"),
                ("", "", "Moonbag:", f"{tp_recommendations['dynamic']['moonbag_percent']:.1f}%")
            ]),
            ("Conservative TP Strategy (Secure)", [
                ("TP1:", tp_recommendations['conservative']['formatted_tps'][0] if len(tp_recommendations['conservative']['formatted_tps']) > 0 else "N/A", 
                 "TP4:", tp_recommendations['conservative']['formatted_tps'][3] if len(tp_recommendations['conservative']['formatted_tps']) > 3 else "N/A"),
                ("TP2:", tp_recommendations['conservative']['formatted_tps'][1] if len(tp_recommendations['conservative']['formatted_tps']) > 1 else "N/A", 
                 "TP5:", tp_recommendations['conservative']['formatted_tps'][4] if len(tp_recommendations['conservative']['formatted_tps']) > 4 else "N/A"),
                ("TP3:", tp_recommendations['conservative']['formatted_tps'][2] if len(tp_recommendations['conservative']['formatted_tps']) > 2 else "N/A", 
                 "TP6:", tp_recommendations['conservative']['formatted_tps'][5] if len(tp_recommendations['conservative']['formatted_tps']) > 5 else "N/A"),
                ("", "", "Moonbag:", f"{tp_recommendations['conservative']['moonbag_percent']:.1f}%")
            ]),
            ("ROI Distribution", None), 
            ("ROI Percentiles", None), 
            ("P/L Percentiles", None),
            ("Additional Metrics", [
                ("Avg Hold:", avg_hold_time_formatted, "Median Hold:", median_hold_time_formatted), 
                ("Avg Liquidity:", f"${summary_dict.get('avg_liquidity',0):,.2f}" if summary_dict.get('avg_liquidity', "N/A") not in ["N/A", 0.0] else "N/A", "Entry MCAP:", f"${summary_dict.get('median_first_entry_market_cap',0):,.0f}" if summary_dict.get('median_first_entry_market_cap', "N/A") not in ["N/A", 0.0] else "N/A")
            ])
        ]

        for section_index, (title, data_rows_list) in enumerate(sections_data):
            summary_sheet.append([title]); current_section_title_row = summary_sheet.max_row; merge_range = f"A{current_section_title_row}:E{current_section_title_row}";
            if "ROI Distribution" in title: merge_range = f"A{current_section_title_row}:G{current_section_title_row}" # Adjusted for removed buckets
            elif "Percentiles" in title: merge_range = f"A{current_section_title_row}:G{current_section_title_row}"
            summary_sheet.merge_cells(merge_range); cell_title = summary_sheet[f"A{current_section_title_row}"]; cell_title.font=SECTION_FONT; cell_title.fill=SECTION_FILL; cell_title.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP
            if data_rows_list:
                for r_idx, data_row_content in enumerate(data_rows_list):
                    padded_row = list(data_row_content) + [""] * (4 - len(data_row_content))
                    current_data_row_num = summary_sheet.max_row + 1
                    summary_sheet.append([padded_row[0], padded_row[1], "", padded_row[2], padded_row[3]])
                    summary_sheet[f"A{current_data_row_num}"].font = BOLD_FONT
                    summary_sheet[f"B{current_data_row_num}"].font = DATA_FONT
                    summary_sheet[f"D{current_data_row_num}"].font = BOLD_FONT
                    summary_sheet[f"E{current_data_row_num}"].font = DATA_FONT
                    for col_char_data in ['A', 'B', 'D', 'E']:
                        cell_data = summary_sheet[f"{col_char_data}{current_data_row_num}"]
                        cell_data.alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
                        cell_data.border = THIN_BORDER
                    if title == "Profile" and r_idx == 0: # Copy Score
                        score_val = summary_dict.get('copyability_score', 0)
                        score_cell_ref = summary_sheet.cell(row=current_data_row_num, column=2)
                        if score_val >= 80: fill, font_s = SCORE_EXCELLENT_FILL, SCORE_EXCELLENT_FONT
                        elif score_val >= 60: fill, font_s = SCORE_GOOD_FILL, SCORE_GOOD_FONT
                        elif score_val >= 40: fill, font_s = SCORE_AVERAGE_FILL, SCORE_AVERAGE_FONT
                        else: fill, font_s = SCORE_POOR_FILL, SCORE_POOR_FONT
                        score_cell_ref.fill = fill; score_cell_ref.font = font_s
                    # Removed green coloring for TP recommendations
                    if title == "Trading Performance":
                         # Winrate
                        if r_idx == 0 and isinstance(data_row_content[3], str) and "%" in data_row_content[3]: 
                            try: winrate_val = float(data_row_content[3].replace("%","")); winrate_cell_ref = summary_sheet.cell(row=current_data_row_num, column=5); winrate_cell_ref.font = WINRATE_GOOD_FONT if winrate_val >= 60 else (WINRATE_POOR_FONT if winrate_val < 40 else DATA_FONT)
                            except ValueError: pass
                         # Overall ROI & Median Position ROI
                        elif r_idx == 2:
                            for i_cell, (val_str, col_num) in enumerate([(data_row_content[1],2), (data_row_content[3],5)]):
                                if isinstance(val_str, str):
                                    if val_str == "Inf":
                                        cell_ref = summary_sheet.cell(row=current_data_row_num, column=col_num); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK
                                    elif "%" in val_str:
                                        try: val_float = float(val_str.replace("%","")); cell_ref = summary_sheet.cell(row=current_data_row_num, column=col_num); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK if val_float >= 50 else (EXCEL_FONT_RED_BOLD_DARK if val_float < 0 else DATA_FONT)
                                        except ValueError: pass
                         # Avg ROI
                        elif r_idx == 3:
                            val_str = data_row_content[1]
                            if isinstance(val_str, str) and "%" in val_str:
                                try: val_float = float(val_str.replace("%","")); cell_ref = summary_sheet.cell(row=current_data_row_num, column=2); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK if val_float >= 50 else (EXCEL_FONT_RED_BOLD_DARK if val_float < 0 else DATA_FONT)
                                except ValueError: pass
                         # PnL values
                        elif r_idx == 5 or r_idx == 6: 
                             for i_cell, (val_str, col_num) in enumerate([(data_row_content[1],2), (data_row_content[3],5)]):
                                if isinstance(val_str, str) and "$" in val_str: 
                                    try: val_float = float(val_str.replace("$","").replace(",","")); cell_ref = summary_sheet.cell(row=current_data_row_num, column=col_num); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK if val_float > 0 else (EXCEL_FONT_RED_BOLD_DARK if val_float < 0 else DATA_FONT)
                                    except ValueError: pass
                                elif isinstance(val_str, int) and data_row_content[2] == "Open Positions:": summary_sheet.cell(row=current_data_row_num, column=5).font = EXCEL_FONT_BLACK_BOLD_DEFAULT if val_str > 0 else DATA_FONT

            elif "ROI Distribution" in title:
                if summary_dict.get('total_tokens_traded',0) > 0:
                    roi_dist_headers = ["", "500%+", "100%-500%", "50%-100%", "0%-50%", "-50-0%", "-100--50%"]; summary_sheet.append(roi_dist_headers)
                    for cell_h in summary_sheet[summary_sheet.max_row]: cell_h.font=BOLD_FONT; cell_h.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell_h.border=THIN_BORDER
                    roi_buckets = summary_dict.get('roi_buckets',{}); bucket_keys_ordered = ['500+','100-500','50-100','0-50','-50-0','-100--50']; bucket_vals = [roi_buckets.get(k,0) for k in bucket_keys_ordered]; total_bucket_trades = sum(bucket_vals); bucket_pcts = [(v/total_bucket_trades*100) if total_bucket_trades>0 else 0 for v in bucket_vals]
                    summary_sheet.append(["Trades:"]+bucket_vals); current_r = summary_sheet.max_row; summary_sheet[f"A{current_r}"].font=BOLD_FONT; summary_sheet[f"A{current_r}"].alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; summary_sheet[f"A{current_r}"].border=THIN_BORDER
                    for i,val_item in enumerate(bucket_vals): cell=summary_sheet.cell(row=current_r,column=i+2, value=val_item); cell.fill=ROI_BUCKET_FILLS[i]; cell.font=DATA_FONT; cell.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell.border=THIN_BORDER
                    summary_sheet.append(["%:"]+[f"{p:.1f}%" for p in bucket_pcts]); current_r = summary_sheet.max_row; summary_sheet[f"A{current_r}"].font=BOLD_FONT; summary_sheet[f"A{current_r}"].alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; summary_sheet[f"A{current_r}"].border=THIN_BORDER
                    for i,val_str_fmt in enumerate([f"{p:.1f}%" for p in bucket_pcts]): cell=summary_sheet.cell(row=current_r,column=i+2, value=val_str_fmt); cell.fill=ROI_BUCKET_FILLS[i]; cell.font=DATA_FONT; cell.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell.border=THIN_BORDER
                else: summary_sheet.append(["N/A - No PnL-tracked positions for distribution."]); summary_sheet.merge_cells(start_row=summary_sheet.max_row, start_column=1, end_row=summary_sheet.max_row, end_column=7); summary_sheet.cell(row=summary_sheet.max_row, column=1).alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
            elif "Percentiles" in title:
                is_roi_percentiles = "ROI Percentiles" in title; percentile_headers = ["", "P10", "P25", "P50 (Median)", "P75", "P90", "P95"]; summary_sheet.append(percentile_headers)
                for cell_h in summary_sheet[summary_sheet.max_row]: cell_h.font=BOLD_FONT; cell_h.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell_h.border=THIN_BORDER
                p_keys = [f'{"roi_p" if is_roi_percentiles else "profit_p"}{p}{"" if is_roi_percentiles else "_usd"}' for p in [10,25,50,75,90,95]]; p_vals_raw = [summary_dict.get(k) for k in p_keys]
                
                formatted_p_vals = []
                for p_item in p_vals_raw:
                    if p_item is None or p_item == "N/A": formatted_p_vals.append("N/A")
                    elif isinstance(p_item, str) and p_item == "Inf": formatted_p_vals.append("Inf")
                    elif isinstance(p_item, (int, float)):
                        if is_roi_percentiles: formatted_p_vals.append(f'{p_item:.1f}%')
                        else: formatted_p_vals.append(f'{p_item:,.2f}')
                    else: formatted_p_vals.append("N/A")

                summary_sheet.append([f'{"ROI (%)" if is_roi_percentiles else "PnL ($)"}:'] + formatted_p_vals); current_r = summary_sheet.max_row
                summary_sheet[f"A{current_r}"].font=BOLD_FONT; summary_sheet[f"A{current_r}"].alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; summary_sheet[f"A{current_r}"].border=THIN_BORDER
                for i,val_fmt_str in enumerate(formatted_p_vals):
                    cell=summary_sheet.cell(row=current_r,column=i+2, value=val_fmt_str); cell.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell.border=THIN_BORDER
                    raw_val_for_color = p_vals_raw[i]
                    if isinstance(raw_val_for_color, (int, float)) and raw_val_for_color != float('inf'):
                        if raw_val_for_color >= (50 if is_roi_percentiles else 100): cell.fill=PERCENTILE_POSITIVE_HIGH_FILL; cell.font=SCORE_EXCELLENT_FONT
                        elif raw_val_for_color > 0: cell.fill=PERCENTILE_POSITIVE_LOW_FILL; cell.font=SCORE_AVERAGE_FONT
                        else: cell.fill=PERCENTILE_NEGATIVE_FILL; cell.font=SCORE_POOR_FONT
                    elif raw_val_for_color == float('inf'):
                        cell.fill=ROI_BUCKET_FILLS[-1] # 'Inf' color
                        cell.font=SCORE_EXCELLENT_FONT
                if summary_dict.get('total_tokens_traded',0) == 0: summary_sheet.cell(row=summary_sheet.max_row,column=1, value="N/A - No PnL-tracked positions."); summary_sheet.merge_cells(f"A{summary_sheet.max_row}:G{summary_sheet.max_row}"); summary_sheet.cell(row=summary_sheet.max_row, column=1).alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
            if title != "Trading Performance" or section_index < len(sections_data) -1 : summary_sheet.append([])
        
        warnings_text = summary_dict.get('warnings', '');
        if warnings_text and warnings_text.lower() != "none" and warnings_text.strip():
            summary_sheet.append([]); current_row_warnings = summary_sheet.max_row + 1; summary_sheet.append(["Warnings:", warnings_text]); summary_sheet.merge_cells(f"B{current_row_warnings}:E{current_row_warnings}")
            summary_sheet[f"A{current_row_warnings}"].font = BOLD_FONT; summary_sheet[f"A{current_row_warnings}"].alignment = SUMMARY_LABEL_ALIGNMENT; summary_sheet[f"A{current_row_warnings}"].border = THIN_BORDER
            warning_value_cell = summary_sheet[f"B{current_row_warnings}"]; warning_value_cell.font = WARNING_FONT; warning_value_cell.alignment = DEFAULT_CENTER_ALIGNMENT_WRAP; warning_value_cell.border = THIN_BORDER; summary_sheet.append([])

        for col_idx_summary_width in range(1, summary_sheet.max_column + 1):
            max_len_sw = 0; col_let_sw = get_column_letter(col_idx_summary_width)
            for cell_sw in summary_sheet[col_let_sw]:
                if col_let_sw == 'B' and cell_sw.row == (row_start_info): max_len_sw = max(max_len_sw, len(str(cell_sw.value or "")))
                elif cell_sw.value: max_len_sw = max(max_len_sw, len(str(cell_sw.value)))
            adj_w_sw = max(max_len_sw + 4, 10)
            if col_idx_summary_width in [1, 4]: adj_w_sw = min(adj_w_sw, 28) # Increased for longer labels
            elif col_idx_summary_width == 2: adj_w_sw = min(max(max_len_sw + 4, 25), 50) # Increased
            elif col_idx_summary_width == 5: adj_w_sw = min(adj_w_sw, 25) # Increased
            elif col_idx_summary_width == 3: adj_w_sw = 13
            elif col_idx_summary_width > 5: adj_w_sw = min(max(max_len_sw + 2, 12), 18)
            else: adj_w_sw = min(adj_w_sw, 20) # Increased
            summary_sheet.column_dimensions[col_let_sw].width = adj_w_sw


        # --- Trade History Sheet (Token Positions) ---
        trades_sheet = workbook.create_sheet("Token Positions History", 1)
        display_headers_trade_history = [TRADES_DISPLAY_NAMES_EXCEL.get(k, k) for k in TRADES_COLUMNS_EXCEL]
        trades_sheet.append(display_headers_trade_history)
        for cell_h in trades_sheet[1]:
            cell_h.font = TRADES_HEADER_FONT; cell_h.fill = TRADES_HEADER_FILL
            cell_h.alignment = TRADES_HEADER_ALIGNMENT; cell_h.border = THIN_BORDER

        if processed_all_trades_for_sheet:
            # Group trades by date for daily summaries
            from datetime import datetime
            from collections import defaultdict
            
            # Sort trades by date (newest first for logical flow)
            trades_with_dates = []
            for trade_item in processed_all_trades_for_sheet:
                # Extract date from first_buy_time or last_activity_or_sell_time
                date_str = trade_item.get('first_buy_time') or trade_item.get('last_activity_or_sell_time', '')
                if isinstance(date_str, str) and date_str:
                    try:
                        # Parse date string (format may vary, handle common formats)
                        if 'T' in date_str:
                            date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                        else:
                            date_obj = datetime.strptime(date_str[:10], '%Y-%m-%d')
                        date_key = date_obj.strftime('%Y-%m-%d')
                        trades_with_dates.append((date_key, date_obj, trade_item))
                    except:
                        # Fallback for unparseable dates
                        trades_with_dates.append(('Unknown', datetime.min, trade_item))
                else:
                    trades_with_dates.append(('Unknown', datetime.min, trade_item))
            
            # Sort by date (newest first)
            trades_with_dates.sort(key=lambda x: x[1], reverse=True)
            
            # Group by date
            daily_groups = defaultdict(list)
            for date_key, date_obj, trade_item in trades_with_dates:
                daily_groups[date_key].append(trade_item)
            
            # Add trades with daily summaries
            overall_row_idx = 0
            for date_key in sorted(daily_groups.keys(), reverse=True):  # Newest dates first
                daily_trades = daily_groups[date_key]
                
                # Calculate daily statistics
                daily_pnl = sum(float(trade.get('position_pnl_usd', 0) or 0) for trade in daily_trades)
                daily_tokens = len(daily_trades)
                winning_trades = sum(1 for trade in daily_trades if (trade.get('position_pnl_usd') or 0) > 0)
                daily_winrate = (winning_trades / daily_tokens * 100) if daily_tokens > 0 else 0
                
                # Calculate daily ROI (average of individual ROIs)
                valid_rois = []
                for trade in daily_trades:
                    roi = trade.get('position_pnl_roi_percent')
                    if roi is not None and roi != float('inf') and isinstance(roi, (int, float)):
                        valid_rois.append(float(roi))
                daily_roi = sum(valid_rois) / len(valid_rois) if valid_rois else 0
                
                # Add blank separator row
                if overall_row_idx > 0:  # Don't add blank row before first day
                    trades_sheet.append([""] * len(TRADES_COLUMNS_EXCEL))
                    trades_sheet.row_dimensions[trades_sheet.max_row].height = 8
                
                # Add daily summary row
                date_display = date_key if date_key != 'Unknown' else 'Date Unknown'
                summary_row = [
                    f"{date_display}",  # Status column shows date
                    f"Daily Summary",   # Symbol column
                    f"Tokens: {daily_tokens} | Wins: {winning_trades} | Winrate: {daily_winrate:.1f}%",  # Name column (summary info)
                    "",  # Contract address
                    "", "",  # Buys, Sells
                    "",  # Buy Cost
                    "",  # Total Value 
                    daily_roi,  # ROI
                    daily_pnl,  # PnL
                    "", "", "", "",  # Prices, tokens
                    "", "",  # Times
                    "", "",  # Hold time
                    "", "", "", ""   # Market caps (avg entry, avg sell, first entry, last exit)
                ]
                
                trades_sheet.append(summary_row)
                summary_row_num = trades_sheet.max_row
                trades_sheet.row_dimensions[summary_row_num].height = 20
                
                # Style the daily summary row
                for col_idx, cell_obj in enumerate(trades_sheet[summary_row_num], 1):
                    cell_obj.font = EXCEL_FONT_DARK_BOLD_DEFAULT
                    cell_obj.fill = EXCEL_SUBHEADER_FILL
                    cell_obj.border = THIN_BORDER
                    cell_obj.alignment = TRADES_DATA_ALIGNMENT
                    
                    original_key = TRADES_COLUMNS_EXCEL[col_idx - 1]
                    
                    # Format the summary values
                    if original_key == 'position_pnl_roi_percent' and isinstance(cell_obj.value, (int, float)):
                        cell_obj.number_format = '0.00"%"'
                        if cell_obj.value > 0:
                            cell_obj.font = Font(name='Calibri', size=11, bold=True, color="006100")
                        elif cell_obj.value < 0:
                            cell_obj.font = Font(name='Calibri', size=11, bold=True, color="9C0006")
                        else:
                            cell_obj.font = EXCEL_FONT_DARK_BOLD_DEFAULT
                    elif original_key == 'position_pnl_usd' and isinstance(cell_obj.value, (int, float)):
                        cell_obj.number_format = '$#,##0.00'
                        if cell_obj.value > 0:
                            cell_obj.font = Font(name='Calibri', size=11, bold=True, color="006100")
                        elif cell_obj.value < 0:
                            cell_obj.font = Font(name='Calibri', size=11, bold=True, color="9C0006")
                        else:
                            cell_obj.font = EXCEL_FONT_DARK_BOLD_DEFAULT
                    elif original_key in ['status', 'symbol', 'name']:
                        cell_obj.font = EXCEL_FONT_DARK_BOLD_DEFAULT

                # Add individual trades for this day
                for trade_idx, trade_item in enumerate(daily_trades):
                    data_row_to_append = []
                    for col_key in TRADES_COLUMNS_EXCEL:
                        value = trade_item.get(col_key)
                        # Convert None to 0 for percentage columns to avoid N/A display
                        if col_key in ['roundtrip_missed_profit_percent', 'actual_missed_profit_percent']:
                            if value is None or value == 'N/A' or (isinstance(value, str) and value.strip() == ''):
                                value = 0.0
                            # Debug log for actual_missed_profit_percent
                            if col_key == 'actual_missed_profit_percent' and trade_idx == 0:  # Log first trade only
                                symbol = trade_item.get('symbol', 'Unknown')
                                log_verbose(f"Excel write for {symbol}: actual_missed_profit_percent = {value} (type: {type(value)})")
                        data_row_to_append.append(value)
                    trades_sheet.append(data_row_to_append)
                    curr_row_num_sheet = trades_sheet.max_row
                    trades_sheet.row_dimensions[curr_row_num_sheet].height = 15
                    base_row_fill = ROW_FILL_EVEN if trade_idx % 2 == 0 else ROW_FILL_ODD

                    for col_idx_loop, cell_obj in enumerate(trades_sheet[curr_row_num_sheet], 1):
                        cell_obj.font = DATA_FONT; cell_obj.fill = base_row_fill
                        cell_obj.border = THIN_BORDER
                        original_key = TRADES_COLUMNS_EXCEL[col_idx_loop - 1]

                        if original_key == 'name': cell_obj.alignment = TRADES_TOKEN_NAME_ALIGNMENT
                        elif original_key == 'contract_address': cell_obj.alignment = TRADES_CONTRACT_ADDRESS_ALIGNMENT
                        else: cell_obj.alignment = TRADES_DATA_ALIGNMENT

                        if original_key == 'position_pnl_roi_percent': 
                            cell_obj.number_format = '0.00"%"'
                            if cell_obj.value == float('inf'): cell_obj.value = "Inf (Profit on 0 Cost)"
                        elif original_key == 'position_pnl_usd': cell_obj.number_format = '$#,##0.00'
                        elif original_key in ['avg_buy_price', 'current_or_avg_sell_price']: cell_obj.number_format = '0.00000000'
                        elif original_key in ['history_bought_cost_total', 'current_value_plus_sold_income', 'entry_market_cap', 'exit_or_current_market_cap', 'first_entry_market_cap', 'last_exit_market_cap']: cell_obj.number_format = '$#,##0.00'
                        elif original_key in ['tokens_bought_total', 'tokens_sold_total']: cell_obj.number_format = '#,##0.0000'
                        elif original_key == 'hold_time_minutes_current_or_final': cell_obj.number_format = '0.00'
                        elif original_key in ['num_buys_30d', 'num_sells_30d']: cell_obj.number_format = '0'
                        elif original_key in ['roundtrip_missed_profit_percent', 'actual_missed_profit_percent']: 
                            cell_obj.number_format = '0.00"%"'
                            # Ensure None values are displayed as 0
                            if cell_obj.value is None:
                                cell_obj.value = 0.0
                        
                        val_cond_fmt = cell_obj.value
                        if val_cond_fmt is None: continue

                        if original_key == 'status':
                            if val_cond_fmt == "Open": cell_obj.fill = STATUS_OPEN_FILL
                            elif val_cond_fmt == "Closed": cell_obj.fill = STATUS_CLOSED_FILL
                        
                        if original_key == 'position_pnl_roi_percent' and isinstance(val_cond_fmt, (float, int)):
                            if val_cond_fmt == float('inf') : cell_obj.fill = TRADE_POSITIVE_HIGH_FILL; cell_obj.font = EXCEL_FONT_GREEN_BOLD_DARK
                            elif val_cond_fmt >= 200 : cell_obj.fill = TRADE_POSITIVE_HIGH_FILL
                            elif val_cond_fmt >= 50 : cell_obj.fill = TRADE_POSITIVE_MEDIUM_FILL
                            elif val_cond_fmt > 0: cell_obj.fill = TRADE_POSITIVE_LOW_FILL
                            elif val_cond_fmt <= -50: cell_obj.fill = TRADE_NEGATIVE_HIGH_FILL
                            else: cell_obj.fill = TRADE_NEGATIVE_LOW_FILL
                            if val_cond_fmt != float('inf'): cell_obj.font = EXCEL_FONT_GREEN_BOLD_DARK if val_cond_fmt > 0 else (EXCEL_FONT_RED_BOLD_DARK if val_cond_fmt < 0 else DATA_FONT)
                        elif original_key == 'position_pnl_usd' and isinstance(val_cond_fmt, (float, int)):
                            if val_cond_fmt >= 1000: cell_obj.fill = TRADE_POSITIVE_HIGH_FILL
                            elif val_cond_fmt >= 100: cell_obj.fill = TRADE_POSITIVE_MEDIUM_FILL
                            elif val_cond_fmt > 0: cell_obj.fill = TRADE_POSITIVE_LOW_FILL
                            elif val_cond_fmt <= -500: cell_obj.fill = TRADE_NEGATIVE_HIGH_FILL
                            else: cell_obj.fill = TRADE_NEGATIVE_LOW_FILL
                            cell_obj.font = EXCEL_FONT_GREEN_BOLD_DARK if val_cond_fmt > 0 else (EXCEL_FONT_RED_BOLD_DARK if val_cond_fmt < 0 else DATA_FONT)
                        
                        # Yellow highlighting for specific trading patterns
                        elif original_key == 'num_buys_30d' and isinstance(val_cond_fmt, (int, float)) and val_cond_fmt > 6:
                            cell_obj.fill = EXCEL_YELLOW_FILL_BRIGHT
                        elif original_key == 'num_sells_30d' and isinstance(val_cond_fmt, (int, float)) and val_cond_fmt > 10:
                            cell_obj.fill = EXCEL_YELLOW_FILL_BRIGHT
                        elif original_key in ['tokens_bought_total', 'tokens_sold_total']:
                            # Find corresponding tokens_bought and tokens_sold values for comparison
                            tokens_bought = float(trade_item.get('tokens_bought_total', 0) or 0)
                            tokens_sold = float(trade_item.get('tokens_sold_total', 0) or 0)
                            # Only highlight tokens_sold column when sold > bought (not equal) and there were purchases
                            if (original_key == 'tokens_sold_total' and tokens_bought > 0 and 
                                tokens_sold > tokens_bought and abs(tokens_sold - tokens_bought) > 0.0001):
                                cell_obj.fill = EXCEL_YELLOW_FILL_BRIGHT
                        elif original_key == 'hold_time_minutes_current_or_final' and isinstance(val_cond_fmt, (float, int)) and val_cond_fmt < 1:
                            cell_obj.fill = EXCEL_YELLOW_FILL_BRIGHT
                        elif original_key == 'roundtrip_missed_profit_percent' and isinstance(val_cond_fmt, (float, int)) and val_cond_fmt >= 100:
                            cell_obj.fill = EXCEL_GREEN_FILL_MEDIUM
                
                overall_row_idx += 1
        else:
            trades_sheet.append(["No token positions with PnL-relevant activity found."])
            trades_sheet.merge_cells(f"A2:{get_column_letter(len(display_headers_trade_history))}2")
            trades_sheet['A2'].alignment = DEFAULT_CENTER_ALIGNMENT_WRAP

        # Improved adaptive column width calculation
        for idx_col_w, col_cells_w in enumerate(trades_sheet.columns, 1):
            max_len_cw = 0
            col_let_w = get_column_letter(idx_col_w)
            header_val_w = display_headers_trade_history[idx_col_w - 1] if idx_col_w - 1 < len(display_headers_trade_history) else ""
            
            # Start with header length
            max_len_cw = len(str(header_val_w))
            
            # Check all cell values in this column
            for cell_cw in col_cells_w[1:]:  # Skip header
                if cell_cw.value is not None:
                    cell_value_str = str(cell_cw.value)
                    # Handle different content types for better width estimation
                    if cell_cw.number_format:
                        if '0.00000000' in cell_cw.number_format:
                            # Crypto price format - fixed width
                            content_length = 12
                        elif '$' in cell_cw.number_format and isinstance(cell_cw.value, (int, float)):
                            # Dollar amounts
                            if abs(float(cell_cw.value)) >= 1000000:
                                content_length = 15
                            elif abs(float(cell_cw.value)) >= 1000:
                                content_length = 12
                            else:
                                content_length = 10
                        elif '%' in cell_cw.number_format:
                            # Percentage format
                            if cell_value_str == "Inf (Profit on 0 Cost)":
                                content_length = 22
                            else:
                                content_length = 8
                        elif '0.00' == cell_cw.number_format:
                            # Decimal numbers
                            content_length = max(len(cell_value_str), 8)
                        else:
                            content_length = len(cell_value_str)
                    else:
                        content_length = len(cell_value_str)
                    
                    max_len_cw = max(max_len_cw, content_length)
            
            # Apply smart column width with appropriate padding
            base_width = max_len_cw + 3  # Base padding
            
            # Column-specific adjustments
            curr_header_w = header_val_w
            if curr_header_w == TRADES_DISPLAY_NAMES_EXCEL.get('status'):
                final_width = max(base_width, 12)
            elif curr_header_w == TRADES_DISPLAY_NAMES_EXCEL.get('symbol'):
                final_width = max(base_width, 10)
            elif curr_header_w == TRADES_DISPLAY_NAMES_EXCEL.get('name'):
                final_width = min(max(base_width, 15), 35)  # Allow wider for token names
            elif curr_header_w == TRADES_DISPLAY_NAMES_EXCEL.get('contract_address'):
                final_width = max(base_width, 50)  # Contract addresses need full width
            elif curr_header_w in [TRADES_DISPLAY_NAMES_EXCEL.get('num_buys_30d'), TRADES_DISPLAY_NAMES_EXCEL.get('num_sells_30d')]:
                final_width = max(base_width, 8)
            elif "Time" in curr_header_w or "Last Activity" in curr_header_w:
                final_width = max(base_width, 16)
            elif "Price" in curr_header_w:
                final_width = max(base_width, 14)
            elif "ROI" in curr_header_w or "P/L" in curr_header_w:
                final_width = max(base_width, 12)
            elif "MCAP" in curr_header_w or "Cost" in curr_header_w or "Value" in curr_header_w:
                final_width = max(base_width, 14)
            elif "Hold" in curr_header_w:
                final_width = max(base_width, 12)
            else:
                final_width = min(max(base_width, 10), 25)  # Default range
            
            trades_sheet.column_dimensions[col_let_w].width = final_width

        # --- Open Positions Sheet (current holdings with cost basis) ---
        open_positions_sheet = workbook.create_sheet("Open Positions", 2)
        display_headers_open = [OPEN_POSITIONS_DISPLAY_NAMES_EXCEL.get(k, k) for k in OPEN_POSITIONS_COLUMNS_EXCEL]
        open_positions_sheet.append(display_headers_open)
        for cell_h_op in open_positions_sheet[1]:
            cell_h_op.font = TRADES_HEADER_FONT; cell_h_op.fill = TRADES_HEADER_FILL
            cell_h_op.alignment = TRADES_HEADER_ALIGNMENT; cell_h_op.border = THIN_BORDER

        if processed_open_positions_for_sheet:
            for data_row_idx_op, op_item in enumerate(processed_open_positions_for_sheet):
                data_row_to_append_op = [op_item.get(col_key_op) for col_key_op in OPEN_POSITIONS_COLUMNS_EXCEL]
                open_positions_sheet.append(data_row_to_append_op)
                current_row_num_op = open_positions_sheet.max_row
                open_positions_sheet.row_dimensions[current_row_num_op].height = 15
                base_row_fill_op = ROW_FILL_EVEN if data_row_idx_op % 2 == 0 else ROW_FILL_ODD

                for col_idx_op, cell_obj_op in enumerate(open_positions_sheet[current_row_num_op], 1):
                    cell_obj_op.font = DATA_FONT; cell_obj_op.fill = base_row_fill_op
                    cell_obj_op.border = THIN_BORDER
                    original_key_op = OPEN_POSITIONS_COLUMNS_EXCEL[col_idx_op - 1]

                    if original_key_op == 'name': cell_obj_op.alignment = TRADES_TOKEN_NAME_ALIGNMENT
                    elif original_key_op == 'contract_address': cell_obj_op.alignment = TRADES_CONTRACT_ADDRESS_ALIGNMENT
                    else: cell_obj_op.alignment = TRADES_DATA_ALIGNMENT

                    if original_key_op in ['cost_basis_usd', 'current_value_usd', 'unrealized_pnl_usd_open']: cell_obj_op.number_format = '$#,##0.00'
                    elif original_key_op == 'avg_buy_price_open': cell_obj_op.number_format = '0.00000000'
                    elif original_key_op == 'amount_held': cell_obj_op.number_format = '#,##0.0000'
                    elif original_key_op == 'unrealized_roi_percent_open': cell_obj_op.number_format = '0.00"%"'
                    
                    val_cond_fmt_op = cell_obj_op.value
                    if val_cond_fmt_op is None: continue

                    if original_key_op == 'unrealized_pnl_usd_open' or original_key_op == 'unrealized_roi_percent_open':
                        try:
                            val_pnl = float(val_cond_fmt_op)
                            is_roi = original_key_op == 'unrealized_roi_percent_open'
                            threshold_high = 100 if is_roi else 500; threshold_med = 20 if is_roi else 50
                            if val_pnl >= threshold_high: cell_obj_op.fill = TRADE_POSITIVE_HIGH_FILL; cell_obj_op.font = EXCEL_FONT_GREEN_BOLD_DARK
                            elif val_pnl >= threshold_med: cell_obj_op.fill = TRADE_POSITIVE_MEDIUM_FILL; cell_obj_op.font = EXCEL_FONT_GREEN_BOLD_DARK
                            elif val_pnl > 0: cell_obj_op.fill = TRADE_POSITIVE_LOW_FILL
                            elif val_pnl <= -(threshold_high if is_roi else 200): cell_obj_op.fill = TRADE_NEGATIVE_HIGH_FILL; cell_obj_op.font = EXCEL_FONT_RED_BOLD_DARK
                            elif val_pnl < 0: cell_obj_op.fill = TRADE_NEGATIVE_LOW_FILL; cell_obj_op.font = Font(bold=False, color="9C0006")
                        except (ValueError, TypeError): pass
        else:
            open_positions_sheet.append(["No open positions with cost basis found."])
            if display_headers_open: open_positions_sheet.merge_cells(f"A2:{get_column_letter(len(display_headers_open))}2")
            open_positions_sheet['A2'].alignment = DEFAULT_CENTER_ALIGNMENT_WRAP; open_positions_sheet['A2'].font = DATA_FONT

        # Improved adaptive column width calculation for open positions
        for idx_col_op, col_cells_op in enumerate(open_positions_sheet.columns, 1):
            max_len_op = 0
            col_let_op = get_column_letter(idx_col_op)
            header_val_op = display_headers_open[idx_col_op - 1] if idx_col_op - 1 < len(display_headers_open) else ""
            
            # Start with header length
            max_len_op = len(str(header_val_op))
            
            # Check all cell values in this column
            for cell_op in col_cells_op[1:]:  # Skip header
                if cell_op.value is not None:
                    cell_value_str = str(cell_op.value)
                    # Handle different content types for better width estimation
                    if cell_op.number_format:
                        if '0.00000000' in cell_op.number_format:
                            # Crypto price format
                            content_length = 12
                        elif '$' in cell_op.number_format and isinstance(cell_op.value, (int, float)):
                            # Dollar amounts
                            if abs(float(cell_op.value)) >= 1000000:
                                content_length = 15
                            elif abs(float(cell_op.value)) >= 1000:
                                content_length = 12
                            else:
                                content_length = 10
                        elif '%' in cell_op.number_format:
                            # Percentage format
                            content_length = 8
                        elif '#,##0.0000' in cell_op.number_format:
                            # Token amounts
                            content_length = max(len(cell_value_str), 10)
                        else:
                            content_length = len(cell_value_str)
                    else:
                        content_length = len(cell_value_str)
                    
                    max_len_op = max(max_len_op, content_length)
            
            # Apply smart column width with appropriate padding
            base_width = max_len_op + 3  # Base padding
            
            # Column-specific adjustments for open positions
            curr_header_op = header_val_op
            if curr_header_op == OPEN_POSITIONS_DISPLAY_NAMES_EXCEL.get('symbol'):
                final_width = max(base_width, 10)
            elif curr_header_op == OPEN_POSITIONS_DISPLAY_NAMES_EXCEL.get('name'):
                final_width = min(max(base_width, 15), 35)  # Allow wider for token names
            elif curr_header_op == OPEN_POSITIONS_DISPLAY_NAMES_EXCEL.get('contract_address'):
                final_width = max(base_width, 50)  # Contract addresses need full width
            elif "Time" in curr_header_op or "Active" in curr_header_op:
                final_width = max(base_width, 16)
            elif "Price" in curr_header_op:
                final_width = max(base_width, 14)
            elif "ROI" in curr_header_op or "P/L" in curr_header_op:
                final_width = max(base_width, 12)
            elif "Cost" in curr_header_op or "Value" in curr_header_op:
                final_width = max(base_width, 14)
            elif "Amount" in curr_header_op:
                final_width = max(base_width, 12)
            else:
                final_width = min(max(base_width, 10), 25)  # Default range
            
            open_positions_sheet.column_dimensions[col_let_op].width = final_width

        # Remove default sheet created by ExcelWriter
        if 'Sheet' in workbook.sheetnames:
            workbook.remove(workbook['Sheet'])

    log_info(f"Generated comprehensive Excel analysis file: {filename}")
    return filename

def generate_excel_for_summaries(list_of_summary_dicts: List[Dict], filename: str, sheet_title: str) -> Optional[str]:
    if not list_of_summary_dicts:
        log_warn("No summary data to generate Excel.")
        return None

    data_for_df = [{COLUMN_MAPPING_EXCEL[key]: summary_item.get(key, "N/A") for key in COLUMN_MAPPING_EXCEL.keys()} for summary_item in list_of_summary_dicts]
    df_final = pd.DataFrame(data_for_df, columns=[COLUMN_MAPPING_EXCEL[key] for key in COLUMN_MAPPING_EXCEL.keys()])

    script_dir = os.path.dirname(__file__) if '__file__' in locals() else os.getcwd()
    filepath = os.path.join(script_dir, filename)

    try:
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            df_final.to_excel(writer, sheet_name=sheet_title[:30], index=False)
            workbook = writer.book
            worksheet = writer.sheets[sheet_title[:30]]
            
            # Remove default sheet created by ExcelWriter
            if 'Sheet' in workbook.sheetnames:
                workbook.remove(workbook['Sheet'])

            for cell in worksheet[1]:
                cell.font = EXCEL_FONT_DARK_BOLD_DEFAULT
                cell.fill = EXCEL_HEADER_FILL
                cell.alignment = EXCEL_ALIGN_CENTER_CENTER_WRAP
                cell.border = EXCEL_BORDER_THIN_ALL_SIDES

            for row_idx, row in enumerate(worksheet.iter_rows(min_row=2, values_only=False), start=2):
                row_fill = EXCEL_ROW_FILL_EVEN if (row_idx - 1) % 2 == 0 else EXCEL_ROW_FILL_ODD
                for col_idx, cell in enumerate(row):
                    cell.font = EXCEL_FONT_BLACK_NORMAL_DEFAULT
                    cell.border = EXCEL_BORDER_THIN_ALL_SIDES
                    cell.fill = row_fill
                    cell.alignment = EXCEL_ALIGN_RIGHT_CENTER_NOWRAP if isinstance(cell.value, (int, float)) and cell.value != float('inf') else EXCEL_ALIGN_LEFT_CENTER_WRAP
                    
                    if cell.value == float('inf'):
                        cell.value = "Inf"
                        cell.alignment = EXCEL_ALIGN_LEFT_CENTER_WRAP

            for col_idx_width, column_cells_width in enumerate(worksheet.columns):
                max_length = 0
                column_letter_width = get_column_letter(col_idx_width + 1)
                header_name_width = worksheet.cell(row=1, column=col_idx_width + 1).value
                if header_name_width: 
                    max_length = len(str(header_name_width))
                for cell_in_col_width in column_cells_width[1:]:
                    if cell_in_col_width.value:
                        max_length = max(max_length, len(str(cell_in_col_width.value)))
                adjusted_width = (max_length + 2.5)
                worksheet.column_dimensions[column_letter_width].width = min(max(adjusted_width, 12), 25)
        log_info(f"Generated Excel summary: {filepath}")
        return filepath
    except Exception as e:
        log_error(f"Error generating Excel summary: {e}")
        import traceback
        traceback.print_exc()
        return None


def generate_enhanced_multi_wallet_excel(results_with_raw_data: List[Dict], filename: str) -> Optional[str]:
    """
    Generate enhanced multi-wallet Excel with priority columns and detailed sheets for each wallet
    
    Args:
        results_with_raw_data: List of dicts containing:
            - summary_dict: Wallet summary data
            - raw_data: Raw trading data for detailed analysis
            - wallet_address: Wallet address
    """
    if not results_with_raw_data:
        log_warn("No data to generate enhanced multi-wallet Excel.")
        return None

    script_dir = os.path.dirname(__file__) if '__file__' in locals() else os.getcwd()
    filepath = os.path.join(script_dir, filename)

    try:
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            workbook = writer.book
            
            # Remove default sheet created by ExcelWriter
            if 'Sheet' in workbook.sheetnames:
                workbook.remove(workbook['Sheet'])

            # === OVERVIEW SHEET WITH PRIORITY COLUMNS ===
            summary_dicts = [result['summary_dict'] for result in results_with_raw_data if result.get('summary_dict')]
            
            if summary_dicts:
                # Build priority rows with full TP details
                priority_data = []
                for summary_dict in summary_dicts:
                    tp_rec = summary_dict.get('tp_recommendations', {}) if isinstance(summary_dict.get('tp_recommendations'), dict) else {}

                    enriched = {
                        **summary_dict,
                        'trader_profile': tp_rec.get('trader_profile', 'N/A'),
                        'strategy_recommendation': tp_rec.get('strategy_recommendation', 'N/A'),
                        'avg_missed_profit': summary_dict.get('avg_missed_profit', tp_rec.get('avg_missed_profit', 'N/A')),
                        'median_missed_profit': summary_dict.get('median_missed_profit', tp_rec.get('median_missed_profit', 'N/A')),
                        # Dynamic TP levels (formatted)
                        **{f'dynamic_tp{i+1}': (tp_rec.get('dynamic', {}).get('formatted_tps', [])[:6] + ["N/A"]*6)[i] for i in range(6)},
                        'moonbag_dynamic': f"{tp_rec.get('dynamic', {}).get('moonbag_percent', 'N/A'):.1f}%" if isinstance(tp_rec.get('dynamic', {}).get('moonbag_percent', None), (int, float)) else tp_rec.get('dynamic', {}).get('moonbag_percent', 'N/A'),
                        # Conservative TP levels (formatted)
                        **{f'conservative_tp{i+1}': (tp_rec.get('conservative', {}).get('formatted_tps', [])[:6] + ["N/A"]*6)[i] for i in range(6)},
                        'moonbag_conservative': f"{tp_rec.get('conservative', {}).get('moonbag_percent', 'N/A'):.1f}%" if isinstance(tp_rec.get('conservative', {}).get('moonbag_percent', None), (int, float)) else tp_rec.get('conservative', {}).get('moonbag_percent', 'N/A'),
                    }

                    row_data = {PRIORITY_COLUMN_MAPPING_EXCEL[key]: enriched.get(key, "N/A") for key in PRIORITY_COLUMN_MAPPING_EXCEL.keys()}
                    priority_data.append(row_data)
                
                df_overview = pd.DataFrame(priority_data, columns=list(PRIORITY_COLUMN_MAPPING_EXCEL.values()))
                # Write as 'Overview' (matches simple multi-wallet workbook)
                df_overview.to_excel(writer, sheet_name="Overview", index=False)
                
                # Style the summary sheet
                overview_sheet = writer.sheets["Overview"]
                _style_multi_wallet_sheet(overview_sheet, "overview")
            
            # === INDIVIDUAL WALLET DETAIL SHEETS ===
            for i, result in enumerate(results_with_raw_data, 1):
                summary_dict = result.get('summary_dict')
                raw_data = result.get('raw_data')
                wallet_address = result.get('wallet_address', f'Wallet_{i}')
                
                if not summary_dict:
                    continue
                
                # Create sheet name (max 31 chars for Excel)
                short_addr = f"{wallet_address[:6]}...{wallet_address[-4:]}" if len(wallet_address) > 10 else wallet_address
                sheet_name = f"W{i}_{short_addr}"[:31]
                
                # Generate individual wallet analysis (similar to single wallet Excel)
                try:
                    _generate_individual_wallet_sheet(writer, summary_dict, raw_data, sheet_name)
                except Exception as e:
                    log_warn(f"Failed to generate detailed sheet for {short_addr}: {e}")
                    continue
        
        log_info(f"Generated enhanced multi-wallet Excel: {filepath}")
        return filepath
        
    except Exception as e:
        log_error(f"Error generating enhanced multi-wallet Excel: {e}")
        import traceback
        traceback.print_exc()
        return None


def _style_multi_wallet_sheet(worksheet, sheet_type="overview"):
    """Apply professional styling to multi-wallet Excel sheets"""
    try:
        # Style headers
        for cell in worksheet[1]:
            cell.font = EXCEL_FONT_DARK_BOLD_DEFAULT
            cell.fill = EXCEL_HEADER_FILL
            cell.alignment = EXCEL_ALIGN_CENTER_CENTER_WRAP
            cell.border = EXCEL_BORDER_THIN_ALL_SIDES

        # Style data rows with alternating colors and conditional formatting
        for row_idx, row in enumerate(worksheet.iter_rows(min_row=2, values_only=False), start=2):
            row_fill = EXCEL_ROW_FILL_EVEN if (row_idx - 1) % 2 == 0 else EXCEL_ROW_FILL_ODD
            
            for col_idx, cell in enumerate(row):
                cell.font = EXCEL_FONT_BLACK_NORMAL_DEFAULT
                cell.border = EXCEL_BORDER_THIN_ALL_SIDES
                cell.fill = row_fill
                cell.alignment = EXCEL_ALIGN_RIGHT_CENTER_NOWRAP if isinstance(cell.value, (int, float)) and cell.value != float('inf') else EXCEL_ALIGN_LEFT_CENTER_WRAP
                
                # Handle infinity values
                if cell.value == float('inf'):
                    cell.value = "Inf"
                    cell.alignment = EXCEL_ALIGN_LEFT_CENTER_WRAP
                
                # Apply conditional formatting for key columns
                if sheet_type == "overview":
                    header_value = worksheet.cell(row=1, column=col_idx + 1).value
                    
                    # Copy Score coloring
                    if header_value == "Copy Score" and isinstance(cell.value, (int, float)):
                        score = float(cell.value)
                        if score >= 80:
                            cell.fill = EXCEL_GREEN_FILL_STRONG
                            cell.font = EXCEL_FONT_GREEN_BOLD_DARK
                        elif score >= 60:
                            cell.fill = EXCEL_GREEN_FILL_MEDIUM
                            cell.font = EXCEL_FONT_GREEN_BOLD_DARK
                        elif score >= 40:
                            cell.fill = EXCEL_YELLOW_FILL_LIGHT
                            cell.font = EXCEL_FONT_BLACK_NORMAL_DEFAULT
                        else:
                            cell.fill = EXCEL_RED_FILL_MEDIUM
                            cell.font = EXCEL_FONT_RED_BOLD_DARK
                    
                    # ROI coloring
                    elif "ROI" in str(header_value) and isinstance(cell.value, (int, float)):
                        roi = float(cell.value)
                        if roi >= 100:
                            cell.font = EXCEL_FONT_GREEN_BOLD_DARK
                        elif roi >= 50:
                            cell.font = EXCEL_FONT_GREEN_BOLD_DARK
                        elif roi < 0:
                            cell.font = EXCEL_FONT_RED_BOLD_DARK
                    
                    # Winrate coloring
                    elif header_value == "Winrate (%)" and isinstance(cell.value, (int, float)):
                        winrate = float(cell.value)
                        if winrate >= 70:
                            cell.font = EXCEL_FONT_GREEN_BOLD_DARK
                        elif winrate < 40:
                            cell.font = EXCEL_FONT_RED_BOLD_DARK

        # Smart column width adjustment based on content and column type
        for col_idx, column_cells in enumerate(worksheet.columns):
            max_length = 0
            column_letter = get_column_letter(col_idx + 1)
            
            # Get header value for column-specific adjustments
            header_cell = worksheet.cell(row=1, column=col_idx + 1)
            header_value = str(header_cell.value) if header_cell.value else ""
            
            # Check header length
            if header_cell.value:
                max_length = len(str(header_cell.value))
            
            # Check data cell lengths
            for cell in column_cells[1:]:
                if cell.value:
                    cell_str = str(cell.value)
                    # For currency values, consider the formatted length
                    if "$" in cell_str and "," in cell_str:
                        max_length = max(max_length, len(cell_str))
                    else:
                        max_length = max(max_length, len(cell_str))
            
            # Column-specific width adjustments
            base_width = max_length + 3
            
            if "Wallet Address" in header_value:
                final_width = max(base_width, 50)  # Wallet addresses need full width
            elif "Copy Score" in header_value:
                final_width = max(base_width, 12)
            elif "ROI" in header_value:
                final_width = max(base_width, 12)
            elif "P/L" in header_value or "Investment" in header_value or "Return" in header_value:
                final_width = max(base_width, 16)  # Currency values need more space
            elif "Winrate" in header_value:
                final_width = max(base_width, 10)
            elif "Positions" in header_value or "Wins" in header_value or "Losses" in header_value:
                final_width = max(base_width, 10)
            elif "Time Period" in header_value:
                final_width = max(base_width, 12)
            elif "Last Activity" in header_value:
                final_width = max(base_width, 18)
            elif "MCAP" in header_value:
                final_width = max(base_width, 16)
            elif "Hold" in header_value:
                final_width = max(base_width, 14)
            elif "Type" in header_value or "Risk" in header_value or "Activity" in header_value:
                final_width = max(base_width, 16)
            elif "Streak" in header_value:
                final_width = max(base_width, 12)
            elif "Ratio" in header_value:
                final_width = max(base_width, 12)
            else:
                final_width = min(max(base_width, 12), 25)  # Default range
            
            # Apply the calculated width
            worksheet.column_dimensions[column_letter].width = min(final_width, 60)  # Cap at 60 for very long content
            
    except Exception as e:
        log_warn(f"Error styling multi-wallet sheet: {e}")


def generate_simple_multi_wallet_excel_with_advanced_styling(summary_dicts: List[Dict], filename: str) -> Optional[str]:
    """
    Generate simple multi-wallet Excel with same styling and format as advanced version (overview sheet only)
    """
    if not summary_dicts:
        log_warn("No data to generate simple multi-wallet Excel.")
        return None

    script_dir = os.path.dirname(__file__) if '__file__' in locals() else os.getcwd()
    filepath = os.path.join(script_dir, filename)

    try:
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            workbook = writer.book
            
            # Remove default sheet created by ExcelWriter
            if 'Sheet' in workbook.sheetnames:
                workbook.remove(workbook['Sheet'])

            # === OVERVIEW SHEET WITH PRIORITY COLUMNS (SAME AS ADVANCED) ===
            # Create data with priority column order (exactly same as advanced version)
            priority_data = []
            for summary_dict in summary_dicts:
                row_data = {}
                for key in PRIORITY_COLUMN_MAPPING_EXCEL.keys():
                    row_data[PRIORITY_COLUMN_MAPPING_EXCEL[key]] = summary_dict.get(key, "N/A")
                priority_data.append(row_data)
            
            df_overview = pd.DataFrame(priority_data, columns=list(PRIORITY_COLUMN_MAPPING_EXCEL.values()))
            df_overview.to_excel(writer, sheet_name="Overview", index=False)
            
            # Style the overview sheet (exactly same as advanced version)
            overview_sheet = writer.sheets["Overview"]
            _style_multi_wallet_sheet(overview_sheet, "overview")
        
        log_info(f"Generated simple multi-wallet Excel with advanced styling: {filepath}")
        return filepath
        
    except Exception as e:
        log_error(f"Error generating simple multi-wallet Excel with advanced styling: {e}")
        import traceback
        traceback.print_exc()
        return None


def _generate_individual_wallet_sheet(writer, summary_dict, raw_data, sheet_name):
    """Generate individual wallet detail sheet exactly matching normal wallet scan format"""
    try:
        workbook = writer.book
        summary_sheet = workbook.create_sheet(sheet_name)
        
        # Define styling variables for this function scope
        DEFAULT_CENTER_ALIGNMENT_WRAP = EXCEL_ALIGN_CENTER_CENTER_WRAP
        SUMMARY_LABEL_ALIGNMENT = EXCEL_ALIGN_LEFT_CENTER_WRAP
        TRADES_HEADER_FONT = EXCEL_FONT_WHITE_BOLD_DEFAULT
        TRADES_HEADER_FILL = EXCEL_HEADER_FILL
        TRADES_HEADER_ALIGNMENT = EXCEL_ALIGN_CENTER_CENTER_WRAP
        TRADES_TOKEN_NAME_ALIGNMENT = EXCEL_ALIGN_LEFT_CENTER_WRAP
        TRADES_CONTRACT_ADDRESS_ALIGNMENT = EXCEL_ALIGN_LEFT_CENTER_WRAP
        TRADES_DATA_ALIGNMENT = EXCEL_ALIGN_CENTER_CENTER_WRAP
        
        # Enhanced color mapping for scoring and performance
        SCORE_EXCELLENT_FILL = EXCEL_GREEN_FILL_STRONG
        SCORE_GOOD_FILL = EXCEL_GREEN_FILL_MEDIUM
        SCORE_AVERAGE_FILL = EXCEL_YELLOW_FILL_LIGHT
        SCORE_POOR_FILL = EXCEL_RED_FILL_MEDIUM
        SCORE_EXCELLENT_FONT = EXCEL_FONT_GREEN_BOLD_DARK
        SCORE_GOOD_FONT = EXCEL_FONT_GREEN_BOLD_DARK
        SCORE_AVERAGE_FONT = EXCEL_FONT_BLACK_NORMAL_DEFAULT
        SCORE_POOR_FONT = EXCEL_FONT_RED_BOLD_DARK
        WINRATE_GOOD_FONT = EXCEL_FONT_GREEN_BOLD_DARK
        WINRATE_POOR_FONT = EXCEL_FONT_RED_BOLD_DARK
        
        # ROI and performance color mapping
        ROI_BUCKET_FILLS = [EXCEL_GREEN_FILL_STRONG, EXCEL_GREEN_FILL_MEDIUM, EXCEL_GREEN_FILL_LIGHT, EXCEL_YELLOW_FILL_LIGHT, EXCEL_RED_FILL_MEDIUM, EXCEL_RED_FILL_STRONG]
        PERCENTILE_POSITIVE_HIGH_FILL = EXCEL_GREEN_FILL_STRONG
        PERCENTILE_POSITIVE_LOW_FILL = EXCEL_GREEN_FILL_LIGHT
        PERCENTILE_NEGATIVE_FILL = EXCEL_RED_FILL_MEDIUM
        
        # Trading performance colors
        TRADE_POSITIVE_HIGH_FILL = EXCEL_GREEN_FILL_STRONG
        TRADE_POSITIVE_MEDIUM_FILL = EXCEL_GREEN_FILL_MEDIUM
        TRADE_POSITIVE_LOW_FILL = EXCEL_GREEN_FILL_LIGHT
        TRADE_NEGATIVE_HIGH_FILL = EXCEL_RED_FILL_STRONG
        TRADE_NEGATIVE_LOW_FILL = EXCEL_RED_FILL_MEDIUM
        
        # Status and row colors
        STATUS_OPEN_FILL = EXCEL_YELLOW_FILL_LIGHT 
        STATUS_CLOSED_FILL = EXCEL_ROW_FILL_EVEN
        ROW_FILL_EVEN = EXCEL_ROW_FILL_EVEN
        ROW_FILL_ODD = EXCEL_ROW_FILL_ODD

        # Better border and font mappings
        THIN_BORDER = EXCEL_BORDER_THIN_ALL_SIDES
        BOLD_FONT = EXCEL_FONT_BLACK_BOLD_DEFAULT
        DATA_FONT = EXCEL_FONT_BLACK_NORMAL_DEFAULT
        
        # Section styling mappings
        SECTION_FONT = EXCEL_FONT_WHITE_BOLD_DEFAULT
        SECTION_FILL = EXCEL_SUBHEADER_FILL
        WARNING_FONT = EXCEL_FONT_RED_BOLD_DARK
        
        # Title Section - exactly like normal wallet scan
        summary_sheet.append(["WALLET ANALYSIS SUMMARY"])
        title_cell = summary_sheet["A1"]
        title_cell.font = EXCEL_FONT_DARK_BOLD_DEFAULT
        title_cell.fill = EXCEL_HEADER_FILL
        title_cell.alignment = EXCEL_ALIGN_CENTER_CENTER_WRAP
        title_cell.border = EXCEL_BORDER_THIN_ALL_SIDES
        summary_sheet.merge_cells("A1:E1")
        summary_sheet.row_dimensions[1].height = 30
        
        summary_sheet.append([])  # Empty row for spacing
        
        # Wallet Information Section - exactly like normal wallet scan
        row_start_info = summary_sheet.max_row + 1
        info_data = [
            ("Wallet Address:", summary_dict.get('wallet_address','N/A')), 
            ("Time Period:", summary_dict.get('time_period','N/A')), 
            ("Analysis Date:", summary_dict.get('analysis_date','N/A'))
        ]
        for r_offset, (label, value) in enumerate(info_data):
            current_row = row_start_info + r_offset
            summary_sheet.cell(row=current_row, column=1, value=label)
            summary_sheet.cell(row=current_row, column=2, value=value)
            summary_sheet[f"A{current_row}"].font = EXCEL_FONT_BLACK_BOLD_DEFAULT
            summary_sheet[f"A{current_row}"].alignment = SUMMARY_LABEL_ALIGNMENT
            summary_sheet[f"B{current_row}"].font = EXCEL_FONT_BLACK_NORMAL_DEFAULT
            summary_sheet[f"B{current_row}"].alignment = SUMMARY_LABEL_ALIGNMENT if r_offset == 0 else DEFAULT_CENTER_ALIGNMENT_WRAP
            summary_sheet[f"A{current_row}"].border = EXCEL_BORDER_THIN_ALL_SIDES
            summary_sheet[f"B{current_row}"].border = EXCEL_BORDER_THIN_ALL_SIDES
        summary_sheet.append([])
        
        # Helper function for time formatting - exactly like normal wallet scan
        def _format_excel_time(minutes_val):
            if minutes_val is None or not isinstance(minutes_val, (int, float)) or minutes_val == "N/A" or math.isnan(minutes_val):
                return "N/A"
            minutes_val = float(minutes_val)
            if minutes_val == 0: return "0 mins"
            elif minutes_val < 1: return f"{minutes_val*60:.0f} secs"
            elif minutes_val < 60: return f"{minutes_val:.1f} mins"
            elif minutes_val < 1440: return f"{minutes_val/60:.1f} hrs"
            else: return f"{minutes_val/1440:.1f} days"

        avg_hold_time_formatted = _format_excel_time(summary_dict.get('avg_hold_time_mins'))
        median_hold_time_formatted = _format_excel_time(summary_dict.get('median_hold_time_mins'))

        # ------------------------------------------------------------
        # Take-profit strategy – prefer advanced pre-computed values
        # ------------------------------------------------------------
        if isinstance(summary_dict.get("tp_recommendations"), dict):
            tp_recommendations = summary_dict["tp_recommendations"]
        else:
            try:
                # Fallback: quick / simple calculation (no external OHLCV calls)
                tp_recommendations = _calculate_simple_tp_recommendations(summary_dict)
            except Exception as e:
                log_warn(f"Error calculating fallback TP recommendations: {e}")
                tp_recommendations = _get_default_tp_strategies()
        
        # Define all sections exactly like normal wallet scan
        sections_data = [
            ("Profile", [("Copy Score:", summary_dict.get('copyability_score',0), "Type:", summary_dict.get('profile_label','N/A')), ("Risk:", summary_dict.get('risk_label','N/A'), "Activity:", summary_dict.get('activity_label','N/A')),]),
            ("Trading Performance", [
                ("Positions:", summary_dict.get('total_tokens_traded',0), "Winrate:", f"{summary_dict.get('winrate',0):.2f}%" if summary_dict.get('total_tokens_traded',0) > 0 else "N/A"), 
                ("Wins:", summary_dict.get('winning_trades',0), "Losses:", summary_dict.get('losing_trades',0)), 
                ("ROI:", f"{summary_dict.get('overall_roi',0):.2f}%" if summary_dict.get('overall_roi') != float('inf') else "Inf", "Median ROI:", f"{summary_dict.get('median_trade_roi',0):.2f}%" if summary_dict.get('total_tokens_traded',0) > 0 else "N/A"), 
                ("Avg ROI:", f"{summary_dict.get('avg_trade_roi',0):.2f}%" if summary_dict.get('total_tokens_traded',0) > 0 else "N/A", "", ""), 
                ("Investment:", f"${summary_dict.get('total_investment',0):,.2f}", "Return:", f"${summary_dict.get('total_return',0):,.2f}"), 
                ("Realized P/L:", f"${summary_dict.get('total_realized_pnl_usd',0):,.2f}", "Unrealized P/L:", f"${summary_dict.get('total_unrealized_pnl_usd',0):,.2f}"), 
                ("Net P/L:", f"${summary_dict.get('net_pnl_sum_components_usd',0):,.2f}", "Open Positions:", summary_dict.get('num_open_positions',0)), 
                ("Win Streak:", summary_dict.get('max_winning_streak',0), "Loss Streak:", summary_dict.get('max_losing_streak',0)), 
                ("Last Activity:", summary_dict.get('last_trade','N/A'), "Sell/Buy Ratio:", f"{summary_dict.get('sells_buys_ratio',0):.2f}" if summary_dict.get('total_buys',0) > 0 else "N/A")
            ]),
            ("Dynamic TP Strategy (Aggressive)", [
                ("Trader Profile:", tp_recommendations.get('trader_profile', 'N/A'), "", ""),
                ("Avg MAX Potential:", f"{tp_recommendations.get('avg_max_potential', tp_recommendations.get('raw_avg_missed_profit', 100)):.1f}%", "Median MAX Potential:", f"{tp_recommendations.get('median_max_potential', tp_recommendations.get('median_missed_profit', 100)):.1f}%"),
                ("Avg Actual Missed:", f"{tp_recommendations.get('avg_actual_missed', tp_recommendations.get('raw_avg_missed_profit', 100)):.1f}%", "Median Actual Missed:", f"{tp_recommendations.get('median_actual_missed', tp_recommendations.get('median_missed_profit', 100)):.1f}%"),
                ("TP1:", tp_recommendations.get('dynamic', {}).get('formatted_tps', ['N/A'])[0] if len(tp_recommendations.get('dynamic', {}).get('formatted_tps', [])) > 0 else "N/A", 
                 "TP4:", tp_recommendations.get('dynamic', {}).get('formatted_tps', ['N/A']*4)[3] if len(tp_recommendations.get('dynamic', {}).get('formatted_tps', [])) > 3 else "N/A"),
                ("TP2:", tp_recommendations.get('dynamic', {}).get('formatted_tps', ['N/A']*2)[1] if len(tp_recommendations.get('dynamic', {}).get('formatted_tps', [])) > 1 else "N/A", 
                 "TP5:", tp_recommendations.get('dynamic', {}).get('formatted_tps', ['N/A']*5)[4] if len(tp_recommendations.get('dynamic', {}).get('formatted_tps', [])) > 4 else "N/A"),
                ("TP3:", tp_recommendations.get('dynamic', {}).get('formatted_tps', ['N/A']*3)[2] if len(tp_recommendations.get('dynamic', {}).get('formatted_tps', [])) > 2 else "N/A", 
                 "TP6:", tp_recommendations.get('dynamic', {}).get('formatted_tps', ['N/A']*6)[5] if len(tp_recommendations.get('dynamic', {}).get('formatted_tps', [])) > 5 else "N/A"),
                ("", "", "Moonbag:", f"{tp_recommendations.get('dynamic', {}).get('moonbag_percent', 15):.1f}%"),
            ]),
            ("Conservative TP Strategy (Secure)", [
                ("TP1:", tp_recommendations.get('conservative', {}).get('formatted_tps', ['N/A'])[0] if len(tp_recommendations.get('conservative', {}).get('formatted_tps', [])) > 0 else "N/A", 
                 "TP4:", tp_recommendations.get('conservative', {}).get('formatted_tps', ['N/A']*4)[3] if len(tp_recommendations.get('conservative', {}).get('formatted_tps', [])) > 3 else "N/A"),
                ("TP2:", tp_recommendations.get('conservative', {}).get('formatted_tps', ['N/A']*2)[1] if len(tp_recommendations.get('conservative', {}).get('formatted_tps', [])) > 1 else "N/A", 
                 "TP5:", tp_recommendations.get('conservative', {}).get('formatted_tps', ['N/A']*5)[4] if len(tp_recommendations.get('conservative', {}).get('formatted_tps', [])) > 4 else "N/A"),
                ("TP3:", tp_recommendations.get('conservative', {}).get('formatted_tps', ['N/A']*3)[2] if len(tp_recommendations.get('conservative', {}).get('formatted_tps', [])) > 2 else "N/A", 
                 "TP6:", tp_recommendations.get('conservative', {}).get('formatted_tps', ['N/A']*6)[5] if len(tp_recommendations.get('conservative', {}).get('formatted_tps', [])) > 5 else "N/A"),
                ("", "", "Moonbag:", f"{tp_recommendations.get('conservative', {}).get('moonbag_percent', 15):.1f}%"),
            ]),
            ("ROI Distribution", None), 
            ("ROI Percentiles", None), 
            ("P/L Percentiles", None),
            ("Additional Metrics", [
                ("Avg Hold:", avg_hold_time_formatted, "Median Hold:", median_hold_time_formatted), 
                ("Avg Liquidity:", f"${summary_dict.get('avg_liquidity',0):,.2f}" if summary_dict.get('avg_liquidity', "N/A") not in ["N/A", 0.0] else "N/A", "Entry MCAP:", f"${summary_dict.get('median_first_entry_market_cap',0):,.0f}" if summary_dict.get('median_first_entry_market_cap', "N/A") not in ["N/A", 0.0] else "N/A")
            ])
        ]

        # Process all sections exactly like normal wallet scan
        for section_index, (title, data_rows_list) in enumerate(sections_data):
            summary_sheet.append([title]); current_section_title_row = summary_sheet.max_row; merge_range = f"A{current_section_title_row}:E{current_section_title_row}";
            if "ROI Distribution" in title: merge_range = f"A{current_section_title_row}:G{current_section_title_row}"
            elif "Percentiles" in title: merge_range = f"A{current_section_title_row}:G{current_section_title_row}"
            summary_sheet.merge_cells(merge_range); cell_title = summary_sheet[f"A{current_section_title_row}"]; cell_title.font=SECTION_FONT; cell_title.fill=SECTION_FILL; cell_title.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP
            
            if data_rows_list:
                for r_idx, data_row_content in enumerate(data_rows_list):
                    padded_row = list(data_row_content) + [""] * (4 - len(data_row_content))
                    current_data_row_num = summary_sheet.max_row + 1
                    summary_sheet.append([padded_row[0], padded_row[1], "", padded_row[2], padded_row[3]])
                    summary_sheet[f"A{current_data_row_num}"].font = BOLD_FONT
                    summary_sheet[f"B{current_data_row_num}"].font = DATA_FONT
                    summary_sheet[f"D{current_data_row_num}"].font = BOLD_FONT
                    summary_sheet[f"E{current_data_row_num}"].font = DATA_FONT
                    for col_char_data in ['A', 'B', 'D', 'E']:
                        cell_data = summary_sheet[f"{col_char_data}{current_data_row_num}"]
                        cell_data.alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
                        cell_data.border = THIN_BORDER
                    
                    # Apply conditional formatting exactly like normal wallet scan
                    if title == "Profile" and r_idx == 0: # Copy Score
                        score_val = summary_dict.get('copyability_score', 0)
                        score_cell_ref = summary_sheet.cell(row=current_data_row_num, column=2)
                        if score_val >= 80: fill, font_s = SCORE_EXCELLENT_FILL, SCORE_EXCELLENT_FONT
                        elif score_val >= 60: fill, font_s = SCORE_GOOD_FILL, SCORE_GOOD_FONT
                        elif score_val >= 40: fill, font_s = SCORE_AVERAGE_FILL, SCORE_AVERAGE_FONT
                        else: fill, font_s = SCORE_POOR_FILL, SCORE_POOR_FONT
                        score_cell_ref.fill = fill; score_cell_ref.font = font_s
                    
                    if title == "Trading Performance":
                         # Winrate
                        if r_idx == 0 and isinstance(data_row_content[3], str) and "%" in data_row_content[3]: 
                            try: winrate_val = float(data_row_content[3].replace("%","")); winrate_cell_ref = summary_sheet.cell(row=current_data_row_num, column=5); winrate_cell_ref.font = WINRATE_GOOD_FONT if winrate_val >= 60 else (WINRATE_POOR_FONT if winrate_val < 40 else DATA_FONT)
                            except ValueError: pass
                         # Overall ROI & Median Position ROI
                        elif r_idx == 2:
                            for i_cell, (val_str, col_num) in enumerate([(data_row_content[1],2), (data_row_content[3],5)]):
                                if isinstance(val_str, str):
                                    if val_str == "Inf":
                                        cell_ref = summary_sheet.cell(row=current_data_row_num, column=col_num); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK
                                    elif "%" in val_str:
                                        try: val_float = float(val_str.replace("%","")); cell_ref = summary_sheet.cell(row=current_data_row_num, column=col_num); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK if val_float >= 50 else (EXCEL_FONT_RED_BOLD_DARK if val_float < 0 else DATA_FONT)
                                        except ValueError: pass
                         # Avg ROI
                        elif r_idx == 3:
                            val_str = data_row_content[1]
                            if isinstance(val_str, str) and "%" in val_str:
                                try: val_float = float(val_str.replace("%","")); cell_ref = summary_sheet.cell(row=current_data_row_num, column=2); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK if val_float >= 50 else (EXCEL_FONT_RED_BOLD_DARK if val_float < 0 else DATA_FONT)
                                except ValueError: pass
                         # PnL values
                        elif r_idx == 5 or r_idx == 6: 
                             for i_cell, (val_str, col_num) in enumerate([(data_row_content[1],2), (data_row_content[3],5)]):
                                if isinstance(val_str, str) and "$" in val_str: 
                                    try: val_float = float(val_str.replace("$","").replace(",","")); cell_ref = summary_sheet.cell(row=current_data_row_num, column=col_num); cell_ref.font = EXCEL_FONT_GREEN_BOLD_DARK if val_float > 0 else (EXCEL_FONT_RED_BOLD_DARK if val_float < 0 else DATA_FONT)
                                    except ValueError: pass
                                elif isinstance(val_str, int) and data_row_content[2] == "Open Positions:": summary_sheet.cell(row=current_data_row_num, column=5).font = EXCEL_FONT_BLACK_BOLD_DEFAULT if val_str > 0 else DATA_FONT

            elif "ROI Distribution" in title:
                if summary_dict.get('total_tokens_traded',0) > 0:
                    roi_dist_headers = ["", "500%+", "100%-500%", "50%-100%", "0%-50%", "-50-0%", "-100--50%"]; summary_sheet.append(roi_dist_headers)
                    for cell_h in summary_sheet[summary_sheet.max_row]: cell_h.font=BOLD_FONT; cell_h.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell_h.border=THIN_BORDER
                    roi_buckets = summary_dict.get('roi_buckets',{}); bucket_keys_ordered = ['500+','100-500','50-100','0-50','-50-0','-100--50']; bucket_vals = [roi_buckets.get(k,0) for k in bucket_keys_ordered]; total_bucket_trades = sum(bucket_vals); bucket_pcts = [(v/total_bucket_trades*100) if total_bucket_trades>0 else 0 for v in bucket_vals]
                    summary_sheet.append(["Trades:"]+bucket_vals); current_r = summary_sheet.max_row; summary_sheet[f"A{current_r}"].font=BOLD_FONT; summary_sheet[f"A{current_r}"].alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; summary_sheet[f"A{current_r}"].border=THIN_BORDER
                    for i,val_item in enumerate(bucket_vals): cell=summary_sheet.cell(row=current_r,column=i+2, value=val_item); cell.fill=ROI_BUCKET_FILLS[i]; cell.font=DATA_FONT; cell.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell.border=THIN_BORDER
                    summary_sheet.append(["%:"]+[f"{p:.1f}%" for p in bucket_pcts]); current_r = summary_sheet.max_row; summary_sheet[f"A{current_r}"].font=BOLD_FONT; summary_sheet[f"A{current_r}"].alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; summary_sheet[f"A{current_r}"].border=THIN_BORDER
                    for i,val_str_fmt in enumerate([f"{p:.1f}%" for p in bucket_pcts]): cell=summary_sheet.cell(row=current_r,column=i+2, value=val_str_fmt); cell.fill=ROI_BUCKET_FILLS[i]; cell.font=DATA_FONT; cell.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell.border=THIN_BORDER
                else: summary_sheet.append(["N/A - No PnL-tracked positions for distribution."]); summary_sheet.merge_cells(start_row=summary_sheet.max_row, start_column=1, end_row=summary_sheet.max_row, end_column=7); summary_sheet.cell(row=summary_sheet.max_row, column=1).alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
            elif "Percentiles" in title:
                is_roi_percentiles = "ROI Percentiles" in title; percentile_headers = ["", "P10", "P25", "P50 (Median)", "P75", "P90", "P95"]; summary_sheet.append(percentile_headers)
                for cell_h in summary_sheet[summary_sheet.max_row]: cell_h.font=BOLD_FONT; cell_h.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell_h.border=THIN_BORDER
                p_keys = [f'{"roi_p" if is_roi_percentiles else "profit_p"}{p}{"" if is_roi_percentiles else "_usd"}' for p in [10,25,50,75,90,95]]; p_vals_raw = [summary_dict.get(k) for k in p_keys]
                
                formatted_p_vals = []
                for p_item in p_vals_raw:
                    if p_item is None or p_item == "N/A": formatted_p_vals.append("N/A")
                    elif isinstance(p_item, str) and p_item == "Inf": formatted_p_vals.append("Inf")
                    elif isinstance(p_item, (int, float)):
                        if is_roi_percentiles: formatted_p_vals.append(f'{p_item:.1f}%')
                        else: formatted_p_vals.append(f'{p_item:,.2f}')
                    else: formatted_p_vals.append("N/A")

                summary_sheet.append([f'{"ROI (%)" if is_roi_percentiles else "PnL ($)"}:'] + formatted_p_vals); current_r = summary_sheet.max_row
                summary_sheet[f"A{current_r}"].font=BOLD_FONT; summary_sheet[f"A{current_r}"].alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; summary_sheet[f"A{current_r}"].border=THIN_BORDER
                for i,val_fmt_str in enumerate(formatted_p_vals):
                    cell=summary_sheet.cell(row=current_r,column=i+2, value=val_fmt_str); cell.alignment=DEFAULT_CENTER_ALIGNMENT_WRAP; cell.border=THIN_BORDER
                    raw_val_for_color = p_vals_raw[i]
                    if isinstance(raw_val_for_color, (int, float)) and raw_val_for_color != float('inf'):
                        if raw_val_for_color >= (50 if is_roi_percentiles else 100): cell.fill=PERCENTILE_POSITIVE_HIGH_FILL; cell.font=SCORE_EXCELLENT_FONT
                        elif raw_val_for_color > 0: cell.fill=PERCENTILE_POSITIVE_LOW_FILL; cell.font=SCORE_AVERAGE_FONT
                        else: cell.fill=PERCENTILE_NEGATIVE_FILL; cell.font=SCORE_POOR_FONT
                    elif raw_val_for_color == float('inf'):
                        cell.fill=ROI_BUCKET_FILLS[-1]
                        cell.font=SCORE_EXCELLENT_FONT
                if summary_dict.get('total_tokens_traded',0) == 0: summary_sheet.cell(row=summary_sheet.max_row,column=1, value="N/A - No PnL-tracked positions."); summary_sheet.merge_cells(f"A{summary_sheet.max_row}:G{summary_sheet.max_row}"); summary_sheet.cell(row=summary_sheet.max_row, column=1).alignment = DEFAULT_CENTER_ALIGNMENT_WRAP
            if title != "Trading Performance" or section_index < len(sections_data) -1 : summary_sheet.append([])
        
        # Warnings section exactly like normal wallet scan
        warnings_text = summary_dict.get('warnings', '');
        if warnings_text and warnings_text.lower() != "none" and warnings_text.strip():
            summary_sheet.append([]); current_row_warnings = summary_sheet.max_row + 1; summary_sheet.append(["Warnings:", warnings_text]); summary_sheet.merge_cells(f"B{current_row_warnings}:E{current_row_warnings}")
            summary_sheet[f"A{current_row_warnings}"].font = BOLD_FONT; summary_sheet[f"A{current_row_warnings}"].alignment = SUMMARY_LABEL_ALIGNMENT; summary_sheet[f"A{current_row_warnings}"].border = THIN_BORDER
            warning_value_cell = summary_sheet[f"B{current_row_warnings}"]; warning_value_cell.font = WARNING_FONT; warning_value_cell.alignment = DEFAULT_CENTER_ALIGNMENT_WRAP; warning_value_cell.border = THIN_BORDER; summary_sheet.append([])

        # Column width adjustment exactly like normal wallet scan
        for col_idx_summary_width in range(1, summary_sheet.max_column + 1):
            max_len_sw = 0; col_let_sw = get_column_letter(col_idx_summary_width)
            for cell_sw in summary_sheet[col_let_sw]:
                if col_let_sw == 'B' and cell_sw.row == (row_start_info): max_len_sw = max(max_len_sw, len(str(cell_sw.value or "")))
                elif cell_sw.value: max_len_sw = max(max_len_sw, len(str(cell_sw.value)))
            adj_w_sw = max(max_len_sw + 4, 10)
            if col_idx_summary_width in [1, 4]: adj_w_sw = min(adj_w_sw, 28)
            elif col_idx_summary_width == 2: adj_w_sw = min(max(max_len_sw + 4, 25), 50)
            elif col_idx_summary_width == 5: adj_w_sw = min(adj_w_sw, 25)
            elif col_idx_summary_width == 3: adj_w_sw = 13
            elif col_idx_summary_width > 5: adj_w_sw = min(max(max_len_sw + 2, 12), 18)
            else: adj_w_sw = min(adj_w_sw, 20)
            summary_sheet.column_dimensions[col_let_sw].width = adj_w_sw
            
    except Exception as e:
        log_error(f"Error generating individual wallet sheet {sheet_name}: {e}")
        raise

# --- Utility Functions ---
def calculate_actual_missed_profit_for_trades(processed_trades: List[Dict]) -> List[Dict]:
    """
    Calculate actual missed profit for trades that don't have it.
    Actual Missed Profit = MAX Potential (%) - Realized ROI (%)
    
    This ensures backward compatibility and fills in missing data.
    """
    enhanced_trades = []
    
    for trade in processed_trades:
        enhanced_trade = trade.copy()
        
        # Check if actual_missed_profit_percent is missing, None, or needs recalculation
        current_actual_missed = enhanced_trade.get('actual_missed_profit_percent')
        needs_calculation = (
            'actual_missed_profit_percent' not in enhanced_trade or 
            current_actual_missed is None or
            (current_actual_missed == 0 and enhanced_trade.get('roundtrip_missed_profit_percent', 0) > 0)
        )
        
        if needs_calculation:
            max_potential = enhanced_trade.get('roundtrip_missed_profit_percent', 0)
            realized_roi = enhanced_trade.get('position_pnl_roi_percent', 0)
            
            if isinstance(max_potential, (int, float)) and isinstance(realized_roi, (int, float)):
                # For negative ROI, treat as 0 to avoid inflating missed profits
                actual_missed = max_potential - max(0, realized_roi)
                enhanced_trade['actual_missed_profit_percent'] = max(0, round(actual_missed, 2))
                
                # Debug logging
                if max_potential > 0:
                    symbol = enhanced_trade.get('symbol', 'Unknown')
                    log_verbose(f"Calculated actual_missed for {symbol}: {max_potential} - {max(0, realized_roi)} = {enhanced_trade['actual_missed_profit_percent']}")
            else:
                enhanced_trade['actual_missed_profit_percent'] = 0.0
                log_verbose(f"Skipped actual_missed calculation - max_potential type: {type(max_potential)}, realized_roi type: {type(realized_roi)}")
        
        enhanced_trades.append(enhanced_trade)
    
    return enhanced_trades

def sanitize_username_for_filename(username: str) -> str:
    username = re.sub(r'[<>:"/\\|?*]', '_', username)
    username = username.replace(" ", "_")
    return username[:50]

async def run_blocking(func, *args):
    return await asyncio.get_event_loop().run_in_executor(None, func, *args)

def _get_enhanced_tp_service():
    """Lazily load the enhanced TP service to avoid circular imports"""
    global enhanced_tp_service
    if enhanced_tp_service is None and USE_ENHANCED_TP:
        try:
            from services.enhanced_tp_service import EnhancedTPService
            enhanced_tp_service = EnhancedTPService()
            log_info("[TP Service] Enhanced TP service loaded successfully with 6-rung algorithm")
        except ImportError as e:
            log_warn(f"[TP Service] Failed to import enhanced TP service: {e}")
            enhanced_tp_service = False  # Set to False to avoid repeated attempts
        except Exception as e:
            log_error(f"[TP Service] Error loading enhanced TP service: {e}")
            enhanced_tp_service = False
    return enhanced_tp_service if enhanced_tp_service else None

def calculate_advanced_tp_recommendations(summary_dict: Dict, trades_data_raw: List[Dict], wallet_address: str = '') -> Dict:
    """
    Calculate BOTH Dynamic and Conservative TP recommendations based on wallet trading data
    """
    # First, enrich trades with ATH analysis if available
    enriched_trades = trades_data_raw
    if ROUNDTRIP_ATH_AVAILABLE and trades_data_raw:
        try:
            # Process trades to add ATH analysis
            processed_trades = _process_trades_for_excel(trades_data_raw, wallet_address)
            log_info(f"[TP Calc] Enriched {len(processed_trades)} trades with ATH analysis")
            
            # Debug logging for specific wallet
            if wallet_address and wallet_address.startswith("CtJCQJZpUesvKgdhDUfapkzDpYZuQGnYP6GrFvQNTLRC"):
                log_info(f"[DEBUG CtJC wallet] Processing {len(processed_trades)} trades")
                if processed_trades:
                    first_trade = processed_trades[0]
                    log_info(f"[DEBUG CtJC wallet] First trade - realized: {first_trade.get('position_pnl_roi_percent')}, "
                            f"roundtrip_missed: {first_trade.get('roundtrip_missed_profit_percent')}, "
                            f"actual_missed: {first_trade.get('actual_missed_profit_percent')}")
                    # Log all keys to see structure
                    log_info(f"[DEBUG CtJC wallet] First trade keys: {list(first_trade.keys())[:20]}...")
            
            enriched_trades = processed_trades
        except Exception as e:
            log_warn(f"Failed to enrich trades with ATH analysis: {e}")
            # Continue with raw trades
    
    # Use enhanced TP service if available
    enhanced_tp = _get_enhanced_tp_service()
    log_info(f"[TP Path] USE_ENHANCED_TP={USE_ENHANCED_TP}, enhanced_tp_service available={enhanced_tp is not None}")
    
    if USE_ENHANCED_TP and enhanced_tp:
        try:
            log_info(f"[TP Path] Using ENHANCED TP service with {len(enriched_trades)} enriched trades")
            # Debug: Check if enriched trades have the expected fields
            if enriched_trades and wallet_address and wallet_address.startswith("CtJCQJZpUesvKgdhDUfapkzDpYZuQGnYP6GrFvQNTLRC"):
                first_trade = enriched_trades[0]
                log_info(f"[DEBUG CtJC wallet] Before Enhanced TP - First trade actual_missed: {first_trade.get('actual_missed_profit_percent')}")
                log_info(f"[DEBUG CtJC wallet] Before Enhanced TP - First trade roundtrip_missed: {first_trade.get('roundtrip_missed_profit_percent')}")
            result = enhanced_tp.calculate_advanced_tp_recommendations(summary_dict, enriched_trades)
            log_info(f"[TP Path] Enhanced TP service completed successfully")
            return result
        except Exception as e:
            log_error(f"[TP Path] Enhanced TP service failed with error: {type(e).__name__}: {e}")
            import traceback
            log_error(f"[TP Path] Traceback: {traceback.format_exc()}")
            log_warn(f"[TP Path] Falling back to LEGACY TP calculation")
    else:
        if not USE_ENHANCED_TP:
            log_info(f"[TP Path] Using LEGACY TP calculation (USE_ENHANCED_TP=False)")
        else:
            log_info(f"[TP Path] Using LEGACY TP calculation (enhanced_tp_service not available)")
    
    # Legacy implementation follows
    try:
        # Get basic metrics
        win_rate = summary_dict.get('win_rate', 50.0)
        avg_roi = summary_dict.get('avg_roi', 50.0)
        median_hold_time = summary_dict.get('median_hold_time', 720)
        total_trades = summary_dict.get('total_trades', 1)
        median_entry_mcap = summary_dict.get('median_entry_mcap', 1000000)
        max_winning_streak = summary_dict.get('max_winning_streak', 1)
        max_losing_streak = summary_dict.get('max_losing_streak', 1)
        sells_buys_ratio = summary_dict.get('sells_buys_ratio', 1.0)
        overall_roi = summary_dict.get('overall_roi', 50.0)
        
        # Calculate BOTH max potential and actual missed profits
        max_potential_profits = []
        actual_missed_profits = []
        log_info(f"[Advanced TP Debug] ROUNDTRIP_ATH_AVAILABLE = {ROUNDTRIP_ATH_AVAILABLE}, trades_data_raw = {len(trades_data_raw) if trades_data_raw else 0} items")
        if ROUNDTRIP_ATH_AVAILABLE and trades_data_raw:
            processed_trades = _process_trades_for_excel(trades_data_raw, wallet_address)
            log_info(f"[Advanced TP] Processing {len(processed_trades)} trades for missed profit calculation")
            for trade in processed_trades:
                # Collect max potential (roundtrip)
                max_pct = trade.get('roundtrip_missed_profit_percent', 0)
                if isinstance(max_pct, (int, float)) and max_pct >= 0:
                    max_potential_profits.append(max_pct)
                
                # Collect actual missed profit
                if 'actual_missed_profit_percent' in trade:
                    actual_pct = trade['actual_missed_profit_percent']
                    if isinstance(actual_pct, (int, float)) and actual_pct >= 0:
                        actual_missed_profits.append(actual_pct)
                elif 'roundtrip_missed_profit_percent' in trade and 'position_pnl_roi_percent' in trade:
                    # Calculate actual missed if not present
                    max_potential = trade['roundtrip_missed_profit_percent']
                    realized = trade.get('position_pnl_roi_percent', 0)
                    if isinstance(max_potential, (int, float)) and isinstance(realized, (int, float)):
                        actual_missed = max_potential - realized
                        if actual_missed >= 0:
                            actual_missed_profits.append(actual_missed)
            
            log_info(f"[Advanced TP] Found {len(max_potential_profits)} trades with max potential, {len(actual_missed_profits)} with actual missed profit data")
        else:
            log_warn(f"[Advanced TP] Missed profit calculation skipped - ROUNDTRIP_ATH_AVAILABLE: {ROUNDTRIP_ATH_AVAILABLE}, trades_data_raw length: {len(trades_data_raw) if trades_data_raw else 0}")
        
        # Calculate robust metrics for both
        robust_max_potential, median_max_potential = _calculate_robust_missed_profit(max_potential_profits)
        robust_actual_missed, median_actual_missed = _calculate_robust_missed_profit(actual_missed_profits)
        
        # Calculate raw averages
        raw_avg_max_potential = sum(max_potential_profits) / len(max_potential_profits) if max_potential_profits else 100.0
        raw_avg_actual_missed = sum(actual_missed_profits) / len(actual_missed_profits) if actual_missed_profits else 100.0
        
        # Use actual missed profits for TP calculation
        robust_missed_profit = robust_actual_missed
        median_missed_profit = median_actual_missed
        raw_avg_missed_profit = raw_avg_actual_missed
        
        log_info(f"[Advanced TP] Missed profit calculations - Raw avg: {raw_avg_missed_profit:.1f}%, Median: {median_missed_profit:.1f}%, Robust: {robust_missed_profit:.1f}%")
        
        # === DYNAMIC TP CALCULATION ===
        dynamic_tp = _calculate_dynamic_tp_strategy(
            win_rate, avg_roi, median_hold_time, total_trades, median_entry_mcap,
            max_winning_streak, max_losing_streak, sells_buys_ratio, robust_missed_profit, overall_roi
        )
        
        # === CONSERVATIVE TP CALCULATION (Based on Dynamic TPs) ===
        conservative_tp = _calculate_conservative_tp_strategy_from_dynamic(
            dynamic_tp, win_rate, max_losing_streak
        )
        
        return {
            'dynamic': dynamic_tp,
            'conservative': conservative_tp,
            'trader_profile': get_trader_profile(win_rate, robust_missed_profit, median_hold_time),
            # Legacy fields (now showing actual missed profits)
            'avg_missed_profit': robust_missed_profit,
            'median_missed_profit': median_missed_profit,
            'raw_avg_missed_profit': raw_avg_missed_profit,
            # New fields for clarity
            'avg_max_potential': robust_max_potential,
            'median_max_potential': median_max_potential,
            'avg_actual_missed': robust_actual_missed,
            'median_actual_missed': median_actual_missed,
            'strategy_recommendation': _get_strategy_recommendation(win_rate, robust_missed_profit, max_losing_streak)
        }
        
    except Exception as e:
        log_warn(f"Error calculating advanced TP recommendations: {e}")
        # Return default strategies
        return _get_default_tp_strategies()

def _calculate_robust_missed_profit(missed_profits: List[float]) -> tuple[float, float]:
    """
    Calculate a robust missed profit metric that isn't skewed by extreme outliers.
    Uses median as primary metric, with outlier filtering and weighted averages.
    
    Returns:
        tuple: (robust_score, raw_median) - both the calculated robust score and raw median
    """
    if not missed_profits:
        return 100.0, 100.0
    
    if len(missed_profits) == 1:
        # Single trade - cap at reasonable level
        single_value = min(missed_profits[0], 500.0)
        return single_value, missed_profits[0]
    
    # Sort for easier processing
    sorted_profits = sorted(missed_profits)
    n = len(sorted_profits)
    
    # Calculate median (most robust central tendency)
    if n % 2 == 0:
        median = (sorted_profits[n//2 - 1] + sorted_profits[n//2]) / 2
    else:
        median = sorted_profits[n//2]
    
    # Calculate 75th percentile for outlier detection
    q75_index = int(0.75 * n)
    q75 = sorted_profits[min(q75_index, n-1)]
    
    # Calculate IQR for outlier filtering
    q25_index = int(0.25 * n)
    q25 = sorted_profits[q25_index]
    iqr = q75 - q25
    
    # Define outlier threshold (more aggressive than standard 1.5*IQR)
    outlier_threshold = q75 + (iqr * 1.0)  # Tighter outlier detection
    
    # Filter out extreme outliers
    filtered_profits = [p for p in sorted_profits if p <= outlier_threshold]
    
    # If we filtered out too many, keep at least 70% of data
    min_keep = max(3, int(0.7 * n))
    if len(filtered_profits) < min_keep:
        filtered_profits = sorted_profits[:min_keep]
    
    # Calculate weighted score:
    # 60% median (most robust)
    # 30% filtered average (accounts for skill level)  
    # 10% 75th percentile (slight boost for occasional big wins)
    filtered_avg = sum(filtered_profits) / len(filtered_profits)
    
    robust_score = (
        median * 0.6 +
        filtered_avg * 0.3 +
        q75 * 0.1
    )
    
    # Cap at reasonable maximum to prevent extreme TPs
    max_reasonable = 400.0  # Even great traders rarely miss >400% consistently
    robust_score = min(robust_score, max_reasonable)
    
    # Ensure minimum for calculation stability
    robust_score = max(robust_score, 20.0)
    
    return robust_score, median

def _calculate_dynamic_tp_strategy(win_rate, avg_roi, median_hold_time, total_trades, median_entry_mcap,
                                  max_winning_streak, max_losing_streak, sells_buys_ratio, avg_missed_profit, overall_roi):
    """Calculate Dynamic TP Strategy - Fully personalized based on wallet data"""
    
    # Personalized scaling factors (no artificial constraints)
    confidence_multiplier = (total_trades * 0.12) + 0.8  # Direct linear scaling
    skill_multiplier = (win_rate * 0.018) + 0.2  # 20% base + skill bonus
    performance_multiplier = (avg_roi * 0.008) + 0.6  # Performance impact
    
    # Hold time creates unique scaling per wallet
    hold_patience = max(0.3, median_hold_time * 0.002 + 0.4)  # More hold time = higher TPs
    
    # Missed profit learning - direct correlation
    moonshot_hunger = 1.0 + (avg_missed_profit * 0.004)  # 0.4% boost per 1% missed profit
    
    # Market cap risk appetite - smooth scaling
    risk_appetite = 2.0 - (median_entry_mcap / 5000000)  # Inverse relationship
    risk_appetite = max(0.4, min(2.2, risk_appetite))  # Reasonable bounds
    
    # Winning streak momentum
    hot_hand = 1.0 + (max_winning_streak * 0.08)  # 8% boost per streak win
    
    # Selling behavior adjustment
    hodl_tendency = 2.0 - sells_buys_ratio  # Lower sell ratio = higher TPs
    hodl_tendency = max(0.5, min(1.8, hodl_tendency))
    
    # Overall portfolio performance modifier
    portfolio_confidence = 1.0 + (overall_roi * 0.003)  # 0.3% per ROI point
    
    # Unique base calculation for each wallet
    wallet_tp_base = (
        confidence_multiplier * 
        skill_multiplier * 
        performance_multiplier * 
        hold_patience * 
        moonshot_hunger * 
        risk_appetite * 
        hot_hand * 
        hodl_tendency * 
        portfolio_confidence
    ) / 8.0  # Normalize
    
    # Generate 6 unique TP levels using wallet-specific multipliers
    tp_multipliers = [
        0.4 + (win_rate * 0.008),           # TP1: 40-80% of base depending on skill
        0.9 + (confidence_multiplier * 0.3), # TP2: Experience-based
        1.8 + (moonshot_hunger * 0.5),      # TP3: Missed profit learning
        3.2 + (risk_appetite * 1.2),        # TP4: Risk-adjusted
        5.8 + (hold_patience * 2.0),        # TP5: Patience-based
        12.0 + (avg_missed_profit * 0.08)   # TP6: Full moonshot potential
    ]
    
    tp_levels = []
    for multiplier in tp_multipliers:
        tp = 1.0 + (wallet_tp_base * multiplier)
        tp_levels.append(tp)
    
    # Personalized sell percentages based on trading behavior
    base_sell = 5 + (100 - win_rate) * 0.25  # Lower skill = higher early sells
    confidence_sell = max(3, 20 - confidence_multiplier * 5)  # Experience reduces sells
    risk_sell = 15 + (2.0 - risk_appetite) * 10  # Risk averse = higher sells
    
    sell_percentages = [
        int(base_sell + 2),  # TP1
        int(base_sell + 5),  # TP2  
        int(confidence_sell + 3),  # TP3
        int(confidence_sell),  # TP4
        int(risk_sell - 5),  # TP5
        int(risk_sell - 2)   # TP6
    ]
    
    # Ensure percentages are reasonable (but allow unique values)
    sell_percentages = [max(3, min(45, pct)) for pct in sell_percentages]
    
    # Adjust for selling behavior
    if sells_buys_ratio > 1.2:  # Frequent sellers
        sell_percentages = [pct + 3 for pct in sell_percentages]
    elif sells_buys_ratio < 0.5:  # HODLers
        sell_percentages = [max(2, pct - 4) for pct in sell_percentages]
    
    # Format results
    formatted_tps = []
    for i, (tp, sell_pct) in enumerate(zip(tp_levels, sell_percentages)):
        profit_percent = (tp - 1) * 100
        formatted_tps.append(f"+{profit_percent:.0f}% → {sell_pct}%")
    
    # Calculate moonbag
    remaining_position = 100.0
    for sell_pct in sell_percentages:
        remaining_position = remaining_position * (100 - sell_pct) / 100
    
    return {
        'tp_levels': tp_levels,
        'tp_percentages': [(tp - 1) * 100 for tp in tp_levels],
        'sell_percentages': sell_percentages,
        'formatted_tps': formatted_tps,
        'moonbag_percent': remaining_position,
        'strategy_type': 'Dynamic (Aggressive)',
        'final_tp_base': wallet_tp_base
    }

def _calculate_conservative_tp_strategy_from_dynamic(dynamic_tp, win_rate, max_losing_streak):
    """Calculate Conservative TP Strategy - Personalized conservative approach based on dynamic"""
    
    # Get the dynamic TP levels
    dynamic_tp_levels = dynamic_tp['tp_levels']
    
    # Personalized conservative multiplier based on wallet performance
    base_conservative_mult = 0.6  # Base 60% of Dynamic
    
    # Adjust based on win rate - lower win rate = more conservative
    if win_rate < 40:
        conservative_mult = 0.45  # Very conservative for poor performers
    elif win_rate < 55:
        conservative_mult = 0.52  # More conservative
    elif win_rate > 75:
        conservative_mult = 0.68  # Less conservative for skilled traders
    else:
        conservative_mult = base_conservative_mult
    
    # Adjust for losing streaks
    if max_losing_streak > 7:
        conservative_mult *= 0.85  # Even more conservative
    elif max_losing_streak > 4:
        conservative_mult *= 0.92
    
    # Calculate conservative TP levels
    conservative_tp_levels = []
    for tp in dynamic_tp_levels:
        conservative_tp = 1.0 + ((tp - 1.0) * conservative_mult)
        conservative_tp_levels.append(conservative_tp)
    
    # Personalized conservative sell percentages
    fear_factor = max(0, (10 - win_rate/10))  # More fear = higher sells
    streak_penalty = min(15, max_losing_streak * 2)  # Losing streaks increase sells
    
    base_sells = [
        int(20 + fear_factor + streak_penalty/2),  # TP1: Early security
        int(22 + fear_factor),                     # TP2: 
        int(18 + fear_factor/2),                   # TP3: 
        int(15 + streak_penalty/3),                # TP4:
        int(12 + fear_factor/3),                   # TP5:
        int(8 + streak_penalty/4)                  # TP6: Let some ride
    ]
    
    # Ensure reasonable bounds but allow personalization
    conservative_sell_percentages = [max(5, min(50, sell)) for sell in base_sells]
    
    # Format conservative TPs
    formatted_tps = []
    for i, (tp, sell_pct) in enumerate(zip(conservative_tp_levels, conservative_sell_percentages)):
        profit_percent = (tp - 1) * 100
        formatted_tps.append(f"+{profit_percent:.0f}% → {sell_pct}%")
    
    # Calculate conservative moonbag
    remaining_position = 100.0
    for sell_pct in conservative_sell_percentages:
        remaining_position = remaining_position * (100 - sell_pct) / 100
    
    return {
        'tp_levels': conservative_tp_levels,
        'tp_percentages': [(tp - 1) * 100 for tp in conservative_tp_levels],
        'sell_percentages': conservative_sell_percentages,
        'formatted_tps': formatted_tps,
        'moonbag_percent': remaining_position,
        'strategy_type': 'Conservative (Based on Dynamic)',
        'final_tp_base': dynamic_tp['final_tp_base'] * conservative_mult
    }

def _get_strategy_recommendation(win_rate, avg_missed_profit, max_losing_streak):
    """Recommend which strategy to use"""
    if win_rate > 70 and avg_missed_profit > 200:
        return "Use Dynamic - You're skilled and miss big gains"
    elif win_rate < 50 or max_losing_streak > 5:
        return "Use Conservative - Secure profits consistently"
    elif avg_missed_profit > 300:
        return "Use Dynamic - You need bigger moonbags"
    else:
        return "Try both - Start Conservative, switch to Dynamic when confident"

def _calculate_simple_tp_recommendations(summary_dict: Dict) -> Dict:
    """
    Calculate simplified TP recommendations without ATH analysis for individual sheets
    """
    try:
        # Extract basic metrics
        win_rate = summary_dict.get('winrate', 50.0)
        avg_roi = summary_dict.get('avg_trade_roi', 50.0)
        median_hold_time = summary_dict.get('median_hold_time_mins', 120.0)
        total_trades = summary_dict.get('total_tokens_traded', 5)
        
        # Simple TP calculation based on basic metrics only
        base_multiplier = (avg_roi / 100) * (win_rate / 100) * min(2.0, total_trades / 10)
        
        # Hold time adjustment
        if median_hold_time < 60:
            hold_adjustment = 0.6
        elif median_hold_time < 1440:
            hold_adjustment = 1.0
        else:
            hold_adjustment = 1.4
        
        # Final TP base
        final_tp_base = max(0.5, min(3.0, base_multiplier * hold_adjustment))
        
        # Generate TP levels
        tp_levels = [
            max(1.5, final_tp_base * 0.8),
            max(1.8, final_tp_base * 1.5),
            max(2.5, final_tp_base * 3.0),
            max(4.0, final_tp_base * 6.0),
            max(8.0, final_tp_base * 12.0),
            max(15.0, final_tp_base * 25.0)
        ]
        
        # Sell percentages based on win rate
        if win_rate > 70:
            sell_percentages = [8, 12, 15, 18, 20, 25]
        elif win_rate > 50:
            sell_percentages = [12, 18, 22, 25, 28, 30]
        else:
            sell_percentages = [20, 25, 30, 30, 35, 40]
        
        # Format TPs
        formatted_tps = []
        for tp, sell_pct in zip(tp_levels, sell_percentages):
            profit_percent = (tp - 1) * 100
            formatted_tps.append(f"+{profit_percent:.0f}% → {sell_pct}%")
        
        # Calculate moonbag
        remaining_position = 100.0
        for sell_pct in sell_percentages:
            remaining_position = remaining_position * (100 - sell_pct) / 100
        
        return {
            'formatted_tps': formatted_tps,
            'moonbag_percent': remaining_position,
            'trader_profile': get_trader_profile(win_rate, 100.0, median_hold_time),  # Use default missed profit
            'raw_avg_missed_profit': 100.0,
            'median_missed_profit': 100.0,
            'avg_missed_profit': 100.0
        }
        
    except Exception as e:
        log_warn(f"Error in simple TP calculation: {e}")
        return _get_default_tp_strategies()

def _get_default_tp_strategies():
    """Return default TP strategies for error cases"""
    return {
        'dynamic': {
            'formatted_tps': ['+50% → 12%', '+100% → 18%', '+200% → 22%', '+400% → 25%', '+800% → 28%', '+1500% → 30%'],
            'moonbag_percent': 21.3,
            'strategy_type': 'Dynamic (Default)'
        },
        'conservative': {
            'formatted_tps': ['+20% → 20%', '+50% → 25%', '+100% → 25%', '+200% → 20%', '+400% → 10%'],
            'moonbag_percent': 12.0,
            'strategy_type': 'Conservative (Default)'
        },
        'trader_profile': 'Unknown',
        # Legacy fields
        'avg_missed_profit': 100.0,
        'median_missed_profit': 100.0,
        'raw_avg_missed_profit': 100.0,
        # New fields
        'avg_max_potential': 150.0,
        'median_max_potential': 120.0,
        'avg_actual_missed': 100.0,
        'median_actual_missed': 80.0,
        'strategy_recommendation': 'Use Conservative until more data available'
    }

def calculate_tp_recommendations(summary_dict: Dict, trades_data_raw: List[Dict], wallet_address: str = '') -> Dict:
    """
    Calculate personalized Take Profit recommendations based on wallet trading data
    
    Args:
        summary_dict: Summary metrics dictionary
        trades_data_raw: Raw trading data for calculating missed profits
        wallet_address: Wallet address for fetching token trades
        
    Returns:
        Dictionary with TP levels and sell percentages
    """
    try:
        # Extract metrics
        win_rate = summary_dict.get('winrate', 50.0)
        avg_roi = summary_dict.get('avg_trade_roi', 50.0)
        median_hold_time = summary_dict.get('median_hold_time_mins', 120.0)
        total_trades = summary_dict.get('total_tokens_traded', 5)
        median_entry_mcap = summary_dict.get('median_market_cap', 1000000)
        max_winning_streak = summary_dict.get('max_winning_streak', 1)
        sells_buys_ratio = summary_dict.get('sells_buys_ratio', 1.0)
        
        # Calculate ROBUST missed profit using the new method
        missed_profits = []
        if ROUNDTRIP_ATH_AVAILABLE and trades_data_raw:
            processed_trades = _process_trades_for_excel(trades_data_raw, wallet_address)
            for trade in processed_trades:
                missed_pct = trade.get('roundtrip_missed_profit_percent', 0)
                if isinstance(missed_pct, (int, float)) and missed_pct >= 0:
                    missed_profits.append(missed_pct)
        else:
            log_warn(f"Missed profit calculation skipped - ROUNDTRIP_ATH_AVAILABLE: {ROUNDTRIP_ATH_AVAILABLE}, trades_data_raw length: {len(trades_data_raw) if trades_data_raw else 0}")
        
        # Calculate both robust and raw average missed profit
        avg_missed_profit, median_missed_profit = _calculate_robust_missed_profit(missed_profits)
        
        # Calculate raw average missed profit (simple average without filtering)
        raw_avg_missed_profit = sum(missed_profits) / len(missed_profits) if missed_profits else 100.0
        
        log_info(f"Missed profit calculations - Raw avg: {raw_avg_missed_profit:.1f}%, Median: {median_missed_profit:.1f}%, Robust: {avg_missed_profit:.1f}%")
        
        # Base TP Multiplier Calculation
        confidence_factor = min(2.0, total_trades / 10)
        base_multiplier = (avg_roi / 100) * (win_rate / 100) * confidence_factor
        
        # Hold Time Adjustment
        if median_hold_time < 60:  # Less than 1 hour
            hold_adjustment = 0.6  # Quick trader
        elif median_hold_time < 1440:  # Less than 24 hours
            hold_adjustment = 1.0  # Normal trader
        else:
            hold_adjustment = 1.4  # Diamond hands
        
        # Missed Profit Learning Factor
        if avg_missed_profit > 300:
            missed_factor = 1.5  # Let more ride, they miss big gains
        elif avg_missed_profit > 100:
            missed_factor = 1.2  # Moderate adjustment
        else:
            missed_factor = 0.8  # Conservative, they don't miss much
        
        # Market Cap Risk Tolerance
        if median_entry_mcap < 500000:  # Under $500k
            risk_factor = 1.3  # Low cap hunter
        elif median_entry_mcap < 5000000:  # Under $5M
            risk_factor = 1.0  # Medium cap trader
        else:
            risk_factor = 0.7  # High cap conservative
        
        # Final TP Base Calculation
        final_tp_base = base_multiplier * hold_adjustment * missed_factor * risk_factor
        final_tp_base = max(0.5, min(5.0, final_tp_base))  # Clamp between 0.5 and 5.0
        
        # Generate TP Levels (ensure all are above 1.0 to avoid negative percentages)
        tp_levels = [
            max(1.5, final_tp_base * 0.8),   # TP1
            max(1.8, final_tp_base * 1.5),   # TP2
            max(2.5, final_tp_base * 3.0),   # TP3
            max(4.0, final_tp_base * 6.0),   # TP4
            max(8.0, final_tp_base * 12.0),  # TP5
            max(15.0, final_tp_base * 25.0)  # TP6
        ]
        
        # Sell Percentages Based on Win Rate
        if win_rate > 70:
            sell_percentages = [8, 12, 15, 18, 20, 25]  # Confident - let more ride
        elif win_rate > 50:
            sell_percentages = [12, 18, 22, 25, 28, 30]  # Balanced
        else:
            sell_percentages = [20, 25, 30, 30, 35, 40]  # Secure profits early
        
        # Recent Performance Boost (if they're on a hot streak)
        if max_winning_streak > 5:
            tp_levels = [tp * 1.2 for tp in tp_levels]
        
        # Sells/Buys Ratio Impact (if they hold too much)
        if sells_buys_ratio < 0.8:
            sell_percentages = [int(pct * 1.3) for pct in sell_percentages]
        
        # Format TP levels for display (clean professional format)
        formatted_tps = []
        for i, (tp, sell_pct) in enumerate(zip(tp_levels, sell_percentages)):
            profit_percent = (tp - 1) * 100  # Convert 2.5x to 150%
            formatted_tps.append(f"+{profit_percent:.0f}% → {sell_pct}%")
        
        # Calculate moonbag percentage (what's left after all TPs)
        remaining_position = 100.0
        for sell_pct in sell_percentages:
            remaining_position = remaining_position * (100 - sell_pct) / 100
        moonbag_percent = remaining_position
        
        # Convert TP levels to percentages for cleaner display
        tp_percentages = [(tp - 1) * 100 for tp in tp_levels]
        
        return {
            'tp_levels': tp_levels,
            'tp_percentages': tp_percentages,  # For Excel display
            'sell_percentages': sell_percentages,
            'formatted_tps': formatted_tps,
            'moonbag_percent': moonbag_percent,
            'avg_missed_profit': avg_missed_profit,
            'median_missed_profit': median_missed_profit,
            'raw_avg_missed_profit': raw_avg_missed_profit,
            'trader_profile': get_trader_profile(win_rate, avg_missed_profit, median_hold_time),
            'final_tp_base': final_tp_base
        }
        
    except Exception as e:
        log_warn(f"Error calculating TP recommendations: {e}")
        # Return default conservative TPs
        default_tps = [1.5, 2.5, 4.0, 7.0, 12.0, 20.0]
        default_sells = [20, 25, 25, 15, 10, 5]
        
        # Calculate default moonbag
        default_remaining = 100.0
        for sell_pct in default_sells:
            default_remaining = default_remaining * (100 - sell_pct) / 100
        
        # Format default TPs
        default_formatted = []
        for tp, sell in zip(default_tps, default_sells):
            profit_percent = (tp - 1) * 100
            default_formatted.append(f"+{profit_percent:.0f}% → {sell}%")
        
        # Convert default TP levels to percentages
        default_tp_percentages = [(tp - 1) * 100 for tp in default_tps]
        
        return {
            'tp_levels': default_tps,
            'tp_percentages': default_tp_percentages,  # For Excel display
            'sell_percentages': default_sells,
            'formatted_tps': default_formatted,
            'moonbag_percent': default_remaining,
            'avg_missed_profit': 100.0,
            'median_missed_profit': 100.0,
            'raw_avg_missed_profit': 100.0,
            'trader_profile': 'Balanced',
            'final_tp_base': 1.0
        }

def get_trader_profile(win_rate: float, avg_missed_profit: float, median_hold_time: float) -> str:
    """Determine trader profile based on metrics"""
    if avg_missed_profit > 300 and median_hold_time > 1440:
        return "Diamond Hands (High Missed Profits)"
    elif win_rate > 70:
        return "Skilled (High Win Rate)"
    elif median_hold_time < 60:
        return "Quick Flipper"
    elif avg_missed_profit > 200:
        return "HODL Degen (Misses Peaks)"
    elif win_rate < 40:
        return "Learning (Secure Profits)"
    else:
        return "Balanced Trader"