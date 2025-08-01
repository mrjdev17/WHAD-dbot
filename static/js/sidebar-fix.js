/**
 * Sidebar Fix - Ensures sidebar toggle works on all pages
 * Specifically fixes issues on multi_wallet, history, and dbot_settings pages
 */

(function() {
    'use strict';
    
    console.log('[Sidebar Fix] Loading...');
    
    // Provide missing copyToClipboard function that history page expects
    if (typeof window.copyToClipboard === 'undefined') {
        window.copyToClipboard = function(text, button = null) {
            console.log('[Sidebar Fix] Providing copyToClipboard function');
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text).then(function() {
                    console.log('Copied to clipboard:', text);
                    if (window.notifications && window.notifications.success) {
                        window.notifications.success('Copied to clipboard!');
                    }
                }).catch(function(err) {
                    console.error('Failed to copy:', err);
                    fallbackCopy(text);
                });
            } else {
                fallbackCopy(text);
            }
        };
        
        function fallbackCopy(text) {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                if (window.notifications && window.notifications.success) {
                    window.notifications.success('Copied to clipboard!');
                }
            } catch (err) {
                console.error('Fallback copy failed:', err);
            }
            document.body.removeChild(textarea);
        }
    }
    
    // Ensure toggleSidebar is available globally
    function ensureToggleSidebar() {
        if (typeof window.toggleSidebar === 'undefined') {
            console.log('[Sidebar Fix] Creating toggleSidebar function');
            
            window.toggleSidebar = function() {
                console.log('[Sidebar Fix] toggleSidebar called');
                
                const sidebar = document.getElementById('sidebar');
                const mainContent = document.getElementById('main-content');
                const overlay = document.getElementById('sidebar-overlay');
                const isMobile = window.innerWidth <= 767;
                
                if (!sidebar) {
                    console.error('[Sidebar Fix] Sidebar element not found!');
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
        }
    }
    
    // Fix toggle buttons on problematic pages
    function fixToggleButtons() {
        const currentPath = window.location.pathname;
        const problematicPages = ['/multi_wallet', '/history', '/dbot_settings', '/admin/dbot', '/dbot/settings'];
        
        // Check if we're on a problematic page
        const isProblematicPage = problematicPages.some(page => currentPath.includes(page));
        
        if (isProblematicPage) {
            console.log('[Sidebar Fix] Fixing toggle buttons on problematic page:', currentPath);
            
            // Find all toggle buttons
            const toggleButtons = document.querySelectorAll('.nav-toggle, .minimal-nav button, [onclick*="toggleSidebar"]');
            
            toggleButtons.forEach(button => {
                // Remove onclick attribute to prevent conflicts
                if (button.hasAttribute('onclick')) {
                    button.removeAttribute('onclick');
                }
                
                // Remove all existing event listeners by cloning
                const newButton = button.cloneNode(true);
                button.parentNode.replaceChild(newButton, button);
                
                // Add our reliable event listener
                newButton.addEventListener('click', function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('[Sidebar Fix] Toggle button clicked');
                    window.toggleSidebar();
                });
                
                console.log('[Sidebar Fix] Fixed toggle button:', newButton.className);
            });
        }
    }
    
    // Initialize fixes
    function init() {
        console.log('[Sidebar Fix] Initializing...');
        ensureToggleSidebar();
        fixToggleButtons();
        
        // Also ensure overlay click works
        const overlay = document.getElementById('sidebar-overlay');
        if (overlay && !overlay.dataset.sidebarFixBound) {
            overlay.addEventListener('click', function() {
                if (window.innerWidth <= 767) {
                    window.toggleSidebar();
                }
            });
            overlay.dataset.sidebarFixBound = 'true';
        }
    }
    
    // Run initialization at multiple points to ensure it works
    init();
    
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    }
    
    // Also run after a delay for dynamic content
    setTimeout(init, 100);
    setTimeout(init, 500);
    
    // Expose init function for debugging
    window.sidebarFixInit = init;
    
})();