# First Buy ROI and MAX Profit Calculation Fix

## Issue Description
Two related issues were fixed:
1. ROI calculations were using average buy price instead of first buy price
2. MAX potential profit calculations were using average entry market cap instead of first entry market cap

Both issues led to significantly understated performance metrics, particularly for traders who DCA (Dollar Cost Average) into positions.

## Example Scenario
Consider a trader who:
1. First buy: $100 at $0.0001 per token (1M tokens)
2. Second buy: $100 at $0.0003 per token (333k tokens)  
3. Third buy: $100 at $0.0005 per token (200k tokens)
4. Sells all: $500 at $0.0005 per token

### Old Calculation (Average-based):
- Total Investment: $300
- ROI: ($500 - $300) / $300 = 66.67%
- MAX Profit (if 10x): 411.11%

### New Calculation (First Buy-based):
- First Buy Investment: $100
- ROI: ($500 - $100) / $100 = 400.00%
- MAX Profit (if 10x): 1433.33%

**Difference: 333.33% for realized ROI, 1022.22% for MAX potential!**

## Implementation Details

### 1. Modified `_process_trades_for_excel` in `legacy_whad.py`
- Added tracking of `first_buy_price` and `first_buy_investment`
- When trades are fetched, extract the first buy transaction
- Calculate ROI based on first buy investment instead of total investment
- Store both calculations for comparison

### 2. Updated Trade Processing Logic
```python
# Extract first buy data
if first_buy:
    first_price = float(first_buy.get('price_usd', 0))
    first_buy_amount_usd = float(first_buy.get('amount_usd', 0))
    
    # Recalculate ROI based on first buy
    if first_buy_amount_usd > 1e-9:
        roi_from_first_buy = (position_pnl / first_buy_amount_usd) * 100
        position['position_pnl_roi_percent'] = roi_from_first_buy
```

### 3. Enhanced Actual Missed Profit Calculation
The actual missed profit now uses the corrected ROI based on first buy, providing more accurate "what could have been" calculations.

## Benefits
1. **More Accurate Performance Metrics**: ROI reflects true initial risk/reward
2. **Better MAX Profit Calculations**: Shows real potential from entry point
3. **Fair DCA Analysis**: Doesn't penalize traders for averaging up
4. **Improved Trading Insights**: Better understanding of entry timing importance

## MAX Profit Calculation Fix

### Issue
The roundtrip ATH analysis was using average entry market cap instead of first entry market cap for MAX profit calculations.

### Example Impact
With token supply of 1B and peak price of $0.0001:
- First Entry MC: $10,000 (at $0.00001)
- Average Entry MC: $30,000 (at $0.00003)
- Peak MC: $100,000

**MAX Profit Calculations:**
- From First Entry: 900%
- From Average Entry: 233%
- **Difference: 667% understated!**

### Implementation
Added tracking of `_first_entry_mcap_raw` when trades are fetched, then use this for roundtrip analysis instead of the average-based market cap.

## Notes
- The fix maintains backward compatibility by storing both calculations
- Positions without trade data fall back to the original calculation method
- Both ROI and MAX profit now accurately reflect performance from initial entry point
- This provides traders with true insight into their entry timing and missed opportunities