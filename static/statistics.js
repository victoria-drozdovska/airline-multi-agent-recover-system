class StatisticsDashboard {
    constructor() {
        this.charts = {};
        this.loadSnapshot();
        setInterval(() => this.loadSnapshot(), 30000);
    }

    async loadSnapshot() {
        try {
            const response = await fetch('/api/airport/snapshot', { credentials: 'include' });
            const snapshot = await response.json();
            this.renderAirportBadge(snapshot);
            this.renderCrewChart(snapshot.crew);
            this.renderGateGrid(snapshot.terminals);
            this.renderMaintenanceChart(snapshot.aircraft);
            this.renderOverview(snapshot);
        } catch (error) {
            console.error('Failed to load airport snapshot', error);
        }
    }

    renderAirportBadge(snapshot) {
        const badge = document.getElementById('airportCodeBadge');
        if (badge) {
            badge.textContent = `${snapshot.airport_code} • ${snapshot.airport_name}`;
        }
    }

    renderCrewChart(crew) {
        const ctx = document.getElementById('crewChart');
        if (!ctx) return;

        const data = {
            labels: ['Available', 'On Duty', 'Standby', 'Unavailable'],
            datasets: [{
                data: [
                    crew.available || 0,
                    crew.on_duty || 0,
                    crew.standby || 0,
                    crew.unavailable || 0
                ],
                backgroundColor: ['#10b981', '#3b82f6', '#fbbf24', '#ef4444']
            }]
        };

        if (this.charts.crew) this.charts.crew.destroy();
        this.charts.crew = new Chart(ctx, {
            type: 'pie',
            data,
            options: {
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#d1d5db' } }
                }
            }
        });
    }

    renderGateGrid(terminals) {
        const container = document.getElementById('gateGrid');
        if (!container) return;

        container.innerHTML = '';
        container.style.gridTemplateColumns = 'repeat(auto-fit, minmax(120px, 1fr))';
        terminals.forEach(terminal => {
            terminal.gates.forEach(gate => {
                const status = (gate.status || 'available').toLowerCase();
                const card = document.createElement('div');
                card.className = 'glass-card';
                card.style.padding = '1rem';
                card.style.minHeight = '110px';
                card.style.background = status === 'available'
                    ? 'rgba(16,185,129,0.08)'
                    : status === 'occupied'
                    ? 'rgba(59,130,246,0.08)'
                    : 'rgba(239,68,68,0.08)';
                const badgeClass = status === 'available' ? 'status-online' : status === 'occupied' ? 'status-warning' : 'status-error';
                card.innerHTML = `
                    <div style="font-weight:700; color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${gate.gate_id}</div>
                    <div style="font-size:0.85rem; color:var(--text-secondary); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">Terminal ${terminal.terminal_id}</div>
                    <div style="margin-top:0.5rem; display:flex; align-items:center;">
                        <span class="status-badge ${badgeClass} gate-status-pill">
                            ${status}
                        </span>
                    </div>
                `;
                const pill = card.querySelector('.gate-status-pill');
                if (pill) {
                    pill.style.display = 'inline-block';
                    pill.style.maxWidth = '100%';
                    pill.style.whiteSpace = 'nowrap';
                    pill.style.overflow = 'hidden';
                    pill.style.textOverflow = 'ellipsis';
                    pill.style.padding = '0.3rem 0.6rem';
                }
                container.appendChild(card);
            });
        });
    }

    renderMaintenanceChart(aircraft) {
        const ctx = document.getElementById('maintenanceChart');
        if (!ctx) return;

        const labels = ['Operational', 'In Maintenance', 'Pending Check'];
        const values = [
            aircraft.operational || 0,
            aircraft.in_maintenance || 0,
            aircraft.pending_check || 0
        ];

        if (this.charts.maintenance) this.charts.maintenance.destroy();
        this.charts.maintenance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Aircraft Count',
                    data: values,
                    backgroundColor: ['#10b981', '#f59e0b', '#3b82f6']
                }]
            },
            options: {
                plugins: { legend: { display: false } },
                scales: {
                    x: { ticks: { color: '#d1d5db' } },
                    y: { ticks: { color: '#d1d5db' }, beginAtZero: true }
                }
            }
        });
    }

    renderOverview(snapshot) {
        const container = document.getElementById('airportOverview');
        if (!container) return;

        const totalGates = snapshot.terminals.reduce((sum, t) => sum + t.gates.length, 0);
        const occupied = snapshot.terminals.flatMap(t => t.gates).filter(g => (g.status || '').toLowerCase() === 'occupied').length;
        const available = snapshot.terminals.flatMap(t => t.gates).filter(g => (g.status || '').toLowerCase() === 'available').length;

        container.innerHTML = `
            <div class="glass-card" style="background: rgba(59,130,246,0.08);">
                <div style="font-weight:700; color:#fff;">Terminals</div>
                <div style="font-size:2rem;">${snapshot.terminals.length}</div>
                <div style="color:var(--text-secondary);">Configured for this airport</div>
            </div>
            <div class="glass-card" style="background: rgba(16,185,129,0.08);">
                <div style="font-weight:700; color:#fff;">Gates</div>
                <div style="font-size:2rem;">${totalGates}</div>
                <div style="color:var(--text-secondary);">Available: ${available} • Occupied: ${occupied}</div>
            </div>
            <div class="glass-card" style="background: rgba(234,179,8,0.08);">
                <div style="font-weight:700; color:#fff;">Crew</div>
                <div style="font-size:2rem;">${(snapshot.crew.available || 0) + (snapshot.crew.on_duty || 0)}</div>
                <div style="color:var(--text-secondary);">Standby: ${snapshot.crew.standby || 0}</div>
            </div>
        `;
    }
}

document.addEventListener('DOMContentLoaded', () => new StatisticsDashboard());
