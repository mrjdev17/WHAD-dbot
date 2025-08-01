/**
 * DBot JSON Editor
 * Handles raw JSON editing for DBot presets
 */

// Global state
let currentPresets = [];
let editingPresetName = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', async function() {
    await initializeDBot();
    loadPresets();
    loadApiConfig();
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
        
        if (response.ok) {
            currentPresets = data.presets || [];
            renderPresets();
        }
    } catch (error) {
        console.error('Error loading presets:', error);
    }
}

// Render presets
function renderPresets() {
    const container = document.getElementById('presetsContainer');
    
    if (!currentPresets || currentPresets.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-folder-open empty-state-icon"></i>
                <h3>No presets saved yet</h3>
                <p>Create your first preset using the JSON editor above</p>
            </div>
        `;
        return;
    }
    
    const presetsHTML = `
        <div class="presets-grid">
            ${currentPresets.map(preset => createPresetCard(preset)).join('')}
        </div>
    `;
    
    container.innerHTML = presetsHTML;
}

// Create preset card
function createPresetCard(preset) {
    return `
        <div class="preset-card">
            <h3 class="preset-name">${preset.name}</h3>
            <p class="preset-description">${preset.description}</p>
            
            <div class="preset-actions">
                <button class="btn btn-sm btn-secondary" onclick="editPreset('${preset.name}')">
                    <i class="fas fa-edit"></i> Edit
                </button>
                <button class="btn btn-sm btn-primary" onclick="viewJSON('${preset.name}')">
                    <i class="fas fa-code"></i> View JSON
                </button>
                <button class="btn btn-sm btn-danger" onclick="deletePreset('${preset.name}')">
                    <i class="fas fa-trash"></i> Delete
                </button>
            </div>
        </div>
    `;
}

// Switch tabs
function switchTab(tab) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    document.querySelectorAll('.tab-content').forEach(content => {
        content.style.display = 'none';
    });
    
    if (tab === 'template') {
        document.querySelector('.tab-btn:first-child').classList.add('active');
        document.getElementById('templateTab').style.display = 'block';
    } else {
        document.querySelector('.tab-btn:last-child').classList.add('active');
        document.getElementById('referenceTab').style.display = 'block';
    }
}

// Validate JSON
function validateJSON() {
    const jsonEditor = document.getElementById('jsonEditor');
    const validationStatus = document.getElementById('validationStatus');
    
    try {
        const json = JSON.parse(jsonEditor.value);
        
        // Check required fields
        const requiredFields = ['enabled', 'name', 'chain', 'walletId', 'targetIds'];
        const missingFields = requiredFields.filter(field => !(field in json));
        
        if (missingFields.length > 0) {
            validationStatus.innerHTML = `<i class="fas fa-times-circle"></i> Missing fields: ${missingFields.join(', ')}`;
            validationStatus.className = 'validation-status validation-invalid';
            return false;
        }
        
        // Check if buySettings and sellSettings exist
        if (!json.buySettings || !json.sellSettings) {
            validationStatus.innerHTML = '<i class="fas fa-times-circle"></i> Missing buySettings or sellSettings';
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

// Save preset
async function savePreset() {
    const name = document.getElementById('presetName').value.trim();
    const description = document.getElementById('presetDescription').value.trim();
    const jsonEditor = document.getElementById('jsonEditor');
    
    if (!name || !description) {
        showNotification('Please fill in preset name and description', 'error');
        return;
    }
    
    if (!validateJSON()) {
        showNotification('Please fix JSON errors before saving', 'error');
        return;
    }
    
    try {
        const taskConfig = JSON.parse(jsonEditor.value);
        
        // Extract buy and sell settings
        const presetData = {
            name: name,
            description: description,
            buy_settings: taskConfig.buySettings || {},
            sell_settings: taskConfig.sellSettings || {},
            raw_json: taskConfig  // Store complete config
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
            showNotification('Preset saved successfully!', 'success');
            document.getElementById('presetForm').reset();
            document.getElementById('validationStatus').innerHTML = '';
            loadPresets();
        } else {
            showNotification('Failed to save preset: ' + (data.message || data.error), 'error');
        }
    } catch (error) {
        showNotification('Error saving preset: ' + error.message, 'error');
    }
}

// Edit preset
async function editPreset(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    editingPresetName = presetName;
    
    document.getElementById('editPresetName').value = preset.name;
    document.getElementById('editPresetDescription').value = preset.description;
    
    // Reconstruct full JSON from stored data
    const fullConfig = preset.raw_json || {
        enabled: true,
        name: preset.name,
        chain: 'solana',
        walletId: 'your-wallet-id',
        targetIds: ['target-wallet-address'],
        buySettings: preset.buy_settings,
        sellSettings: preset.sell_settings
    };
    
    document.getElementById('editJsonEditor').value = JSON.stringify(fullConfig, null, 2);
    document.getElementById('editPresetModal').style.display = 'flex';
}

// Update preset
async function updatePreset() {
    const name = document.getElementById('editPresetName').value.trim();
    const description = document.getElementById('editPresetDescription').value.trim();
    const jsonEditor = document.getElementById('editJsonEditor');
    
    try {
        const taskConfig = JSON.parse(jsonEditor.value);
        
        const presetData = {
            name: name,
            description: description,
            buy_settings: taskConfig.buySettings || {},
            sell_settings: taskConfig.sellSettings || {},
            raw_json: taskConfig
        };
        
        const response = await fetch(`/api/dbot/presets/${editingPresetName}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(presetData)
        });
        
        if (response.ok) {
            showNotification('Preset updated successfully!', 'success');
            closeEditModal();
            loadPresets();
        } else {
            const data = await response.json();
            showNotification('Failed to update preset: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        showNotification('Error updating preset: ' + error.message, 'error');
    }
}

// View JSON
function viewJSON(presetName) {
    const preset = currentPresets.find(p => p.name === presetName);
    if (!preset) return;
    
    const fullConfig = preset.raw_json || {
        enabled: true,
        name: preset.name,
        chain: 'solana',
        walletId: 'your-wallet-id',
        targetIds: ['target-wallet-address'],
        buySettings: preset.buy_settings,
        sellSettings: preset.sell_settings
    };
    
    // Copy to clipboard
    navigator.clipboard.writeText(JSON.stringify(fullConfig, null, 2))
        .then(() => {
            showNotification('JSON copied to clipboard!', 'success');
        })
        .catch(() => {
            showNotification('Failed to copy JSON', 'error');
        });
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
        showNotification('Error deleting preset: ' + error.message, 'error');
    }
}

// Close edit modal
function closeEditModal() {
    document.getElementById('editPresetModal').style.display = 'none';
    editingPresetName = null;
}

// Load API configuration
async function loadApiConfig() {
    try {
        const response = await fetch('/api/dbot/config');
        const data = await response.json();
        
        if (response.ok && data.api_key) {
            document.getElementById('apiKey').value = data.api_key;
            updateConnectionStatus(true);
        }
    } catch (error) {
        console.error('Error loading API config:', error);
    }
}

// Save API configuration
async function saveApiConfig(event) {
    event.preventDefault();
    
    const apiKey = document.getElementById('apiKey').value;
    
    try {
        const response = await fetch('/api/dbot/config', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ api_key: apiKey })
        });
        
        if (response.ok) {
            showNotification('API configuration saved!', 'success');
            updateConnectionStatus(true);
        } else {
            showNotification('Failed to save API configuration', 'error');
        }
    } catch (error) {
        showNotification('Error saving API config: ' + error.message, 'error');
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

// Add animation styles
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
`;
document.head.appendChild(style);

// Handle modal clicks
window.onclick = function(event) {
    const modal = document.getElementById('editPresetModal');
    if (event.target === modal) {
        closeEditModal();
    }
};