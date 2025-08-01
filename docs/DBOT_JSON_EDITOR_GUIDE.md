# DBot JSON Editor - User Guide

## Overview

The DBot integration now features a raw JSON editor that allows you to create and manage copy trading presets using the exact format required by the DBot API.

## Key Changes

1. **No Default Presets** - The system starts with no presets, allowing you to create your own custom configurations
2. **Raw JSON Editing** - Full control over the task configuration JSON
3. **API Reference Tab** - Quick reference for available parameters
4. **JSON Validation** - Real-time validation of your configuration

## Fixed Issues

### 1. 405 Error Fixed
The error "405 Method Not Allowed for url: https://api-bot-v1.dbotx.com/automation/follow_order" has been fixed. The DBot API doesn't provide a GET endpoint for listing tasks, so we removed the call that was causing this error.

### 2. Create Preset Working
The "Create Preset" functionality now works properly with the JSON editor interface.

## How to Use

### 1. API Configuration
1. Enter your DBot API key
2. Click "Save Configuration"
3. The status will show "Connected" when successful

### 2. Creating a Preset

1. **Enter Preset Details**:
   - Name: A unique name for your preset
   - Description: Brief description of the strategy

2. **Edit the JSON Configuration**:
   ```json
   {
     "enabled": true,
     "name": "My Copy Trading Task",
     "chain": "solana",
     "walletId": "your-wallet-id",
     "targetIds": ["target-wallet-address"],
     "buySettings": {
       "enabled": true,
       "buyAmountType": "fixed_amount",
       "maxBuyAmountUI": "0.1",
       "maxSlippage": 0.05,
       "skipHoneyPot": true,
       "skipFreezableToken": true,
       "concurrentNodes": 2,
       "retries": 2
     },
     "sellSettings": {
       "enabled": true,
       "mode": "mixed",
       "sellAmountType": "all",
       "sellSpeedType": "accurate",
       "stopEarnPercent": 1.0,
       "stopLossPercent": 0.3
     }
   }
   ```

3. **Validate and Save**:
   - Click "Validate JSON" to check for errors
   - Click "Save Preset" when validation passes

### 3. Key Parameters

#### Required Fields:
- `enabled` - Task enable status (true/false)
- `name` - Name of copy trading task
- `chain` - Blockchain: solana, ethereum, base, bsc, or tron
- `walletId` - ID of wallet to be used for trading
- `targetIds` - Array of wallet addresses to copy (max 10)

#### Buy Settings:
- `buyAmountType` - How to calculate buy amount:
  - `"fixed_amount"` - Fixed amount per trade
  - `"fixed_ratio"` - Ratio of target's buy
  - `"follow_amount"` - Match target's amount
- `maxBuyAmountUI` - Maximum buy amount (e.g., "0.1" SOL)
- `maxSlippage` - Maximum slippage (0.05 = 5%)
- `skipHoneyPot` - Skip honeypot tokens (recommended: true)
- `skipFreezableToken` - Skip freezable tokens (recommended: true)

#### Sell Settings:
- `mode` - Sell mode:
  - `"mixed"` - Copy sells + use TP/SL
  - `"only_copy"` - Only copy target's sells
  - `"only_pnl"` - Only use TP/SL
- `stopEarnPercent` - Take profit (1.0 = 100% profit)
- `stopLossPercent` - Stop loss (0.3 = 30% loss)

### 4. Managing Presets

- **Edit**: Click "Edit" to modify existing presets
- **View JSON**: Click "View JSON" to copy the configuration
- **Delete**: Click "Delete" to remove a preset

## Example Configurations

### Conservative Strategy
```json
{
  "enabled": true,
  "name": "Conservative Copy",
  "chain": "solana",
  "walletId": "wallet-123",
  "targetIds": ["target-wallet-1"],
  "groupId": "",
  "dexFilter": [],
  "tokenBlacklist": [],
  "tokenWhitelist": [],
  "whitelistType": "allow_all",
  "buyTimeWindow": [],
  "buySettings": {
    "enabled": true,
    "mode": "normal",
    "buyAmountType": "fixed_amount",
    "maxBuyAmountUI": "0.05",
    "buyRatio": 0,
    "maxBalanceUI": "1.0",
    "reservedAmountUI": "0.1",
    "targetMinAmountUI": "",
    "targetMaxAmountUI": "",
    "minTokenMCUSD": 100000,
    "maxTokenMCUSD": 10000000,
    "maxBuyTax": 0.05,
    "maxSellTax": 0.05,
    "customFeeAndTip": false,
    "jitoEnabled": true,
    "jitoTip": "0.001",
    "priorityFee": "",
    "maxSlippage": 0.03,
    "skipTargetSellToken": false,
    "skipFreezableToken": true,
    "skipMintableToken": true,
    "skipDelegatedToken": true,
    "skipNotOpensource": false,
    "skipHoneyPot": true,
    "skipTargetIncreasePosition": false,
    "minBurnedLp": 0.8,
    "minLpUsd": 10000,
    "minTokenAgeMs": 300000,
    "maxTokenAgeMs": 0,
    "maxTopHoldPercent": 0.15,
    "maxBuyTimesPerToken": 2,
    "maxBuyAmountPerToken": "0.1",
    "buyExist": false,
    "buyOncePerWallet": true,
    "concurrentNodes": 1,
    "retries": 1,
    "antiCompetition": false,
    "competitionAmount": 0
  },
  "sellSettings": {
    "enabled": true,
    "mode": "mixed",
    "sellAmountType": "all",
    "sellRatio": 0,
    "sellSpeedType": "accurate",
    "stopEarnPercent": 0.5,
    "stopLossPercent": 0.2,
    "stopEarnGroup": [],
    "stopLossGroup": [],
    "pnlOrderExpireDelta": 7200000,
    "pnlOrderExpireExecute": true,
    "pnlOrderUseMidPrice": true,
    "sellMode": "normal",
    "migrateSellPercent": 0.0,
    "minDevSellPercent": 0.1,
    "devSellPercent": 0.5
  }
}
```

### Aggressive Strategy
```json
{
  "enabled": true,
  "name": "Aggressive Copy",
  "chain": "solana",
  "walletId": "wallet-123",
  "targetIds": ["whale-1", "whale-2", "whale-3"],
  "buySettings": {
    "enabled": true,
    "buyAmountType": "follow_amount",
    "maxBuyAmountUI": "0.5",
    "buyRatio": 0.5,
    "maxSlippage": 0.15,
    "skipHoneyPot": false,
    "concurrentNodes": 3,
    "retries": 3
  },
  "sellSettings": {
    "enabled": true,
    "mode": "only_copy",
    "sellAmountType": "follow_ratio",
    "sellSpeedType": "fast"
  }
}
```

## Tips

1. **Start Small**: Test with small amounts first
2. **Use Safety Filters**: Enable skipHoneyPot and skipFreezableToken
3. **Set Reasonable Limits**: Use appropriate max buy amounts and slippage
4. **Monitor Performance**: Track your copy trading results
5. **Adjust as Needed**: Modify presets based on performance

## API Documentation

For complete parameter documentation, visit:
[DBot API Documentation](https://guide-en.dbotx.com/dbot-developer/dbot-apis/task-management-api/create-task/create-copy-trading)

## Troubleshooting

### JSON Validation Errors
- Check for missing commas
- Ensure all strings are quoted
- Verify required fields are present
- Use proper data types (numbers vs strings)

### Preset Not Saving
- Ensure preset name is unique
- Check JSON validation passes
- Verify all required fields are present

### API Connection Issues
- Verify API key is correct
- Check network connectivity
- Ensure DBot service is operational