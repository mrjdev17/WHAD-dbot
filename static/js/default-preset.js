// Default preset structure - exact DBot WebUI format
const DEFAULT_PRESET_JSON = {
    "enabled": false,
    "name": "WILL_BE_AUTO_GENERATED",
    "chain": "solana",
    "dexFilter": null,
    "targetIds": [
        "WILL_BE_SET_ON_TASK_CREATION"
    ],
    "walletId": "WILL_BE_AUTO_FILLED",
    "groupId": "WILL_BE_AUTO_FILLED_FROM_DROPDOWN",
    "tokenBlacklist": [],
    "buySettings": {
        "maxBuyAmountPerToken": null,
        "maxBuyTimesPerToken": null,
        "targetMaxAmountUI": null,
        "targetMinAmountUI": 0.01,
        "maxTopHoldPercent": null,
        "maxSellTax": null,
        "maxBuyTax": null,
        "maxTokenAgeMs": null,
        "minTokenAgeMs": null,
        "minLpUsd": null,
        "maxBalanceUI": null,
        "reservedAmountUI": null,
        "jitoTip": 0.0003,
        "priorityFee": 0.0003,
        "maxBuyAmountUI": 0.2,
        "maxTokenMCUSD": null,
        "minTokenMCUSD": 6000,
        "buyAmountType": "fixed_amount",
        "enabled": true,
        "maxSlippage": 0.25,
        "minLiquidity": 0,
        "minHolders": 0,
        "buyExist": true,
        "skipFreezableToken": true,
        "skipMintableToken": true,
        "minBurnedLp": 0,
        "retries": 2,
        "concurrentNodes": 2,
        "buyOncePerWallet": false,
        "gasFeeDelta": 5,
        "maxFeePerGas": 100,
        "jitoEnabled": false,
        "skipDelegatedToken": true,
        "skipHoneyPot": false,
        "skipNotOpensource": false,
        "skipTargetIncreasePosition": false,
        "minSocialMediaCount": 0,
        "startHour": null,
        "endHour": null,
        "customFeeAndTip": true,
        "buyRatio": 1
    },
    "sellSettings": {
        "pnlOrderExpireDelta": null,
        "targetMaxAmountUI": null,
        "targetMinAmountUI": null,
        "jitoTip": 0.0002,
        "priorityFee": 0.0002,
        "mode": "mixed",
        "sellAmountType": "follow_ratio",
        "xTargetRatio": null,
        "stopLossPercent": null,
        "stopEarnPercent": null,
        "enabled": true,
        "sellSpeedType": "fast",
        "maxSlippage": 0.25,
        "retries": 4,
        "concurrentNodes": 2,
        "gasFeeDelta": 5,
        "maxFeePerGas": 100,
        "jitoEnabled": false,
        "stopEarnGroup": [
            {
                "amountPercent": 0.22,
                "pricePercent": 0.6
            },
            {
                "amountPercent": 0.25,
                "pricePercent": 0.88
            },
            {
                "amountPercent": 0.21,
                "pricePercent": 1.86
            },
            {
                "amountPercent": 0.18,
                "pricePercent": 4.01
            }
        ],
        "stopLossGroup": null,
        "migrateSellPercent": 0,
        "devSellPercent": 1,
        "minDevSellPercent": 0.01,
        "pnlOrderExpireExecute": false,
        "startHour": null,
        "endHour": null,
        "customFeeAndTip": true,
        "pnlOrderUseMidPrice": true
    }
};

// Function to get preset template with user's wallet ID
async function getPresetTemplate() {
    try {
        // Get current user's wallet ID from config
        const response = await fetch('/api/dbot/config');
        const config = await response.json();
        
        // Clone the default template
        const template = JSON.parse(JSON.stringify(DEFAULT_PRESET_JSON));
        
        // Use user's wallet ID if available
        if (config.wallet_id) {
            template.walletId = config.wallet_id;
        } else {
            // Keep placeholder for user to fill
            template.walletId = "PASTE_YOUR_DBOT_WALLET_ID_HERE";
        }
        
        // Set name to auto-generate
        template.name = "WILL_BE_AUTO_GENERATED";
        
        // Clear targetIds - user will set this
        template.targetIds = ["PASTE_TARGET_WALLET_ADDRESS"];
        
        // Set groupId placeholder to indicate it will be auto-filled
        template.groupId = "WILL_BE_AUTO_FILLED_FROM_DROPDOWN";
        
        return template;
    } catch (error) {
        console.error('Error fetching user config:', error);
        // Return default template on error
        return DEFAULT_PRESET_JSON;
    }
}

// Export for use in other files
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { DEFAULT_PRESET_JSON, getPresetTemplate };
}