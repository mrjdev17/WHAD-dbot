"""
Metrics Correction Service
Provides accurate calculations for trading metrics
"""
from typing import Dict, List, Tuple, Optional
import numpy as np
from legacy_whad import log_info, log_warn, log_debug


class MetricsCorrector:
    """Corrects and validates trading metrics calculations"""
    
    @staticmethod
    def calculate_accurate_roi(investment: float, returns: float) -> float:
        """Calculate ROI with proper handling of edge cases"""
        if investment <= 1e-9:
            # No significant investment
            if returns > 1e-9:
                return 999999.0  # Infinite return
            elif returns < -1e-9:
                return -100.0  # Total loss
            else:
                return 0.0  # No activity
        
        roi = ((returns - investment) / investment) * 100
        
        # Cap extreme values
        if roi > 999999.0:
            return 999999.0
        elif roi < -100.0:
            return -100.0  # Can't lose more than 100%
        else:
            return round(roi, 2)
    
    @staticmethod
    def separate_realized_unrealized_metrics(wallet_data: List[Dict]) -> Dict:
        """Separate realized and unrealized metrics for clearer analysis"""
        metrics = {
            'realized': {
                'investment': 0.0,
                'returns': 0.0,
                'pnl': 0.0,
                'roi': 0.0,
                'trades': 0
            },
            'unrealized': {
                'investment': 0.0,
                'current_value': 0.0,
                'pnl': 0.0,
                'roi': 0.0,
                'positions': 0
            },
            'combined': {
                'total_investment': 0.0,
                'total_returns': 0.0,
                'total_pnl': 0.0,
                'overall_roi': 0.0
            }
        }
        
        for entry in wallet_data:
            try:
                # Extract values
                history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
                history_sold_income = float(entry.get('history_sold_income', '0') or '0')
                current_value = float(entry.get('usd_value', '0') or '0')
                balance = float(entry.get('balance', '0') or '0')
                realized_profit = float(entry.get('realized_profit', '0') or '0')
                unrealized_profit = float(entry.get('unrealized_profit', '0') or '0')
                
                # Skip irrelevant entries
                if history_bought_cost < 1e-9 and history_sold_income < 1e-9 and current_value < 1e-9:
                    continue
                
                # Categorize position
                if balance > 1e-9:
                    # Open position
                    metrics['unrealized']['positions'] += 1
                    metrics['unrealized']['investment'] += history_bought_cost
                    metrics['unrealized']['current_value'] += current_value
                    metrics['unrealized']['pnl'] += unrealized_profit
                    
                    # Realized portion (from partial sells)
                    if history_sold_income > 1e-9:
                        metrics['realized']['investment'] += history_bought_cost * (history_sold_income / (history_sold_income + current_value))
                        metrics['realized']['returns'] += history_sold_income
                        metrics['realized']['pnl'] += realized_profit
                        metrics['realized']['trades'] += 1
                else:
                    # Closed position
                    metrics['realized']['trades'] += 1
                    metrics['realized']['investment'] += history_bought_cost
                    metrics['realized']['returns'] += history_sold_income
                    metrics['realized']['pnl'] += realized_profit
                
            except Exception as e:
                log_warn(f"Error processing entry for metrics correction: {e}")
                continue
        
        # Calculate ROIs
        metrics['realized']['roi'] = MetricsCorrector.calculate_accurate_roi(
            metrics['realized']['investment'],
            metrics['realized']['returns']
        )
        
        metrics['unrealized']['roi'] = MetricsCorrector.calculate_accurate_roi(
            metrics['unrealized']['investment'],
            metrics['unrealized']['current_value']
        )
        
        # Combined metrics
        metrics['combined']['total_investment'] = metrics['realized']['investment'] + metrics['unrealized']['investment']
        metrics['combined']['total_returns'] = metrics['realized']['returns'] + metrics['unrealized']['current_value']
        metrics['combined']['total_pnl'] = metrics['realized']['pnl'] + metrics['unrealized']['pnl']
        metrics['combined']['overall_roi'] = MetricsCorrector.calculate_accurate_roi(
            metrics['combined']['total_investment'],
            metrics['combined']['total_returns']
        )
        
        return metrics
    
    @staticmethod
    def validate_metrics_consistency(metrics: Dict) -> List[str]:
        """Validate that metrics are internally consistent"""
        issues = []
        
        # Check win rate vs ROI consistency
        if 'winrate' in metrics and 'overall_roi' in metrics:
            winrate = metrics['winrate']
            roi = metrics['overall_roi']
            
            # High win rate but negative ROI suggests calculation error
            if winrate > 60 and roi < -20:
                issues.append(f"Inconsistent: Win rate {winrate:.1f}% but ROI {roi:.1f}%")
            
            # Low win rate but very positive ROI might be okay (few big wins)
            # But extreme cases suggest error
            if winrate < 20 and roi > 500:
                issues.append(f"Unusual: Win rate {winrate:.1f}% but ROI {roi:.1f}%")
        
        # Check investment vs return consistency
        if 'total_investment' in metrics and 'total_return' in metrics:
            investment = metrics['total_investment']
            returns = metrics['total_return']
            
            if investment > 1e-9:
                calculated_roi = ((returns - investment) / investment) * 100
                if 'overall_roi' in metrics:
                    stated_roi = metrics['overall_roi']
                    if abs(calculated_roi - stated_roi) > 1.0:
                        issues.append(f"ROI mismatch: Calculated {calculated_roi:.2f}% vs Stated {stated_roi:.2f}%")
        
        # Check P&L consistency
        if all(k in metrics for k in ['total_realized_pnl_api', 'total_unrealized_pnl_api', 'net_pnl_sum_components_usd']):
            expected_net = metrics['total_realized_pnl_api'] + metrics['total_unrealized_pnl_api']
            stated_net = metrics['net_pnl_sum_components_usd']
            if abs(expected_net - stated_net) > 1.0:
                issues.append(f"P&L mismatch: Expected ${expected_net:.2f} vs Stated ${stated_net:.2f}")
        
        # Check trade counts
        if all(k in metrics for k in ['winning_trades', 'losing_trades', 'total_tokens_traded']):
            closed_trades = metrics['winning_trades'] + metrics['losing_trades']
            total_positions = metrics['total_tokens_traded']
            
            if closed_trades > total_positions:
                issues.append(f"Trade count error: {closed_trades} closed trades > {total_positions} total positions")
        
        return issues
    
    @staticmethod
    def apply_corrections(original_metrics: Dict, wallet_data: List[Dict]) -> Dict:
        """Apply corrections to metrics"""
        # Make a copy
        corrected = original_metrics.copy()
        
        # Get separated metrics
        separated = MetricsCorrector.separate_realized_unrealized_metrics(wallet_data)
        
        # Update with corrected values
        corrected['total_investment_corrected'] = separated['combined']['total_investment']
        corrected['total_return_corrected'] = separated['combined']['total_returns']
        corrected['overall_roi_corrected'] = separated['combined']['overall_roi']
        
        # Add detailed breakdown
        corrected['realized_metrics'] = separated['realized']
        corrected['unrealized_metrics'] = separated['unrealized']
        
        # Validate
        issues = MetricsCorrector.validate_metrics_consistency(corrected)
        if issues:
            corrected['validation_issues'] = issues
            for issue in issues:
                log_warn(f"Metric validation issue: {issue}")
        
        # Log corrections
        if abs(corrected.get('overall_roi', 0) - corrected['overall_roi_corrected']) > 1.0:
            log_info(f"ROI Correction: {corrected.get('overall_roi', 0):.2f}% -> {corrected['overall_roi_corrected']:.2f}%")
        
        return corrected