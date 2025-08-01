/**
 * Navigation Fix - Ensures sidebar toggle works reliably across all pages
 * This file provides a robust implementation of the toggleSidebar function
 * that handles various edge cases and timing issues.
 */

(function() {
    'use strict';
    
    // Early binding of toggleSidebar to window to ensure it's available immediately
    window.toggleSidebar = function() {
        console.log('[Navigation Fix] toggleSidebar called');
        
        // Try to use the SidebarManager if available
        if (window.sidebarManager && typeof window.sidebarManager.toggleSidebar === 'function') {
            console.log('[Navigation Fix] Using SidebarManager');
            window.sidebarManager.toggleSidebar();
            return;
        }
        
        // Fallback implementation
        console.log('[Navigation Fix] Using fallback implementation');
        const sidebar = document.getElementById('sidebar');
        const mainContent = document.getElementById('main-content');
        const overlay = document.getElementById('sidebar-overlay');
        const isMobile = window.innerWidth <= 767;
        
        console.log('[Navigation Fix] Elements found:', {
            sidebar: !!sidebar,
            mainContent: !!mainContent,
            overlay: !!overlay,
            isMobile: isMobile
        });
        
        if (!sidebar) {
            console.error('[Navigation Fix] Sidebar element not found!');
            return;
        }
        
        if (isMobile) {
            // Mobile: toggle with overlay
            if (sidebar.classList.contains('active')) {
                sidebar.classList.remove('active');
                if (overlay) overlay.classList.remove('active');
                document.body.style.overflow = '';
            } else {
                sidebar.classList.add('active');
                if (overlay) overlay.classList.add('active');
                document.body.style.overflow = 'hidden';
            }
        } else {
            // Desktop: toggle collapsed state
            if (sidebar.classList.contains('collapsed')) {
                sidebar.classList.remove('collapsed');
                if (mainContent) mainContent.classList.remove('sidebar-collapsed');
                localStorage.setItem('sidebarCollapsed', 'false');
            } else {
                sidebar.classList.add('collapsed');
                if (mainContent) mainContent.classList.add('sidebar-collapsed');
                localStorage.setItem('sidebarCollapsed', 'true');
            }
        }
    };
    
    // Ensure toggle buttons work even if added dynamically
    function bindToggleButtons() {
        // Find buttons that don't have onclick attribute - these need binding
        const toggleButtons = document.querySelectorAll(
            '.nav-toggle:not([onclick]), .minimal-nav button:not([onclick]), .sidebar-toggle-btn:not([onclick])'
        );
        
        console.log('[Navigation Fix] Found buttons without onclick:', toggleButtons.length);
        
        toggleButtons.forEach(button => {
            // Add our event listener if not already added
            if (!button.dataset.navigationFixBound) {
                button.addEventListener('click', function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('[Navigation Fix] Toggle button clicked (event listener)');
                    window.toggleSidebar();
                });
                button.dataset.navigationFixBound = 'true';
                console.log('[Navigation Fix] Bound toggle button:', button.className);
            }
        });
    }
    
    // Initialize when DOM is ready
    function init() {
        console.log('[Navigation Fix] Initializing...');
        
        // Bind existing buttons
        bindToggleButtons();
        
        // Set up observer for dynamically added buttons
        const observer = new MutationObserver(function(mutations) {
            mutations.forEach(function(mutation) {
                if (mutation.addedNodes.length) {
                    bindToggleButtons();
                }
            });
        });
        
        observer.observe(document.body, {
            childList: true,
            subtree: true
        });
        
        // Handle overlay clicks
        const overlay = document.getElementById('sidebar-overlay');
        if (overlay && !overlay.dataset.navigationFixBound) {
            overlay.addEventListener('click', function() {
                if (window.innerWidth <= 767) {
                    window.toggleSidebar();
                }
            });
            overlay.dataset.navigationFixBound = 'true';
        }
        
        // Handle escape key on mobile
        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape' && window.innerWidth <= 767) {
                const sidebar = document.getElementById('sidebar');
                if (sidebar && sidebar.classList.contains('active')) {
                    window.toggleSidebar();
                }
            }
        });
        
        // Restore sidebar state on desktop
        if (window.innerWidth > 767) {
            const wasCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
            const sidebar = document.getElementById('sidebar');
            const mainContent = document.getElementById('main-content');
            
            if (wasCollapsed && sidebar && !sidebar.classList.contains('collapsed')) {
                sidebar.classList.add('collapsed');
                if (mainContent) mainContent.classList.add('sidebar-collapsed');
            }
        }
        
        console.log('[Navigation Fix] Initialization complete');
    }
    
    // Multiple initialization strategies to ensure it works
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
    
    // Also try after a short delay to catch any late-loading elements
    setTimeout(init, 100);
    
    // Extra initialization for problematic pages
    const problematicPages = ['/multi_wallet', '/history', '/admin/dbot-settings', '/dbot-settings', '/dbot/settings'];
    if (problematicPages.some(page => window.location.pathname.includes(page))) {
        // Extra attempts for these pages
        setTimeout(init, 250);
        setTimeout(init, 500);
        console.log('[Navigation Fix] Extra initialization for problematic page:', window.location.pathname);
    }
    
    // Expose initialization function globally for debugging
    window.navigationFixInit = init;
    
})();