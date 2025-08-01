/**
 * WHAD Analytics - Notifications System
 * Handles all user notifications and alerts
 */

class NotificationManager {
    constructor() {
        this.container = null;
        this.notifications = new Map();
        this.init();
    }

    init() {
        // Create notifications container if it doesn't exist
        this.container = $('#notifications-container');
        if (!this.container) {
            this.container = createElement('div', {
                id: 'notifications-container',
                className: 'notifications-container'
            });
            document.body.appendChild(this.container);
        }
    }

    /**
     * Show a notification
     */
    show(message, type = 'info', duration = 5000, options = {}) {
        const id = Date.now() + Math.random();
        
        const notification = createElement('div', {
            className: `notification notification-${type} fade-in`,
            dataset: { id: id }
        }, `
            <div class="notification-content">
                <div class="notification-icon">
                    ${this.getIcon(type)}
                </div>
                <div class="notification-message">
                    ${message}
                </div>
                ${options.closable !== false ? `
                    <button class="notification-close" onclick="notifications.hide('${id}')">
                        <i class="fas fa-times"></i>
                    </button>
                ` : ''}
            </div>
            ${options.showProgress !== false && duration > 0 ? `
                <div class="notification-progress">
                    <div class="notification-progress-bar"></div>
                </div>
            ` : ''}
        `);

        this.notifications.set(id, notification);
        this.container.appendChild(notification);

        // Add progress bar animation
        if (options.showProgress !== false && duration > 0) {
            const progressBar = notification.querySelector('.notification-progress-bar');
            if (progressBar) {
                setTimeout(() => {
                    progressBar.style.transition = `width ${duration}ms linear`;
                    progressBar.style.width = '0%';
                }, 10);
            }
        }

        // Auto-hide after duration
        if (duration > 0) {
            setTimeout(() => {
                this.hide(id);
            }, duration);
        }

        // Handle click actions
        if (options.onClick) {
            notification.addEventListener('click', (e) => {
                if (!e.target.closest('.notification-close')) {
                    options.onClick();
                }
            });
            notification.style.cursor = 'pointer';
        }

        return id;
    }

    /**
     * Hide a notification
     */
    hide(id) {
        const notification = this.notifications.get(id);
        if (notification) {
            notification.style.animation = 'notificationSlideOut 0.3s ease-in';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
                this.notifications.delete(id);
            }, 300);
        }
    }

    /**
     * Hide all notifications
     */
    hideAll() {
        this.notifications.forEach((notification, id) => {
            this.hide(id);
        });
    }

    /**
     * Show success notification
     */
    success(message, duration = 5000, options = {}) {
        return this.show(message, 'success', duration, options);
    }

    /**
     * Show error notification
     */
    error(message, duration = 8000, options = {}) {
        return this.show(message, 'error', duration, options);
    }

    /**
     * Show warning notification
     */
    warning(message, duration = 6000, options = {}) {
        return this.show(message, 'warning', duration, options);
    }

    /**
     * Show info notification
     */
    info(message, duration = 5000, options = {}) {
        return this.show(message, 'info', duration, options);
    }

    /**
     * Show loading notification
     */
    loading(message, options = {}) {
        return this.show(message, 'loading', 0, {
            ...options,
            closable: false,
            showProgress: false
        });
    }

    /**
     * Show confirmation dialog
     */
    confirm(message, options = {}) {
        return new Promise((resolve) => {
            const notification = createElement('div', {
                className: 'notification notification-confirm fade-in',
                style: 'position: relative; margin-bottom: var(--spacing-md);'
            }, `
                <div class="notification-content">
                    <div class="notification-icon">
                        <i class="fas fa-question-circle"></i>
                    </div>
                    <div class="notification-message">
                        ${message}
                    </div>
                    <div class="notification-actions">
                        <button class="btn btn-sm btn-primary confirm-yes">
                            ${options.yesText || 'Yes'}
                        </button>
                        <button class="btn btn-sm btn-secondary confirm-no">
                            ${options.noText || 'No'}
                        </button>
                    </div>
                </div>
            `);

            const cleanup = () => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            };

            notification.querySelector('.confirm-yes').addEventListener('click', () => {
                cleanup();
                resolve(true);
            });

            notification.querySelector('.confirm-no').addEventListener('click', () => {
                cleanup();
                resolve(false);
            });

            this.container.appendChild(notification);
        });
    }

    /**
     * Get icon for notification type
     */
    getIcon(type) {
        const icons = {
            success: '<i class="fas fa-check-circle"></i>',
            error: '<i class="fas fa-exclamation-circle"></i>',
            warning: '<i class="fas fa-exclamation-triangle"></i>',
            info: '<i class="fas fa-info-circle"></i>',
            loading: '<div class="loading-spinner"></div>'
        };
        return icons[type] || icons.info;
    }
}

// Create global instance
const notifications = new NotificationManager();

// Add CSS styles
const notificationStyles = `
.notifications-container {
    position: fixed;
    top: var(--spacing-xl);
    right: var(--spacing-xl);
    z-index: var(--z-toast);
    display: flex;
    flex-direction: column;
    gap: var(--spacing-md);
    max-width: 400px;
    width: 100%;
    pointer-events: none;
}

.notification {
    background: var(--card-bg);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: var(--spacing-lg);
    box-shadow: var(--shadow-xl);
    backdrop-filter: blur(10px);
    pointer-events: auto;
    position: relative;
    overflow: hidden;
}

.notification-success {
    border-left: 4px solid var(--success-color);
}

.notification-error {
    border-left: 4px solid var(--danger-color);
}

.notification-warning {
    border-left: 4px solid var(--warning-color);
}

.notification-info {
    border-left: 4px solid var(--info-color);
}

.notification-loading {
    border-left: 4px solid var(--accent-color);
}

.notification-confirm {
    border-left: 4px solid var(--warning-color);
}

.notification-content {
    display: flex;
    align-items: flex-start;
    gap: var(--spacing-md);
}

.notification-icon {
    color: var(--accent-color);
    font-size: var(--font-size-lg);
    margin-top: 2px;
}

.notification-success .notification-icon {
    color: var(--success-color);
}

.notification-error .notification-icon {
    color: var(--danger-color);
}

.notification-warning .notification-icon {
    color: var(--warning-color);
}

.notification-message {
    flex: 1;
    color: var(--text-primary);
    font-size: var(--font-size-sm);
    line-height: 1.5;
}

.notification-close {
    background: none;
    border: none;
    color: var(--text-muted);
    cursor: pointer;
    padding: var(--spacing-xs);
    border-radius: var(--radius-sm);
    transition: all var(--transition-fast);
    margin-left: auto;
}

.notification-close:hover {
    background: rgba(255, 255, 255, 0.1);
    color: var(--text-primary);
}

.notification-actions {
    display: flex;
    gap: var(--spacing-sm);
    margin-top: var(--spacing-md);
}

.notification-progress {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: rgba(255, 255, 255, 0.1);
}

.notification-progress-bar {
    height: 100%;
    background: var(--accent-color);
    width: 100%;
    transition: width 0s linear;
}

.notification-success .notification-progress-bar {
    background: var(--success-color);
}

.notification-error .notification-progress-bar {
    background: var(--danger-color);
}

.notification-warning .notification-progress-bar {
    background: var(--warning-color);
}

@keyframes notificationSlideOut {
    from {
        opacity: 1;
        transform: translateX(0);
    }
    to {
        opacity: 0;
        transform: translateX(100%);
    }
}

/* Mobile Styles */
@media (max-width: 768px) {
    .notifications-container {
        top: var(--spacing-lg);
        right: var(--spacing-lg);
        left: var(--spacing-lg);
        max-width: none;
    }
    
    .notification {
        padding: var(--spacing-md);
    }
    
    .notification-content {
        gap: var(--spacing-sm);
    }
    
    .notification-message {
        font-size: var(--font-size-xs);
    }
}
`;

// Inject styles
const style = document.createElement('style');
style.textContent = notificationStyles;
document.head.appendChild(style);

// Global notification functions for backward compatibility
window.showNotification = (message, type, duration) => {
    return notifications.show(message, type, duration);
};

window.showSuccess = (message, duration) => {
    return notifications.success(message, duration);
};

window.showError = (message, duration) => {
    return notifications.error(message, duration);
};

window.showWarning = (message, duration) => {
    return notifications.warning(message, duration);
};

window.showInfo = (message, duration) => {
    return notifications.info(message, duration);
};

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { NotificationManager, notifications };
} 