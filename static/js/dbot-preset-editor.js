/**
 * DBot Preset Editor - Form-based preset configuration
 * Replaces JSON editing with structured form fields
 */

class DBotPresetEditor {
    constructor() {
        this.currentPreset = null;
        this.isEditing = false;
        this.formSections = {
            basic: 'Basic Settings',
            buy: 'Buy Configuration',
            sell: 'Sell Configuration',
            safety: 'Safety Settings',
            advanced: 'Advanced Settings'
        };
    }

    /**
     * Open preset editor modal
     * @param {Object} preset - Existing preset to edit (optional)
     */
    openEditor(preset = null) {
        this.currentPreset = preset;
        this.isEditing = !!preset;
        
        const modal = this.createModal();
        document.body.appendChild(modal);
        
        if (preset) {
            this.loadPresetData(preset);
        }
        
        modal.style.display = 'flex';
    }

    /**
     * Create the modal structure
     */
    createModal() {
        const existingModal = document.getElementById('presetEditorModal');
        if (existingModal) {
            existingModal.remove();
        }

        const modal = document.createElement('div');
        modal.id = 'presetEditorModal';
        modal.className = 'modal-overlay';
        modal.innerHTML = `
            <div class="modal preset-editor-modal">
                <div class="modal-header">
                    <h3 class="modal-title">${this.isEditing ? 'Edit Preset' : 'Create Preset'}</h3>
                    <button class="modal-close" onclick="presetEditor.closeEditor()">&times;</button>
                </div>
                <div class="modal-body">
                    <div class="preset-editor-container">
                        <div class="editor-sidebar">
                            ${this.createSidebarNavigation()}
                        </div>
                        <div class="editor-content">
                            <form id="presetEditorForm" onsubmit="return false;">
                                ${this.createFormSections()}
                            </form>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="presetEditor.closeEditor()">Cancel</button>
                    <button class="btn btn-primary" onclick="presetEditor.savePreset()">
                        <i class="fas fa-save"></i>
                        ${this.isEditing ? 'Update Preset' : 'Create Preset'}
                    </button>
                </div>
            </div>
        `;

        return modal;
    }

    /**
     * Create sidebar navigation
     */
    createSidebarNavigation() {
        return Object.entries(this.formSections).map(([key, label], index) => `
            <div class="sidebar-item ${index === 0 ? 'active' : ''}" 
                 onclick="presetEditor.showSection('${key}')">
                <i class="fas fa-${this.getSectionIcon(key)}"></i>
                <span>${label}</span>
            </div>
        `).join('');
    }

    /**
     * Get icon for section
     */
    getSectionIcon(section) {
        const icons = {
            basic: 'cog',
            buy: 'shopping-cart',
            sell: 'coins',
            safety: 'shield-alt',
            advanced: 'sliders-h'
        };
        return icons[section] || 'cog';
    }

    /**
     * Create all form sections
     */
    createFormSections() {
        return `
            ${this.createBasicSection()}
            ${this.createBuySection()}
            ${this.createSellSection()}
            ${this.createSafetySection()}
            ${this.createAdvancedSection()}
        `;
    }

    /**
     * Create basic settings section
     */
    createBasicSection() {
        return `
            <div class="form-section" id="section-basic">
                <h4 class="section-title">Basic Settings</h4>
                
                <div class="form-group">
                    <label class="form-label">Preset Name</label>
                    <input type="text" id="presetName" class="form-input" 
                           placeholder="e.g., Conservative Trading" required>
                </div>
                
                <div class="form-group">
                    <label class="form-label">Description</label>
                    <textarea id="presetDescription" class="form-input" rows="3"
                              placeholder="Describe the trading strategy"></textarea>
                </div>
                
                <div class="form-group">
                    <label class="form-label">
                        <input type="checkbox" id="presetEnabled" checked>
                        <span>Enable this preset</span>
                    </label>
                </div>

                <div class="form-group">
                    <label class="form-label">DEX Filters</label>
                    <div class="checkbox-group">
                        ${this.createDexCheckboxes()}
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Create DEX filter checkboxes
     */
    createDexCheckboxes() {
        const dexes = [
            { id: 'raydium_amm', name: 'Raydium AMM' },
            { id: 'raydium_clmm', name: 'Raydium CLMM' },
            { id: 'pump', name: 'Pump.fun' },
            { id: 'meteora_dlmm', name: 'Meteora DLMM' },
            { id: 'orca_wp', name: 'Orca Whirlpool' },
            { id: 'moonshot', name: 'Moonshot' }
        ];

        return dexes.map(dex => `
            <label class="checkbox-label">
                <input type="checkbox" name="dexFilter" value="${dex.id}" checked>
                <span>${dex.name}</span>
            </label>
        `).join('');
    }

    /**
     * Create buy configuration section
     */
    createBuySection() {
        return `
            <div class="form-section" id="section-buy" style="display: none;">
                <h4 class="section-title">Buy Configuration</h4>
                
                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Buy Amount Type</label>
                        <select id="buyAmountType" class="form-input" onchange="presetEditor.updateBuyAmountFields()">
                            <option value="fixed_amount">Fixed Amount</option>
                            <option value="follow_amount">Follow Target Amount</option>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Max Buy Amount (SOL)</label>
                        <input type="number" id="maxBuyAmountUI" class="form-input" 
                               step="0.01" min="0.01" value="0.1">
                    </div>
                </div>

                <div class="form-row" id="buyRatioRow" style="display: none;">
                    <div class="form-group">
                        <label class="form-label">Buy Ratio</label>
                        <input type="number" id="buyRatio" class="form-input" 
                               step="0.1" min="0.1" value="1.5">
                        <div class="form-help">Multiplier for target's buy amount</div>
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Max Balance (SOL)</label>
                        <input type="number" id="maxBalanceUI" class="form-input" 
                               step="0.1" min="0.1" value="100">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Reserved Amount (SOL)</label>
                        <input type="number" id="reservedAmountUI" class="form-input" 
                               step="0.01" min="0" value="0.01">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Min Target Amount (SOL)</label>
                        <input type="number" id="targetMinAmountUI" class="form-input" 
                               step="0.01" min="0" value="0.1">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Max Target Amount (SOL)</label>
                        <input type="number" id="targetMaxAmountUI" class="form-input" 
                               step="0.01" min="0" value="0.5">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Min Token MC (USD)</label>
                        <input type="number" id="minTokenMCUSD" class="form-input" 
                               step="1000" min="0" value="10000">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Max Token MC (USD)</label>
                        <input type="number" id="maxTokenMCUSD" class="form-input" 
                               step="1000" min="0" value="1000000">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Max Buy Tax (%)</label>
                        <input type="number" id="maxBuyTax" class="form-input" 
                               step="0.1" min="0" max="100" value="10">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Max Sell Tax (%)</label>
                        <input type="number" id="maxSellTax" class="form-input" 
                               step="0.1" min="0" max="100" value="10">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Max Slippage (%)</label>
                        <input type="number" id="buyMaxSlippage" class="form-input" 
                               step="0.1" min="0.1" max="50" value="10">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">JITO Tip (SOL)</label>
                        <input type="number" id="jitoTip" class="form-input" 
                               step="0.0001" min="0" value="0.001">
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Create sell configuration section
     */
    createSellSection() {
        return `
            <div class="form-section" id="section-sell" style="display: none;">
                <h4 class="section-title">Sell Configuration</h4>
                
                <div class="form-row">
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

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Take Profit (%)</label>
                        <input type="number" id="stopEarnPercent" class="form-input" 
                               step="10" min="0" value="100">
                        <div class="form-help">Percentage gain to trigger sell</div>
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Stop Loss (%)</label>
                        <input type="number" id="stopLossPercent" class="form-input" 
                               step="5" min="0" max="100" value="50">
                        <div class="form-help">Percentage loss to trigger sell</div>
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Sell Speed Type</label>
                        <select id="sellSpeedType" class="form-input">
                            <option value="accurate">Accurate</option>
                            <option value="fast">Fast</option>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">X Target Ratio</label>
                        <input type="number" id="xTargetRatio" class="form-input" 
                               step="0.1" min="0.1" value="2">
                    </div>
                </div>

                <div class="form-group">
                    <label class="form-label">Sell Strategy</label>
                    <select id="sellStrategy" class="form-input">
                        <option value="smart">Smart (Dev Activity Based)</option>
                        <option value="fixed">Fixed Percentage</option>
                    </select>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Min Dev Sell %</label>
                        <input type="number" id="minDevSellPercent" class="form-input" 
                               step="0.1" min="0" max="1" value="0.5">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Dev Sell %</label>
                        <input type="number" id="devSellPercent" class="form-input" 
                               step="0.1" min="0" max="1" value="1">
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Create safety settings section
     */
    createSafetySection() {
        return `
            <div class="form-section" id="section-safety" style="display: none;">
                <h4 class="section-title">Safety Settings</h4>
                
                <div class="safety-toggles">
                    <label class="toggle-label">
                        <input type="checkbox" id="skipHoneyPot" checked>
                        <span>Skip Honeypot Tokens</span>
                    </label>
                    
                    <label class="toggle-label">
                        <input type="checkbox" id="skipFreezableToken" checked>
                        <span>Skip Freezable Tokens</span>
                    </label>
                    
                    <label class="toggle-label">
                        <input type="checkbox" id="skipMintableToken" checked>
                        <span>Skip Mintable Tokens</span>
                    </label>
                    
                    <label class="toggle-label">
                        <input type="checkbox" id="skipDelegatedToken">
                        <span>Skip Delegated Tokens</span>
                    </label>
                    
                    <label class="toggle-label">
                        <input type="checkbox" id="skipNotOpensource">
                        <span>Skip Non-Open Source</span>
                    </label>
                    
                    <label class="toggle-label">
                        <input type="checkbox" id="skipTargetIncreasePosition">
                        <span>Skip Target Increase Position</span>
                    </label>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Min Burned LP (%)</label>
                        <input type="number" id="minBurnedLp" class="form-input" 
                               step="0.1" min="0" max="1" value="0.2">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Min LP USD</label>
                        <input type="number" id="minLpUsd" class="form-input" 
                               step="1000" min="0" value="10000">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Min Token Age (ms)</label>
                        <input type="number" id="minTokenAgeMs" class="form-input" 
                               step="1000" min="0" value="10000000">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Max Token Age (ms)</label>
                        <input type="number" id="maxTokenAgeMs" class="form-input" 
                               step="1000" min="0" value="100000000">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Max Top Hold %</label>
                        <input type="number" id="maxTopHoldPercent" class="form-input" 
                               step="0.01" min="0" max="1" value="0.5">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Max Buy Times Per Token</label>
                        <input type="number" id="maxBuyTimesPerToken" class="form-input" 
                               step="1" min="1" value="5">
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Create advanced settings section
     */
    createAdvancedSection() {
        return `
            <div class="form-section" id="section-advanced" style="display: none;">
                <h4 class="section-title">Advanced Settings</h4>
                
                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Concurrent Nodes</label>
                        <input type="number" id="concurrentNodes" class="form-input" 
                               step="1" min="1" max="10" value="2">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Retries</label>
                        <input type="number" id="retries" class="form-input" 
                               step="1" min="0" max="5" value="1">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Priority Fee</label>
                        <input type="text" id="priorityFee" class="form-input" 
                               placeholder="0.00005" value="0.00005">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Gas Fee Delta</label>
                        <input type="number" id="gasFeeDelta" class="form-input" 
                               step="1" min="0" value="5">
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">PNL Order Expire Delta (ms)</label>
                        <input type="number" id="pnlOrderExpireDelta" class="form-input" 
                               step="1000" min="0" value="86400000">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Migrate Sell Percent</label>
                        <input type="number" id="migrateSellPercent" class="form-input" 
                               step="0.1" min="0" max="1" value="1">
                    </div>
                </div>

                <div class="form-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="jitoEnabled" checked>
                        <span>Enable JITO</span>
                    </label>
                </div>

                <div class="form-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="customFeeAndTip">
                        <span>Use Custom Fee and Tip</span>
                    </label>
                </div>

                <div class="form-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="buyExist">
                        <span>Buy Existing Positions</span>
                    </label>
                </div>

                <div class="form-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="buyOncePerWallet">
                        <span>Buy Once Per Wallet</span>
                    </label>
                </div>
            </div>
        `;
    }

    /**
     * Show specific section
     */
    showSection(sectionKey) {
        // Hide all sections
        document.querySelectorAll('.form-section').forEach(section => {
            section.style.display = 'none';
        });

        // Show selected section
        const section = document.getElementById(`section-${sectionKey}`);
        if (section) {
            section.style.display = 'block';
        }

        // Update sidebar
        document.querySelectorAll('.sidebar-item').forEach(item => {
            item.classList.remove('active');
        });
        event.target.closest('.sidebar-item').classList.add('active');
    }

    /**
     * Update buy amount fields based on type
     */
    updateBuyAmountFields() {
        const buyType = document.getElementById('buyAmountType').value;
        const buyRatioRow = document.getElementById('buyRatioRow');
        
        if (buyType === 'follow_amount') {
            buyRatioRow.style.display = 'flex';
        } else {
            buyRatioRow.style.display = 'none';
        }
    }

    /**
     * Load preset data into form
     */
    loadPresetData(preset) {
        // Basic settings
        document.getElementById('presetName').value = preset.name || '';
        document.getElementById('presetDescription').value = preset.description || '';
        document.getElementById('presetEnabled').checked = preset.enabled !== false;

        // Load buy settings
        const buySettings = preset.buy_settings || {};
        this.loadFormData(buySettings, 'buy');

        // Load sell settings
        const sellSettings = preset.sell_settings || {};
        this.loadFormData(sellSettings, 'sell');

        // Load DEX filters
        if (preset.dex_filter) {
            document.querySelectorAll('input[name="dexFilter"]').forEach(checkbox => {
                checkbox.checked = preset.dex_filter.includes(checkbox.value);
            });
        }
    }

    /**
     * Load form data from settings object
     */
    loadFormData(settings, prefix) {
        Object.entries(settings).forEach(([key, value]) => {
            const element = document.getElementById(key) || document.getElementById(prefix + key);
            if (element) {
                if (element.type === 'checkbox') {
                    element.checked = !!value;
                } else {
                    element.value = value;
                }
            }
        });
    }

    /**
     * Save preset
     */
    async savePreset() {
        const formData = this.collectFormData();
        
        // Validate required fields
        if (!formData.name) {
            showNotification('Preset name is required', 'error');
            return;
        }

        // Create preset using the template
        const presetData = {
            name: formData.name,
            description: formData.description || '',
            enabled: formData.enabled,
            buy_settings: this.buildBuySettings(formData),
            sell_settings: this.buildSellSettings(formData),
            dex_filter: formData.dexFilter,
            use_segmented_tp: false,  // As requested, no segmented SL
            preferred_tp_strategy: 'conservative'
        };

        try {
            const url = this.isEditing ? 
                `/api/dbot/presets/${this.currentPreset.name}` : 
                '/api/dbot/presets';
            const method = this.isEditing ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method: method,
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(presetData)
            });

            const result = await response.json();

            if (response.ok) {
                showNotification(
                    this.isEditing ? 'Preset updated successfully!' : 'Preset created successfully!',
                    'success'
                );
                this.closeEditor();
                loadPresets(); // Refresh preset list
            } else {
                showNotification('Failed to save preset: ' + (result.error || result.message), 'error');
            }
        } catch (error) {
            console.error('Error saving preset:', error);
            showNotification('Failed to save preset', 'error');
        }
    }

    /**
     * Collect all form data
     */
    collectFormData() {
        const data = {
            name: document.getElementById('presetName').value,
            description: document.getElementById('presetDescription').value,
            enabled: document.getElementById('presetEnabled').checked,
            dexFilter: []
        };

        // Collect DEX filters
        document.querySelectorAll('input[name="dexFilter"]:checked').forEach(checkbox => {
            data.dexFilter.push(checkbox.value);
        });

        // Collect all input values
        document.querySelectorAll('#presetEditorForm input, #presetEditorForm select').forEach(element => {
            if (element.id && element.id !== 'presetName' && element.id !== 'presetDescription' && 
                element.id !== 'presetEnabled' && element.name !== 'dexFilter') {
                if (element.type === 'checkbox') {
                    data[element.id] = element.checked;
                } else if (element.type === 'number') {
                    data[element.id] = parseFloat(element.value) || 0;
                } else {
                    data[element.id] = element.value;
                }
            }
        });

        return data;
    }

    /**
     * Build buy settings object
     */
    buildBuySettings(formData) {
        return {
            enabled: true,
            startHour: null,
            endHour: null,
            buyAmountType: formData.buyAmountType || 'fixed_amount',
            maxBuyAmountUI: String(formData.maxBuyAmountUI || '0.1'),
            buyRatio: formData.buyRatio || 1.5,
            maxBalanceUI: formData.maxBalanceUI || 100,
            reservedAmountUI: formData.reservedAmountUI || 0.01,
            targetMinAmountUI: formData.targetMinAmountUI || 0.1,
            targetMaxAmountUI: formData.targetMaxAmountUI || 0.5,
            minTokenMCUSD: formData.minTokenMCUSD || 10000,
            maxTokenMCUSD: formData.maxTokenMCUSD || 1000000,
            maxBuyTax: (formData.maxBuyTax || 10) / 100,
            maxSellTax: (formData.maxSellTax || 10) / 100,
            customFeeAndTip: formData.customFeeAndTip || false,
            priorityFee: formData.priorityFee || "0.00005",
            gasFeeDelta: formData.gasFeeDelta || 5,
            maxFeePerGas: 100,
            jitoEnabled: formData.jitoEnabled !== false,
            jitoTip: formData.jitoTip || 0.001,
            maxSlippage: (formData.buyMaxSlippage || 10) / 100,
            skipFreezableToken: formData.skipFreezableToken || false,
            skipMintableToken: formData.skipMintableToken || false,
            skipDelegatedToken: formData.skipDelegatedToken || false,
            skipNotOpensource: formData.skipNotOpensource || false,
            skipHoneyPot: formData.skipHoneyPot || false,
            skipTargetIncreasePosition: formData.skipTargetIncreasePosition || false,
            minBurnedLp: formData.minBurnedLp || 0.2,
            minLpUsd: formData.minLpUsd || 10000000,
            minTokenAgeMs: formData.minTokenAgeMs || 10000000,
            maxTokenAgeMs: formData.maxTokenAgeMs || 100000000,
            maxTopHoldPercent: formData.maxTopHoldPercent || 0.5,
            maxBuyTimesPerToken: formData.maxBuyTimesPerToken || 5,
            maxBuyAmountPerToken: formData.maxBuyAmountPerToken || 0.1,
            buyExist: formData.buyExist || false,
            buyOncePerWallet: formData.buyOncePerWallet || false,
            concurrentNodes: formData.concurrentNodes || 2,
            retries: formData.retries || 1
        };
    }

    /**
     * Build sell settings object
     */
    buildSellSettings(formData) {
        return {
            enabled: true,
            startHour: null,
            endHour: null,
            mode: formData.sellMode || 'mixed',
            sellAmountType: formData.sellAmountType || 'all',
            xTargetRatio: formData.xTargetRatio || 2,
            sellSpeedType: formData.sellSpeedType || 'accurate',
            targetMinAmountUI: formData.targetMinAmountUI || 0.1,
            targetMaxAmountUI: formData.targetMaxAmountUI || 0.5,
            stopEarnPercent: (formData.stopEarnPercent || 100) / 100,
            stopLossPercent: (formData.stopLossPercent || 50) / 100,
            stopEarnGroup: null,  // No segmented TP as requested
            stopLossGroup: null,  // No segmented SL as requested
            trailingStopGroup: [
                {
                    pricePercent: 0.2,
                    amountPercent: 1
                }
            ],
            pnlOrderExpireDelta: formData.pnlOrderExpireDelta || 86400000,
            pnlOrderExpireExecute: false,
            pnlOrderUseMidPrice: false,
            sellMode: formData.sellStrategy || 'smart',
            migrateSellPercent: formData.migrateSellPercent || 1,
            minDevSellPercent: formData.minDevSellPercent || 0.5,
            devSellPercent: formData.devSellPercent || 1,
            customFeeAndTip: formData.customFeeAndTip || false,
            priorityFee: "",
            gasFeeDelta: formData.gasFeeDelta || 5,
            maxFeePerGas: 100,
            jitoEnabled: formData.jitoEnabled !== false,
            jitoTip: formData.jitoTip || 0.001,
            maxSlippage: 0.1,
            concurrentNodes: formData.concurrentNodes || 2,
            retries: formData.retries || 1
        };
    }

    /**
     * Close the editor modal
     */
    closeEditor() {
        const modal = document.getElementById('presetEditorModal');
        if (modal) {
            modal.remove();
        }
        this.currentPreset = null;
        this.isEditing = false;
    }
}

// Create global instance
const presetEditor = new DBotPresetEditor();

// Add styles for the preset editor
const style = document.createElement('style');
style.textContent = `
    .preset-editor-modal {
        max-width: 900px;
        width: 90%;
        max-height: 90vh;
    }

    .preset-editor-container {
        display: flex;
        gap: 0;
        height: 600px;
        overflow: hidden;
    }

    .editor-sidebar {
        width: 200px;
        background: var(--bg-secondary);
        border-right: 1px solid var(--border-color);
        padding: 0;
    }

    .sidebar-item {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        padding: 1rem 1.5rem;
        cursor: pointer;
        transition: all 0.2s ease;
        color: var(--text-secondary);
        border-left: 3px solid transparent;
    }

    .sidebar-item:hover {
        background: rgba(59, 130, 246, 0.1);
        color: var(--text-primary);
    }

    .sidebar-item.active {
        background: rgba(59, 130, 246, 0.15);
        color: var(--accent-blue);
        border-left-color: var(--accent-blue);
    }

    .editor-content {
        flex: 1;
        padding: 2rem;
        overflow-y: auto;
    }

    .form-section {
        display: none;
    }

    .section-title {
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 1.5rem;
        padding-bottom: 0.75rem;
        border-bottom: 1px solid var(--border-color);
    }

    .form-row {
        display: flex;
        gap: 1rem;
        margin-bottom: 1rem;
    }

    .form-row .form-group {
        flex: 1;
    }

    .form-help {
        font-size: 0.75rem;
        color: var(--text-secondary);
        margin-top: 0.25rem;
    }

    .checkbox-group {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
        gap: 0.75rem;
    }

    .checkbox-label,
    .toggle-label {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        cursor: pointer;
        color: var(--text-primary);
        font-size: 0.875rem;
    }

    .safety-toggles {
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 1rem;
        margin-bottom: 2rem;
        padding: 1.5rem;
        background: var(--bg-secondary);
        border-radius: 8px;
    }

    .toggle-label {
        padding: 0.5rem;
        border-radius: 4px;
        transition: background 0.2s ease;
    }

    .toggle-label:hover {
        background: rgba(59, 130, 246, 0.1);
    }

    /* Custom scrollbar for editor content */
    .editor-content::-webkit-scrollbar {
        width: 8px;
    }

    .editor-content::-webkit-scrollbar-track {
        background: var(--bg-secondary);
    }

    .editor-content::-webkit-scrollbar-thumb {
        background: var(--border-color);
        border-radius: 4px;
    }

    .editor-content::-webkit-scrollbar-thumb:hover {
        background: var(--text-secondary);
    }
`;
document.head.appendChild(style);