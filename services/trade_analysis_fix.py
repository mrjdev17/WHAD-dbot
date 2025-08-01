"""
Trade Analysis Fix Service
Corrects the logic for analyzing open vs closed trades
"""
from typing import Dict, List, Tuple, Optional
from legacy_whad import log_info, log_warn, log_error, log_debug


class TradeAnalyzer:
    """Properly analyzes trades distinguishing between open and closed positions"""
    
    @staticmethod
    def categorize_trade(entry: Dict) -> str:
        """Determine if a trade is open, closed, or irrelevant"""
        try:
            # Get key values
            balance = float(entry.get('balance', '0') or '0')
            history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
            history_sold_income = float(entry.get('history_sold_income', '0') or '0')
            cost_of_current = float(entry.get('cost', '0') or '0')
            current_usd_value = float(entry.get('usd_value', '0') or '0')
            
            # Token has balance - it's open
            if balance > 1e-9:
                # Must have some cost basis to be a valid open position
                if history_bought_cost > 1e-9 or cost_of_current > 1e-9:
                    return 'open'
                else:
                    # Has balance but no cost - might be airdrop or error
                    return 'irrelevant'
            
            # No balance - check if it was ever traded
            if history_bought_cost > 1e-9:
                # Had buys in the past
                if history_sold_income > 1e-9:
                    # Also had sells - proper closed position
                    return 'closed'
                else:
                    # Only buys, no sells, no balance - might be rug/burn
                    # Still count as closed since no balance remains
                    return 'closed_loss'
            
            # No significant activity
            return 'irrelevant'
            
        except Exception as e:
            log_error(f"Error categorizing trade: {e}")
            return 'irrelevant'
    
    @staticmethod
    def analyze_position_pnl(entry: Dict, category: str) -> Tuple[float, float, str]:
        """
        Analyze P&L for a position
        Returns: (realized_pnl, unrealized_pnl, status)
        """
        realized_pnl = float(entry.get('realized_profit', '0') or '0')
        unrealized_pnl = float(entry.get('unrealized_profit', '0') or '0')
        
        if category == 'open':
            # Open position - has both realized (from partial sells) and unrealized
            return realized_pnl, unrealized_pnl, 'open'
        
        elif category == 'closed':
            # Properly closed - only realized P&L matters
            return realized_pnl, 0.0, 'closed'
        
        elif category == 'closed_loss':
            # Position with only buys, no sells - total loss
            history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
            # Realized loss is negative of investment
            return -history_bought_cost, 0.0, 'closed_loss'
        
        else:
            return 0.0, 0.0, 'irrelevant'
    
    @staticmethod
    def calculate_position_metrics(entry: Dict, category: str) -> Dict:
        """Calculate comprehensive metrics for a position"""
        metrics = {
            'category': category,
            'symbol': entry.get('token', {}).get('symbol', 'Unknown'),
            'is_open': category == 'open',
            'is_closed': category in ['closed', 'closed_loss'],
            'has_sells': float(entry.get('history_sold_income', '0') or '0') > 1e-9,
            'balance': float(entry.get('balance', '0') or '0'),
            'investment': 0.0,
            'current_value': 0.0,
            'realized_pnl': 0.0,
            'unrealized_pnl': 0.0,
            'total_pnl': 0.0,
            'roi_percent': 0.0,
            'is_winner': False,
            'buy_count': int(entry.get('buy_30d', 0)),
            'sell_count': int(entry.get('sell_30d', 0))
        }
        
        # Calculate investment
        history_bought_cost = float(entry.get('history_bought_cost', '0') or '0')
        cost_of_current = float(entry.get('cost', '0') or '0')
        history_sold_income = float(entry.get('history_sold_income', '0') or '0')
        
        # Primary investment is historical bought cost
        if history_bought_cost > 1e-9:
            metrics['investment'] = history_bought_cost
        # Fallback to current cost if no history but has current holdings
        elif cost_of_current > 1e-9 and history_sold_income < 1e-9:
            metrics['investment'] = cost_of_current
        
        # Current value for open positions
        if category == 'open':
            metrics['current_value'] = float(entry.get('usd_value', '0') or '0')
        
        # Get P&L
        realized_pnl, unrealized_pnl, status = TradeAnalyzer.analyze_position_pnl(entry, category)
        metrics['realized_pnl'] = realized_pnl
        metrics['unrealized_pnl'] = unrealized_pnl
        metrics['total_pnl'] = realized_pnl + unrealized_pnl
        
        # Calculate ROI
        if metrics['investment'] > 1e-9:
            metrics['roi_percent'] = (metrics['total_pnl'] / metrics['investment']) * 100
        elif metrics['total_pnl'] > 0:
            metrics['roi_percent'] = float('inf')
        
        # Determine if winner - only for closed positions
        if category in ['closed', 'closed_loss']:
            metrics['is_winner'] = metrics['total_pnl'] > 1e-9
        
        return metrics
    
    @staticmethod
    def analyze_all_trades(wallet_data: List[Dict]) -> Dict:
        """Analyze all trades and return corrected metrics"""
        results = {
            'total_positions': 0,
            'open_positions': [],
            'closed_positions': [],
            'winning_trades': 0,  # Only closed positions
            'losing_trades': 0,   # Only closed positions
            'open_with_profit': 0,
            'open_with_loss': 0,
            'total_investment': 0.0,
            'total_realized_pnl': 0.0,
            'total_unrealized_pnl': 0.0,
            'positions_by_category': {
                'open': 0,
                'closed': 0,
                'closed_loss': 0,
                'irrelevant': 0
            }
        }
        
        for entry in wallet_data:
            # Categorize the trade
            category = TradeAnalyzer.categorize_trade(entry)
            results['positions_by_category'][category] += 1
            
            if category == 'irrelevant':
                continue
            
            # Get detailed metrics
            position_metrics = TradeAnalyzer.calculate_position_metrics(entry, category)
            
            # Update counts
            results['total_positions'] += 1
            results['total_investment'] += position_metrics['investment']
            results['total_realized_pnl'] += position_metrics['realized_pnl']
            results['total_unrealized_pnl'] += position_metrics['unrealized_pnl']
            
            # Categorize by status
            if position_metrics['is_open']:
                results['open_positions'].append(position_metrics)
                if position_metrics['total_pnl'] > 0:
                    results['open_with_profit'] += 1
                else:
                    results['open_with_loss'] += 1
            
            elif position_metrics['is_closed']:
                results['closed_positions'].append(position_metrics)
                if position_metrics['is_winner']:
                    results['winning_trades'] += 1
                else:
                    results['losing_trades'] += 1
        
        # Calculate win rate (only for closed positions)
        total_closed = results['winning_trades'] + results['losing_trades']
        results['win_rate'] = (results['winning_trades'] / total_closed * 100) if total_closed > 0 else 0.0
        
        # Log summary
        log_info(f"Trade Analysis Complete: {results['total_positions']} positions " +
                f"({len(results['open_positions'])} open, {len(results['closed_positions'])} closed)")
        log_info(f"Closed trades: {results['winning_trades']} wins, {results['losing_trades']} losses " +
                f"(Win rate: {results['win_rate']:.1f}%)")
        log_info(f"Open positions: {results['open_with_profit']} profitable, {results['open_with_loss']} at loss")
        
        return results


def fix_calculate_metrics(original_metrics_func):
    """Decorator to fix the calculate_metrics function"""
    def fixed_calculate_metrics(all_wallet_data: List[Dict]) -> Dict:
        # Call original function first
        metrics = original_metrics_func(all_wallet_data)
        
        # Analyze trades properly
        trade_analysis = TradeAnalyzer.analyze_all_trades(all_wallet_data)
        
        # Override incorrect values
        metrics['winning_trades'] = trade_analysis['winning_trades']
        metrics['losing_trades'] = trade_analysis['losing_trades']
        metrics['num_open_positions'] = len(trade_analysis['open_positions'])
        
        # Recalculate win rate based on closed positions only
        total_closed = metrics['winning_trades'] + metrics['losing_trades']
        if total_closed > 0:
            metrics['winrate'] = (metrics['winning_trades'] / total_closed) * 100
        else:
            metrics['winrate'] = 0.0
        
        # Add new fields for clarity
        metrics['open_positions_detail'] = trade_analysis['open_positions']
        metrics['closed_positions_detail'] = trade_analysis['closed_positions']
        metrics['positions_by_category'] = trade_analysis['positions_by_category']
        
        log_info(f"[Fixed Metrics] Wins: {metrics['winning_trades']}, Losses: {metrics['losing_trades']}, " +
                f"Win Rate: {metrics['winrate']:.1f}%, Open: {metrics['num_open_positions']}")
        
        return metrics
    
    return fixed_calculate_metrics