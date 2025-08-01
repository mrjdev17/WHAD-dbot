# TP Decision Card - Horizontal Layout Update

## Changes Made

### Desktop Layout
The decision card now displays all elements in a single horizontal line:

```
[✅ USE TPs] -------- [Trader misses 54% of profits on average] -------- [Confidence: Medium]
```

### Implementation Details

1. **Card Container**
   - Changed from `text-align: center` to `display: flex`
   - Added `justify-content: space-between` for even spacing
   - Reduced vertical padding from 30px to 20px

2. **Left Section** (`.decision-left`)
   - Groups indicator and decision text
   - Uses `flex: 1` for flexible width
   - 15px gap between icon and text

3. **Center Section** (`.decision-reason`)
   - Takes up middle space with `flex: 2`
   - Center-aligned text
   - Acts as the main message

4. **Right Section** (`.confidence-indicator`)
   - Fixed width with `white-space: nowrap`
   - Smaller padding (6px 14px)
   - Stays on the right side

### Mobile Layout
On smaller screens (< 768px):
- Card uses `flex-wrap: wrap`
- Decision reason moves to its own line below
- Smaller font sizes and padding
- Still maintains horizontal layout for main elements

### Visual Improvements
- Reduced icon size from 3rem to 2rem for better balance
- Adjusted font sizes for compact display
- Maintained color coding and hover effects
- Better use of horizontal space

### Space Savings
- Previous height: ~150-180px (with vertical stacking)
- New height: ~60-80px (single line)
- **Result**: ~50-60% reduction in vertical space usage

## Benefits
1. **Compact Design**: Takes significantly less vertical space
2. **Better Scanning**: All information visible at a glance
3. **Professional Look**: Clean horizontal layout
4. **Responsive**: Adapts well to different screen sizes
5. **Clear Hierarchy**: Left (decision) → Center (reason) → Right (confidence)