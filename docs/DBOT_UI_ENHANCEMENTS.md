# DBot UI Enhancements - Preset Preview & TP Ladder Visualization

## Overview

The DBot settings UI has been enhanced with comprehensive preset preview functionality and visual TP ladder representation for segmented take profit strategies.

## New Features

### 1. Preset Preview Modal

Each preset now has a **Preview** button that opens a detailed modal showing:

#### Buy Settings Section
- Max Buy Amount
- Buy Type (Fixed Amount, Fixed Ratio, Follow Amount)  
- Slippage percentage
- Min/Max Market Cap
- Concurrent Nodes

#### Sell Settings Section
- For Standard Presets:
  - Take Profit percentage
  - Stop Loss percentage
  - Sell Mode
  - Sell Type

- For Segmented TP Presets:
  - TP Strategy (Conservative/Dynamic)
  - TP Type indicator (6-Level Segmented)
  - Base Stop Loss
  - Sell Mode

#### Safety Settings Section
Visual badges showing:
- Skip Honeypots
- Skip Freezable
- Skip Mintable
- Skip Delegated
- Require Open Source
- Anti-MEV (Jito)

### 2. TP Ladder Visualization

For presets with segmented TP enabled, the preview shows a visual ladder with:

- **Level Numbers** (1-6) in circular badges
- **Price Targets** (e.g., +80%, +160%, etc.)
- **Progress Bars** showing relative position
- **Sell Percentages** for each level
- **Strategy Badge** (CONSERVATIVE or DYNAMIC)

Example Conservative TP Ladder:
```
Level 1: +80%  ▓▓▓▓▓▓▓▓▓▓ 25%
Level 2: +160% ▓▓▓▓▓▓▓▓   20%
Level 3: +250% ▓▓▓▓▓▓     15%
Level 4: +400% ▓▓▓▓▓      15%
Level 5: +600% ▓▓▓▓       10%
Level 6: +1000% ▓▓▓        8%
```

### 3. Enhanced Preset Cards

Preset cards now display:
- **Colored badges** for quick identification:
  - Green "Safe" badge for secure settings
  - Blue "6-Level TP" badge for segmented presets
  - Red "High Risk" badge for aggressive slippage
- **Key metrics** at a glance
- **Visual hierarchy** with better spacing

### 4. Responsive Design

All new UI elements are fully responsive:
- Modal adjusts to screen size
- Preset grid collapses to single column on mobile
- Metrics grid adapts to available space
- Touch-friendly buttons and controls

## CSS Classes Added

### Badge System
```css
.badge-safe     /* Green badge for safe settings */
.badge-segmented /* Blue badge for segmented TP */
.badge-aggressive /* Red badge for high risk */
```

### TP Ladder Components
```css
.tp-ladder-preview   /* Container for TP ladder */
.tp-ladder-header    /* Header with title and strategy */
.tp-level           /* Individual TP level row */
.tp-level-number    /* Circular level indicator */
.tp-level-bar       /* Progress bar background */
.tp-level-progress  /* Progress bar fill */
```

### Preset Preview Modal
```css
.preset-preview-modal    /* Modal backdrop */
.preset-preview-content  /* Modal content container */
.preset-preview-header   /* Modal header section */
.preset-preview-body     /* Modal body with sections */
.preset-section         /* Individual section container */
.preset-metrics         /* Metrics grid container */
.preset-metric          /* Individual metric card */
```

## JavaScript Functions Added

### Core Functions
- `previewPreset(presetName)` - Opens preset preview modal
- `closePresetPreview()` - Closes preview modal
- `showTPLadder(preset)` - Renders TP ladder visualization
- `getTPLevelsForStrategy(strategy)` - Returns TP levels for strategy

### Helper Functions
- `formatBuyType(type)` - Formats buy type for display
- `formatSellMode(mode)` - Formats sell mode for display
- `formatSellType(type)` - Formats sell type for display
- `formatNumber(num)` - Formats numbers with K/M suffixes

## Usage

1. **View Preset Details**: Click the "Preview" button on any preset card
2. **Edit from Preview**: Use the "Edit Preset" button in the preview modal
3. **Visual TP Comparison**: Compare conservative vs dynamic strategies visually
4. **Quick Safety Check**: See all safety settings at a glance via badges

## Benefits

1. **Better Decision Making**: Users can see all preset details before using
2. **Visual Understanding**: TP ladder helps users understand segmented strategies
3. **Safety Awareness**: Clear visual indicators for security settings
4. **Improved UX**: Clean, modern interface with smooth transitions
5. **Mobile Friendly**: Works seamlessly on all devices

## Future Enhancements

While not implemented yet, potential improvements include:
- Animated TP ladder showing profit progression
- Historical performance data per preset
- A/B testing capabilities between presets
- Export/import preset configurations
- Preset comparison side-by-side view