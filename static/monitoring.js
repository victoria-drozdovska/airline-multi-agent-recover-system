// Monitoring page JavaScript functionality
let processingTimeChart, successRateChart;

// Initialize monitoring page
document.addEventListener('DOMContentLoaded', function() {
    initCharts();
    loadSystemMetrics();
    loadRecentActivity();
    
    // Auto-refresh every 5 seconds
    setInterval(loadSystemMetrics, 5000);
    setInterval(loadRecentActivity, 10000);
});

// Initialize charts
function initCharts() {
    // Processing Time Chart
    const processingCtx = document.getElementById('processingTimeChart').getContext('2d');
    processingTimeChart = new Chart(processingCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Processing Time (seconds)',
                data: [],
                borderColor: 'rgb(75, 192, 192)',
                backgroundColor: 'rgba(75, 192, 192, 0.1)',
                tension: 0.1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Seconds'
                    }
                }
            }
        }
    });

    // Success Rate Chart
    const successCtx = document.getElementById('successRateChart').getContext('2d');
    successRateChart = new Chart(successCtx, {
        type: 'doughnut',
        data: {
            labels: ['Completed', 'Failed', 'Running'],
            datasets: [{
                data: [0, 0, 0],
                backgroundColor: [
                    'rgba(75, 192, 192, 0.8)',
                    'rgba(255, 99, 132, 0.8)',
                    'rgba(255, 206, 86, 0.8)'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            }
        }
    });
}

// Load system metrics
async function loadSystemMetrics() {
    try {
        const [statusResponse, metricsResponse, agentResponse] = await Promise.all([
            fetch('/api/system/status'),
            fetch('/api/metrics/performance'),
            fetch('/api/agents/status')
        ]);
        
        const status = await statusResponse.json();
        const metrics = await metricsResponse.json();
        const agents = await agentResponse.json();
        
        updateSystemMetrics(status, metrics);
        updateAgentStatus(agents);
        updateCharts(metrics);
        
    } catch (error) {
        console.error('Failed to load system metrics:', error);
        updateErrorState();
    }
}

// Update system metrics display
function updateSystemMetrics(status, metrics) {
    // System Health
    const healthPercentage = status.overall_status === 'operational' ? 100 : 0;
    document.getElementById('system-health').textContent = `${healthPercentage}%`;
    document.getElementById('system-health').className = 
        healthPercentage === 100 ? 'text-success' : 'text-danger';
    
    // Database Status
    const dbStatusElement = document.getElementById('db-status');
    dbStatusElement.textContent = status.database_status === 'healthy' ? 'Online' : 'Offline';
    dbStatusElement.className = status.database_status === 'healthy' ? 'text-success' : 'text-danger';
    
    // Active Agents
    document.getElementById('active-agents').textContent = `${status.healthy_agents}/${status.registered_agents}`;
    
    // Average Response Time
    const avgResponse = metrics.average_response_time || 0;
    document.getElementById('avg-response').textContent = `${avgResponse}ms`;
    
    // System Information Panel Updates
    if (document.getElementById('system-uptime')) {
        document.getElementById('system-uptime').textContent = status.uptime || 'Unknown';
    }
    
    if (document.getElementById('total-workflows')) {
        document.getElementById('total-workflows').textContent = metrics.total_workflows || 0;
    }
    
    if (document.getElementById('overall-success-rate')) {
        const successRate = metrics.success_rate || 0;
        const element = document.getElementById('overall-success-rate');
        element.textContent = `${successRate}%`;
        element.className = successRate >= 90 ? 'fw-bold text-success' : 
                           successRate >= 70 ? 'fw-bold text-warning' : 'fw-bold text-danger';
    }
}

// Update agent status display
function updateAgentStatus(agentData) {
    const container = document.getElementById('agent-status-container');
    
    if (!agentData.agents || agentData.agents.length === 0) {
        container.innerHTML = '<div class="col-12"><p class="text-muted text-center">No agent information available</p></div>';
        return;
    }
    
    const agentsHtml = agentData.agents.map(agent => {
        const statusColor = getStatusColor(agent.status);
        const statusIcon = getStatusIcon(agent.status);
        const successRate = agent.total_requests > 0 ? 
            ((agent.successful_requests / agent.total_requests) * 100).toFixed(1) : '0';
        
        return `
            <div class="col-md-4 mb-3">
                <div class="card h-100">
                    <div class="card-body">
                        <div class="d-flex justify-content-between align-items-center mb-2">
                            <h6 class="card-title mb-0">${agent.display_name}</h6>
                            <span class="badge bg-${statusColor}">
                                <i class="fas fa-${statusIcon} me-1"></i>
                                ${agent.status.replace('_', ' ')}
                            </span>
                        </div>
                        <div class="row text-center">
                            <div class="col-6">
                                <small class="text-muted">Response Time</small>
                                <div class="fw-bold">${(agent.response_time * 1000).toFixed(1)}ms</div>
                            </div>
                            <div class="col-6">
                                <small class="text-muted">Success Rate</small>
                                <div class="fw-bold">${successRate}%</div>
                            </div>
                        </div>
                        <div class="row text-center mt-2">
                            <div class="col-6">
                                <small class="text-muted">Total Requests</small>
                                <div class="fw-bold">${agent.total_requests}</div>
                            </div>
                            <div class="col-6">
                                <small class="text-muted">Last Seen</small>
                                <div class="fw-bold text-${getLastSeenColor(agent.last_seen)}">${agent.last_seen}</div>
                            </div>
                        </div>
                        ${agent.error_count > 0 ? `
                            <div class="mt-2 text-center">
                                <small class="text-danger">
                                    <i class="fas fa-exclamation-triangle me-1"></i>
                                    ${agent.error_count} errors
                                </small>
                            </div>
                        ` : ''}
                    </div>
                </div>
            </div>
        `;
    }).join('');
    
    container.innerHTML = agentsHtml;
}

// Update charts with new data
function updateCharts(metrics) {
    // Only update if we have real data
    if (metrics.processing_times && metrics.processing_times.length > 0) {
        // Use real processing time data from completed workflows
        processingTimeChart.data.labels = metrics.timestamps || [];
        processingTimeChart.data.datasets[0].data = metrics.processing_times || [];
        processingTimeChart.update();
    }
    
    // Update Success Rate Chart with real data
    const completed = metrics.completed_workflows || 0;
    const failed = metrics.error_workflows || 0;
    const running = metrics.running_workflows || 0;
    
    successRateChart.data.datasets[0].data = [completed, failed, running];
    successRateChart.update();
}

// Get status color for badges
function getStatusColor(status) {
    switch (status) {
        case 'healthy': return 'success';
        case 'stale': return 'warning';  
        case 'registered': return 'info';
        case 'not_registered': return 'secondary';
        default: return 'secondary';
    }
}

// Get status icon
function getStatusIcon(status) {
    switch (status) {
        case 'healthy': return 'check-circle';
        case 'stale': return 'exclamation-triangle';
        case 'registered': return 'clock';
        case 'not_registered': return 'times-circle';
        default: return 'question-circle';
    }
}

// Get color for last seen timestamp
function getLastSeenColor(lastSeen) {
    if (lastSeen === 'Never') return 'muted';
    
    // Parse time and determine freshness
    const now = new Date();
    const [hours, minutes, seconds] = lastSeen.split(':').map(Number);
    const lastSeenDate = new Date();
    lastSeenDate.setHours(hours, minutes, seconds);
    
    const timeDiff = (now - lastSeenDate) / 1000; // seconds
    
    if (timeDiff < 60) return 'success';      // < 1 minute
    if (timeDiff < 300) return 'warning';     // < 5 minutes  
    return 'danger';                          // > 5 minutes
}

// Load recent activity
async function loadRecentActivity() {
    try {
        const response = await fetch('/api/workflows');
        const workflows = await response.json();
        
        displayRecentActivity(workflows);
        
    } catch (error) {
        console.error('Failed to load recent activity:', error);
    }
}

// Display recent activity
function displayRecentActivity(workflows) {
    const container = document.getElementById('recent-activity');
    
    if (!workflows || workflows.length === 0) {
        container.innerHTML = '<p class="text-muted text-center">No recent activity</p>';
        return;
    }
    
    // Show last 5 workflows
    const recentWorkflows = workflows.slice(-5).reverse();
    
    const activityHtml = recentWorkflows.map(workflow => {
        const statusBadge = getWorkflowStatusBadge(workflow.status);
        const time = workflow.start_time ? new Date(workflow.start_time).toLocaleTimeString() : 'Unknown';
        const duration = workflow.processing_time ? `${Math.round(workflow.processing_time)}s` : 'N/A';
        
        return `
            <div class="d-flex justify-content-between align-items-center border-bottom pb-2 mb-2">
                <div>
                    <strong>${workflow.scenario || 'Unknown'} Scenario</strong>
                    <br>
                    <small class="text-muted">ID: ${workflow.id ? workflow.id.substring(0, 8) : 'N/A'}...</small>
                </div>
                <div class="text-end">
                    ${statusBadge}
                    <br>
                    <small class="text-muted">${time} (${duration})</small>
                </div>
            </div>
        `;
    }).join('');
    
    container.innerHTML = activityHtml;
}

// Get workflow status badge
function getWorkflowStatusBadge(status) {
    switch (status) {
        case 'completed':
            return '<span class="badge bg-success"><i class="fas fa-check me-1"></i>Completed</span>';
        case 'error':
            return '<span class="badge bg-danger"><i class="fas fa-times me-1"></i>Failed</span>';
        case 'running':
        case 'processing':
            return '<span class="badge bg-primary"><i class="fas fa-spinner fa-spin me-1"></i>Running</span>';
        default:
            return '<span class="badge bg-secondary">Unknown</span>';
    }
}

// Update error state
function updateErrorState() {
    document.getElementById('system-health').textContent = '0%';
    document.getElementById('system-health').className = 'text-danger';
    document.getElementById('db-status').textContent = 'Unknown';
    document.getElementById('db-status').className = 'text-muted';
    document.getElementById('active-agents').textContent = '0/0';
    document.getElementById('avg-response').textContent = '0ms';
    
    const container = document.getElementById('agent-status-container');
    container.innerHTML = '<div class="col-12"><p class="text-danger text-center">Failed to load agent information</p></div>';
}