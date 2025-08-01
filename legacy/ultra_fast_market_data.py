import random
import hashlib
import time
import concurrent.futures
from typing import Optional, Dict, List
from collections import OrderedDict
from curl_cffi.requests import Session, BrowserType
from datetime import datetime
import json
from threading import Lock

class UltraFastOHLCVFetcher:
    def __init__(self):
        self.base_url = "https://gmgn.ai/api/v1/token_mcap_candles/sol"
        self.session_pool = []
        self.pool_size = 12  # Large session pool for parallel requests
        self.request_count = 0
        self.last_request_time = 0
        self.lock = Lock()
        
        # Aggressive caching (30-minute TTL) for maximum performance
        self.cache = OrderedDict()
        self.max_cache_size = 1000  # 10x larger cache
        self.cache_ttl = 1800  # 30 minutes
        
        # Ultra-optimized headers
        self.headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://gmgn.ai/",
            "Origin": "https://gmgn.ai",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors", 
            "Sec-Fetch-Site": "same-origin",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "X-Requested-With": "XMLHttpRequest"
        }
        
        # Large device pool for maximum rotation
        self.device_configs = [
            {
                "device_id": self._generate_device_id(),
                "client_id": f"gmgn_web_2025{i:04d}-{random.randint(1000, 9999)}-{random.choice(['a', 'b', 'c', 'd'])}",
                "fp_did": self._generate_fp_id()
            }
            for i in range(8)  # 8 different device configs
        ]
        self.current_device_index = 0

    def _generate_device_id(self):
        """Generate random device ID to avoid tracking"""
        return f"{random.randint(1000000, 9999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"

    def _generate_fp_id(self):
        """Generate random fingerprint ID"""
        return hashlib.md5(f"{random.random()}{time.time()}".encode()).hexdigest()

    def _get_cache_key(self, token_address: str, from_time: int, to_time: int) -> str:
        """Generate cache key for request"""
        key_data = f"{token_address}_{from_time}_{to_time}"
        return hashlib.md5(key_data.encode()).hexdigest()

    def _get_cached_data(self, cache_key: str) -> Optional[List]:
        """Get cached data if not expired"""
        with self.lock:
            if cache_key in self.cache:
                data, timestamp = self.cache[cache_key]
                if time.time() - timestamp < self.cache_ttl:
                    self.cache.move_to_end(cache_key)
                    return data
                else:
                    del self.cache[cache_key]
        return None

    def _cache_data(self, cache_key: str, data: List):
        """Cache response data"""
        with self.lock:
            if len(self.cache) >= self.max_cache_size:
                self.cache.popitem(last=False)
            self.cache[cache_key] = (data, time.time())

    def _get_session(self):
        """Get or create session from pool"""
        if not self.session_pool:
            for _ in range(self.pool_size):
                session = Session(
                    impersonate=BrowserType.chrome120, 
                    headers=self.headers,
                    timeout=(2, 6)  # Ultra-fast timeout: 2s connect, 6s read
                )
                self.session_pool.append(session)
        
        with self.lock:
            self.current_device_index = (self.current_device_index + 1) % len(self.device_configs)
            return self.session_pool[self.current_device_index % self.pool_size]

    def _ultra_fast_rate_limit(self):
        """Minimal rate limiting - only 0.05s delay"""
        current_time = time.time()
        if current_time - self.last_request_time < 0.05:
            time.sleep(0.05)
        self.last_request_time = time.time()
        self.request_count += 1

    def fetch_candles_ultra_fast(self, token_address: str, from_time: int, to_time: int) -> Optional[List]:
        """Ultra-fast single request with minimal retries"""
        
        # Check cache first
        cache_key = self._get_cache_key(token_address, from_time, to_time)
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            return cached_data

        # Single attempt with fast fallback
        try:
            self._ultra_fast_rate_limit()
            
            session = self._get_session()
            current_device = self.device_configs[self.current_device_index]
            
            params = {
                "from_app": "gmgn",
                "app_ver": "20250609-1990-8f35d1f",
                "tz_name": random.choice(["America/New_York", "Europe/London", "Asia/Singapore"]),
                "tz_offset": str(random.choice(["0", "-14400", "28800"])),
                "app_lang": "en-US",
                "os": "web",
                "resolution": "1m",
                "limit": "999",  # Maximum batch size for speed
                "from": str(from_time),
                "to": str(to_time)
            }
            params.update(current_device)
            
            url = f"{self.base_url}/{token_address}"
            response = session.get(url, params=params)
            
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict) and 'data' in data:
                    if isinstance(data['data'], dict) and 'list' in data['data']:
                        candles = data['data']['list']
                    else:
                        candles = data['data']
                    
                    if isinstance(candles, list):
                        self._cache_data(cache_key, candles)
                        return candles
            
            # Fast rotation on any error
            with self.lock:
                self.current_device_index = (self.current_device_index + 1) % len(self.device_configs)
                
        except Exception:
            pass  # Fail fast, no logging delays
        
        return None

    def fetch_multiple_parallel(self, token_requests: List[Dict], max_workers: int = 20) -> Dict[str, List]:
        """Fetch multiple tokens in parallel with maximum concurrency"""
        results = {}
        
        def fetch_single(request):
            token_address = request['token_address']
            candles = self.fetch_candles_ultra_fast(
                token_address, 
                request['from_time'], 
                request['to_time']
            )
            return token_address, candles
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_token = {
                executor.submit(fetch_single, req): req['token_address'] 
                for req in token_requests
            }
            
            for future in concurrent.futures.as_completed(future_to_token, timeout=15):
                try:
                    token_address, candles = future.result(timeout=3)
                    results[token_address] = candles
                except Exception:
                    token_address = future_to_token[future]
                    results[token_address] = None
        
        return results

    def cleanup(self):
        """Clean up resources"""
        for session in self.session_pool:
            try:
                session.close()
            except Exception:
                pass
        self.session_pool.clear()

# Global ultra-fast instance
ultra_fast_fetcher = UltraFastOHLCVFetcher()