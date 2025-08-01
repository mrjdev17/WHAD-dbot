"""
Request Deduplication Service
Prevents duplicate API calls and processing
"""
import asyncio
import hashlib
import json
import time
from typing import Dict, Any, Optional, Callable, List
from collections import OrderedDict
from datetime import datetime, timedelta
import threading

from legacy_whad import log_info, log_warn, log_error


class RequestDeduplicator:
    """Deduplicates requests and caches results"""
    
    def __init__(self, ttl_seconds: int = 300, max_cache_size: int = 1000):
        self._cache = OrderedDict()
        self._pending_requests = {}  # Track in-flight requests
        self._ttl = ttl_seconds
        self._max_cache_size = max_cache_size
        self._lock = threading.RLock()
        self._cleanup_interval = 60  # Cleanup every minute
        self._last_cleanup = time.time()
        
    def _generate_cache_key(self, func_name: str, *args, **kwargs) -> str:
        """Generate a unique cache key for the function call"""
        key_data = {
            'func': func_name,
            'args': args,
            'kwargs': kwargs
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _cleanup_expired(self):
        """Remove expired entries from cache"""
        current_time = time.time()
        
        # Only cleanup periodically
        if current_time - self._last_cleanup < self._cleanup_interval:
            return
            
        with self._lock:
            expired_keys = []
            for key, (result, timestamp) in self._cache.items():
                if current_time - timestamp > self._ttl:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self._cache[key]
            
            self._last_cleanup = current_time
            
            if expired_keys:
                log_info(f"Cleaned up {len(expired_keys)} expired cache entries")
    
    def _maintain_cache_size(self):
        """Ensure cache doesn't exceed max size"""
        with self._lock:
            while len(self._cache) > self._max_cache_size:
                # Remove oldest entry (FIFO)
                self._cache.popitem(last=False)
    
    async def deduplicate_async(self, func: Callable, func_name: str, *args, **kwargs) -> Any:
        """Deduplicate async function calls"""
        cache_key = self._generate_cache_key(func_name, *args, **kwargs)
        current_time = time.time()
        
        # Cleanup expired entries
        self._cleanup_expired()
        
        # Check cache first
        with self._lock:
            if cache_key in self._cache:
                result, timestamp = self._cache[cache_key]
                if current_time - timestamp <= self._ttl:
                    log_info(f"✓ Cache hit for {func_name} (key: {cache_key[:8]}...)")
                    return result
                else:
                    # Expired, remove it
                    del self._cache[cache_key]
        
        # Check if request is already in-flight
        if cache_key in self._pending_requests:
            log_info(f"⏳ Waiting for in-flight request {func_name} (key: {cache_key[:8]}...)")
            # Wait for the pending request to complete
            return await self._pending_requests[cache_key]
        
        # Create a future for this request
        future = asyncio.create_future()
        self._pending_requests[cache_key] = future
        
        try:
            log_info(f"🔄 Executing {func_name} (key: {cache_key[:8]}...)")
            # Execute the function
            result = await func(*args, **kwargs)
            
            # Cache the result
            with self._lock:
                self._cache[cache_key] = (result, current_time)
                self._maintain_cache_size()
            
            # Resolve the future
            future.set_result(result)
            
            return result
            
        except Exception as e:
            # Propagate the exception
            future.set_exception(e)
            raise
        finally:
            # Remove from pending requests
            del self._pending_requests[cache_key]
    
    def deduplicate_sync(self, func: Callable, func_name: str, *args, **kwargs) -> Any:
        """Deduplicate synchronous function calls"""
        cache_key = self._generate_cache_key(func_name, *args, **kwargs)
        current_time = time.time()
        
        # Cleanup expired entries
        self._cleanup_expired()
        
        # Check cache first
        with self._lock:
            if cache_key in self._cache:
                result, timestamp = self._cache[cache_key]
                if current_time - timestamp <= self._ttl:
                    log_info(f"✓ Cache hit for {func_name} (key: {cache_key[:8]}...)")
                    return result
                else:
                    # Expired, remove it
                    del self._cache[cache_key]
        
        # For sync functions, we can't wait for in-flight requests
        # So we just execute it
        log_info(f"🔄 Executing {func_name} (key: {cache_key[:8]}...)")
        result = func(*args, **kwargs)
        
        # Cache the result
        with self._lock:
            self._cache[cache_key] = (result, current_time)
            self._maintain_cache_size()
        
        return result
    
    def invalidate(self, func_name: str, *args, **kwargs):
        """Invalidate a specific cache entry"""
        cache_key = self._generate_cache_key(func_name, *args, **kwargs)
        with self._lock:
            if cache_key in self._cache:
                del self._cache[cache_key]
                log_info(f"❌ Invalidated cache for {func_name} (key: {cache_key[:8]}...)")
    
    def clear_all(self):
        """Clear all cache entries"""
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            log_info(f"🗑️ Cleared all {count} cache entries")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self._lock:
            total_entries = len(self._cache)
            
            # Calculate age distribution
            current_time = time.time()
            age_buckets = {'<1min': 0, '1-5min': 0, '>5min': 0}
            
            for _, timestamp in self._cache.values():
                age = current_time - timestamp
                if age < 60:
                    age_buckets['<1min'] += 1
                elif age < 300:
                    age_buckets['1-5min'] += 1
                else:
                    age_buckets['>5min'] += 1
            
            return {
                'total_entries': total_entries,
                'pending_requests': len(self._pending_requests),
                'age_distribution': age_buckets,
                'ttl_seconds': self._ttl,
                'max_cache_size': self._max_cache_size
            }


class ProcessedTradesCache:
    """Specialized cache for processed trades data"""
    
    def __init__(self):
        self._cache = {}
        self._lock = threading.RLock()
        self._ttl = 600  # 10 minutes TTL for processed trades
        
    def get_cache_key(self, wallet_address: str, trades_data: List[Dict]) -> str:
        """Generate cache key based on wallet and trades data"""
        # Use wallet address and trade count/first trade as key
        if not trades_data:
            return f"{wallet_address}:empty"
            
        first_trade = trades_data[0] if trades_data else {}
        key_data = {
            'wallet': wallet_address,
            'count': len(trades_data),
            'first_contract': first_trade.get('contract_address', ''),
            'first_status': first_trade.get('status', '')
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get(self, wallet_address: str, trades_data: List[Dict]) -> Optional[List[Dict]]:
        """Get cached processed trades"""
        cache_key = self.get_cache_key(wallet_address, trades_data)
        
        with self._lock:
            if cache_key in self._cache:
                result, timestamp = self._cache[cache_key]
                if time.time() - timestamp <= self._ttl:
                    log_info(f"✓ Processed trades cache hit for {wallet_address[:8]}...")
                    return result
                else:
                    del self._cache[cache_key]
        
        return None
    
    def set(self, wallet_address: str, trades_data: List[Dict], processed_trades: List[Dict]):
        """Cache processed trades"""
        cache_key = self.get_cache_key(wallet_address, trades_data)
        
        with self._lock:
            self._cache[cache_key] = (processed_trades, time.time())
            log_info(f"✓ Cached processed trades for {wallet_address[:8]}... ({len(processed_trades)} trades)")
            
            # Maintain cache size
            if len(self._cache) > 100:
                # Remove oldest entries
                sorted_keys = sorted(self._cache.keys(), 
                                   key=lambda k: self._cache[k][1])
                for key in sorted_keys[:10]:
                    del self._cache[key]


# Global instances
request_deduplicator = RequestDeduplicator(ttl_seconds=300, max_cache_size=1000)
processed_trades_cache = ProcessedTradesCache()