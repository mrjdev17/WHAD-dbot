"""
Input validation module for WHAD
Provides comprehensive validation for wallet addresses, time periods, and other user inputs
"""

import re
import math
from typing import Any, Dict, List, Optional, Tuple, Union
from datetime import datetime, timedelta
from urllib.parse import urlparse

from .logging_config import log_error, log_warn


class ValidationError(Exception):
    """Custom exception for validation errors"""
    pass


class InputValidator:
    """Comprehensive input validator for WHAD"""
    
    # Solana wallet address pattern (Base58, 32-44 characters)
    SOLANA_WALLET_PATTERN = re.compile(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$')
    
    # Valid time periods
    VALID_TIME_PERIODS = ['7d', '14d', '30d']
    
    # Valid webhook URL schemes
    VALID_WEBHOOK_SCHEMES = ['http', 'https']
    
    @staticmethod
    def validate_wallet_address(wallet_address: str) -> Tuple[bool, str]:
        """
        Validate Solana wallet address format
        
        Args:
            wallet_address: The wallet address to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not wallet_address:
            return False, "Wallet address cannot be empty"
        
        if not isinstance(wallet_address, str):
            return False, "Wallet address must be a string"
        
        wallet_address = wallet_address.strip()
        
        if len(wallet_address) < 32 or len(wallet_address) > 44:
            return False, f"Wallet address length must be between 32-44 characters, got {len(wallet_address)}"
        
        if not InputValidator.SOLANA_WALLET_PATTERN.match(wallet_address):
            return False, "Invalid Solana wallet address format (must be Base58 encoded)"
        
        # Additional checks for common invalid addresses
        if wallet_address in ['11111111111111111111111111111111', '00000000000000000000000000000000']:
            return False, "Invalid system wallet address"
        
        return True, ""
    
    @staticmethod
    def validate_time_period(time_period: str) -> Tuple[bool, str]:
        """
        Validate time period format
        
        Args:
            time_period: The time period to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not time_period:
            return False, "Time period cannot be empty"
        
        if not isinstance(time_period, str):
            return False, "Time period must be a string"
        
        time_period = time_period.lower().strip()
        
        if time_period not in InputValidator.VALID_TIME_PERIODS:
            return False, f"Invalid time period. Must be one of: {InputValidator.VALID_TIME_PERIODS}"
        
        return True, ""
    
    @staticmethod
    def validate_webhook_url(webhook_url: str) -> Tuple[bool, str]:
        """
        Validate webhook URL format
        
        Args:
            webhook_url: The webhook URL to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not webhook_url:
            return False, "Webhook URL cannot be empty"
        
        if not isinstance(webhook_url, str):
            return False, "Webhook URL must be a string"
        
        try:
            parsed = urlparse(webhook_url.strip())
            
            if parsed.scheme not in InputValidator.VALID_WEBHOOK_SCHEMES:
                return False, f"Invalid URL scheme. Must be one of: {InputValidator.VALID_WEBHOOK_SCHEMES}"
            
            if not parsed.netloc:
                return False, "URL must have a valid domain"
            
            # Check for Discord webhook pattern (optional but recommended)
            if 'discord.com' in parsed.netloc and 'webhooks' not in parsed.path:
                return False, "Discord webhook URL appears to be invalid"
            
            return True, ""
            
        except Exception as e:
            return False, f"Invalid URL format: {str(e)}"
    
    @staticmethod
    def validate_numeric_range(value: Any, min_val: Optional[float] = None, 
                             max_val: Optional[float] = None, 
                             field_name: str = "value") -> Tuple[bool, str]:
        """
        Validate numeric value and range
        
        Args:
            value: The value to validate
            min_val: Minimum allowed value
            max_val: Maximum allowed value
            field_name: Name of the field for error messages
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            # Handle string representations
            if isinstance(value, str):
                if value.lower() in ['n/a', 'none', '']:
                    return False, f"{field_name} cannot be N/A or empty"
                
                # Clean string (remove %, $, commas)
                cleaned = value.replace('%', '').replace('$', '').replace(',', '')
                
                if cleaned.lower() == 'inf':
                    numeric_value = float('inf')
                else:
                    numeric_value = float(cleaned)
            else:
                numeric_value = float(value)
            
            # Check for NaN
            if math.isnan(numeric_value):
                return False, f"{field_name} cannot be NaN"
            
            # Check ranges
            if min_val is not None and numeric_value < min_val:
                return False, f"{field_name} must be >= {min_val}, got {numeric_value}"
            
            if max_val is not None and numeric_value > max_val:
                return False, f"{field_name} must be <= {max_val}, got {numeric_value}"
            
            return True, ""
            
        except (ValueError, TypeError) as e:
            return False, f"Invalid numeric value for {field_name}: {str(e)}"
    
    @staticmethod
    def validate_filter_config(filters: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate webhook filter configuration
        
        Args:
            filters: Dictionary of filter configurations
            
        Returns:
            Tuple of (is_valid, list_of_error_messages)
        """
        errors = []
        
        if not isinstance(filters, dict):
            return False, ["Filters must be a dictionary"]
        
        for metric_name, rule in filters.items():
            if not isinstance(rule, dict):
                errors.append(f"Filter rule for '{metric_name}' must be a dictionary")
                continue
            
            # Check required fields
            if 'enabled' not in rule:
                errors.append(f"Filter rule for '{metric_name}' missing 'enabled' field")
                continue
            
            if not isinstance(rule['enabled'], bool):
                errors.append(f"Filter rule for '{metric_name}' 'enabled' must be boolean")
                continue
            
            # Skip validation if not enabled
            if not rule['enabled']:
                continue
            
            # Validate numeric filters
            if 'min' in rule or 'max' in rule:
                min_val = rule.get('min')
                max_val = rule.get('max')
                
                if min_val is not None:
                    is_valid, error = InputValidator.validate_numeric_range(
                        min_val, field_name=f"{metric_name}.min"
                    )
                    if not is_valid:
                        errors.append(error)
                
                if max_val is not None:
                    is_valid, error = InputValidator.validate_numeric_range(
                        max_val, field_name=f"{metric_name}.max"
                    )
                    if not is_valid:
                        errors.append(error)
                
                if (min_val is not None and max_val is not None and 
                    not math.isinf(min_val) and not math.isinf(max_val) and 
                    min_val > max_val):
                    errors.append(f"Filter rule for '{metric_name}': min ({min_val}) cannot be greater than max ({max_val})")
            
            # Validate value list filters
            if 'values' in rule:
                values = rule['values']
                if not isinstance(values, list):
                    errors.append(f"Filter rule for '{metric_name}' 'values' must be a list")
                elif not values:
                    errors.append(f"Filter rule for '{metric_name}' 'values' cannot be empty")
        
        return len(errors) == 0, errors
    
    @staticmethod
    def validate_username(username: str) -> Tuple[bool, str]:
        """
        Validate username for filename safety
        
        Args:
            username: The username to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not username:
            return False, "Username cannot be empty"
        
        if not isinstance(username, str):
            return False, "Username must be a string"
        
        username = username.strip()
        
        if len(username) > 50:
            return False, "Username too long (max 50 characters)"
        
        # Check for invalid filename characters
        invalid_chars = '<>:"/\\|?*'
        if any(char in username for char in invalid_chars):
            return False, f"Username contains invalid characters: {invalid_chars}"
        
        return True, ""
    
    @staticmethod
    def sanitize_and_validate_input(data: Dict[str, Any], 
                                  validation_rules: Dict[str, Dict[str, Any]]) -> Tuple[bool, Dict[str, Any], List[str]]:
        """
        Sanitize and validate input data according to rules
        
        Args:
            data: Input data to validate
            validation_rules: Dictionary of validation rules per field
            
        Returns:
            Tuple of (is_valid, sanitized_data, error_messages)
        """
        errors = []
        sanitized_data = {}
        
        for field_name, value in data.items():
            rules = validation_rules.get(field_name, {})
            
            # Required field check
            if rules.get('required', False) and (value is None or value == ''):
                errors.append(f"'{field_name}' is required")
                continue
            
            # Skip validation for optional empty fields
            if value is None or value == '':
                sanitized_data[field_name] = value
                continue
            
            # Apply sanitization
            if isinstance(value, str):
                value = value.strip()
            
            # Apply specific validations
            validation_type = rules.get('type')
            
            if validation_type == 'wallet_address':
                is_valid, error = InputValidator.validate_wallet_address(value)
                if not is_valid:
                    errors.append(f"'{field_name}': {error}")
                    continue
            
            elif validation_type == 'time_period':
                is_valid, error = InputValidator.validate_time_period(value)
                if not is_valid:
                    errors.append(f"'{field_name}': {error}")
                    continue
            
            elif validation_type == 'webhook_url':
                is_valid, error = InputValidator.validate_webhook_url(value)
                if not is_valid:
                    errors.append(f"'{field_name}': {error}")
                    continue
            
            elif validation_type == 'numeric':
                min_val = rules.get('min')
                max_val = rules.get('max')
                is_valid, error = InputValidator.validate_numeric_range(
                    value, min_val, max_val, field_name
                )
                if not is_valid:
                    errors.append(error)
                    continue
                # Convert to numeric
                try:
                    if isinstance(value, str):
                        cleaned = value.replace('%', '').replace('$', '').replace(',', '')
                        value = float(cleaned) if cleaned.lower() != 'inf' else float('inf')
                    else:
                        value = float(value)
                except (ValueError, TypeError):
                    errors.append(f"'{field_name}': Invalid numeric value")
                    continue
            
            sanitized_data[field_name] = value
        
        return len(errors) == 0, sanitized_data, errors


# Convenience functions
def validate_wallet_address(wallet_address: str) -> Tuple[bool, str]:
    """Convenience function for wallet address validation"""
    return InputValidator.validate_wallet_address(wallet_address)

def validate_time_period(time_period: str) -> Tuple[bool, str]:
    """Convenience function for time period validation"""
    return InputValidator.validate_time_period(time_period)

def validate_webhook_url(webhook_url: str) -> Tuple[bool, str]:
    """Convenience function for webhook URL validation"""
    return InputValidator.validate_webhook_url(webhook_url) 