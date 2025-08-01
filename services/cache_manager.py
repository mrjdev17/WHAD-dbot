"""
Cache Management Service
Handles caching of wallet analysis results for improved performance
"""
import time
import hashlib
from collections import OrderedDict
from typing import Dict, Optional, Any
from legacy_whad import log_info, log_warn


class WalletAnalysisCache:
    """Simple memory cache for wallet analysis results"""
    
    def __init__(self, max_size: int = 1000, ttl_minutes: int = 15):
        self.cache = OrderedDict()
        self.max_size = max_size
        self.ttl_seconds = ttl_minutes * 60
        self.hit_count = 0
        self.miss_count = 0
        
    def _generate_key(self, wallet_address: str, time_period: str) -> str:
        """Generate cache key"""
        key_data = f"{wallet_address}_{time_period}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, wallet_address: str, time_period: str) -> Optional[Dict]:
        """Get cached result if not expired"""
        cache_key = self._generate_key(wallet_address, time_period)
        
        if cache_key in self.cache:
            cached_data, timestamp = self.cache[cache_key]
            if time.time() - timestamp < self.ttl_seconds:
                # Move to end (LRU)
                self.cache.move_to_end(cache_key)
                self.hit_count += 1
                log_info(f"Cache hit for {wallet_address[:8]}...")
                return cached_data
            else:
                # Expired, remove it
                del self.cache[cache_key]
                log_info(f"Cache expired for {wallet_address[:8]}...")
        
        self.miss_count += 1
        return None
    
    def set(self, wallet_address: str, time_period: str, result: Dict):
        """Cache analysis result"""
        cache_key = self._generate_key(wallet_address, time_period)
        
        # Remove oldest if at capacity
        if len(self.cache) >= self.max_size:
            oldest_key, _ = self.cache.popitem(last=False)
            log_info("Cache at capacity, removed oldest entry")
        
        self.cache[cache_key] = (result, time.time())
        log_info(f"Cached result for {wallet_address[:8]}...")
    
    def clear(self):
        """Clear all cached data"""
        cleared_count = len(self.cache)
        self.cache.clear()
        self.hit_count = 0
        self.miss_count = 0
        log_info(f"Cleared {cleared_count} cached entries")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        total_requests = self.hit_count + self.miss_count
        hit_rate = (self.hit_count / total_requests * 100) if total_requests > 0 else 0
        
        return {
            'size': len(self.cache),
            'max_size': self.max_size,
            'hit_count': self.hit_count,
            'miss_count': self.miss_count,
            'hit_rate_percent': round(hit_rate, 2),
            'ttl_minutes': self.ttl_seconds // 60
        }
    
    def cleanup_expired(self) -> int:
        """Remove expired entries from cache"""
        current_time = time.time()
        expired_keys = []
        
        for key, (data, timestamp) in self.cache.items():
            if current_time - timestamp >= self.ttl_seconds:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.cache[key]
        
        if expired_keys:
            log_info(f"Cleaned up {len(expired_keys)} expired cache entries")
        
        return len(expired_keys)
    
    def remove(self, wallet_address: str, time_period: str) -> bool:
        """Remove specific entry from cache"""
        cache_key = self._generate_key(wallet_address, time_period)
        if cache_key in self.cache:
            del self.cache[cache_key]
            log_info(f"Removed cache entry for {wallet_address[:8]}...")
            return True
        return False
    
    def get_cache_keys(self) -> list:
        """Get list of all cache keys (for debugging)"""
        return list(self.cache.keys())
    
    def is_cached(self, wallet_address: str, time_period: str) -> bool:
        """Check if wallet analysis is cached and not expired"""
        cache_key = self._generate_key(wallet_address, time_period)
        
        if cache_key in self.cache:
            _, timestamp = self.cache[cache_key]
            return time.time() - timestamp < self.ttl_seconds
        
        return False


class RedisCache:
    """Redis-based cache for production environments (optional)"""
    
    def __init__(self, redis_client=None, ttl_minutes: int = 15, key_prefix: str = "whad:"):
        self.redis_client = redis_client
        self.ttl_seconds = ttl_minutes * 60
        self.key_prefix = key_prefix
        self.enabled = redis_client is not None
        
        if not self.enabled:
            log_warn("Redis client not provided, Redis caching disabled")
    
    def _generate_key(self, wallet_address: str, time_period: str) -> str:
        """Generate Redis cache key"""
        return f"{self.key_prefix}wallet:{wallet_address}:{time_period}"
    
    def get(self, wallet_address: str, time_period: str) -> Optional[Dict]:
        """Get cached result from Redis"""
        if not self.enabled:
            return None
        
        try:
            cache_key = self._generate_key(wallet_address, time_period)
            cached_data = self.redis_client.get(cache_key)
            
            if cached_data:
                import json
                result = json.loads(cached_data)
                log_info(f"Redis cache hit for {wallet_address[:8]}...")
                return result
                
        except Exception as e:
            log_warn(f"Redis cache get error: {e}")
        
        return None
    
    def set(self, wallet_address: str, time_period: str, result: Dict):
        """Cache analysis result in Redis"""
        if not self.enabled:
            return
        
        try:
            import json
            cache_key = self._generate_key(wallet_address, time_period)
            cached_data = json.dumps(result)
            self.redis_client.setex(cache_key, self.ttl_seconds, cached_data)
            log_info(f"Cached result in Redis for {wallet_address[:8]}...")
            
        except Exception as e:
            log_warn(f"Redis cache set error: {e}")
    
    def clear_pattern(self, pattern: str = None):
        """Clear Redis cache entries matching pattern"""
        if not self.enabled:
            return
        
        try:
            pattern = pattern or f"{self.key_prefix}wallet:*"
            keys = self.redis_client.keys(pattern)
            if keys:
                self.redis_client.delete(*keys)
                log_info(f"Cleared {len(keys)} Redis cache entries")
                
        except Exception as e:
            log_warn(f"Redis cache clear error: {e}")


# Global cache instance (will be initialized by app.py)
wallet_cache = None

def init_cache(cache_type: str = "memory", **kwargs) -> Any:
    """Initialize cache based on type"""
    global wallet_cache
    
    if cache_type == "memory":
        wallet_cache = WalletAnalysisCache(
            max_size=kwargs.get('max_size', 500),
            ttl_minutes=kwargs.get('ttl_minutes', 10)
        )
        log_info("Initialized memory-based wallet cache")
    elif cache_type == "redis":
        redis_client = kwargs.get('redis_client')
        wallet_cache = RedisCache(
            redis_client=redis_client,
            ttl_minutes=kwargs.get('ttl_minutes', 15)
        )
        log_info("Initialized Redis-based wallet cache")
    else:
        raise ValueError(f"Unknown cache type: {cache_type}")
    
    return wallet_cache


def get_cache():
    """Get the global cache instance"""
    return wallet_cache 