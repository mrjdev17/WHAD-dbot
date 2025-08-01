"""
Structured logging configuration for WHAD
Provides centralized logging with proper formatting and levels
"""

import logging
import sys
from typing import Any, Dict, Optional
from datetime import datetime
from colorama import Fore, Style, init

init(autoreset=True)

# Log level constants
LOG_LEVEL_INFO = Fore.GREEN
LOG_LEVEL_DEBUG = Fore.CYAN
LOG_LEVEL_VERBOSE = Fore.LIGHTBLACK_EX
LOG_LEVEL_WARN = Fore.YELLOW
LOG_LEVEL_ERROR = Fore.RED
LOG_LEVEL_SUCCESS = Fore.GREEN
LOG_LEVEL_FILTER_PASS = Fore.GREEN
LOG_LEVEL_FILTER_FAIL = Fore.RED
LOG_BRIGHT = Style.BRIGHT
LOG_RESET = Style.RESET_ALL

class StructuredLogger:
    """Enhanced logger with structured logging capabilities"""
    
    def __init__(self, name: str = "WHAD", verbose: bool = False):
        self.name = name
        self.verbose_enabled = verbose
        self.quiet_mode = True  # Enable clean output by default
        self._setup_logger()
    
    def _setup_logger(self):
        """Setup the logger with proper formatting"""
        self.logger = logging.getLogger(self.name)
        if not self.logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
        self.logger.setLevel(logging.DEBUG if self.verbose_enabled else logging.WARNING)  # Only warnings and above to file
    
    def info(self, message: str, **kwargs):
        """Log info message with optional structured data"""
        self._log_with_color(LOG_LEVEL_INFO, "INFO", message, **kwargs)
        
    def debug(self, message: str, **kwargs):
        """Log debug message with optional structured data"""
        if self.verbose_enabled:
            self._log_with_color(LOG_LEVEL_DEBUG, "DEBUG", message, **kwargs)
    
    def verbose(self, message: str, **kwargs):
        """Log verbose message with optional structured data"""
        if self.verbose_enabled:
            self._log_with_color(LOG_LEVEL_VERBOSE, "VERBOSE", message, **kwargs)
    
    def warn(self, message: str, **kwargs):
        """Log warning message with optional structured data"""
        self._log_with_color(LOG_LEVEL_WARN, "WARN", message, **kwargs)
        
    def error(self, message: str, error: Optional[Exception] = None, **kwargs):
        """Log error message with optional exception and structured data"""
        if error:
            kwargs['error_type'] = type(error).__name__
            kwargs['error_message'] = str(error)
        self._log_with_color(LOG_LEVEL_ERROR, "ERROR", message, **kwargs)
        
    def success(self, message: str, **kwargs):
        """Log success message with optional structured data"""
        self._log_with_color(LOG_LEVEL_SUCCESS, "SUCCESS", message, **kwargs)
        
    def filter_pass(self, message: str, **kwargs):
        """Log filter pass message"""
        self._log_with_color(LOG_LEVEL_FILTER_PASS, "FILTER_PASS", message, **kwargs)
        
    def filter_fail(self, message: str, **kwargs):
        """Log filter fail message"""
        self._log_with_color(LOG_LEVEL_FILTER_FAIL, "FILTER_FAIL", message, **kwargs)
    
    def _log_with_color(self, color: str, level: str, message: str, **kwargs):
        """Internal method to log with color and structured data"""
        # Only show console output for important messages in quiet mode
        if self.quiet_mode and level in ["VERBOSE", "DEBUG"]:
            return
            
        # Clean formatting for console
        if level == "INFO":
            emoji = "✓"
        elif level == "SUCCESS":
            emoji = "🎉"
        elif level == "WARN":
            emoji = "⚠️ "
        elif level == "ERROR":
            emoji = "❌"
        elif level == "DEBUG":
            emoji = "🔧"
        else:
            emoji = "📝"
            
        # Clean console output without timestamps for user-facing messages
        if self.quiet_mode:
            if kwargs:
                key_data = " | ".join([f"{k}={v}" for k, v in kwargs.items() if k in ["wallet", "score", "error_type"]])
                if key_data:
                    print(f"{color}{emoji} {message} | {key_data}{LOG_RESET}")
                else:
                    print(f"{color}{emoji} {message}{LOG_RESET}")
            else:
                print(f"{color}{emoji} {message}{LOG_RESET}")
        else:
            # Verbose mode with full structured data
            structured_data = ""
            if kwargs:
                structured_data = " | " + " | ".join([f"{k}={v}" for k, v in kwargs.items()])
            colored_message = f"{color}{LOG_BRIGHT}[{level}] {message}{structured_data}{LOG_RESET}"
            print(colored_message)
        
        # Log to file only for warnings and errors
        if level in ["WARN", "ERROR"]:
            getattr(self.logger, level.lower(), self.logger.info)(f"{message} | " + " | ".join([f"{k}={v}" for k, v in kwargs.items()]))

# Global logger instance
logger = StructuredLogger()

# Convenience functions for backward compatibility
def log_info(message: str, **kwargs):
    logger.info(message, **kwargs)

def log_debug(message: str, **kwargs):
    logger.debug(message, **kwargs)

def log_verbose(message: str, **kwargs):
    logger.verbose(message, **kwargs)

def log_warn(message: str, **kwargs):
    logger.warn(message, **kwargs)

def log_error(message: str, error: Optional[Exception] = None, **kwargs):
    logger.error(message, error=error, **kwargs)

def log_success(message: str, **kwargs):
    logger.success(message, **kwargs)

def log_filter_pass(message: str, **kwargs):
    logger.filter_pass(message, **kwargs)

def log_filter_fail(message: str, **kwargs):
    logger.filter_fail(message, **kwargs)

def set_verbose(verbose: bool):
    """Set global verbose logging"""
    global logger
    logger.verbose_enabled = verbose
    logger.quiet_mode = not verbose  # Disable quiet mode when verbose is enabled
    logger._setup_logger()

def set_quiet_mode(quiet: bool):
    """Set quiet mode for clean output"""
    global logger
    logger.quiet_mode = quiet 