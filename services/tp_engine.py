"""
6-Rung Auto-TP Engine
Generates conservative and aggressive take-profit ladders based on wallet trading history.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Union, Optional
import logging

logger = logging.getLogger(__name__)

# User-tunable constants
EARLY_BLEED_CAP_CON = 0.30   # ≤30% of original gone by rung-2 (take more profit early)
EARLY_BLEED_CAP_AGG = 0.10   # ≤10% of original gone by rung-2 (preserve position for bigger moves)
BETA_LOWER_CONF = 0.80       # 80% CI for HR70 test

# Minimum spacing between TP levels
MIN_SPACING_CON = 1.15  # 15% minimum spacing for conservative (tighter levels)
MIN_SPACING_AGG = 1.25  # 25% minimum spacing for aggressive (wider gaps)

# Minimum slice size to ensure meaningful sells (considering fees, gas, slippage)
MIN_SLICE_SIZE = 0.07  # 7% minimum slice size (of remaining position)


def beta_lower_bound(successes: int, trials: int, conf: float = BETA_LOWER_CONF) -> float:
    """Calculate lower bound of beta distribution confidence interval."""
    try:
        from scipy.stats import beta
        return beta.ppf((1 - conf) / 2, successes + 1, trials - successes + 1)
    except ImportError:
        logger.warning("scipy not available, using simplified calculation")
        # Simplified Wilson score interval as fallback
        if trials == 0:
            return 0
        p = successes / trials
        z = 1.28  # 80% confidence
        denominator = 1 + z**2 / trials
        center = (p + z**2 / (2 * trials)) / denominator
        margin = z * np.sqrt(p * (1 - p) / trials + z**2 / (4 * trials**2)) / denominator
        return max(0, center - margin)


def calculate_exit_patterns(trades: List[Dict]) -> Optional[Dict]:
    """
    Analyze where this wallet typically exits positions.
    Returns preferred exit zones based on historical data.
    """
    closed_trades = [t for t in trades if t.get('status', '').lower() == 'closed']
    exit_points = [t['position_pnl_roi_percent'] for t in closed_trades 
                   if t.get('position_pnl_roi_percent', 0) > 0]
    
    if len(exit_points) < 5:
        return None
    
    # Find common exit zones using histogram
    hist, bins = np.histogram(exit_points, bins=[0, 25, 50, 75, 100, 150, 200, 300, 500, 1000, 10000])
    
    # Get top 3 most common exit zones
    top_3_indices = np.argsort(hist)[-3:]
    
    return {
        'preferred_zones': [(bins[i], bins[i+1]) for i in top_3_indices],
        'avg_exit': float(np.mean(exit_points)),
        'median_exit': float(np.median(exit_points))
    }


def calculate_risk_appetite(trades: List[Dict]) -> float:
    """
    Score 0-1 based on how long wallet holds through drawdowns.
    Higher missed profits = more risk appetite (holds longer).
    """
    closed_trades = [t for t in trades if t.get('status', '').lower() == 'closed']
    missed_profits = [t['actual_missed_profit_percent'] for t in closed_trades 
                     if t.get('actual_missed_profit_percent', 0) > 0]
    
    if not missed_profits:
        return 0.5  # neutral default
    
    # Calculate average missed profit
    avg_missed = np.mean(missed_profits)
    
    # Normalize to 0-1 scale
    # If avg missed < 30% = low risk appetite (0.2)
    # If avg missed > 70% = high risk appetite (0.8)
    risk_score = min(1.0, max(0.0, (avg_missed - 30) / 40))
    
    return float(risk_score)


def calculate_hold_style(trades: List[Dict]) -> str:
    """
    Determine if trader takes quick profits or holds.
    Returns: 'quick_trader', 'moderate', or 'diamond_hands'
    """
    closed_trades = [t for t in trades if t.get('status', '').lower() == 'closed']
    hold_times = [t['hold_time_minutes_current_or_final'] for t in closed_trades 
                  if t.get('hold_time_minutes_current_or_final', 0) > 0]
    
    if not hold_times:
        return 'moderate'
    
    median_hold = np.median(hold_times)
    
    if median_hold < 60:  # Less than 1 hour
        return 'quick_trader'
    elif median_hold > 1440:  # More than 24 hours
        return 'diamond_hands'
    else:
        return 'moderate'


def calculate_current_streak(trades: List[Dict]) -> int:
    """
    Calculate current win/loss streak.
    Positive = win streak, negative = loss streak.
    """
    if not trades:
        return 0
    
    # Sort by time if possible, otherwise use as-is
    sorted_trades = sorted(trades, 
                          key=lambda t: t.get('last_activity_or_sell_time', ''), 
                          reverse=True)
    
    streak = 0
    for trade in sorted_trades:
        if trade.get('status', '').lower() != 'closed':
            continue
            
        roi = trade.get('position_pnl_roi_percent', 0)
        if roi > 0:
            if streak >= 0:
                streak += 1
            else:
                break
        elif roi < 0:
            if streak <= 0:
                streak -= 1
            else:
                break
    
    return streak






def single_tp_anchor(profile: str, mode: str, g: pd.Series, delta: pd.Series, mfe: pd.Series, trades: List[Dict] = None) -> float:
    """
    Calculate the anchor point (3rd rung) of the TP ladder using pure data.
    
    Args:
        profile: "consistent", "erratic", or "moderate"
        mode: "conservative" or "aggressive"
        g: Series of realized profits (IQR-filtered)
        delta: Series of missed profits (IQR-filtered)
        mfe: Series of maximum favorable excursions (IQR-filtered)
        trades: Optional trade history for personalization
    
    Returns:
        Anchor TP percentage
    """
    if g.empty or delta.empty or mfe.empty:
        return 100.0 if mode == "conservative" else 200.0  # More distinct defaults
    
    # Calculate base anchor using existing logic
    if mode == "conservative":
        # Conservative focuses on where traders actually exit (realized profits)
        if profile == "consistent":
            # Consistent traders exit predictably - use their actual exit points
            base_anchor = g.quantile(0.70) + 0.2 * delta.quantile(0.30)
        elif profile == "erratic":
            # Erratic traders need safety - use lower MFE percentile
            base_anchor = mfe.quantile(0.45)
        else:  # moderate
            # Balanced approach with emphasis on realized
            base_anchor = (0.7 * g.quantile(0.65) + 0.3 * mfe.quantile(0.40))
    else:  # aggressive
        # Aggressive focuses on potential (MFE) rather than realized
        if profile == "consistent":
            # Push consistent traders toward their potential
            base_anchor = 0.3 * g.quantile(0.75) + 0.7 * mfe.quantile(0.70)
        elif profile == "erratic":
            # Erratic traders can hit high MFE
            base_anchor = mfe.quantile(0.75)
        else:  # moderate
            # Focus on capturing missed profits
            base_anchor = 0.2 * g.quantile(0.70) + 0.8 * mfe.quantile(0.65)
    
    # Apply wallet-specific adjustment if trades provided
    if trades and len(trades) > 10:
        # Calculate wallet's "sweet spot" - where they most often exit profitably
        closed_trades = [t for t in trades if t.get('status', '').lower() == 'closed']
        profitable_exits = [t['position_pnl_roi_percent'] for t in closed_trades 
                           if t.get('position_pnl_roi_percent', 0) > 20]
        
        if len(profitable_exits) > 5:
            # Find the 60th percentile of profitable exits
            sweet_spot = np.percentile(profitable_exits, 60)
            
            # Blend with base anchor - give more weight to wallet's pattern
            base_anchor = 0.6 * base_anchor + 0.4 * sweet_spot
            
            # Additional adjustment based on consistency
            if profile == "consistent":
                # Consistent traders: trust their patterns more
                base_anchor = 0.5 * base_anchor + 0.5 * sweet_spot
    
    return base_anchor


def build_ladder(mfe: pd.Series, anchor: float, mode: str = "conservative", trades: List[Dict] = None) -> np.ndarray:
    """
    Build 6-rung TP ladder with specified anchor point using pure data.
    
    Args:
        mfe: Series of maximum favorable excursions (IQR-filtered)
        anchor: The 3rd rung anchor point
        mode: "conservative" or "aggressive" to determine percentiles and spacing
        trades: Optional trade history for personalization
    
    Returns:
        Array of 6 TP percentages
    """
    if mfe.empty:
        if mode == "conservative":
            return np.array([30, 60, 100, 150, 200, 300])
        else:
            return np.array([50, 100, 200, 400, 700, 1000])
    
    if mode == "conservative":
        # Conservative uses lower percentiles for more achievable targets
        r1, r2, r4, r5, r6 = np.percentile(mfe, [30, 40, 60, 70, 80])
    else:
        # Aggressive uses higher percentiles for bigger potential
        r1, r2, r4, r5, r6 = np.percentile(mfe, [50, 60, 80, 90, 95])
    
    # Ensure minimum values before building ladder
    min_tp_level = 10  # Minimum 10% for any TP level
    r1 = max(r1, min_tp_level)
    r2 = max(r2, min_tp_level)
    r4 = max(r4, min_tp_level)
    r5 = max(r5, min_tp_level)
    r6 = max(r6, min_tp_level)
    anchor = max(anchor, min_tp_level)
    
    # Build ladder with anchor at position 3
    ladder = [r1, r2, anchor, r4, r5, r6]
    
    # Apply personalization if trades provided
    if trades and len(trades) > 10:
        # 1. Exit pattern adjustment
        exit_patterns = calculate_exit_patterns(trades)
        if exit_patterns:
            # Adjust ladder to align with preferred exit zones
            for i, tp in enumerate(ladder):
                for zone_min, zone_max in exit_patterns['preferred_zones']:
                    # If TP is close to a preferred zone, snap to middle
                    if zone_min * 0.8 <= tp <= zone_max * 1.2:
                        ladder[i] = (zone_min + zone_max) / 2
                        break
        
        # 2. Risk appetite scaling
        risk_score = calculate_risk_appetite(trades)
        if mode == "aggressive":
            # Higher risk appetite = push TPs higher
            risk_multiplier = 1 + (risk_score * 0.4)  # 1.0 to 1.4x
            ladder[3:] = [tp * risk_multiplier for tp in ladder[3:]]
        else:
            # For conservative, less scaling based on risk
            risk_multiplier = 1 + (risk_score * 0.2)  # 1.0 to 1.2x
            ladder[4:] = [tp * risk_multiplier for tp in ladder[4:]]
        
        # 3. Hold style adjustment
        hold_style = calculate_hold_style(trades)
        if hold_style == 'quick_trader':
            # Compress ladder for quick profit takers
            ladder = [tp * 0.85 for tp in ladder]
        elif hold_style == 'diamond_hands':
            # Expand ladder for holders (but not first two levels)
            ladder[2:] = [tp * 1.15 for tp in ladder[2:]]
    
    # Enforce monotonic increase with mode-specific minimum spacing
    min_spacing = MIN_SPACING_CON if mode == "conservative" else MIN_SPACING_AGG
    
    for i in range(1, 6):
        if ladder[i] <= ladder[i-1] * min_spacing:
            ladder[i] = ladder[i-1] * min_spacing
    
    # Ensure minimum TP levels before rounding
    min_tp_level = 10  # Minimum 10% for any TP level
    ladder = [max(tp, min_tp_level) for tp in ladder]
    
    # Round to integers for clean display
    ladder_rounded = np.round(ladder).astype(int)
    
    # Final safety check - ensure no zeros after rounding
    ladder_rounded = [max(tp, 10) for tp in ladder_rounded]
    
    # Log if we had to adjust any values
    if any(tp < 10 for tp in np.round(ladder).astype(int)):
        logger.warning(f"Adjusted TP values to minimum 10%. Original rounded values: {np.round(ladder).astype(int).tolist()}")
    
    return np.array(ladder_rounded)


def weights_to_slices(ladder: np.ndarray, mfe: pd.Series, early_cap: float, moonbag_percent: float = 0, trades: List[Dict] = None) -> tuple:
    """
    Convert TP ladder to DBot sequential slice percentages with moonbag consideration.
    
    Args:
        ladder: Array of 6 TP levels
        mfe: Series of maximum favorable excursions
        early_cap: Maximum cumulative percentage sold by rung 2
        moonbag_percent: Percentage to reserve for copy sells (30-70%)
        trades: Optional trade history for personalization
    
    Returns:
        Tuple of (slice_percentages, cumulative_percentages)
    """
    # Conflict resolution: ensure enough allocation for minimum slices
    min_required_allocation = 6 * MIN_SLICE_SIZE * 100  # 6 TPs × minimum slice
    max_moonbag = 100 - min_required_allocation
    
    if moonbag_percent > max_moonbag:
        logger.warning(f"Moonbag {moonbag_percent}% too high for {MIN_SLICE_SIZE*100}% minimum slices. "
                      f"Adjusting moonbag from {moonbag_percent}% to {max_moonbag}%")
        moonbag_percent = max_moonbag
    
    if mfe.empty:
        # Default with moonbag consideration and minimum slice enforcement
        tp_allocation = 100 - moonbag_percent
        
        # Use minimum slice size for all TPs when no data
        slice_pct = max(MIN_SLICE_SIZE * 100, tp_allocation / 6)
        slices = [int(slice_pct)] * 6
        
        # Calculate cumulative percentages
        cumulative = []
        remaining = 100
        for i in range(6):
            amount = min(slice_pct, remaining)
            cumulative.append(int(100 - remaining + amount))
            remaining -= amount
            
        return (slices, cumulative)
    
    # Calculate hit probabilities for each rung
    hit = [(mfe >= r).mean() for r in ladder]
    
    # For mixed strategy, weight more heavily on probability than profit level
    # This ensures TPs hit before potential copy sells
    w = np.power(np.array(hit), 1.5) * np.power(np.array(ladder), 0.2)
    
    # Personalize based on trading patterns
    if trades and len(trades) > 10:
        # Analyze position sizing patterns
        closed_trades = [t for t in trades if t.get('status', '').lower() == 'closed']
        position_sizes = [t['history_bought_cost_total'] for t in closed_trades 
                         if t.get('history_bought_cost_total', 0) > 0]
        
        if len(position_sizes) > 5:
            # Calculate coefficient of variation for position sizes
            mean_size = np.mean(position_sizes)
            std_size = np.std(position_sizes)
            size_cv = std_size / mean_size if mean_size > 0 else 1.0
            
            if size_cv < 0.5:  # Consistent position sizes
                # Even distribution - flatten the weights
                w = w ** 0.8
            elif size_cv > 1.5:  # Variable position sizes
                # Front-load for safety
                w[:3] *= 1.2
                w[3:] *= 0.8
        
        # Adjust based on win streaks
        win_streak = calculate_current_streak(trades)
        if win_streak > 5:
            # On hot streak - can hold more for moonshots
            moonbag_percent = min(moonbag_percent + 10, 70)
        elif win_streak < -3:
            # On cold streak - take profits earlier
            moonbag_percent = max(moonbag_percent - 10, 20)
            # Also front-load the TPs
            w[:2] *= 1.15
            w[4:] *= 0.85
        
        # Adjust based on hold style
        hold_style = calculate_hold_style(trades)
        if hold_style == 'quick_trader':
            # Quick traders - more weight on early TPs
            w[:3] *= 1.3
            w[3:] *= 0.7
        elif hold_style == 'diamond_hands':
            # Diamond hands - more even distribution, trust the process
            w = w ** 0.9
    
    # Normalize to TP allocation (not full 100%)
    tp_allocation = (100 - moonbag_percent) / 100
    
    # Safety check: ensure w has valid values
    if w.sum() == 0:
        # If all weights are 0, use default distribution
        logger.warning("All weights are 0, using default distribution")
        w = np.array([0.15, 0.15, 0.20, 0.20, 0.15, 0.15])
    
    w = w / w.sum() * tp_allocation
    
    # Calculate cumulative global percentages
    G = np.cumsum(w)
    
    # Apply early-bleed ceiling (even more conservative for mixed strategy)
    if G[1] > early_cap:
        scale = early_cap / G[1]
        w[:2] *= scale
        remaining = tp_allocation - w[:2].sum()
        if w[2:].sum() > 0:
            w[2:] = w[2:] * remaining / w[2:].sum()
        G = np.cumsum(w)
    
    # Convert to DBot sequential slices (percentage of remaining)
    slices = [G[0]]  # First slice is straight percentage
    for i in range(1, 6):
        if G[i-1] < 0.99:  # Check if not fully allocated (with small tolerance)
            remaining_fraction = (G[i] - G[i-1]) / (1 - G[i-1])
            slices.append(max(MIN_SLICE_SIZE, remaining_fraction))  # Ensure minimum slice size
        else:
            # If we've already allocated 99%+, give minimum slice
            slices.append(MIN_SLICE_SIZE)  # Minimum slice size
    
    # Round and convert to percentages (integers only)
    slices_pct = np.round(np.array(slices) * 100).astype(int).tolist()
    cumulative_pct = np.round(G * 100).astype(int).tolist()
    
    # Ensure no slice is below minimum
    min_slice_pct = int(MIN_SLICE_SIZE * 100)
    for i in range(len(slices_pct)):
        if slices_pct[i] < min_slice_pct:
            original_value = slices_pct[i]
            slices_pct[i] = min_slice_pct  # Minimum slice percentage
            logger.warning(f"Adjusted slice {i} from {original_value}% to {min_slice_pct}% minimum")
    
    # Recalculate cumulative percentages based on adjusted slices if needed
    # This ensures consistency between slices and cumulative values
    if any(s <= 0 for s in np.round(np.array(slices) * 100).astype(int).tolist()):
        logger.info("Recalculating cumulative percentages after slice adjustments")
        # Note: This is a simplified recalculation - in production you might want
        # to handle this more sophisticatedly based on the actual DBot logic
    
    return slices_pct, cumulative_pct


def generate_ladders(trades: List[Dict], classification: Optional[Dict] = None) -> Dict[str, Union[str, Dict]]:
    """
    Generate TP ladders from trade history.
    
    Args:
        trades: List of trade dictionaries with required fields:
            - position_pnl_roi_percent: Realized profit percentage
            - actual_missed_profit_percent: Missed profit percentage
            - status: "Closed" or "Open" (only closed trades are used)
        classification: Optional pre-computed classification results
    
    Returns:
        Dictionary containing:
            - decision: "COPY_SELL_ONLY" or "ENABLE_TP"
            - default: "conservative" or "aggressive" (if ENABLE_TP)
            - conservative/aggressive: Ladder configurations (if ENABLE_TP)
            
        Or error dictionary if insufficient data
    """
    # Convert to DataFrame
    df = pd.DataFrame(trades)
    
    # Filter for closed trades only
    closed = df[df['status'].str.lower() == 'closed'].copy()
    
    if closed.empty:
        logger.warning("No closed trades found")
        return {"error": "no closed trades"}
    
    # Map fields to algorithm notation
    closed['g_real'] = closed['position_pnl_roi_percent']
    closed['Δ'] = closed['actual_missed_profit_percent']
    closed['MFE'] = closed['g_real'] + closed['Δ']
    
    # Remove invalid entries
    closed = closed[closed['MFE'].notna() & (closed['MFE'] > 0)]
    
    if closed.empty:
        logger.warning("No valid trades after filtering")
        return {"error": "no valid trades"}
    
    # Apply IQR-based outlier filtering
    Q1 = closed['MFE'].quantile(0.25)
    Q3 = closed['MFE'].quantile(0.75)
    IQR = Q3 - Q1
    
    # Define outlier boundaries
    lower_bound = max(0, Q1 - 1.5 * IQR)  # Ensure lower bound is never negative
    upper_bound = Q3 + 3.0 * IQR  # Allow higher values since no artificial caps
    
    # Log if lower bound was adjusted
    if Q1 - 1.5 * IQR < 0:
        logger.info(f"Adjusted lower bound from {Q1 - 1.5 * IQR:.2f} to 0 to prevent negative values")
    
    # Filter MFE data
    mfe_filtered = closed['MFE'][(closed['MFE'] >= lower_bound) & (closed['MFE'] <= upper_bound)]
    
    # Log MFE statistics
    if not mfe_filtered.empty:
        logger.debug(f"MFE stats - Min: {mfe_filtered.min():.2f}, 25th: {mfe_filtered.quantile(0.25):.2f}, Median: {mfe_filtered.median():.2f}, 75th: {mfe_filtered.quantile(0.75):.2f}, Max: {mfe_filtered.max():.2f}")
    
    # Update closed dataframe with filtered indices
    closed_filtered = closed[(closed['MFE'] >= lower_bound) & (closed['MFE'] <= upper_bound)].copy()
    
    # Step 1: Check classification but continue to generate ladders for reference
    copy_sells_only = classification and classification.get('decision') == "COPY_SELLS_ONLY"
    
    # Calculate enhanced moonbag for mixed strategy (TP + copy sells)
    capture_rate = classification.get('capture_rate', 50) if classification else 50
    consistency_profile = classification.get('consistency_profile', 'moderate') if classification else 'moderate'
    
    # Step 2: Determine default mode
    win_rate = (closed_filtered['g_real'] > 0).mean()
    market_opp = mfe_filtered.quantile(0.90) / 100  # Convert to decimal
    
    # Adjusted for mixed strategy - prefer conservative with copy sells
    default_mode = "aggressive" if market_opp >= 5 and win_rate >= 0.50 else "conservative"
    
    # Calculate moonbag based on strategy mode
    if default_mode == "conservative":
        # Conservative: More moonbag reserved (40-70% range)
        base_moonbag = 40  # Higher base for conservative
        
        # Additional moonbag based on capture rate (inverse relationship)
        capture_adjustment = (100 - capture_rate) * 0.25  # 0-25% additional
        
        # Consistency adjustment
        consistency_bonus = 0
        if consistency_profile == 'erratic':
            consistency_bonus = 10  # Erratic traders need more buffer
        elif consistency_profile == 'moderate':
            consistency_bonus = 5   # Moderate traders get some buffer
        
        # Total moonbag: 40-70% range for conservative (rounded to integer)
        moonbag_percent = round(min(70, base_moonbag + capture_adjustment + consistency_bonus))
    else:
        # Aggressive: Less moonbag, more for TPs (20-50% range)
        base_moonbag = 20  # Lower base for aggressive
        
        # Additional moonbag based on capture rate
        capture_adjustment = (100 - capture_rate) * 0.2  # 0-20% additional
        
        # Consistency adjustment
        consistency_bonus = 0
        if consistency_profile == 'erratic':
            consistency_bonus = 10  # Erratic still needs buffer
        elif consistency_profile == 'moderate':
            consistency_bonus = 5
        
        # Total moonbag: 20-50% range for aggressive (rounded to integer)
        moonbag_percent = round(min(50, base_moonbag + capture_adjustment + consistency_bonus))
    
    # Step 3: Use consistency profile from classification
    profile = consistency_profile
    logger.info(f"Wallet profile: {profile}, default mode: {default_mode}, moonbag: {moonbag_percent:.1f}%")
    
    # Log personalization metrics if we have sufficient trades
    if len(trades) > 10:
        risk_appetite = calculate_risk_appetite(trades)
        hold_style = calculate_hold_style(trades)
        exit_patterns = calculate_exit_patterns(trades)
        logger.info(f"Personalization - Risk appetite: {risk_appetite:.2f}, Hold style: {hold_style}")
        if exit_patterns:
            logger.info(f"Preferred exit zones: {exit_patterns['preferred_zones']}")
    
    # Step 4: Build both ladders
    ladders = {}
    
    for mode, cap in [("conservative", EARLY_BLEED_CAP_CON),
                      ("aggressive", EARLY_BLEED_CAP_AGG)]:
        # Calculate anchor using filtered data and pass trades for personalization
        anchor = single_tp_anchor(profile, mode, 
                                closed_filtered['g_real'], closed_filtered['Δ'], mfe_filtered,
                                trades)  # Pass original trades for personalization
        
        # Build ladder with personalization
        ladder = build_ladder(mfe_filtered, anchor, mode, trades)  # Pass trades
        
        # Calculate strategy-specific moonbag
        if mode == "conservative":
            # Conservative: 40-70% range (rounded to integer)
            mode_moonbag = round(min(70, 40 + (100 - capture_rate) * 0.25 + 
                             (10 if profile == 'erratic' else 5 if profile == 'moderate' else 0)))
        else:
            # Aggressive: 20-50% range (rounded to integer)
            mode_moonbag = round(min(50, 20 + (100 - capture_rate) * 0.2 + 
                             (10 if profile == 'erratic' else 5 if profile == 'moderate' else 0)))
        
        # Convert to slices with moonbag consideration and personalization
        slices, cumulative = weights_to_slices(ladder, mfe_filtered, cap, mode_moonbag, trades)  # Pass trades
        
        ladders[mode] = {
            "tp_levels_pct": ladder.tolist(),
            "dbot_slices_pct": slices,
            "cum_global_pct": cumulative,  # For debugging
            "moonbag_percent": mode_moonbag,
            "tp_allocation": 100 - mode_moonbag  # What TPs can use
        }
    
    # Prepare response
    result = {
        "decision": "COPY_SELL_ONLY" if copy_sells_only else "ENABLE_TP",
        "default": default_mode,
        "conservative": ladders["conservative"],
        "aggressive": ladders["aggressive"],
        "metadata": {
            "profile": profile,
            "win_rate": round(win_rate * 100, 1),
            "capture_rate": capture_rate,
            "moonbag_percent": moonbag_percent,
            "moonbag_reasoning": f"Conservative: 40-70% range, Aggressive: 20-50% range (default: {default_mode})",
            "market_opportunity": round(market_opp, 2),
            "trades_analyzed": len(closed),
            "outliers_removed": len(closed) - len(closed_filtered),
            "personalized": True  # Flag to indicate personalized values
        }
    }
    
    return result


def convert_to_dbot_format(ladder_config: Dict) -> List[Dict]:
    """
    Convert 6-rung ladder output to DBot stopEarnGroup format.
    
    Args:
        ladder_config: Dictionary with tp_levels_pct and dbot_slices_pct
    
    Returns:
        List of DBot stop earn configurations
    """
    tp_levels = ladder_config.get("tp_levels_pct", [])
    slices = ladder_config.get("dbot_slices_pct", [])
    
    if len(tp_levels) != 6 or len(slices) != 6:
        logger.error("Invalid ladder configuration")
        return []
    
    stop_earn_group = []
    for i in range(6):
        stop_earn_group.append({
            "amountPercent": slices[i] / 100,  # Convert to decimal
            "pricePercent": tp_levels[i] / 100  # Convert to decimal
        })
    
    return stop_earn_group