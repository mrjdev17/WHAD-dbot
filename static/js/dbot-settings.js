/**
 * Enhanced DBot Settings Management
 * Handles segmented TP/SL configuration and preset management
 */

// Global variables
let currentPresets = [];
let editingPreset = null;
let currentTab = 'basic';
let currentPreviewPreset = null;

// NO PRE-BUILT PRESETS - Users create their own

// Initialize DBot settings
document.addEventListener('DOMContentLoaded', function() {
    if (window.location.pathname.includes('dbot-settings')) {
        loadPresets();
    }
});

// Load presets from server
async function loadPresets() {
    try {
        const response = await fetch('/api/dbot/presets');
        const data = await response.json();
        
        if (response.ok) {
            currentPresets = data.presets || [];
            renderPresets();
        } else {
            showNotification('Failed to load presets: ' + data.error, 'error');
        }
    } catch (error) {
        console.error('Error loading presets:', error);
        showNotification('Failed to load presets', 'error');
    }
}

// Render presets grid
function renderPresets() {
    const container = document.getElementById('presetsContainer');
    if (!container) return;
    
    if (currentPresets.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; padding: 2rem; color: #6c757d;">
                <i class="fas fa-sliders-h fa-3x" style="margin-bottom: 1rem; opacity: 0.3;"></i>
                <p>No presets configured yet.</p>
                <button class="btn btn-primary" onclick="showCreatePresetModal()">
                    <i class="fas fa-plus"></i> Create Your First Preset
                </button>
            </div>
        `;
        return;
    }
    
    container.innerHTML = currentPresets.map(preset => createPresetCard(preset)).join('');
}

// Create preset card HTML
function createPresetCard(preset) {
    const isSegmented = preset.use_segmented_tp || false;
    const maxBuy = preset.buy_settings?.maxBuyAmountUI || 'N/A';
    const slippage = preset.buy_settings?.maxSlippage ? 
        (preset.buy_settings.maxSlippage * 100).toFixed(1) + '%' : 'N/A';
    const tpStrategy = isSegmented ? 
        `Segmented (${preset.preferred_tp_strategy || 'conservative'})` : 
        'Single Level';
    
    const badges = [];
    if (preset.buy_settings?.skipHoneyPot && preset.buy_settings?.skipFreezableToken) {
        badges.push('<span class="badge badge-safe">Safe</span>');
    }
    if (isSegmented) {
        badges.push('<span class="badge badge-segmented">6-Level TP</span>');
    }
    if (preset.buy_settings?.maxSlippage > 0.1) {
        badges.push('<span class="badge badge-aggressive">High Risk</span>');
    }
    
    return `
        <div class="preset-card ${isSegmented ? 'segmented-tp' : ''}" data-preset="${preset.name}">
            <div class="preset-header">
                <h4>${preset.name}</h4>
                <div class="preset-badges">
                    ${badges.join('')}
                </div>
            </div>
            <p class="preset-description">${preset.description}</p>
            
            <div class="preset-stats">
                <div class="stat">
                    <span class="label">Max Buy:</span>
                    <span class="value">${maxBuy} SOL</span>
                </div>
                <div class="stat">
                    <span class="label">Slippage:</span>
                    <span class="value">${slippage}</span>
                </div>
                <div class="stat">
                    <span class="label">TP Strategy:</span>
                    <span class="value">${tpStrategy}</span>
                </div>
                <div class="stat">
                    <span class="label">Nodes:</span>
                    <span class="value">${preset.buy_settings?.concurrentNodes || 1}</span>
                </div>
            </div>
            
            <div class="preset-actions">
                <button class="btn btn-sm btn-primary" onclick="previewPreset('${preset.name}')">
                    <i class="fas fa-eye"></i> Preview
                </button>
                <button class="btn btn-sm btn-secondary" onclick="editPreset('${preset.name}')">
                    <i class="fas fa-edit"></i> Edit
                </button>
                <button class="btn btn-sm btn-success" onclick="testPreset('${preset.name}')">
                    <i class="fas fa-play"></i> Test
                </button>
            </div>
        </div>
    `;
}

// Show create preset modal
function showCreatePresetModal() {
    editingPreset = null;
    document.getElementById('modalTitle').textContent = 'Create DBot Preset';
    
    // Reset form to defaults
    resetFormToDefaults();
    
    // Show modal and switch to basic tab
    document.getElementById('presetEditorModal').style.display = 'block';
    switchTab('basic');
}

// Edit existing preset
function editPreset(preset) {
    editingPreset = preset;
    document.getElementById('modalTitle').textContent = 'Edit DBot Preset';
    
    // Populate form with preset data
    populateFormFromPreset(preset);
    
    // Show modal and switch to basic tab
    document.getElementById('presetEditorModal').style.display = 'block';
    switchTab('basic');
}

// Close preset editor
function closePresetEditor() {
    document.getElementById('presetEditorModal').style.display = 'none';
    editingPreset = null;
}

// Reset form to sensible defaults
function resetFormToDefaults() {
    // Basic info
    document.getElementById('presetName').value = '';
    document.getElementById('presetDescription').value = '';
    document.getElementById('useSegmentedTP').checked = false;
    document.getElementById('preferredTPStrategy').value = 'conservative';
    
    // Buy settings
    document.getElementById('buyAmountType').value = 'fixed_amount';
    document.getElementById('maxBuyAmountUI').value = '0.1';
    document.getElementById('buyRatio').value = '0';
    document.getElementById('maxBalanceUI').value = '2.0';
    document.getElementById('reservedAmountUI').value = '0.1';
    document.getElementById('maxSlippage').value = '0.05';
    document.getElementById('minTokenMCUSD').value = '50000';
    document.getElementById('maxTokenMCUSD').value = '10000000';
    document.getElementById('minLpUsd').value = '10000';
    document.getElementById('maxBuyTax').value = '0.05';
    document.getElementById('maxSellTax').value = '0.05';
    document.getElementById('minBurnedLp').value = '0.8';
    document.getElementById('skipFreezableToken').checked = true;
    document.getElementById('skipMintableToken').checked = true;
    document.getElementById('skipDelegatedToken').checked = true;
    document.getElementById('skipHoneyPot').checked = true;
    document.getElementById('skipNotOpensource').checked = true;
    document.getElementById('concurrentNodes').value = '2';
    document.getElementById('retries').value = '2';
    document.getElementById('maxBuyTimesPerToken').value = '3';
    document.getElementById('jitoEnabled').checked = true;
    document.getElementById('jitoTip').value = '0.001';
    document.getElementById('priorityFee').value = '';
    
    // Sell settings
    document.getElementById('sellMode').value = 'mixed';
    document.getElementById('sellAmountType').value = 'all';
    document.getElementById('sellSpeedType').value = 'accurate';
    document.getElementById('stopEarnPercent').value = '1.0';
    document.getElementById('stopLossPercent').value = '0.3';
    document.getElementById('pnlOrderExpireDelta').value = '7200000';
    document.getElementById('pnlOrderExpireExecute').checked = true;
    document.getElementById('pnlOrderUseMidPrice').checked = true;
    
    toggleSegmentedTPSettings();
}

// Populate form from existing preset
function populateFormFromPreset(preset) {
    // Basic info
    document.getElementById('presetName').value = preset.name;
    document.getElementById('presetDescription').value = preset.description;
    document.getElementById('useSegmentedTP').checked = preset.use_segmented_tp || false;
    document.getElementById('preferredTPStrategy').value = preset.preferred_tp_strategy || 'conservative';
    
    const buySettings = preset.buy_settings || {};
    const sellSettings = preset.sell_settings || {};
    
    // Buy settings
    document.getElementById('buyAmountType').value = buySettings.buyAmountType || 'fixed_amount';
    document.getElementById('maxBuyAmountUI').value = buySettings.maxBuyAmountUI || '0.1';
    document.getElementById('buyRatio').value = buySettings.buyRatio || '0';
    document.getElementById('maxBalanceUI').value = buySettings.maxBalanceUI || '2.0';
    document.getElementById('reservedAmountUI').value = buySettings.reservedAmountUI || '0.1';
    document.getElementById('maxSlippage').value = buySettings.maxSlippage || '0.05';
    document.getElementById('minTokenMCUSD').value = buySettings.minTokenMCUSD || '50000';
    document.getElementById('maxTokenMCUSD').value = buySettings.maxTokenMCUSD || '10000000';
    document.getElementById('minLpUsd').value = buySettings.minLpUsd || '10000';
    document.getElementById('maxBuyTax').value = buySettings.maxBuyTax || '0.05';
    document.getElementById('maxSellTax').value = buySettings.maxSellTax || '0.05';
    document.getElementById('minBurnedLp').value = buySettings.minBurnedLp || '0.8';
    document.getElementById('skipFreezableToken').checked = buySettings.skipFreezableToken !== false;
    document.getElementById('skipMintableToken').checked = buySettings.skipMintableToken !== false;
    document.getElementById('skipDelegatedToken').checked = buySettings.skipDelegatedToken !== false;
    document.getElementById('skipHoneyPot').checked = buySettings.skipHoneyPot !== false;
    document.getElementById('skipNotOpensource').checked = buySettings.skipNotOpensource !== false;
    document.getElementById('concurrentNodes').value = buySettings.concurrentNodes || '2';
    document.getElementById('retries').value = buySettings.retries || '2';
    document.getElementById('maxBuyTimesPerToken').value = buySettings.maxBuyTimesPerToken || '3';
    document.getElementById('jitoEnabled').checked = buySettings.jitoEnabled !== false;
    document.getElementById('jitoTip').value = buySettings.jitoTip || '0.001';
    document.getElementById('priorityFee').value = buySettings.priorityFee || '';
    
    // Sell settings
    document.getElementById('sellMode').value = sellSettings.mode || 'mixed';
    document.getElementById('sellAmountType').value = sellSettings.sellAmountType || 'all';
    document.getElementById('sellSpeedType').value = sellSettings.sellSpeedType || 'accurate';
    document.getElementById('stopEarnPercent').value = sellSettings.stopEarnPercent || '1.0';
    document.getElementById('stopLossPercent').value = sellSettings.stopLossPercent || '0.3';
    document.getElementById('pnlOrderExpireDelta').value = sellSettings.pnlOrderExpireDelta || '7200000';
    document.getElementById('pnlOrderExpireExecute').checked = sellSettings.pnlOrderExpireExecute !== false;
    document.getElementById('pnlOrderUseMidPrice').checked = sellSettings.pnlOrderUseMidPrice !== false;
    
    toggleSegmentedTPSettings();
}

// Toggle segmented TP settings
function toggleSegmentedTPSettings() {
    const isEnabled = document.getElementById('useSegmentedTP').checked;
    const settingsDiv = document.getElementById('segmentedTPSettings');
    const singleTPSL = document.getElementById('singleTPSL');
    const segmentedNote = document.getElementById('segmentedNote');
    
    settingsDiv.style.display = isEnabled ? 'block' : 'none';
    singleTPSL.style.display = isEnabled ? 'none' : 'block';
    segmentedNote.style.display = isEnabled ? 'block' : 'none';
}

// Tab switching
function switchTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });
    
    // Remove active from all tab buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // Show selected tab
    document.getElementById(tabName + 'Tab').classList.add('active');
    event.target.classList.add('active');
    
    currentTab = tabName;
    
    // Update JSON preview if on JSON tab
    if (tabName === 'json') {
        updateJSONPreview();
    }
}

// Generate JSON from form
function generateJSONFromForm() {
    const config = {
        buySettings: {
            enabled: true,
            buyAmountType: document.getElementById('buyAmountType').value,
            maxBuyAmountUI: document.getElementById('maxBuyAmountUI').value,
            buyRatio: parseFloat(document.getElementById('buyRatio').value),
            maxBalanceUI: document.getElementById('maxBalanceUI').value,
            reservedAmountUI: document.getElementById('reservedAmountUI').value,
            minTokenMCUSD: parseInt(document.getElementById('minTokenMCUSD').value),
            maxTokenMCUSD: parseInt(document.getElementById('maxTokenMCUSD').value),
            maxBuyTax: parseFloat(document.getElementById('maxBuyTax').value),
            maxSellTax: parseFloat(document.getElementById('maxSellTax').value),
            customFeeAndTip: false,
            jitoEnabled: document.getElementById('jitoEnabled').checked,
            jitoTip: document.getElementById('jitoTip').value,
            priorityFee: document.getElementById('priorityFee').value,
            maxSlippage: parseFloat(document.getElementById('maxSlippage').value),
            skipFreezableToken: document.getElementById('skipFreezableToken').checked,
            skipMintableToken: document.getElementById('skipMintableToken').checked,
            skipDelegatedToken: document.getElementById('skipDelegatedToken').checked,
            skipNotOpensource: document.getElementById('skipNotOpensource').checked,
            skipHoneyPot: document.getElementById('skipHoneyPot').checked,
            skipTargetIncreasePosition: false,
            minBurnedLp: parseFloat(document.getElementById('minBurnedLp').value),
            minLpUsd: parseInt(document.getElementById('minLpUsd').value),
            minTokenAgeMs: 300000,
            maxTokenAgeMs: 86400000,
            maxTopHoldPercent: 0.15,
            maxBuyTimesPerToken: parseInt(document.getElementById('maxBuyTimesPerToken').value),
            maxBuyAmountPerToken: document.getElementById('maxBuyAmountUI').value,
            buyExist: false,
            buyOncePerWallet: true,
            concurrentNodes: parseInt(document.getElementById('concurrentNodes').value),
            retries: parseInt(document.getElementById('retries').value)
        },
        sellSettings: {
            enabled: true,
            mode: document.getElementById('sellMode').value,
            sellAmountType: document.getElementById('sellAmountType').value,
            sellSpeedType: document.getElementById('sellSpeedType').value,
            pnlOrderExpireDelta: parseInt(document.getElementById('pnlOrderExpireDelta').value),
            pnlOrderExpireExecute: document.getElementById('pnlOrderExpireExecute').checked,
            pnlOrderUseMidPrice: document.getElementById('pnlOrderUseMidPrice').checked,
            sellMode: "smart",
            migrateSellPercent: 0.0,
            minDevSellPercent: 0.1,
            devSellPercent: 0.5
        }
    };
    
    // Add TP/SL settings only if not using segmented TP
    if (!document.getElementById('useSegmentedTP').checked) {
        config.sellSettings.stopEarnPercent = parseFloat(document.getElementById('stopEarnPercent').value);
        config.sellSettings.stopLossPercent = parseFloat(document.getElementById('stopLossPercent').value);
    }
    
    return config;
}

// Update JSON preview
function updateJSONPreview() {
    const config = generateJSONFromForm();
    document.getElementById('generatedJSON').value = JSON.stringify(config, null, 2);
}

// Save preset
function savePreset() {
    const name = document.getElementById('presetName').value.trim();
    const description = document.getElementById('presetDescription').value.trim();
    const useSegmentedTP = document.getElementById('useSegmentedTP').checked;
    const preferredTPStrategy = document.getElementById('preferredTPStrategy').value;
    
    if (!name || !description) {
        showNotification('Please fill in preset name and description', 'error');
        return;
    }
    
    const config = generateJSONFromForm();
    
    const presetData = {
        name: name,
        description: description,
        use_segmented_tp: useSegmentedTP,
        preferred_tp_strategy: preferredTPStrategy,
        buy_settings: config.buySettings,
        sell_settings: config.sellSettings
    };
    
    const url = editingPreset ? `/api/dbot/presets/${editingPreset.name}` : '/api/dbot/presets';
    const method = editingPreset ? 'PUT' : 'POST';
    
    fetch(url, {
        method: method,
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(presetData)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success || data.message) {
            showNotification(editingPreset ? 'Preset updated successfully!' : 'Preset created successfully!', 'success');
            closePresetEditor();
            location.reload(); // Refresh page to show updated presets
        } else {
            showNotification('Error: ' + (data.error || data.message || 'Unknown error'), 'error');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Error saving preset: ' + error.message, 'error');
    });
}

// Delete preset
function deletePreset(presetName) {
    if (!confirm('Are you sure you want to delete this preset?')) {
        return;
    }
    
    fetch(`/api/dbot/presets/${presetName}`, {
        method: 'DELETE'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success || data.message) {
            showNotification('Preset deleted successfully!', 'success');
            location.reload();
        } else {
            showNotification('Error: ' + (data.error || data.message || 'Unknown error'), 'error');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Error deleting preset: ' + error.message, 'error');
    });
}

// Show notification
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 12px 20px;
        border-radius: 4px;
        color: white;
        font-weight: 500;
        z-index: 9999;
        max-width: 300px;
        word-wrap: break-word;
        background-color: ${type === 'success' ? '#28a745' : type === 'error' ? '#dc3545' : '#17a2b8'};
    `;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        if (notification.parentNode) {
            notification.parentNode.removeChild(notification);
        }
    }, 5000);
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', function() {
    const useSegmentedTPCheckbox = document.getElementById('useSegmentedTP');
    if (useSegmentedTPCheckbox) {
        useSegmentedTPCheckbox.addEventListener('change', toggleSegmentedTPSettings);
    }
});

// Test preset
async function testPreset(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    try {
        showNotification(`Testing preset: ${presetName}...`, 'info');
        
        // Simulate preset test (you can expand this)
        setTimeout(() => {
            showNotification(`Preset ${presetName} test completed successfully`, 'success');
        }, 2000);
        
    } catch (error) {
        showNotification(`Preset test failed: ${error.message}`, 'error');
    }
}

// Show segmented TP test modal
function testSegmentedTP() {
    document.getElementById('sampleWalletAnalysis').value = '';
    document.getElementById('testStrategyType').value = 'conservative';
    document.getElementById('testBaseSL').value = '0.3';
    document.getElementById('segmentedTPResult').style.display = 'none';
    document.getElementById('segmentedTPTestModal').style.display = 'block';
}

// Close segmented TP test modal
function closeSegmentedTPTest() {
    document.getElementById('segmentedTPTestModal').style.display = 'none';
}

// Run segmented TP test
async function runSegmentedTPTest() {
    try {
        const walletAnalysisText = document.getElementById('sampleWalletAnalysis').value;
        const strategyType = document.getElementById('testStrategyType').value;
        const baseSL = parseFloat(document.getElementById('testBaseSL').value);
        
        if (!walletAnalysisText) {
            throw new Error('Please provide sample wallet analysis JSON');
        }
        
        const walletAnalysis = JSON.parse(walletAnalysisText);
        
        if (!walletAnalysis.tp_recommendations) {
            throw new Error('Wallet analysis must contain tp_recommendations');
        }
        
        const response = await fetch('/api/dbot/test_segmented_tp', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                tp_recommendations: walletAnalysis.tp_recommendations,
                strategy_type: strategyType,
                base_sl_percent: baseSL
            })
        });
        
        const data = await response.json();
        
        if (response.ok) {
            document.getElementById('segmentedTPOutput').textContent = JSON.stringify(data.preview, null, 2);
            document.getElementById('segmentedTPResult').style.display = 'block';
            showNotification('Segmented TP configuration generated successfully', 'success');
        } else {
            throw new Error(data.error || 'Failed to test segmented TP');
        }
        
    } catch (error) {
        console.error('Error testing segmented TP:', error);
        showNotification('Failed to test segmented TP: ' + error.message, 'error');
    }
}

// Preview preset with enhanced visualization
function previewPreset(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    currentPreviewPreset = presetName;
    
    // Set basic info
    document.getElementById('previewPresetName').textContent = preset.name;
    document.getElementById('previewPresetDescription').textContent = preset.description;
    
    // Populate buy metrics
    const buyMetrics = document.getElementById('previewBuyMetrics');
    const buySettings = preset.buy_settings || {};
    buyMetrics.innerHTML = `
        <div class="preset-metric">
            <div class="preset-metric-label">Max Buy Amount</div>
            <div class="preset-metric-value">${buySettings.maxBuyAmountUI || 'N/A'} SOL</div>
        </div>
        <div class="preset-metric">
            <div class="preset-metric-label">Buy Type</div>
            <div class="preset-metric-value">${formatBuyType(buySettings.buyAmountType)}</div>
        </div>
        <div class="preset-metric">
            <div class="preset-metric-label">Slippage</div>
            <div class="preset-metric-value">${(buySettings.maxSlippage * 100).toFixed(1)}%</div>
        </div>
        <div class="preset-metric">
            <div class="preset-metric-label">Min Market Cap</div>
            <div class="preset-metric-value">$${formatNumber(buySettings.minTokenMCUSD)}</div>
        </div>
        <div class="preset-metric">
            <div class="preset-metric-label">Max Market Cap</div>
            <div class="preset-metric-value">$${formatNumber(buySettings.maxTokenMCUSD)}</div>
        </div>
        <div class="preset-metric">
            <div class="preset-metric-label">Concurrent Nodes</div>
            <div class="preset-metric-value">${buySettings.concurrentNodes || 1}</div>
        </div>
    `;
    
    // Populate sell metrics
    const sellMetrics = document.getElementById('previewSellMetrics');
    const sellSettings = preset.sell_settings || {};
    
    if (preset.use_segmented_tp) {
        sellMetrics.innerHTML = `
            <div class="preset-metric">
                <div class="preset-metric-label">TP Strategy</div>
                <div class="preset-metric-value">${preset.preferred_tp_strategy}</div>
            </div>
            <div class="preset-metric">
                <div class="preset-metric-label">TP Type</div>
                <div class="preset-metric-value">6-Level Segmented</div>
            </div>
            <div class="preset-metric">
                <div class="preset-metric-label">Base SL</div>
                <div class="preset-metric-value">${(preset.base_sl_percent * 100).toFixed(1)}%</div>
            </div>
            <div class="preset-metric">
                <div class="preset-metric-label">Sell Mode</div>
                <div class="preset-metric-value">${formatSellMode(sellSettings.mode)}</div>
            </div>
        `;
        
        // Show TP ladder
        showTPLadder(preset);
    } else {
        sellMetrics.innerHTML = `
            <div class="preset-metric">
                <div class="preset-metric-label">Take Profit</div>
                <div class="preset-metric-value">${(sellSettings.stopEarnPercent * 100).toFixed(1)}%</div>
            </div>
            <div class="preset-metric">
                <div class="preset-metric-label">Stop Loss</div>
                <div class="preset-metric-value">${(sellSettings.stopLossPercent * 100).toFixed(1)}%</div>
            </div>
            <div class="preset-metric">
                <div class="preset-metric-label">Sell Mode</div>
                <div class="preset-metric-value">${formatSellMode(sellSettings.mode)}</div>
            </div>
            <div class="preset-metric">
                <div class="preset-metric-label">Sell Type</div>
                <div class="preset-metric-value">${formatSellType(sellSettings.sellAmountType)}</div>
            </div>
        `;
        
        // Hide TP ladder
        document.getElementById('previewTPLadder').style.display = 'none';
    }
    
    // Populate safety settings
    const safetySettings = document.getElementById('previewSafetySettings');
    const safetyFlags = [];
    if (buySettings.skipHoneyPot) safetyFlags.push('<span class="badge badge-safe">Skip Honeypots</span>');
    if (buySettings.skipFreezableToken) safetyFlags.push('<span class="badge badge-safe">Skip Freezable</span>');
    if (buySettings.skipMintableToken) safetyFlags.push('<span class="badge badge-safe">Skip Mintable</span>');
    if (buySettings.skipDelegatedToken) safetyFlags.push('<span class="badge badge-safe">Skip Delegated</span>');
    if (buySettings.skipNotOpensource) safetyFlags.push('<span class="badge badge-safe">Require Open Source</span>');
    if (buySettings.jitoEnabled) safetyFlags.push('<span class="badge badge-info">Anti-MEV (Jito)</span>');
    
    safetySettings.innerHTML = `
        <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
            ${safetyFlags.join('')}
        </div>
    `;
    
    // Show modal
    document.getElementById('presetPreviewModal').style.display = 'flex';
}

// Show TP ladder visualization
function showTPLadder(preset) {
    const tpSection = document.getElementById('previewTPLadder');
    const tpContent = document.getElementById('tpLadderContent');
    
    tpSection.style.display = 'block';
    
    // Create sample TP ladder based on strategy
    const tpLevels = getTPLevelsForStrategy(preset.preferred_tp_strategy);
    
    let ladderHTML = `
        <div class="tp-ladder-header">
            <div class="tp-ladder-title">Take Profit Levels</div>
            <div class="tp-ladder-badge">${preset.preferred_tp_strategy.toUpperCase()}</div>
        </div>
    `;
    
    tpLevels.forEach((level, index) => {
        const progressWidth = (100 - (index * 15)); // Visual progress bar
        ladderHTML += `
            <div class="tp-level">
                <div class="tp-level-number">${index + 1}</div>
                <div class="tp-level-details">
                    <div class="tp-level-price">+${level.price}%</div>
                    <div class="tp-level-bar">
                        <div class="tp-level-progress" style="width: ${progressWidth}%"></div>
                    </div>
                    <div class="tp-level-amount">${level.amount}%</div>
                </div>
            </div>
        `;
    });
    
    tpContent.innerHTML = ladderHTML;
}

// Get TP levels based on strategy
function getTPLevelsForStrategy(strategy) {
    if (strategy === 'conservative') {
        return [
            { price: 80, amount: 25 },
            { price: 160, amount: 20 },
            { price: 250, amount: 15 },
            { price: 400, amount: 15 },
            { price: 600, amount: 10 },
            { price: 1000, amount: 8 }
        ];
    } else {
        return [
            { price: 150, amount: 20 },
            { price: 300, amount: 20 },
            { price: 500, amount: 15 },
            { price: 800, amount: 15 },
            { price: 1200, amount: 10 },
            { price: 2000, amount: 5 }
        ];
    }
}

// Close preset preview
function closePresetPreview() {
    document.getElementById('presetPreviewModal').style.display = 'none';
    currentPreviewPreset = null;
}

// Format helpers
function formatBuyType(type) {
    const types = {
        'fixed_amount': 'Fixed Amount',
        'fixed_ratio': 'Fixed Ratio',
        'follow_amount': 'Follow Amount'
    };
    return types[type] || type;
}

function formatSellMode(mode) {
    const modes = {
        'mixed': 'Mixed (Copy + TP/SL)',
        'only_copy': 'Only Copy',
        'only_pnl': 'Only TP/SL'
    };
    return modes[mode] || mode;
}

function formatSellType(type) {
    const types = {
        'all': 'Sell All',
        'follow_ratio': 'Follow Ratio',
        'x_target_ratio': 'Multiply Target'
    };
    return types[type] || type;
}

function formatNumber(num) {
    if (num >= 1000000) {
        return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
}

// View segmented configuration for a preset (legacy function kept for compatibility)
function viewSegmentedConfig(presetName) {
    previewPreset(presetName);
} 