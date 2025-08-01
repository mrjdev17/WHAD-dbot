"""
Wallet Analysis Service
Extracted from app.py to provide modular wallet analysis functionality
"""
import asyncio
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

# Import existing WHAD functionality
from legacy_whad import (
    WalletPaginator, calculate_metrics, format_results_as_dict,
    calculate_wallet_score_and_labels, generate_excel_analysis_file,
    sanitize_username_for_filename, log_info, log_error, log_warn,
    run_blocking, WalletClassification
)
from services.concurrency_manager import synchronized, run_once

# Import core modules
from core.config import get_config
from core.validation import validate_wallet_address, validate_time_period, ValidationError
from core.error_handling import (
    WHADException, NetworkError, APIError, RateLimitError,
    retry_with_backoff, handle_api_errors, safe_execution,
    WALLET_FETCH_RETRY_CONFIG, RetryHandler
)
from core.data_models import AnalysisResult, WalletMetrics, WalletScore, TradeData, OpenPosition
from services.gmgn_api_service import fetch_wallet_gmgn_data


class WalletAnalysisError(WHADException):
    """Wallet analysis specific errors"""
    pass


class ImprovedWalletAnalyzer:
    """Improved wallet analyzer with better error handling and caching"""
    
    def __init__(self):
        self.config = get_config()
        self.retry_handler = RetryHandler(WALLET_FETCH_RETRY_CONFIG)
    
    @handle_api_errors
    @retry_with_backoff(max_retries=3, base_delay=1.0, retryable_errors=[NetworkError, APIError])
    async def fetch_wallet_data(self, wallet_address: str, time_period: str) -> list:
        """Fetch wallet data with improved error handling"""
        try:
            # Validate inputs
            validate_wallet_address(wallet_address)
            validate_time_period(time_period)
            
            log_info(f"Fetching wallet data for {wallet_address[:8]}... (period: {time_period})")
            
            # Use existing WHAD functionality
            paginator = WalletPaginator(wallet_address, time_period)
            raw_data = await run_blocking(paginator.fetch_all)
            
            if not raw_data:
                raise WalletAnalysisError(f"No data found for wallet {wallet_address}")
            
            log_info(f"Successfully fetched {len(raw_data)} transactions")
            return raw_data
            
        except ValidationError as e:
            log_error(f"Validation error: {e}")
            raise
        except Exception as e:
            log_error(f"Error fetching wallet data: {e}")
            raise WalletAnalysisError(f"Failed to fetch wallet data: {str(e)}")
    
    @run_once(cache_key=None)  # Will use function name + args as cache key
    async def analyze_wallet(self, wallet_address: str, time_period: str, username: str = "user") -> AnalysisResult:
        """Analyze wallet with comprehensive metrics and scoring"""
        try:
            start_time = time.time()
            log_info(f"Starting wallet analysis for {wallet_address[:8]}... (user: {username})")
            
            # Fetch wallet data and GMGN data concurrently
            wallet_data_task = self.fetch_wallet_data(wallet_address, time_period)
            # Always use 7d for GMGN data (SOL balance and tags)
            gmgn_data_task = fetch_wallet_gmgn_data(wallet_address, '7d')
            
            # Wait for both to complete
            raw_data, gmgn_data = await asyncio.gather(wallet_data_task, gmgn_data_task, return_exceptions=True)
            
            # Handle wallet data
            if isinstance(raw_data, Exception):
                raise raw_data
            
            # Handle GMGN data (non-critical, continue if it fails)
            if isinstance(gmgn_data, Exception):
                log_warn(f"GMGN data fetch failed for {wallet_address[:8]}...: {gmgn_data}")
                gmgn_data = {'success': False, 'sol_balance': 0.0, 'tags': [], 'error': str(gmgn_data)}
            
            # Filter data by time period
            filtered_data = self._filter_data_by_time_period(raw_data, time_period)
            
            # Calculate metrics
            metrics_dict = calculate_metrics(filtered_data, time_period)
            metrics = WalletMetrics.from_dict(metrics_dict)
            
            # Calculate wallet score
            score_result = calculate_wallet_score_and_labels(metrics_dict, time_period)
            score = WalletScore.from_dict(score_result)
            
            # Generate Excel file
            excel_path = None
            try:
                # Create summary dict with wallet_address included
                summary_dict = format_results_as_dict(metrics_dict, wallet_address, time_period)
                
                # Generate filename with timestamp
                sanitized_username = sanitize_username_for_filename(username)
                safe_wallet_part = "".join(c if c.isalnum() else "_" for c in wallet_address)
                excel_filename = f"{safe_wallet_part}_{time_period}_{sanitized_username}_{int(time.time())}_Analysis.xlsx"
                
                excel_path = generate_excel_analysis_file(
                    summary_dict, filtered_data, excel_filename
                )
                log_info(f"Generated Excel report: {excel_path}")
            except Exception as e:
                log_warn(f"Failed to generate Excel report: {e}")
            
            # Extract trades and open positions from filtered data
            trades = []
            open_positions = []
            
            for trade_dict in filtered_data:
                try:
                    # Create TradeData from the raw trade dictionary
                    trade = TradeData(
                        status=trade_dict.get('status', ''),
                        symbol=trade_dict.get('symbol', ''),
                        name=trade_dict.get('name', ''),
                        contract_address=trade_dict.get('contract_address', ''),
                        position_pnl_roi_percent=trade_dict.get('position_pnl_roi_percent', 0.0),
                        position_pnl_usd=trade_dict.get('position_pnl_usd', 0.0),
                        history_bought_cost_total=trade_dict.get('history_bought_cost_total', 0.0),
                        current_value_plus_sold_income=trade_dict.get('current_value_plus_sold_income', 0.0),
                        actual_missed_profit_percent=trade_dict.get('actual_missed_profit_percent', 0.0),
                        roundtrip_missed_profit_percent=trade_dict.get('roundtrip_missed_profit_percent', 0.0),
                        hold_time_minutes_current_or_final=trade_dict.get('hold_time_minutes_current_or_final', 0.0),
                        entry_market_cap=trade_dict.get('entry_market_cap', 0.0),
                        num_buys_30d=trade_dict.get('num_buys_30d', 0),
                        num_sells_30d=trade_dict.get('num_sells_30d', 0),
                        avg_buy_price=trade_dict.get('avg_buy_price', 0.0),
                        current_or_avg_sell_price=trade_dict.get('current_or_avg_sell_price', 0.0),
                        tokens_bought_total=trade_dict.get('tokens_bought_total', 0.0),
                        tokens_sold_total=trade_dict.get('tokens_sold_total', 0.0),
                        first_buy_time=trade_dict.get('first_buy_time', ''),
                        last_activity_or_sell_time=trade_dict.get('last_activity_or_sell_time', ''),
                        hold_time_readable=trade_dict.get('hold_time_readable', ''),
                        exit_or_current_market_cap=trade_dict.get('exit_or_current_market_cap', 0.0),
                        first_entry_market_cap=trade_dict.get('first_entry_market_cap', 'N/A'),
                        last_exit_market_cap=trade_dict.get('last_exit_market_cap', 'N/A'),
                        roundtrip_ath_market_cap=trade_dict.get('roundtrip_ath_market_cap', 0.0)
                    )
                    trades.append(trade)
                    
                    # If it's an open position, also add to open_positions
                    if trade_dict.get('status', '').lower() == 'open':
                        open_pos = OpenPosition(
                            symbol=trade_dict.get('symbol', ''),
                            name=trade_dict.get('name', ''),
                            contract_address=trade_dict.get('contract_address', ''),
                            amount_held=trade_dict.get('tokens_bought_total', 0.0) - trade_dict.get('tokens_sold_total', 0.0),
                            cost_basis_usd=trade_dict.get('history_bought_cost_total', 0.0),
                            avg_buy_price_open=trade_dict.get('avg_buy_price', 0.0),
                            current_value_usd=trade_dict.get('current_value_plus_sold_income', 0.0),
                            unrealized_pnl_usd_open=trade_dict.get('position_pnl_usd', 0.0),
                            unrealized_roi_percent_open=trade_dict.get('position_pnl_roi_percent', 0.0),
                            last_active_at=trade_dict.get('last_activity_or_sell_time', '')
                        )
                        open_positions.append(open_pos)
                        
                except Exception as e:
                    log_warn(f"Failed to parse trade data: {e}")
                    continue
            
            log_info(f"Extracted {len(trades)} trades and {len(open_positions)} open positions")
            
            # Create analysis result
            result = AnalysisResult(
                wallet_address=wallet_address,
                time_period=time_period,
                analysis_date=datetime.now(timezone.utc).isoformat(),
                metrics=metrics,
                score=score,
                trades=trades,
                open_positions=open_positions,
                excel_file_path=excel_path
            )
            
            # Add GMGN data to result
            if hasattr(result, '__dict__'):
                result.gmgn_data = gmgn_data
            else:
                # If result is immutable, we'll handle this in the API layer
                result._gmgn_data = gmgn_data
            
            analysis_time = time.time() - start_time
            log_info(f"Wallet analysis completed in {analysis_time:.2f}s")
            
            return result
            
        except Exception as e:
            log_error(f"Wallet analysis failed: {e}")
            raise WalletAnalysisError(f"Analysis failed: {str(e)}")
    
    def _filter_data_by_time_period(self, raw_data: list, target_period: str) -> list:
        """Filter data by time period"""
        # If no data or MAX period, return all data
        if not raw_data or target_period.upper() == 'MAX':
            return raw_data
        
        # Convert period to hours
        period_hours = {
            '6H': 6,
            '1D': 24,
            '7D': 168,
            '14D': 336,
            '30D': 720
        }.get(target_period.upper())
        
        if not period_hours:
            log_warn(f"Unknown time period: {target_period}, returning all data")
            return raw_data
        
        # Calculate cutoff timestamp
        current_time = time.time()
        cutoff_time = current_time - (period_hours * 3600)
        
        filtered_data = []
        for entry in raw_data:
            try:
                # Check various timestamp fields
                timestamp = None
                for field in ['timestamp', 'time', 'created_at', 'date', 'last_active_timestamp', 'blockTime']:
                    if field in entry and entry[field]:
                        timestamp = entry[field]
                        break
                
                if timestamp is None:
                    # Include entries without timestamps
                    filtered_data.append(entry)
                    continue
                
                # Convert timestamp to seconds if needed
                if isinstance(timestamp, str):
                    # Try to parse ISO format
                    try:
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                        timestamp = dt.timestamp()
                    except:
                        # Skip entries with unparseable timestamps
                        filtered_data.append(entry)
                        continue
                
                # Include entry if it's within the time period
                if timestamp >= cutoff_time:
                    filtered_data.append(entry)
                    
            except Exception as e:
                # Include entries that cause errors to avoid data loss
                filtered_data.append(entry)
        
        log_info(f"Filtered {len(raw_data)} entries to {len(filtered_data)} for period {target_period}")
        return filtered_data


class WalletAnalyzer:
    """Legacy wallet analyzer for compatibility"""
    
    def __init__(self):
        self.improved_analyzer = ImprovedWalletAnalyzer()
    
    async def analyze(self, wallet_address: str, time_period: str, username: str = "user") -> Dict[str, Any]:
        """Analyze wallet and return dictionary result"""
        try:
            result = await self.improved_analyzer.analyze_wallet(wallet_address, time_period, username)
            return result.to_dict()
        except Exception as e:
            log_error(f"Legacy analyzer error: {e}")
            raise


def validate_solana_wallet(address):
    """Validate Solana wallet address format"""
    if not address or not isinstance(address, str):
        return False
    
    # Basic length check (Solana addresses are typically 32-44 characters)
    if len(address) < 32 or len(address) > 44:
        return False
    
    # Check for valid base58 characters
    valid_chars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    return all(c in valid_chars for c in address)


def generate_group_color(index):
    """Generate consistent color for wallet groups"""
    colors = [
        '#3498db',  # Blue
        '#e74c3c',  # Red  
        '#2ecc71',  # Green
        '#f39c12',  # Orange
        '#9b59b6',  # Purple
        '#1abc9c',  # Turquoise
        '#34495e',  # Dark Blue
        '#e67e22',  # Carrot
        '#95a5a6',  # Silver
        '#f1c40f',  # Yellow
        '#8e44ad',  # Wisteria
        '#16a085',  # Green Sea
        '#2c3e50',  # Midnight Blue
        '#d35400',  # Pumpkin
        '#7f8c8d'   # Asbestos
    ]
    return colors[index % len(colors)]


async def analyze_wallet_async(wallet_address, time_period, username="user"):
    """Async wrapper for wallet analysis - maintains compatibility"""
    analyzer = ImprovedWalletAnalyzer()
    return await analyzer.analyze_wallet(wallet_address, time_period, username)


def map_time_period_to_legacy(time_period: str) -> str:
    """Map time period to legacy format"""
    period_mapping = {
        '6H': '6h',
        '1D': '1d', 
        '7D': '7d',
        '14D': '14d',
        '30D': '30d',
        'MAX': 'max'
    }
    return period_mapping.get(time_period, time_period.lower())


def filter_data_by_time_period(raw_data: list, target_period: str) -> list:
    """Filter raw wallet data by specified time period"""
    if not raw_data or target_period == 'MAX':
        return raw_data
    
    # Get current time
    now = datetime.now(timezone.utc)
    
    # Calculate cutoff time based on period
    period_hours = {
        '6H': 6,
        '1D': 24,
        '7D': 24 * 7,
        '14D': 24 * 14,
        '30D': 24 * 30
    }
    
    hours = period_hours.get(target_period)
    if not hours:
        log_warn(f"Unknown time period: {target_period}, returning all data")
        return raw_data
    
    cutoff_timestamp = now.timestamp() - (hours * 3600)
    
    # Filter data based on timestamp
    filtered_data = []
    for entry in raw_data:
        try:
            # Try different timestamp fields that might exist
            timestamp_fields = ['timestamp', 'time', 'created_at', 'date']
            entry_timestamp = None
            
            for field in timestamp_fields:
                if field in entry and entry[field]:
                    entry_timestamp = entry[field]
                    break
            
            if entry_timestamp:
                # Convert to timestamp if it's a string
                if isinstance(entry_timestamp, str):
                    try:
                        entry_dt = datetime.fromisoformat(entry_timestamp.replace('Z', '+00:00'))
                        entry_timestamp = entry_dt.timestamp()
                    except:
                        continue
                
                # Include if within time period
                if entry_timestamp >= cutoff_timestamp:
                    filtered_data.append(entry)
            else:
                # If no timestamp found, include the entry
                filtered_data.append(entry)
                
        except Exception as e:
            log_warn(f"Error filtering entry: {e}")
            # Include problematic entries to avoid data loss
            filtered_data.append(entry)
    
    log_info(f"Filtered {len(raw_data)} entries to {len(filtered_data)} for period {target_period}")
    return filtered_data


async def analyze_wallet_performance_fast(wallet_address: str, time_period: str) -> dict:
    """Fast wallet performance analysis for dashboard"""
    try:
        analyzer = ImprovedWalletAnalyzer()
        result = await analyzer.analyze_wallet(wallet_address, time_period)
        
        # Return simplified metrics for performance dashboard
        return {
            'wallet_address': wallet_address,
            'pnl': result.metrics.total_realized_pnl_usd + result.metrics.total_unrealized_pnl_usd,
            'roi': result.metrics.overall_roi,
            'total_trades': result.metrics.total_tokens_traded,
            'wins': result.metrics.winning_trades,
            'losses': result.metrics.losing_trades,
            'win_rate': result.metrics.winrate,
            'score': result.score.total_score,
            'median_roi': result.metrics.median_trade_roi,
            'avg_roi': result.metrics.avg_trade_roi,
            'median_hold_time': result.metrics.median_hold_time_mins / 60.0,  # Convert to hours
            'entry_mcap': result.metrics.median_market_cap,
            'last_trade': result.metrics.last_trade,
            'analysis_success': True,
            'error_message': None
        }
        
    except Exception as e:
        log_error(f"Fast analysis failed for {wallet_address}: {e}")
        return {
            'wallet_address': wallet_address,
            'pnl': 0.0,
            'roi': 0.0,
            'total_trades': 0,
            'wins': 0,
            'losses': 0,
            'win_rate': 0.0,
            'score': 0.0,
            'median_roi': 0.0,
            'avg_roi': 0.0,
            'median_hold_time': 0.0,
            'entry_mcap': 0.0,
            'last_trade': 'N/A',
            'analysis_success': False,
            'error_message': str(e)
        } 