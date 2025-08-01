"""
Initial Investment Tracker Service
Accurately tracks initial investment values for proper ROI calculation
"""
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from legacy_whad import log_info, log_warn, log_error, log_debug


class InitialInvestmentTracker:
    """Tracks and calculates accurate initial investment values"""
    
    @staticmethod
    def calculate_initial_investment(trades: List[Dict]) -> Dict[str, float]:
        """
        Calculate the true initial investment for a position
        
        Args:
            trades: List of trades for a position
            
        Returns:
            Dict with initial_investment and first_buy_timestamp
        """
        if not trades:
            return {
                'initial_investment': 0.0,
                'first_buy_timestamp': None,
                'first_buy_price': 0.0,
                'initial_tokens': 0.0
            }
        
        # Sort trades by timestamp
        sorted_trades = sorted(trades, key=lambda x: float(x.get('timestamp', 0)))
        
        # Find first buy
        first_buy = None
        for trade in sorted_trades:
            event = trade.get('event', '').lower()
            if event == 'buy':
                first_buy = trade
                break
        
        if not first_buy:
            return {
                'initial_investment': 0.0,
                'first_buy_timestamp': None,
                'first_buy_price': 0.0,
                'initial_tokens': 0.0
            }
        
        # Calculate initial investment from first buy
        try:
            # Get the amount in USD from the first buy
            initial_investment = float(first_buy.get('amount_usd', '0') or '0')
            
            # If amount_usd is not available, calculate from quote_amount
            if initial_investment < 1e-9:
                quote_amount = float(first_buy.get('quote_amount', '0') or '0')
                # Assuming quote is in SOL or other base currency
                # This is a fallback calculation
                initial_investment = quote_amount * 30  # Rough SOL price estimate
            
            # Get token amount
            base_amount = float(first_buy.get('base_amount', '0') or '0')
            
            # Calculate price per token
            price_per_token = initial_investment / base_amount if base_amount > 0 else 0
            
            return {
                'initial_investment': initial_investment,
                'first_buy_timestamp': float(first_buy.get('timestamp', 0)),
                'first_buy_price': price_per_token,
                'initial_tokens': base_amount
            }
            
        except Exception as e:
            log_error(f"Error calculating initial investment: {e}")
            return {
                'initial_investment': 0.0,
                'first_buy_timestamp': None,
                'first_buy_price': 0.0,
                'initial_tokens': 0.0
            }
    
    @staticmethod
    def calculate_position_roi_from_initial(
        initial_investment: float,
        current_value: float,
        realized_income: float = 0.0
    ) -> float:
        """
        Calculate ROI based on initial investment
        
        Args:
            initial_investment: The first buy amount
            current_value: Current value of holdings
            realized_income: Income from partial sells
            
        Returns:
            ROI percentage
        """
        if initial_investment <= 1e-9:
            # No investment, infinite return if there's value
            if current_value + realized_income > 1e-9:
                return 999999.0
            return 0.0
        
        total_value = current_value + realized_income
        roi = ((total_value - initial_investment) / initial_investment) * 100
        
        return round(roi, 2)
    
    @staticmethod
    def analyze_investment_pattern(trades: List[Dict]) -> Dict[str, any]:
        """
        Analyze the investment pattern to understand DCA vs single entry
        
        Args:
            trades: List of all trades
            
        Returns:
            Analysis of investment pattern
        """
        if not trades:
            return {
                'pattern': 'none',
                'total_buys': 0,
                'total_investment': 0.0,
                'average_buy_size': 0.0,
                'is_dca': False
            }
        
        # Analyze buy trades
        buy_trades = [t for t in trades if t.get('event', '').lower() == 'buy']
        
        if not buy_trades:
            return {
                'pattern': 'none',
                'total_buys': 0,
                'total_investment': 0.0,
                'average_buy_size': 0.0,
                'is_dca': False
            }
        
        # Calculate total investment and patterns
        total_investment = 0.0
        buy_amounts = []
        timestamps = []
        
        for trade in buy_trades:
            amount = float(trade.get('amount_usd', '0') or '0')
            if amount > 1e-9:
                total_investment += amount
                buy_amounts.append(amount)
                timestamps.append(float(trade.get('timestamp', 0)))
        
        if not buy_amounts:
            return {
                'pattern': 'none',
                'total_buys': 0,
                'total_investment': 0.0,
                'average_buy_size': 0.0,
                'is_dca': False
            }
        
        # Determine pattern
        avg_buy_size = total_investment / len(buy_amounts)
        
        # Check if DCA (multiple buys over time)
        is_dca = False
        pattern = 'single_entry'
        
        if len(buy_amounts) > 1:
            # Check time spread
            time_spread = max(timestamps) - min(timestamps)
            if time_spread > 3600:  # More than 1 hour between first and last buy
                is_dca = True
                pattern = 'dca'
            else:
                pattern = 'multiple_quick'
        
        return {
            'pattern': pattern,
            'total_buys': len(buy_amounts),
            'total_investment': total_investment,
            'average_buy_size': avg_buy_size,
            'is_dca': is_dca,
            'first_buy_amount': buy_amounts[0],
            'largest_buy_amount': max(buy_amounts),
            'time_spread_hours': (max(timestamps) - min(timestamps)) / 3600 if len(timestamps) > 1 else 0
        }
    
    @staticmethod
    def correct_roi_calculation(entry: Dict, trades: Optional[List[Dict]] = None) -> Dict[str, float]:
        """
        Correct ROI calculation for a position entry
        
        Args:
            entry: Position entry with standard fields
            trades: Optional list of trades for more accurate calculation
            
        Returns:
            Corrected metrics
        """
        try:
            # Get values from entry
            history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
            history_sold_income = float(entry.get('history_sold_income', '0') or '0')
            current_value = float(entry.get('usd_value', '0') or '0')
            balance = float(entry.get('balance', '0') or '0')
            
            # If we have trade history, use it for initial investment
            if trades:
                initial_data = InitialInvestmentTracker.calculate_initial_investment(trades)
                initial_investment = initial_data['initial_investment']
                
                # Use initial investment if available and reasonable
                if initial_investment > 1e-9 and initial_investment <= history_bought_cost:
                    # Calculate ROI based on initial investment
                    total_return = history_sold_income + current_value
                    roi_from_initial = InitialInvestmentTracker.calculate_position_roi_from_initial(
                        initial_investment,
                        current_value,
                        history_sold_income
                    )
                    
                    return {
                        'initial_investment': initial_investment,
                        'total_investment': history_bought_cost,
                        'total_return': total_return,
                        'roi_from_initial': roi_from_initial,
                        'roi_from_total': ((total_return - history_bought_cost) / history_bought_cost * 100) if history_bought_cost > 1e-9 else 0.0,
                        'method': 'initial_investment'
                    }
            
            # Fallback to standard calculation
            if history_bought_cost > 1e-9:
                total_return = history_sold_income + current_value
                roi = ((total_return - history_bought_cost) / history_bought_cost) * 100
                
                return {
                    'initial_investment': history_bought_cost,  # Assume all investment is initial
                    'total_investment': history_bought_cost,
                    'total_return': total_return,
                    'roi_from_initial': roi,
                    'roi_from_total': roi,
                    'method': 'standard'
                }
            
            # No investment
            return {
                'initial_investment': 0.0,
                'total_investment': 0.0,
                'total_return': history_sold_income + current_value,
                'roi_from_initial': 0.0,
                'roi_from_total': 0.0,
                'method': 'no_investment'
            }
            
        except Exception as e:
            log_error(f"Error in ROI correction: {e}")
            return {
                'initial_investment': 0.0,
                'total_investment': 0.0,
                'total_return': 0.0,
                'roi_from_initial': 0.0,
                'roi_from_total': 0.0,
                'method': 'error'
            }


# Singleton instance
initial_investment_tracker = InitialInvestmentTracker()