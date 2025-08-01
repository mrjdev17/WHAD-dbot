/**
 * WHAD Analytics - Sidebar Management
 * Handles sidebar navigation, responsive behavior, and modal functions
 */

// ==========================================
// SIDEBAR MANAGER
// ==========================================

// let sidebarManager;

// ==========================================
// SIDEBAR MODAL FUNCTIONS
// ==========================================

function showSimpleModal(title, content) {
    const modal = document.createElement('div');
    modal.className = 'modal-backdrop';
    modal.innerHTML = `
        <div class="modal">
            <div class="modal-header">
                <h3>${title}</h3>
                <button onclick="this.closest('.modal-backdrop').remove()">×</button>
            </div>
            <div class="modal-body">${content}</div>
        </div>
    `;
    document.body.appendChild(modal);
}

function openRecentScansModal() {
    showSimpleModal('Recent Scans', '<p>Recent scan history would appear here.</p>');
}

function openPerformanceModal() {
    showSimpleModal('Performance', '<p>Performance analytics would appear here.</p>');
}

function openTrendsModal() {
    showSimpleModal('Market Trends', '<p>Market trends would appear here.</p>');
}

function openLeaderboardModal() {
    showSimpleModal('Top Wallets', '<p>Leaderboard would appear here.</p>');
}

function openBulkAnalysisModal() {
    showSimpleModal('Bulk Analysis', '<p>Bulk analysis form would appear here.</p>');
}

function openExportModal() {
    showSimpleModal('Export Data', '<p>Export options would appear here.</p>');
}

function openHelpModal() {
    showSimpleModal('Help', '<p>Help documentation would appear here.</p>');
}

function openFeedbackModal() {
    showSimpleModal('Feedback', '<p>Feedback form would appear here.</p>');
}

function openShortcutsModal() {
    showSimpleModal('Shortcuts', '<p>Keyboard shortcuts would appear here.</p>');
}

function openUserSettings() {
    showSimpleModal('Settings', '<p>User settings would appear here.</p>');
}

function openWatchlistQuickAdd() {
    showSimpleModal('Quick Add', '<p>Quick add form would appear here.</p>');
}

// ==========================================
// DBOT FUNCTIONS
// ==========================================

// DBot settings now loads as a regular page via direct navigation
// The loadDBotSettings function has been removed in favor of direct page navigation



function initializeDBotSettings() {
    console.log('Initializing DBot settings functionality');
    
    // This function will be called after the DBot settings template is loaded
    // All the initialization logic is already in the template's script section
    
    // Add any additional initialization here if needed
    const dbotConfigForm = document.getElementById('dbot-config-form');
    const createPresetForm = document.getElementById('create-preset-form');
    
    if (dbotConfigForm) {
        console.log('DBot config form found and initialized');
    }
    
    if (createPresetForm) {
        console.log('Create preset form found and initialized');
    }
}

function updateActiveNavLink(page) {
    // Remove active class from all nav links
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });
    
    // Add active class to current page
    const activeLink = document.querySelector(`[data-page="${page}"]`);
    if (activeLink) {
        activeLink.classList.add('active');
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    console.log('DOM loaded, sidebar.js ready');
    
    // SidebarManager is created in components.js, we just ensure it exists
    if (window.sidebarManager) {
        console.log('SidebarManager already exists:', window.sidebarManager);
    } else {
        console.log('Waiting for SidebarManager from components.js...');
    }
    
    // Ensure active nav link is set
    setTimeout(() => {
        if (window.sidebarManager) {
            window.sidebarManager.setActiveNavLink();
            console.log('Active nav link set after timeout');
        }
    }, 100);
    
    // Initialize sidebar state on page load
    setTimeout(() => {
        const sidebar = document.getElementById('sidebar');
        console.log('Sidebar element found:', sidebar);
        if (sidebar && window.innerWidth > 767) {
            // Desktop: sidebar starts visible
            sidebar.classList.remove('collapsed');
            console.log('Desktop mode - sidebar initialized as visible');
        }
    }, 100);
    
    document.addEventListener('keydown', (e) => {
        if (e.ctrlKey && e.key === '/') {
            e.preventDefault();
            openHelpModal();
        }
        if (e.ctrlKey && e.key === 'k') {
            e.preventDefault();
            focusWalletInput();
        }
    });

    /* -----------------------------------------------------------------
     * Ensure any dynamically added sidebar toggle buttons are wired up.
     * This is a defensive enhancement so pages that include a toggle
     * button without the inline onclick attribute (or if the attribute
     * fails due to CSP) will still work. We simply attach a click
     * listener to every element matching the common toggle classes.
     * ----------------------------------------------------------------- */
    const bindToggleButtons = () => {
        const toggleSelectors = ['.nav-toggle', '.desktop-nav-toggle', '.mobile-nav-toggle', '.sidebar-toggle-btn'];
        toggleSelectors.forEach(sel => {
            document.querySelectorAll(sel).forEach(btn => {
                // Avoid duplicating listeners
                if (!btn.dataset.sidebarBound) {
                    btn.addEventListener('click', () => {
                        if (typeof window.toggleSidebar === 'function') {
                            window.toggleSidebar();
                        } else if (typeof window.directToggleSidebar === 'function') {
                            window.directToggleSidebar();
                        }
                    });
                    btn.dataset.sidebarBound = 'true'; // mark as bound
                }
            });
        });
    };

    // Bind immediately and also on future DOM mutations (e.g., HTMX, ajax loads)
    bindToggleButtons();

    // Optional: observe DOM for newly added toggle buttons
    const observer = new MutationObserver(bindToggleButtons);
    observer.observe(document.body, { childList: true, subtree: true });
});

// ==========================================
// DIRECT TOGGLE FUNCTION (FALLBACK)
// ==========================================

// Simple direct toggle function as fallback
function directToggleSidebar() {
    console.log('directToggleSidebar called');
    const sidebar = document.getElementById('sidebar');
    const mainContent = document.getElementById('main-content');
    const overlay = document.getElementById('sidebar-overlay');
    const isMobile = window.innerWidth <= 767;
    
    console.log('Elements found:', { sidebar, mainContent, overlay, isMobile });
    
    if (!sidebar) {
        console.error('Sidebar element not found!');
        return;
    }
    
    if (isMobile) {
        // Mobile: toggle overlay
        if (sidebar.classList.contains('active')) {
            sidebar.classList.remove('active');
            if (overlay) overlay.classList.remove('active');
            console.log('Mobile: Sidebar hidden');
        } else {
            sidebar.classList.add('active');
            if (overlay) overlay.classList.add('active');
            console.log('Mobile: Sidebar shown');
        }
    } else {
        // Desktop: toggle slide
        if (sidebar.classList.contains('collapsed')) {
            sidebar.classList.remove('collapsed');
            if (mainContent) mainContent.classList.remove('sidebar-collapsed');
            console.log('Desktop: Sidebar shown');
        } else {
            sidebar.classList.add('collapsed');
            if (mainContent) mainContent.classList.add('sidebar-collapsed');
            console.log('Desktop: Sidebar hidden');
        }
    }
}

// ------------------------------------------------------------
// Removed duplicate toggleSidebar - using navigation-fix.js implementation
// ------------------------------------------------------------

// Also ensure DOM is loaded before any operations
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        console.log('DOM ready for sidebar operations');
    });
} else {
    console.log('DOM already loaded');
}

// Global functions - REMOVED DUPLICATE

function focusWalletInput() {
    const input = document.querySelector('input[name="wallet_address"]') ||
                  document.querySelector('#walletAddress') ||
                  document.querySelector('[placeholder*="wallet"]');
    if (input) input.focus();
}

function refreshDashboard() {
    window.location.reload();
}

// ------------------------------------------------------------
// Fallback: ensure the active navigation link is highlighted even
// if the SidebarManager class or instance is unavailable (e.g.,
// pages that do not load components.js).
// ------------------------------------------------------------
function applyActiveNavLinkFallback() {
    try {
        const currentPath = window.location.pathname;
        document.querySelectorAll('.nav-link').forEach(link => {
            const linkPath = new URL(link.href, window.location.origin).pathname;
            if (linkPath === currentPath) {
                link.classList.add('active');
            } else {
                link.classList.remove('active');
            }
        });
    } catch (err) {
        console.error('[fallback] Failed to apply active nav link:', err);
    }
}

// Run the fallback on DOM ready (in addition to any SidebarManager logic)
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', applyActiveNavLinkFallback);
} else {
    applyActiveNavLinkFallback();
} 