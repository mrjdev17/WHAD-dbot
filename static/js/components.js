/**
 * WHAD Analytics - Interactive Components
 * Handles modals, dropdowns, sidebar, and other interactive UI elements
 */

// ==========================================
// SIDEBAR MANAGER
// ==========================================

class SidebarManager {
    constructor() {
        this.sidebar = document.getElementById('sidebar');
        this.overlay = document.getElementById('sidebar-overlay');
        this.mainContent = document.getElementById('main-content');
        this.isCollapsed = false;
        this.isMobile = window.innerWidth <= 767;
        
        this.init();
    }
    
    init() {
        // Handle window resize
        window.addEventListener('resize', () => {
            const wasMobile = this.isMobile;
            this.isMobile = window.innerWidth <= 767;
            
            // If switching from mobile to desktop or vice versa
            if (wasMobile !== this.isMobile) {
                this.handleResponsiveChange();
            }
        });
        
        // Handle overlay click
        if (this.overlay) {
            this.overlay.addEventListener('click', () => {
                this.hideSidebar();
            });
        }
        
        // Handle escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && this.isMobile && this.sidebar?.classList.contains('active')) {
                this.hideSidebar();
            }
        });
        
        // Set active nav link based on current page
        this.setActiveNavLink();
        
        // Restore collapsed state on desktop
        if (!this.isMobile) {
            const wasCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
            if (wasCollapsed) {
                this.collapseSidebar();
            }
        }
    }
    
    toggleSidebar() {
        if (this.isMobile) {
            if (this.sidebar?.classList.contains('active')) {
                this.hideSidebar();
            } else {
                this.showSidebar();
            }
        } else {
            if (this.isCollapsed) {
                this.expandSidebar();
            } else {
                this.collapseSidebar();
            }
        }
    }
    
    showSidebar() {
        if (this.sidebar) {
            this.sidebar.classList.add('active');
            this.overlay?.classList.add('active');
            document.body.style.overflow = 'hidden';
        }
    }
    
    hideSidebar() {
        if (this.sidebar) {
            this.sidebar.classList.remove('active');
            this.overlay?.classList.remove('active');
            document.body.style.overflow = '';
        }
    }
    
    collapseSidebar() {
        if (this.sidebar && this.mainContent) {
            this.sidebar.classList.add('collapsed');
            this.mainContent.classList.add('sidebar-collapsed');
            this.isCollapsed = true;
            localStorage.setItem('sidebarCollapsed', 'true');
        }
    }
    
    expandSidebar() {
        if (this.sidebar && this.mainContent) {
            this.sidebar.classList.remove('collapsed');
            this.mainContent.classList.remove('sidebar-collapsed');
            this.isCollapsed = false;
            localStorage.setItem('sidebarCollapsed', 'false');
        }
    }
    
    handleResponsiveChange() {
        if (this.isMobile) {
            // Switching to mobile
            this.hideSidebar();
            this.sidebar?.classList.remove('collapsed');
            this.mainContent?.classList.remove('sidebar-collapsed');
        } else {
            // Switching to desktop
            this.hideSidebar();
            // Restore collapsed state from localStorage
            const wasCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
            if (wasCollapsed) {
                this.collapseSidebar();
            }
        }
    }
    
    setActiveNavLink() {
        const currentPath = window.location.pathname;
        const navLinks = document.querySelectorAll('.nav-link');
        
        navLinks.forEach(link => {
            const linkPath = new URL(link.href).pathname;
            if (linkPath === currentPath) {
                link.classList.add('active');
            } else {
                link.classList.remove('active');
            }
        });
    }
}

// Global sidebar functions
let sidebarManager;

function toggleSidebar() {
    sidebarManager?.toggleSidebar();
}

function focusWalletInput() {
    const walletInput = document.querySelector('input[name="wallet_address"]');
    if (walletInput) {
        walletInput.focus();
        walletInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
}

function refreshDashboard() {
    // Show loading state
    const refreshBtn = document.querySelector('.quick-action-btn i.fa-sync-alt');
    if (refreshBtn) {
        refreshBtn.classList.add('fa-spin');
    }
    
    // Refresh dashboard data
    if (typeof loadUserStats === 'function') {
        loadUserStats();
    }
    
    // Stop spinning after 2 seconds
    setTimeout(() => {
        if (refreshBtn) {
            refreshBtn.classList.remove('fa-spin');
        }
        notifications.success('Dashboard refreshed successfully');
    }, 2000);
}

// Placeholder functions for sidebar navigation - these would be implemented based on actual functionality
function openRecentScansModal() {
    modals.show(modals.create({
        title: 'Recent Scan History',
        content: '<div class="loading">Loading recent scans...</div>'
    }));
}

function openPerformanceModal() {
    modals.show(modals.create({
        title: 'Performance Analytics',
        content: '<div class="loading">Loading performance data...</div>'
    }));
}

function openTrendsModal() {
    modals.show(modals.create({
        title: 'Market Trends',
        content: '<div class="loading">Loading market trend data...</div>'
    }));
}

function openLeaderboardModal() {
    modals.show(modals.create({
        title: 'Top Performing Wallets',
        content: '<div class="loading">Loading leaderboard data...</div>'
    }));
}

function openBulkAnalysisModal() {
    modals.show(modals.create({
        title: 'Bulk Wallet Analysis',
        content: `
            <form class="bulk-analysis-form">
                <div class="form-group">
                    <label>Wallet Addresses (one per line)</label>
                    <textarea rows="8" placeholder="Enter wallet addresses, one per line..."></textarea>
                </div>
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">Analyze All</button>
                    <button type="button" class="btn btn-secondary" onclick="modals.closeAll()">Cancel</button>
                </div>
            </form>
        `
    }));
}

function openExportModal() {
    modals.show(modals.create({
        title: 'Export Data',
        content: `
            <form class="export-form">
                <div class="form-group">
                    <label>Export Options</label>
                    <div class="checkbox-group">
                        <label><input type="checkbox" checked> Watchlist Data</label>
                        <label><input type="checkbox" checked> Recent Scans</label>
                        <label><input type="checkbox"> Performance Data</label>
                    </div>
                </div>
                <div class="form-group">
                    <label>Export Format</label>
                    <select>
                        <option value="xlsx">Excel (.xlsx)</option>
                        <option value="csv">CSV</option>
                        <option value="json">JSON</option>
                    </select>
                </div>
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">Export</button>
                    <button type="button" class="btn btn-secondary" onclick="modals.closeAll()">Cancel</button>
                </div>
            </form>
        `
    }));
}

function openHelpModal() {
    modals.show(modals.create({
        title: 'Help & Documentation',
        content: `
            <div class="help-content">
                <h4>Wallet Analysis</h4>
                <p>Enter a wallet address to analyze its holdings and performance.</p>
                <h4>Watchlist</h4>
                <p>Add wallets to track their performance over time.</p>
                <h4>Keyboard Shortcuts</h4>
                <ul>
                    <li><kbd>Ctrl + K</kbd> - Focus search</li>
                    <li><kbd>Esc</kbd> - Close modals</li>
                </ul>
            </div>
        `
    }));
}

function openFeedbackModal() {
    modals.show(modals.create({
        title: 'Send Feedback',
        content: `
            <form class="feedback-form">
                <div class="form-group">
                    <label>Feedback Type</label>
                    <select>
                        <option>Bug Report</option>
                        <option>Feature Request</option>
                        <option>General Feedback</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Message</label>
                    <textarea rows="6" placeholder="Please describe your feedback..."></textarea>
                </div>
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">Send</button>
                    <button type="button" class="btn btn-secondary" onclick="modals.closeAll()">Cancel</button>
                </div>
            </form>
        `
    }));
}

function openShortcutsModal() {
    modals.show(modals.create({
        title: 'Keyboard Shortcuts',
        content: `
            <div class="shortcuts-content">
                <div class="shortcut-category">
                    <h4>Navigation</h4>
                    <div><kbd>Ctrl + K</kbd> <span>Focus search</span></div>
                    <div><kbd>Ctrl + B</kbd> <span>Toggle sidebar</span></div>
                    <div><kbd>Esc</kbd> <span>Close modal</span></div>
                </div>
            </div>
        `
    }));
}

function openUserSettings() {
    modals.show(modals.create({
        title: 'User Settings',
        content: `
            <form class="settings-form">
                <div class="form-group">
                    <label>Theme</label>
                    <select>
                        <option>Dark (Current)</option>
                        <option>Light</option>
                        <option>Auto</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Notifications</label>
                    <div class="checkbox-group">
                        <label><input type="checkbox" checked> Analysis Complete</label>
                        <label><input type="checkbox" checked> Watchlist Updates</label>
                    </div>
                </div>
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">Save</button>
                    <button type="button" class="btn btn-secondary" onclick="modals.closeAll()">Cancel</button>
                </div>
            </form>
        `
    }));
}

function openWatchlistQuickAdd() {
    modals.show(modals.create({
        title: 'Quick Add to Watchlist',
        content: `
            <form class="quick-add-form">
                <div class="form-group">
                    <label>Wallet Address</label>
                    <input type="text" placeholder="Enter wallet address" required>
                </div>
                <div class="form-group">
                    <label>Wallet Name (Optional)</label>
                    <input type="text" placeholder="Give this wallet a name">
                </div>
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">Add to Watchlist</button>
                    <button type="button" class="btn btn-secondary" onclick="modals.closeAll()">Cancel</button>
                </div>
            </form>
        `
    }));
}

// ==========================================
// MODAL MANAGER
// ==========================================

class ModalManager {
    constructor() {
        this.activeModals = new Set();
        this.init();
    }

    init() {
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.closeAll();
            }
        });
    }

    create(options = {}) {
        const modalId = `modal-${Date.now()}`;
        const modal = createElement('div', {
            className: 'modal-backdrop',
            id: modalId
        }, `
            <div class="modal">
                <div class="modal-header">
                    <h3 class="modal-title">${options.title || 'Modal'}</h3>
                    <button class="modal-close" onclick="modals.close('${modalId}')">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="modal-body">
                    ${options.content || ''}
                </div>
            </div>
        `);

        if (options.onShow) modal.onShow = options.onShow;
        return modal;
    }

    show(modal) {
        if (typeof modal === 'string') {
            modal = this.create({ content: modal });
        }
        document.body.appendChild(modal);
        this.activeModals.add(modal);
        if (modal.onShow) modal.onShow();
        return modal;
    }

    close(modal) {
        if (typeof modal === 'string') {
            modal = $(modal);
        }
        if (modal && this.activeModals.has(modal)) {
            if (modal.parentNode) {
                modal.parentNode.removeChild(modal);
            }
            this.activeModals.delete(modal);
        }
    }

    closeAll() {
        this.activeModals.forEach(modal => this.close(modal));
    }

    confirm(message, options = {}) {
        return new Promise((resolve) => {
            const modal = this.create({
                title: options.title || 'Confirm',
                content: `
                    <p>${message}</p>
                    <div class="modal-actions">
                        <button class="btn btn-secondary" onclick="modals.close('${modal.id}'); window.modalResolve(false);">Cancel</button>
                        <button class="btn btn-primary" onclick="modals.close('${modal.id}'); window.modalResolve(true);">Confirm</button>
                    </div>
                `
            });
            window.modalResolve = resolve;
            this.show(modal);
        });
    }
}

// ==========================================
// DROPDOWN MANAGER
// ==========================================

class DropdownManager {
    constructor() {
        this.activeDropdowns = new Set();
        this.init();
    }

    init() {
        // Close dropdowns on outside click
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.dropdown')) {
                this.closeAll();
            }
        });

        // Handle dropdown toggles
        document.addEventListener('click', (e) => {
            const toggle = e.target.closest('.dropdown-toggle');
            if (toggle) {
                e.preventDefault();
                e.stopPropagation();
                this.toggle(toggle.closest('.dropdown'));
            }
        });
    }

    toggle(dropdown) {
        if (typeof dropdown === 'string') {
            dropdown = $(dropdown);
        }

        if (dropdown) {
            if (this.activeDropdowns.has(dropdown)) {
                this.close(dropdown);
            } else {
                this.open(dropdown);
            }
        }
    }

    open(dropdown) {
        if (typeof dropdown === 'string') {
            dropdown = $(dropdown);
        }

        if (dropdown) {
            // Close other dropdowns first
            this.closeAll();
            
            dropdown.classList.add('open');
            this.activeDropdowns.add(dropdown);

            // Position dropdown
            this.position(dropdown);
        }
    }

    close(dropdown) {
        if (typeof dropdown === 'string') {
            dropdown = $(dropdown);
        }

        if (dropdown) {
            dropdown.classList.remove('open');
            this.activeDropdowns.delete(dropdown);
        }
    }

    closeAll() {
        this.activeDropdowns.forEach(dropdown => {
            this.close(dropdown);
        });
    }

    position(dropdown) {
        const menu = dropdown.querySelector('.dropdown-menu');
        if (!menu) return;

        const rect = dropdown.getBoundingClientRect();
        const menuRect = menu.getBoundingClientRect();
        const viewportHeight = window.innerHeight;
        const viewportWidth = window.innerWidth;

        // Reset positioning
        menu.style.top = '';
        menu.style.bottom = '';
        menu.style.left = '';
        menu.style.right = '';

        // Vertical positioning
        if (rect.bottom + menuRect.height > viewportHeight) {
            menu.style.bottom = '100%';
            menu.style.marginBottom = '8px';
        } else {
            menu.style.top = '100%';
            menu.style.marginTop = '8px';
        }

        // Horizontal positioning
        if (rect.right + menuRect.width > viewportWidth) {
            menu.style.right = '0';
        } else {
            menu.style.left = '0';
        }
    }
}

// ==========================================
// TAB MANAGER
// ==========================================

class TabManager {
    constructor() {
        this.init();
    }

    init() {
        // Handle tab clicks
        document.addEventListener('click', (e) => {
            const tab = e.target.closest('.tab-button');
            if (tab) {
                e.preventDefault();
                this.showTab(tab);
            }
        });
    }

    showTab(tab) {
        if (typeof tab === 'string') {
            tab = $(tab);
        }

        if (tab) {
            const tabGroup = tab.closest('.tab-group');
            const targetId = tab.dataset.tab;

            if (tabGroup && targetId) {
                // Update tab buttons
                tabGroup.querySelectorAll('.tab-button').forEach(btn => {
                    btn.classList.remove('active');
                });
                tab.classList.add('active');

                // Update tab contents
                const tabContainer = tabGroup.closest('.tab-container') || 
                                   document.querySelector(`[data-tab-container="${tabGroup.dataset.tabs}"]`);
                
                if (tabContainer) {
                    tabContainer.querySelectorAll('.tab-content').forEach(content => {
                        content.classList.remove('active');
                    });
                    
                    const targetContent = tabContainer.querySelector(`#${targetId}`);
                    if (targetContent) {
                        targetContent.classList.add('active');
                    }
                }
            }
        }
    }
}

// ==========================================
// TOOLTIP MANAGER
// ==========================================

class TooltipManager {
    constructor() {
        this.tooltip = null;
        this.init();
    }

    init() {
        // Handle tooltip hover
        document.addEventListener('mouseenter', (e) => {
            if (e.target.hasAttribute('data-tooltip')) {
                this.show(e.target);
            }
        }, true);

        document.addEventListener('mouseleave', (e) => {
            if (e.target.hasAttribute('data-tooltip')) {
                this.hide();
            }
        }, true);
    }

    show(element) {
        const text = element.getAttribute('data-tooltip');
        if (!text) return;

        // Create tooltip
        this.tooltip = createElement('div', {
            className: 'tooltip-popup',
            style: 'position: absolute; z-index: 1000; pointer-events: none;'
        }, text);

        document.body.appendChild(this.tooltip);

        // Position tooltip
        this.position(element);
    }

    hide() {
        if (this.tooltip) {
            this.tooltip.remove();
            this.tooltip = null;
        }
    }

    position(element) {
        if (!this.tooltip) return;

        const rect = element.getBoundingClientRect();
        const tooltipRect = this.tooltip.getBoundingClientRect();
        
        let top = rect.top - tooltipRect.height - 8;
        let left = rect.left + (rect.width / 2) - (tooltipRect.width / 2);

        // Adjust if tooltip goes off screen
        if (top < 0) {
            top = rect.bottom + 8;
        }
        
        if (left < 0) {
            left = 8;
        } else if (left + tooltipRect.width > window.innerWidth) {
            left = window.innerWidth - tooltipRect.width - 8;
        }

        this.tooltip.style.top = `${top + window.scrollY}px`;
        this.tooltip.style.left = `${left + window.scrollX}px`;
    }
}

// ==========================================
// INITIALIZE MANAGERS
// ==========================================

// Create global instances
const modals = new ModalManager();
const dropdowns = new DropdownManager();
const tabs = new TabManager();
const tooltips = new TooltipManager();

// Global functions for backward compatibility
window.openModal = (options) => modals.show(modals.create(options));
window.closeModal = (modal) => modals.close(modal);
window.confirmAction = (message, options) => modals.confirm(message, options);
window.alertMessage = (message, options) => modals.alert(message, options);

// Expose sidebar toggle function
window.toggleSidebar = toggleSidebar;

// Proxy functionality has been removed - use sidebar navigation instead

// Ensure the SidebarManager is created once the DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    if (!window.sidebarManager) {
        sidebarManager = new SidebarManager();
        window.sidebarManager = sidebarManager;
    }
});

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        ModalManager, DropdownManager, TabManager, TooltipManager,
        modals, dropdowns, tabs, tooltips
    };
} 