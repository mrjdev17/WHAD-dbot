"""
Memory Management Service
Handles cleanup, resource management, and memory leak prevention
"""
import gc
import os
import time
import threading
import weakref
import psutil
from typing import Dict, List, Any, Optional, Callable
from collections import defaultdict
from datetime import datetime, timedelta
import traceback

from legacy_whad import log_info, log_warn, log_error


class ResourceManager:
    """Manages resources and ensures cleanup"""
    
    def __init__(self):
        self._resources = weakref.WeakValueDictionary()
        self._cleanup_tasks = []
        self._file_cleanup_queue = []
        self._cleanup_thread = None
        self._shutdown = False
        self._start_cleanup_thread()
    
    def _start_cleanup_thread(self):
        """Start background cleanup thread"""
        self._cleanup_thread = threading.Thread(target=self._cleanup_worker, daemon=True)
        self._cleanup_thread.start()
    
    def _cleanup_worker(self):
        """Background worker for cleanup tasks"""
        while not self._shutdown:
            try:
                # Process file cleanup queue
                current_time = time.time()
                files_to_delete = []
                
                for file_info in self._file_cleanup_queue[:]:
                    if current_time >= file_info['delete_time']:
                        files_to_delete.append(file_info)
                        self._file_cleanup_queue.remove(file_info)
                
                for file_info in files_to_delete:
                    try:
                        if os.path.exists(file_info['path']):
                            os.remove(file_info['path'])
                            log_info(f"✓ Cleaned up file: {file_info['path']}")
                    except Exception as e:
                        log_warn(f"Failed to delete file {file_info['path']}: {e}")
                
                # Run garbage collection periodically
                gc.collect()
                
                # Sleep for a bit
                time.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                log_error(f"Cleanup worker error: {e}")
                time.sleep(60)  # Wait longer on error
    
    def register_resource(self, resource_id: str, resource: Any):
        """Register a resource for tracking"""
        self._resources[resource_id] = resource
    
    def schedule_file_cleanup(self, file_path: str, delay_seconds: int = 1800):
        """Schedule a file for deletion after delay"""
        delete_time = time.time() + delay_seconds
        self._file_cleanup_queue.append({
            'path': file_path,
            'delete_time': delete_time,
            'scheduled_at': time.time()
        })
        log_info(f"Scheduled {file_path} for deletion in {delay_seconds}s")
    
    def cleanup_old_files(self, directory: str, max_age_hours: int = 24):
        """Clean up old files in a directory"""
        if not os.path.exists(directory):
            return
        
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        cleaned_count = 0
        
        try:
            for filename in os.listdir(directory):
                file_path = os.path.join(directory, filename)
                if os.path.isfile(file_path):
                    file_age = current_time - os.path.getmtime(file_path)
                    if file_age > max_age_seconds:
                        try:
                            os.remove(file_path)
                            cleaned_count += 1
                        except Exception as e:
                            log_warn(f"Failed to delete old file {file_path}: {e}")
            
            if cleaned_count > 0:
                log_info(f"Cleaned up {cleaned_count} old files from {directory}")
                
        except Exception as e:
            log_error(f"Error cleaning old files in {directory}: {e}")
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get current memory statistics"""
        try:
            process = psutil.Process()
            memory_info = process.memory_info()
            
            return {
                'rss_mb': memory_info.rss / 1024 / 1024,
                'vms_mb': memory_info.vms / 1024 / 1024,
                'percent': process.memory_percent(),
                'available_mb': psutil.virtual_memory().available / 1024 / 1024,
                'gc_stats': gc.get_stats(),
                'gc_count': gc.get_count(),
                'tracked_resources': len(self._resources),
                'pending_file_cleanups': len(self._file_cleanup_queue)
            }
        except Exception as e:
            log_error(f"Failed to get memory stats: {e}")
            return {}
    
    def force_cleanup(self):
        """Force garbage collection and cleanup"""
        log_info("Forcing cleanup...")
        
        # Clear caches
        self._resources.clear()
        
        # Force garbage collection
        collected = gc.collect()
        log_info(f"Garbage collection freed {collected} objects")
        
        # Clean temp files
        self.cleanup_old_files('temp_excel_files', max_age_hours=1)
        
        return collected
    
    def shutdown(self):
        """Shutdown cleanup thread"""
        self._shutdown = True
        if self._cleanup_thread:
            self._cleanup_thread.join(timeout=5)


class MemoryLeakDetector:
    """Detects potential memory leaks"""
    
    def __init__(self):
        self._object_counts = defaultdict(int)
        self._growth_history = []
        self._last_check = time.time()
    
    def check_memory_growth(self) -> Dict[str, Any]:
        """Check for memory growth patterns"""
        current_time = time.time()
        
        # Get current object counts by type
        current_counts = defaultdict(int)
        for obj in gc.get_objects():
            current_counts[type(obj).__name__] += 1
        
        # Calculate growth
        growth = {}
        for obj_type, count in current_counts.items():
            previous = self._object_counts.get(obj_type, 0)
            if count > previous:
                growth[obj_type] = count - previous
        
        # Update counts
        self._object_counts = current_counts
        
        # Track history
        memory_mb = psutil.Process().memory_info().rss / 1024 / 1024
        self._growth_history.append({
            'timestamp': current_time,
            'memory_mb': memory_mb,
            'total_objects': sum(current_counts.values()),
            'top_growth': dict(sorted(growth.items(), key=lambda x: x[1], reverse=True)[:10])
        })
        
        # Keep only recent history (last hour)
        cutoff_time = current_time - 3600
        self._growth_history = [h for h in self._growth_history if h['timestamp'] > cutoff_time]
        
        # Detect leaks
        potential_leaks = []
        if len(self._growth_history) > 10:
            # Check for consistent memory growth
            memory_values = [h['memory_mb'] for h in self._growth_history[-10:]]
            if all(memory_values[i] <= memory_values[i+1] for i in range(9)):
                growth_rate = (memory_values[-1] - memory_values[0]) / len(memory_values)
                if growth_rate > 1.0:  # Growing by >1MB per check
                    potential_leaks.append(f"Consistent memory growth: {growth_rate:.2f} MB/check")
        
        # Check for specific object growth
        for obj_type, count in current_counts.items():
            if count > 10000:  # Arbitrary threshold
                potential_leaks.append(f"High object count for {obj_type}: {count}")
        
        return {
            'current_memory_mb': memory_mb,
            'total_objects': sum(current_counts.values()),
            'top_types': dict(sorted(current_counts.items(), key=lambda x: x[1], reverse=True)[:20]),
            'recent_growth': growth,
            'potential_leaks': potential_leaks,
            'history_length': len(self._growth_history)
        }


class ContextManager:
    """Context manager for resource cleanup"""
    
    def __init__(self, cleanup_func: Callable):
        self.cleanup_func = cleanup_func
        self.resources = []
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        for resource in self.resources:
            try:
                if hasattr(resource, 'close'):
                    resource.close()
                elif hasattr(resource, 'cleanup'):
                    resource.cleanup()
            except Exception as e:
                log_warn(f"Failed to cleanup resource: {e}")
        
        if self.cleanup_func:
            try:
                self.cleanup_func()
            except Exception as e:
                log_warn(f"Cleanup function failed: {e}")
    
    def add_resource(self, resource):
        """Add a resource to be cleaned up"""
        self.resources.append(resource)


# Global instances
resource_manager = ResourceManager()
leak_detector = MemoryLeakDetector()


# Cleanup decorators
def with_cleanup(cleanup_func: Optional[Callable] = None):
    """Decorator to ensure cleanup after function execution"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            ctx = ContextManager(cleanup_func)
            try:
                with ctx:
                    return func(*args, **kwargs)
            finally:
                # Additional cleanup
                if gc.isenabled():
                    gc.collect(0)  # Collect youngest generation
        return wrapper
    return decorator


def track_memory(func):
    """Decorator to track memory usage of a function"""
    def wrapper(*args, **kwargs):
        # Before
        gc.collect()
        process = psutil.Process()
        mem_before = process.memory_info().rss / 1024 / 1024
        
        # Execute
        start_time = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start_time
        
        # After
        gc.collect()
        mem_after = process.memory_info().rss / 1024 / 1024
        mem_diff = mem_after - mem_before
        
        if mem_diff > 10:  # Log if >10MB growth
            log_warn(f"{func.__name__} memory growth: {mem_diff:.2f} MB (elapsed: {elapsed:.2f}s)")
        
        return result
    return wrapper