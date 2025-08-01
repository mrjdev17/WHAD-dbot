"""
Error Recovery Service
Provides robust error recovery mechanisms for the WHAD application
"""
import time
import asyncio
from typing import Dict, List, Optional, Callable, Any, Tuple
from collections import defaultdict, deque
from datetime import datetime, timedelta
from functools import wraps
from legacy_whad import log_info, log_warn, log_error


class ErrorRecoveryService:
    """Comprehensive error recovery and resilience service"""
    
    def __init__(self):
        # Error tracking
        self.error_history = defaultdict(lambda: deque(maxlen=100))
        self.recovery_strategies = {}
        self.fallback_handlers = {}
        
        # Recovery state
        self.recovery_attempts = defaultdict(int)
        self.last_error_time = defaultdict(float)
        
        # Circuit state for different components
        self.component_health = defaultdict(lambda: {'healthy': True, 'errors': 0, 'last_check': time.time()})
        
        # Register default strategies
        self._register_default_strategies()
    
    def _register_default_strategies(self):
        """Register default recovery strategies"""
        
        # API error recovery
        self.register_strategy('api_error', self._api_error_recovery)
        self.register_strategy('rate_limit', self._rate_limit_recovery)
        self.register_strategy('network_error', self._network_error_recovery)
        
        # Data error recovery
        self.register_strategy('data_validation', self._data_validation_recovery)
        self.register_strategy('calculation_error', self._calculation_error_recovery)
        
        # System error recovery
        self.register_strategy('memory_error', self._memory_error_recovery)
        self.register_strategy('concurrency_error', self._concurrency_error_recovery)
    
    def register_strategy(self, error_type: str, handler: Callable):
        """Register a recovery strategy for an error type"""
        self.recovery_strategies[error_type] = handler
        log_info(f"Registered recovery strategy for {error_type}")
    
    def register_fallback(self, operation: str, fallback: Callable):
        """Register a fallback handler for an operation"""
        self.fallback_handlers[operation] = fallback
        log_info(f"Registered fallback for {operation}")
    
    async def recover_from_error(self, error: Exception, context: Dict[str, Any]) -> Optional[Any]:
        """
        Attempt to recover from an error
        
        Args:
            error: The exception that occurred
            context: Context information about the error
            
        Returns:
            Recovery result or None if recovery failed
        """
        error_type = self._classify_error(error)
        error_key = f"{error_type}:{context.get('operation', 'unknown')}"
        
        # Track error
        self.error_history[error_key].append({
            'error': str(error),
            'timestamp': time.time(),
            'context': context
        })
        self.last_error_time[error_key] = time.time()
        
        # Check if we should attempt recovery
        if not self._should_attempt_recovery(error_key):
            log_warn(f"Too many recovery attempts for {error_key}, giving up")
            return None
        
        # Attempt recovery
        self.recovery_attempts[error_key] += 1
        
        # Try specific recovery strategy
        if error_type in self.recovery_strategies:
            try:
                result = await self.recovery_strategies[error_type](error, context)
                if result is not None:
                    log_info(f"Successfully recovered from {error_type} using strategy")
                    self.recovery_attempts[error_key] = 0  # Reset on success
                    return result
            except Exception as e:
                log_error(f"Recovery strategy failed for {error_type}: {e}")
        
        # Try fallback handler
        operation = context.get('operation')
        if operation and operation in self.fallback_handlers:
            try:
                result = await self.fallback_handlers[operation](error, context)
                if result is not None:
                    log_info(f"Successfully used fallback for {operation}")
                    return result
            except Exception as e:
                log_error(f"Fallback handler failed for {operation}: {e}")
        
        return None
    
    def _classify_error(self, error: Exception) -> str:
        """Classify error type for appropriate recovery strategy"""
        error_str = str(error).lower()
        error_type_name = type(error).__name__
        
        # API errors
        if 'rate limit' in error_str or '429' in error_str:
            return 'rate_limit'
        elif 'api' in error_str or 'http' in error_str or 'request' in error_str:
            return 'api_error'
        elif 'network' in error_str or 'connection' in error_str:
            return 'network_error'
        
        # Data errors
        elif 'validation' in error_str or 'invalid' in error_str:
            return 'data_validation'
        elif 'calculation' in error_str or 'math' in error_str or 'division' in error_str:
            return 'calculation_error'
        
        # System errors
        elif 'memory' in error_str or 'resource' in error_str:
            return 'memory_error'
        elif 'lock' in error_str or 'concurrent' in error_str:
            return 'concurrency_error'
        
        return 'unknown_error'
    
    def _should_attempt_recovery(self, error_key: str) -> bool:
        """Determine if we should attempt recovery"""
        attempts = self.recovery_attempts[error_key]
        last_error = self.last_error_time[error_key]
        
        # Reset attempts if enough time has passed
        if time.time() - last_error > 300:  # 5 minutes
            self.recovery_attempts[error_key] = 0
            return True
        
        # Allow up to 3 attempts
        return attempts < 3
    
    async def _api_error_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from API errors"""
        endpoint = context.get('endpoint', 'unknown')
        
        # Wait and retry with exponential backoff
        wait_time = min(60, 2 ** self.recovery_attempts[f"api_error:{endpoint}"])
        log_info(f"Waiting {wait_time}s before retry for API error on {endpoint}")
        await asyncio.sleep(wait_time)
        
        # Return signal to retry
        return {'action': 'retry', 'wait_time': wait_time}
    
    async def _rate_limit_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from rate limit errors"""
        # Extract retry-after if available
        retry_after = context.get('retry_after', 60)
        
        log_info(f"Rate limit hit, waiting {retry_after}s")
        await asyncio.sleep(retry_after)
        
        return {'action': 'retry', 'wait_time': retry_after}
    
    async def _network_error_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from network errors"""
        # Quick retry for network errors
        await asyncio.sleep(2)
        return {'action': 'retry', 'wait_time': 2}
    
    async def _data_validation_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from data validation errors"""
        data = context.get('data', {})
        
        # Try to clean/fix the data
        cleaned_data = self._clean_data(data)
        
        return {'action': 'retry', 'data': cleaned_data}
    
    def _clean_data(self, data: Any) -> Any:
        """Clean and sanitize data"""
        if isinstance(data, dict):
            cleaned = {}
            for key, value in data.items():
                if value is not None and value != 'N/A':
                    cleaned[key] = self._clean_data(value)
            return cleaned
        elif isinstance(data, list):
            return [self._clean_data(item) for item in data if item is not None]
        elif isinstance(data, str):
            # Remove problematic characters
            return data.strip().replace('\x00', '')
        else:
            return data
    
    async def _calculation_error_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from calculation errors"""
        # Return safe default values
        operation = context.get('operation', 'unknown')
        
        defaults = {
            'roi': 0.0,
            'win_rate': 50.0,
            'pnl': 0.0,
            'avg': 0.0
        }
        
        for key, default in defaults.items():
            if key in operation.lower():
                return {'action': 'use_default', 'value': default}
        
        return {'action': 'use_default', 'value': 0.0}
    
    async def _memory_error_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from memory errors"""
        # Trigger cleanup
        import gc
        gc.collect()
        
        # Clear caches if available
        if 'cache' in context:
            context['cache'].clear()
        
        log_info("Performed memory cleanup")
        return {'action': 'retry', 'cleaned_memory': True}
    
    async def _concurrency_error_recovery(self, error: Exception, context: Dict) -> Optional[Any]:
        """Recover from concurrency errors"""
        # Add jitter to avoid thundering herd
        jitter = 0.1 * self.recovery_attempts[f"concurrency_error:{context.get('operation', 'unknown')}"]
        await asyncio.sleep(0.5 + jitter)
        
        return {'action': 'retry', 'wait_time': 0.5 + jitter}
    
    def get_component_health(self, component: str) -> Dict[str, Any]:
        """Get health status of a component"""
        return dict(self.component_health[component])
    
    def mark_component_error(self, component: str):
        """Mark a component as having an error"""
        health = self.component_health[component]
        health['errors'] += 1
        health['last_check'] = time.time()
        
        # Mark unhealthy if too many errors
        if health['errors'] > 5:
            health['healthy'] = False
            log_error(f"Component {component} marked as unhealthy")
    
    def mark_component_healthy(self, component: str):
        """Mark a component as healthy"""
        health = self.component_health[component]
        health['errors'] = 0
        health['healthy'] = True
        health['last_check'] = time.time()
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of recent errors"""
        summary = {}
        
        for error_key, history in self.error_history.items():
            if history:
                recent_errors = [e for e in history if time.time() - e['timestamp'] < 3600]
                if recent_errors:
                    summary[error_key] = {
                        'count': len(recent_errors),
                        'last_error': recent_errors[-1]['error'],
                        'last_time': datetime.fromtimestamp(recent_errors[-1]['timestamp']).isoformat()
                    }
        
        return summary


# Global error recovery service
error_recovery = ErrorRecoveryService()


def with_error_recovery(operation: str):
    """Decorator to add error recovery to functions"""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                context = {
                    'operation': operation,
                    'args': args[:2] if args else [],  # Limit args to avoid large context
                    'error_type': type(e).__name__
                }
                
                recovery_result = await error_recovery.recover_from_error(e, context)
                
                if recovery_result and recovery_result.get('action') == 'retry':
                    # Retry the operation
                    try:
                        return await func(*args, **kwargs)
                    except Exception as retry_error:
                        log_error(f"Retry failed for {operation}: {retry_error}")
                        raise
                elif recovery_result and recovery_result.get('action') == 'use_default':
                    return recovery_result.get('value')
                else:
                    raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                log_error(f"Error in {operation}: {e}")
                # For sync functions, we can't do async recovery
                # Just track the error
                error_recovery.mark_component_error(operation)
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator