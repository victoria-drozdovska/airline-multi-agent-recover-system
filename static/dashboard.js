// Dashboard JavaScript functionality
let ws = null;
let workflows = new Map();

// Initialize dashboard
document.addEventListener('DOMContentLoaded', function() {
    initWebSocket();
    loadSystemStatus();
    loadWorkflows();
    loadPerformanceMetrics();
    
    // Auto-refresh every 30 seconds
    setInterval(loadSystemStatus, 30000);
    setInterval(loadPerformanceMetrics, 30000);
});

// WebSocket connection
function initWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    ws = new WebSocket(wsUrl);
    
    ws.onopen = function() {
        addLogEntry('WebSocket connected', 'success');
    };
    
    ws.onmessage = function(event) {
        const message = JSON.parse(event.data);
        handleWebSocketMessage(message);
    };
    
    ws.onclose = function() {
        addLogEntry('WebSocket disconnected, attempting to reconnect...', 'warning');
        setTimeout(initWebSocket, 3000);
    };
    
    ws.onerror = function(error) {
        addLogEntry('WebSocket error: ' + error, 'error');
    };
}

// Handle WebSocket messages
function handleWebSocketMessage(message) {
    switch (message.type) {
        case 'workflow_started':
            addWorkflow(message.workflow_id, message.scenario, 'running');
            showNotification('Scenario Started', `${message.scenario} scenario processing started`, 'info');
            addLogEntry(`Workflow ${message.workflow_id} started: ${message.scenario}`, 'info');
            break;
            
        case 'workflow_completed':
            updateWorkflow(message.workflow_id, 'completed', message.result);
            showNotification('Scenario Completed', `Workflow completed successfully`, 'success');
            addLogEntry(`Workflow ${message.workflow_id} completed successfully`, 'success');
            break;
            
        case 'workflow_error':
            updateWorkflow(message.workflow_id, 'error', null, message.error);
            showNotification('Scenario Error', `Workflow failed: ${message.error}`, 'error');
            addLogEntry(`Workflow ${message.workflow_id} failed: ${message.error}`, 'error');
            break;
            
        case 'workflow_stopped':
            updateWorkflow(message.workflow_id, 'stopped');
            showNotification('Scenario Stopped', 'Workflow was stopped', 'warning');
            addLogEntry(`Workflow ${message.workflow_id} stopped`, 'warning');
            break;
    }
    
    updateWorkflowsDisplay();
    loadPerformanceMetrics();
}

// Show workflow results
function showWorkflowResults(workflowId) {
    const workflow = workflows.get(workflowId);
    if (!workflow || !workflow.result) {
        showNotification('Error', 'No results available for this workflow', 'error');
        return;
    }
    
    const result = workflow.result;
    let modalContent = `
        <div class="modal fade" id="resultsModal" tabindex="-1">
            <div class="modal-dialog modal-lg">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Workflow Results - ${workflow.scenario}</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <div class="row">
                            <div class="col-12">
                                <h6>Processing Summary</h6>
                                <p><strong>Status:</strong> ${result.status}</p>
                                <p><strong>Processing Time:</strong> ${Math.round(result.processing_time || 0)}s</p>
                            </div>
                        </div>`;
    
    if (result.recommendations) {
        modalContent += `
                        <div class="row mt-3">
                            <div class="col-12">
                                <h6>Recommendations</h6>
                                <p><strong>Implementation Ready:</strong> ${result.recommendations.implementation_ready ? 'Yes' : 'No'}</p>
                                <p><strong>Confidence Level:</strong> ${result.recommendations.confidence_level}</p>
                                ${result.recommendations.expected_benefits ? `
                                <p><strong>Expected Benefits:</strong></p>
                                <ul>
                                    <li>Cost Savings: $${result.recommendations.expected_benefits.cost_savings || 0}</li>
                                    <li>Time Reduction: ${result.recommendations.expected_benefits.time_reduction || 0} minutes</li>
                                    <li>Passenger Impact: ${result.recommendations.expected_benefits.passenger_impact || 'N/A'}</li>
                                </ul>
                                ` : ''}
                            </div>
                        </div>`;
    }
    
    modalContent += `
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                    </div>
                </div>
            </div>
        </div>`;
    
    // Remove existing modal
    const existingModal = document.getElementById('resultsModal');
    if (existingModal) existingModal.remove();
    
    // Add new modal
    document.body.insertAdjacentHTML('beforeend', modalContent);
    
    // Show modal
    const modal = new bootstrap.Modal(document.getElementById('resultsModal'));
    modal.show();
}

// Make function global
window.showWorkflowResults = showWorkflowResults;

// Load system status
async function loadSystemStatus() {
    try {
        const response = await fetch('/api/system/status');
        const status = await response.json();
        
        updateSystemStatusDisplay(status);
        
    } catch (error) {
        console.error('Failed to load system status:', error);
        updateSystemStatusDisplay({
            overall_status: 'error',
            active_workflows: 0,
            registered_agents: 0,
            healthy_agents: 0,
            database_status: 'disconnected'
        });
    }
}

// Update system status display
function updateSystemStatusDisplay(status) {
    const statusElement = document.getElementById('system-status');
    const statusText = document.getElementById('status-text');
    const statusIcon = statusElement.querySelector('i');
    
    if (status.overall_status === 'operational') {
        statusIcon.className = 'fas fa-circle text-success me-1';
        statusText.textContent = 'System Online';
    } else {
        statusIcon.className = 'fas fa-circle text-danger me-1';
        statusText.textContent = 'System Offline';
    }
    
    document.getElementById('active-workflows').textContent = status.active_workflows;
    document.getElementById('total-agents').textContent = status.registered_agents;
    document.getElementById('healthy-agents').textContent = status.healthy_agents;
}

// Load performance metrics
async function loadPerformanceMetrics() {
    try {
        const response = await fetch('/api/metrics/performance');
        const metrics = await response.json();
        
        document.getElementById('success-rate').textContent = `${Math.round(metrics.success_rate)}%`;
        document.getElementById('avg-time').textContent = `${Math.round(metrics.average_processing_time)}s`;
        
    } catch (error) {
        console.error('Failed to load performance metrics:', error);
    }
}

// Load workflows
async function loadWorkflows() {
    try {
        const response = await fetch('/api/workflows');
        const workflowList = await response.json();
        
        workflows.clear();
        workflowList.forEach(workflow => {
            workflows.set(workflow.id, workflow);
        });
        
        updateWorkflowsDisplay();
        
    } catch (error) {
        console.error('Failed to load workflows:', error);
    }
}

// Add workflow to tracking
function addWorkflow(id, scenario, status) {
    workflows.set(id, {
        id: id,
        scenario: scenario,
        status: status,
        start_time: new Date().toISOString()
    });
}

// Update workflow status
function updateWorkflow(id, status, result = null, error = null) {
    if (workflows.has(id)) {
        const workflow = workflows.get(id);
        workflow.status = status;
        if (result) workflow.result = result;
        if (error) workflow.error = error;
        workflows.set(id, workflow);
    }
}

// Update workflows display
function updateWorkflowsDisplay() {
    const workflowsList = document.getElementById('workflows-list');
    const activeWorkflows = Array.from(workflows.values()).filter(w => 
        w.status === 'running' || w.status === 'processing'
    );
    
    const recentWorkflows = Array.from(workflows.values()).filter(w => 
        w.status === 'completed' || w.status === 'error'
    ).slice(-3); // Show last 3 completed workflows
    
    let allWorkflows = [...activeWorkflows, ...recentWorkflows];
    
    if (allWorkflows.length === 0) {
        workflowsList.innerHTML = '<p class="text-muted text-center">No workflows</p>';
        return;
    }
    
    const workflowsHtml = allWorkflows.map(workflow => {
        const startTime = new Date(workflow.start_time);
        const elapsed = (Date.now() - startTime.getTime()) / 1000;
        const estimatedTotal = 35; // 35 seconds average
        const remaining = Math.max(0, estimatedTotal - elapsed);
        
        if (workflow.status === 'running' || workflow.status === 'processing') {
            return `
            <div class="workflow-item border-bottom pb-2 mb-2">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <strong>${workflow.scenario}</strong>
                        <br>
                        <small class="text-muted">ID: ${workflow.id.substring(0, 8)}...</small>
                        <br>
                        <small class="text-info">
                            ${remaining > 0 ? `~${Math.round(remaining)}s remaining` : 'Completing...'}
                        </small>
                    </div>
                    <div class="text-end">
                        <span class="badge bg-primary">
                            <i class="fas fa-spinner fa-spin me-1"></i>
                            ${workflow.status}
                        </span>
                        <br>
                        <small class="text-muted">
                            Started: ${startTime.toLocaleTimeString()}
                        </small>
                    </div>
                </div>
                <div class="progress mt-2" style="height: 4px;">
                    <div class="progress-bar" role="progressbar" 
                         style="width: ${Math.min(100, (elapsed / estimatedTotal) * 100)}%">
                    </div>
                </div>
            </div>`;
        } else {
            // Completed or error workflows
            const badgeClass = workflow.status === 'completed' ? 'bg-success' : 'bg-danger';
            const icon = workflow.status === 'completed' ? 'fa-check' : 'fa-times';
            const processingTime = workflow.processing_time ? `${Math.round(workflow.processing_time)}s` : 'N/A';
            
            return `
            <div class="workflow-item border-bottom pb-2 mb-2">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <strong>${workflow.scenario}</strong>
                        <br>
                        <small class="text-muted">ID: ${workflow.id.substring(0, 8)}...</small>
                        <br>
                        <small class="text-muted">Processing time: ${processingTime}</small>
                    </div>
                    <div class="text-end">
                        <span class="badge ${badgeClass}">
                            <i class="fas ${icon} me-1"></i>
                            ${workflow.status}
                        </span>
                        <br>
                        <small class="text-muted">
                            ${workflow.end_time ? new Date(workflow.end_time).toLocaleTimeString() : startTime.toLocaleTimeString()}
                        </small>
                    </div>
                </div>
                ${workflow.result && workflow.status === 'completed' ? `
                <div class="mt-2">
                    <button class="btn btn-sm btn-outline-info" onclick="showWorkflowResults('${workflow.id}')">
                        <i class="fas fa-eye me-1"></i>View Results
                    </button>
                </div>
                ` : ''}
            </div>`;
        }
    }).join('');
    
    workflowsList.innerHTML = workflowsHtml;
}

// Run scenario - Global function
window.runScenario = async function(type) {
    const scenarios = {
        'weather': {
            type: 'weather',
            severity: 'high',
            description: 'Severe thunderstorms causing widespread delays',
            affected_resources: ['flights', 'gates']
        },
        'crew': {
            type: 'crew',
            severity: 'medium',
            description: 'Multiple crew members called in sick',
            affected_resources: ['crew', 'flights']
        },
        'aircraft': {
            type: 'aircraft',
            severity: 'medium',
            description: 'Unscheduled maintenance required on aircraft',
            affected_resources: ['aircraft', 'flights']
        }
    };
    
    const scenario = scenarios[type];
    if (!scenario) {
        showNotification('Error', 'Unknown scenario type', 'error');
        return;
    }
    
    try {
        showLoadingModal();
        
        const response = await fetch('/api/scenarios/run', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(scenario)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            showNotification('Success', 'Scenario started successfully! Processing will take 30-45 seconds.', 'success');
            addLogEntry(`Started ${type} scenario: ${result.workflow_id} - Processing time: ~30-45 seconds`, 'info');
        } else {
            throw new Error(result.detail || 'Failed to start scenario');
        }
        
    } catch (error) {
        console.error('Failed to run scenario:', error);
        showNotification('Error', `Failed to start scenario: ${error.message}`, 'error');
        addLogEntry(`Failed to start ${type} scenario: ${error.message}`, 'error');
    } finally {
        hideLoadingModal();
    }
};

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
}

function hideLoadingModal() {
    const modal = bootstrap.Modal.getInstance(document.getElementById('loadingModal'));
    if (modal) modal.hide();
}

// Add entry to system log
function addLogEntry(message, level = 'info') {
    const log = document.getElementById('system-log');
    const timestamp = new Date().toLocaleString();
    
    const levelColors = {
        'info': 'text-info',
        'success': 'text-success',
        'warning': 'text-warning',
        'error': 'text-danger'
    };
    
    const levelLabels = {
        'info': 'INFO',
        'success': 'SUCCESS',
        'warning': 'WARNING',
        'error': 'ERROR'
    };
    
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    entry.innerHTML = `
        <span class="${levelColors[level]}">[${levelLabels[level]}]</span> 
        <span class="text-muted">${timestamp}</span> - 
        ${message}
    `;
    
    log.appendChild(entry);
    log.scrollTop = log.scrollHeight;
    
    // Limit log entries to prevent memory issues
    while (log.children.length > 100) {
        log.removeChild(log.firstChild);
    }
}

// Clear system log
function clearLog() {
    document.getElementById('system-log').innerHTML = '';
}

// Refresh functions
function refreshWorkflows() {
    loadWorkflows();
    showNotification('Refreshed', 'Workflows refreshed', 'info');
}

function refreshResults() {
    loadWorkflows();
    showNotification('Refreshed', 'Results refreshed', 'info');
}

// Ensure global functions are available
window.showNotification = window.showNotification || function(title, message, type) {
    console.log(`${title}: ${message} (${type})`);
};

window.addLogEntry = window.addLogEntry || addLogEntry;
window.showLoadingModal = window.showLoadingModal || showLoadingModal;
window.hideLoadingModal = window.hideLoadingModal || hideLoadingModal;
