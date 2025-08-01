/**
 * WHAD Analytics - Utility Functions
 * Common helper functions used throughout the application
 */

// ==========================================
// API HELPERS
// ==========================================

/**
 * Make an API request with proper error handling
 */
async function apiRequest(url, options = {}) {
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        }
    };
    
    const config = { ...defaultOptions, ...options };
    
    try {
        const response = await fetch(url, config);
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        return { success: true, data };
    } catch (error) {
        console.error('API Request failed:', error);
        return { success: false, error: error.message };
    }
}

/**
 * POST request helper
 */
async function postData(url, data) {
    return apiRequest(url, {
        method: 'POST',
        body: JSON.stringify(data)
    });
}

/**
 * GET request helper
 */
async function getData(url) {
    return apiRequest(url, {
        method: 'GET'
    });
}

// ==========================================
// DOM UTILITIES
// ==========================================

/**
 * Safe element selector
 */
function $(selector) {
    return document.querySelector(selector);
}

/**
 * Safe multiple element selector
 */
function $$(selector) {
    return document.querySelectorAll(selector);
}

/**
 * Create element with attributes and content
 */
function createElement(tag, attributes = {}, content = '') {
    const element = document.createElement(tag);
    
    Object.keys(attributes).forEach(key => {
        if (key === 'className') {
            element.className = attributes[key];
        } else if (key === 'dataset') {
            Object.keys(attributes[key]).forEach(dataKey => {
                element.dataset[dataKey] = attributes[key][dataKey];
            });
        } else {
            element.setAttribute(key, attributes[key]);
        }
    });
    
    if (content) {
        element.innerHTML = content;
    }
    
    return element;
}

/**
 * Show/hide elements
 */
function show(element) {
    if (typeof element === 'string') {
        element = $(element);
    }
    if (element) {
        element.style.display = 'block';
        element.classList.remove('hidden');
    }
}

function hide(element) {
    if (typeof element === 'string') {
        element = $(element);
    }
    if (element) {
        element.style.display = 'none';
        element.classList.add('hidden');
    }
}

function toggle(element) {
    if (typeof element === 'string') {
        element = $(element);
    }
    if (element) {
        if (element.style.display === 'none' || element.classList.contains('hidden')) {
            show(element);
        } else {
            hide(element);
        }
    }
}

// ==========================================
// FORM UTILITIES
// ==========================================

/**
 * Get form data as object
 */
function getFormData(form) {
    if (typeof form === 'string') {
        form = $(form);
    }
    
    const formData = new FormData(form);
    const data = {};
    
    for (let [key, value] of formData.entries()) {
        data[key] = value;
    }
    
    return data;
}

/**
 * Validate form fields
 */
function validateForm(form, rules = {}) {
    if (typeof form === 'string') {
        form = $(form);
    }
    
    const errors = {};
    const data = getFormData(form);
    
    Object.keys(rules).forEach(field => {
        const rule = rules[field];
        const value = data[field];
        
        // Required validation
        if (rule.required && (!value || value.trim() === '')) {
            errors[field] = rule.message || `${field} is required`;
            return;
        }
        
        // Min length validation
        if (rule.minLength && value && value.length < rule.minLength) {
            errors[field] = rule.message || `${field} must be at least ${rule.minLength} characters`;
            return;
        }
        
        // Pattern validation
        if (rule.pattern && value && !rule.pattern.test(value)) {
            errors[field] = rule.message || `${field} format is invalid`;
            return;
        }
        
        // Custom validation
        if (rule.validator && value) {
            const result = rule.validator(value);
            if (result !== true) {
                errors[field] = result || `${field} is invalid`;
                return;
            }
        }
    });
    
    return {
        isValid: Object.keys(errors).length === 0,
        errors
    };
}

/**
 * Show form validation errors
 */
function showFormErrors(form, errors) {
    if (typeof form === 'string') {
        form = $(form);
    }
    
    // Clear previous errors
    $$('.form-error').forEach(error => error.remove());
    $$('.form-control.error').forEach(control => control.classList.remove('error'));
    
    // Show new errors
    Object.keys(errors).forEach(field => {
        const input = form.querySelector(`[name="${field}"]`);
        if (input) {
            input.classList.add('error');
            
            const errorElement = createElement('span', {
                className: 'form-error'
            }, errors[field]);
            
            input.parentNode.appendChild(errorElement);
        }
    });
}

// ==========================================
// LOADING STATES
// ==========================================

/**
 * Show loading state on element
 */
function showLoading(element, text = 'Loading...') {
    if (typeof element === 'string') {
        element = $(element);
    }
    
    if (element) {
        element.classList.add('loading');
        if (element.tagName === 'BUTTON') {
            element.dataset.originalText = element.textContent;
            element.innerHTML = `<span class="loading-spinner"></span> ${text}`;
            element.disabled = true;
        }
    }
}

/**
 * Hide loading state on element
 */
function hideLoading(element) {
    if (typeof element === 'string') {
        element = $(element);
    }
    
    if (element) {
        element.classList.remove('loading');
        if (element.tagName === 'BUTTON') {
            element.innerHTML = element.dataset.originalText || 'Submit';
            element.disabled = false;
        }
    }
}

// ==========================================
// URL AND NAVIGATION
// ==========================================

/**
 * Get URL parameter
 */
function getUrlParam(param) {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get(param);
}

/**
 * Update URL parameter without page reload
 */
function updateUrlParam(param, value) {
    const url = new URL(window.location);
    url.searchParams.set(param, value);
    window.history.pushState({ path: url.href }, '', url.href);
}

// ==========================================
// LOCAL STORAGE UTILITIES
// ==========================================

/**
 * Safe localStorage operations
 */
const storage = {
    set(key, value) {
        try {
            localStorage.setItem(key, JSON.stringify(value));
            return true;
        } catch (e) {
            console.error('Failed to save to localStorage:', e);
            return false;
        }
    },
    
    get(key, defaultValue = null) {
        try {
            const item = localStorage.getItem(key);
            return item ? JSON.parse(item) : defaultValue;
        } catch (e) {
            console.error('Failed to read from localStorage:', e);
            return defaultValue;
        }
    },
    
    remove(key) {
        try {
            localStorage.removeItem(key);
            return true;
        } catch (e) {
            console.error('Failed to remove from localStorage:', e);
            return false;
        }
    },
    
    clear() {
        try {
            localStorage.clear();
            return true;
        } catch (e) {
            console.error('Failed to clear localStorage:', e);
            return false;
        }
    }
};

// ==========================================
// FORMATTING UTILITIES
// ==========================================

/**
 * Format numbers with commas
 */
function formatNumber(num, decimals = 2) {
    if (num === null || num === undefined) return '0';
    return parseFloat(num).toLocaleString('en-US', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
    });
}

/**
 * Format currency
 */
function formatCurrency(amount, currency = 'USD') {
    if (amount === null || amount === undefined) return '$0.00';
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: currency
    }).format(amount);
}

/**
 * Format percentage
 */
function formatPercentage(value, decimals = 2) {
    if (value === null || value === undefined) return '0%';
    return `${parseFloat(value).toFixed(decimals)}%`;
}

/**
 * Format wallet address (truncate)
 */
function formatWalletAddress(address, startChars = 6, endChars = 4) {
    if (!address || address.length <= startChars + endChars) {
        return address;
    }
    return `${address.slice(0, startChars)}...${address.slice(-endChars)}`;
}

/**
 * Format time ago
 */
function formatTimeAgo(date) {
    const now = new Date();
    const diffInSeconds = Math.floor((now - new Date(date)) / 1000);
    
    const intervals = [
        { label: 'year', seconds: 31536000 },
        { label: 'month', seconds: 2592000 },
        { label: 'day', seconds: 86400 },
        { label: 'hour', seconds: 3600 },
        { label: 'minute', seconds: 60 }
    ];
    
    for (const interval of intervals) {
        const count = Math.floor(diffInSeconds / interval.seconds);
        if (count > 0) {
            return `${count} ${interval.label}${count !== 1 ? 's' : ''} ago`;
        }
    }
    
    return 'Just now';
}

// ==========================================
// VALIDATION UTILITIES
// ==========================================

/**
 * Validate Solana wallet address
 */
function validateSolanaAddress(address) {
    if (!address) return false;
    
    // Basic validation - 32-44 characters, base58
    const base58Regex = /^[123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz]+$/;
    return address.length >= 32 && address.length <= 44 && base58Regex.test(address);
}

/**
 * Validate email address
 */
function validateEmail(email) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
}

// ==========================================
// DEBOUNCE UTILITY
// ==========================================

/**
 * Debounce function calls
 */
function debounce(func, wait, immediate = false) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            timeout = null;
            if (!immediate) func(...args);
        };
        const callNow = immediate && !timeout;
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
        if (callNow) func(...args);
    };
}

// ==========================================
// CLIPBOARD UTILITIES
// ==========================================

/**
 * Copy text to clipboard with visual feedback
 */
function copyToClipboard(text, button = null) {
    navigator.clipboard.writeText(text).then(() => {
        // Show visual feedback on button if provided
        if (button) {
            const originalHTML = button.innerHTML;
            const originalColor = button.style.color;
            button.innerHTML = '<i class="fas fa-check"></i>';
            button.style.color = 'var(--success-color, #28a745)';
            button.style.transform = 'scale(1.1)';
            
            setTimeout(() => {
                button.innerHTML = originalHTML;
                button.style.color = originalColor;
                button.style.transform = '';
            }, 1500);
        }
        
        // Show notification if available
        if (typeof showNotification === 'function') {
            showNotification('✅ Address copied to clipboard!', 'success');
        } else {
            // Fallback notification
            console.log('Copied to clipboard:', text);
        }
    }).catch(err => {
        console.error('Failed to copy: ', err);
        if (typeof showNotification === 'function') {
            showNotification('❌ Failed to copy address', 'error');
        }
    });
}

// ==========================================
// EXPORT FOR MODULE SYSTEMS
// ==========================================

// Export for ES6 modules (if needed)
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        apiRequest, postData, getData,
        $, $$, createElement, show, hide, toggle,
        getFormData, validateForm, showFormErrors,
        showLoading, hideLoading,
        getUrlParam, updateUrlParam,
        storage,
        formatNumber, formatCurrency, formatPercentage, formatWalletAddress, formatTimeAgo,
        validateSolanaAddress, validateEmail,
        debounce,
        copyToClipboard
    };
} 