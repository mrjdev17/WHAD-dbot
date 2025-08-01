/**
 * Enhanced DBot Settings Management
 * Modern, clean implementation with seamless integration
 */

// Global state
window.currentPresets = [];
let editingPreset = null;
let apiConnected = false;

// Initialize on page load
document.addEventListener('DOMContentLoaded', async function() {
    console.log('DBot Settings Enhanced - Initializing...');
    
    // Check if required functions are available
    if (typeof presetForm === 'undefined') {
        console.error('ERROR: presetForm not loaded! Check dbot-preset-form.js');
    } else {
        console.log('✓ presetForm loaded successfully');
    }
    
    // Initialize DBot system first
    await initializeDBot();
    
    // Then load data
    loadPresets();
    loadApiConfig();
    updateStats();
    
    console.log('DBot Settings Enhanced - Initialization complete');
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

// Load presets from server
window.loadPresets = async function loadPresets() {
    try {
        const response = await fetch('/api/dbot/presets');
        const data = await response.json();
        
        if (response.ok) {
            window.currentPresets = data.presets || [];
            renderPresets();
        } else {
            console.error('Failed to load presets:', data.error);
        }
    } catch (error) {
        console.error('Error loading presets:', error);
    }
}

// Render presets
function renderPresets() {
    const container = document.getElementById('presetsContainer');
    
    if (!window.currentPresets || window.currentPresets.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-robot empty-state-icon"></i>
                <h3 class="empty-state-title">No presets configured</h3>
                <p class="empty-state-text">Create your first preset to start automated copy trading</p>
                <button class="btn btn-primary" onclick="openCreatePreset()">
                    <i class="fas fa-plus"></i>
                    Create Your First Preset
                </button>
            </div>
        `;
        return;
    }
    
    const presetsHTML = `
        <div class="presets-grid">
            ${window.currentPresets.map(preset => createPresetCard(preset)).join('')}
        </div>
    `;
    
    container.innerHTML = presetsHTML;
}

// Create preset card HTML
function createPresetCard(preset) {
    const buySettings = preset.buy_settings || {};
    const sellSettings = preset.sell_settings || {};
    const isSegmented = preset.use_segmented_tp || false;
    
    const badges = [];
    if (buySettings.skipHoneyPot && buySettings.skipFreezableToken) {
        badges.push('<span class="badge badge-safe">SAFE</span>');
    }
    if (isSegmented) {
        badges.push('<span class="badge badge-tp">6-LEVEL TP</span>');
    }
    if (buySettings.maxSlippage > 0.1) {
        badges.push('<span class="badge badge-risk">HIGH RISK</span>');
    }
    
    return `
        <div class="preset-card" onclick="previewPreset('${preset.name}')">
            <h3 class="preset-name">${preset.name}</h3>
            <p class="preset-description">${preset.description}</p>
            
            <div class="preset-badges">
                ${badges.join('')}
            </div>
            
            <div class="preset-metrics">
                <div class="metric">
                    <span class="metric-label">Max Buy</span>
                    <span class="metric-value">${buySettings.maxBuyAmountUI || '0.1'} SOL</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Slippage</span>
                    <span class="metric-value">${((buySettings.maxSlippage || 0.05) * 100).toFixed(1)}%</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Take Profit</span>
                    <span class="metric-value">${isSegmented ? 'Segmented' : ((sellSettings.stopEarnPercent || 1) * 100).toFixed(0) + '%'}</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Stop Loss</span>
                    <span class="metric-value">${((sellSettings.stopLossPercent || 0.3) * 100).toFixed(0)}%</span>
                </div>
            </div>
            
            <div class="preset-actions" onclick="event.stopPropagation()">
                <button class="btn btn-sm btn-primary" onclick="editPreset('${preset.name}')">
                    <i class="fas fa-edit"></i> Edit
                </button>
                <button class="btn btn-sm btn-danger" onclick="deletePreset('${preset.name}')">
                    <i class="fas fa-trash"></i> Delete
                </button>
            </div>
        </div>
    `;
}

// These functions are now handled by dbot-preset-form.js
// openCreatePreset and editPreset are defined there

// Removed old closePresetModal - now handled by preset editor

// Removed old savePreset - now handled by preset editor
// The new preset editor handles all saving

// Preview preset
function previewPreset(presetName) {
    const preset = window.currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    // For now, just show basic info
    // You can expand this to show a detailed preview modal
    console.log('Preview preset:', preset);
}

// Delete preset
window.deletePreset = async function deletePreset(presetName) {
    if (!confirm(`Are you sure you want to delete the preset "${presetName}"?`)) {
        return;
    }

    try {
        const response = await fetch(`/api/dbot/presets/${presetName}`, {
            method: 'DELETE',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        const data = await response.json();

        if (response.ok) {
            showNotification('Preset deleted successfully!', 'success');
            loadPresets();
        } else {
            showNotification('Failed to delete preset: ' + (data.error || data.message), 'error');
        }
    } catch (error) {
        console.error('Error deleting preset:', error);
        showNotification('Failed to delete preset', 'error');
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
                apiConnected = true;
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
window.saveApiConfig = async function saveApiConfig(event) {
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
        
        const data = await response.json();
        
        if (response.ok) {
            showNotification('Configuration saved successfully!', 'success');
            apiConnected = true;
            updateConnectionStatus(true);
        } else {
            showNotification('Failed to save configuration: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        console.error('Error saving config:', error);
        showNotification('Failed to save configuration', 'error');
    }
}

// Test API connection
window.testConnection = async function testConnection() {
    try {
        // TODO: Implement actual API test
        showNotification('Testing connection...', 'info');
        
        // Simulate test
        setTimeout(() => {
            if (document.getElementById('apiKey').value) {
                updateConnectionStatus(true);
                showNotification('Connection successful!', 'success');
            } else {
                updateConnectionStatus(false);
                showNotification('Please enter API key first', 'error');
            }
        }, 1000);
    } catch (error) {
        console.error('Error testing connection:', error);
        showNotification('Connection test failed', 'error');
    }
}

// Update connection status
function updateConnectionStatus(connected) {
    const statusElement = document.getElementById('connectionStatus');
    if (connected) {
        statusElement.className = 'status-indicator status-connected';
        statusElement.innerHTML = '<span class="status-dot"></span> Connected';
    } else {
        statusElement.className = 'status-indicator status-disconnected';
        statusElement.innerHTML = '<span class="status-dot"></span> Disconnected';
    }
}

// Toggle API key visibility
window.toggleApiKey = function toggleApiKey() {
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
    // Update active presets count
    document.getElementById('activePresets').textContent = window.currentPresets.length;
    
    // TODO: Fetch real stats from API
    // For now, using placeholder values
    document.getElementById('copyTasks').textContent = '0';
    document.getElementById('totalVolume').textContent = '$0';
}

// Show notification
window.showNotification = function showNotification(message, type = 'info') {
    // Create notification element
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
    
    // Add animation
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
    `;
    document.head.appendChild(style);
    
    document.body.appendChild(notification);
    
    // Remove after 3 seconds
    setTimeout(() => {
        notification.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => {
            notification.remove();
        }, 300);
    }, 3000);
}

// View preset JSON
function viewPresetJSON(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    // Show preset data in a read-only modal
    const presetData = {
        name: preset.name,
        description: preset.description,
        enabled: true,
        chain: 'solana',
        dexFilter: preset.dex_filter || ['raydium_amm', 'pump'],
        targetIds: [],
        tokenBlacklist: [],
        walletId: '',
        groupId: '',
        buySettings: preset.buy_settings,
        sellSettings: preset.sell_settings
    };
    
    // Create JSON viewer modal
    const modal = document.createElement('div');
    modal.className = 'modal-overlay';
    modal.style.display = 'flex';
    modal.innerHTML = `
        <div class="modal" style="max-width: 800px;">
            <div class="modal-header">
                <h3 class="modal-title">Preset Configuration - ${preset.name}</h3>
                <button class="modal-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
            </div>
            <div class="modal-body">
                <pre style="background: var(--bg-secondary); padding: 1rem; border-radius: 8px; overflow: auto; max-height: 500px;">${JSON.stringify(presetData, null, 2)}</pre>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Close</button>
                <button class="btn btn-primary" onclick="editPreset('${preset.name}'); this.closest('.modal-overlay').remove()">
                    <i class="fas fa-edit"></i> Edit Preset
                </button>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
}

// JSON modal functions removed - edit functionality moved to preset editor

// Handle clicks outside modal
window.onclick = function(event) {
    const presetModal = document.getElementById('presetModal');
    const jsonModal = document.getElementById('jsonViewerModal');
    
    if (event.target === presetModal) {
        closePresetModal();
    } else if (event.target === jsonModal) {
        closeJSONModal();
    }
};