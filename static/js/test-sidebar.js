/**
 * Test script to verify sidebar functionality
 * Run testSidebar() in console to check all components
 */

window.testSidebar = function() {
    console.log('=== SIDEBAR TEST ===');
    
    // Check if elements exist
    const sidebar = document.getElementById('sidebar');
    const mainContent = document.getElementById('main-content');
    const overlay = document.getElementById('sidebar-overlay');
    const button = document.querySelector('.nav-toggle');
    
    console.log('1. Elements Check:');
    console.log('   - Sidebar:', !!sidebar);
    console.log('   - Main Content:', !!mainContent);
    console.log('   - Overlay:', !!overlay);
    console.log('   - Toggle Button:', !!button);
    
    // Check functions
    console.log('\n2. Functions Check:');
    console.log('   - window.toggleSidebar:', typeof window.toggleSidebar);
    console.log('   - window.sidebarManager:', !!window.sidebarManager);
    if (window.sidebarManager) {
        console.log('   - sidebarManager.toggleSidebar:', typeof window.sidebarManager.toggleSidebar);
    }
    
    // Check button attributes
    if (button) {
        console.log('\n3. Button Attributes:');
        console.log('   - onclick:', button.onclick);
        console.log('   - data attributes:', Object.keys(button.dataset));
        
        // Try to get event listeners
        const listeners = getEventListeners ? getEventListeners(button) : null;
        if (listeners) {
            console.log('   - Event listeners:', listeners);
        }
    }
    
    // Check sidebar state
    if (sidebar) {
        console.log('\n4. Sidebar State:');
        console.log('   - Classes:', sidebar.className);
        console.log('   - Is collapsed:', sidebar.classList.contains('collapsed'));
        console.log('   - Is active:', sidebar.classList.contains('active'));
        console.log('   - Display style:', window.getComputedStyle(sidebar).display);
        console.log('   - Transform:', window.getComputedStyle(sidebar).transform);
    }
    
    // Test toggle
    console.log('\n5. Testing Toggle:');
    if (typeof window.toggleSidebar === 'function') {
        console.log('   - Calling toggleSidebar()...');
        try {
            window.toggleSidebar();
            console.log('   - Toggle executed successfully');
        } catch (e) {
            console.error('   - Toggle error:', e);
        }
    } else {
        console.error('   - toggleSidebar function not found!');
    }
    
    console.log('\n=== END TEST ===');
};