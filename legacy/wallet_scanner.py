"""
WHAD Autoscan - Modular Autoscan Tool for Automated Wallet Discovery and Analysis
Uses whad_common for shared functionality, contains only autoscan-specific features
"""

import json
import time
import random
import os
import sys
import math
from datetime import datetime, timedelta, timezone as dt_timezone
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Any, Tuple, Optional
from urllib.parse import urlparse
from io import BytesIO

# Import all shared functionality from legacy module
from legacy_whad import (
    # Logging functions  
    log_info, log_debug, log_verbose, log_warn, log_error,
    
    # Core classes and functions
    WalletPaginator, calculate_metrics, format_results_as_dict,
    calculate_wallet_score_and_labels, generate_daily_pnl_chart,
    generate_excel_analysis_file, sanitize_username_for_filename,
    
    # Enhanced scoring system
    EnhancedWalletScorer, WalletScore, WalletClassification,
    
    # JSON and requests
    parse_json, dumps_json, Session, BrowserType, RequestsError,
    
    # Constants and utilities
    COLUMN_MAPPING_EXCEL, COMMON_HEADERS_FETCHER, generate_device_id_fetcher
)

from colorama import Fore, Style, init
init(autoreset=True)

# --- Autoscan-specific Configuration ---
# Discord-related configuration removed - not needed for web interface
WALLET_ANALYSIS_VERBOSE = False # Set to True for detailed logs
MAX_FETCH_WORKERS_DEFAULT = 10

# Import centralized logging
from core.logging_config import log_info, log_debug, log_warn, log_error, log_success
from core.config import get_config

# Get configuration
config = get_config()

# Override verbose setting from legacy module for cleaner output
import legacy_whad
legacy_whad.WALLET_ANALYSIS_VERBOSE = config.wallet_scan.verbose_analysis

def log_filter_pass(message): 
    log_success(f"FILTER PASS: {message}")

def log_filter_fail(message): 
    log_warn(f"FILTER FAIL: {message}")

# --- Token Discovery Configuration (Updated from working AIO version) ---
COMMON_PARAMS_FETCHER_BASE = config.get_base_params("fetcher")
TOKEN_PARAMS_FETCHER = {
    **COMMON_PARAMS_FETCHER_BASE,
    "orderby": "swaps", "direction": "desc", "filters[]": ["renounced", "frozen", "not_wash_trading"]
}
TRADER_PARAMS_FETCHER = {
    **COMMON_PARAMS_FETCHER_BASE,
    "orderby": "realized_profit", "direction": "desc", "limit": "20"
}
HOLDER_PARAMS_FETCHER = {
    **COMMON_PARAMS_FETCHER_BASE,
    "cost": "20", "orderby": "amount_percentage", "direction": "desc", "limit": "20"
}

TOKEN_ENDPOINTS_FETCHER = [
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/1h", 
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/6h",
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/24h", 
    "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/1m"
]

# URL templates for wallet collection - Fixed to match working version
TRADER_URL_TEMPLATE = "https://gmgn.ai/vas/api/v1/token_traders/sol/{contract_address}"
HOLDER_URL_TEMPLATE = "https://gmgn.ai/vas/api/v1/token_holders/sol/{contract_address}"

# --- Filtering Functions ---

def apply_filters(summary_dict: Dict[str, Any], filters: Dict[str, Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """Apply filters to summary dict using the same logic as whad_autoscan_filter.py"""
    if not filters: return True, ["No filters configured"]
    if not any(rule.get("enabled", False) for rule in filters.values()):
        return True, ["No enabled filters"]

    failed_reasons, passed_filters = [], []
    for metric_name, rule in filters.items():
        if not rule.get("enabled", False): continue

        value = summary_dict.get(metric_name)
        min_val, max_val = rule.get("min"), rule.get("max")
        
        # Handle profile_label and other string-based filters with 'values' list
        if metric_name in ['profile_label', 'risk_label', 'activity_label'] and 'values' in rule:
            allowed_values = rule.get('values', [])
            if not allowed_values:
                passed_filters.append(f"{metric_name}: No restrictions")
                continue
            
            if value in allowed_values:
                passed_filters.append(f"{metric_name}: '{value}' matches allowed values")
                continue
            else:
                failed_reasons.append(f"{metric_name}: '{value}' not in allowed values {allowed_values}")
                continue

        # Handle numeric filters
        if value is None or value == "N/A":
            failed_reasons.append(f"{metric_name}: Value is None/N/A"); continue
        if isinstance(value, (int, float)) and (math.isnan(value) or value == float('inf') or value == float('-inf')):
            if metric_name == 'overall_roi' and value == float('inf'):
                if max_val is None or max_val >= 999999:
                     passed_filters.append(f"{metric_name}: Inf (passes max: {max_val})")
                     continue
                else:
                     failed_reasons.append(f"{metric_name}: Inf > {max_val} (max)"); continue
            else:
                failed_reasons.append(f"{metric_name}: Value is NaN/Inf ({value})"); continue
        try:
            if isinstance(value, str):
                if value.lower() == "n/a": failed_reasons.append(f"{metric_name}: Value is N/A"); continue
                cleaned_value = value.replace('%', '').replace('$', '').replace(',', '')
                if cleaned_value.lower() == "inf":
                    value = float('inf')
                    if max_val is None or max_val >= 999999:
                        passed_filters.append(f"{metric_name}: Inf (passes max: {max_val})")
                        continue
                    else:
                        failed_reasons.append(f"{metric_name}: Inf > {max_val} (max)"); continue
                else:
                    value = float(cleaned_value)
        except (ValueError, TypeError):
            failed_reasons.append(f"{metric_name}: Invalid numeric value ('{summary_dict.get(metric_name)}')"); continue

        if min_val is not None and value < min_val:
            failed_reasons.append(f"{metric_name}: {value} < {min_val} (min)"); continue
        if max_val is not None and value > max_val:
            failed_reasons.append(f"{metric_name}: {value} > {max_val} (max)"); continue
        passed_filters.append(f"{metric_name}: {value} (min: {min_val}, max: {max_val})")

    return (False, failed_reasons) if failed_reasons else (True, passed_filters)

# --- Token Discovery Functions ---
def fetch_tokens_from_endpoint(url: str, base_params: Dict, max_retries: int = 5) -> List[str]:
    """Fetch tokens from a specific endpoint"""
    tokens = []
    with Session(impersonate=BrowserType.chrome120, headers=COMMON_HEADERS_FETCHER, timeout=30) as session:
        for attempt in range(max_retries):
            try:
                current_params = {**base_params, "device_id": generate_device_id_fetcher()}
                current_params.update({"orderby": "swaps", "direction": "desc"}) 

                response = session.get(url, params=current_params)
                if response.status_code == 200:
                    data = parse_json(response.content)
                    if 'data' in data:
                        items_list = data['data'].get('list', []) + data['data'].get('rank', [])
                        for item in items_list:
                            addr = item.get('address') or item.get('pair_address') or item.get('token_address')
                            if addr: tokens.append(addr)
                        return list(set(tokens))
                time.sleep(min(10, (2 ** attempt) + random.uniform(0,1)))
            except Exception:
                time.sleep(min(10, (2 ** attempt)))
    return list(set(tokens))

def fetch_traders_or_holders_for_token(url_template: str, contract_address: str, base_params: Dict, 
                                     param_overrides: Dict, fetch_type: str, max_retries: int = 3) -> List[str]:
    """Fetch traders or holders for a specific token"""
    url = url_template.format(contract_address=contract_address)
    items = []
    with Session(impersonate=BrowserType.chrome120, headers=COMMON_HEADERS_FETCHER, timeout=20) as session:
        for attempt in range(max_retries):
            try:
                current_params = {**base_params, "device_id": generate_device_id_fetcher()}
                current_params.update(param_overrides)
                
                response = session.get(url, params=current_params)
                if response.status_code == 200:
                    data = parse_json(response.content)
                    if 'data' in data and 'list' in data['data']:
                        for item_data in data['data']['list']:
                            if 'address' in item_data: items.append(item_data['address'])
                    return list(set(items))
                time.sleep(min(5, (1.5 ** attempt) + random.uniform(0,0.5)))
            except Exception: 
                time.sleep(min(5, (1.5 ** attempt)))
    return list(set(items))

def discover_tokens_main(max_workers: int) -> List[str]:
    """Discover hot tokens from all endpoints"""
    all_tokens_discovered = set()
    print(f"🔍 Discovering tokens...")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(fetch_tokens_from_endpoint, endpoint, COMMON_PARAMS_FETCHER_BASE.copy()) for endpoint in TOKEN_ENDPOINTS_FETCHER]
        for future in futures:
            try: 
                tokens_from_endpoint = future.result()
                if tokens_from_endpoint:
                    all_tokens_discovered.update(tokens_from_endpoint)
            except Exception: 
                pass  # Silently handle errors
    print(f"✅ Found {len(all_tokens_discovered)} unique tokens")
    return list(all_tokens_discovered)

def collect_wallets_from_tokens_main(tokens_list: List[str], max_workers: int, batch_size: int = 20) -> List[str]:
    """Collect wallets from discovered tokens"""
    unique_wallets_collected = set()
    token_count = len(tokens_list)
    print(f"Collecting wallets from {token_count} tokens...")
    
    # Parameters for fetching traders/holders
    trader_specific_params = {"orderby": "realized_profit", "direction": "desc", "limit": "20"}
    holder_specific_params = {"cost": "20", "orderby": "amount_percentage", "direction": "desc", "limit": "20"}

    processed_batches = 0
    total_batches = (token_count + batch_size - 1) // batch_size
    
    for i in range(0, token_count, batch_size):
        batch_tokens = tokens_list[i:i + batch_size]
        processed_batches += 1
        
        # Show progress for larger batches
        if total_batches > 5:
            print(f"   Processing batch {processed_batches}/{total_batches}...")
            
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_token_type = {}
            for token_ca in batch_tokens:
                future_to_token_type[executor.submit(fetch_traders_or_holders_for_token, TRADER_URL_TEMPLATE, token_ca, COMMON_PARAMS_FETCHER_BASE.copy(), trader_specific_params, "traders")] = (token_ca, "traders")
                future_to_token_type[executor.submit(fetch_traders_or_holders_for_token, HOLDER_URL_TEMPLATE, token_ca, COMMON_PARAMS_FETCHER_BASE.copy(), holder_specific_params, "holders")] = (token_ca, "holders")
            
            for future in future_to_token_type:
                try: 
                    wallets_from_call = future.result()
                    if wallets_from_call: 
                        unique_wallets_collected.update(wallets_from_call)
                except Exception: 
                    pass  # Silently handle errors
                    
        if i + batch_size < token_count: 
            time.sleep(random.uniform(0.5, 1.0))
        
    print(f"✅ Collected {len(unique_wallets_collected)} unique wallets")
    return list(unique_wallets_collected)

# --- Webhook Functions ---
def load_webhooks_config(file_path: str) -> List[Dict[str, Any]]:
    """Load webhook configuration from JSON file with proper encoding handling"""
    if not os.path.exists(file_path):
        log_warn(f"Webhook config file not found: {file_path}")
        return []

    # Try different encodings to handle encoding issues
    encodings = ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']
    
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                config_data = parse_json(f.read())
                if not isinstance(config_data, dict) or 'webhooks' not in config_data:
                    log_error(f"Invalid webhook config format in {file_path}")
                    return []
                
                webhooks = config_data.get('webhooks', [])
                if not webhooks:
                    log_warn(f"No webhooks defined in {file_path}")
                    return []
                
                return webhooks
        except UnicodeDecodeError:
            continue  # Try next encoding
        except json.JSONDecodeError as e:
            log_error(f"Invalid JSON in webhook config file {file_path}: {str(e)}")
            return []
        except Exception as e:
            log_error(f"Error loading webhook config from {file_path}: {str(e)}")
            return []
    
    log_error(f"Failed to load webhook config from {file_path} with any supported encoding")
    return []

def send_to_discord_webhook(webhook_url_target: str, summary_dict_data: Dict[str, Any], 
                          raw_trade_data_for_chart_gen: Optional[List[Dict[str, Any]]], 
                          excel_file_path_to_attach: Optional[str] = None, 
                          max_retries_send: int = 3) -> bool:
    """Send analysis results to a Discord webhook - clean and simple"""
    
    def format_discord_time(m_val):
        if m_val is None or not isinstance(m_val, (int, float)) or m_val == "N/A" or math.isnan(m_val):
            return "N/A"
        m_float = float(m_val)
        if m_float == 0: return "0m"
        elif m_float < 1: return f"{m_float * 60:.0f}s"
        elif m_float < 60: return f"{m_float:.1f}m"
        elif m_float < 1440: return f"{m_float / 60:.1f}h"
        else: return f"{m_float / 1440:.1f}d"
    
    wallet_addr = summary_dict_data.get('wallet_address', 'N/A')
    short_wallet_addr = f"{wallet_addr[:6]}...{wallet_addr[-4:]}" if len(wallet_addr) > 10 else wallet_addr
    score = summary_dict_data.get('copyability_score', 0)
    embed_color_int = 0x2ECC71 if score >= 70 else (0xFFA500 if score >= 40 else 0xE74C3C)
    
    median_hold_str = format_discord_time(summary_dict_data.get('median_hold_time_mins'))
    median_mcap_val = summary_dict_data.get('median_market_cap', 0.0)
    median_mcap_str = f"${median_mcap_val:,.0f}" if isinstance(median_mcap_val, (int, float)) and median_mcap_val not in [None, "N/A", 0.0] else "N/A"
    
    overall_roi_val = summary_dict_data.get('overall_roi', 0.0)
    overall_roi_str = f"{overall_roi_val:.2f}%" if overall_roi_val != float('inf') else "Inf (Profit on 0 Cost)"
    
    # Create Discord embed
    embed_data = {
        "title": f"{wallet_addr}",
        "url": f"https://gmgn.ai/sol/address/{wallet_addr}",
        "color": embed_color_int,
        "timestamp": datetime.now(dt_timezone.utc).isoformat(),
        "fields": [
            {"name": "🏆 Copy Score", "value": f"**{score}/100**", "inline": True},
            {"name": "🎯 Winrate", "value": f"{summary_dict_data.get('winrate', 0.0):.2f}%" if summary_dict_data.get('total_tokens_traded', 0) > 0 else "N/A", "inline": True},
            {"name": "📈 ROI", "value": overall_roi_str, "inline": True},
            {"name": "💸 Median ROI", "value": f"{summary_dict_data.get('median_trade_roi', 0.0):.2f}%" if summary_dict_data.get('total_tokens_traded', 0) > 0 else "N/A", "inline": True},
            {"name": "📊 Avg ROI", "value": f"{summary_dict_data.get('avg_trade_roi', 0.0):.2f}%" if summary_dict_data.get('total_tokens_traded', 0) > 0 else "N/A", "inline": True},
            {"name": "⏱️ Hold Time", "value": median_hold_str if summary_dict_data.get('total_tokens_traded', 0) > 0 else "N/A", "inline": True},
            {"name": "🔄 Positions", "value": str(summary_dict_data.get('total_tokens_traded', 0)), "inline": True},
            {"name": "🕒 Last Active", "value": str(summary_dict_data.get('last_trade', 'N/A')), "inline": True},
            {"name": "📊 Entry MCAP", "value": median_mcap_str if summary_dict_data.get('total_tokens_traded', 0) > 0 else "N/A", "inline": True},
            {"name": "💰 Realized P/L", "value": f"${summary_dict_data.get('total_realized_pnl_usd', 0.0):,.2f}", "inline": True},
            {"name": "💼 Unrealized P/L", "value": f"${summary_dict_data.get('total_unrealized_pnl_usd', 0.0):,.2f} ({summary_dict_data.get('num_open_positions',0)} open)", "inline": True},
            {"name": "🏦 Net P/L", "value": f"**${summary_dict_data.get('net_pnl_sum_components_usd', 0.0):,.2f}**", "inline": True},
            {"name": "━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "value": "_ _", "inline": False}
        ],
        "footer": {
            "text": f"Analysis for {short_wallet_addr} | {summary_dict_data.get('analysis_date', '')}"
        }
    }
    
    # Add warnings if present
    warnings_text = summary_dict_data.get('warnings', '')
    if warnings_text and warnings_text.lower() != "none" and warnings_text.strip():
        embed_data["fields"].append({"name": "⚠️ Warnings", "value": warnings_text[:1020], "inline": False})
    
    # Add developer and period info
    embed_data["fields"].extend([
        {"name": "👨‍💻 Developer", "value": "[@Mr_J_dev](https://x.com/Mr_J_dev)", "inline": True},
        {"name": "📅 Period", "value": f"{summary_dict_data.get('time_period', 'N/A')}", "inline": True}
    ])
    
    # Prepare payload
    payload = {"embeds": [embed_data]}
    
    # Prepare files for multipart
    files = {}
    if raw_trade_data_for_chart_gen:
        try:
            chart_bytes = generate_daily_pnl_chart(
                raw_trade_data_for_chart_gen, 
                wallet_addr, 
                summary_dict_data.get('time_period', 'max')
            )
            if chart_bytes:
                chart_filename = f"pnl_chart_{''.join(filter(str.isalnum, short_wallet_addr))}.png"
                files[chart_filename] = chart_bytes.getvalue()
                embed_data["image"] = {"url": f"attachment://{chart_filename}"}
        except Exception:
            pass
    
        # Discord excel attachment disabled for web interface performance
        if False and excel_file_path_to_attach and os.path.exists(excel_file_path_to_attach):
            try:
                with open(excel_file_path_to_attach, 'rb') as f:
                    files[os.path.basename(excel_file_path_to_attach)] = f.read()
            except Exception:
                pass
    
    # Send to webhook
    for attempt in range(max_retries_send):
        # Choose the best method based on whether we have files
        if files:
            # Use requests for file uploads (more reliable)
            try:
                import requests
                files_dict = {filename: (filename, file_content) for filename, file_content in files.items()}
                response = requests.post(
                    webhook_url_target,
                    data={"payload_json": dumps_json(payload)},
                    files=files_dict,
                    timeout=60
                )
                
                if response.status_code in [200, 204]:
                    if WALLET_ANALYSIS_VERBOSE:
                        log_success(f"Discord webhook success with requests multipart (status {response.status_code})")
                    return True
                else:
                    if WALLET_ANALYSIS_VERBOSE:
                        log_warn(f"Discord webhook returned status {response.status_code}: {response.text[:100]}")
                        
            except Exception as e:
                if WALLET_ANALYSIS_VERBOSE:
                    log_error(f"Discord webhook error on attempt {attempt + 1} with requests: {str(e)}")
        else:
            # Use curl_cffi for JSON-only posts (better for avoiding rate limits)
            session = None
            try:
                session = Session(impersonate=BrowserType.chrome120, timeout=30)
                response = session.post(
                    webhook_url_target,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=30
                )
                
                if response.status_code in [200, 204]:
                    if WALLET_ANALYSIS_VERBOSE:
                        log_success(f"Discord webhook success with curl_cffi json (status {response.status_code})")
                    session.close()
                    return True
                else:
                    if WALLET_ANALYSIS_VERBOSE:
                        log_warn(f"Discord webhook returned status {response.status_code}: {response.text[:100]}")
                    
            except Exception as e:
                if WALLET_ANALYSIS_VERBOSE:
                    log_error(f"Discord webhook error on attempt {attempt + 1} with curl_cffi: {str(e)}")
                
                # Fallback to requests even for JSON
                try:
                    import requests
                    response = requests.post(
                        webhook_url_target,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                        timeout=30
                    )
                    
                    if response.status_code in [200, 204]:
                        if WALLET_ANALYSIS_VERBOSE:
                            log_success(f"Discord webhook success with requests json fallback (status {response.status_code})")
                        return True
                    else:
                        if WALLET_ANALYSIS_VERBOSE:
                            log_warn(f"Discord webhook fallback returned status {response.status_code}: {response.text[:100]}")
                            
                except Exception as e2:
                    if WALLET_ANALYSIS_VERBOSE:
                        log_error(f"Discord webhook fallback error: {str(e2)}")
            finally:
                # Always close the session if it was created
                if session:
                    try:
                        session.close()
                    except:
                        pass
        
        if attempt < max_retries_send - 1:
            time.sleep(random.uniform(1, 3))
    
    return False

def send_to_multiple_webhooks(summary_dict_data: Dict[str, Any], 
                            raw_trade_data_for_chart_gen: Optional[List[Dict[str, Any]]], 
                            excel_file_path_to_attach: Optional[str] = None, 
                            max_retries_send: int = 3) -> Dict[str, bool]:
    """Send analysis results to multiple webhooks - clean and simple"""
    script_dir = os.path.dirname(__file__) if '__file__' in locals() and __file__ else os.getcwd()
    webhook_cfg_path = os.path.join(script_dir, 'webhook_config.json')
    
    webhooks = load_webhooks_config(webhook_cfg_path)
    if not webhooks:
        return {}
    
    results = {}
    
    for webhook_config in webhooks:
        webhook_name = webhook_config.get('name', 'Unknown')
        webhook_url = webhook_config.get('webhook_url')
        webhook_filters = webhook_config.get('filters', {})
        
        if not webhook_url:
            results[webhook_name] = False
            continue
        
        # Apply webhook-specific filters
        if webhook_filters:
            passes_filters, filter_results = apply_filters(summary_dict_data, webhook_filters)
            if not passes_filters:
                results[webhook_name] = False
                continue
        
        # Send to webhook
        success = send_to_discord_webhook(
            webhook_url, 
            summary_dict_data, 
            raw_trade_data_for_chart_gen, 
            excel_file_path_to_attach, 
            max_retries_send
        )
        results[webhook_name] = success
    
    return results

def send_to_multiple_webhooks_with_feedback(summary_dict_data: Dict[str, Any], 
                                          raw_trade_data_for_chart_gen: Optional[List[Dict[str, Any]]], 
                                          excel_file_path_to_attach: Optional[str] = None,
                                          short_addr: str = "wallet") -> Tuple[Dict[str, bool], List[str], List[str]]:
    """Send analysis results to multiple webhooks with detailed filtering feedback"""
    script_dir = os.path.dirname(__file__) if '__file__' in locals() and __file__ else os.getcwd()
    webhook_cfg_path = os.path.join(script_dir, 'webhook_config.json')
    
    webhooks = load_webhooks_config(webhook_cfg_path)
    if not webhooks:
        return {}, [], ["No webhooks configured"]
    
    results = {}
    successful_webhooks = []
    failed_webhooks = []
    
    for webhook_config in webhooks:
        webhook_name = webhook_config.get('name', 'Unknown')
        webhook_url = webhook_config.get('webhook_url')
        webhook_filters = webhook_config.get('filters', {})
        
        if not webhook_url:
            results[webhook_name] = False
            failed_webhooks.append(f"{webhook_name} (no URL)")
            continue
        
        # Apply webhook-specific filters
        if webhook_filters:
            # Check if any filters are actually enabled
            enabled_filters = [k for k, v in webhook_filters.items() if v.get('enabled', False)]
            if enabled_filters:
                passes_filters, filter_results = apply_filters(summary_dict_data, webhook_filters)
                if not passes_filters:
                    results[webhook_name] = False
                    # Show which filters failed
                    failed_reasons = [reason for reason in filter_results if ":" in reason and ("<" in reason or ">" in reason or "not in" in reason or "None/N/A" in reason)]
                    if failed_reasons:
                        failed_webhooks.append(f"{webhook_name[:15]}{'...' if len(webhook_name) > 15 else ''}: {failed_reasons[0]}")
                    else:
                        failed_webhooks.append(f"{webhook_name} (filter failed)")
                    continue
            # If no filters are enabled, continue to send
        
        # Send to webhook
        try:
            if WALLET_ANALYSIS_VERBOSE:
                log_info(f"Attempting to send to webhook: {webhook_name}")
                log_debug(f"Data keys: {list(summary_dict_data.keys())}")
                
            success = send_to_discord_webhook(
                webhook_url, 
                summary_dict_data, 
                raw_trade_data_for_chart_gen, 
                excel_file_path_to_attach
            )
            results[webhook_name] = success
            if success:
                successful_webhooks.append(webhook_name)
                if WALLET_ANALYSIS_VERBOSE:
                    log_success(f"Successfully sent to webhook: {webhook_name}")
            else:
                failed_webhooks.append(f"{webhook_name} (Discord send failed)")
                if WALLET_ANALYSIS_VERBOSE:
                    log_error(f"Failed to send to webhook: {webhook_name}")
        except Exception as e:
            results[webhook_name] = False
            failed_webhooks.append(f"{webhook_name} (error: {str(e)[:30]})")
            if WALLET_ANALYSIS_VERBOSE:
                log_error(f"Exception sending to webhook {webhook_name}: {str(e)}")
    
    return results, successful_webhooks, failed_webhooks

# --- Main Autoscan Function ---
def main_autoscan():
    """Main autoscan workflow with clean logging"""
    print()
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 80 + Style.RESET_ALL)
    print(Fore.CYAN + Style.BRIGHT + " 🚀 Enhanced Solana Wallet Autoscan ".center(80, "=") + Style.RESET_ALL)
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 80 + Style.RESET_ALL)
    print()
    
    start_time_total_scan = time.time()

    # Get user input for max workers
    max_workers_input = input(f"{Fore.YELLOW}⚙️  Enter max threads (1-50, default {MAX_FETCH_WORKERS_DEFAULT}): {Style.RESET_ALL}")
    try:
        max_workers = int(max_workers_input) if max_workers_input.strip().isdigit() else MAX_FETCH_WORKERS_DEFAULT
        if not (1 <= max_workers <= 50):
            print(f"{Fore.YELLOW}⚠️  Invalid threads ({max_workers}). Using {MAX_FETCH_WORKERS_DEFAULT}.{Style.RESET_ALL}")
            max_workers = MAX_FETCH_WORKERS_DEFAULT
    except ValueError: 
        max_workers = MAX_FETCH_WORKERS_DEFAULT
    
    print(f"🧵 Using {max_workers} threads for fetching")

    # Ask user if they want verbose webhook debugging
    debug_input = input(f"{Fore.YELLOW}🐛 Enable webhook debugging? (y/N): {Style.RESET_ALL}").strip().lower()
    if debug_input in ['y', 'yes']:
        global WALLET_ANALYSIS_VERBOSE
        WALLET_ANALYSIS_VERBOSE = True
        print("🔧 Webhook debugging enabled")

    # Define analysis periods
    analysis_periods_to_scan = ["7d", "14d", "30d"]
    print(f"📊 Analysis periods: {', '.join(analysis_periods_to_scan)}")
    print()

    # Phase 1: Token Discovery & Wallet Collection
    print(f"{Fore.CYAN}{Style.BRIGHT}🔍 Phase 1: Token Discovery & Wallet Collection{Style.RESET_ALL}")
    print("─" * 50)
    
    print("📡 Discovering hot tokens from exchanges...")
    discovered_tokens = discover_tokens_main(max_workers)
    if not discovered_tokens: 
        print(f"{Fore.RED}❌ No tokens discovered. Exiting.{Style.RESET_ALL}")
        return
    print(f"✅ Found {len(discovered_tokens)} unique tokens")
    
    print("👥 Collecting wallets from token traders/holders...")
    wallets_to_analyze = collect_wallets_from_tokens_main(discovered_tokens, max_workers)
    if not wallets_to_analyze: 
        print(f"{Fore.RED}❌ No wallets collected. Exiting.{Style.RESET_ALL}")
        return
    
    print(f"✅ Collected {len(wallets_to_analyze)} unique wallets")
    print(f"{Fore.GREEN}✨ Phase 1 Complete!{Style.RESET_ALL}")
    print()

    # Phase 2: Wallet Analysis & Reporting
    print(f"{Fore.CYAN}{Style.BRIGHT}📈 Phase 2: Wallet Analysis & Reporting{Style.RESET_ALL}")
    print("─" * 50)
    
    print("🔧 Using webhook-specific filters only")
    
    analyzed_reports_count = 0
    sent_notifications_count = 0
    
    # Setup base directory for temporary files (no longer creating a permanent temp folder)
    script_base_dir = os.path.dirname(__file__) if '__file__' in locals() and __file__ else os.getcwd()

    print(f"Starting analysis of {len(wallets_to_analyze)} wallets...")
    print()

    # Process each wallet (single best period analysis - much faster!)
    for wallet_idx, wallet_address_current in enumerate(wallets_to_analyze):
        short_addr_disp = f"{wallet_address_current[:6]}...{wallet_address_current[-4:]}"
        
        # Progress indicator
        progress = f"[{wallet_idx + 1:>{len(str(len(wallets_to_analyze)))}}/{len(wallets_to_analyze)}]"
        print(f"{Fore.BLUE}{progress}{Style.RESET_ALL} {short_addr_disp}", end="", flush=True)
        
        best_analysis = None
        best_score = 0
        
        # Find best period for this wallet
        for period_to_scan in analysis_periods_to_scan:
            try:
                # Fetch wallet data
                paginator_instance = WalletPaginator(
                    wallet_address_current, 
                    time_period=period_to_scan, 
                    verbose=False
                )
                raw_wallet_trade_data = paginator_instance.fetch_all()
                
                if not raw_wallet_trade_data:
                    continue

                # Calculate metrics
                metrics_calculated = calculate_metrics(raw_wallet_trade_data)
                if (metrics_calculated.get('total_token_positions', 0) == 0 and 
                    metrics_calculated.get('num_open_positions_with_cost', 0) == 0):
                    continue
                
                # Format results and score
                formatted_summary_dict = format_results_as_dict(
                    metrics_calculated, wallet_address_current, period_to_scan
                )
                
                # Calculate score
                score_info = calculate_wallet_score_and_labels(formatted_summary_dict, period_to_scan)
                formatted_summary_dict.update(score_info)
                
                # Skip inactive or holder-only wallets
                profile_label = formatted_summary_dict.get('profile_label', '')
                total_trades = formatted_summary_dict.get('total_tokens_traded', 0)
                
                if (profile_label == WalletClassification.INACTIVE.value or
                    (profile_label == WalletClassification.PORTFOLIO_HOLDER.value and total_trades == 0)):
                    continue

                # Check if this is the best analysis for this wallet
                current_score = formatted_summary_dict.get('copyability_score', 0)
                if current_score > best_score:
                    best_score = current_score
                    best_analysis = (formatted_summary_dict, raw_wallet_trade_data, period_to_scan)
                    
            except Exception as e:
                continue
        
        # Process best analysis if found
        if best_analysis:
            formatted_summary_dict, raw_wallet_trade_data, best_period = best_analysis
            
            analyzed_reports_count += 1

            # Generate Excel file if enabled (directly in script directory, will be deleted after sending)
            excel_file_generated_path = None
            if ATTACH_EXCEL_TO_DISCORD:
                safe_wallet_fn_part = "".join(c if c.isalnum() else "_" for c in wallet_address_current)
                excel_filename_temp = f"{safe_wallet_fn_part}_{best_period}_{int(time.time())}_Analysis.xlsx"
                excel_full_temp_path = os.path.join(script_base_dir, excel_filename_temp)
                
                excel_file_generated_path = generate_excel_analysis_file(
                    formatted_summary_dict, raw_wallet_trade_data, excel_full_temp_path
                )

            # Send to Discord webhooks with feedback
            webhook_send_results, successful_webhooks, failed_webhooks = send_to_multiple_webhooks_with_feedback(
                formatted_summary_dict, raw_wallet_trade_data, excel_file_generated_path, short_addr_disp
            )

            # Clean up temp files
            if excel_file_generated_path and os.path.exists(excel_file_generated_path):
                try:
                    os.remove(excel_file_generated_path)
                except:
                    pass

            # Display result with detailed feedback
            if successful_webhooks:
                print(f" → ✅ sent to {len(successful_webhooks)} Discord(s)")
                sent_notifications_count += 1
            else:
                # Show the actual failure reason
                if failed_webhooks:
                    print(f" → ❌ {failed_webhooks[0]}")
                else:
                    print(f" → ❌ no webhooks processed")
        else:
            print(f" → ⚫ no data")
        
        # Sleep between wallets
        if wallet_idx < len(wallets_to_analyze) - 1:
            time.sleep(random.uniform(0.5, 1.5))

    # Final summary
    total_execution_time_scan = time.time() - start_time_total_scan
    print()
    print(f"{Fore.GREEN}✨ Phase 2 Complete!{Style.RESET_ALL}")
    print()
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 80 + Style.RESET_ALL)
    print(f"{Fore.GREEN}{Style.BRIGHT}🎉 Autoscan Complete!{Style.RESET_ALL}")
    print(f"📊 Wallets Analyzed: {len(wallets_to_analyze)}")
    print(f"📈 Reports Generated: {analyzed_reports_count}")
    print(f"📤 Notifications Sent: {sent_notifications_count}")
    print(f"⏱️  Total Time: {total_execution_time_scan:.1f}s ({total_execution_time_scan/60:.1f}m)")
    print(Fore.MAGENTA + Style.BRIGHT + "=" * 80 + Style.RESET_ALL)

# --- Main Execution ---
if __name__ == "__main__":
    # Check for webhook configuration
    script_dir = os.path.dirname(__file__) if '__file__' in locals() and __file__ else os.getcwd()
    webhook_cfg_path = os.path.join(script_dir, 'webhook_config.json')
    
    if not os.path.exists(webhook_cfg_path):
        log_warn(f"webhook_config.json not found at {webhook_cfg_path}.")
        if DISCORD_WEBHOOK_URL and DISCORD_WEBHOOK_URL.startswith("https://discord.com/api/webhooks/"):
            log_info("Creating a default webhook_config.json using DISCORD_WEBHOOK_URL from script.")
            default_webhook_config = {
                "webhooks": [
                    {
                        "name": "Default Webhook (from script)",
                        "webhook_url": DISCORD_WEBHOOK_URL,
                        "filters": {} 
                    }
                ]
            }
            try:
                with open(webhook_cfg_path, 'w') as f:
                    f.write(dumps_json(default_webhook_config)) 
                log_success(f"Created default webhook_config.json at {webhook_cfg_path}")
            except Exception as e_create_cfg:
                log_error(f"Could not create default webhook_config.json: {e_create_cfg}")
        else:
            log_error("DISCORD_WEBHOOK_URL is not set or invalid, and webhook_config.json is missing. No webhooks will be used unless a default one is configured in the script.")

    # Run the main autoscan
    try: 
        main_autoscan()
    except KeyboardInterrupt: 
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}Process interrupted. Exiting.{Style.RESET_ALL}")
        sys.exit(0)
    except Exception as e_global_run:
        log_error(f"Critical error in main autoscan: {type(e_global_run).__name__} - {str(e_global_run)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
