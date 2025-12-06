import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Database as DatabaseIcon, Table, Activity, AlertCircle } from 'lucide-react'

export function Database({ systemStatus }) {
  const databases = [
    { name: 'Staging', status: 'healthy', connections: 12, size: '2.3 GB' },
    { name: 'Transform', status: 'healthy', connections: 8, size: '1.8 GB' },
    { name: 'Production', status: 'healthy', connections: 15, size: '4.1 GB' }
  ]

  const tables = [
    { name: 'flights', records: '125,432', size: '890 MB' },
    { name: 'crew', records: '8,234', size: '45 MB' },
    { name: 'aircraft', records: '342', size: '12 MB' },
    { name: 'recovery_plans', records: '1,567', size: '234 MB' }
  ]

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Database Management</h1>
        <p className="text-muted-foreground">
          Monitor database health and manage data operations
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {databases.map((db) => (
          <Card key={db.name}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">{db.name} Database</CardTitle>
              <DatabaseIcon className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="flex items-center justify-between">
                <Badge variant={db.status === 'healthy' ? 'default' : 'destructive'}>
                  {db.status}
                </Badge>
                <div className="text-right text-sm">
                  <div>{db.connections} connections</div>
                  <div className="text-muted-foreground">{db.size}</div>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Database Tables</CardTitle>
          <CardDescription>Overview of main data tables</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {tables.map((table) => (
              <div key={table.name} className="flex items-center justify-between p-3 border rounded-lg">
                <div className="flex items-center space-x-3">
                  <Table className="h-4 w-4 text-muted-foreground" />
                  <span className="font-medium">{table.name}</span>
                </div>
                <div className="text-right text-sm">
                  <div>{table.records} records</div>
                  <div className="text-muted-foreground">{table.size}</div>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
