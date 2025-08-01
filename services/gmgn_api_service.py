"""
GMGN API Service
Handles fetching wallet statistics from GMGN.ai API including SOL balance and bot tags
"""
import asyncio
import time
import random
from typing import Dict, List, Optional, Any
from urllib.parse import urlencode
import json
import logging

# Initialize a module-level logger early so we can use it even before optional
# imports (like legacy_whad) are available. This prevents NameError issues when
# the optional dependency `curl_cffi` is missing and we need to log the
# fallback behaviour.
logger = logging.getLogger(__name__)

try:
    # Prefer curl_cffi for better TLS fingerprinting, fallback to requests if unavailable
    from curl_cffi import requests  # type: ignore
    from curl_cffi.requests import BrowserType, Session  # type: ignore
    _CURL_CFFI_AVAILABLE = True
except ImportError:
    import requests  # type: ignore
    BrowserType = None  # type: ignore
    Session = None  # type: ignore
    _CURL_CFFI_AVAILABLE = False
    # Use the local logger here because legacy_whad.log_warn is not yet imported
    logger.warning("curl_cffi not available – falling back to python-requests for GMGN API calls")

from core.config import get_config
from core.error_handling import (
    WHADException, NetworkError, APIError, RateLimitError,
    retry_with_backoff, handle_api_errors
)
from legacy_whad import log_info, log_error, log_warn, generate_device_id_analyzer, parse_json
from services.rate_limiter_service import rate_limiter
from services.concurrency_manager import limit_concurrent, synchronized


class GMGNAPIError(WHADException):
    """GMGN API specific errors"""
    pass


class GMGNAPIService:
    """Service for interacting with GMGN.ai API"""
    
    def __init__(self, use_mock_data: bool = False):
        self.config = get_config()
        self.base_url = "https://gmgn.ai/api/v1"
        self.session = None
        self.use_mock_data = use_mock_data  # For testing/development
        
        # Supported periods by GMGN API (14d is NOT supported, causes 400 errors)
        self.supported_periods = ['1h', '6h', '12h', '1d', '3d', '7d', '30d']
        
        # Period fallback mapping for unsupported periods
        self.period_fallbacks = {
            '14d': '7d',  # 14d falls back to 7d
            '2d': '1d',   # 2d falls back to 1d  
            '5d': '3d',   # 5d falls back to 3d
            '24h': '1d',  # 24h falls back to 1d
        }
        
        # Enhanced headers with better Cloudflare bypass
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
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.5  # 500ms between requests
        
        # Track failures for adaptive retry/delay mechanism
        self.recent_failures = 0  # Track recent failures for adaptive delays
        self.failed_attempts = {}  # Track failures per wallet address
    
    def _get_session(self):
        """Get or create HTTP session (curl_cffi Session or requests.Session)"""
        if self.session is not None:
            return self.session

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
                log_info(f"Using proxy for GMGN API: {list(proxies.values())[0][:30]}...")
        except Exception as e:
            log_info(f"No proxy configuration available: {e}")

        if _CURL_CFFI_AVAILABLE and BrowserType and Session:
            self.session = Session(impersonate=BrowserType.chrome120, headers=self.headers, proxies=proxies)
            self.session.timeout = (6, 14)
        else:
            self.session = requests.Session()
            self.session.headers.update(self.headers)
            if proxies:
                self.session.proxies.update(proxies)
            self.session.timeout = (6, 14)

        return self.session
    
    def _rotate_headers(self):
        """Rotate headers to avoid detection"""
        self.current_header_index = (self.current_header_index + 1) % len(self.header_configs)
        self.headers = self.header_configs[self.current_header_index]
        if self.session:
            self.session.headers.update(self.headers)
        log_info(f"Rotated headers to set {self.current_header_index}")
    
    async def _rate_limit(self, wallet_address: str = 'default'):
        """Use proper rate limiting with token bucket and circuit breaker"""
        # Use the comprehensive rate limiter
        await rate_limiter.acquire('gmgn_api', wallet_address)
    
    def _validate_and_map_period(self, period: str) -> str:
        """Validate period and map to supported equivalent if needed"""
        if period in self.supported_periods:
            return period
        
        if period in self.period_fallbacks:
            fallback_period = self.period_fallbacks[period]
            log_warn(f"Period '{period}' not supported by GMGN API, using fallback '{fallback_period}'")
            return fallback_period
        
        # Default fallback
        log_warn(f"Unknown period '{period}', defaulting to '7d'")
        return '7d'
    
    @handle_api_errors
    @retry_with_backoff(max_retries=3, base_delay=1.0, retryable_errors=[NetworkError, APIError])
    @limit_concurrent(max_concurrent=5, resource_type='gmgn_api')
    async def fetch_wallet_stats(self, wallet_address: str, period: str = '7d') -> Dict[str, Any]:
        """
        Fetch wallet statistics from GMGN API
        
        Args:
            wallet_address: Solana wallet address
            period: Time period (7d, 30d, etc.)
            
        Returns:
            Dict containing wallet stats including sol_balance, tags, etc.
        """
        try:
            # Return mock data if configured
            if self.use_mock_data:
                log_info(f"Using mock GMGN data for {wallet_address[:8]}...")
                await asyncio.sleep(0.1)  # Simulate network delay
                return self._get_mock_stats(wallet_address, period)
            
            await self._rate_limit(wallet_address)
            
            # Use the same approach as working implementation - run in executor
            return await asyncio.get_event_loop().run_in_executor(
                None, self._fetch_wallet_stats_sync, wallet_address, period
            )
                
        except Exception as e:
            log_error(f"Error fetching GMGN stats for {wallet_address[:8]}...: {str(e)}")
            # Return empty stats instead of mock data to avoid confusing users
            return self._get_empty_stats(wallet_address, str(e))
    
    def _fetch_wallet_stats_sync(self, wallet_address: str, period: str = '7d') -> Dict[str, Any]:
        """Synchronous fetch using curl_cffi (same as working implementation)"""
        try:
            # Validate and map period to supported equivalent
            mapped_period = self._validate_and_map_period(period)
            
            # Build URL and parameters using same approach as working code
            url = f"{self.base_url}/wallet_stat/sol/{wallet_address}/{mapped_period}"
            
            # Generate dynamic parameters like the working implementation
            client_ver = f"2025.{random.randint(100, 999)}.{random.randint(100000, 999999)}"
            params = {
                "device_id": generate_device_id_analyzer(),
                "client_id": f"gmgn_web_{client_ver}",
                "from_app": "gmgn",
                "app_ver": client_ver,
                "tz_name": random.choice(["America/New_York", "Europe/London", "Asia/Singapore"]),
                "tz_offset": str(random.choice(["0", "-14400", "28800"])),
                "app_lang": random.choice(["en", "en-US"]),
            }
            
            session = self._get_session()
            log_info(f"Fetching GMGN stats for {wallet_address[:8]}... (period: {period} -> {mapped_period})")
            
            # Randomly rotate headers like the working implementation
            if random.random() < 0.3:
                self._rotate_headers()
            
            # Attempt request with standard SSL verification first. If that fails due to
            # certificate / TLS handshake issues that sometimes occur on minimal Linux
            # containers (missing CA bundle), retry once with verification disabled.  The
            # second attempt is *only* a fallback – it will be logged and the code will
            # continue to parse the response if successful.

            try:
                if _CURL_CFFI_AVAILABLE:
                    response = session.get(url, params=params, timeout=(10, 20))
                else:
                    response = session.get(url, params=params, timeout=20)
            except Exception as first_err:
                # Check for connection reset errors which are common
                if "connection" in str(first_err).lower() or "reset" in str(first_err).lower():
                    log_warn(f"Connection issue for {wallet_address[:8]}... - retrying with new session")
                    # Create new session and retry
                    self.session = None  # Force new session
                    session = self._get_session()
                    try:
                        if _CURL_CFFI_AVAILABLE:
                            response = session.get(url, params=params, timeout=(10, 20))
                        else:
                            response = session.get(url, params=params, timeout=20)
                    except Exception as retry_err:
                        log_warn(f"Retry failed, trying without SSL verify: {retry_err}")
                        try:
                            if _CURL_CFFI_AVAILABLE:
                                response = session.get(url, params=params, timeout=(10, 20), verify=False)  # type: ignore
                            else:
                                response = session.get(url, params=params, timeout=20, verify=False)  # type: ignore
                        except Exception as final_err:
                            log_error(f"All GMGN attempts failed for {wallet_address[:8]}...: {final_err}")
                            return self._get_empty_stats(wallet_address, str(final_err))
                else:
                    # For other errors, try without SSL verify
                    log_warn(f"GMGN request error for {wallet_address[:8]}... – retrying without SSL verify: {first_err}")
                    try:
                        if _CURL_CFFI_AVAILABLE:
                            response = session.get(url, params=params, timeout=(10, 20), verify=False)  # type: ignore
                        else:
                            response = session.get(url, params=params, timeout=20, verify=False)  # type: ignore
                    except Exception as second_err:
                        log_error(f"GMGN second attempt failed for {wallet_address[:8]}...: {second_err}")
                        return self._get_empty_stats(wallet_address, str(second_err))
            
            if response.status_code == 429:
                # Record rate limit hit
                rate_limiter.record_failure('gmgn_api', wallet_address, is_rate_limit=True)
                
                # Check for Retry-After header
                retry_after = response.headers.get('Retry-After', '5')
                try:
                    wait_time = float(retry_after)
                except:
                    wait_time = 5.0
                log_warn(f"Rate limited by GMGN API, Retry-After: {wait_time}s")
                raise RateLimitError(f"GMGN API rate limit exceeded, retry after {wait_time}s")
            elif response.status_code == 404:
                log_warn(f"Wallet not found in GMGN: {wallet_address[:8]}...")
                return self._get_empty_stats(wallet_address)
            elif response.status_code == 400:
                log_warn(f"GMGN API bad request for {wallet_address[:8]}... (period: {period})")
                return self._get_empty_stats(wallet_address, f"Bad request for period {period}")
            elif response.status_code == 403:
                log_warn(f"GMGN API access forbidden for {wallet_address[:8]}... (blocked by Cloudflare)")
                return self._get_empty_stats(wallet_address, "Access forbidden (blocked)")
            elif response.status_code != 200:
                raise APIError(f"GMGN API returned status {response.status_code}")
            
            # Success - reset failure counters and record success
            self.recent_failures = max(0, self.recent_failures - 1)
            self.failed_attempts[wallet_address] = 0
            rate_limiter.record_success('gmgn_api', wallet_address)
            
            data = parse_json(response.content)
            
            if data.get('code') != 0:
                error_msg = data.get('message', 'Unknown GMGN API error')
                log_warn(f"GMGN API error for {wallet_address[:8]}...: {error_msg}")
                return self._get_empty_stats(wallet_address)
            
            # Extract relevant data
            wallet_data = data.get('data', {})
            
            result = {
                'success': True,
                'wallet_address': wallet_address,
                'sol_balance': float(wallet_data.get('sol_balance', 0)),
                'eth_balance': float(wallet_data.get('eth_balance', 0)),
                'bnb_balance': float(wallet_data.get('bnb_balance', 0)),
                'trx_balance': float(wallet_data.get('trx_balance', 0)),
                'total_value': float(wallet_data.get('total_value', 0)),
                'tags': wallet_data.get('tags', []),
                'tag_rank': wallet_data.get('tag_rank', {}),
                'twitter_name': wallet_data.get('twitter_name', ''),
                'twitter_username': wallet_data.get('twitter_username', ''),
                'twitter_bind': wallet_data.get('twitter_bind', False),
                'twitter_fans_num': wallet_data.get('twitter_fans_num', 0),
                'avatar': wallet_data.get('avatar', ''),
                'name': wallet_data.get('name', ''),
                'ens': wallet_data.get('ens', ''),
                'is_contract': wallet_data.get('is_contract', False),
                'last_active_timestamp': wallet_data.get('last_active_timestamp', 0),
                'winrate': float(wallet_data.get('winrate', 0)),
                'pnl': float(wallet_data.get('pnl', 0)),
                'pnl_7d': float(wallet_data.get('pnl_7d', 0)),
                'pnl_30d': float(wallet_data.get('pnl_30d', 0)),
                'realized_profit': float(wallet_data.get('realized_profit', 0)),
                'unrealized_profit': float(wallet_data.get('unrealized_profit', 0)),
                'total_profit': float(wallet_data.get('total_profit', 0)),
                'buy': wallet_data.get('buy', 0),
                'sell': wallet_data.get('sell', 0),
                'period': period,
                'fetched_at': int(time.time())
            }
            
            # Add more detailed logging for SOL balance and tags
            log_info(f"✓ GMGN stats fetched for {wallet_address[:8]}... - SOL: {result['sol_balance']:.4f}, Tags: {result['tags']}")
            if result['sol_balance'] == 0 and not result['tags']:
                log_warn(f"Note: GMGN returned 0 SOL balance and no tags for {wallet_address[:8]}... (this may be correct)")
            return result
            
        except Exception as e:
            log_error(f"Error in sync GMGN fetch for {wallet_address[:8]}...: {str(e)}")
            return self._get_empty_stats(wallet_address, str(e))
    
    def _get_empty_stats(self, wallet_address: str, error: str = None) -> Dict[str, Any]:
        """Return empty stats structure when API fails"""
        return {
            'success': False,
            'wallet_address': wallet_address,
            'sol_balance': 0.0,
            'eth_balance': 0.0,
            'bnb_balance': 0.0,
            'trx_balance': 0.0,
            'total_value': 0.0,
            'tags': [],
            'tag_rank': {},
            'twitter_name': '',
            'twitter_username': '',
            'twitter_bind': False,
            'twitter_fans_num': 0,
            'avatar': '',
            'name': '',
            'ens': '',
            'is_contract': False,
            'last_active_timestamp': 0,
            'winrate': 0.0,
            'pnl': 0.0,
            'pnl_7d': 0.0,
            'pnl_30d': 0.0,
            'realized_profit': 0.0,
            'unrealized_profit': 0.0,
            'total_profit': 0.0,
            'buy': 0,
            'sell': 0,
            'period': '7d',
            'fetched_at': int(time.time()),
            'error': error
        }
    
    def _get_mock_stats(self, wallet_address: str, period: str = '7d') -> Dict[str, Any]:
        """Return mock stats for testing purposes"""
        import random
        
        # Generate some realistic mock data
        mock_tags = [
            ['gmgn', 'axiom'],
            ['smart_money', 'whale'],
            ['degen', 'memecoin'],
            ['bot', 'trading'],
            [],  # Some wallets have no tags
        ]
        
        selected_tags = random.choice(mock_tags)
        
        return {
            'success': True,
            'wallet_address': wallet_address,
            'sol_balance': round(random.uniform(0.1, 50.0), 4),
            'eth_balance': round(random.uniform(0.0, 10.0), 4),
            'bnb_balance': round(random.uniform(0.0, 5.0), 4),
            'trx_balance': round(random.uniform(0.0, 1000.0), 4),
            'total_value': round(random.uniform(100.0, 10000.0), 2),
            'tags': selected_tags,
            'tag_rank': {tag: random.randint(0, 100) for tag in selected_tags},
            'twitter_name': 'Mock Trader',
            'twitter_username': f'mock_trader_{wallet_address[-4:]}',
            'twitter_bind': random.choice([True, False]),
            'twitter_fans_num': random.randint(10, 5000),
            'avatar': 'https://example.com/avatar.jpg',
            'name': f'Wallet {wallet_address[:8]}',
            'ens': '',
            'is_contract': False,
            'last_active_timestamp': int(time.time()) - random.randint(0, 86400),
            'winrate': round(random.uniform(0.3, 0.8), 3),
            'pnl': round(random.uniform(-0.2, 0.5), 3),
            'pnl_7d': round(random.uniform(-0.1, 0.3), 3),
            'pnl_30d': round(random.uniform(-0.3, 0.6), 3),
            'realized_profit': round(random.uniform(-500.0, 2000.0), 2),
            'unrealized_profit': round(random.uniform(-100.0, 500.0), 2),
            'total_profit': round(random.uniform(-400.0, 2500.0), 2),
            'buy': random.randint(10, 200),
            'sell': random.randint(5, 150),
            'period': period,
            'fetched_at': int(time.time()),
            'is_mock': True  # Flag to indicate this is mock data
        }
    
    async def fetch_multiple_wallet_stats(self, wallet_addresses: List[str], period: str = '7d') -> Dict[str, Dict[str, Any]]:
        """
        Fetch stats for multiple wallets with controlled concurrency
        
        Args:
            wallet_addresses: List of wallet addresses
            period: Time period
            
        Returns:
            Dict mapping wallet_address -> stats
        """
        if not wallet_addresses:
            return {}
        
        log_info(f"Fetching GMGN stats for {len(wallet_addresses)} wallets")
        
        # Use semaphore to limit concurrent requests
        semaphore = asyncio.Semaphore(5)  # Max 5 concurrent requests
        
        async def fetch_with_semaphore(address: str) -> tuple[str, Dict[str, Any]]:
            async with semaphore:
                stats = await self.fetch_wallet_stats(address, period)
                return address, stats
        
        # Execute all requests
        tasks = [fetch_with_semaphore(addr) for addr in wallet_addresses]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        stats_dict = {}
        for result in results:
            if isinstance(result, Exception):
                log_error(f"Exception in batch GMGN fetch: {result}")
                continue
            
            address, stats = result
            stats_dict[address] = stats
        
        log_info(f"✓ GMGN batch fetch completed: {len(stats_dict)} successful")
        return stats_dict
    
    async def fetch_token_trades(self, token_address: str, wallet_address: str, limit: int = 50) -> Dict[str, Any]:
        """
        Fetch trade history for a specific token and wallet from GMGN API
        
        Args:
            token_address: Solana token contract address
            wallet_address: Wallet address to get trades for
            limit: Number of trades to fetch (default 50)
            
        Returns:
            Dict containing trade history data
        """
        # Apply dynamic retry configuration
        max_retries = self.config.api.gmgn_max_retries
        base_delay = self.config.api.gmgn_retry_delay
        
        @handle_api_errors
        @retry_with_backoff(max_retries=max_retries, base_delay=base_delay, max_delay=30.0, retryable_errors=[NetworkError, APIError])
        async def _fetch_with_retry():
            try:
                # Return empty data if mock mode
                if self.use_mock_data:
                    log_info(f"Using mock token trades data for {token_address[:8]}...")
                    await asyncio.sleep(0.1)
                    return self._get_mock_token_trades(token_address, wallet_address)
                
                await self._rate_limit(wallet_address)
                
                # Run synchronous fetch in executor
                return await asyncio.get_event_loop().run_in_executor(
                    None, self._fetch_token_trades_sync, token_address, wallet_address, limit
                )
                    
            except Exception as e:
                log_error(f"Error fetching token trades for {token_address[:8]}...: {str(e)}")
                return self._get_empty_token_trades(token_address, wallet_address, str(e))
        
        return await _fetch_with_retry()
    
    def _fetch_token_trades_sync(self, token_address: str, wallet_address: str, limit: int = 50) -> Dict[str, Any]:
        """Synchronous fetch of token trades using curl_cffi"""
        try:
            # Build URL - note the VAS API endpoint
            url = f"https://gmgn.ai/vas/api/v1/token_trades/sol/{token_address}"
            
            # Generate dynamic parameters similar to wallet stats
            client_ver = f"2025.{random.randint(100, 999)}.{random.randint(100000, 999999)}"
            params = {
                "device_id": generate_device_id_analyzer(),
                "client_id": f"gmgn_web_{client_ver}",
                "from_app": "gmgn",
                "app_ver": client_ver,
                "tz_name": random.choice(["America/New_York", "Europe/London", "Asia/Singapore"]),
                "tz_offset": str(random.choice(["0", "-14400", "28800"])),
                "app_lang": random.choice(["en", "en-US"]),
                "fp_did": f"{random.randint(10000000000000000, 99999999999999999):x}",
                "os": "web",
                "limit": str(limit),
                "maker": wallet_address
            }
            
            session = self._get_session()
            log_info(f"Fetching token trades for {token_address[:8]}... and wallet {wallet_address[:8]}...")
            
            # Randomly rotate headers
            if random.random() < 0.3:
                self._rotate_headers()
            
            # Make request with retry logic
            try:
                if _CURL_CFFI_AVAILABLE:
                    response = session.get(url, params=params, timeout=(10, 20))
                else:
                    response = session.get(url, params=params, timeout=20)
            except Exception as first_err:
                # Handle connection issues similar to wallet stats
                if "connection" in str(first_err).lower() or "reset" in str(first_err).lower():
                    log_warn(f"Connection issue for token trades - retrying with new session")
                    self.session = None
                    session = self._get_session()
                    try:
                        if _CURL_CFFI_AVAILABLE:
                            response = session.get(url, params=params, timeout=(10, 20))
                        else:
                            response = session.get(url, params=params, timeout=20)
                    except Exception as retry_err:
                        log_warn(f"Retry failed, trying without SSL verify: {retry_err}")
                        try:
                            if _CURL_CFFI_AVAILABLE:
                                response = session.get(url, params=params, timeout=(10, 20), verify=False)
                            else:
                                response = session.get(url, params=params, timeout=20, verify=False)
                        except Exception as final_err:
                            log_error(f"All token trades attempts failed: {final_err}")
                            return self._get_empty_token_trades(token_address, wallet_address, str(final_err))
                else:
                    # For other errors, try without SSL verify
                    log_warn(f"Token trades request error – retrying without SSL verify: {first_err}")
                    try:
                        if _CURL_CFFI_AVAILABLE:
                            response = session.get(url, params=params, timeout=(10, 20), verify=False)
                        else:
                            response = session.get(url, params=params, timeout=20, verify=False)
                    except Exception as second_err:
                        log_error(f"Token trades second attempt failed: {second_err}")
                        return self._get_empty_token_trades(token_address, wallet_address, str(second_err))
            
            # Handle response codes
            if response.status_code == 429:
                self.recent_failures += 1
                retry_after = response.headers.get('Retry-After', '5')
                try:
                    wait_time = float(retry_after)
                except:
                    wait_time = 5.0
                log_warn(f"Rate limited on token trades, waiting {wait_time}s")
                time.sleep(wait_time)
                raise RateLimitError("GMGN API rate limit exceeded")
            elif response.status_code == 404:
                log_warn(f"Token trades not found: {token_address[:8]}...")
                return self._get_empty_token_trades(token_address, wallet_address)
            elif response.status_code == 400:
                log_warn(f"GMGN API bad request for token trades")
                return self._get_empty_token_trades(token_address, wallet_address, "Bad request")
            elif response.status_code == 403:
                self.recent_failures += 1
                log_warn(f"GMGN API access forbidden for token trades (blocked by Cloudflare) - will retry")
                # Reset session to get new headers/cookies
                self.session = None
                self._rotate_headers()
                # Raise APIError to trigger retry
                raise APIError(f"GMGN API blocked by Cloudflare (403)")
            elif response.status_code != 200:
                raise APIError(f"GMGN API returned status {response.status_code}")
            
            # Success - parse response
            self.recent_failures = max(0, self.recent_failures - 1)
            
            data = parse_json(response.content)
            
            if data.get('code') != 0:
                error_msg = data.get('message', 'Unknown GMGN API error')
                log_warn(f"GMGN API error for token trades: {error_msg}")
                return self._get_empty_token_trades(token_address, wallet_address)
            
            # Extract trade history
            trades_data = data.get('data', {})
            history = trades_data.get('history', [])
            
            # Process and return the trades
            result = {
                'success': True,
                'token_address': token_address,
                'wallet_address': wallet_address,
                'trades': history,
                'next': trades_data.get('next', ''),
                'fetched_at': int(time.time())
            }
            
            log_info(f"✓ Token trades fetched: {len(history)} trades for {token_address[:8]}...")
            return result
            
        except Exception as e:
            log_error(f"Error in sync token trades fetch: {str(e)}")
            return self._get_empty_token_trades(token_address, wallet_address, str(e))
    
    def _get_empty_token_trades(self, token_address: str, wallet_address: str, error: str = None) -> Dict[str, Any]:
        """Return empty trades structure when API fails"""
        return {
            'success': False,
            'token_address': token_address,
            'wallet_address': wallet_address,
            'trades': [],
            'next': '',
            'fetched_at': int(time.time()),
            'error': error
        }
    
    def _get_mock_token_trades(self, token_address: str, wallet_address: str) -> Dict[str, Any]:
        """Return mock token trades for testing"""
        import random
        from datetime import datetime, timedelta
        
        # Generate some realistic mock trades
        num_trades = random.randint(2, 10)
        trades = []
        
        base_timestamp = int(time.time()) - (86400 * 30)  # Start 30 days ago
        current_balance = random.uniform(10000, 1000000)
        
        for i in range(num_trades):
            is_buy = i < num_trades // 2 or random.random() > 0.3
            timestamp = base_timestamp + (i * 86400)
            
            trade = {
                "maker": wallet_address,
                "base_amount": str(random.uniform(1000, 100000)),
                "quote_amount": str(random.uniform(0.1, 10)),
                "amount_usd": str(random.uniform(10, 5000)),
                "timestamp": timestamp,
                "event": "buy" if is_buy else "sell",
                "tx_hash": f"mock_tx_{i}",
                "price_usd": str(random.uniform(0.00001, 0.1)),
                "id": f"mock_id_{i}",
                "is_open_or_close": 1 if i == 0 or i == num_trades - 1 else 0,
                "token_address": token_address,
                "maker_tags": ["mock_tag"],
                "balance": str(current_balance if is_buy else 0),
                "history_bought_amount": str(random.uniform(10000, 1000000)),
                "history_sold_income": str(random.uniform(100, 10000)),
                "realized_profit": str(random.uniform(-100, 1000)),
                "unrealized_profit": str(random.uniform(-50, 500))
            }
            trades.append(trade)
            
            if not is_buy:
                current_balance = 0
        
        return {
            'success': True,
            'token_address': token_address,
            'wallet_address': wallet_address,
            'trades': trades,
            'next': '',
            'fetched_at': int(time.time()),
            'is_mock': True
        }
    
    async def fetch_token_info(self, token_address: str) -> Dict[str, Any]:
        """
        Fetch token metadata including total supply from GMGN API
        
        Args:
            token_address: Solana token contract address
            
        Returns:
            Dict containing token info including total_supply
        """
        # Apply dynamic retry configuration
        max_retries = self.config.api.gmgn_max_retries
        base_delay = self.config.api.gmgn_retry_delay
        
        @handle_api_errors
        @retry_with_backoff(max_retries=max_retries, base_delay=base_delay, max_delay=30.0, retryable_errors=[NetworkError, APIError])
        async def _fetch_with_retry():
            try:
                # Return mock data if configured
                if self.use_mock_data:
                    log_info(f"Using mock token info data for {token_address[:8]}...")
                    await asyncio.sleep(0.1)
                    return self._get_mock_token_info(token_address)
                
                # Use token_address as the identifier for rate limiting
                await self._rate_limit(token_address)
                
                # Run synchronous fetch in executor
                return await asyncio.get_event_loop().run_in_executor(
                    None, self._fetch_token_info_sync, token_address
                )
                    
            except Exception as e:
                log_error(f"Error fetching token info for {token_address[:8]}...: {str(e)}")
                return self._get_empty_token_info(token_address, str(e))
        
        return await _fetch_with_retry()
    
    def _fetch_token_info_sync(self, token_address: str) -> Dict[str, Any]:
        """Synchronous fetch of token info using curl_cffi"""
        try:
            # Build URL for token info endpoint
            url = f"https://gmgn.ai/defi/quotation/v1/tokens/sol/{token_address}"
            
            # Generate dynamic parameters
            client_ver = f"2025.{random.randint(100, 999)}.{random.randint(100000, 999999)}"
            params = {
                "device_id": generate_device_id_analyzer(),
                "client_id": f"gmgn_web_{client_ver}",
                "from_app": "gmgn",
                "app_ver": client_ver,
                "tz_name": random.choice(["America/New_York", "Europe/London", "Asia/Singapore"]),
                "tz_offset": str(random.choice(["0", "-14400", "28800"])),
                "app_lang": random.choice(["en", "en-US"]),
                "fp_did": f"{random.randint(10000000000000000, 99999999999999999):x}",
                "os": "web"
            }
            
            session = self._get_session()
            log_info(f"Fetching token info for {token_address[:8]}...")
            
            # Randomly rotate headers
            if random.random() < 0.3:
                self._rotate_headers()
            
            # Make request with retry logic
            try:
                if _CURL_CFFI_AVAILABLE:
                    response = session.get(url, params=params, timeout=(10, 20))
                else:
                    response = session.get(url, params=params, timeout=20)
            except Exception as first_err:
                # Handle connection issues
                if "connection" in str(first_err).lower() or "reset" in str(first_err).lower():
                    log_warn(f"Connection issue for token info - retrying with new session")
                    self.session = None
                    session = self._get_session()
                    try:
                        if _CURL_CFFI_AVAILABLE:
                            response = session.get(url, params=params, timeout=(10, 20))
                        else:
                            response = session.get(url, params=params, timeout=20)
                    except Exception as retry_err:
                        log_warn(f"Retry failed, trying without SSL verify: {retry_err}")
                        try:
                            if _CURL_CFFI_AVAILABLE:
                                response = session.get(url, params=params, timeout=(10, 20), verify=False)
                            else:
                                response = session.get(url, params=params, timeout=20, verify=False)
                        except Exception as final_err:
                            log_error(f"All token info attempts failed: {final_err}")
                            return self._get_empty_token_info(token_address, str(final_err))
                else:
                    # For other errors, try without SSL verify
                    log_warn(f"Token info request error – retrying without SSL verify: {first_err}")
                    try:
                        if _CURL_CFFI_AVAILABLE:
                            response = session.get(url, params=params, timeout=(10, 20), verify=False)
                        else:
                            response = session.get(url, params=params, timeout=20, verify=False)
                    except Exception as second_err:
                        log_error(f"Token info second attempt failed: {second_err}")
                        return self._get_empty_token_info(token_address, str(second_err))
            
            # Handle response codes
            if response.status_code == 429:
                self.recent_failures += 1
                retry_after = response.headers.get('Retry-After', '5')
                try:
                    wait_time = float(retry_after)
                except:
                    wait_time = 5.0
                log_warn(f"Rate limited on token info, waiting {wait_time}s")
                time.sleep(wait_time)
                raise RateLimitError("GMGN API rate limit exceeded")
            elif response.status_code == 404:
                log_warn(f"Token not found: {token_address[:8]}...")
                return self._get_empty_token_info(token_address)
            elif response.status_code == 400:
                log_warn(f"GMGN API bad request for token info")
                return self._get_empty_token_info(token_address, "Bad request")
            elif response.status_code == 403:
                self.recent_failures += 1
                log_warn(f"GMGN API access forbidden for token info (blocked by Cloudflare) - will retry")
                # Reset session to get new headers/cookies
                self.session = None
                self._rotate_headers()
                # Raise APIError to trigger retry
                raise APIError(f"GMGN API blocked by Cloudflare (403)")
            elif response.status_code != 200:
                raise APIError(f"GMGN API returned status {response.status_code}")
            
            # Success - parse response
            self.recent_failures = max(0, self.recent_failures - 1)
            
            data = parse_json(response.content)
            
            # Extract token info - the response is the token object directly
            result = {
                'success': True,
                'token_address': token_address,
                'symbol': data.get('symbol', ''),
                'name': data.get('name', ''),
                'decimals': data.get('decimals', 6),
                'total_supply': data.get('total_supply', 0),
                'max_supply': data.get('max_supply', 0),
                'price': data.get('price', 0),
                'holder_count': data.get('holder_count', 0),
                'fetched_at': int(time.time())
            }
            
            log_info(f"✓ Token info fetched: {result['symbol']} - Supply: {result['total_supply']}")
            return result
            
        except Exception as e:
            log_error(f"Error in sync token info fetch: {str(e)}")
            return self._get_empty_token_info(token_address, str(e))
    
    def _get_empty_token_info(self, token_address: str, error: str = None) -> Dict[str, Any]:
        """Return empty token info structure when API fails"""
        return {
            'success': False,
            'token_address': token_address,
            'symbol': '',
            'name': '',
            'decimals': 6,
            'total_supply': 0,
            'max_supply': 0,
            'price': 0,
            'holder_count': 0,
            'fetched_at': int(time.time()),
            'error': error
        }
    
    def _get_mock_token_info(self, token_address: str) -> Dict[str, Any]:
        """Return mock token info for testing"""
        import random
        
        return {
            'success': True,
            'token_address': token_address,
            'symbol': f'MOCK{token_address[:4]}',
            'name': f'Mock Token {token_address[:8]}',
            'decimals': 6,
            'total_supply': random.randint(1000000, 1000000000),
            'max_supply': random.randint(1000000, 1000000000),
            'price': random.uniform(0.00001, 1.0),
            'holder_count': random.randint(10, 10000),
            'fetched_at': int(time.time()),
            'is_mock': True
        }
    
    def _reset_session(self):
        """Reset the current session"""
        if self.session:
            try:
                self.session.close()
            except:
                pass
            self.session = None
        
        # Force header rotation
        self._rotate_headers()
        
        log_info("Session reset due to failures")
    
    def _get_adaptive_delay(self, is_failure=False):
        """Implement adaptive delays based on success/failure"""
        if is_failure:
            # Exponential backoff on failures
            delay = min(5.0, 0.5 * (2 ** self.recent_failures))
        else:
            delay = self.min_request_interval
        
        # Add jitter to avoid thundering herd
        delay += random.uniform(0, 0.2)
        
        return delay
    
    async def close(self):
        """Close the curl_cffi session"""
        if self.session:
            try:
                self.session.close()
            except:
                pass
    
    def __del__(self):
        """Cleanup session on destruction"""
        if hasattr(self, 'session') and self.session:
            try:
                # curl_cffi sessions use synchronous close
                self.session.close()
            except:
                pass


# Global service instance
_gmgn_service = None

def get_gmgn_service(use_mock_data: bool = False) -> GMGNAPIService:
    """Get global GMGN service instance"""
    global _gmgn_service
    if _gmgn_service is None:
        # Use real API by default now that bypass is implemented
        _gmgn_service = GMGNAPIService(use_mock_data=use_mock_data)
    return _gmgn_service


async def fetch_wallet_gmgn_data(wallet_address: str, period: str = '7d') -> Dict[str, Any]:
    """Fetch GMGN data for a single wallet with fast retry mechanism"""
    service = get_gmgn_service()
    
    # Fast retry mechanism - 3 attempts with short delays
    max_retries = 3
    retry_delay = 0.5  # Start with 500ms
    last_error = None
    
    for attempt in range(max_retries):
        try:
            result = await service.fetch_wallet_stats(wallet_address, period)
            
            # If successful and has data, return it
            if result.get('success', False) or result.get('sol_balance', 0) > 0 or result.get('tags', []):
                if attempt > 0:
                    log_info(f"GMGN fetch succeeded on attempt {attempt + 1} for {wallet_address[:8]}...")
                return result
            
            # If empty result but no error on last attempt, return it (wallet might genuinely have 0 SOL)
            if attempt == max_retries - 1:
                return result
                
        except Exception as e:
            last_error = e
            log_warn(f"GMGN fetch attempt {attempt + 1}/{max_retries} failed for {wallet_address[:8]}...: {e}")
            
            # Don't retry on last attempt
            if attempt < max_retries - 1:
                await asyncio.sleep(retry_delay)
                retry_delay *= 1.5  # Exponential backoff: 0.5s, 0.75s
    
    # All attempts failed
    log_error(f"All GMGN fetch attempts failed for {wallet_address[:8]}...")
    return {
        'success': False,
        'wallet_address': wallet_address,
        'sol_balance': 0.0,
        'tags': [],
        'error': str(last_error) if last_error else 'All attempts failed'
    }


async def fetch_multiple_wallets_gmgn_data(wallet_addresses: List[str], period: str = '7d') -> Dict[str, Dict[str, Any]]:
    """Convenience function to fetch GMGN data for multiple wallets"""
    service = get_gmgn_service()
    return await service.fetch_multiple_wallet_stats(wallet_addresses, period) 