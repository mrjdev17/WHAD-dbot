"""
Error handling and retry logic module for WHAD
Provides robust error handling with circuit breaker pattern and exponential backoff
"""

import time
import random
import asyncio
from typing import Any, Callable, Dict, List, Optional, Type, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps
import traceback

from .logging_config import log_error, log_warn, log_info, log_debug


class ErrorType(Enum):
    """Classification of error types"""
    NETWORK_ERROR = "network_error"
    API_ERROR = "api_error"
    VALIDATION_ERROR = "validation_error"
    RATE_LIMIT_ERROR = "rate_limit_error"
    TIMEOUT_ERROR = "timeout_error"
    AUTHENTICATION_ERROR = "auth_error"
    UNKNOWN_ERROR = "unknown_error"


class CircuitBreakerState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class RetryConfig:
    """Configuration for retry logic"""
    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True
    backoff_multiplier: float = 1.0
    retryable_errors: List[Type[Exception]] = field(default_factory=list)
    non_retryable_errors: List[Type[Exception]] = field(default_factory=list)


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker"""
    failure_threshold: int = 5
    recovery_timeout: float = 60.0
    expected_exception: Type[Exception] = Exception


class WHADException(Exception):
    """Base exception for WHAD"""
    def __init__(self, message: str, error_type: ErrorType = ErrorType.UNKNOWN_ERROR, 
                 original_error: Optional[Exception] = None):
        super().__init__(message)
        self.error_type = error_type
        self.original_error = original_error
        self.timestamp = time.time()


class NetworkError(WHADException):
    """Network related errors"""
    def __init__(self, message: str, original_error: Optional[Exception] = None):
        super().__init__(message, ErrorType.NETWORK_ERROR, original_error)


class APIError(WHADException):
    """API related errors"""
    def __init__(self, message: str, status_code: Optional[int] = None, 
                 original_error: Optional[Exception] = None):
        super().__init__(message, ErrorType.API_ERROR, original_error)
        self.status_code = status_code


class RateLimitError(WHADException):
    """Rate limit related errors"""
    def __init__(self, message: str, retry_after: Optional[float] = None, 
                 original_error: Optional[Exception] = None):
        super().__init__(message, ErrorType.RATE_LIMIT_ERROR, original_error)
        self.retry_after = retry_after


class ValidationError(WHADException):
    """Validation related errors"""
    def __init__(self, message: str, field: Optional[str] = None, 
                 original_error: Optional[Exception] = None):
        super().__init__(message, ErrorType.VALIDATION_ERROR, original_error)
        self.field = field


class CircuitBreaker:
    """Circuit breaker implementation for API calls"""
    
    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.last_failure_time = 0.0
        self.success_count = 0
    
    def call(self, func: Callable, *args, **kwargs):
        """Execute function with circuit breaker protection"""
        if self.state == CircuitBreakerState.OPEN:
            if time.time() - self.last_failure_time > self.config.recovery_timeout:
                self.state = CircuitBreakerState.HALF_OPEN
                self.success_count = 0
                log_info("Circuit breaker transitioning to HALF_OPEN", 
                        function=func.__name__)
            else:
                raise WHADException(
                    "Circuit breaker is OPEN - too many failures", 
                    ErrorType.API_ERROR
                )
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.config.expected_exception as e:
            self._on_failure()
            raise
    
    def _on_success(self):
        """Handle successful call"""
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= 2:  # Require 2 successes to close
                self.state = CircuitBreakerState.CLOSED
                self.failure_count = 0
                log_info("Circuit breaker CLOSED after successful recovery")
        else:
            self.failure_count = 0
    
    def _on_failure(self):
        """Handle failed call"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.config.failure_threshold:
            self.state = CircuitBreakerState.OPEN
            log_error("Circuit breaker OPENED due to too many failures",
                     failure_count=self.failure_count,
                     threshold=self.config.failure_threshold)


class RetryHandler:
    """Advanced retry handler with exponential backoff and jitter"""
    
    def __init__(self, config: RetryConfig):
        self.config = config
    
    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay for retry attempt"""
        delay = self.config.base_delay * (
            self.config.exponential_base ** attempt
        ) * self.config.backoff_multiplier
        
        # Apply max delay cap
        delay = min(delay, self.config.max_delay)
        
        # Add jitter to prevent thundering herd
        if self.config.jitter:
            delay = delay * (0.5 + random.random() * 0.5)
        
        return delay
    
    def should_retry(self, exception: Exception, attempt: int) -> bool:
        """Determine if we should retry based on exception and attempt count"""
        if attempt >= self.config.max_retries:
            return False
        
        # Check non-retryable errors first
        for non_retryable in self.config.non_retryable_errors:
            if isinstance(exception, non_retryable):
                return False
        
        # If retryable errors specified, only retry those
        if self.config.retryable_errors:
            return any(isinstance(exception, retryable) 
                      for retryable in self.config.retryable_errors)
        
        # Default: retry most exceptions except validation errors
        return not isinstance(exception, (ValidationError, ValueError, TypeError))
    
    def execute_with_retry(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with retry logic"""
        last_exception = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                if attempt > 0:
                    delay = self.calculate_delay(attempt - 1)
                    log_debug(f"Retrying in {delay:.2f}s (attempt {attempt}/{self.config.max_retries})",
                             function=func.__name__, delay=delay, attempt=attempt)
                    time.sleep(delay)
                
                return func(*args, **kwargs)
                
            except Exception as e:
                last_exception = e
                
                if not self.should_retry(e, attempt):
                    log_error("Not retrying due to error type or max attempts reached",
                             function=func.__name__, 
                             error_type=type(e).__name__,
                             attempt=attempt,
                             error=e)
                    break
                
                log_warn(f"Attempt {attempt + 1} failed, will retry",
                        function=func.__name__,
                        error_type=type(e).__name__,
                        error=str(e))
        
        # If we get here, all retries failed
        if last_exception:
            raise last_exception
        else:
            raise WHADException("Retry handler failed with no exception captured")
    
    async def execute_with_retry_async(self, func: Callable, *args, **kwargs) -> Any:
        """Execute async function with retry logic"""
        last_exception = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                if attempt > 0:
                    delay = self.calculate_delay(attempt - 1)
                    log_debug(f"Retrying in {delay:.2f}s (attempt {attempt}/{self.config.max_retries})",
                             function=func.__name__, delay=delay, attempt=attempt)
                    await asyncio.sleep(delay)
                
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
                
            except Exception as e:
                last_exception = e
                
                if not self.should_retry(e, attempt):
                    log_error("Not retrying due to error type or max attempts reached",
                             function=func.__name__, 
                             error_type=type(e).__name__,
                             attempt=attempt,
                             error=e)
                    break
                
                log_warn(f"Attempt {attempt + 1} failed, will retry",
                        function=func.__name__,
                        error_type=type(e).__name__,
                        error=str(e))
        
        # If we get here, all retries failed
        if last_exception:
            raise last_exception
        else:
            raise WHADException("Async retry handler failed with no exception captured")


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    retryable_errors: Optional[List[Type[Exception]]] = None
):
    """Decorator for automatic retry with exponential backoff"""
    def decorator(func: Callable):
        config = RetryConfig(
            max_retries=max_retries,
            base_delay=base_delay,
            max_delay=max_delay,
            exponential_base=exponential_base,
            jitter=jitter,
            retryable_errors=retryable_errors or []
        )
        retry_handler = RetryHandler(config)
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            return retry_handler.execute_with_retry(func, *args, **kwargs)
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            return await retry_handler.execute_with_retry_async(func, *args, **kwargs)
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else wrapper
    
    return decorator


def handle_api_errors(func: Callable):
    """Decorator to handle and classify API errors"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # Classify and re-raise as appropriate WHAD exception
            error_message = str(e)
            
            # Import here to avoid circular imports
            try:
                from curl_cffi.requests import RequestsError
                if isinstance(e, RequestsError):
                    raise NetworkError(f"Network request failed: {error_message}", e)
            except ImportError:
                pass
            
            # Handle HTTP status codes if available
            if hasattr(e, 'response') and hasattr(e.response, 'status_code'):
                status_code = e.response.status_code
                if status_code == 429:
                    retry_after = None
                    if hasattr(e.response, 'headers'):
                        retry_after = e.response.headers.get('Retry-After')
                        if retry_after:
                            try:
                                retry_after = float(retry_after)
                            except ValueError:
                                retry_after = None
                    raise RateLimitError(f"Rate limit exceeded: {error_message}", retry_after, e)
                elif status_code >= 500:
                    raise APIError(f"Server error: {error_message}", status_code, e)
                elif status_code >= 400:
                    raise APIError(f"Client error: {error_message}", status_code, e)
            
            # Handle timeout errors
            if 'timeout' in error_message.lower():
                raise WHADException(f"Request timeout: {error_message}", ErrorType.TIMEOUT_ERROR, e)
            
            # Default to unknown error
            raise WHADException(f"Unexpected error: {error_message}", ErrorType.UNKNOWN_ERROR, e)
    
    return wrapper


def safe_execution(func: Callable, default_return: Any = None, 
                  log_errors: bool = True) -> Tuple[bool, Any, Optional[Exception]]:
    """
    Safely execute a function and return success status, result, and exception
    
    Args:
        func: Function to execute
        default_return: Default value to return on error
        log_errors: Whether to log errors
        
    Returns:
        Tuple of (success, result, exception)
    """
    try:
        result = func()
        return True, result, None
    except Exception as e:
        if log_errors:
            log_error(f"Safe execution failed for {func.__name__}",
                     error=e, error_type=type(e).__name__)
        return False, default_return, e


# Pre-configured retry handlers for common scenarios
API_RETRY_CONFIG = RetryConfig(
    max_retries=3,
    base_delay=1.0,
    max_delay=30.0,
    exponential_base=2.0,
    jitter=True,
    retryable_errors=[NetworkError, APIError, RateLimitError]
)

WALLET_FETCH_RETRY_CONFIG = RetryConfig(
    max_retries=5,
    base_delay=0.5,
    max_delay=10.0,
    exponential_base=1.5,
    jitter=True,
    retryable_errors=[NetworkError, APIError]
)

# Circuit breaker configs
API_CIRCUIT_BREAKER_CONFIG = CircuitBreakerConfig(
    failure_threshold=5,
    recovery_timeout=60.0,
    expected_exception=APIError
) 