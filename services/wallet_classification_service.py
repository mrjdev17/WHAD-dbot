"""
Wallet Classification Service
Analyzes wallet trading patterns to classify behavior and calculate capture rates
Independent of TP algorithm selection
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class WalletClassificationService:
    """Service for classifying wallet behavior and calculating trading metrics"""
    
    # Classification thresholds
    BETA_LOWER_CONF = 0.80       # 80% CI for HR60 test
    HR60_THRESHOLD = 0.35        # Minimum HR60 for COPY_ONLY (relaxed from 0.50)
    TAIL_MISS_THRESHOLD = 0.25   # Maximum tail miss for COPY_ONLY (relaxed from 0.15)
    
    # Consistency thresholds
    CONSISTENCY_HIGH = 0.70
    CONSISTENCY_LOW = 0.30
    
    def classify_wallet(self, trades: List[Dict]) -> Dict:
        """
        Classify wallet based on trading performance
        
        Args:
            trades: List of trade dictionaries with profit data
            
        Returns:
            Dictionary with classification results
        """
        if not trades:
            return self._default_classification()
        
        # Convert to DataFrame for analysis
        df = pd.DataFrame(trades)
        closed_trades = df[df['status'].str.lower() == 'closed'].copy()
        
        if closed_trades.empty:
            return self._default_classification()
        
        # Calculate key metrics
        g_real = closed_trades['position_pnl_roi_percent']
        actual_missed = closed_trades.get('actual_missed_profit_percent', 0)
        mfe = g_real + actual_missed
        
        # Calculate capture rate
        capture_rates = self._calculate_capture_rates(g_real, mfe)
        
        # Calculate HR60 (hit rate of capturing >= 60% of max profit)
        hr60 = capture_rates['hr60']
        
        # Calculate tail miss rate
        tail_miss = self._calculate_tail_miss(mfe, capture_rates['individual_captures'])
        
        # Lower bound of HR60 confidence interval
        lb60 = self._beta_lower_bound(
            int(capture_rates['hr60_count']), 
            len(closed_trades)
        )
        
        # Make classification decision
        if lb60 >= self.HR60_THRESHOLD and tail_miss <= self.TAIL_MISS_THRESHOLD:
            decision = "COPY_SELLS_ONLY"
            reason = f"Manual trading working well - You're capturing most profits effectively"
        else:
            decision = "USE_TP"
            if lb60 < self.HR60_THRESHOLD:
                # User-friendly message focusing on benefits
                avg_capture = int(capture_rates['median'] * 100)
                reason = f"TP recommended - You typically capture {avg_capture}% of potential profits. TPs can help lock in more gains"
            else:
                # Tail miss issue - explain in simple terms
                reason = f"TP recommended - Missing profit on major opportunities. TPs can secure gains on big moves"
        
        # Determine consistency profile
        consistency = self._calculate_consistency(actual_missed)
        
        return {
            'decision': decision,
            'reason': reason,
            'capture_rate': capture_rates['median'] * 100,  # Using median for more robust metric
            'hr60': hr60 * 100,
            'tail_miss_rate': tail_miss * 100,
            'consistency_profile': consistency['profile'],
            'consistency_score': consistency['score'],
            'trades_analyzed': len(closed_trades),
            'confidence': self._calculate_confidence(lb60, len(closed_trades))
        }
    
    def _calculate_capture_rates(self, realized: pd.Series, mfe: pd.Series) -> Dict:
        """Calculate various capture rate metrics"""
        # Individual capture rates
        individual_captures = np.clip(realized / mfe.replace(0, np.nan), 0, 1)
        
        # Remove NaN values
        valid_captures = individual_captures.dropna()
        
        if valid_captures.empty:
            return {
                'average': 0.5,
                'median': 0.5,
                'hr60': 0,
                'hr60_count': 0,
                'individual_captures': individual_captures
            }
        
        # Calculate metrics
        hr60_mask = valid_captures >= 0.60  # Changed from 0.70 to 0.60
        
        return {
            'average': valid_captures.mean(),
            'median': valid_captures.median(),  # Using median as primary metric
            'hr60': hr60_mask.mean(),
            'hr60_count': hr60_mask.sum(),
            'individual_captures': individual_captures
        }
    
    def _calculate_tail_miss(self, mfe: pd.Series, captures: pd.Series) -> float:
        """Calculate tail miss rate (high MFE trades with low capture)"""
        if mfe.empty:
            return 0
        
        # Identify tail trades (top 10% MFE)
        tail_threshold = mfe.quantile(0.90)
        tail_trades = mfe >= tail_threshold
        
        # Check capture rate for tail trades
        if not tail_trades.any():
            return 0
        
        tail_captures = captures[tail_trades]
        low_capture = (tail_captures <= 0.25).sum()  # More lenient: was 0.30
        
        return low_capture / len(tail_trades)
    
    def _calculate_consistency(self, missed_profits: pd.Series) -> Dict:
        """Determine trader consistency based on missed profit patterns"""
        if missed_profits.empty or len(missed_profits) < 3:
            return {'profile': 'moderate', 'score': 0.5}
        
        # Calculate median and MAD
        med = missed_profits.median()
        mad = (missed_profits - med).abs().median()
        
        # Consistency score: 1 = perfectly consistent, 0 = highly erratic
        score = 1 - mad / med if med > 0 else 0
        
        if score > self.CONSISTENCY_HIGH:
            profile = "consistent"
        elif score < self.CONSISTENCY_LOW:
            profile = "erratic"
        else:
            profile = "moderate"
        
        return {'profile': profile, 'score': score}
    
    def _beta_lower_bound(self, successes: int, trials: int, conf: float = None) -> float:
        """Calculate lower bound of beta distribution confidence interval"""
        if conf is None:
            conf = self.BETA_LOWER_CONF
            
        try:
            from scipy.stats import beta
            return beta.ppf((1 - conf) / 2, successes + 1, trials - successes + 1)
        except ImportError:
            # Simplified Wilson score interval as fallback
            if trials == 0:
                return 0
            p = successes / trials
            z = 1.28  # 80% confidence
            denominator = 1 + z**2 / trials
            center = (p + z**2 / (2 * trials)) / denominator
            margin = z * np.sqrt(p * (1 - p) / trials + z**2 / (4 * trials**2)) / denominator
            return max(0, center - margin)
    
    def _calculate_confidence(self, lb60: float, trade_count: int) -> float:
        """Calculate confidence score for the classification"""
        # Base confidence on statistical significance
        base_confidence = min(lb60 * 100, 95)
        
        # Adjust for sample size (less harsh penalties)
        if trade_count < 10:
            confidence = base_confidence * 0.8  # Was 0.7
        elif trade_count < 20:
            confidence = base_confidence * 0.9  # Was 0.85
        else:
            confidence = base_confidence
        
        return max(40, min(95, confidence))  # Minimum 40% instead of 30%
    
    def _default_classification(self) -> Dict:
        """Default classification when no data available"""
        return {
            'decision': 'USE_TP',
            'reason': 'Insufficient trade data for classification',
            'capture_rate': 50,
            'hr60': 0,
            'tail_miss_rate': 0,
            'consistency_profile': 'unknown',
            'consistency_score': 0,
            'trades_analyzed': 0,
            'confidence': 30
        }
    
    def get_trader_profile(self, classification: Dict, metrics: Dict) -> str:
        """
        Determine trader profile based on classification and metrics
        
        Args:
            classification: Classification results
            metrics: Wallet metrics (winrate, avg ROI, etc.)
            
        Returns:
            Trader profile string
        """
        if classification['decision'] == 'COPY_SELLS_ONLY':
            return 'Expert Trader'
        
        consistency = classification['consistency_profile']
        capture_rate = classification['capture_rate']
        winrate = metrics.get('winrate', 50)
        
        if consistency == 'consistent' and capture_rate > 60:
            return 'Disciplined Trader'
        elif consistency == 'erratic' and winrate < 40:
            return 'Novice Trader'
        elif capture_rate < 30:
            return 'Diamond Hands'
        elif capture_rate > 70:
            return 'Paper Hands'
        else:
            return 'Average Trader'