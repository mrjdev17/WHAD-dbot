"""
Roundtripped ATH Analyzer Module
Analyzes missed gains (roundtripped ATH) for wallet positions by tracking peak market cap 
between first buy and last sell times using live OHLCV data fetched from API.
"""

import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging

# Import the ultra-fast OHLCV fetcher
from .ultra_fast_market_data import ultra_fast_fetcher

logger = logging.getLogger(__name__)

class RoundtripATHAnalyzer:
    def __init__(self, max_workers=15, max_retries=1):
        """Initialize with ultra-fast settings for maximum performance"""
        self.ohlcv_fetcher = ultra_fast_fetcher  # Use ultra-fast fetcher
        self.data_cache = {}  # Cache data for the session to avoid repeated API calls
        self.cache_lock = threading.Lock()  # Thread-safe cache access
        self.max_workers = max_workers  # 15 parallel workers for speed
        self.max_retries = max_retries  # Only 1 retry for speed
    
    def fetch_ohlcv_data_for_timerange(self, contract_address: str, start_timestamp: float, end_timestamp: float) -> Optional[List[Dict]]:
        """
        Fetch OHLCV data for a specific time range using the OHLCV fetcher
        
        Args:
            contract_address: Token contract address
            start_timestamp: Start time in seconds (Unix timestamp)
            end_timestamp: End time in seconds (Unix timestamp)
        
        Returns:
            List of candle data or None if failed
        """
        cache_key = f"{contract_address}_{int(start_timestamp)}_{int(end_timestamp)}"
        
        # Check cache first (thread-safe)
        with self.cache_lock:
            if cache_key in self.data_cache:
                logger.info(f"Using cached OHLCV data for {contract_address}")
                return self.data_cache[cache_key]
        
        try:
            logger.info(f"Fetching OHLCV data for {contract_address} from {datetime.fromtimestamp(start_timestamp)} to {datetime.fromtimestamp(end_timestamp)}")
            
            # Use the targeted fetcher method with retry mechanism
            candles = self._fetch_candles_with_retry(contract_address, start_timestamp, end_timestamp)
            
            # Cache the result (thread-safe)
            with self.cache_lock:
                self.data_cache[cache_key] = candles
            
            if not candles:
                logger.warning(f"No OHLCV data fetched for {contract_address}")
                return None
            
            logger.info(f"Found {len(candles)} candles in time range for {contract_address}")
            return candles
            
        except Exception as e:
            logger.error(f"Error fetching OHLCV data for {contract_address}: {e}")
            return None
    
    def _fetch_candles_with_retry(self, contract_address: str, start_timestamp: float, end_timestamp: float) -> Optional[List[Dict]]:
        """
        Ultra-fast fetch with minimal retry for maximum speed
        """
        for attempt in range(self.max_retries):
            try:
                candles = self._fetch_candles_for_timerange(contract_address, start_timestamp, end_timestamp)
                if candles is not None:
                    return candles
                
                if attempt < self.max_retries - 1:
                    time.sleep(0.1)  # Ultra-fast retry: 0.1s instead of 2-6s
                    
            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(0.1)  # Ultra-fast retry on exception
                else:
                    logger.warning(f"Fast retry failed for {contract_address}: {e}")
        
        return None
    
    def _fetch_candles_for_timerange(self, contract_address: str, start_timestamp: float, end_timestamp: float) -> Optional[List[Dict]]:
        """
        Fetch candles for a specific time range using the optimized OHLCV fetcher
        This is more efficient than fetching all historical data
        """
        try:
            # Convert to milliseconds for the API
            start_ms = int(start_timestamp * 1000)
            end_ms = int(end_timestamp * 1000)
            
            logger.info(f"Making optimized API request for time range...")
            
            # Use ultra-fast fetcher for maximum speed
            candles = self.ohlcv_fetcher.fetch_candles_ultra_fast(contract_address, start_ms, end_ms)
            
            return candles
                    
        except Exception as e:
            logger.error(f"Error in optimized fetch: {e}")
            return None
    
    def _extract_candle_timestamp(self, candle) -> Optional[float]:
        """Extract timestamp from candle data in seconds"""
        try:
            if isinstance(candle, dict):
                return candle.get('time', 0) / 1000  # Convert ms to seconds
            elif isinstance(candle, list) and len(candle) > 0:
                return candle[0] / 1000  # Convert ms to seconds
            return None
        except:
            return None
    
    def parse_candle_data(self, candle) -> Optional[Dict]:
        """
        Parse individual candle data to extract timestamp, high, low, and market cap
        Handles both dict and list formats
        """
        try:
            if isinstance(candle, dict):
                # Dict format: {time: timestamp, high: price, low: price, market_cap: cap}
                timestamp = candle.get('time', 0) / 1000  # Convert ms to seconds
                high = float(candle.get('high', 0))
                low = float(candle.get('low', 0))
                market_cap = float(candle.get('market_cap', 0))
            elif isinstance(candle, list) and len(candle) >= 6:
                # List format: [timestamp, open, high, low, close, volume, market_cap?, ...]
                timestamp = candle[0] / 1000  # Convert ms to seconds
                high = float(candle[2])
                low = float(candle[3])
                # Market cap might be at index 6 or calculated from price * supply
                market_cap = float(candle[6]) if len(candle) > 6 else 0
            else:
                logger.warning(f"Unknown candle format: {candle}")
                return None
            
            return {
                'timestamp': timestamp,
                'high': high,
                'low': low,
                'mid_price': (high + low) / 2,  # Using (High + Low) / 2 as requested
                'market_cap': market_cap
            }
            
        except Exception as e:
            logger.error(f"Error parsing candle data: {e}")
            return None
    
    def find_peak_market_cap(self, candles: List[Dict], start_timestamp: float, end_timestamp: float) -> Tuple[float, float]:
        """
        Find the peak market cap between start and end timestamps
        Returns (peak_market_cap, peak_timestamp)
        """
        if not candles:
            return 0, 0
        
        peak_market_cap = 0
        peak_timestamp = 0
        
        for candle in candles:
            parsed = self.parse_candle_data(candle)
            if not parsed:
                continue
            
            candle_timestamp = parsed['timestamp']
            
            # Check if candle is within our time range
            if start_timestamp <= candle_timestamp <= end_timestamp:
                # Use mid_price * token_supply or direct market_cap if available
                current_market_cap = parsed['market_cap']
                
                # If market_cap is not directly available, we might need to calculate it
                # from price data, but this requires token supply info
                if current_market_cap == 0:
                    # Fallback: assume market cap is proportional to mid_price
                    # This is not accurate but provides relative comparison
                    current_market_cap = parsed['mid_price']
                
                if current_market_cap > peak_market_cap:
                    peak_market_cap = current_market_cap
                    peak_timestamp = candle_timestamp
        
        return peak_market_cap, peak_timestamp
    
    def calculate_roundtrip_ath_for_trade(self, trade_data: Dict) -> Dict:
        """
        Calculate roundtripped ATH for a single trade
        
        Args:
            trade_data: Dictionary containing trade information with keys:
                - contract_address: Token contract address
                - start_holding_at: Timestamp of first buy
                - end_holding_at: Timestamp of last sell (or None for open positions)
                - entry_market_cap: Market cap at entry
                - exit_or_current_market_cap: Market cap at exit/current
        
        Returns:
            Dictionary with roundtrip ATH analysis
        """
        contract_address = trade_data.get('contract_address', '')
        start_timestamp = trade_data.get('start_holding_at')
        end_timestamp = trade_data.get('end_holding_at')
        
        # For open positions, use current time
        if not end_timestamp:
            end_timestamp = datetime.now().timestamp()
        
        # Fetch OHLCV data for the specific time range
        candles = self.fetch_ohlcv_data_for_timerange(contract_address, start_timestamp, end_timestamp)
        
        result = {
            'roundtrip_ath_market_cap': 0,
            'roundtrip_missed_profit_percent': 0.0,
            'actual_missed_profit_percent': 0.0,
            'has_roundtrip_ath': False,
            'ath_analysis_status': 'Missing data'
        }
        
        if not candles or not start_timestamp:
            result['ath_analysis_status'] = 'Missing data'
            return result
        
        try:
            # Convert timestamps to seconds if they're in milliseconds
            if start_timestamp > 1e10:
                start_timestamp /= 1000
            if end_timestamp > 1e10:
                end_timestamp /= 1000
            
            # Find peak market cap in the holding period
            peak_market_cap, peak_timestamp = self.find_peak_market_cap(
                candles, start_timestamp, end_timestamp
            )
            
            if peak_market_cap > 0:
                result['roundtrip_ath_market_cap'] = peak_market_cap
                
                # Calculate missed gains
                entry_market_cap = trade_data.get('entry_market_cap', 0)
                exit_market_cap = trade_data.get('exit_or_current_market_cap', 0)
                
                if entry_market_cap > 0 and peak_market_cap > entry_market_cap:
                    # Calculate missed profit percentage (rounded to 2 decimal places)
                    missed_profit_percent = ((peak_market_cap - entry_market_cap) / entry_market_cap) * 100
                    result['roundtrip_missed_profit_percent'] = round(missed_profit_percent, 2)
                    
                    # Calculate actual missed profit (max potential - realized ROI)
                    realized_roi = trade_data.get('position_pnl_roi_percent', 0)
                    if isinstance(realized_roi, (int, float)):
                        # For negative ROI, treat as 0 to avoid inflating missed profits
                        actual_missed = missed_profit_percent - max(0, realized_roi)
                        result['actual_missed_profit_percent'] = max(0, round(actual_missed, 2))
                    else:
                        result['actual_missed_profit_percent'] = 0.0
                    
                    # Check if this was actually a "roundtrip" (missed opportunity)
                    # Peak should be higher than both entry and exit
                    if exit_market_cap > 0 and peak_market_cap > exit_market_cap:
                        result['has_roundtrip_ath'] = True
                        result['ath_analysis_status'] = 'Roundtrip detected'
                    else:
                        result['ath_analysis_status'] = 'No roundtrip (sold at/near peak)'
                else:
                    result['ath_analysis_status'] = 'No significant peak'
            else:
                result['ath_analysis_status'] = 'No peak data found'
                
        except Exception as e:
            logger.error(f"Error calculating roundtrip ATH: {e}")
            result['ath_analysis_status'] = f'Error: {str(e)}'
        
        return result
    
    def add_roundtrip_ath_to_trades(self, trades_data: List[Dict]) -> List[Dict]:
        """
        Add roundtripped ATH analysis to a list of trades using threading for faster processing
        
        Args:
            trades_data: List of trade dictionaries
            
        Returns:
            List of trades with roundtrip ATH data added
        """
        if not trades_data:
            return []
        
        enhanced_trades = [None] * len(trades_data)  # Pre-allocate list with correct size
        
        def process_trade(index, trade):
            """Process a single trade and return the enhanced version"""
            try:
                enhanced_trade = trade.copy()
                ath_analysis = self.calculate_roundtrip_ath_for_trade(trade)
                enhanced_trade.update(ath_analysis)
                return index, enhanced_trade
            except Exception as e:
                logger.error(f"Error processing trade {index}: {e}")
                enhanced_trade = trade.copy()
                # Add default error values
                enhanced_trade.update({
                    'roundtrip_ath_market_cap': 0,
                    'roundtrip_missed_profit_percent': 0.0,
                    'actual_missed_profit_percent': 0.0,
                    'has_roundtrip_ath': False,
                    'ath_analysis_status': f'Error: {str(e)}'
                })
                return index, enhanced_trade
        
        # Use threading for parallel processing
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all trades for processing
            futures = {
                executor.submit(process_trade, i, trade): i 
                for i, trade in enumerate(trades_data)
            }
            
            # Collect results as they complete
            for future in as_completed(futures):
                try:
                    index, enhanced_trade = future.result()
                    enhanced_trades[index] = enhanced_trade
                except Exception as e:
                    index = futures[future]
                    logger.error(f"Error in thread for trade {index}: {e}")
                    # Fallback to original trade with error status
                    enhanced_trade = trades_data[index].copy()
                    enhanced_trade.update({
                        'roundtrip_ath_market_cap': 0,
                        'roundtrip_missed_profit_percent': 0.0,
                        'actual_missed_profit_percent': 0.0,
                        'has_roundtrip_ath': False,
                        'ath_analysis_status': 'Threading error'
                    })
                    enhanced_trades[index] = enhanced_trade
        
        return enhanced_trades

    def add_roundtrip_ath_to_trades_ultra_fast(self, trades_data: List[Dict]) -> List[Dict]:
        """
        Ultra-fast batch processing with parallel OHLCV fetching
        This method fetches all OHLCV data in parallel first, then processes trades
        Expected to be 90-95% faster than sequential processing
        """
        if not trades_data:
            return []

        print(f"🚀 Starting ultra-fast ATH analysis for {len(trades_data)} trades...")
        start_time = time.time()

        # Step 1: Prepare all OHLCV requests for parallel fetching
        token_requests = []
        for trade in trades_data:
            start_timestamp = trade.get('start_holding_at', 0)
            end_timestamp = trade.get('end_holding_at') or datetime.now().timestamp()
            
            # Convert to milliseconds if needed
            start_ms = int(start_timestamp * 1000) if start_timestamp < 1e10 else int(start_timestamp)
            end_ms = int(end_timestamp * 1000) if end_timestamp < 1e10 else int(end_timestamp)
            
            token_requests.append({
                'token_address': trade.get('contract_address', ''),
                'from_time': start_ms,
                'to_time': end_ms
            })

        # Step 2: Fetch all OHLCV data in parallel (MASSIVE SPEEDUP HERE)
        print(f"⚡ Fetching OHLCV data for {len(token_requests)} tokens in parallel...")
        ohlcv_start = time.time()
        
        ohlcv_results = {}
        if hasattr(self.ohlcv_fetcher, 'fetch_multiple_parallel'):
            ohlcv_results = self.ohlcv_fetcher.fetch_multiple_parallel(token_requests, max_workers=20)
        else:
            # Fallback to sequential for compatibility
            for req in token_requests:
                token_address = req['token_address']
                candles = self.ohlcv_fetcher.fetch_candles_ultra_fast(token_address, req['from_time'], req['to_time'])
                ohlcv_results[token_address] = candles
        
        ohlcv_time = time.time() - ohlcv_start
        successful_fetches = sum(1 for v in ohlcv_results.values() if v is not None)
        print(f"📊 OHLCV fetch completed in {ohlcv_time:.2f}s ({successful_fetches}/{len(token_requests)} successful)")

        # Step 3: Process all trades with pre-fetched OHLCV data
        enhanced_trades = []
        for i, trade in enumerate(trades_data):
            contract_address = trade.get('contract_address', '')
            candles = ohlcv_results.get(contract_address)
            
            enhanced_trade = trade.copy()
            if candles:
                # Calculate ATH analysis with pre-fetched data
                ath_result = self._calculate_ath_from_candles(trade, candles)
                enhanced_trade.update(ath_result)
            else:
                # Fast fallback for missing data
                enhanced_trade.update({
                    'roundtrip_ath_market_cap': 0,
                    'roundtrip_missed_profit_percent': 0.0,
                    'actual_missed_profit_percent': 0.0,
                    'has_roundtrip_ath': False,
                    'ath_analysis_status': 'No OHLCV data'
                })
            
            enhanced_trades.append(enhanced_trade)

        total_time = time.time() - start_time
        print(f"🎯 Ultra-fast ATH analysis completed in {total_time:.2f}s (avg {total_time/len(trades_data):.3f}s per trade)")
        
        return enhanced_trades

    def _calculate_ath_from_candles(self, trade_data: Dict, candles: List) -> Dict:
        """
        Calculate ATH analysis from pre-fetched candle data
        This avoids redundant API calls and speeds up processing
        """
        result = {
            'roundtrip_ath_market_cap': 0,
            'roundtrip_missed_profit_percent': 0.0,
            'actual_missed_profit_percent': 0.0,
            'has_roundtrip_ath': False,
            'ath_analysis_status': 'Missing data'
        }

        start_timestamp = trade_data.get('start_holding_at')
        end_timestamp = trade_data.get('end_holding_at') or datetime.now().timestamp()

        if not candles or not start_timestamp:
            return result

        try:
            # Convert timestamps to seconds if they're in milliseconds
            if start_timestamp > 1e10:
                start_timestamp /= 1000
            if end_timestamp > 1e10:
                end_timestamp /= 1000

            # Find peak market cap in the holding period
            peak_market_cap, peak_timestamp = self.find_peak_market_cap(
                candles, start_timestamp, end_timestamp
            )

            if peak_market_cap > 0:
                result['roundtrip_ath_market_cap'] = peak_market_cap
                
                # Calculate missed gains
                entry_market_cap = trade_data.get('entry_market_cap', 0)
                exit_market_cap = trade_data.get('exit_or_current_market_cap', 0)
                
                if entry_market_cap > 0 and peak_market_cap > entry_market_cap:
                    # Calculate missed profit percentage
                    missed_profit_percent = ((peak_market_cap - entry_market_cap) / entry_market_cap) * 100
                    result['roundtrip_missed_profit_percent'] = round(missed_profit_percent, 2)
                    
                    # Calculate actual missed profit (max potential - realized ROI)
                    realized_roi = trade_data.get('position_pnl_roi_percent', 0)
                    if isinstance(realized_roi, (int, float)):
                        # For negative ROI, treat as 0 to avoid inflating missed profits
                        actual_missed = missed_profit_percent - max(0, realized_roi)
                        result['actual_missed_profit_percent'] = max(0, round(actual_missed, 2))
                    else:
                        result['actual_missed_profit_percent'] = 0.0
                    
                    # Check if this was actually a "roundtrip" (missed opportunity)
                    if exit_market_cap > 0 and peak_market_cap > exit_market_cap:
                        result['has_roundtrip_ath'] = True
                        result['ath_analysis_status'] = 'Roundtrip detected'
                    else:
                        result['ath_analysis_status'] = 'No roundtrip (sold at/near peak)'
                else:
                    result['ath_analysis_status'] = 'No significant peak'
            else:
                result['ath_analysis_status'] = 'No peak data found'
                
        except Exception as e:
            result['ath_analysis_status'] = f'Error: {str(e)}'
        
        return result

    def cleanup(self):
        """Clean up resources including optimized fetcher session"""
        try:
            if hasattr(self.ohlcv_fetcher, 'cleanup'):
                self.ohlcv_fetcher.cleanup()
                logger.info("Cleaned up optimized OHLCV fetcher resources")
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")

def format_market_cap_display(market_cap: float) -> str:
    """
    Format market cap for clean display (e.g., 100K, 50M, 1.5B)
    """
    if market_cap <= 0:
        return "0"
    elif market_cap >= 1e9:  # 1 billion or more
        value = market_cap / 1e9
        if value >= 10:
            return f"{value:.0f}B"
        else:
            return f"{value:.1f}B"
    elif market_cap >= 1e6:  # 1 million or more
        value = market_cap / 1e6
        if value >= 10:
            return f"{value:.0f}M"
        else:
            return f"{value:.1f}M"
    elif market_cap >= 1e3:  # 1 thousand or more
        value = market_cap / 1e3
        if value >= 10:
            return f"{value:.0f}K"
        else:
            return f"{value:.1f}K"
    else:
        return f"{market_cap:.0f}"