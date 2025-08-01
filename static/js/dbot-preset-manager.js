/**
 * DBot Preset Manager
 * Handles preset CRUD operations, templates, and task creation
 */

// Global state
let currentPresets = [];
let editingPreset = null;
let currentTab = 'custom';

// Empty templates - users will create their own
const PRESET_TEMPLATES = {};

// Initialize on page load
document.addEventListener('DOMContentLoaded', async function() {
    await initializeDBot();
    await loadPresets();
    loadApiConfig();
    updateStats();
});

// Initialize DBot system
async function initializeDBot() {
    console.log('Initializing DBot system...');
    try {
        const response = await fetch('/api/dbot/init', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        console.log('DBot init response status:', response.status);
        
        if (!response.ok) {
            console.error('Failed to initialize DBot system - Status:', response.status);
            const errorData = await response.json();
            console.error('Init error:', errorData);
        } else {
            const data = await response.json();
            console.log('DBot system initialized successfully:', data);
        }
    } catch (error) {
        console.error('Error initializing DBot:', error);
        console.error('This might indicate database or permission issues');
    }
}

// Load presets
async function loadPresets() {
    console.log('loadPresets() called - fetching from /api/dbot/presets');
    try {
        const response = await fetch('/api/dbot/presets');
        console.log('API Response status:', response.status, response.statusText);
        
        if (!response.ok) {
            console.error('API returned error status:', response.status);
            if (response.status === 401) {
                console.error('Authentication required - user not logged in');
                showNotification('Please log in to view presets', 'error');
            } else if (response.status === 403) {
                console.error('Access denied - user lacks DBot access');
                showNotification('DBot access required. Contact admin for access.', 'error');
            }
        }
        
        const data = await response.json();
        console.log('API Response data:', data);
        
        if (response.ok) {
            currentPresets = data.presets || [];
            console.log('Loaded presets count:', currentPresets.length);
            console.log('Presets data:', currentPresets);
            renderPresets();
            updateStats();
        } else {
            console.error('Failed to load presets:', data);
            console.error('Error message:', data.error || data.message || 'Unknown error');
            currentPresets = [];
            renderPresets();
        }
    } catch (error) {
        console.error('Error loading presets:', error);
        console.error('Network error or JSON parsing failed');
        currentPresets = [];
        renderPresets();
        showNotification('Failed to connect to server', 'error');
    }
}

// Render presets based on current tab
function renderPresets() {
    console.log('renderPresets() called');
    const container = document.getElementById('presetsContainer');
    
    if (!container) {
        console.error('ERROR: presetsContainer element not found in DOM!');
        return;
    }
    
    console.log('Current presets array:', currentPresets);
    console.log('Presets count:', currentPresets ? currentPresets.length : 0);
    
    if (!currentPresets || currentPresets.length === 0) {
        console.log('No presets found - showing empty state');
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-robot empty-state-icon"></i>
                <h3>No presets configured</h3>
                <p>Create your first preset using the button above or JSON editor</p>
            </div>
        `;
        return;
    }
    
    console.log('Rendering preset cards...');
    container.innerHTML = currentPresets.map(preset => createPresetCard(preset)).join('');
    console.log('Preset cards rendered successfully');
}

// Create preset card HTML
function createPresetCard(preset) {
    const buySettings = preset.buy_settings || preset.buySettings || {};
    
    return `
        <div class="preset-card">
            <h3 class="preset-name">${preset.name}</h3>
            <p class="preset-description">${preset.description || 'No description'}</p>
            
            <div class="preset-buy-size">
                <span class="buy-size-value">${buySettings.maxBuyAmountUI || '0.1'} SOL</span>
            </div>
            
            <div class="preset-actions">
                <button class="btn btn-sm btn-primary" onclick="usePreset('${preset.name}')">
                    <i class="fas fa-play"></i> Use
                </button>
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

// Switch preset tabs
function switchPresetTab(tab) {
    currentTab = tab;
    
    // Update tab buttons
    document.querySelectorAll('.preset-tabs .tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    // Update tab content
    document.getElementById('customPresetsTab').style.display = tab === 'custom' ? 'block' : 'none';
    document.getElementById('jsonEditorTab').style.display = tab === 'json' ? 'block' : 'none';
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

// Show preset modal with form
function showPresetModal(preset = null) {
    const modal = document.getElementById('presetModal');
    const modalBody = modal.querySelector('.modal-body');
    
    // For new presets, use the exact template format requested
    const emptyPreset = {
        enabled: false,
        name: preset?.name || "WILL_BE_AUTO_GENERATED",
        chain: "solana",
        dexFilter: null,
        targetIds: preset?.targetIds || ["REPLACE_WITH_ACTUAL_WALLET_ADDRESS"],
        tokenBlacklist: [],
        walletId: preset?.walletId || document.getElementById('walletId')?.value || "WILL_BE_AUTO_FILLED",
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
    
    // Generate modal content
    modalBody.innerHTML = `
        <form id="presetForm">
            <div class="form-group">
                <label class="form-label">Preset Name</label>
                <input type="text" id="presetName" class="form-input" value="${preset?.name || ''}" required>
            </div>
            
            <div class="form-group">
                <label class="form-label">Description</label>
                <input type="text" id="presetDescription" class="form-input" value="${preset?.description || ''}" placeholder="Brief description of this preset">
            </div>
            
            <div class="alert alert-info" style="margin: 1rem 0;">
                <i class="fas fa-info-circle"></i> <strong>Auto-Managed Features:</strong>
                <ul style="margin: 0.5rem 0 0 1.5rem; padding: 0;">
                    <li><strong>Target Wallets:</strong> Automatically filled when creating tasks</li>
                    <li><strong>Take Profit Levels:</strong> 6 segmented TP levels calculated from wallet performance</li>
                    <li><strong>Stop Loss:</strong> Not used - positions are managed through segmented TPs only</li>
                    <li><strong>Task Names:</strong> Auto-generated from wallet metrics (WR-ROI-MROI-Score)</li>
                </ul>
            </div>
            
            <!-- JSON Editor -->
            <div class="form-group">
                <label class="form-label">Preset Configuration (JSON)</label>
                <textarea id="presetJson" class="json-editor" style="min-height: 400px;">${JSON.stringify(preset?.raw_json || preset || emptyPreset, null, 2)}</textarea>
                <div class="form-help">
                    <ul style="margin: 0.5rem 0; padding-left: 1.5rem;">
                        <li>Configure buy/sell settings according to your strategy</li>
                        <li>Target wallets (targetIds) will be auto-filled when creating tasks</li>
                        <li>Take Profit levels will be calculated based on wallet performance</li>
                        <li>Task names are auto-generated from wallet metrics</li>
                    </ul>
                </div>
            </div>
        </form>
    `;
    
    // Show modal
    modal.style.display = 'flex';
}

// Close preset modal
function closePresetModal() {
    document.getElementById('presetModal').style.display = 'none';
    editingPreset = null;
}

// Save preset
async function savePreset() {
    try {
        const name = document.getElementById('presetName').value.trim();
        const description = document.getElementById('presetDescription').value.trim();
        
        if (!name) {
            showNotification('Please enter a preset name', 'error');
            return;
        }
        
        // Parse JSON configuration
        let config;
        try {
            config = JSON.parse(document.getElementById('presetJson').value);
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
            use_segmented_tp: true,  // Always true - backend handles TP automatically
            preferred_tp_strategy: 'dynamic',  // Backend will determine based on wallet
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

// Removed useTemplate function - no pre-built templates

// Use preset to create task
async function usePreset(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    // Prompt for wallet address to copy
    const walletAddress = prompt('Enter the wallet address to copy:');
    if (!walletAddress) return;
    
    try {
        // Get wallet analysis if available
        const analysisResponse = await fetch(`/api/wallet/analyze?wallet=${walletAddress}&period=7D`);
        let walletAnalysis = null;
        if (analysisResponse.ok) {
            const analysisData = await analysisResponse.json();
            walletAnalysis = analysisData.results || analysisData;
        }
        
        // Build task configuration
        const taskConfig = {
            ...preset.raw_json || preset,
            targetIds: [walletAddress],
            walletId: document.getElementById('walletId').value || undefined,
            name: generateTaskName(walletAnalysis)
        };
        
        // Note: Segmented TPs will be applied automatically by the backend based on wallet analysis
        // No need to set them here - backend handles all TP calculations
        
        // Create task
        const response = await fetch('/api/dbot/create_task', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(taskConfig)
        });
        
        const data = await response.json();
        
        if (response.ok) {
            showNotification(`Task created successfully! Task ID: ${data.task_id}`, 'success');
        } else {
            showNotification(`Failed to create task: ${data.error || data.message}`, 'error');
        }
    } catch (error) {
        showNotification(`Error creating task: ${error.message}`, 'error');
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

// Generate task name from wallet analysis
function generateTaskName(walletAnalysis) {
    if (!walletAnalysis) {
        return `task-${Date.now()}`;
    }
    
    // Extract metrics
    const winrate = Math.round(walletAnalysis.win_rate || 0);
    const roi = Math.round(walletAnalysis.overall_roi || 0);
    const medianRoi = Math.round(walletAnalysis.median_roi || 0);
    const score = Math.round(walletAnalysis.copy_score || 0);
    
    // Format: wr-roi-mroi-score
    return `${winrate}-${roi}-${medianRoi}-${score}`;
}

// Removed TP/SL conversion functions - backend handles all TP calculations automatically

// Direct task creation from JSON
async function createDirectTask() {
    if (!validateJSON()) {
        showNotification('Please fix JSON errors before creating task', 'error');
        return;
    }
    
    try {
        const taskConfig = JSON.parse(document.getElementById('jsonEditor').value);
        
        const response = await fetch('/api/dbot/create_task', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(taskConfig)
        });
        
        const data = await response.json();
        
        if (response.ok) {
            showNotification(`Task created successfully! Task ID: ${data.task_id}`, 'success');
        } else {
            showNotification(`Failed to create task: ${data.error || data.message}`, 'error');
        }
    } catch (error) {
        showNotification(`Error creating task: ${error.message}`, 'error');
    }
}

// Validate JSON
function validateJSON() {
    const jsonEditor = document.getElementById('jsonEditor');
    const validationStatus = document.getElementById('validationStatus');
    
    try {
        const json = JSON.parse(jsonEditor.value);
        const errors = [];
        
        // Check required fields
        const requiredFields = ['enabled', 'name', 'chain', 'walletId', 'targetIds', 'buySettings', 'sellSettings'];
        const missingFields = requiredFields.filter(field => !(field in json));
        
        if (missingFields.length > 0) {
            errors.push(`Missing required fields: ${missingFields.join(', ')}`);
        }
        
        // Validate buy settings
        if (json.buySettings) {
            const buy = json.buySettings;
            if (!buy.maxBuyAmountUI) {
                errors.push('maxBuyAmountUI is required in buySettings');
            } else {
                const maxBuy = parseFloat(buy.maxBuyAmountUI);
                if (isNaN(maxBuy) || maxBuy <= 0) {
                    errors.push('maxBuyAmountUI must be a positive number');
                }
                if (maxBuy > 100) {
                    errors.push('Warning: maxBuyAmountUI > 100 SOL seems very high');
                }
            }
            
            if (buy.maxSlippage > 0.5) {
                errors.push('Warning: maxSlippage > 50% may result in poor trades');
            }
            
            if (buy.minTokenMCUSD && buy.minTokenMCUSD < 1000) {
                errors.push('Warning: minTokenMCUSD < $1000 has high scam risk');
            }
        }
        
        // Validate sell settings
        if (json.sellSettings) {
            const validModes = ['mixed', 'only_copy', 'only_pnl'];
            if (json.sellSettings.mode && !validModes.includes(json.sellSettings.mode)) {
                errors.push(`Invalid sell mode. Must be one of: ${validModes.join(', ')}`);
            }
        }
        
        // Validate DEX filter
        if (!json.dexFilter || !Array.isArray(json.dexFilter) || json.dexFilter.length === 0) {
            errors.push('dexFilter must be an array with at least one DEX');
        }
        
        // Validate chain
        const validChains = ['solana', 'ethereum', 'base', 'bsc', 'tron'];
        if (!validChains.includes(json.chain)) {
            errors.push(`Invalid chain. Must be one of: ${validChains.join(', ')}`);
        }
        
        // Show validation result
        if (errors.length > 0) {
            validationStatus.innerHTML = `<i class="fas fa-times-circle"></i> ${errors[0]}`;
            if (errors.length > 1) {
                validationStatus.innerHTML += ` (+${errors.length - 1} more issues)`;
            }
            validationStatus.className = 'validation-status validation-invalid';
            return false;
        }
        
        validationStatus.innerHTML = '<i class="fas fa-check-circle"></i> Valid configuration. Backend will add 6 segmented TP levels (no SL).';
        validationStatus.className = 'validation-status validation-valid';
        return true;
        
    } catch (error) {
        validationStatus.innerHTML = '<i class="fas fa-times-circle"></i> Invalid JSON syntax: ' + error.message;
        validationStatus.className = 'validation-status validation-invalid';
        return false;
    }
}

// Load API configuration
async function loadApiConfig() {
    try {
        const response = await fetch('/api/dbot/config');
        const data = await response.json();
        
        if (response.ok) {
            if (data.api_key) {
                document.getElementById('apiKey').value = data.api_key;
                updateConnectionStatus(true);
            }
            if (data.wallet_id) {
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
    document.getElementById('activePresetsCount').textContent = currentPresets.length;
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

// Add animation styles and JSON editor improvements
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
        tab-size: 2;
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
        color: #d4d4d4;
    }
    
    .form-help {
        color: #94a3b8;
        font-size: 0.875rem;
        margin-top: 0.5rem;
    }
    
    .form-help ul {
        margin: 0.5rem 0;
        padding-left: 1.5rem;
    }
    
    .form-help li {
        margin: 0.25rem 0;
    }
    
    /* Tooltips */
    [data-tooltip] {
        position: relative;
        cursor: help;
    }
    
    [data-tooltip]:hover::before,
    [data-tooltip]:hover::after {
        display: block;
    }
    
    [data-tooltip]::before {
        content: attr(data-tooltip);
        position: absolute;
        bottom: 100%;
        left: 50%;
        transform: translateX(-50%);
        padding: 0.5rem 1rem;
        background: #1e1e1e;
        color: #d4d4d4;
        border: 1px solid #333;
        border-radius: 4px;
        font-size: 0.875rem;
        white-space: nowrap;
        z-index: 1000;
        display: none;
        margin-bottom: 0.5rem;
    }
    
    [data-tooltip]::after {
        content: '';
        position: absolute;
        bottom: 100%;
        left: 50%;
        transform: translateX(-50%);
        border: 5px solid transparent;
        border-top-color: #333;
        display: none;
        margin-bottom: 0;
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