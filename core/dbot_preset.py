"""
DBot Preset Management System
Handles preset creation, validation, and API formatting
"""

import json
from typing import Dict, Any, Optional, List
from copy import deepcopy
from collections import OrderedDict


class DBotPreset:
    """
    DBot Preset class that maintains exact API compatibility
    Uses the official DBot API template structure
    """
    
    # Default template matching exact DBot WebUI format
    DEFAULT_TEMPLATE = {
        "enabled": False,
        "name": "WILL_BE_AUTO_GENERATED",
        "chain": "solana",
        "dexFilter": None,
        "targetIds": ["WILL_BE_SET_ON_TASK_CREATION"],
        "walletId": "WILL_BE_AUTO_FILLED",
        "groupId": None,
        "tokenBlacklist": [],
        "buySettings": {
            "maxBuyAmountPerToken": None,
            "maxBuyTimesPerToken": None,
            "targetMaxAmountUI": None,
            "targetMinAmountUI": 0.01,
            "maxTopHoldPercent": None,
            "maxSellTax": None,
            "maxBuyTax": None,
            "maxTokenAgeMs": None,
            "minTokenAgeMs": None,
            "minLpUsd": None,
            "maxBalanceUI": None,
            "reservedAmountUI": None,
            "jitoTip": 0.0003,
            "priorityFee": 0.0003,
            "maxBuyAmountUI": 0.2,
            "maxTokenMCUSD": None,
            "minTokenMCUSD": 6000,
            "buyAmountType": "fixed_amount",
            "enabled": True,
            "maxSlippage": 0.25,
            "minLiquidity": 0,
            "minHolders": 0,
            "buyExist": True,
            "skipFreezableToken": True,
            "skipMintableToken": True,
            "minBurnedLp": 0,
            "retries": 2,
            "concurrentNodes": 2,
            "buyOncePerWallet": False,
            "gasFeeDelta": 5,
            "maxFeePerGas": 100,
            "jitoEnabled": False,
            "skipDelegatedToken": True,
            "skipHoneyPot": False,
            "skipNotOpensource": False,
            "skipTargetIncreasePosition": False,
            "minSocialMediaCount": 0,
            "startHour": None,
            "endHour": None,
            "customFeeAndTip": True,
            "buyRatio": 1
        },
        "sellSettings": {
            "pnlOrderExpireDelta": None,
            "targetMaxAmountUI": None,
            "targetMinAmountUI": None,
            "jitoTip": 0.0002,
            "priorityFee": 0.0002,
            "mode": "mixed",
            "sellAmountType": "follow_ratio",
            "xTargetRatio": None,
            "stopLossPercent": None,
            "stopEarnPercent": None,
            "enabled": True,
            "sellSpeedType": "fast",
            "maxSlippage": 0.25,
            "retries": 4,
            "concurrentNodes": 2,
            "gasFeeDelta": 5,
            "maxFeePerGas": 100,
            "jitoEnabled": False,
            "stopEarnGroup": [
                {"amountPercent": 0.22, "pricePercent": 0.6},
                {"amountPercent": 0.25, "pricePercent": 0.88},
                {"amountPercent": 0.21, "pricePercent": 1.86},
                {"amountPercent": 0.18, "pricePercent": 4.01}
            ],
            "stopLossGroup": None,
            "migrateSellPercent": 0,
            "devSellPercent": 1,
            "minDevSellPercent": 0.01,
            "pnlOrderExpireExecute": False,
            "startHour": None,
            "endHour": None,
            "customFeeAndTip": True,
            "pnlOrderUseMidPrice": True
        }
    }
    
    def __init__(self, preset_data: Optional[Dict[str, Any]] = None):
        """Initialize preset with data or defaults"""
        self.data = deepcopy(self.DEFAULT_TEMPLATE)
        if preset_data:
            self.update(preset_data)
    
    def update(self, updates: Dict[str, Any]) -> None:
        """Update preset data while maintaining structure"""
        # Deep merge updates into current data
        self._deep_merge(self.data, updates)
    
    def _deep_merge(self, base: Dict, updates: Dict) -> None:
        """Deep merge updates into base dictionary"""
        for key, value in updates.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value
    
    def set_basic_info(self, name: str, enabled: bool = True) -> None:
        """Set basic preset information"""
        self.data['name'] = name
        self.data['enabled'] = enabled
    
    def set_targets(self, wallet_ids: List[str], blacklist: Optional[List[str]] = None) -> None:
        """Set target wallets and blacklist"""
        self.data['targetIds'] = wallet_ids
        if blacklist:
            self.data['tokenBlacklist'] = blacklist
    
    def set_dex_filter(self, dex_list: List[str]) -> None:
        """Set DEX filter list"""
        self.data['dexFilter'] = dex_list
    
    def set_ids(self, wallet_id: str = "", group_id: str = None) -> None:
        """Set wallet and group IDs"""
        if wallet_id:
            self.data['walletId'] = wallet_id
        if group_id is not None:
            self.data['groupId'] = group_id
        else:
            self.data['groupId'] = None
    
    def set_buy_amount(self, amount_type: str, max_amount: str, ratio: float = 1.5) -> None:
        """Set buy amount configuration"""
        self.data['buySettings']['buyAmountType'] = amount_type
        self.data['buySettings']['maxBuyAmountUI'] = max_amount
        self.data['buySettings']['buyRatio'] = ratio
    
    # Removed set_tp_sl method - TPs are auto-handled, no SL
    
    def enable_segmented_tp(self, tp_levels: List[Dict[str, float]]) -> None:
        """Enable segmented take profit"""
        self.data['sellSettings']['stopEarnGroup'] = tp_levels
    
    def disable_segmented_tp(self) -> None:
        """Disable segmented take profit"""
        self.data['sellSettings']['stopEarnGroup'] = None
    
    # Removed segmented SL methods - no stop loss functionality
    
    def set_safety_settings(self, skip_honeypot: bool = True, skip_freezable: bool = True,
                           skip_mintable: bool = True, min_lp_usd: float = 10000) -> None:
        """Configure safety settings"""
        buy = self.data['buySettings']
        buy['skipHoneyPot'] = skip_honeypot
        buy['skipFreezableToken'] = skip_freezable
        buy['skipMintableToken'] = skip_mintable
        buy['minLpUsd'] = min_lp_usd
    
    def validate(self) -> tuple[bool, List[str]]:
        """Validate preset configuration"""
        errors = []
        
        # Check required fields
        if not self.data.get('name'):
            errors.append("Preset name is required")
        
        # Validate buy settings
        buy = self.data.get('buySettings', {})
        if not buy:
            errors.append("Buy settings are required")
        else:
            if not buy.get('maxBuyAmountUI'):
                errors.append("Max buy amount (maxBuyAmountUI) is required in buySettings")
            
            try:
                max_buy = float(buy.get('maxBuyAmountUI', 0))
                if max_buy <= 0:
                    errors.append("Max buy amount must be greater than 0")
                if max_buy > 100:
                    errors.append("Max buy amount seems too high (>100 SOL), please verify")
            except (ValueError, TypeError):
                errors.append("Invalid max buy amount - must be a number")
            
            # Validate slippage
            slippage = buy.get('maxSlippage', 0.05)
            if slippage > 0.5:
                errors.append("Max slippage is very high (>50%), this may result in poor trades")
            
            # Validate min market cap
            min_mc = buy.get('minTokenMCUSD', 0)
            if min_mc < 1000:
                errors.append("Min market cap is very low (<$1000), high risk of scams")
        
        # Validate sell settings
        sell = self.data.get('sellSettings', {})
        if not sell:
            errors.append("Sell settings are required")
        else:
            # Just check mode - TPs are auto-handled, no SL
            if sell.get('mode') not in ['mixed', 'only_copy', 'only_pnl', None]:
                errors.append("Invalid sell mode, must be: mixed, only_copy, or only_pnl")
        
        # Validate DEX filter
        dex_filter = self.data.get('dexFilter')
        if not dex_filter:
            errors.append("At least one DEX must be selected in dexFilter")
        elif not isinstance(dex_filter, list):
            errors.append("dexFilter must be an array of DEX names")
        
        # Validate chain
        valid_chains = ['solana', 'ethereum', 'base', 'bsc', 'tron']
        if self.data.get('chain') not in valid_chains:
            errors.append(f"Invalid chain, must be one of: {', '.join(valid_chains)}")
        
        return len(errors) == 0, errors
    
    def to_api_format(self) -> Dict[str, Any]:
        """Convert to exact DBot API format with preserved field order"""
        # Create OrderedDict to maintain exact field order
        result = OrderedDict()
        
        # Top-level fields in exact order
        field_order = [
            'enabled', 'name', 'chain', 'dexFilter', 'targetIds', 
            'walletId', 'groupId', 'tokenBlacklist', 'buySettings', 'sellSettings'
        ]
        
        for field in field_order:
            if field in self.data:
                if field == 'buySettings':
                    # Preserve buy settings order
                    result[field] = self._ordered_buy_settings(self.data[field])
                elif field == 'sellSettings':
                    # Preserve sell settings order
                    result[field] = self._ordered_sell_settings(self.data[field])
                else:
                    result[field] = deepcopy(self.data[field])
        
        return dict(result)
    
    def _ordered_buy_settings(self, buy_settings: Dict[str, Any]) -> Dict[str, Any]:
        """Create buy settings with exact field order"""
        result = OrderedDict()
        buy_order = [
            'maxBuyAmountPerToken', 'maxBuyTimesPerToken', 'targetMaxAmountUI', 
            'targetMinAmountUI', 'maxTopHoldPercent', 'maxSellTax', 'maxBuyTax',
            'maxTokenAgeMs', 'minTokenAgeMs', 'minLpUsd', 'maxBalanceUI',
            'reservedAmountUI', 'jitoTip', 'priorityFee', 'maxBuyAmountUI',
            'maxTokenMCUSD', 'minTokenMCUSD', 'buyAmountType', 'enabled',
            'maxSlippage', 'minLiquidity', 'minHolders', 'buyExist',
            'skipFreezableToken', 'skipMintableToken', 'minBurnedLp', 'retries',
            'concurrentNodes', 'buyOncePerWallet', 'gasFeeDelta', 'maxFeePerGas',
            'jitoEnabled', 'skipDelegatedToken', 'skipHoneyPot', 'skipNotOpensource',
            'skipTargetIncreasePosition', 'minSocialMediaCount', 'startHour',
            'endHour', 'customFeeAndTip', 'buyRatio'
        ]
        for field in buy_order:
            if field in buy_settings:
                result[field] = deepcopy(buy_settings[field])
        return dict(result)
    
    def _ordered_sell_settings(self, sell_settings: Dict[str, Any]) -> Dict[str, Any]:
        """Create sell settings with exact field order"""
        result = OrderedDict()
        sell_order = [
            'pnlOrderExpireDelta', 'targetMaxAmountUI', 'targetMinAmountUI',
            'jitoTip', 'priorityFee', 'mode', 'sellAmountType', 'xTargetRatio',
            'stopLossPercent', 'stopEarnPercent', 'enabled', 'sellSpeedType',
            'maxSlippage', 'retries', 'concurrentNodes', 'gasFeeDelta',
            'maxFeePerGas', 'jitoEnabled', 'stopEarnGroup', 'stopLossGroup',
            'migrateSellPercent', 'devSellPercent', 'minDevSellPercent',
            'pnlOrderExpireExecute', 'startHour', 'endHour', 'customFeeAndTip',
            'pnlOrderUseMidPrice'
        ]
        for field in sell_order:
            if field in sell_settings:
                result[field] = deepcopy(sell_settings[field])
        return dict(result)
    
    def to_storage_format(self) -> Dict[str, Any]:
        """Format for database storage"""
        return {
            'buy_settings': self.data['buySettings'],
            'sell_settings': self.data['sellSettings'],
            'dex_filter': self.data.get('dexFilter', []),
            'target_ids': self.data.get('targetIds', []),
            'token_blacklist': self.data.get('tokenBlacklist', []),
            'chain': self.data.get('chain', 'solana'),
            'enabled': self.data.get('enabled', True),
            'wallet_id': self.data.get('walletId', ''),
            'group_id': self.data.get('groupId', '')
        }
    
    @classmethod
    def from_storage_format(cls, name: str, storage_data: Dict[str, Any]) -> 'DBotPreset':
        """Create preset from database storage format"""
        preset = cls()
        preset.data['name'] = name
        preset.data['buySettings'] = storage_data.get('buy_settings', {})
        preset.data['sellSettings'] = storage_data.get('sell_settings', {})
        preset.data['dexFilter'] = storage_data.get('dex_filter', [])
        
        # Only set targetIds if provided and not the default placeholder
        target_ids = storage_data.get('target_ids', [])
        if target_ids and target_ids != ["WILL_BE_SET_ON_TASK_CREATION"]:
            preset.data['targetIds'] = target_ids
        else:
            preset.data['targetIds'] = []  # Empty array for user presets
            
        preset.data['tokenBlacklist'] = storage_data.get('token_blacklist', [])
        preset.data['chain'] = storage_data.get('chain', 'solana')
        preset.data['enabled'] = storage_data.get('enabled', True)
        
        # Restore wallet_id and group_id if available
        wallet_id = storage_data.get('wallet_id', '')
        if wallet_id and wallet_id not in ['WILL_BE_AUTO_FILLED', 'mao7420q2zprkp']:
            preset.data['walletId'] = wallet_id
        else:
            preset.data['walletId'] = ''  # Empty for user to fill
            
        group_id = storage_data.get('group_id', '')
        if group_id:
            preset.data['groupId'] = group_id
        else:
            preset.data['groupId'] = None
            
        return preset
    
    # Removed preset creation methods - users create their own presets
    
    def __repr__(self) -> str:
        return f"<DBotPreset(name='{self.data.get('name', 'Unnamed')}')>"