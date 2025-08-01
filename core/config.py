"""
Configuration management for WHAD
Centralized configuration with environment-based settings
"""

import os
import random
import ssl
import certifi
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from pathlib import Path

# SSL Configuration
os.environ['SSL_CERT_FILE'] = certifi.where()


@dataclass
class APIConfig:
    """API configuration settings"""
    base_url: str = "https://gmgn.ai"
    timeout: int = 30
    max_retries: int = 3
    rate_limit_delay: float = 0.8
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    # GMGN-specific retry configuration
    gmgn_max_retries: int = 5
    gmgn_retry_delay: float = 2.0
    gmgn_aggressive_retry: bool = True
    gmgn_retry_on_403: bool = True
    gmgn_final_retry_limit: int = 10


@dataclass
class ExcelConfig:
    """Excel export configuration"""
    max_file_size_mb: int = 25
    default_filename_prefix: str = "whad_analysis"
    temp_directory: str = "temp_excel_files"


# Discord configuration removed - no longer needed for web interface


@dataclass
class LoggingConfig:
    """Logging configuration"""
    level: str = "INFO"
    verbose: bool = False
    log_file: Optional[str] = None
    max_log_size_mb: int = 50
    backup_count: int = 5


@dataclass
class WebhookConfig:
    """Webhook configuration"""
    config_file: str = "webhook_config.json"
    max_retries: int = 3
    timeout: int = 30


@dataclass
class WalletScanConfig:
    """Wallet scanning configuration"""
    max_fetch_workers: int = 10
    delay_between_pages: float = 0.8
    verbose_analysis: bool = False
    save_scanned_wallets: bool = True
    user_wallets_directory: str = "user_wallets_scanned"


class WHADConfig:
    """Main configuration class for WHAD application"""
    
    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file
        self._load_config()
    
    def _load_config(self):
        """Load configuration from file and environment"""
        # Initialize with defaults
        self.api = APIConfig()
        self.excel = ExcelConfig()
        self.logging = LoggingConfig()
        self.webhook = WebhookConfig()
        self.wallet_scan = WalletScanConfig()
        
        # Load from environment variables
        self._load_from_env()
        
        # Load from config file if specified
        if self.config_file and os.path.exists(self.config_file):
            self._load_from_file()
    
    def _load_from_env(self):
        """Load configuration from environment variables"""
        # API settings
        if os.getenv("WHAD_API_TIMEOUT"):
            self.api.timeout = int(os.getenv("WHAD_API_TIMEOUT"))
        if os.getenv("WHAD_MAX_RETRIES"):
            self.api.max_retries = int(os.getenv("WHAD_MAX_RETRIES"))
        
        # GMGN-specific retry settings
        if os.getenv("GMGN_MAX_RETRIES"):
            self.api.gmgn_max_retries = int(os.getenv("GMGN_MAX_RETRIES"))
        if os.getenv("GMGN_RETRY_DELAY"):
            self.api.gmgn_retry_delay = float(os.getenv("GMGN_RETRY_DELAY"))
        if os.getenv("GMGN_AGGRESSIVE_RETRY"):
            self.api.gmgn_aggressive_retry = os.getenv("GMGN_AGGRESSIVE_RETRY").lower() in ['true', '1', 'yes']
        if os.getenv("GMGN_RETRY_ON_403"):
            self.api.gmgn_retry_on_403 = os.getenv("GMGN_RETRY_ON_403").lower() in ['true', '1', 'yes']
        if os.getenv("GMGN_FINAL_RETRY_LIMIT"):
            self.api.gmgn_final_retry_limit = int(os.getenv("GMGN_FINAL_RETRY_LIMIT"))
        
        # Excel settings - Discord attachment removed
        # Discord-specific excel attachment removed
        
        # Logging settings
        if os.getenv("WHAD_LOG_LEVEL"):
            self.logging.level = os.getenv("WHAD_LOG_LEVEL")
        if os.getenv("WHAD_VERBOSE"):
            self.logging.verbose = os.getenv("WHAD_VERBOSE").lower() == "true"
        
        # Wallet scanning settings
        if os.getenv("WHAD_MAX_WORKERS"):
            self.wallet_scan.max_fetch_workers = int(os.getenv("WHAD_MAX_WORKERS"))
        if os.getenv("WHAD_VERBOSE_ANALYSIS"):
            self.wallet_scan.verbose_analysis = os.getenv("WHAD_VERBOSE_ANALYSIS").lower() == "true"
    
    def _load_from_file(self):
        """Load configuration from JSON file"""
        try:
            import json
            with open(self.config_file, 'r') as f:
                config_data = json.load(f)
            
            # Update configurations based on file data
            if 'api' in config_data:
                for key, value in config_data['api'].items():
                    if hasattr(self.api, key):
                        setattr(self.api, key, value)
            
            if 'excel' in config_data:
                for key, value in config_data['excel'].items():
                    if hasattr(self.excel, key):
                        setattr(self.excel, key, value)
            
            # Similar for other config sections...
            
        except Exception as e:
            print(f"Warning: Could not load config file {self.config_file}: {e}")
    
    def get_headers(self, session_type: str = "fetcher") -> Dict[str, str]:
        """Get headers for API requests"""
        headers = {
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": f"{self.api.base_url}/",
            "Origin": self.api.base_url,
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
            "User-Agent": self.api.user_agent
        }
        return headers
    
    def get_base_params(self, session_type: str = "fetcher") -> Dict[str, str]:
        """Get base parameters for API requests"""
        device_id = self.generate_device_id()
        return {
            "device_id": device_id,
            "client_id": "gmgn_web_2025.0413.163956",
            "from_app": "gmgn",
            "app_ver": "2025.0413.163956",
            "tz_name": "Asia/Calcutta",
            "tz_offset": "19800",
            "app_lang": "en",
            "limit": "50"
        }
    
    def generate_device_id(self) -> str:
        """Generate a random device ID"""
        return f"{random.randint(1000000, 9999999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(100000000000, 999999999999)}"
    
    def ensure_directories(self):
        """Ensure required directories exist"""
        directories = [
            self.excel.temp_directory,
            self.wallet_scan.user_wallets_directory
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return {
            'api': self.api.__dict__,
            'excel': self.excel.__dict__,
            'logging': self.logging.__dict__,
            'webhook': self.webhook.__dict__,
            'wallet_scan': self.wallet_scan.__dict__
        }


# Global configuration instance (will be lazily initialized)
config = None

# Excel styling constants
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side

EXCEL_STYLES = {
    'header_fill': PatternFill(start_color="7FB3D5", end_color="7FB3D5", fill_type="solid"),
    'subheader_fill': PatternFill(start_color="85C1E9", end_color="85C1E9", fill_type="solid"),
    'green_fill_light': PatternFill(start_color="E8F8F5", end_color="E8F8F5", fill_type="solid"),
    'green_fill_medium': PatternFill(start_color="D5F5E3", end_color="D5F5E3", fill_type="solid"),
    'green_fill_strong': PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"),
    'red_fill_light': PatternFill(start_color="FFEBEE", end_color="FFEBEE", fill_type="solid"),
    'red_fill_medium': PatternFill(start_color="FADBD8", end_color="FADBD8", fill_type="solid"),
    'red_fill_strong': PatternFill(start_color="FFCDD2", end_color="FFCDD2", fill_type="solid"),
    'yellow_fill_light': PatternFill(start_color="FEF9E7", end_color="FEF9E7", fill_type="solid"),
    'yellow_fill_bright': PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"),
    'orange_fill_light': PatternFill(start_color="FDEBD0", end_color="FDEBD0", fill_type="solid"),
    'row_fill_even': PatternFill(start_color="F8F9FA", end_color="F8F9FA", fill_type="solid"),
    'row_fill_odd': PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid"),
}

EXCEL_FONTS = {
    'white_bold_default': Font(name='Calibri', size=11, bold=True, color="FFFFFF"),
    'white_bold_large': Font(name='Calibri', size=12, bold=True, color="FFFFFF"),
    'dark_bold_default': Font(name='Calibri', size=11, bold=True, color="2C3E50"),
    'black_normal_default': Font(name='Calibri', size=11, bold=False, color="000000"),
    'black_bold_default': Font(name='Calibri', size=11, bold=True, color="000000"),
    'green_bold_dark': Font(name='Calibri', size=11, bold=True, color="006100"),
    'red_bold_dark': Font(name='Calibri', size=11, bold=True, color="9C0006"),
    'orange_bold_dark': Font(name='Calibri', size=11, bold=True, color="9C5700"),
}

EXCEL_ALIGNMENTS = {
    'center_center_wrap': Alignment(horizontal="center", vertical="center", wrap_text=True),
    'left_center_wrap': Alignment(horizontal="left", vertical="center", wrap_text=True),
    'right_center_nowrap': Alignment(horizontal="right", vertical="center", wrap_text=False),
    'center_center_nowrap': Alignment(horizontal="center", vertical="center", wrap_text=False),
    'left_center_nowrap': Alignment(horizontal="left", vertical="center", wrap_text=False),
}

EXCEL_BORDERS = {
    'thin_all_sides': Border(
        left=Side(style='thin', color="D0D0D0"),
        right=Side(style='thin', color="D0D0D0"),
        top=Side(style='thin', color="D0D0D0"),
        bottom=Side(style='thin', color="D0D0D0")
    ),
}

# API endpoint configurations (using default base URL)
BASE_API_URL = "https://gmgn.ai"
TOKEN_ENDPOINTS = [
    f"{BASE_API_URL}/defi/quotation/v1/rank/sol/swaps/1h",
    f"{BASE_API_URL}/defi/quotation/v1/rank/sol/swaps/6h",
    f"{BASE_API_URL}/defi/quotation/v1/rank/sol/swaps/24h",
    f"{BASE_API_URL}/defi/quotation/v1/rank/sol/swaps/1m"
]

TRADER_URL_TEMPLATE = f"{BASE_API_URL}/vas/api/v1/token_traders/sol/{{contract_address}}"
HOLDER_URL_TEMPLATE = f"{BASE_API_URL}/vas/api/v1/token_holders/sol/{{contract_address}}"

# Validation rules for common input types
INPUT_VALIDATION_RULES = {
    'wallet_analysis': {
        'wallet_address': {'type': 'wallet_address', 'required': True},
        'time_period': {'type': 'time_period', 'required': True},
    },
    'webhook_config': {
        'name': {'type': 'string', 'required': True, 'max_length': 100},
        'webhook_url': {'type': 'webhook_url', 'required': True},
        'enabled': {'type': 'boolean', 'required': False},
    },
    'filter_config': {
        'copyability_score': {'type': 'numeric', 'min': 0, 'max': 100},
        'winrate': {'type': 'numeric', 'min': 0, 'max': 100},
        'total_tokens_traded': {'type': 'numeric', 'min': 0},
        'overall_roi': {'type': 'numeric'},
        'median_trade_roi': {'type': 'numeric'},
        'total_realized_pnl_usd': {'type': 'numeric'},
        'median_market_cap': {'type': 'numeric', 'min': 0},
        'last_trade_hours_ago': {'type': 'numeric', 'min': 0},
    }
}

def get_config() -> WHADConfig:
    """Get the global configuration instance"""
    global config
    if config is None:
        config = WHADConfig()
    return config

def update_config(**kwargs):
    """Update configuration values"""
    for key, value in kwargs.items():
        if hasattr(config, key):
            setattr(config, key, value)
        else:
            print(f"Warning: Unknown configuration key: {key}")

def reset_config():
    """Reset configuration to defaults"""
    global config
    config = WHADConfig() 