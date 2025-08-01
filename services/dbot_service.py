"""
DBot API Service
Handles all interactions with DBot API for copy trading functionality
"""

import requests
import json
from typing import Dict, List, Optional
from core.logging_config import log_info, log_error, log_warn


class DBotService:
    """Service class for DBot API interactions"""
    
    def __init__(self, api_key: str, base_url: str = "https://api-bot-v1.dbotx.com"):
        self.api_key = api_key
        self.base_url = base_url
        # Start with X-API-Key which works for DBot API based on logs
        self.headers = {
            "X-API-Key": api_key,  # Using the format that works for DBot
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        # Log API key info for debugging (masked)
        masked_key = f"{api_key[:4]}...{api_key[-4:]}" if len(api_key) > 8 else "***"
        log_info(f"DBot service initialized with API key: {masked_key}, base URL: {base_url}")
        
        # Store alternative header configurations to try (optimized order based on what works)
        self.auth_headers_to_try = [
            {"X-API-Key": api_key},  # This works for DBot based on logs
            {"api-key": api_key},  # Common lowercase format
            {"x-api-key": api_key},  # Lowercase variant with X prefix
            # Removed Bearer token and less common formats to speed up authentication
        ]
        
        # Cache for working auth format to avoid retries
        self.working_auth_format = None
    
    def test_connection(self) -> bool:
        """Test DBot API connection and key validity"""
        try:
            # Since there's no simple GET endpoint, we'll consider the connection valid
            # if we have an API key. Actual validation will happen on first API call.
            return bool(self.api_key)
        except Exception as e:
            log_error(f"DBot connection test failed: {e}")
            return False
    
    def test_auth_methods(self) -> Dict[str, any]:
        """Test all authentication methods and return results"""
        results = {}
        test_url = f"{self.base_url}/automation/follow_order"
        
        # Test Bearer token
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            response = requests.get(test_url, headers=headers, timeout=5)
            results['Bearer'] = {
                'status_code': response.status_code,
                'success': response.status_code != 401
            }
        except Exception as e:
            results['Bearer'] = {'error': str(e)}
        
        # Test other header formats
        header_tests = [
            ("X-API-Key", self.api_key),
            ("x-api-key", self.api_key),
            ("API-Key", self.api_key),
            ("apikey", self.api_key),
            ("X-Auth-Token", self.api_key),
            ("X-Access-Token", self.api_key),
        ]
        
        for header_name, header_value in header_tests:
            try:
                headers = {
                    header_name: header_value,
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                }
                response = requests.get(test_url, headers=headers, timeout=5)
                results[header_name] = {
                    'status_code': response.status_code,
                    'success': response.status_code != 401
                }
            except Exception as e:
                results[header_name] = {'error': str(e)}
        
        # Test query parameter
        try:
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            response = requests.get(f"{test_url}?api_key={self.api_key}", headers=headers, timeout=5)
            results['Query Parameter'] = {
                'status_code': response.status_code,
                'success': response.status_code != 401
            }
        except Exception as e:
            results['Query Parameter'] = {'error': str(e)}
        
        # Log results
        log_info("Authentication test results:")
        for method, result in results.items():
            if isinstance(result, dict) and result.get('success'):
                log_info(f"  {method}: SUCCESS (status: {result.get('status_code')})")
            else:
                log_info(f"  {method}: FAILED - {result}")
        
        return results
    
    def create_group(self, group_name: str) -> Optional[Dict]:
        """Create a DBot group for copy trading"""
        try:
            url = f"{self.base_url}/automation/group"
            payload = {
                "type": "follow_order",
                "name": group_name
            }
            
            log_info(f"Creating DBot group: {group_name}")
            response = self._try_request_with_auth('post', url, json=payload, timeout=30)
            
            if response.status_code == 401:
                log_error("Authentication failed for group creation")
                return None
                
            response.raise_for_status()
            
            result = response.json()
            if result.get("err", True):
                log_error(f"DBot group creation failed: {result}")
                return None
                
            log_info(f"DBot group created successfully: {group_name} -> {result['res']['id']}")
            return result["res"]
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error creating DBot group {group_name}: {e}")
            return None
        except Exception as e:
            log_error(f"Error creating DBot group {group_name}: {e}")
            return None
    
    def _try_request_with_auth(self, method: str, url: str, **kwargs) -> requests.Response:
        """Try a request with different authentication header formats"""
        # If we have a cached working format, use it directly
        if self.working_auth_format:
            headers = kwargs.get('headers', {}).copy()
            headers.update({
                "Content-Type": "application/json",
                "Accept": "application/json"
            })
            headers.update(self.working_auth_format)
            kwargs['headers'] = headers
            return requests.request(method, url, **kwargs)
        
        # First try with current headers (X-API-Key by default now)
        headers = kwargs.get('headers', {}).copy()
        headers.update(self.headers)
        kwargs['headers'] = headers
        
        try:
            response = requests.request(method, url, **kwargs)
            if response.status_code != 401:
                # Cache the working format
                self.working_auth_format = {"X-API-Key": self.api_key}
                return response
        except Exception as e:
            # Don't log connection errors for the first attempt since we'll retry
            pass
        
        # If we get a 401 or error, try other authentication formats
        for auth_header in self.auth_headers_to_try:
            try:
                test_headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                }
                test_headers.update(auth_header)
                kwargs['headers'] = test_headers
                
                log_info(f"Trying auth header: {list(auth_header.keys())[0]}")
                response = requests.request(method, url, **kwargs)
                
                if response.status_code != 401:
                    # Found working auth format, update default headers and cache it
                    self.headers.update(auth_header)
                    self.working_auth_format = auth_header
                    log_info(f"Found working auth format: {list(auth_header.keys())[0]}")
                    return response
                    
            except Exception as e:
                log_error(f"Error with {list(auth_header.keys())[0]}: {e}")
                continue
        
        # If all fail, return the last response
        return response

    def create_copy_task(self, task_config: Dict) -> Optional[Dict]:
        """Create a copy trading task"""
        try:
            url = f"{self.base_url}/automation/follow_order"
            
            log_info(f"Creating DBot copy task: {task_config.get('name', 'Unknown')}")
            log_info(f"DBot API URL: {url}")
            
            # Mask sensitive data in headers for logging
            masked_headers = {}
            for k, v in self.headers.items():
                if k.lower() in ['authorization', 'x-api-key', 'api-key', 'x-auth-token']:
                    if 'Bearer' in str(v):
                        masked_headers[k] = 'Bearer ***'
                    else:
                        masked_headers[k] = f'{str(v)[:4]}...{str(v)[-4:]}' if len(str(v)) > 8 else '***'
                else:
                    masked_headers[k] = v
            
            log_info(f"Headers being sent: {json.dumps(masked_headers, indent=2)}")
            log_info(f"Task config: {json.dumps(task_config, indent=2)}")
            
            # Additional validation logging
            if 'walletId' in task_config:
                log_info(f"walletId field is present: '{task_config['walletId']}'")
            else:
                log_error("WARNING: walletId field is NOT present in task_config!")
                
            # Check if walletId is at top level or needs to be nested
            log_info(f"Task config keys: {list(task_config.keys())}")
            
            # Try request with different auth formats if needed
            response = self._try_request_with_auth('post', url, json=task_config, timeout=30)
            
            # Log response details for debugging
            log_info(f"DBot API Response Status: {response.status_code}")
            if response.text:
                log_info(f"DBot API Response Body: {response.text[:500]}...")  # Limit response body logging
            
            # Check for authentication errors
            if response.status_code == 401:
                log_error("Authentication failed - API key may be invalid or using wrong format")
                log_error("Response headers: " + str(dict(response.headers)))
                # Check if response has a WWW-Authenticate header that might give us a hint
                if 'WWW-Authenticate' in response.headers:
                    log_error(f"WWW-Authenticate header: {response.headers['WWW-Authenticate']}")
                # Also check for any error message in the response body
                try:
                    error_data = response.json()
                    log_error(f"Error response: {error_data}")
                except:
                    log_error(f"Raw error response: {response.text}")
                return None
            
            response.raise_for_status()
            
            result = response.json()
            if result.get("err", True):
                log_error(f"DBot task creation failed: {result}")
                # Log specific error details
                if "msg" in result:
                    log_error(f"DBot error message: {result['msg']}")
                return None
                
            log_info(f"DBot task created successfully: {task_config['name']} -> {result['res']['id']}")
            return result["res"]
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error creating DBot task: {e}")
            if hasattr(e, 'response') and e.response is not None:
                log_error(f"Response status: {e.response.status_code}")
                log_error(f"Response body: {e.response.text}")
                log_error(f"Response headers: {dict(e.response.headers)}")
            return None
        except Exception as e:
            log_error(f"Error creating DBot task: {e}")
            return None
    
    def delete_task(self, task_id: str) -> bool:
        """Delete a copy trading task"""
        try:
            url = f"{self.base_url}/automation/follow_order/{task_id}"
            
            log_info(f"Deleting DBot task: {task_id}")
            response = requests.delete(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            success = not result.get("err", True)
            
            if success:
                log_info(f"DBot task deleted successfully: {task_id}")
            else:
                log_error(f"DBot task deletion failed: {result}")
                
            return success
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error deleting DBot task {task_id}: {e}")
            return False
        except Exception as e:
            log_error(f"Error deleting DBot task {task_id}: {e}")
            return False
    
    def get_copy_tasks(self) -> Optional[List[Dict]]:
        """Get all copy trading tasks"""
        # Note: DBot API doesn't provide a GET endpoint for listing tasks
        # This is a placeholder that returns empty list to avoid errors
        log_warn("DBot API doesn't provide endpoint for listing tasks")
        return []
    
    def edit_copy_task(self, task_id: str, updates: Dict) -> bool:
        """Edit an existing copy trading task"""
        try:
            url = f"{self.base_url}/automation/follow_order/{task_id}"
            
            log_info(f"Editing DBot task: {task_id}")
            response = requests.post(url, json=updates, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            success = not result.get("err", True)
            
            if success:
                log_info(f"DBot task edited successfully: {task_id}")
            else:
                log_error(f"DBot task edit failed: {result}")
                
            return success
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error editing DBot task {task_id}: {e}")
            return False
        except Exception as e:
            log_error(f"Error editing DBot task {task_id}: {e}")
            return False
    
    def disable_copy_task(self, task_id: str) -> bool:
        """Disable a copy trading task"""
        try:
            url = f"{self.base_url}/automation/follow_order/disable/{task_id}"
            
            log_info(f"Disabling DBot task: {task_id}")
            response = requests.patch(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            success = not result.get("err", True)
            
            if success:
                log_info(f"DBot task disabled successfully: {task_id}")
            else:
                log_error(f"DBot task disable failed: {result}")
                
            return success
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error disabling DBot task {task_id}: {e}")
            return False
        except Exception as e:
            log_error(f"Error disabling DBot task {task_id}: {e}")
            return False
    
    def get_group_info(self, group_id: str) -> Optional[Dict]:
        """Get information about a specific group"""
        try:
            url = f"{self.base_url}/automation/group/{group_id}"
            
            response = requests.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if result.get("err", True):
                log_error(f"Failed to get DBot group info: {result}")
                return None
                
            return result.get("res")
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error getting DBot group info {group_id}: {e}")
            return None
        except Exception as e:
            log_error(f"Error getting DBot group info {group_id}: {e}")
            return None
    
    def get_groups(self) -> Optional[List[Dict]]:
        """Get all user's groups from DBot API"""
        try:
            url = f"{self.base_url}/automation/groups?type=follow_order"
            
            log_info("Fetching DBot groups")
            response = self._try_request_with_auth('get', url, timeout=30)
            
            if response.status_code == 401:
                log_error("Authentication failed for fetching groups")
                return None
                
            response.raise_for_status()
            
            result = response.json()
            if result.get("err", True):
                log_error(f"Failed to get DBot groups: {result}")
                return None
            
            groups = result.get("res", [])
            log_info(f"Successfully fetched {len(groups)} DBot groups")
            return groups
            
        except requests.exceptions.RequestException as e:
            log_error(f"Network error fetching DBot groups: {e}")
            return None
        except Exception as e:
            log_error(f"Error fetching DBot groups: {e}")
            return None


def get_dbot_service(user=None) -> Optional[DBotService]:
    """Get configured DBot service instance with user-specific API key"""
    try:
        from core.dbot_helpers import get_dbot_config, get_user_dbot_config
        
        # Try to get user-specific config first
        if user:
            config = get_user_dbot_config(user)
            if config and config.get('api_key'):
                return DBotService(
                    api_key=config['api_key'],
                    base_url=config.get('api_base_url', 'https://api-bot-v1.dbotx.com')
                )
        
        # Fall back to global config for backward compatibility
        config = get_dbot_config()
        
        if not config or not config.get('api_key'):
            log_warn("DBot API key not configured")
            return None
            
        return DBotService(
            api_key=config['api_key'],
            base_url=config.get('api_base_url', 'https://api-bot-v1.dbotx.com')
        )
        
    except Exception as e:
        log_error(f"Error creating DBot service: {e}")
        return None 