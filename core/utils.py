"""
WHAD Utilities - Common utility functions
"""

import asyncio
import re
import os
import ssl
import certifi
from typing import Any, Union

# Set SSL certificate path
os.environ['SSL_CERT_FILE'] = certifi.where()

# --- JSON Parsing Configuration ---
try:
    import orjson
    USE_ORJSON = True
    
    def parse_json(data: Union[str, bytes]) -> Any:
        """Parse JSON data using orjson for better performance"""
        return orjson.loads(data)
    
    def dumps_json(data: Any) -> str:
        """Serialize data to JSON using orjson"""
        return orjson.dumps(data).decode('utf-8')
        
except ImportError:
    import json as default_json
    USE_ORJSON = False
    
    def parse_json(data: Union[str, bytes]) -> Any:
        """Parse JSON data using standard library"""
        return default_json.loads(data)
    
    def dumps_json(data: Any) -> str:
        """Serialize data to JSON using standard library"""
        return default_json.dumps(data)

# --- String Utilities ---
def sanitize_username_for_filename(username: str) -> str:
    """
    Sanitize username for safe file operations
    
    Args:
        username: Raw username string
        
    Returns:
        Sanitized filename-safe string
    """
    if not username:
        return "unknown_user"
    
    # Replace or remove invalid filename characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', username)
    sanitized = re.sub(r'[^\w\-_.]', '_', sanitized)
    sanitized = sanitized.strip('._')
    
    # Ensure it's not empty after sanitization
    if not sanitized:
        return "unknown_user"
    
    # Limit length to avoid filesystem issues
    return sanitized[:50]

def format_currency(value: float, precision: int = 2) -> str:
    """Format currency values with proper commas and symbols"""
    if value is None:
        return "N/A"
    
    if abs(value) >= 1_000_000:
        return f"${value/1_000_000:.{precision}f}M"
    elif abs(value) >= 1_000:
        return f"${value/1_000:.{precision}f}K"
    else:
        return f"${value:,.{precision}f}"

def format_percentage(value: float, precision: int = 2) -> str:
    """Format percentage values"""
    if value is None:
        return "N/A"
    
    if value == float('inf'):
        return "∞%"
    elif value == float('-inf'):
        return "-∞%"
    else:
        return f"{value:.{precision}f}%"

def format_time_ago(minutes: float) -> str:
    """Convert minutes to human-readable time format"""
    if minutes is None or minutes < 0:
        return "N/A"
    
    if minutes < 60:
        return f"{int(minutes)}m"
    elif minutes < 1440:  # Less than 24 hours
        hours = int(minutes / 60)
        mins = int(minutes % 60)
        return f"{hours}h {mins}m" if mins > 0 else f"{hours}h"
    else:  # Days
        days = int(minutes / 1440)
        hours = int((minutes % 1440) / 60)
        return f"{days}d {hours}h" if hours > 0 else f"{days}d"

def truncate_address(address: str, start_len: int = 4, end_len: int = 4) -> str:
    """Truncate wallet address for display"""
    if not address or len(address) <= start_len + end_len:
        return address
    
    return f"{address[:start_len]}...{address[-end_len:]}"

# --- Async Utilities ---
async def run_blocking(func, *args, **kwargs):
    """Run blocking function in executor to avoid blocking async loop"""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, func, *args, **kwargs)

# --- File Utilities ---
def ensure_directory(directory_path: str) -> None:
    """Ensure directory exists, create if it doesn't"""
    if not os.path.exists(directory_path):
        os.makedirs(directory_path, exist_ok=True)

def safe_filename(filename: str) -> str:
    """Make filename safe for all operating systems"""
    # Remove or replace invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    filename = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', filename)  # Remove control characters
    
    # Remove leading/trailing dots and spaces
    filename = filename.strip('. ')
    
    # Ensure it's not empty
    if not filename:
        filename = "unnamed"
    
    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255-len(ext)] + ext
    
    return filename

# --- Math Utilities ---
def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safe division that handles zero division"""
    if denominator == 0 or denominator is None:
        return default
    
    try:
        result = numerator / denominator
        if result == float('inf') or result == float('-inf'):
            return default
        return result
    except (TypeError, ZeroDivisionError):
        return default

def safe_percentage(value: float, total: float) -> float:
    """Calculate percentage safely"""
    if total == 0 or total is None or value is None:
        return 0.0
    
    return (value / total) * 100

def clamp(value: float, min_val: float, max_val: float) -> float:
    """Clamp value between min and max"""
    return max(min_val, min(max_val, value))

# --- Validation Utilities ---
def is_valid_solana_address(address: str) -> bool:
    """Basic Solana address validation"""
    if not address or not isinstance(address, str):
        return False
    
    # Solana addresses are typically 32-44 characters of base58
    if len(address) < 32 or len(address) > 44:
        return False
    
    # Check for valid base58 characters
    valid_chars = set('123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz')
    return all(c in valid_chars for c in address)

def is_valid_time_period(period: str) -> bool:
    """Validate time period format"""
    if not period or not isinstance(period, str):
        return False
    
    valid_periods = {'7d', '14d', '30d'}
    return period.lower() in valid_periods

# --- Data Processing Utilities ---
def flatten_dict(d: dict, parent_key: str = '', sep: str = '_') -> dict:
    """Flatten nested dictionary"""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def filter_none_values(d: dict) -> dict:
    """Remove None values from dictionary"""
    return {k: v for k, v in d.items() if v is not None}

def merge_dicts(*dicts) -> dict:
    """Merge multiple dictionaries"""
    result = {}
    for d in dicts:
        if isinstance(d, dict):
            result.update(d)
    return result 