"""
Data Validation Service
Comprehensive validation pipeline for all incoming data
"""
import re
import json
from typing import Dict, List, Any, Optional, Union, Tuple
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from legacy_whad import log_info, log_warn, log_error


class ValidationError(Exception):
    """Custom validation error with field information"""
    def __init__(self, field: str, value: Any, message: str):
        self.field = field
        self.value = value
        self.message = message
        super().__init__(f"Validation error for '{field}': {message} (value: {value})")


class DataValidator:
    """Comprehensive data validation for WHAD"""
    
    # Solana address validation regex
    SOLANA_ADDRESS_REGEX = re.compile(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$')
    
    # Valid time periods
    VALID_TIME_PERIODS = {'6H', '1D', '7D', '14D', '30D', 'MAX', '6h', '1d', '7d', '14d', '30d', 'max'}
    
    # Token symbol constraints
    MAX_SYMBOL_LENGTH = 20
    MIN_SYMBOL_LENGTH = 1
    
    @staticmethod
    def validate_wallet_address(address: Any) -> str:
        """Validate Solana wallet address"""
        if not address:
            raise ValidationError('wallet_address', address, 'Address is required')
        
        if not isinstance(address, str):
            raise ValidationError('wallet_address', address, 'Address must be a string')
        
        # Remove whitespace
        address = address.strip()
        
        # Check length
        if len(address) < 32 or len(address) > 44:
            raise ValidationError('wallet_address', address, 
                                'Invalid length (expected 32-44 characters)')
        
        # Check format
        if not DataValidator.SOLANA_ADDRESS_REGEX.match(address):
            raise ValidationError('wallet_address', address, 
                                'Invalid Solana address format')
        
        return address
    
    @staticmethod
    def validate_time_period(period: Any) -> str:
        """Validate time period"""
        if not period:
            return '7D'  # Default
        
        if not isinstance(period, str):
            raise ValidationError('time_period', period, 'Period must be a string')
        
        period = period.strip().upper()
        
        if period not in DataValidator.VALID_TIME_PERIODS:
            raise ValidationError('time_period', period, 
                                f'Invalid period. Valid: {", ".join(sorted(DataValidator.VALID_TIME_PERIODS))}')
        
        return period
    
    @staticmethod
    def validate_numeric(value: Any, field: str, min_val: Optional[float] = None, 
                        max_val: Optional[float] = None, allow_negative: bool = True) -> float:
        """Validate numeric value"""
        try:
            # Handle various input types
            if value is None or value == '' or value == 'N/A':
                return 0.0
            
            if isinstance(value, str):
                # Remove currency symbols and commas
                value = value.replace('$', '').replace(',', '').strip()
                
                # Handle percentage strings
                if value.endswith('%'):
                    value = value[:-1]
                    num_val = float(value) / 100
                else:
                    num_val = float(value)
            else:
                num_val = float(value)
            
            # Check for NaN or Inf
            if not (-1e308 < num_val < 1e308):  # Python float range
                raise ValidationError(field, value, 'Value is infinite or NaN')
            
            # Check bounds
            if min_val is not None and num_val < min_val:
                raise ValidationError(field, value, f'Value below minimum ({min_val})')
            
            if max_val is not None and num_val > max_val:
                raise ValidationError(field, value, f'Value above maximum ({max_val})')
            
            if not allow_negative and num_val < 0:
                raise ValidationError(field, value, 'Negative values not allowed')
            
            return num_val
            
        except (ValueError, TypeError, InvalidOperation) as e:
            raise ValidationError(field, value, f'Invalid numeric value: {str(e)}')
    
    @staticmethod
    def validate_token_symbol(symbol: Any) -> str:
        """Validate token symbol"""
        if not symbol:
            return 'UNKNOWN'
        
        if not isinstance(symbol, str):
            symbol = str(symbol)
        
        symbol = symbol.strip()
        
        if len(symbol) > DataValidator.MAX_SYMBOL_LENGTH:
            symbol = symbol[:DataValidator.MAX_SYMBOL_LENGTH]
        
        # Remove invalid characters
        symbol = re.sub(r'[^\w\-\.]', '', symbol)
        
        if not symbol:
            return 'UNKNOWN'
        
        return symbol
    
    @staticmethod
    def validate_timestamp(value: Any, field: str) -> Optional[float]:
        """Validate timestamp"""
        if not value:
            return None
        
        try:
            if isinstance(value, str):
                # Try to parse ISO format
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                return dt.timestamp()
            elif isinstance(value, (int, float)):
                # Validate reasonable timestamp range (2020-2030)
                if 1577836800 <= value <= 1893456000:
                    return float(value)
                else:
                    raise ValidationError(field, value, 'Timestamp out of reasonable range')
            else:
                raise ValidationError(field, value, 'Invalid timestamp format')
        except Exception as e:
            raise ValidationError(field, value, f'Invalid timestamp: {str(e)}')
    
    @staticmethod
    def validate_trade_data(trade: Dict[str, Any]) -> Dict[str, Any]:
        """Validate trade/position data"""
        validated = {}
        
        # Token info
        token_data = trade.get('token', {})
        validated['symbol'] = DataValidator.validate_token_symbol(token_data.get('symbol'))
        validated['name'] = DataValidator.validate_token_symbol(token_data.get('name'))
        validated['contract_address'] = token_data.get('address', 'N/A')
        
        # Validate numeric fields
        numeric_fields = {
            'history_bought_cost': {'min': 0, 'allow_negative': False},
            'history_sold_income': {'min': 0, 'allow_negative': False},
            'cost': {'min': 0, 'allow_negative': False},
            'usd_value': {'min': 0, 'allow_negative': False},
            'balance': {'min': 0, 'allow_negative': False},
            'realized_profit': {'allow_negative': True},
            'unrealized_profit': {'allow_negative': True},
            'avg_cost': {'min': 0, 'allow_negative': False},
            'avg_sold': {'min': 0, 'allow_negative': False},
            'liquidity': {'min': 0, 'allow_negative': False},
        }
        
        for field, constraints in numeric_fields.items():
            try:
                validated[field] = DataValidator.validate_numeric(
                    trade.get(field), 
                    field,
                    min_val=constraints.get('min'),
                    allow_negative=constraints.get('allow_negative', True)
                )
            except ValidationError as e:
                log_warn(f"Validation failed for {field}: {e.message}")
                validated[field] = 0.0
        
        # Validate timestamps
        validated['start_holding_at'] = DataValidator.validate_timestamp(
            trade.get('start_holding_at'), 'start_holding_at'
        )
        validated['end_holding_at'] = DataValidator.validate_timestamp(
            trade.get('end_holding_at'), 'end_holding_at'
        )
        validated['last_active_timestamp'] = DataValidator.validate_timestamp(
            trade.get('last_active_timestamp'), 'last_active_timestamp'
        )
        
        # Validate counts
        validated['buy_30d'] = max(0, int(trade.get('buy_30d', 0) or 0))
        validated['sell_30d'] = max(0, int(trade.get('sell_30d', 0) or 0))
        
        # Copy over token data
        validated['token'] = {
            'symbol': validated['symbol'],
            'name': validated['name'],
            'address': validated['contract_address'],
            'total_supply': trade.get('token', {}).get('total_supply')
        }
        
        # Validate logical consistency
        issues = DataValidator.validate_trade_consistency(validated)
        if issues:
            validated['validation_issues'] = issues
        
        return validated
    
    @staticmethod
    def validate_trade_consistency(trade: Dict[str, Any]) -> List[str]:
        """Check logical consistency of trade data"""
        issues = []
        
        # Check if sells without buys
        if trade['history_sold_income'] > 0 and trade['history_bought_cost'] == 0:
            issues.append("Sells recorded without any buys")
        
        # Check if current value without balance
        if trade['usd_value'] > 0 and trade['balance'] == 0:
            issues.append("USD value without token balance")
        
        # Check timestamp consistency
        start = trade.get('start_holding_at')
        end = trade.get('end_holding_at')
        if start and end and end < start:
            issues.append("End time before start time")
        
        # Check price consistency
        if trade['balance'] > 0 and trade['avg_cost'] > 0:
            implied_investment = trade['balance'] * trade['avg_cost']
            if abs(implied_investment - trade['cost']) > 1.0:
                issues.append(f"Balance/price mismatch: {implied_investment:.2f} vs {trade['cost']:.2f}")
        
        return issues
    
    @staticmethod
    def validate_wallet_data_batch(wallet_data: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """Validate batch of wallet data, return (valid, invalid)"""
        valid_trades = []
        invalid_trades = []
        
        for i, trade in enumerate(wallet_data):
            try:
                validated = DataValidator.validate_trade_data(trade)
                valid_trades.append(validated)
            except Exception as e:
                log_error(f"Failed to validate trade {i}: {e}")
                invalid_trades.append({
                    'original': trade,
                    'error': str(e),
                    'index': i
                })
        
        log_info(f"Validation complete: {len(valid_trades)} valid, {len(invalid_trades)} invalid trades")
        
        return valid_trades, invalid_trades
    
    @staticmethod
    def sanitize_for_json(data: Any) -> Any:
        """Sanitize data for JSON serialization"""
        if isinstance(data, dict):
            return {k: DataValidator.sanitize_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [DataValidator.sanitize_for_json(item) for item in data]
        elif isinstance(data, float):
            # Handle NaN and Inf
            if data != data:  # NaN check
                return None
            elif data == float('inf'):
                return 999999999
            elif data == float('-inf'):
                return -999999999
            else:
                return round(data, 8)  # Limit precision
        elif isinstance(data, Decimal):
            return float(data)
        else:
            return data
    
    @staticmethod
    def validate_api_response(response: Any, expected_fields: List[str]) -> Dict[str, Any]:
        """Validate API response structure"""
        if not isinstance(response, dict):
            raise ValidationError('response', response, 'Response must be a dictionary')
        
        # Check required fields
        missing_fields = [field for field in expected_fields if field not in response]
        if missing_fields:
            raise ValidationError('response', response, 
                                f'Missing required fields: {", ".join(missing_fields)}')
        
        return response


# Additional validation schemas
class ValidationSchemas:
    """Predefined validation schemas for common data types"""
    
    WALLET_ANALYSIS_REQUEST = {
        'wallet_address': {'required': True, 'type': 'wallet_address'},
        'time_period': {'required': False, 'type': 'time_period', 'default': '7D'}
    }
    
    MULTI_WALLET_REQUEST = {
        'wallet_addresses': {'required': True, 'type': 'list', 'item_type': 'wallet_address'},
        'time_period': {'required': False, 'type': 'time_period', 'default': '7D'},
        'mode': {'required': False, 'type': 'string', 'choices': ['simple', 'advanced'], 'default': 'simple'}
    }
    
    @staticmethod
    def validate_request(data: Dict, schema: Dict) -> Dict:
        """Validate request data against schema"""
        validated = {}
        errors = []
        
        for field, rules in schema.items():
            value = data.get(field)
            
            # Check required
            if rules.get('required') and not value:
                errors.append(f"'{field}' is required")
                continue
            
            # Apply default
            if not value and 'default' in rules:
                value = rules['default']
            
            # Skip if not provided and not required
            if not value:
                continue
            
            # Validate type
            field_type = rules.get('type')
            try:
                if field_type == 'wallet_address':
                    validated[field] = DataValidator.validate_wallet_address(value)
                elif field_type == 'time_period':
                    validated[field] = DataValidator.validate_time_period(value)
                elif field_type == 'list' and rules.get('item_type') == 'wallet_address':
                    if not isinstance(value, list):
                        errors.append(f"'{field}' must be a list")
                    else:
                        validated[field] = [DataValidator.validate_wallet_address(addr) for addr in value]
                elif field_type == 'string' and 'choices' in rules:
                    if value not in rules['choices']:
                        errors.append(f"'{field}' must be one of: {rules['choices']}")
                    else:
                        validated[field] = value
                else:
                    validated[field] = value
            except ValidationError as e:
                errors.append(f"'{field}': {e.message}")
        
        if errors:
            raise ValidationError('request', data, '; '.join(errors))
        
        return validated