"""
Rate Limiter Optimizer Service
Optimizes rate limiting settings based on API behavior and performance metrics
"""
import time
from typing import Dict, Optional, Tuple
from collections import defaultdict, deque
from datetime import datetime, timedelta
from legacy_whad import log_info, log_warn, log_error


class RateLimiterOptimizer:
    """Dynamically optimizes rate limiting settings"""
    
    def __init__(self):
        # Track API response times and success rates
        self.response_times = defaultdict(lambda: deque(maxlen=100))
        self.success_rates = defaultdict(lambda: {'success': 0, 'total': 0})
        self.rate_limit_hits = defaultdict(int)
        
        # Optimal settings discovered
        self.optimal_settings = {
            'gmgn_api': {
                'rate': 1.5,  # Start conservative
                'capacity': 5,
                'min_interval': 0.7,  # 700ms between requests
                'circuit_breaker_threshold': 3,
                'recovery_timeout': 45
            },
            'wallet_fetch': {
                'rate': 3.0,
                'capacity': 15,
                'min_interval': 0.4,
                'circuit_breaker_threshold': 5,
                'recovery_timeout': 30
            },
            'market_data': {
                'rate': 8.0,
                'capacity': 40,
                'min_interval': 0.2,
                'circuit_breaker_threshold': 10,
                'recovery_timeout': 20
            }
        }
        
        # Adaptive parameters
        self.adaptation_enabled = True
        self.last_optimization = time.time()
        self.optimization_interval = 300  # 5 minutes
    
    def record_request(self, endpoint: str, response_time: float, success: bool, 
                      is_rate_limit: bool = False) -> None:
        """Record request metrics for optimization"""
        self.response_times[endpoint].append(response_time)
        
        stats = self.success_rates[endpoint]
        stats['total'] += 1
        if success:
            stats['success'] += 1
        
        if is_rate_limit:
            self.rate_limit_hits[endpoint] += 1
            log_warn(f"Rate limit hit for {endpoint}. Total hits: {self.rate_limit_hits[endpoint]}")
    
    def get_optimized_settings(self, endpoint: str) -> Dict[str, any]:
        """Get optimized settings for an endpoint"""
        # Check if we should run optimization
        if (self.adaptation_enabled and 
            time.time() - self.last_optimization > self.optimization_interval):
            self._optimize_all_endpoints()
            self.last_optimization = time.time()
        
        return self.optimal_settings.get(endpoint, self._get_default_settings())
    
    def _optimize_all_endpoints(self) -> None:
        """Optimize settings for all tracked endpoints"""
        for endpoint in self.success_rates.keys():
            self._optimize_endpoint(endpoint)
    
    def _optimize_endpoint(self, endpoint: str) -> None:
        """Optimize settings for a specific endpoint"""
        stats = self.success_rates[endpoint]
        if stats['total'] < 10:  # Not enough data
            return
        
        success_rate = stats['success'] / stats['total'] if stats['total'] > 0 else 0
        avg_response_time = (sum(self.response_times[endpoint]) / len(self.response_times[endpoint])
                           if self.response_times[endpoint] else 1.0)
        rate_limit_frequency = self.rate_limit_hits[endpoint] / stats['total'] if stats['total'] > 0 else 0
        
        current = self.optimal_settings.get(endpoint, self._get_default_settings())
        
        # Optimize based on metrics
        if rate_limit_frequency > 0.1:  # More than 10% rate limits
            # Reduce rate
            current['rate'] = max(0.5, current['rate'] * 0.8)
            current['capacity'] = max(3, int(current['capacity'] * 0.8))
            current['min_interval'] = min(2.0, current['min_interval'] * 1.3)
            log_info(f"Reducing rate for {endpoint} due to rate limits. New rate: {current['rate']}")
        
        elif success_rate > 0.95 and rate_limit_frequency < 0.02:  # Very successful, few rate limits
            # Increase rate cautiously
            current['rate'] = min(10.0, current['rate'] * 1.1)
            current['capacity'] = min(50, int(current['capacity'] * 1.1))
            current['min_interval'] = max(0.1, current['min_interval'] * 0.9)
            log_info(f"Increasing rate for {endpoint} due to good performance. New rate: {current['rate']}")
        
        # Adjust circuit breaker based on failure patterns
        if success_rate < 0.8:  # High failure rate
            current['circuit_breaker_threshold'] = max(2, current['circuit_breaker_threshold'] - 1)
            current['recovery_timeout'] = min(120, current['recovery_timeout'] + 15)
        elif success_rate > 0.95:
            current['circuit_breaker_threshold'] = min(10, current['circuit_breaker_threshold'] + 1)
            current['recovery_timeout'] = max(20, current['recovery_timeout'] - 5)
        
        self.optimal_settings[endpoint] = current
    
    def _get_default_settings(self) -> Dict[str, any]:
        """Get default conservative settings"""
        return {
            'rate': 2.0,
            'capacity': 10,
            'min_interval': 0.5,
            'circuit_breaker_threshold': 5,
            'recovery_timeout': 30
        }
    
    def get_recommended_config(self) -> Dict[str, Dict]:
        """Get recommended configuration for all endpoints"""
        config = {}
        
        for endpoint, settings in self.optimal_settings.items():
            config[endpoint] = {
                'token_bucket': {
                    'rate': settings['rate'],
                    'capacity': settings['capacity']
                },
                'circuit_breaker': {
                    'failure_threshold': settings['circuit_breaker_threshold'],
                    'recovery_timeout': settings['recovery_timeout']
                },
                'min_request_interval': settings['min_interval']
            }
        
        return config
    
    def apply_optimized_settings(self, rate_limiter) -> None:
        """Apply optimized settings to a rate limiter instance"""
        try:
            from services.rate_limiter_service import TokenBucket, CircuitBreaker
            
            for endpoint, settings in self.optimal_settings.items():
                # Update token bucket
                if endpoint in rate_limiter.buckets:
                    rate_limiter.buckets[endpoint] = TokenBucket(
                        rate=settings['rate'],
                        capacity=settings['capacity']
                    )
                
                # Update circuit breaker
                if endpoint in rate_limiter.circuit_breakers:
                    rate_limiter.circuit_breakers[endpoint] = CircuitBreaker(
                        failure_threshold=settings['circuit_breaker_threshold'],
                        recovery_timeout=settings['recovery_timeout']
                    )
            
            log_info("Applied optimized rate limiter settings")
            
        except Exception as e:
            log_error(f"Failed to apply optimized settings: {e}")
    
    def get_metrics_summary(self) -> Dict[str, Dict]:
        """Get summary of current metrics"""
        summary = {}
        
        for endpoint in self.success_rates.keys():
            stats = self.success_rates[endpoint]
            success_rate = stats['success'] / stats['total'] if stats['total'] > 0 else 0
            
            avg_response = (sum(self.response_times[endpoint]) / len(self.response_times[endpoint])
                          if self.response_times[endpoint] else 0)
            
            summary[endpoint] = {
                'total_requests': stats['total'],
                'success_rate': f"{success_rate * 100:.1f}%",
                'avg_response_time': f"{avg_response:.2f}s",
                'rate_limit_hits': self.rate_limit_hits[endpoint],
                'current_settings': self.optimal_settings.get(endpoint, {})
            }
        
        return summary


# Global optimizer instance
rate_limiter_optimizer = RateLimiterOptimizer()


def get_optimized_rate_limiter():
    """Get rate limiter with optimized settings"""
    from services.rate_limiter_service import rate_limiter
    
    # Apply optimized settings
    rate_limiter_optimizer.apply_optimized_settings(rate_limiter)
    
    return rate_limiter