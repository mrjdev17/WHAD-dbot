# GMGN API Cloudflare Bypass Enhancement Guide

## Overview

The GMGN API is protected by Cloudflare, which can result in frequent 403 errors. This guide explains the enhanced bypass mechanisms and how to integrate them.

## Current Issues

1. **403 Forbidden Errors**: Cloudflare blocks requests that appear automated
2. **Rate Limiting**: Too many requests trigger temporary blocks
3. **Session Persistence**: Cloudflare tracks and blocks persistent sessions
4. **Browser Detection**: Simple user agents are easily detected

## Enhanced Solution Components

### 1. Browser Impersonation (Enhanced)

The enhanced service uses multiple browser profiles via `curl_cffi`:

- Chrome versions: 116-120
- Firefox versions: 117, 120
- Safari versions: 17.0, 17.2.1
- Edge versions: 99, 101

Each profile has authentic TLS fingerprints that match real browsers.

### 2. Session Rotation

- Maintains a pool of sessions with different browser profiles
- Automatically rotates sessions after failures
- Resets sessions after 3 consecutive 403 errors
- Cookie persistence across successful requests

### 3. Dynamic Headers

- 11+ different user agent combinations
- Realistic header ordering
- Dynamic Accept-Language variations
- Randomized Sec-Ch-Ua headers for Chrome/Edge
- Optional DNT header inclusion

### 4. Adaptive Rate Limiting

- Starts with 0.5s delay between requests
- Increases delay on failures (1.5x for general, 2x for rate limits)
- Decreases delay on successful requests
- Jitter added to prevent thundering herd

### 5. Proxy Support (Optional)

Configure proxies via:

1. **Environment Variables**:
   ```bash
   export PROXY_1="http://user:pass@proxy1.com:8080"
   export PROXY_2="http://user:pass@proxy2.com:8080"
   # or
   export PROXY_URLS="http://proxy1.com:8080,http://proxy2.com:8080"
   ```

2. **Configuration File** (`proxy_config.json`):
   ```json
   {
     "proxies": [
       {
         "http": "http://user:pass@proxy1.com:8080",
         "https": "http://user:pass@proxy1.com:8080"
       }
     ]
   }
   ```

## Integration Steps

### Option 1: Replace Existing Service (Recommended for Testing)

1. Backup current service:
   ```bash
   cp services/gmgn_api_service.py services/gmgn_api_service_backup.py
   ```

2. Replace with enhanced version:
   ```bash
   cp services/gmgn_api_service_enhanced.py services/gmgn_api_service.py
   ```

3. Update imports in the enhanced file:
   ```python
   # Change this:
   from config.proxy_config import get_proxy_config
   
   # To this:
   from core.config import get_config
   ```

### Option 2: Gradual Migration

1. Import enhanced service in specific endpoints:
   ```python
   # In api/wallet.py or wherever needed
   from services.gmgn_api_service_enhanced import EnhancedGMGNAPIService
   
   # Use enhanced service for problematic requests
   enhanced_service = EnhancedGMGNAPIService()
   stats = await enhanced_service.fetch_wallet_stats(wallet_address)
   ```

2. Monitor success rates and gradually migrate all usage.

### Option 3: Configuration-Based Toggle

1. Add to environment:
   ```bash
   export USE_ENHANCED_GMGN_BYPASS=true
   ```

2. Modify service initialization:
   ```python
   # In services/gmgn_api_service.py
   if os.environ.get('USE_ENHANCED_GMGN_BYPASS'):
       from .gmgn_api_service_enhanced import EnhancedGMGNAPIService
       _gmgn_service = EnhancedGMGNAPIService()
   else:
       _gmgn_service = GMGNAPIService()
   ```

## Best Practices

1. **Start Without Proxies**: Test the enhanced browser impersonation first
2. **Monitor Rate Limits**: Watch logs for adaptive rate limiting behavior
3. **Rotate Proxies**: If using proxies, ensure they're high-quality residential IPs
4. **Session Health**: Monitor failed attempt counts in logs
5. **Gradual Rollout**: Test with a subset of requests first

## Troubleshooting

### Still Getting 403 Errors

1. **Check curl_cffi Installation**:
   ```bash
   pip install curl-cffi==0.6.2
   ```

2. **Verify Browser Profiles**:
   ```python
   # Test available profiles
   from curl_cffi.requests import BrowserType
   print(dir(BrowserType))
   ```

3. **Enable Debug Logging**:
   ```python
   import logging
   logging.getLogger('services.gmgn_api_service_enhanced').setLevel(logging.DEBUG)
   ```

### Rate Limiting Issues

1. **Increase Initial Delay**:
   ```python
   self.rate_limiter = AdaptiveRateLimiter(initial_delay=1.0)  # Start with 1s
   ```

2. **Reduce Concurrency**:
   ```python
   semaphore = asyncio.Semaphore(3)  # Reduce from 5 to 3
   ```

### Proxy Connection Issues

1. **Test Proxy Connectivity**:
   ```bash
   curl -x http://proxy:port https://api.ipify.org
   ```

2. **Use SOCKS5 for Better Success**:
   ```json
   {
     "http": "socks5://user:pass@proxy:1080",
     "https": "socks5://user:pass@proxy:1080"
   }
   ```

## Monitoring Success Rates

Add this to track bypass effectiveness:

```python
# In your service
class BypassMetrics:
    def __init__(self):
        self.total_requests = 0
        self.successful_requests = 0
        self.forbidden_errors = 0
        self.rate_limit_errors = 0
    
    def get_success_rate(self):
        if self.total_requests == 0:
            return 0
        return self.successful_requests / self.total_requests * 100
```

## Security Considerations

1. **Proxy Credentials**: Never commit proxy credentials to git
2. **Rate Limits**: Respect GMGN's rate limits to avoid permanent bans
3. **User Data**: The enhanced service maintains the same data privacy standards

## Next Steps

1. Test the enhanced service in a development environment
2. Monitor logs for 403 error patterns
3. Adjust configuration based on success rates
4. Consider implementing a fallback chain (enhanced → standard → mock data)
5. Set up monitoring for long-term success rate tracking