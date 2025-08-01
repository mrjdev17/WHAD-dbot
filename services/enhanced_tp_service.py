"""
Enhanced TP Service - Uses 6-rung TP algorithm for optimal profit taking
"""

import logging
from typing import Dict, List, Optional
from .tp_engine import generate_ladders, convert_to_dbot_format
from .wallet_classification_service import WalletClassificationService
from .personalization_service import PersonalizationService
import numpy as np

logger = logging.getLogger(__name__)

class EnhancedTPService:
    """
    Main service that uses the 6-Rung Auto-TP algorithm
    Creates structured take-profit ladders with 6 levels based on statistical analysis
    """
    
    def __init__(self):
        self.classification_service = WalletClassificationService()
        self.personalization_service = PersonalizationService()
        logger.info("Enhanced TP Service initialized with 6-rung algorithm")
    
    def calculate_advanced_tp_recommendations(self, summary_dict: Dict, trades_data_raw: List[Dict]) -> Dict:
        """
        Calculate TP recommendations using the 6-rung algorithm
        
        Args:
            summary_dict: Wallet analysis summary with metrics
            trades_data_raw: Raw trade data with profit and missed profit analysis
            
        Returns:
            Dict with 6-rung TP strategies and recommendations
        """
        try:
            wallet_address = summary_dict.get('wallet_address', '')
            
            # Ensure trades_data_raw is a list
            if not isinstance(trades_data_raw, list):
                logger.error(f"[ERROR] trades_data_raw is not a list, it's a {type(trades_data_raw)}")
                trades_data_raw = []
            
            # Always use 6-rung algorithm
            return self._calculate_six_rung_tps(summary_dict, trades_data_raw)
            
        except Exception as e:
            logger.error(f"Error in enhanced TP calculation: {e}")
            return self._get_default_tp_strategies()
    
    def _calculate_six_rung_tps(self, summary_dict: Dict, trades_data_raw: List[Dict]) -> Dict:
        """Calculate TPs using the 6-rung algorithm with proper classification"""
        wallet_address = summary_dict.get('wallet_address', '')
        
        # Convert trades to 6-rung format
        trades_for_6rung = []
        for trade in trades_data_raw:
            # Only include trades with required fields
            if all(key in trade for key in ['position_pnl_roi_percent', 'actual_missed_profit_percent', 'status']):
                trades_for_6rung.append({
                    'position_pnl_roi_percent': trade['position_pnl_roi_percent'],
                    'actual_missed_profit_percent': trade['actual_missed_profit_percent'],
                    'status': trade['status']
                })
        
        # First, classify the wallet
        classification = self.classification_service.classify_wallet(trades_for_6rung)
        
        # Calculate personalization data
        personalization_data = self.personalization_service.calculate_personalization_data(
            trades_for_6rung, classification, summary_dict
        )
        
        # Format for frontend
        personalization_data = self.personalization_service.format_for_frontend(personalization_data)
        
        # Generate ladders using 6-rung algorithm with classification
        six_rung_result = generate_ladders(trades_for_6rung, classification)
        
        # Convert 6-rung result to enhanced TP format
        if six_rung_result.get('decision') == 'COPY_SELL_ONLY':
            return self._format_copy_only_result(summary_dict, classification, personalization_data, six_rung_result)
        
        # Extract the default mode (conservative or aggressive)
        default_mode = six_rung_result.get('default', 'conservative')
        conservative_config = six_rung_result.get('conservative', {})
        aggressive_config = six_rung_result.get('aggressive', {})
        
        # Get trader profile
        trader_profile = self.classification_service.get_trader_profile(classification, summary_dict)
        
        # Convert to enhanced TP format
        result = {
            'clear_decision': classification['decision'],
            'decision_reason': classification['reason'],
            'decision_confidence': classification['confidence'],
            'tp_recommendation': 'RECOMMEND_TP' if classification['decision'] == 'USE_TP' else 'COPY_SELLS_ONLY',
            'should_enable_tp': classification['decision'] == 'USE_TP',
            
            # Add personalization data
            'personalization_data': personalization_data,
            
            # Conservative strategy
            'conservative': self._convert_6rung_to_strategy(conservative_config, 'Conservative'),
            
            # Aggressive strategy
            'dynamic': self._convert_6rung_to_strategy(aggressive_config, 'Aggressive'),
            
            # Default strategy based on 6-rung recommendation
            'strategy_recommendation': f'Use {default_mode.capitalize()} TPs',
            'default_strategy': default_mode,
            
            # Metadata from 6-rung including moonbag reasoning
            'metadata': six_rung_result.get('metadata', {}),
            'moonbag_reasoning': six_rung_result.get('metadata', {}).get('moonbag_reasoning', ''),
            
            # Backward compatibility fields
            'avg_missed_profit': personalization_data['avg_missed_profit'],
            'median_missed_profit': personalization_data['median_missed_profit'],
            'raw_avg_missed_profit': personalization_data['avg_missed_profit'],
            'avg_max_potential': personalization_data['avg_realized_profit'] + personalization_data['avg_missed_profit'],
            'median_max_potential': personalization_data['median_realized_profit'] + personalization_data['median_missed_profit'],
            'avg_actual_missed': personalization_data['avg_missed_profit'],
            'median_actual_missed': personalization_data['median_missed_profit'],
            'tp_confidence': classification['confidence'],
            'expected_improvement': 20 if classification['capture_rate'] < 50 else 10,
            'trader_profile': trader_profile
        }
        
        logger.info(f"TP calculation complete for {wallet_address}. Default mode: {default_mode}, Capture rate: {classification['capture_rate']}%")
        
        return result
    
    def _convert_6rung_to_strategy(self, ladder_config: Dict, strategy_name: str) -> Dict:
        """Convert 6-rung ladder configuration to strategy format"""
        tp_levels = ladder_config.get('tp_levels_pct', [])
        slices = ladder_config.get('dbot_slices_pct', [])
        
        # Convert percentage levels to multipliers
        tp_multipliers = [1 + (level / 100) for level in tp_levels]
        
        # Format TPs for display
        formatted_tps = []
        for i in range(len(tp_levels)):
            formatted_tps.append(f"+{tp_levels[i]:.0f}% → {slices[i]:.0f}%")
        
        # Get moonbag from ladder config
        moonbag = ladder_config.get('moonbag_percent', 0)
        
        return {
            'tp_levels': tp_multipliers,
            'tp_percentages': tp_levels,
            'sell_percentages': slices,
            'formatted_tps': formatted_tps,
            'moonbag_percent': moonbag,
            'strategy_type': f'{strategy_name} (6-Rung)',
            'hit_probabilities': [90, 75, 60, 45, 25, 10]  # Estimated probabilities
        }
    
    def _format_copy_only_result(self, summary_dict: Dict, classification: Dict, personalization_data: Dict, six_rung_result: Dict) -> Dict:
        """Format result for COPY_ONLY decision with personalized TPs"""
        # Get trader profile
        trader_profile = self.classification_service.get_trader_profile(classification, summary_dict)
        
        # Extract personalized strategies from six_rung_result
        conservative_config = six_rung_result.get('conservative', {})
        aggressive_config = six_rung_result.get('aggressive', {})
        
        # Convert to strategy format
        conservative_strategy = self._convert_6rung_to_strategy(conservative_config, 'Conservative') if conservative_config else self._get_default_tp_strategies()['conservative']
        aggressive_strategy = self._convert_6rung_to_strategy(aggressive_config, 'Aggressive') if aggressive_config else self._get_default_tp_strategies()['dynamic']
        
        return {
            'clear_decision': 'COPY_SELLS_ONLY',
            'decision_reason': classification['reason'],
            'decision_confidence': classification['confidence'],
            'tp_recommendation': 'COPY_SELLS_ONLY',
            'should_enable_tp': False,
            'personalization_data': personalization_data,
            'conservative': conservative_strategy,
            'dynamic': aggressive_strategy,
            'strategy_recommendation': 'Copy sells only - no TP needed',
            'default_strategy': six_rung_result.get('default', 'conservative'),
            'trader_profile': trader_profile,
            'avg_missed_profit': personalization_data['avg_missed_profit'],
            'median_missed_profit': personalization_data['median_missed_profit'],
            'raw_avg_missed_profit': personalization_data['avg_missed_profit'],
            'avg_max_potential': personalization_data['avg_realized_profit'] + personalization_data['avg_missed_profit'],
            'median_max_potential': personalization_data['median_realized_profit'] + personalization_data['median_missed_profit'],
            'avg_actual_missed': personalization_data['avg_missed_profit'],
            'median_actual_missed': personalization_data['median_missed_profit'],
            'tp_confidence': classification['confidence'],
            'expected_improvement': 0,
            'metadata': six_rung_result.get('metadata', {})
        }
    
    def _get_default_tp_strategies(self) -> Dict:
        """Return default TP strategies when calculation fails"""
        # Create default classification
        default_classification = {
            'decision': 'USE_TP',
            'reason': 'Insufficient data - TP recommended for safety',
            'capture_rate': 50,
            'confidence': 30
        }
        
        # Create default personalization data
        default_personalization = {
            'capture_rate': 50,
            'trades_analyzed': 0,
            'avg_realized_profit': 0,
            'avg_missed_profit': 50,
            'median_realized_profit': 0,
            'median_missed_profit': 50,
            'confidence': 30,
            'trader_profile': 'unknown',
            'classification': 'USE_TP'
        }
        
        return {
            'dynamic': {
                'tp_levels': [1.5, 2.0, 3.0, 5.0, 8.0, 12.0],
                'tp_percentages': [50, 100, 200, 400, 700, 1100],
                'sell_percentages': [10, 10, 12, 12, 11, 10],
                'formatted_tps': ["+50% → 10%", "+100% → 10%", "+200% → 12%", 
                                "+400% → 12%", "+700% → 11%", "+1100% → 10%"],
                'moonbag_percent': 35,  # Default moonbag for mixed strategy
                'strategy_type': 'Dynamic (Default)'
            },
            'conservative': {
                'tp_levels': [1.3, 1.6, 2.0, 2.5, 3.5, 5.0],
                'tp_percentages': [30, 60, 100, 150, 250, 400],
                'sell_percentages': [12, 12, 13, 13, 12, 8],
                'formatted_tps': ["+30% → 12%", "+60% → 12%", "+100% → 13%", 
                                "+150% → 13%", "+250% → 12%", "+400% → 8%"],
                'moonbag_percent': 30,  # Default moonbag for mixed strategy
                'strategy_type': 'Conservative (Default)'
            },
            'trader_profile': 'Unknown',
            'personalization_data': default_personalization,
            # Legacy fields
            'avg_missed_profit': 50.0,
            'median_missed_profit': 50.0,
            'raw_avg_missed_profit': 50.0,
            # New fields
            'avg_max_potential': 50.0,
            'median_max_potential': 50.0,
            'avg_actual_missed': 50.0,
            'median_actual_missed': 50.0,
            'strategy_recommendation': 'Use Conservative TPs',
            'tp_recommendation': 'RECOMMEND_TP',
            'tp_confidence': 30,
            'expected_improvement': 20,
            'should_enable_tp': True,
            # New clear decision fields
            'clear_decision': 'USE_TP',
            'decision_reason': 'Insufficient data - TP recommended for safety',
            'decision_confidence': 30,
            'hit_probabilities': [60, 40, 25, 15, 8, 3]
        }
    
    def get_dbot_preset_config(self, tp_result: Dict, strategy: str = None) -> Dict:
        """
        Convert TP recommendations to DBot preset configuration
        
        Args:
            tp_result: Result from calculate_advanced_tp_recommendations
            strategy: 'conservative' or 'dynamic/aggressive', defaults to recommendation
            
        Returns:
            DBot preset configuration with stopEarnGroup
        """
        if strategy is None:
            strategy = tp_result.get('default_strategy', 'conservative')
        
        # Get the appropriate strategy config
        if strategy in ['aggressive', 'dynamic']:
            strategy_config = tp_result.get('dynamic', tp_result.get('aggressive', {}))
        else:
            strategy_config = tp_result.get('conservative', {})
        
        # Get the ladder config from the result
        tp_levels = strategy_config.get('tp_percentages', [])
        slices = strategy_config.get('sell_percentages', [])
        
        stop_earn_group = []
        for i in range(len(tp_levels)):
            stop_earn_group.append({
                "amountPercent": slices[i] / 100,  # Convert to decimal
                "pricePercent": tp_levels[i] / 100  # Convert to decimal
            })
        
        return {
            "stopEarnGroup": stop_earn_group,
            "strategy": strategy,
            "moonbag_percent": strategy_config.get('moonbag_percent', 10)
        }