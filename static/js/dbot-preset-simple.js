/**
 * DBot Preset Manager - Simplified Version
 * Handles preset CRUD operations and task creation
 */

// Global state
let currentPresets = [];
let editingPreset = null;
let currentTab = 'presets';

// Initialize on page load
document.addEventListener('DOMContentLoaded', async function() {
    await initializeDBot();
    await loadPresets();
    loadApiConfig();
    updateStats();
    
    // Ensure the correct tab is shown on load
    const activeTab = document.querySelector('.preset-tabs .tab-btn.active');
    if (activeTab && activeTab.textContent.includes('Presets')) {
        document.getElementById('presetsTab').style.display = 'block';
        document.getElementById('jsonEditorTab').style.display = 'none';
    }
});

// Initialize DBot system
async function initializeDBot() {
    try {
        const response = await fetch('/api/dbot/init', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            console.error('Failed to initialize DBot system');
        }
    } catch (error) {
        console.error('Error initializing DBot:', error);
    }
}

// Load presets
async function loadPresets() {
    try {
        const response = await fetch('/api/dbot/presets');
        const data = await response.json();
        
        console.log('Presets API response:', data);  // Debug log
        
        if (response.ok) {
            currentPresets = data.presets || [];
            console.log('Loaded presets:', currentPresets);  // Debug log
            renderPresets();
            updateStats();
        } else {
            console.error('Failed to load presets:', data);
            currentPresets = [];
            renderPresets();
        }
    } catch (error) {
        console.error('Error loading presets:', error);
        currentPresets = [];
        renderPresets();
    }
}

// Render presets
function renderPresets() {
    console.log('renderPresets() called');
    console.log('currentPresets:', currentPresets);
    console.log('currentPresets length:', currentPresets ? currentPresets.length : 'null');
    
    const container = document.getElementById('presetsContainer');
    
    if (!container) {
        console.error('ERROR: presetsContainer element not found in DOM!');
        return;
    }
    
    console.log('presetsContainer found:', container);
    
    if (!currentPresets || currentPresets.length === 0) {
        console.log('No presets - showing empty state');
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-robot empty-state-icon"></i>
                <h3>No presets configured</h3>
                <p>Create your first preset using the button above or JSON editor</p>
            </div>
        `;
        return;
    }
    
    console.log('Rendering', currentPresets.length, 'preset cards...');
    const presetCards = currentPresets.map(preset => createPresetCard(preset));
    console.log('Generated preset cards:', presetCards);
    container.innerHTML = presetCards.join('');
    console.log('Preset cards rendered to DOM');
}

// Create preset card HTML
function createPresetCard(preset) {
    console.log('Creating preset card for:', preset.name, preset);
    const buySettings = preset.buy_settings || preset.buySettings || {};
    
    return `
        <div class="preset-card">
            <h3 class="preset-name">${preset.name}</h3>
            <p class="preset-description">${preset.description || 'No description'}</p>
            
            <div class="preset-buy-size">
                <span class="buy-size-value">${buySettings.maxBuyAmountUI || '0.1'} SOL</span>
            </div>
            
            <div class="preset-actions">
                <button class="btn btn-sm btn-secondary" onclick="editPreset('${preset.name}')">
                    <i class="fas fa-edit"></i> Edit
                </button>
                <button class="btn btn-sm btn-secondary" onclick="duplicatePreset('${preset.name}')">
                    <i class="fas fa-copy"></i> Duplicate
                </button>
                <button class="btn btn-sm btn-danger" onclick="deletePreset('${preset.name}')">
                    <i class="fas fa-trash"></i> Delete
                </button>
            </div>
        </div>
    `;
}

// Switch tabs
function switchPresetTab(tab) {
    currentTab = tab;
    
    // Update tab buttons
    document.querySelectorAll('.preset-tabs .tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    // Update tab content
    document.getElementById('presetsTab').style.display = tab === 'presets' ? 'block' : 'none';
    document.getElementById('jsonEditorTab').style.display = tab === 'json' ? 'block' : 'none';
    
    // Render presets when switching to presets tab
    if (tab === 'presets') {
        renderPresets();
    }
    
    // Initialize JSON editor with correct template when switching to JSON tab
    if (tab === 'json') {
        setTimeout(() => {
            const jsonEditor = document.getElementById('jsonEditor');
            if (jsonEditor && (!jsonEditor.value || jsonEditor.value.trim() === '' || jsonEditor.value === jsonEditor.placeholder)) {
                // Start with empty editor - users create their own presets
                {
                    // Fallback to your exact structure
                    const fallbackJSON = {
                        enabled: false,
                        name: "WILL_BE_AUTO_GENERATED",
                        chain: "solana",
                        dexFilter: null,
                        targetIds: ["REPLACE_WITH_ACTUAL_WALLET_ADDRESS"],
                        tokenBlacklist: [],
                        walletId: "WILL_BE_AUTO_FILLED",
                        groupId: null,
                        buySettings: {
                            enabled: true,
                            startHour: null,
                            endHour: null,
                            buyAmountType: "fixed_amount",
                            maxBuyAmountUI: 0.2,
                            buyRatio: 1,
                            maxBalanceUI: 100,
                            reservedAmountUI: 0.01,
                            targetMinAmountUI: 0.01,
                            targetMaxAmountUI: 0.5,
                            minTokenMCUSD: 6000,
                            maxTokenMCUSD: 1000000,
                            maxBuyTax: 0.1,
                            maxSellTax: 0.1,
                            customFeeAndTip: true,
                            priorityFee: 0.0003,
                            gasFeeDelta: 5,
                            maxFeePerGas: 100,
                            jitoEnabled: false,
                            jitoTip: 0.0003,
                            maxSlippage: 0.25,
                            skipFreezableToken: true,
                            skipMintableToken: true,
                            skipDelegatedToken: true,
                            skipNotOpensource: false,
                            skipHoneyPot: false,
                            skipTargetIncreasePosition: false,
                            minBurnedLp: 0,
                            minLpUsd: 10000000,
                            minTokenAgeMs: 10000000,
                            maxTokenAgeMs: 100000000,
                            maxTopHoldPercent: 0.5,
                            maxBuyTimesPerToken: 5,
                            maxBuyAmountPerToken: 0.1,
                            buyExist: true,
                            buyOncePerWallet: false,
                            concurrentNodes: 2,
                            retries: 2,
                            minLiquidity: 0,
                            minHolders: 0,
                            minSocialMediaCount: 0
                        },
                        sellSettings: {
                            enabled: true,
                            startHour: null,
                            endHour: null,
                            mode: "mixed",
                            sellAmountType: "follow_ratio",
                            xTargetRatio: 2,
                            sellSpeedType: "fast",
                            targetMinAmountUI: 0.1,
                            targetMaxAmountUI: 0.5,
                            stopEarnPercent: 1,
                            stopLossPercent: 0.5,
                            stopEarnGroup: [
                                { pricePercent: 0.6, amountPercent: 0.22 },
                                { pricePercent: 0.88, amountPercent: 0.25 },
                                { pricePercent: 1.86, amountPercent: 0.21 },
                                { pricePercent: 4.01, amountPercent: 0.18 }
                            ],
                            stopLossGroup: [],
                            trailingStopGroup: null,
                            pnlOrderExpireDelta: 86400000,
                            pnlOrderExpireExecute: false,
                            pnlOrderUseMidPrice: true,
                            sellMode: "smart",
                            migrateSellPercent: 0,
                            minDevSellPercent: 0.01,
                            devSellPercent: 1,
                            customFeeAndTip: true,
                            priorityFee: 0.0002,
                            gasFeeDelta: 5,
                            maxFeePerGas: 100,
                            jitoEnabled: false,
                            jitoTip: 0.0002,
                            maxSlippage: 0.25,
                            concurrentNodes: 2,
                            retries: 4
                        }
                    };
                    jsonEditor.value = JSON.stringify(fallbackJSON, null, 2);
                }
            }
        }, 100); // Small delay to ensure DOM is ready
    }
}

// Open create preset modal
function openCreatePreset() {
    editingPreset = null;
    document.getElementById('modalTitle').textContent = 'Create New Preset';
    showPresetModal();
}

// Edit existing preset
function editPreset(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    editingPreset = preset;
    document.getElementById('modalTitle').textContent = 'Edit Preset';
    showPresetModal(preset);
}

// Show preset modal
async function showPresetModal(preset = null) {
    const modal = document.getElementById('presetModal');
    const modalBody = modal.querySelector('.modal-body');
    
    // Show loading state
    modalBody.innerHTML = '<div style="text-align: center; padding: 2rem;"><i class="fas fa-spinner fa-spin"></i> Loading preset configuration...</div>';
    modal.style.display = 'flex';
    
    // Get the preset configuration
    const presetConfig = await getPresetConfig(preset);
    
    // Generate simple form
    modalBody.innerHTML = `
        <form id="presetForm">
            <div class="form-group">
                <label class="form-label">Preset Name</label>
                <input type="text" id="modalPresetName" class="form-input" value="${preset?.name || ''}" required>
            </div>
            
            <div class="form-group">
                <label class="form-label">Description</label>
                <input type="text" id="modalPresetDescription" class="form-input" value="${preset?.description || ''}" placeholder="Brief description">
            </div>
            
            <div class="alert alert-info" style="background: rgba(59, 130, 246, 0.1); border: 1px solid rgba(59, 130, 246, 0.3); padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                <i class="fas fa-info-circle" style="color: #3b82f6;"></i> <strong>Auto-Managed Fields:</strong>
                <ul style="margin: 0.5rem 0 0 1.5rem; font-size: 0.875rem;">
                    <li><strong>Target Wallets (targetIds):</strong> Automatically filled when creating tasks</li>
                    <li><strong>Take Profit Levels:</strong> 6 segmented TP levels from wallet analysis</li>
                    <li><strong>Stop Loss:</strong> Not used - we only use segmented TPs for risk management</li>
                    <li><strong>Task Names:</strong> Generated from wallet metrics (winrate-roi-median-score)</li>
                    <li><strong>Wallet ID:</strong> Pre-filled from your DBot settings</li>
                </ul>
                <p style="margin-top: 0.5rem; font-size: 0.875rem;">Configure buy/sell parameters only. The backend handles all TP calculations automatically.</p>
            </div>
            
            <div class="form-group">
                <label class="form-label">Configuration (JSON)</label>
                <textarea id="modalPresetJson" class="json-editor" style="min-height: 400px;">${stringifyWithOrder(presetConfig)}</textarea>
            </div>
        </form>
    `;
}

// Helper function to stringify JSON with exact field order
function stringifyWithOrder(obj) {
    // Define the exact field order for the DBot API
    const topLevelOrder = [
        'enabled', 'name', 'chain', 'dexFilter', 'targetIds', 
        'walletId', 'groupId', 'tokenBlacklist', 'buySettings', 'sellSettings'
    ];
    
    const buySettingsOrder = [
        'maxBuyAmountPerToken', 'maxBuyTimesPerToken', 'targetMaxAmountUI', 
        'targetMinAmountUI', 'maxTopHoldPercent', 'maxSellTax', 'maxBuyTax',
        'maxTokenAgeMs', 'minTokenAgeMs', 'minLpUsd', 'maxBalanceUI',
        'reservedAmountUI', 'jitoTip', 'priorityFee', 'maxBuyAmountUI',
        'maxTokenMCUSD', 'minTokenMCUSD', 'buyAmountType', 'enabled',
        'maxSlippage', 'minLiquidity', 'minHolders', 'buyExist',
        'skipFreezableToken', 'skipMintableToken', 'minBurnedLp', 'retries',
        'concurrentNodes', 'buyOncePerWallet', 'gasFeeDelta', 'maxFeePerGas',
        'jitoEnabled', 'skipDelegatedToken', 'skipHoneyPot', 'skipNotOpensource',
        'skipTargetIncreasePosition', 'minSocialMediaCount', 'startHour',
        'endHour', 'customFeeAndTip', 'buyRatio'
    ];
    
    const sellSettingsOrder = [
        'pnlOrderExpireDelta', 'targetMaxAmountUI', 'targetMinAmountUI',
        'jitoTip', 'priorityFee', 'mode', 'sellAmountType', 'xTargetRatio',
        'stopLossPercent', 'stopEarnPercent', 'enabled', 'sellSpeedType',
        'maxSlippage', 'retries', 'concurrentNodes', 'gasFeeDelta',
        'maxFeePerGas', 'jitoEnabled', 'stopEarnGroup', 'stopLossGroup',
        'migrateSellPercent', 'devSellPercent', 'minDevSellPercent',
        'pnlOrderExpireExecute', 'startHour', 'endHour', 'customFeeAndTip',
        'pnlOrderUseMidPrice'
    ];
    
    // Create ordered object
    const ordered = {};
    
    // Add top-level fields in order
    for (const field of topLevelOrder) {
        if (obj.hasOwnProperty(field)) {
            if (field === 'buySettings' && obj[field]) {
                // Order buy settings
                const orderedBuy = {};
                for (const buyField of buySettingsOrder) {
                    if (obj[field].hasOwnProperty(buyField)) {
                        orderedBuy[buyField] = obj[field][buyField];
                    }
                }
                // Add any remaining fields not in our order
                for (const key in obj[field]) {
                    if (!orderedBuy.hasOwnProperty(key)) {
                        orderedBuy[key] = obj[field][key];
                    }
                }
                ordered[field] = orderedBuy;
            } else if (field === 'sellSettings' && obj[field]) {
                // Order sell settings
                const orderedSell = {};
                for (const sellField of sellSettingsOrder) {
                    if (obj[field].hasOwnProperty(sellField)) {
                        orderedSell[sellField] = obj[field][sellField];
                    }
                }
                // Add any remaining fields not in our order
                for (const key in obj[field]) {
                    if (!orderedSell.hasOwnProperty(key)) {
                        orderedSell[key] = obj[field][key];
                    }
                }
                ordered[field] = orderedSell;
            } else {
                ordered[field] = obj[field];
            }
        }
    }
    
    // Add any remaining top-level fields not in our order
    for (const key in obj) {
        if (!ordered.hasOwnProperty(key)) {
            ordered[key] = obj[key];
        }
    }
    
    return JSON.stringify(ordered, null, 2);
}

// Get preset configuration
async function getPresetConfig(preset) {
    if (preset?.raw_json) {
        return preset.raw_json;
    }
    
    // Try to get template with user's wallet ID
    if (typeof getPresetTemplate !== 'undefined') {
        try {
            return await getPresetTemplate();
        } catch (error) {
            console.error('Error getting preset template:', error);
        }
    }
    
    // Fallback to default structure
    return {
        enabled: false,
        name: "WILL_BE_AUTO_GENERATED",
        chain: "solana",
        dexFilter: null,
        targetIds: [
            "PASTE_TARGET_WALLET_ADDRESS"
        ],
        tokenBlacklist: [],
        walletId: "PASTE_YOUR_DBOT_WALLET_ID_HERE",
        groupId: null,
        buySettings: {
            enabled: true,
            startHour: null,
            endHour: null,
            buyAmountType: "fixed_amount",
            maxBuyAmountUI: 0.2,
            buyRatio: 1,
            maxBalanceUI: 100,
            reservedAmountUI: 0.01,
            targetMinAmountUI: 0.01,
            targetMaxAmountUI: 0.5,
            minTokenMCUSD: 6000,
            maxTokenMCUSD: 1000000,
            maxBuyTax: 0.1,
            maxSellTax: 0.1,
            customFeeAndTip: true,
            priorityFee: 0.0003,
            gasFeeDelta: 5,
            maxFeePerGas: 100,
            jitoEnabled: false,
            jitoTip: 0.0003,
            maxSlippage: 0.25,
            skipFreezableToken: true,
            skipMintableToken: true,
            skipDelegatedToken: true,
            skipNotOpensource: false,
            skipHoneyPot: false,
            skipTargetIncreasePosition: false,
            minBurnedLp: 0,
            minLpUsd: 10000000,
            minTokenAgeMs: 10000000,
            maxTokenAgeMs: 100000000,
            maxTopHoldPercent: 0.5,
            maxBuyTimesPerToken: 5,
            maxBuyAmountPerToken: 0.1,
            buyExist: true,
            buyOncePerWallet: false,
            concurrentNodes: 2,
            retries: 2,
            minLiquidity: 0,
            minHolders: 0,
            minSocialMediaCount: 0
        },
        sellSettings: {
            enabled: true,
            startHour: null,
            endHour: null,
            mode: "mixed",
            sellAmountType: "follow_ratio",
            xTargetRatio: 2,
            sellSpeedType: "fast",
            targetMinAmountUI: 0.1,
            targetMaxAmountUI: 0.5,
            stopEarnPercent: 1,
            stopLossPercent: 0.5,
            stopEarnGroup: [
                {
                    pricePercent: 0.6,
                    amountPercent: 0.22
                },
                {
                    pricePercent: 0.88,
                    amountPercent: 0.25
                },
                {
                    pricePercent: 1.86,
                    amountPercent: 0.21
                },
                {
                    pricePercent: 4.01,
                    amountPercent: 0.18
                }
            ],
            stopLossGroup: [],
            trailingStopGroup: null,
            pnlOrderExpireDelta: 86400000,
            pnlOrderExpireExecute: false,
            pnlOrderUseMidPrice: true,
            sellMode: "smart",
            migrateSellPercent: 0,
            minDevSellPercent: 0.01,
            devSellPercent: 1,
            customFeeAndTip: true,
            priorityFee: 0.0002,
            gasFeeDelta: 5,
            maxFeePerGas: 100,
            jitoEnabled: false,
            jitoTip: 0.0002,
            maxSlippage: 0.25,
            concurrentNodes: 2,
            retries: 4
        }
    };
}

// Close preset modal
function closePresetModal() {
    document.getElementById('presetModal').style.display = 'none';
    editingPreset = null;
}

// Save preset from modal
async function savePreset() {
    try {
        const name = document.getElementById('modalPresetName').value.trim();
        const description = document.getElementById('modalPresetDescription').value.trim();
        
        if (!name) {
            showNotification('Please enter a preset name', 'error');
            return;
        }
        
        // Parse JSON
        let config;
        try {
            config = JSON.parse(document.getElementById('modalPresetJson').value);
        } catch (e) {
            showNotification('Invalid JSON configuration', 'error');
            return;
        }
        
        // Prepare preset data
        const presetData = {
            name: name,
            description: description,
            enabled: config.enabled !== false,
            chain: config.chain || 'solana',
            dex_filter: config.dexFilter || ['raydium_amm', 'pump'],
            buy_settings: config.buySettings,
            sell_settings: config.sellSettings,
            raw_json: config
        };
        
        // Determine if creating or updating
        const isUpdate = editingPreset !== null;
        const url = isUpdate ? `/api/dbot/presets/${editingPreset.name}` : '/api/dbot/presets';
        const method = isUpdate ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(presetData)
        });
        
        const data = await response.json();
        
        if (response.ok) {
            showNotification(`Preset ${isUpdate ? 'updated' : 'created'} successfully!`, 'success');
            closePresetModal();
            loadPresets();
        } else {
            showNotification(`Failed to ${isUpdate ? 'update' : 'create'} preset: ${data.error || data.message}`, 'error');
        }
    } catch (error) {
        showNotification(`Error saving preset: ${error.message}`, 'error');
    }
}

// Save JSON as preset
async function saveJSONAsPreset() {
    const name = document.getElementById('jsonPresetName').value.trim();
    const description = document.getElementById('jsonPresetDescription').value.trim();
    
    if (!name) {
        showNotification('Please enter a preset name', 'error');
        return;
    }
    
    if (!validateJSON()) {
        return;
    }
    
    try {
        const config = JSON.parse(document.getElementById('jsonEditor').value);
        
        // Prepare preset data
        const presetData = {
            name: name,
            description: description,
            enabled: config.enabled !== false,
            chain: config.chain || 'solana',
            dex_filter: config.dexFilter || ['raydium_amm', 'pump'],
            buy_settings: config.buySettings,
            sell_settings: config.sellSettings,
            raw_json: config
        };
        
        const response = await fetch('/api/dbot/presets', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(presetData)
        });
        
        const data = await response.json();
        
        if (response.ok) {
            showNotification('Preset created successfully!', 'success');
            // Clear form
            document.getElementById('jsonPresetName').value = '';
            document.getElementById('jsonPresetDescription').value = '';
            // Switch to presets tab
            document.querySelector('.tab-btn').click();
            loadPresets();
        } else {
            showNotification(`Failed to create preset: ${data.error || data.message}`, 'error');
        }
    } catch (error) {
        showNotification(`Error saving preset: ${error.message}`, 'error');
    }
}

// Duplicate preset
function duplicatePreset(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    // Create a copy with a new name
    const duplicatedPreset = JSON.parse(JSON.stringify(preset));
    duplicatedPreset.name = `${preset.name} (Copy)`;
    duplicatedPreset.description = `Copy of ${preset.description || preset.name}`;
    
    editingPreset = null;
    document.getElementById('modalTitle').textContent = 'Create Duplicate Preset';
    showPresetModal(duplicatedPreset);
}

// Delete preset
async function deletePreset(presetName) {
    if (!confirm(`Are you sure you want to delete the preset "${presetName}"?`)) {
        return;
    }
    
    try {
        const response = await fetch(`/api/dbot/presets/${presetName}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            showNotification('Preset deleted successfully!', 'success');
            loadPresets();
        } else {
            showNotification('Failed to delete preset', 'error');
        }
    } catch (error) {
        showNotification(`Error deleting preset: ${error.message}`, 'error');
    }
}

// Validate JSON
function validateJSON() {
    const jsonEditor = document.getElementById('jsonEditor');
    const validationStatus = document.getElementById('validationStatus');
    
    try {
        const json = JSON.parse(jsonEditor.value);
        
        // Check required fields
        const requiredFields = ['buySettings', 'sellSettings'];
        const missingFields = requiredFields.filter(field => !(field in json));
        
        if (missingFields.length > 0) {
            validationStatus.innerHTML = `<i class="fas fa-times-circle"></i> Missing fields: ${missingFields.join(', ')}`;
            validationStatus.className = 'validation-status validation-invalid';
            return false;
        }
        
        validationStatus.innerHTML = '<i class="fas fa-check-circle"></i> Valid JSON configuration';
        validationStatus.className = 'validation-status validation-valid';
        return true;
        
    } catch (error) {
        validationStatus.innerHTML = '<i class="fas fa-times-circle"></i> Invalid JSON: ' + error.message;
        validationStatus.className = 'validation-status validation-invalid';
        return false;
    }
}

// Load API configuration
async function loadApiConfig() {
    try {
        const response = await fetch('/api/dbot/config');
        const data = await response.json();
        
        console.log('API Config loaded:', data);  // Debug log
        
        if (response.ok) {
            if (data.api_key) {
                document.getElementById('apiKey').value = data.api_key;
                updateConnectionStatus(true);
            }
            if (data.wallet_id) {
                console.log('Setting wallet ID:', data.wallet_id);  // Debug log
                document.getElementById('walletId').value = data.wallet_id;
            }
        }
    } catch (error) {
        console.error('Error loading API config:', error);
    }
}

// Save API configuration
async function saveApiConfig(event) {
    event.preventDefault();
    
    const apiKey = document.getElementById('apiKey').value;
    const walletId = document.getElementById('walletId').value;
    
    try {
        const response = await fetch('/api/dbot/config', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ 
                api_key: apiKey,
                wallet_id: walletId 
            })
        });
        
        if (response.ok) {
            showNotification('API configuration saved!', 'success');
            updateConnectionStatus(true);
        } else {
            showNotification('Failed to save API configuration', 'error');
        }
    } catch (error) {
        showNotification(`Error saving API config: ${error.message}`, 'error');
    }
}

// Update connection status
function updateConnectionStatus(connected) {
    const statusElement = document.getElementById('connectionStatus');
    if (connected) {
        statusElement.className = 'status-indicator status-connected';
        statusElement.innerHTML = '<i class="fas fa-circle"></i> Connected';
    } else {
        statusElement.className = 'status-indicator status-disconnected';
        statusElement.innerHTML = '<i class="fas fa-circle"></i> Disconnected';
    }
}

// Toggle API key visibility
function toggleApiKey() {
    const input = document.getElementById('apiKey');
    const icon = document.getElementById('apiKeyToggle');
    
    if (input.type === 'password') {
        input.type = 'text';
        icon.className = 'fas fa-eye-slash';
    } else {
        input.type = 'password';
        icon.className = 'fas fa-eye';
    }
}

// Update stats
function updateStats() {
    const statsElement = document.getElementById('activePresetsCount');
    if (statsElement) {
        statsElement.textContent = currentPresets.length;
    } else {
        console.warn('activePresetsCount element not found - skipping stats update');
    }
    // TODO: Fetch real stats from API
}

// Show notification
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 1rem 1.5rem;
        border-radius: 8px;
        background: ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#3b82f6'};
        color: white;
        font-weight: 500;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
        z-index: 9999;
        animation: slideIn 0.3s ease;
    `;
    notification.textContent = message;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => {
            notification.remove();
        }, 300);
    }, 3000);
}

// Add animation styles and improved JSON editor
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
    
    .json-editor {
        font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
        font-size: 13px;
        line-height: 1.5;
        background: #1e1e1e;
        color: #d4d4d4;
        border: 1px solid #333;
        border-radius: 8px;
        padding: 1rem;
        resize: vertical;
        white-space: pre;
        overflow-wrap: normal;
        overflow-x: auto;
    }
    
    .json-editor:focus {
        outline: none;
        border-color: #3b82f6;
        box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
    }
    
    .validation-status {
        margin-top: 0.5rem;
        font-size: 0.875rem;
        padding: 0.5rem;
        border-radius: 4px;
    }
    
    .validation-valid {
        color: #10b981;
        background: rgba(16, 185, 129, 0.1);
        border: 1px solid rgba(16, 185, 129, 0.3);
    }
    
    .validation-invalid {
        color: #ef4444;
        background: rgba(239, 68, 68, 0.1);
        border: 1px solid rgba(239, 68, 68, 0.3);
    }
    
    .alert {
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    
    .alert-info {
        background: rgba(59, 130, 246, 0.1);
        border: 1px solid rgba(59, 130, 246, 0.3);
        color: var(--text-primary);
    }
`;
document.head.appendChild(style);

// Handle modal clicks
window.onclick = function(event) {
    const modal = document.getElementById('presetModal');
    if (event.target === modal) {
        closePresetModal();
    }
};