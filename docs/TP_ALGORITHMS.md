# Take Profit (TP) Algorithm

WHAD uses the 6-Rung Auto-TP algorithm to help traders optimize their exit strategies with structured, statistically-driven take-profit levels.

## 6-Rung Auto-TP Algorithm

The 6-rung algorithm uses advanced statistical analysis to create a structured take-profit ladder with exactly 6 levels. It features:

- **Wallet Classification**: Automatically identifies if a wallet needs TP assistance
- **Consistency Profiling**: Labels traders as consistent, erratic, or moderate
- **Dual Strategies**: Generates both conservative and aggressive TP ladders
- **Statistical Robustness**: Uses medians and percentiles to handle volatile data

**Key Features**:
- **6 Fixed Rungs**: Based on MFE (Maximum Favorable Excursion) percentiles
- **Early Bleed Protection**: Limits how much is sold in early rungs
- **Adaptive Anchoring**: Middle rung adapts to trader profile
- **DBot Integration**: Direct conversion to DBot slice percentages

## Benefits

- **Systematic Approach**: Structured exits based on statistical analysis
- **Risk Management**: Built-in early bleed protection
- **Adaptability**: Adjusts to different trader profiles
- **Volatility Handling**: Uses robust statistics for meme coins

## Algorithm Details

### Wallet Classification

The algorithm first determines if a wallet needs TP assistance:

- **COPY_SELLS_ONLY**: Wallet already captures profits well (HR70 > 50%, low tail misses)
- **ENABLE_TP**: Wallet needs help with profit-taking

### Profile Types

1. **Consistent**: Low variance in missed profits (steady trading style)
2. **Erratic**: High variance in missed profits (unpredictable style)
3. **Moderate**: Between consistent and erratic

### Ladder Structure

Each ladder has 6 rungs based on MFE percentiles:
- Rung 1: 60th percentile
- Rung 2: 70th percentile
- Rung 3: Anchor (adaptive based on profile)
- Rung 4: 80th percentile
- Rung 5: 90th percentile
- Rung 6: 95th percentile (capped at 3000%)

### Strategy Selection

The algorithm automatically selects a default strategy:
- **Conservative**: For lower market opportunity or win rates
- **Aggressive**: For high market opportunity (90th percentile MFE >= 400%) AND good win rate (>= 40%)

## Usage

The 6-rung algorithm is automatically used for all TP calculations. No configuration is needed.

## Example Response

### Algorithm Response

```json
{
  "clear_decision": "USE_TP",
  "default_strategy": "conservative",
  "conservative": {
    "tp_levels_pct": [150, 240, 405, 600, 1300, 3000],
    "dbot_slices_pct": [13, 17, 21, 29, 48, 100],
    "strategy_type": "Conservative (6-Rung)"
  },
  "aggressive": {
    "tp_levels_pct": [260, 350, 620, 800, 1300, 3000],
    "dbot_slices_pct": [10, 10, 18, 22, 40, 100],
    "strategy_type": "Aggressive (6-Rung)"
  },
  "metadata": {
    "profile": "consistent",
    "win_rate": 65.5,
    "market_opportunity": 5.2,
    "trades_analyzed": 25
  }
}
```

## Troubleshooting

### scipy Not Installed

The algorithm works best with scipy for statistical calculations. If scipy is not available, it will use a simplified fallback method. To install:

```bash
pip install scipy==1.10.1
```

### Insufficient Data

Both algorithms require closed trades to function. If you see "no closed trades" errors:
- Ensure the wallet has completed trades in the selected time period
- Try a longer time period (30D or MAX)

### Algorithm Not Working

If the algorithm isn't working:
1. Check that `tp_engine.py` exists in the services directory
2. Verify scipy is installed
3. Check logs for import errors