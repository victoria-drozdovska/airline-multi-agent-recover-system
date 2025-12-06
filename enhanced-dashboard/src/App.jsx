import { useState, useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from '@/components/ui/toaster'
import { ThemeProvider } from '@/components/theme-provider'
import { Sidebar } from '@/components/sidebar'
import { Dashboard } from '@/components/dashboard'
import { Scenarios } from '@/components/scenarios'
import { Monitoring } from '@/components/monitoring'
import { Database } from '@/components/database'
import { Results } from '@/components/results'
import './App.css'

function App() {
  const [systemStatus, setSystemStatus] = useState({
    status: 'initializing',
    agents: { healthy: 0, total: 0 },
    workflows: { active: 0, completed: 0 },
    database: { status: 'unknown' }
  })

  const [activeWorkflows, setActiveWorkflows] = useState([])
  const [notifications, setNotifications] = useState([])

  // Simulate real-time updates
  useEffect(() => {
    const interval = setInterval(() => {
      // Simulate system status updates
      setSystemStatus(prev => ({
        ...prev,
        status: Math.random() > 0.1 ? 'operational' : 'degraded',
        agents: {
          healthy: Math.floor(Math.random() * 8) + 5,
          total: 8
        },
        workflows: {
          active: Math.floor(Math.random() * 3),
          completed: prev.workflows.completed + Math.floor(Math.random() * 2)
        },
        database: {
          status: Math.random() > 0.05 ? 'healthy' : 'warning'
        }
      }))

      // Simulate workflow updates
      if (Math.random() > 0.7) {
        const newWorkflow = {
          id: `wf_${Date.now()}`,
          type: ['weather', 'crew', 'aircraft', 'gate'][Math.floor(Math.random() * 4)],
          status: 'processing',
          startTime: new Date(),
          progress: Math.floor(Math.random() * 100)
        }
        setActiveWorkflows(prev => [...prev.slice(-4), newWorkflow])
      }

      // Simulate notifications
      if (Math.random() > 0.8) {
        const notification = {
          id: Date.now(),
          type: ['info', 'warning', 'error'][Math.floor(Math.random() * 3)],
          message: [
            'Agent communication established',
            'High disruption severity detected',
            'Recovery plan optimization completed',
            'Database connection restored'
          ][Math.floor(Math.random() * 4)],
          timestamp: new Date()
        }
        setNotifications(prev => [...prev.slice(-9), notification])
      }
    }, 2000)

    return () => clearInterval(interval)
  }, [])

  return (
    <ThemeProvider defaultTheme="dark" storageKey="airline-recovery-theme">
      <Router>
        <div className="flex h-screen bg-background">
          <Sidebar />
          <main className="flex-1 overflow-hidden">
            <Routes>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route 
                path="/dashboard" 
                element={
                  <Dashboard 
                    systemStatus={systemStatus}
                    activeWorkflows={activeWorkflows}
                    notifications={notifications}
                  />
                } 
              />
              <Route 
                path="/scenarios" 
                element={
                  <Scenarios 
                    onScenarioStart={(scenario) => {
                      const newWorkflow = {
                        id: `scenario_${Date.now()}`,
                        type: scenario.type,
                        status: 'processing',
                        startTime: new Date(),
                        progress: 0
                      }
                      setActiveWorkflows(prev => [...prev, newWorkflow])
                    }}
                  />
                } 
              />
              <Route 
                path="/monitoring" 
                element={
                  <Monitoring 
                    systemStatus={systemStatus}
                    activeWorkflows={activeWorkflows}
                  />
                } 
              />
              <Route 
                path="/database" 
                element={<Database systemStatus={systemStatus} />} 
              />
              <Route 
                path="/results" 
                element={
                  <Results 
                    workflows={activeWorkflows}
                    notifications={notifications}
                  />
                } 
              />
            </Routes>
          </main>
        </div>
        <Toaster />
      </Router>
    </ThemeProvider>
  )
}

export default App
