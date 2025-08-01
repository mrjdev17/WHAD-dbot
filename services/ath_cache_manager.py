"""
ATH Cache Manager Service
Centralized cache for ATH analysis results to prevent duplicate processing
"""
import time
import threading
from typing import Dict, List, Optional, Tuple, Any
from collections import defaultdict
import hashlib
import json
from datetime import datetime, timedelta
from legacy_whad import log_info, log_warn, log_error, log_debug


class ATHCacheManager:
    """Manages caching of ATH analysis results to prevent duplicate processing"""
    
    def __init__(self, cache_ttl: int = 300):  # 5 minute cache by default
        self.cache = {}
        self.cache_metadata = {}
        self.cache_lock = threading.Lock()
        self.cache_ttl = cache_ttl
        self.stats = {
            'hits': 0,
            'misses': 0,
            'evictions': 0
        }
        
        # Track ongoing analyses to prevent duplicate concurrent requests
        self.ongoing_analyses = {}
        self.analysis_events = {}
    
    def _generate_cache_key(self, trades_data: List[Dict], wallet_address: str = '') -> str:
        """Generate a unique cache key for the trades data"""
        # Create a deterministic key based on trade data
        key_data = {
            'wallet': wallet_address,
            'trade_count': len(trades_data),
            'trade_ids': []
        }
        
        # Use first and last few trades to create a unique signature
        for i, trade in enumerate(trades_data[:3] + trades_data[-3:]):
            trade_sig = {
                'idx': i,
                'symbol': trade.get('symbol', ''),
                'contract': trade.get('contract_address', '')[:8],
                'pnl': round(float(trade.get('position_pnl_usd', 0)), 2)
            }
            key_data['trade_ids'].append(trade_sig)
        
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get_cached_ath_results(self, trades_data: List[Dict], wallet_address: str = '') -> Optional[List[Dict]]:
        """Get cached ATH results if available"""
        cache_key = self._generate_cache_key(trades_data, wallet_address)
        
        with self.cache_lock:
            # Check if analysis is ongoing
            if cache_key in self.ongoing_analyses:
                event = self.analysis_events.get(cache_key)
                if event:
                    log_info(f"Waiting for ongoing ATH analysis to complete for {wallet_address[:8]}...")
                    # Release lock while waiting
                    self.cache_lock.release()
                    try:
                        # Wait for up to 30 seconds
                        if event.wait(timeout=30):
                            # Re-acquire lock and get results
                            self.cache_lock.acquire()
                            return self._get_from_cache(cache_key)
                        else:
                            log_warn("Timeout waiting for ATH analysis")
                            self.cache_lock.acquire()
                            return None
                    except:
                        self.cache_lock.acquire()
                        return None
            
            # Check cache
            return self._get_from_cache(cache_key)
    
    def _get_from_cache(self, cache_key: str) -> Optional[List[Dict]]:
        """Internal method to get from cache with TTL check"""
        if cache_key in self.cache:
            metadata = self.cache_metadata.get(cache_key, {})
            
            # Check if cache is still valid
            if time.time() - metadata.get('timestamp', 0) < self.cache_ttl:
                self.stats['hits'] += 1
                log_debug(f"ATH cache hit for key {cache_key[:8]}...")
                return self.cache[cache_key]
            else:
                # Cache expired
                del self.cache[cache_key]
                del self.cache_metadata[cache_key]
                self.stats['evictions'] += 1
                log_debug(f"ATH cache expired for key {cache_key[:8]}...")
        
        self.stats['misses'] += 1
        return None
    
    def set_cached_ath_results(self, trades_data: List[Dict], ath_results: List[Dict], 
                             wallet_address: str = '') -> None:
        """Cache ATH analysis results"""
        cache_key = self._generate_cache_key(trades_data, wallet_address)
        
        with self.cache_lock:
            self.cache[cache_key] = ath_results
            self.cache_metadata[cache_key] = {
                'timestamp': time.time(),
                'wallet': wallet_address,
                'trade_count': len(trades_data),
                'result_count': len(ath_results)
            }
            
            # Clear ongoing analysis tracking
            if cache_key in self.ongoing_analyses:
                del self.ongoing_analyses[cache_key]
            
            # Signal any waiting threads
            if cache_key in self.analysis_events:
                self.analysis_events[cache_key].set()
                del self.analysis_events[cache_key]
            
            log_info(f"Cached ATH results for {wallet_address[:8]}... ({len(ath_results)} trades)")
    
    def mark_analysis_started(self, trades_data: List[Dict], wallet_address: str = '') -> str:
        """Mark that analysis has started for this data"""
        cache_key = self._generate_cache_key(trades_data, wallet_address)
        
        with self.cache_lock:
            if cache_key not in self.ongoing_analyses:
                self.ongoing_analyses[cache_key] = time.time()
                self.analysis_events[cache_key] = threading.Event()
                log_debug(f"Marked ATH analysis started for {wallet_address[:8]}...")
        
        return cache_key
    
    def mark_analysis_failed(self, cache_key: str) -> None:
        """Mark that analysis failed for this cache key"""
        with self.cache_lock:
            if cache_key in self.ongoing_analyses:
                del self.ongoing_analyses[cache_key]
            
            if cache_key in self.analysis_events:
                # Signal waiting threads that analysis failed
                self.analysis_events[cache_key].set()
                del self.analysis_events[cache_key]
    
    def clear_cache(self) -> None:
        """Clear all cached results"""
        with self.cache_lock:
            cleared = len(self.cache)
            self.cache.clear()
            self.cache_metadata.clear()
            self.ongoing_analyses.clear()
            
            # Signal all waiting threads
            for event in self.analysis_events.values():
                event.set()
            self.analysis_events.clear()
            
            log_info(f"Cleared ATH cache ({cleared} entries)")
    
    def cleanup_expired(self) -> int:
        """Remove expired cache entries"""
        with self.cache_lock:
            expired_keys = []
            current_time = time.time()
            
            for cache_key, metadata in self.cache_metadata.items():
                if current_time - metadata.get('timestamp', 0) >= self.cache_ttl:
                    expired_keys.append(cache_key)
            
            for key in expired_keys:
                del self.cache[key]
                del self.cache_metadata[key]
                self.stats['evictions'] += 1
            
            if expired_keys:
                log_info(f"Cleaned up {len(expired_keys)} expired ATH cache entries")
            
            return len(expired_keys)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self.cache_lock:
            total_requests = self.stats['hits'] + self.stats['misses']
            hit_rate = (self.stats['hits'] / total_requests * 100) if total_requests > 0 else 0
            
            return {
                'total_requests': total_requests,
                'hits': self.stats['hits'],
                'misses': self.stats['misses'],
                'hit_rate': f"{hit_rate:.1f}%",
                'evictions': self.stats['evictions'],
                'current_size': len(self.cache),
                'ongoing_analyses': len(self.ongoing_analyses)
            }
    
    def get_cache_info(self) -> List[Dict[str, Any]]:
        """Get information about cached entries"""
        with self.cache_lock:
            info = []
            current_time = time.time()
            
            for cache_key, metadata in self.cache_metadata.items():
                age = current_time - metadata.get('timestamp', 0)
                info.append({
                    'key': cache_key[:8] + '...',
                    'wallet': metadata.get('wallet', '')[:8] + '...',
                    'trade_count': metadata.get('trade_count', 0),
                    'result_count': metadata.get('result_count', 0),
                    'age_seconds': round(age, 1),
                    'expires_in': round(self.cache_ttl - age, 1)
                })
            
            return sorted(info, key=lambda x: x['age_seconds'])


# Global ATH cache manager instance
ath_cache_manager = ATHCacheManager(cache_ttl=300)  # 5 minute cache


def get_ath_cache_manager() -> ATHCacheManager:
    """Get the global ATH cache manager instance"""
    return ath_cache_manager