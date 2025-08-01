"""
Concurrency Manager Service
Handles synchronization, locking, and concurrent request management
"""
import asyncio
import threading
import time
from typing import Dict, Any, Optional, Callable, Set
from collections import defaultdict
from contextlib import asynccontextmanager, contextmanager
import uuid

from legacy_whad import log_info, log_warn, log_error


class AsyncLockManager:
    """Manages async locks for resources"""
    
    def __init__(self):
        self._locks = defaultdict(asyncio.Lock)
        self._lock_holders = defaultdict(set)
        self._lock_timeouts = {}
    
    @asynccontextmanager
    async def acquire(self, resource_id: str, timeout: Optional[float] = None):
        """Acquire lock for a resource"""
        lock = self._locks[resource_id]
        holder_id = str(uuid.uuid4())
        
        try:
            # Try to acquire with timeout
            if timeout:
                try:
                    await asyncio.wait_for(lock.acquire(), timeout=timeout)
                except asyncio.TimeoutError:
                    raise TimeoutError(f"Failed to acquire lock for {resource_id} within {timeout}s")
            else:
                await lock.acquire()
            
            self._lock_holders[resource_id].add(holder_id)
            self._lock_timeouts[holder_id] = time.time()
            log_info(f"Lock acquired for {resource_id} by {holder_id[:8]}")
            
            yield holder_id
            
        finally:
            if lock.locked():
                lock.release()
            self._lock_holders[resource_id].discard(holder_id)
            self._lock_timeouts.pop(holder_id, None)
            log_info(f"Lock released for {resource_id} by {holder_id[:8]}")
    
    def get_lock_stats(self) -> Dict[str, Any]:
        """Get statistics about locks"""
        stats = {}
        for resource_id, lock in self._locks.items():
            stats[resource_id] = {
                'locked': lock.locked(),
                'holders': len(self._lock_holders[resource_id]),
                'waiting': getattr(lock, '_waiters', [])
            }
        return stats


class ThreadLockManager:
    """Manages thread locks for resources"""
    
    def __init__(self):
        self._locks = defaultdict(threading.RLock)
        self._lock_counts = defaultdict(int)
    
    @contextmanager
    def acquire(self, resource_id: str, timeout: Optional[float] = None):
        """Acquire lock for a resource"""
        lock = self._locks[resource_id]
        
        acquired = lock.acquire(timeout=timeout or -1)
        if not acquired:
            raise TimeoutError(f"Failed to acquire lock for {resource_id}")
        
        self._lock_counts[resource_id] += 1
        try:
            yield
        finally:
            self._lock_counts[resource_id] -= 1
            lock.release()


class SemaphoreManager:
    """Manages semaphores for rate limiting concurrent operations"""
    
    def __init__(self):
        self._semaphores = {}
        self._default_limits = {
            'api_calls': 10,
            'file_operations': 5,
            'database_queries': 20,
            'excel_generation': 3,
            'gmgn_api': 5  # Limited parallelism for GMGN API
        }
    
    def get_semaphore(self, resource_type: str, limit: Optional[int] = None) -> asyncio.Semaphore:
        """Get or create semaphore for resource type"""
        if resource_type not in self._semaphores:
            actual_limit = limit or self._default_limits.get(resource_type, 10)
            self._semaphores[resource_type] = asyncio.Semaphore(actual_limit)
            log_info(f"Created semaphore for {resource_type} with limit {actual_limit}")
        
        return self._semaphores[resource_type]
    
    @asynccontextmanager
    async def acquire(self, resource_type: str, limit: Optional[int] = None):
        """Acquire semaphore permit"""
        sem = self.get_semaphore(resource_type, limit)
        
        start_wait = time.time()
        async with sem:
            wait_time = time.time() - start_wait
            if wait_time > 0.1:
                log_info(f"Waited {wait_time:.2f}s for {resource_type} semaphore")
            yield


class TaskCoordinator:
    """Coordinates async tasks to prevent race conditions"""
    
    def __init__(self):
        self._running_tasks: Dict[str, Set[asyncio.Task]] = defaultdict(set)
        self._task_results = {}
        self._result_locks = defaultdict(asyncio.Lock)
    
    async def run_once(self, task_id: str, coro_func: Callable, *args, **kwargs) -> Any:
        """Run a task only once, return cached result if already running/completed"""
        
        # Check if result already exists
        if task_id in self._task_results:
            log_info(f"Returning cached result for task {task_id}")
            return self._task_results[task_id]
        
        # Check if task is already running
        async with self._result_locks[task_id]:
            # Double-check after acquiring lock
            if task_id in self._task_results:
                return self._task_results[task_id]
            
            # Check running tasks
            running = self._running_tasks.get(task_id)
            if running:
                # Wait for the running task
                log_info(f"Waiting for already running task {task_id}")
                for task in running:
                    if not task.done():
                        try:
                            result = await task
                            return result
                        except Exception as e:
                            log_error(f"Running task {task_id} failed: {e}")
                            raise
            
            # Create and run new task
            log_info(f"Starting new task {task_id}")
            task = asyncio.create_task(self._run_task(task_id, coro_func, *args, **kwargs))
            self._running_tasks[task_id].add(task)
            
            try:
                result = await task
                return result
            finally:
                self._running_tasks[task_id].discard(task)
                if not self._running_tasks[task_id]:
                    del self._running_tasks[task_id]
    
    async def _run_task(self, task_id: str, coro_func: Callable, *args, **kwargs) -> Any:
        """Execute the actual task"""
        try:
            result = await coro_func(*args, **kwargs)
            self._task_results[task_id] = result
            return result
        except Exception as e:
            log_error(f"Task {task_id} failed: {e}")
            raise
    
    def clear_cache(self, task_id: Optional[str] = None):
        """Clear cached results"""
        if task_id:
            self._task_results.pop(task_id, None)
        else:
            self._task_results.clear()


class ConcurrencyLimiter:
    """Limits concurrent execution of functions"""
    
    def __init__(self, max_concurrent: int = 10):
        self.max_concurrent = max_concurrent
        self._current = 0
        self._lock = threading.Lock()
        self._condition = threading.Condition(self._lock)
    
    @contextmanager
    def limit(self):
        """Context manager to limit concurrent execution"""
        with self._lock:
            while self._current >= self.max_concurrent:
                self._condition.wait()
            self._current += 1
        
        try:
            yield
        finally:
            with self._lock:
                self._current -= 1
                self._condition.notify()


# Global instances
async_lock_manager = AsyncLockManager()
thread_lock_manager = ThreadLockManager()
semaphore_manager = SemaphoreManager()
task_coordinator = TaskCoordinator()


# Decorators for concurrency control
def synchronized(lock_id: Optional[str] = None):
    """Decorator to synchronize function execution"""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                resource_id = lock_id or f"{func.__module__}.{func.__name__}"
                async with async_lock_manager.acquire(resource_id):
                    return await func(*args, **kwargs)
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                resource_id = lock_id or f"{func.__module__}.{func.__name__}"
                with thread_lock_manager.acquire(resource_id):
                    return func(*args, **kwargs)
            return sync_wrapper
    return decorator


def limit_concurrent(max_concurrent: int = 5, resource_type: Optional[str] = None):
    """Decorator to limit concurrent executions"""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                res_type = resource_type or func.__name__
                async with semaphore_manager.acquire(res_type, limit=max_concurrent):
                    return await func(*args, **kwargs)
            return async_wrapper
        else:
            limiter = ConcurrencyLimiter(max_concurrent)
            def sync_wrapper(*args, **kwargs):
                with limiter.limit():
                    return func(*args, **kwargs)
            return sync_wrapper
    return decorator


def run_once(cache_key: Optional[str] = None):
    """Decorator to ensure async function runs only once per cache key"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Generate cache key if not provided
            if cache_key:
                task_id = cache_key
            else:
                # Create key from function name and args
                task_id = f"{func.__name__}:{str(args)}:{str(kwargs)}"
            
            return await task_coordinator.run_once(task_id, func, *args, **kwargs)
        return wrapper
    return decorator