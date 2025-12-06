// Global WebSocket (shared init if needed)
if (!window.ws) {
    const wsProtocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    window.ws = new WebSocket(`${wsProtocol}://${location.host}/ws`);
}
// ws.onmessage handled per page

// Authentication helpers for API calls
async function authenticatedFetch(url, options = {}) {
    // Ensure cookies are included in the request
    const defaultOptions = {
        credentials: 'include',
        headers: {
            'Content-Type': 'application/json',
            ...options.headers
        }
    };
    
    const mergedOptions = { ...defaultOptions, ...options };
    
    try {
        const response = await fetch(url, mergedOptions);
        
        // If unauthorized, show auth modal
        if (response.status === 401) {
            if (typeof showAuthModal === 'function') {
                showAuthModal();
            }
            throw new Error('Authentication required');
        }
        
        // If forbidden, show error
        if (response.status === 403) {
            if (typeof showToast === 'function') {
                showToast('Access denied. Admin privileges required.', 'error');
            }
            throw new Error('Access denied');
        }
        
        return response;
    } catch (error) {
        console.error('Authenticated fetch failed:', error);
        throw error;
    }
}

// Helper to check if user is authenticated
function isAuthenticated() {
    return document.cookie.includes('session_token=');
}

// Helper to get user info from global variable
function getCurrentUser() {
    return typeof currentUser !== 'undefined' ? currentUser : null;
}
