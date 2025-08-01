"""
Proxy configuration for enhanced GMGN API bypass
"""
import os
import json
from typing import List, Dict, Optional
from pathlib import Path


class ProxyConfig:
    """Manages proxy configuration for API requests"""
    
    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file or os.environ.get('PROXY_CONFIG_FILE', 'proxy_config.json')
        self.proxies = []
        self._load_config()
    
    def _load_config(self):
        """Load proxy configuration from file or environment"""
        # Try loading from file
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    self.proxies = config.get('proxies', [])
                    return
            except Exception as e:
                print(f"Error loading proxy config from file: {e}")
        
        # Try loading from environment variables
        self._load_from_env()
    
    def _load_from_env(self):
        """Load proxy configuration from environment variables"""
        # Format: PROXY_1=http://user:pass@proxy1.com:8080
        #         PROXY_2=http://user:pass@proxy2.com:8080
        proxy_list = []
        
        for i in range(1, 11):  # Support up to 10 proxies
            proxy_url = os.environ.get(f'PROXY_{i}')
            if proxy_url:
                proxy_dict = {
                    'http': proxy_url,
                    'https': proxy_url
                }
                proxy_list.append(proxy_dict)
        
        # Also check for comma-separated list
        proxy_urls = os.environ.get('PROXY_URLS', '').split(',')
        for url in proxy_urls:
            url = url.strip()
            if url:
                proxy_dict = {
                    'http': url,
                    'https': url
                }
                proxy_list.append(proxy_dict)
        
        self.proxies = proxy_list
    
    def get_proxies(self) -> List[Dict[str, str]]:
        """Get list of proxy configurations"""
        return self.proxies
    
    def add_proxy(self, proxy_url: str):
        """Add a proxy to the configuration"""
        proxy_dict = {
            'http': proxy_url,
            'https': proxy_url
        }
        self.proxies.append(proxy_dict)
    
    def save_config(self):
        """Save current configuration to file"""
        config = {
            'proxies': self.proxies
        }
        
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=2)
    
    @staticmethod
    def create_sample_config(filename: str = 'proxy_config.sample.json'):
        """Create a sample proxy configuration file"""
        sample_config = {
            "proxies": [
                {
                    "http": "http://username:password@proxy1.example.com:8080",
                    "https": "http://username:password@proxy1.example.com:8080"
                },
                {
                    "http": "http://username:password@proxy2.example.com:8080",
                    "https": "http://username:password@proxy2.example.com:8080"
                },
                {
                    "http": "socks5://username:password@proxy3.example.com:1080",
                    "https": "socks5://username:password@proxy3.example.com:1080"
                }
            ],
            "rotation_strategy": "round_robin",
            "health_check_interval": 300,
            "max_failures": 3
        }
        
        with open(filename, 'w') as f:
            json.dump(sample_config, f, indent=2)
        
        print(f"Sample proxy configuration created: {filename}")


# Singleton instance
_proxy_config = None

def get_proxy_config() -> ProxyConfig:
    """Get global proxy configuration instance"""
    global _proxy_config
    if _proxy_config is None:
        _proxy_config = ProxyConfig()
    return _proxy_config