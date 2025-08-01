/**
 * DBot JSON Simple Editor
 * Direct task creation with JSON configuration
 */

// Initialize on page load
document.addEventListener('DOMContentLoaded', async function() {
    loadApiConfig();
});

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

// Create task directly
async function createTask() {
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
            // Clear the editor
            document.getElementById('jsonEditor').value = document.getElementById('jsonEditor').placeholder;
            document.getElementById('validationStatus').innerHTML = '';
        } else {
            showNotification('Failed to create task: ' + (data.message || data.error), 'error');
        }
    } catch (error) {
        showNotification('Error creating task: ' + error.message, 'error');
    }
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