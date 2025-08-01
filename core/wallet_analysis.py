"""
WHAD Wallet Analysis - Core wallet analysis functionality
"""

import time
import math
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone as dt_timezone
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor
import asyncio

from curl_cffi.requests import Session, BrowserType, RequestsError

# Import from our core modules
try:
    from .constants import (
        COMMON_HEADERS_FETCHER, DEFAULT_MAX_RETRIES, DEFAULT_DELAY_BETWEEN_PAGES,
        generate_device_id_analyzer, RECENCY_WEIGHTS, DEFAULT_RECENCY_WEIGHT,
        MARKET_CYCLE_WEIGHTS
    )
    from .utils import parse_json, format_time_ago
    from .logging_config import log_info, log_debug, log_verbose, log_warn, log_error
except ImportError:
    # Fallback imports for standalone usage
    from constants import (
        COMMON_HEADERS_FETCHER, DEFAULT_MAX_RETRIES, DEFAULT_DELAY_BETWEEN_PAGES,
        generate_device_id_analyzer, RECENCY_WEIGHTS, DEFAULT_RECENCY_WEIGHT,
        MARKET_CYCLE_WEIGHTS
    )
    from utils import parse_json, format_time_ago
    from logging_config import log_info, log_debug, log_verbose, log_warn, log_error

# --- Enhanced Scoring System ---
@dataclass
class WalletScore:
    """Comprehensive wallet scoring result"""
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
    """Wallet classification types"""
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
    """Enhanced wallet scoring system with market cycle awareness"""
    
    def __init__(self, market_cycle: str = "hype"):
        self.market_cycle = market_cycle
        self.cycle_weight = MARKET_CYCLE_WEIGHTS.get(market_cycle, 1.0)

    def calculate_enhanced_wallet_score(self, analysis_dict: Dict, time_period: str, 
                                      market_data: Optional[Dict] = None) -> WalletScore:
        """Calculate comprehensive wallet score"""
        log_debug(f"Calculating enhanced wallet score for time period: {time_period}")
        
        try:
            # Extract metrics from analysis dict
            metrics = self._extract_metrics(analysis_dict)
            
            # Calculate individual scores
            alpha_score = self._calculate_alpha_score(metrics)
            authenticity_score = 80.0  # Simplified for now
            consistency_score = 50.0  # Simplified for now
            timing_score = 50.0  # Simplified for now
            risk_score = 50.0  # Simplified for now
            
            # Combine scores
            total_score = (alpha_score * 0.4 + authenticity_score * 0.15 + 
                          consistency_score * 0.15 + timing_score * 0.15 + 
                          risk_score * 0.15)
            
            return WalletScore(
                total_score=total_score,
                alpha_score=alpha_score,
                authenticity_score=authenticity_score,
                consistency_score=consistency_score,
                timing_score=timing_score,
                risk_score=risk_score,
                confidence_interval=(max(0, total_score-10), min(100, total_score+10)),
                classification="Alpha Farmer" if total_score > 70 else "Consistent Performer",
                explanation={"score": f"Total score: {total_score:.1f}"},
                warnings=[],
                signal_strength=total_score / 100.0
            )
            
        except Exception as e:
            log_error(f"Error calculating wallet score: {e}")
            return WalletScore(
                total_score=0.0, alpha_score=0.0, authenticity_score=50.0,
                consistency_score=0.0, timing_score=0.0, risk_score=0.0,
                confidence_interval=(0.0, 0.0), classification="Noise Trader",
                explanation={"error": "Failed to calculate score"},
                warnings=["Score calculation failed"], signal_strength=0.0
            )

    def _extract_metrics(self, analysis_dict: Dict) -> Dict:
        """Extract and normalize metrics from analysis dictionary"""
        def get_metric(key: str, default_value=0.0):
            value = analysis_dict.get(key, default_value)
            if value == "N/A" or value is None:
                return default_value
            try:
                if isinstance(value, str):
                    value = value.replace('%', '').replace('$', '').replace(',', '')
                    if value.lower() == "inf":
                        return float('inf')
                return float(value)
            except (ValueError, TypeError):
                return default_value

        return {
            'winrate': get_metric('winrate'),
            'overall_roi': get_metric('overall_roi'),
            'total_tokens_traded': get_metric('total_tokens_traded'),
            'total_investment': get_metric('total_investment'),
        }

    def _calculate_alpha_score(self, metrics: Dict) -> float:
        """Calculate alpha generation capability score"""
        base_score = 0.0
        
        # ROI component (40% weight)
        roi = metrics['overall_roi']
        if roi == float('inf'):
            roi_score = 100.0
        elif roi > 500:
            roi_score = min(100, 60 + (roi - 500) / 50)
        elif roi > 100:
            roi_score = 40 + (roi - 100) / 20
        elif roi > 0:
            roi_score = roi / 5
        else:
            roi_score = max(0, 20 + roi / 5)
        
        base_score += roi_score * 0.4
        
        # Win rate component (25% weight)
        winrate = metrics['winrate']
        if winrate > 70:
            winrate_score = 80 + (winrate - 70) * 2
        elif winrate > 50:
            winrate_score = 40 + (winrate - 50) * 2
        else:
            winrate_score = winrate * 0.8
        
        base_score += winrate_score * 0.25
        
        # Volume component (35% weight)
        total_trades = metrics['total_tokens_traded']
        if total_trades > 50:
            volume_score = min(100, 60 + (total_trades - 50) * 0.8)
        elif total_trades > 10:
            volume_score = 20 + (total_trades - 10) * 1.0
        else:
            volume_score = total_trades * 2
        
        base_score += volume_score * 0.35
        
        return min(100, max(0, base_score))

class WalletPaginator:
    """Handles paginated wallet data fetching with performance optimizations"""
    
    def __init__(self, wallet_address: str, time_period: str = "max", 
                 max_retries: int = DEFAULT_MAX_RETRIES, 
                 delay_between_pages: float = 0.3,  # Reduced from 0.8 to 0.3
                 verbose: bool = False, max_concurrent: int = 5):
        self.wallet_address = wallet_address
        self.time_period = time_period
        self.max_retries = max_retries
        self.delay_between_pages = delay_between_pages
        self.verbose = verbose
        self.max_concurrent = max_concurrent  # New parameter for concurrent requests
        self.session = None

    def fetch_all(self) -> List[Dict]:
        """Fetch all wallet data with pagination and performance optimizations"""
        log_info(f"Starting optimized wallet data fetch for {self.wallet_address[:8]}...")
        
        all_data = []
        page = 1
        
        try:
            # Use optimized session with extended timeouts
            with Session(impersonate=BrowserType.chrome120, headers=COMMON_HEADERS_FETCHER) as session:
                session.timeout = (30, 300)  # Increased to prevent timeouts
                self.session = session
                
                while True:
                    if self.verbose:
                        log_debug(f"Fetching page {page}")
                    
                    page_data = self._fetch_page(page)
                    
                    if not page_data:
                        if self.verbose:
                            log_debug(f"No data returned for page {page}, stopping")
                        break
                    
                    all_data.extend(page_data)
                    
                    # Check if we got a full page (usually 50 items)
                    if len(page_data) < 50:
                        if self.verbose:
                            log_debug(f"Partial page received ({len(page_data)} items), assuming end of data")
                        break
                    
                    page += 1
                    
                    # Reduced delay between requests for faster processing
                    if self.delay_between_pages > 0:
                        time.sleep(self.delay_between_pages)
                    
                    # Safety limit (reduced from 1000 to 200 for faster processing)
                    if page > 200:
                        log_warn("Reached maximum page limit (200) for performance")
                        break
            
            log_info(f"Fetched {len(all_data)} total records from {page-1} pages")
            return all_data
            
        except Exception as e:
            log_error(f"Error during wallet data fetch: {e}")
            return all_data

    def _fetch_page(self, page: int) -> List[Dict]:
        """Fetch a single page of data with optimized parameters"""
        for attempt in range(self.max_retries):
            try:
                # Optimized parameters for faster requests
                params = {
                    "device_id": generate_device_id_analyzer(),
                    "client_id": "gmgn_web_20250609-1990-8f35d1f",
                    "from_app": "gmgn",
                    "app_ver": "20250609-1990-8f35d1f",
                    "tz_name": "Asia/Calcutta",
                    "tz_offset": "19800",
                    "app_lang": "en-US",
                    "fp_did": "55fb7c5f83d0b776214ace2846972eaa",
                    "os": "web",
                    "time_range": self.time_period,
                    "page": str(page),
                    "limit": "50"
                }
                
                url = f"https://gmgn.ai/vas/api/v1/wallet_holdings/sol/{self.wallet_address}"
                
                # Increased timeout to prevent timeouts
                response = self.session.get(url, params=params, timeout=60)
                
                if response.status_code == 200:
                    data = parse_json(response.text)
                    holdings = data.get('data', {}).get('holdings', [])
                    return holdings
                else:
                    log_warn(f"HTTP {response.status_code} on page {page}, attempt {attempt + 1}")
                    if attempt < self.max_retries - 1:
                        time.sleep(min(2 ** attempt, 5))  # Exponential backoff with cap
                    
            except Exception as e:
                log_warn(f"Page {page} fetch failed (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(min(2 ** attempt, 5))
                    
        return []

    async def fetch_all_async(self) -> List[Dict]:
        """Async version for even better performance when called from async context"""
        return await asyncio.get_event_loop().run_in_executor(
            None, self.fetch_all
        ) 