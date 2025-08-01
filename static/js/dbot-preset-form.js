/**
 * DBot Preset Form Manager
 * Simplified form-based preset configuration
 */

// Create global preset form manager
window.presetForm = {
    currentPreset: null,
    isEditing: false,

    // Open form for creating/editing preset
    open: function(preset = null) {
        this.currentPreset = preset;
        this.isEditing = !!preset;
        
        // Create and show modal
        const modal = this.createModal();
        document.body.appendChild(modal);
        
        // Load preset data if editing
        if (preset) {
            this.loadPresetData(preset);
        }
    },

    // Create the modal HTML
    createModal: function() {
        // Remove existing modal if any
        const existing = document.getElementById('presetFormModal');
        if (existing) existing.remove();

        const modal = document.createElement('div');
        modal.id = 'presetFormModal';
        modal.className = 'modal-overlay';
        modal.style.display = 'flex';
        
        modal.innerHTML = `
            <div class="modal" style="max-width: 800px; width: 90%;">
                <div class="modal-header">
                    <h3 class="modal-title">${this.isEditing ? 'Edit Preset' : 'Create Preset'}</h3>
                    <button class="modal-close" onclick="presetForm.close()">&times;</button>
                </div>
                <div class="modal-body" style="max-height: 70vh; overflow-y: auto;">
                    <form id="presetMainForm" onsubmit="return false;">
                        ${this.createFormHTML()}
                    </form>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="presetForm.close()">Cancel</button>
                    <button class="btn btn-primary" onclick="presetForm.save()">
                        <i class="fas fa-save"></i>
                        ${this.isEditing ? 'Update Preset' : 'Create Preset'}
                    </button>
                </div>
            </div>
        `;
        
        return modal;
    },

    // Create form HTML with all fields
    createFormHTML: function() {
        return `
            <!-- Basic Information -->
            <div class="form-section">
                <h4 style="margin-bottom: 1rem; color: var(--accent-blue);">Basic Information</h4>
                <div class="form-group">
                    <label class="form-label">Preset Name <span style="color: red;">*</span></label>
                    <input type="text" id="presetName" class="form-input" required>
                </div>
                <div class="form-group">
                    <label class="form-label">Description</label>
                    <textarea id="presetDescription" class="form-input" rows="2"></textarea>
                </div>
            </div>

            <!-- Buy Settings -->
            <div class="form-section" style="margin-top: 2rem;">
                <h4 style="margin-bottom: 1rem; color: var(--accent-blue);">Buy Configuration</h4>
                
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Buy Amount Type</label>
                        <select id="buyAmountType" class="form-input">
                            <option value="fixed_amount">Fixed Amount</option>
                            <option value="follow_amount">Follow Target</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label class="form-label">Max Buy Amount (SOL)</label>
                        <input type="text" id="maxBuyAmountUI" class="form-input" value="0.1">
                    </div>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Buy Ratio</label>
                        <input type="number" id="buyRatio" class="form-input" value="1.5" step="0.1">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Max Slippage %</label>
                        <input type="number" id="maxSlippage" class="form-input" value="10" step="0.1">
                    </div>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Min Token MC (USD)</label>
                        <input type="number" id="minTokenMCUSD" class="form-input" value="10000">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Max Token MC (USD)</label>
                        <input type="number" id="maxTokenMCUSD" class="form-input" value="1000000">
                    </div>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Max Buy Tax %</label>
                        <input type="number" id="maxBuyTax" class="form-input" value="10" step="0.1">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Max Sell Tax %</label>
                        <input type="number" id="maxSellTax" class="form-input" value="10" step="0.1">
                    </div>
                </div>
            </div>

            <!-- Sell Settings -->
            <div class="form-section" style="margin-top: 2rem;">
                <h4 style="margin-bottom: 1rem; color: var(--accent-blue);">Sell Configuration</h4>
                
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Take Profit %</label>
                        <input type="number" id="stopEarnPercent" class="form-input" value="100" step="10">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Stop Loss %</label>
                        <input type="number" id="stopLossPercent" class="form-input" value="50" step="5">
                    </div>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Sell Mode</label>
                        <select id="sellMode" class="form-input">
                            <option value="mixed">Mixed (Smart)</option>
                            <option value="only_copy">Copy Only</option>
                            <option value="only_tp_sl">TP/SL Only</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label class="form-label">Sell Amount Type</label>
                        <select id="sellAmountType" class="form-input">
                            <option value="all">Sell All</option>
                            <option value="follow_amount">Follow Target</option>
                        </select>
                    </div>
                </div>
            </div>

            <!-- Safety Settings -->
            <div class="form-section" style="margin-top: 2rem;">
                <h4 style="margin-bottom: 1rem; color: var(--accent-blue);">Safety Settings</h4>
                
                <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem;">
                    <label class="checkbox-label">
                        <input type="checkbox" id="skipHoneyPot" checked>
                        <span>Skip Honeypot Tokens</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" id="skipFreezableToken" checked>
                        <span>Skip Freezable Tokens</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" id="skipMintableToken" checked>
                        <span>Skip Mintable Tokens</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" id="skipDelegatedToken">
                        <span>Skip Delegated Tokens</span>
                    </label>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-top: 1rem;">
                    <div class="form-group">
                        <label class="form-label">Min LP USD</label>
                        <input type="number" id="minLpUsd" class="form-input" value="10000">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Min Burned LP %</label>
                        <input type="number" id="minBurnedLp" class="form-input" value="20" step="1" max="100">
                    </div>
                </div>
            </div>

            <!-- DEX Selection -->
            <div class="form-section" style="margin-top: 2rem;">
                <h4 style="margin-bottom: 1rem; color: var(--accent-blue);">DEX Selection</h4>
                <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5rem;">
                    <label class="checkbox-label">
                        <input type="checkbox" name="dexFilter" value="raydium_amm" checked>
                        <span>Raydium AMM</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" name="dexFilter" value="pump" checked>
                        <span>Pump.fun</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" name="dexFilter" value="meteora_dlmm">
                        <span>Meteora DLMM</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" name="dexFilter" value="orca_wp">
                        <span>Orca Whirlpool</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" name="dexFilter" value="moonshot">
                        <span>Moonshot</span>
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" name="dexFilter" value="raydium_clmm">
                        <span>Raydium CLMM</span>
                    </label>
                </div>
            </div>
        `;
    },

    // Load preset data into form
    loadPresetData: function(preset) {
        // Basic info
        document.getElementById('presetName').value = preset.name || '';
        document.getElementById('presetDescription').value = preset.description || '';

        // Buy settings
        const buy = preset.buy_settings || {};
        this.setFieldValue('buyAmountType', buy.buyAmountType || 'fixed_amount');
        this.setFieldValue('maxBuyAmountUI', buy.maxBuyAmountUI || '0.1');
        this.setFieldValue('buyRatio', buy.buyRatio || 1.5);
        this.setFieldValue('maxSlippage', (buy.maxSlippage || 0.1) * 100);
        this.setFieldValue('minTokenMCUSD', buy.minTokenMCUSD || 10000);
        this.setFieldValue('maxTokenMCUSD', buy.maxTokenMCUSD || 1000000);
        this.setFieldValue('maxBuyTax', (buy.maxBuyTax || 0.1) * 100);
        this.setFieldValue('maxSellTax', (buy.maxSellTax || 0.1) * 100);

        // Sell settings
        const sell = preset.sell_settings || {};
        this.setFieldValue('stopEarnPercent', (sell.stopEarnPercent || 1) * 100);
        this.setFieldValue('stopLossPercent', (sell.stopLossPercent || 0.5) * 100);
        this.setFieldValue('sellMode', sell.mode || 'mixed');
        this.setFieldValue('sellAmountType', sell.sellAmountType || 'all');

        // Safety settings
        this.setCheckbox('skipHoneyPot', buy.skipHoneyPot);
        this.setCheckbox('skipFreezableToken', buy.skipFreezableToken);
        this.setCheckbox('skipMintableToken', buy.skipMintableToken);
        this.setCheckbox('skipDelegatedToken', buy.skipDelegatedToken);
        this.setFieldValue('minLpUsd', buy.minLpUsd || 10000);
        this.setFieldValue('minBurnedLp', (buy.minBurnedLp || 0.2) * 100);

        // DEX filters
        const dexFilter = preset.dex_filter || ['raydium_amm', 'pump'];
        document.querySelectorAll('input[name="dexFilter"]').forEach(cb => {
            cb.checked = dexFilter.includes(cb.value);
        });
    },

    // Helper to set field value
    setFieldValue: function(id, value) {
        const field = document.getElementById(id);
        if (field) field.value = value;
    },

    // Helper to set checkbox
    setCheckbox: function(id, checked) {
        const cb = document.getElementById(id);
        if (cb) cb.checked = !!checked;
    },

    // Save preset
    save: async function() {
        const name = document.getElementById('presetName').value.trim();
        if (!name) {
            showNotification('Preset name is required', 'error');
            return;
        }

        // Collect form data
        const data = this.collectFormData();
        
        try {
            const url = this.isEditing ? 
                `/api/dbot/presets/${this.currentPreset.name}` : 
                '/api/dbot/presets';
            const method = this.isEditing ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method: method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });

            const result = await response.json();

            if (response.ok) {
                showNotification(
                    this.isEditing ? 'Preset updated successfully!' : 'Preset created successfully!',
                    'success'
                );
                this.close();
                loadPresets(); // Refresh preset list
            } else {
                showNotification('Failed to save preset: ' + (result.error || result.message), 'error');
            }
        } catch (error) {
            console.error('Error saving preset:', error);
            showNotification('Failed to save preset', 'error');
        }
    },

    // Collect all form data
    collectFormData: function() {
        // Get DEX filters
        const dexFilter = [];
        document.querySelectorAll('input[name="dexFilter"]:checked').forEach(cb => {
            dexFilter.push(cb.value);
        });

        // Build buy settings matching API format
        const buySettings = {
            enabled: true,
            startHour: null,
            endHour: null,
            buyAmountType: document.getElementById('buyAmountType').value,
            maxBuyAmountUI: document.getElementById('maxBuyAmountUI').value,
            buyRatio: parseFloat(document.getElementById('buyRatio').value) || 1.5,
            maxBalanceUI: 100,
            reservedAmountUI: 0.01,
            targetMinAmountUI: 0.1,
            targetMaxAmountUI: 0.5,
            minTokenMCUSD: parseInt(document.getElementById('minTokenMCUSD').value) || 10000,
            maxTokenMCUSD: parseInt(document.getElementById('maxTokenMCUSD').value) || 1000000,
            maxBuyTax: (parseFloat(document.getElementById('maxBuyTax').value) || 10) / 100,
            maxSellTax: (parseFloat(document.getElementById('maxSellTax').value) || 10) / 100,
            customFeeAndTip: false,
            priorityFee: "0.00005",
            gasFeeDelta: 5,
            maxFeePerGas: 100,
            jitoEnabled: true,
            jitoTip: 0.001,
            maxSlippage: (parseFloat(document.getElementById('maxSlippage').value) || 10) / 100,
            skipFreezableToken: document.getElementById('skipFreezableToken').checked,
            skipMintableToken: document.getElementById('skipMintableToken').checked,
            skipDelegatedToken: document.getElementById('skipDelegatedToken').checked,
            skipNotOpensource: false,
            skipHoneyPot: document.getElementById('skipHoneyPot').checked,
            skipTargetIncreasePosition: false,
            minBurnedLp: (parseFloat(document.getElementById('minBurnedLp').value) || 20) / 100,
            minLpUsd: parseInt(document.getElementById('minLpUsd').value) || 10000,
            minTokenAgeMs: 10000000,
            maxTokenAgeMs: 100000000,
            maxTopHoldPercent: 0.5,
            maxBuyTimesPerToken: 5,
            maxBuyAmountPerToken: 0.1,
            buyExist: false,
            buyOncePerWallet: false,
            concurrentNodes: 2,
            retries: 1
        };

        // Build sell settings matching API format
        const sellSettings = {
            enabled: true,
            startHour: null,
            endHour: null,
            mode: document.getElementById('sellMode').value,
            sellAmountType: document.getElementById('sellAmountType').value,
            xTargetRatio: 2,
            sellSpeedType: "accurate",
            targetMinAmountUI: 0.1,
            targetMaxAmountUI: 0.5,
            stopEarnPercent: (parseFloat(document.getElementById('stopEarnPercent').value) || 100) / 100,
            stopLossPercent: (parseFloat(document.getElementById('stopLossPercent').value) || 50) / 100,
            stopEarnGroup: null,  // No segmented TP
            stopLossGroup: null,  // No segmented SL
            trailingStopGroup: [{ pricePercent: 0.2, amountPercent: 1 }],
            pnlOrderExpireDelta: 86400000,
            pnlOrderExpireExecute: false,
            pnlOrderUseMidPrice: false,
            sellMode: "smart",
            migrateSellPercent: 1,
            minDevSellPercent: 0.5,
            devSellPercent: 1,
            customFeeAndTip: false,
            priorityFee: "",
            gasFeeDelta: 5,
            maxFeePerGas: 100,
            jitoEnabled: true,
            jitoTip: 0.001,
            maxSlippage: 0.1,
            concurrentNodes: 2,
            retries: 1
        };

        return {
            name: document.getElementById('presetName').value,
            description: document.getElementById('presetDescription').value,
            buy_settings: buySettings,
            sell_settings: sellSettings,
            dex_filter: dexFilter,
            use_segmented_tp: false,
            preferred_tp_strategy: 'conservative'
        };
    },

    // Close modal
    close: function() {
        const modal = document.getElementById('presetFormModal');
        if (modal) modal.remove();
        this.currentPreset = null;
        this.isEditing = false;
    }
};

// Update global functions to use new form
window.openCreatePreset = function() {
    presetForm.open();
};

window.editPreset = function(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (preset) {
        presetForm.open(preset);
    }
};