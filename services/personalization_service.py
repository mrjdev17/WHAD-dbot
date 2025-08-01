"""
Personalization Service
Calculates personalization data for TP recommendations
Independent of TP algorithm implementation
"""

import numpy as np
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class PersonalizationService:
    """Service for calculating personalization metrics and data"""
    
    def calculate_personalization_data(self, trades: List[Dict], classification: Dict, 
                                     wallet_metrics: Dict) -> Dict:
        """
        Calculate comprehensive personalization data for TP recommendations
        
        Args:
            trades: List of trade dictionaries
            classification: Wallet classification results
            wallet_metrics: Overall wallet performance metrics
            
        Returns:
            Dictionary with personalization data
        """
        # Filter closed trades
        closed_trades = [t for t in trades if t.get('status', '').lower() == 'closed']
        
        if not closed_trades:
            return self._default_personalization_data(wallet_metrics)
        
        # Calculate profit metrics
        profit_metrics = self._calculate_profit_metrics(closed_trades)
        
        # Build personalization data
        personalization_data = {
            'capture_rate': classification.get('capture_rate', 50),
            'trades_analyzed': len(closed_trades),
            'avg_realized_profit': profit_metrics['avg_realized'],
            'avg_missed_profit': profit_metrics['avg_missed'],
            'median_realized_profit': profit_metrics['median_realized'],
            'median_missed_profit': profit_metrics['median_missed'],
            'max_realized_profit': profit_metrics['max_realized'],
            'max_missed_profit': profit_metrics['max_missed'],
            'profit_consistency': profit_metrics['consistency'],
            'trader_profile': classification.get('consistency_profile', 'unknown'),
            'classification': classification.get('decision', 'USE_TP'),
            'confidence': classification.get('confidence', 50)
        }
        
        # Add time-based analysis
        time_analysis = self._analyze_trading_times(closed_trades)
        personalization_data.update(time_analysis)
        
        # Add streak analysis
        streak_info = self._analyze_streaks(closed_trades)
        personalization_data.update(streak_info)
        
        return personalization_data
    
    def _calculate_profit_metrics(self, trades: List[Dict]) -> Dict:
        """Calculate detailed profit metrics from trades"""
        realized_profits = []
        missed_profits = []
        
        for trade in trades:
            realized = trade.get('position_pnl_roi_percent', 0)
            missed = trade.get('actual_missed_profit_percent', 0)
            
            realized_profits.append(realized)
            missed_profits.append(missed)
        
        # Convert to numpy arrays
        realized = np.array(realized_profits)
        missed = np.array(missed_profits)
        
        # Calculate metrics
        metrics = {
            'avg_realized': float(np.mean(realized)),
            'avg_missed': float(np.mean(missed)),
            'median_realized': float(np.median(realized)),
            'median_missed': float(np.median(missed)),
            'max_realized': float(np.max(realized)) if len(realized) > 0 else 0,
            'max_missed': float(np.max(missed)) if len(missed) > 0 else 0,
            'consistency': self._calculate_profit_consistency(realized)
        }
        
        return metrics
    
    def _calculate_profit_consistency(self, profits: np.ndarray) -> float:
        """Calculate how consistent profit-taking is"""
        if len(profits) < 3:
            return 0.5
        
        # Calculate coefficient of variation
        mean_profit = np.mean(profits)
        if mean_profit <= 0:
            return 0.3
        
        std_profit = np.std(profits)
        cv = std_profit / abs(mean_profit)
        
        # Convert to 0-1 scale (lower CV = higher consistency)
        consistency = max(0, min(1, 1 - cv))
        
        return float(consistency)
    
    def _analyze_trading_times(self, trades: List[Dict]) -> Dict:
        """Analyze trading patterns over time"""
        hold_times = []
        
        for trade in trades:
            hold_time = trade.get('hold_time_minutes_current_or_final', 0)
            if hold_time > 0:
                hold_times.append(hold_time)
        
        if not hold_times:
            return {
                'avg_hold_time_mins': 0,
                'median_hold_time_mins': 0,
                'quick_trade_percentage': 0
            }
        
        hold_array = np.array(hold_times)
        
        # Calculate percentage of quick trades (< 60 minutes)
        quick_trades = np.sum(hold_array < 60) / len(hold_array) * 100
        
        return {
            'avg_hold_time_mins': float(np.mean(hold_array)),
            'median_hold_time_mins': float(np.median(hold_array)),
            'quick_trade_percentage': float(quick_trades)
        }
    
    def _analyze_streaks(self, trades: List[Dict]) -> Dict:
        """Analyze winning and losing streaks"""
        if not trades:
            return {
                'current_streak': 0,
                'max_win_streak': 0,
                'max_loss_streak': 0
            }
        
        # Sort trades by time (assuming they're in chronological order)
        profits = [t.get('position_pnl_roi_percent', 0) for t in trades]
        
        # Calculate streaks
        current_streak = 0
        max_win_streak = 0
        max_loss_streak = 0
        current_win_streak = 0
        current_loss_streak = 0
        
        for profit in profits:
            if profit > 0:
                current_win_streak += 1
                current_loss_streak = 0
                current_streak = current_win_streak
                max_win_streak = max(max_win_streak, current_win_streak)
            elif profit < 0:
                current_loss_streak += 1
                current_win_streak = 0
                current_streak = -current_loss_streak
                max_loss_streak = max(max_loss_streak, current_loss_streak)
        
        return {
            'current_streak': current_streak,
            'max_win_streak': max_win_streak,
            'max_loss_streak': max_loss_streak
        }
    
    def _default_personalization_data(self, wallet_metrics: Dict) -> Dict:
        """Return default personalization data when no trades available"""
        return {
            'capture_rate': 50,
            'trades_analyzed': 0,
            'avg_realized_profit': wallet_metrics.get('avg_trade_roi', 0),
            'avg_missed_profit': 50,
            'median_realized_profit': wallet_metrics.get('median_trade_roi', 0),
            'median_missed_profit': 50,
            'max_realized_profit': 0,
            'max_missed_profit': 0,
            'profit_consistency': 0.5,
            'trader_profile': 'unknown',
            'classification': 'USE_TP',
            'confidence': 30,
            'avg_hold_time_mins': wallet_metrics.get('avg_hold_time_mins', 0),
            'median_hold_time_mins': wallet_metrics.get('median_hold_time_mins', 0),
            'quick_trade_percentage': 0,
            'current_streak': 0,
            'max_win_streak': 0,
            'max_loss_streak': 0
        }
    
    def format_for_frontend(self, personalization_data: Dict) -> Dict:
        """
        Format personalization data for frontend display
        Ensures all expected fields are present with proper formatting
        """
        # Ensure all percentage fields are properly formatted
        formatted = personalization_data.copy()
        
        # Round percentage fields
        percentage_fields = ['capture_rate', 'avg_realized_profit', 'avg_missed_profit',
                           'median_realized_profit', 'median_missed_profit', 
                           'quick_trade_percentage', 'confidence']
        
        for field in percentage_fields:
            if field in formatted:
                formatted[field] = round(formatted[field], 1)
        
        # Round time fields
        time_fields = ['avg_hold_time_mins', 'median_hold_time_mins']
        for field in time_fields:
            if field in formatted:
                formatted[field] = round(formatted[field], 1)
        
        # Ensure all required fields exist
        required_fields = {
            'capture_rate': 50,
            'trades_analyzed': 0,
            'avg_realized_profit': 0,
            'avg_missed_profit': 50,
            'confidence': 30,
            'trader_profile': 'unknown',
            'classification': 'USE_TP'
        }
        
        for field, default in required_fields.items():
            if field not in formatted:
                formatted[field] = default
        
        return formatted