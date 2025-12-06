// Scenarios page JavaScript functionality
let ws = null;
let activeWorkflows = new Map();

// Initialize scenarios page
document.addEventListener('DOMContentLoaded', function() {
    initWebSocket();
    loadActiveScenarios();
    setupCustomScenarioForm();
    
    // Auto-refresh every 10 seconds
    setInterval(loadActiveScenarios, 10000);
});

// WebSocket connection
function initWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    ws = new WebSocket(wsUrl);
    
    ws.onopen = function() {
        console.log('WebSocket connected to scenarios page');
    };
    
    ws.onmessage = function(event) {
        const message = JSON.parse(event.data);
        handleWebSocketMessage(message);
    };
    
    ws.onclose = function() {
        console.log('WebSocket disconnected, attempting to reconnect...');
        setTimeout(initWebSocket, 3000);
    };
    
    ws.onerror = function(error) {
        console.error('WebSocket error:', error);
    };
}

// Handle WebSocket messages
function handleWebSocketMessage(message) {
    switch (message.type) {
        case 'workflow_started':
            activeWorkflows.set(message.workflow_id, {
                id: message.workflow_id,
                scenario: message.scenario,
                status: 'running',
                start_time: new Date().toISOString()
            });
            loadActiveScenarios();
            break;
            
        case 'workflow_completed':
            if (activeWorkflows.has(message.workflow_id)) {
                activeWorkflows.delete(message.workflow_id);
                hideLoadingModal();
                showNotification('Scenario Completed', 
                    `${message.result.status === 'completed' ? 'Successfully completed' : 'Completed with issues'}`, 
                    message.result.status === 'completed' ? 'success' : 'warning');
                loadActiveScenarios();
            }
            break;
            
        case 'workflow_error':
            if (activeWorkflows.has(message.workflow_id)) {
                activeWorkflows.delete(message.workflow_id);
                hideLoadingModal();
                showNotification('Scenario Failed', `Workflow failed: ${message.error}`, 'error');
                loadActiveScenarios();
            }
            break;
            
        case 'workflow_stopped':
            if (activeWorkflows.has(message.workflow_id)) {
                activeWorkflows.delete(message.workflow_id);
                hideLoadingModal();
                showNotification('Scenario Stopped', 'Workflow was stopped', 'warning');
                loadActiveScenarios();
            }
            break;
    }
}

// Setup custom scenario form
function setupCustomScenarioForm() {
    const form = document.getElementById('customScenarioForm');
    form.addEventListener('submit', handleCustomScenarioSubmit);
}

// Handle custom scenario form submission
async function handleCustomScenarioSubmit(event) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const disruptionType = document.getElementById('disruptionType').value;
    const severityLevel = document.getElementById('severityLevel').value;
    const description = document.getElementById('description').value;
    
    // Get affected resources
    const affectedResources = [];
    ['flights', 'crew', 'aircraft', 'gates'].forEach(resource => {
        const checkbox = document.getElementById(`affected${resource.charAt(0).toUpperCase() + resource.slice(1)}`);
        if (checkbox && checkbox.checked) {
            affectedResources.push(resource);
        }
    });
    
    if (affectedResources.length === 0) {
        showNotification('Error', 'Please select at least one affected resource', 'error');
        return;
    }
    
    const scenarioData = {
        type: disruptionType,
        severity: severityLevel,
        description: description,
        affected_resources: affectedResources
    };
    
    try {
        await runScenario(scenarioData);
        
        // Reset form
        event.target.reset();
        
    } catch (error) {
        console.error('Failed to run custom scenario:', error);
    }
}

// Run predefined scenario
async function runPredefinedScenario(type) {
    const scenarios = {
        'weather': {
            type: 'weather',
            severity: 'high',
            description: 'Severe thunderstorms causing widespread delays and gate closures',
            affected_resources: ['flights', 'gates']
        },
        'crew': {
            type: 'crew',
            severity: 'medium',
            description: 'Multiple crew members called in sick, affecting flight operations',
            affected_resources: ['crew', 'flights']
        },
        'aircraft': {
            type: 'aircraft',
            severity: 'medium',
            description: 'Unscheduled maintenance required on multiple aircraft',
            affected_resources: ['aircraft', 'flights']
        }
    };
    
    const scenario = scenarios[type];
    if (!scenario) {
        showNotification('Error', 'Unknown scenario type', 'error');
        return;
    }
    
    await runScenario(scenario);
}

// Run scenario
async function runScenario(scenarioData) {
    try {
        showLoadingModal();
        
        const response = await authenticatedFetch('/api/scenarios/run', {
            method: 'POST',
            body: JSON.stringify(scenarioData)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            // Don't hide modal yet - wait for WebSocket completion message
            showNotification('Success', 'Scenario launched successfully', 'success');
            loadActiveScenarios(); // Refresh the active scenarios list
            
            // Store workflow ID for tracking
            if (result.workflow_id) {
                activeWorkflows.set(result.workflow_id, {
                    id: result.workflow_id,
                    scenario: scenarioData.type,
                    status: 'running',
                    start_time: new Date().toISOString()
                });
            }
        } else {
            hideLoadingModal();
            throw new Error(result.detail || 'Failed to launch scenario');
        }
        
    } catch (error) {
        console.error('Failed to run scenario:', error);
        hideLoadingModal();
        showNotification('Error', `Failed to launch scenario: ${error.message}`, 'error');
    }
}

// Load active scenarios
async function loadActiveScenarios() {
    try {
        const response = await fetch('/api/workflows');
        const workflows = await response.json();
        
        displayActiveScenarios(workflows);
        
    } catch (error) {
        console.error('Failed to load active scenarios:', error);
        document.getElementById('activeScenarios').innerHTML = 
            '<p class="text-danger text-center">Failed to load active scenarios</p>';
    }
}

// Display active scenarios
function displayActiveScenarios(workflows) {
    const container = document.getElementById('activeScenarios');
    
    const activeWorkflows = workflows.filter(w => 
        w.status === 'running' || w.status === 'processing'
    );
    
    if (activeWorkflows.length === 0) {
        container.innerHTML = '<p class="text-muted text-center">No active scenarios</p>';
        return;
    }
    
    const scenariosHtml = activeWorkflows.map(workflow => {
        const startTime = new Date(workflow.start_time);
        const elapsed = Math.floor((new Date() - startTime) / 1000);
        
        return `
            <div class="scenario-item border rounded p-3 mb-3">
                <div class="row align-items-center">
                    <div class="col-md-6">
                        <h6 class="mb-1">
                            <i class="fas fa-${getScenarioIcon(workflow.scenario)} me-2"></i>
                            ${getScenarioTitle(workflow.scenario)}
                        </h6>
                        <small class="text-muted">ID: ${workflow.id.substring(0, 8)}...</small>
                    </div>
                    <div class="col-md-3 text-center">
                        <span class="badge bg-primary">
                            <i class="fas fa-spinner fa-spin me-1"></i>
                            ${workflow.status}
                        </span>
                        <br>
                        <small class="text-muted">Running for ${formatElapsedTime(elapsed)}</small>
                    </div>
                    <div class="col-md-3 text-end">
                        <button class="btn btn-sm btn-outline-danger" 
                                onclick="stopScenario('${workflow.id}')">
                            <i class="fas fa-stop me-1"></i>
                            Stop
                        </button>
                    </div>
                </div>
                <div class="row mt-2">
                    <div class="col-12">
                        <div class="progress" style="height: 6px;">
                            <div class="progress-bar progress-bar-striped progress-bar-animated" 
                                 style="width: ${getProgressWidth(elapsed)}%"></div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }).join('');
    
    container.innerHTML = scenariosHtml;
}

// Get scenario icon
function getScenarioIcon(scenario) {
    const icons = {
        'weather': 'cloud-rain',
        'crew': 'users-slash',
        'aircraft': 'plane-slash',
        'gate': 'door-closed',
        'security': 'shield-alt',
        'fuel': 'gas-pump',
        'air_traffic': 'tower-control'
    };
    return icons[scenario] || 'exclamation-triangle';
}

// Get scenario title
function getScenarioTitle(scenario) {
    const titles = {
        'weather': 'Weather Disruption',
        'crew': 'Crew Shortage',
        'aircraft': 'Aircraft Maintenance',
        'gate': 'Gate Issue',
        'security': 'Security Incident',
        'fuel': 'Fuel Supply Issue',
        'air_traffic': 'Air Traffic Control Delay'
    };
    return titles[scenario] || 'Unknown Scenario';
}

// Format elapsed time
function formatElapsedTime(seconds) {
    if (seconds < 60) {
        return `${seconds}s`;
    } else if (seconds < 3600) {
        return `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
    } else {
        return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
    }
}

// Get progress bar width based on elapsed time
function getProgressWidth(elapsed) {
    // Estimated completion time is ~30 seconds, so calculate progress
    const estimatedDuration = 30; // seconds
    const progress = Math.min((elapsed / estimatedDuration) * 100, 100);
    return progress;
}

// Stop scenario
async function stopScenario(workflowId) {
    try {
        const response = await fetch(`/api/workflows/${workflowId}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            showNotification('Success', 'Scenario stopped successfully', 'success');
            loadActiveScenarios(); // Refresh the list
        } else {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to stop scenario');
        }
        
    } catch (error) {
        console.error('Failed to stop scenario:', error);
        showNotification('Error', `Failed to stop scenario: ${error.message}`, 'error');
    }
}

// Refresh scenarios
function refreshScenarios() {
    loadActiveScenarios();
    showNotification('Refreshed', 'Active scenarios refreshed', 'info');
}

// Show notification toast
function showNotification(title, message, type = 'info') {
    const toast = document.getElementById('notificationToast');
    const toastTitle = document.getElementById('toast-title');
    const toastMessage = document.getElementById('toast-message');
    const toastIcon = document.getElementById('toast-icon');
    
    const icons = {
        'success': 'fas fa-check-circle text-success',
        'error': 'fas fa-exclamation-circle text-danger',
        'warning': 'fas fa-exclamation-triangle text-warning',
        'info': 'fas fa-info-circle text-info'
    };
    
    toastTitle.textContent = title;
    toastMessage.textContent = message;
    toastIcon.className = icons[type] || icons['info'];
    
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
}

// Show/hide loading modal
function showLoadingModal() {
    const modal = new bootstrap.Modal(document.getElementById('loadingModal'));
    modal.show();
    
    // Start progress animation
    updateLoadingProgress();
}

function hideLoadingModal() {
    const modal = bootstrap.Modal.getInstance(document.getElementById('loadingModal'));
    if (modal) modal.hide();
}

// Update loading progress
function updateLoadingProgress() {
    const modalBody = document.querySelector('#loadingModal .modal-body');
    if (!modalBody) return;
    
    const startTime = Date.now();
    const estimatedTime = 35000; // 35 seconds
    
    function updateProgress() {
        const elapsed = Date.now() - startTime;
        const progress = Math.min(95, (elapsed / estimatedTime) * 100); // Cap at 95% until completion
        const remaining = Math.max(0, Math.ceil((estimatedTime - elapsed) / 1000));
        
        modalBody.innerHTML = `
            <div class="spinner-border text-primary mb-3" role="status">
                <span class="visually-hidden">Loading...</span>
            </div>
            <p class="mb-2">Processing scenario...</p>
            <div class="progress mb-2" style="height: 8px;">
                <div class="progress-bar progress-bar-striped progress-bar-animated" 
                     style="width: ${progress}%"></div>
            </div>
            <small class="text-muted">
                ${remaining > 0 ? `Estimated ${remaining}s remaining` : 'Completing...'}
            </small>
        `;
        
        // Continue updating if modal is still visible and not completed
        const modal = bootstrap.Modal.getInstance(document.getElementById('loadingModal'));
        if (modal && elapsed < estimatedTime + 10000) { // Give 10s buffer
            setTimeout(updateProgress, 1000);
        }
    }
    
    updateProgress();
}
