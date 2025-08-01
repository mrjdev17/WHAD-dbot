/**
 * DBot-specific Sidebar Fix
 * This script ensures the sidebar toggle works on DBot settings pages
 */

(function() {
    'use strict';
    
    console.log('[DBot Sidebar Fix] Loading...');
    
    // Ensure toggleSidebar exists
    function ensureToggleSidebar() {
        if (typeof window.toggleSidebar !== 'function') {
            console.log('[DBot Sidebar Fix] Creating toggleSidebar function');
            
            window.toggleSidebar = function() {
                console.log('[DBot Sidebar Fix] toggleSidebar called');
                
                // Try to use SidebarManager first
                if (window.sidebarManager && typeof window.sidebarManager.toggleSidebar === 'function') {
                    console.log('[DBot Sidebar Fix] Using SidebarManager');
                    window.sidebarManager.toggleSidebar();
                    return;
                }
                
                // Direct implementation
                const sidebar = document.getElementById('sidebar');
                const mainContent = document.getElementById('main-content');
                const overlay = document.getElementById('sidebar-overlay');
                const isMobile = window.innerWidth <= 767;
                
                console.log('[DBot Sidebar Fix] Elements:', {
                    sidebar: !!sidebar,
                    mainContent: !!mainContent,
                    overlay: !!overlay,
                    isMobile: isMobile
                });
                
                if (!sidebar) {
                    console.error('[DBot Sidebar Fix] Sidebar not found!');
                    return;
                }
                
                if (isMobile) {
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
        }
    }
    
    // Fix all toggle buttons
    function fixToggleButtons() {
        console.log('[DBot Sidebar Fix] Fixing toggle buttons...');
        
        const buttons = document.querySelectorAll('.nav-toggle, .minimal-nav button, [onclick*="toggleSidebar"]');
        console.log('[DBot Sidebar Fix] Found buttons:', buttons.length);
        
        buttons.forEach((button, index) => {
            // Clone button to remove all event listeners
            const newButton = button.cloneNode(true);
            button.parentNode.replaceChild(newButton, button);
            
            // Remove onclick attribute
            newButton.removeAttribute('onclick');
            
            // Add clean event listener
            newButton.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                e.stopImmediatePropagation();
                console.log('[DBot Sidebar Fix] Button clicked');
                window.toggleSidebar();
            });
            
            console.log('[DBot Sidebar Fix] Fixed button', index);
        });
    }
    
    // Initialize
    function init() {
        console.log('[DBot Sidebar Fix] Initializing...');
        ensureToggleSidebar();
        fixToggleButtons();
    }
    
    // Run immediately
    init();
    
    // Run on DOM ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        setTimeout(init, 0);
    }
    
    // Multiple attempts to ensure it works
    setTimeout(init, 100);
    setTimeout(init, 250);
    setTimeout(init, 500);
    setTimeout(init, 1000);
    
    // Debug helper
    window.dbotSidebarFixInit = init;
    window.testSidebarToggle = function() {
        console.log('[DBot Sidebar Fix] Testing sidebar toggle...');
        const sidebar = document.getElementById('sidebar');
        const button = document.querySelector('.nav-toggle');
        console.log('Sidebar exists:', !!sidebar);
        console.log('Button exists:', !!button);
        console.log('toggleSidebar exists:', typeof window.toggleSidebar === 'function');
        if (button) {
            console.log('Button onclick:', button.onclick);
            console.log('Button event listeners:', button.dataset);
        }
    };
    
})();