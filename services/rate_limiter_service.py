"""
Rate Limiter Service
Implements proper rate limiting with token bucket algorithm and exponential backoff
"""
import asyncio
import time
import threading
from typing import Dict, Optional, Callable, Any, Tuple
from collections import defaultdict, deque
from datetime import datetime, timedelta
import math

from legacy_whad import log_info, log_warn, log_error, log_debug


class TokenBucket:
    """Token bucket implementation for rate limiting"""
    
    def __init__(self, rate: float, capacity: int):
        """
        Args:
            rate: Number of tokens per second
            capacity: Maximum number of tokens in bucket
        """
        self.rate = rate
        self.capacity = capacity
        self.tokens = capacity
        self.last_update = time.time()
        self.lock = threading.Lock()
    
    def consume(self, tokens: int = 1) -> Tuple[bool, float]:
        """
        Try to consume tokens from bucket
        Returns: (success, wait_time_if_failed)
        """
        with self.lock:
            now = time.time()
            elapsed = now - self.last_update
            
            # Add new tokens based on elapsed time
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            self.last_update = now
            
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True, 0.0
            else:
                # Calculate wait time
                needed_tokens = tokens - self.tokens
                wait_time = needed_tokens / self.rate
                return False, wait_time
    
    def reset(self):
        """Reset bucket to full capacity"""
        with self.lock:
            self.tokens = self.capacity
            self.last_update = time.time()


class ExponentialBackoff:
    """Exponential backoff implementation"""
    
    def __init__(self, base_delay: float = 1.0, max_delay: float = 32.0, factor: float = 2.0):
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.factor = factor
        self.failures = defaultdict(int)
        self.last_success = defaultdict(float)
    
    def get_delay(self, key: str) -> float:
        """Get delay for given key based on failure count"""
        failures = self.failures[key]
        if failures == 0:
            return 0.0
        
        # Exponential backoff with jitter
        delay = min(self.base_delay * (self.factor ** (failures - 1)), self.max_delay)
        # Add jitter (0-25% of delay)
        jitter = delay * 0.25 * (0.5 - (hash(key + str(time.time())) % 1000) / 1000)
        return delay + jitter
    
    def record_failure(self, key: str):
        """Record a failure for the key"""
        self.failures[key] += 1
        log_warn(f"Failure #{self.failures[key]} for {key}, next delay: {self.get_delay(key):.2f}s")
    
    def record_success(self, key: str):
        """Record a success for the key"""
        self.failures[key] = 0
        self.last_success[key] = time.time()
    
    def reset(self, key: str):
        """Reset backoff for a key"""
        self.failures[key] = 0


class CircuitBreaker:
    """Circuit breaker pattern implementation"""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 60.0, 
                 half_open_requests: int = 3):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_requests = half_open_requests
        
        self.states = defaultdict(lambda: 'closed')  # closed, open, half_open
        self.failures = defaultdict(int)
        self.last_failure_time = defaultdict(float)
        self.half_open_successes = defaultdict(int)
        self.lock = threading.Lock()
    
    def call(self, key: str, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""
        with self.lock:
            state = self.states[key]
            
            if state == 'open':
                # Check if we should transition to half-open
                if time.time() - self.last_failure_time[key] > self.recovery_timeout:
                    self.states[key] = 'half_open'
                    self.half_open_successes[key] = 0
                    log_info(f"Circuit breaker for {key} transitioning to half-open")
                else:
                    raise Exception(f"Circuit breaker OPEN for {key}")
        
        try:
            # Execute the function
            result = func(*args, **kwargs)
            
            # Record success
            with self.lock:
                if self.states[key] == 'half_open':
                    self.half_open_successes[key] += 1
                    if self.half_open_successes[key] >= self.half_open_requests:
                        self.states[key] = 'closed'
                        self.failures[key] = 0
                        log_info(f"Circuit breaker for {key} CLOSED")
                elif self.states[key] == 'closed':
                    self.failures[key] = 0
            
            return result
            
        except Exception as e:
            # Record failure
            with self.lock:
                self.failures[key] += 1
                self.last_failure_time[key] = time.time()
                
                if self.states[key] == 'half_open':
                    self.states[key] = 'open'
                    log_warn(f"Circuit breaker for {key} reopened due to failure")
                elif self.failures[key] >= self.failure_threshold:
                    self.states[key] = 'open'
                    log_error(f"Circuit breaker for {key} OPENED after {self.failures[key]} failures")
            
            raise


class RateLimiter:
    """Comprehensive rate limiter with multiple strategies"""
    
    def __init__(self):
        # Token buckets for different endpoints - allow small bursts
        self.buckets = {
            'gmgn_api': TokenBucket(rate=2.0, capacity=10),  # Allow burst of 10, refill at 2/sec
            'wallet_fetch': TokenBucket(rate=2.0, capacity=8),  # Allow burst of 8 for wallet data
            'market_data': TokenBucket(rate=3.0, capacity=10),  # Higher for market data
            'default': TokenBucket(rate=2.0, capacity=5)  # Balanced default
        }
        
        # Backoff managers
        self.backoff = ExponentialBackoff()
        
        # Circuit breakers - more aggressive for GMGN
        self.circuit_breakers = {
            'gmgn_api': CircuitBreaker(failure_threshold=2, recovery_timeout=60),  # Very sensitive
            'wallet_fetch': CircuitBreaker(failure_threshold=3, recovery_timeout=45),
            'market_data': CircuitBreaker(failure_threshold=5, recovery_timeout=30),
            'default': CircuitBreaker(failure_threshold=5, recovery_timeout=30)
        }
        
        # Request history for sliding window
        self.request_history = defaultdict(lambda: deque(maxlen=1000))
        
        # Global rate limit tracking
        self.global_429_count = 0
        self.last_429_time = 0
        
        # Minimum delay between requests for each endpoint
        self.min_delays = {
            'gmgn_api': 0.2,  # 200ms minimum between GMGN requests (allows bursts)
            'wallet_fetch': 0.15,  # 150ms for wallet fetches
            'market_data': 0.1,  # 100ms for market data
            'default': 0.05  # 50ms default
        }
        
        # Track last request time per endpoint
        self.last_request_time = defaultdict(float)
        
        # Track rate limit wait statistics
        self.wait_stats = defaultdict(lambda: {'count': 0, 'total_time': 0.0})
    
    def get_bucket(self, endpoint: str) -> TokenBucket:
        """Get token bucket for endpoint"""
        return self.buckets.get(endpoint, self.buckets['default'])
    
    def get_circuit_breaker(self, endpoint: str) -> CircuitBreaker:
        """Get circuit breaker for endpoint"""
        return self.circuit_breakers.get(endpoint, self.circuit_breakers['default'])
    
    async def acquire(self, endpoint: str, identifier: str = 'default') -> bool:
        """
        Acquire permission to make a request
        Args:
            endpoint: The API endpoint category
            identifier: Unique identifier for backoff tracking
        """
        # First, enforce minimum delay between requests
        min_delay = self.min_delays.get(endpoint, self.min_delays['default'])
        time_since_last = time.time() - self.last_request_time[endpoint]
        
        if time_since_last < min_delay:
            delay_needed = min_delay - time_since_last
            log_debug(f"Minimum delay for {endpoint}: waiting {delay_needed:.3f}s")
            await asyncio.sleep(delay_needed)
        
        # Check circuit breaker
        breaker = self.get_circuit_breaker(endpoint)
        if breaker.states[endpoint] == 'open':
            wait_time = breaker.recovery_timeout - (time.time() - breaker.last_failure_time[endpoint])
            if wait_time > 0:
                log_warn(f"Circuit breaker OPEN for {endpoint}, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
        
        # Apply exponential backoff if needed
        backoff_delay = self.backoff.get_delay(identifier)
        if backoff_delay > 0:
            log_info(f"Backoff delay {backoff_delay:.2f}s for {identifier}")
            await asyncio.sleep(backoff_delay)
        
        # Token bucket rate limiting
        bucket = self.get_bucket(endpoint)
        success, wait_time = bucket.consume()
        
        if not success:
            log_debug(f"⏳ Rate limiting {endpoint}: waiting {wait_time:.2f}s")
            # Track wait statistics
            self.wait_stats[endpoint]['count'] += 1
            self.wait_stats[endpoint]['total_time'] += wait_time
            await asyncio.sleep(wait_time)
            # Try again
            success, _ = bucket.consume()
        
        # Record request
        current_time = time.time()
        self.request_history[endpoint].append(current_time)
        self.last_request_time[endpoint] = current_time
        
        return success
    
    def record_success(self, endpoint: str, identifier: str = 'default'):
        """Record successful request"""
        self.backoff.record_success(identifier)
        log_info(f"✓ Request successful for {endpoint} ({identifier})")
    
    def record_failure(self, endpoint: str, identifier: str = 'default', 
                      is_rate_limit: bool = False):
        """Record failed request"""
        self.backoff.record_failure(identifier)
        
        if is_rate_limit:
            self.global_429_count += 1
            self.last_429_time = time.time()
            
            # Reduce token generation rate temporarily
            bucket = self.get_bucket(endpoint)
            bucket.rate *= 0.5  # Halve the rate
            log_warn(f"Rate limit hit! Reducing {endpoint} rate to {bucket.rate:.2f} req/s")
            
            # Schedule rate recovery
            asyncio.create_task(self._recover_rate(endpoint, 60))  # Recover after 60s
    
    async def _recover_rate(self, endpoint: str, delay: float):
        """Recover normal rate after delay"""
        await asyncio.sleep(delay)
        bucket = self.get_bucket(endpoint)
        original_rate = {
            'gmgn_api': 2.0,
            'wallet_fetch': 5.0,
            'market_data': 10.0,
            'default': 10.0
        }.get(endpoint, 10.0)
        
        bucket.rate = original_rate
        log_info(f"Recovered {endpoint} rate to {bucket.rate:.2f} req/s")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get rate limiter statistics"""
        stats = {
            'buckets': {},
            'circuit_breakers': {},
            'wait_stats': {},
            'global_429_count': self.global_429_count,
            'time_since_last_429': time.time() - self.last_429_time if self.last_429_time else None
        }
        
        # Bucket stats
        for name, bucket in self.buckets.items():
            stats['buckets'][name] = {
                'tokens': bucket.tokens,
                'capacity': bucket.capacity,
                'rate': bucket.rate
            }
        
        # Circuit breaker stats
        for name, breaker in self.circuit_breakers.items():
            stats['circuit_breakers'][name] = {
                'states': dict(breaker.states),
                'failures': dict(breaker.failures)
            }
        
        # Wait stats
        for endpoint, wait_data in self.wait_stats.items():
            if wait_data['count'] > 0:
                stats['wait_stats'][endpoint] = {
                    'count': wait_data['count'],
                    'total_time': wait_data['total_time'],
                    'avg_time': wait_data['total_time'] / wait_data['count']
                }
        
        return stats
    
    def reset_endpoint(self, endpoint: str):
        """Reset rate limiting for an endpoint"""
        # Reset token bucket
        bucket = self.get_bucket(endpoint)
        bucket.reset()
        
        # Reset circuit breaker
        breaker = self.get_circuit_breaker(endpoint)
        breaker.states.clear()
        breaker.failures.clear()
        
        # Clear backoff
        self.backoff.failures.clear()
        
        # Reset wait stats
        if endpoint in self.wait_stats:
            del self.wait_stats[endpoint]
        
        log_info(f"Reset rate limiting for {endpoint}")
    
    def get_wait_stats(self, endpoint: str = None) -> Dict[str, Any]:
        """Get wait statistics for a specific endpoint or all endpoints"""
        if endpoint:
            wait_data = self.wait_stats.get(endpoint, {'count': 0, 'total_time': 0.0})
            if wait_data['count'] > 0:
                return {
                    'count': wait_data['count'],
                    'total_time': wait_data['total_time'],
                    'avg_time': wait_data['total_time'] / wait_data['count']
                }
            return {'count': 0, 'total_time': 0.0, 'avg_time': 0.0}
        else:
            # Return all wait stats
            all_stats = {}
            for ep, wait_data in self.wait_stats.items():
                if wait_data['count'] > 0:
                    all_stats[ep] = {
                        'count': wait_data['count'],
                        'total_time': wait_data['total_time'],
                        'avg_time': wait_data['total_time'] / wait_data['count']
                    }
            return all_stats


# Global rate limiter instance
rate_limiter = RateLimiter()