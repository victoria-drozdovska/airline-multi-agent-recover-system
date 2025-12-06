import { useState } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { 
  Cloud, 
  Users, 
  Plane, 
  Building, 
  Play, 
  Settings, 
  Clock,
  AlertTriangle,
  CheckCircle,
  Zap
} from 'lucide-react'
import { motion } from 'framer-motion'
import { useToast } from '@/hooks/use-toast'

const predefinedScenarios = [
  {
    id: 'weather_severe',
    name: 'Severe Weather Event',
    type: 'weather',
    icon: Cloud,
    severity: 'high',
    description: 'Severe thunderstorms causing widespread flight delays and cancellations',
    affectedResources: ['flights', 'gates', 'crew'],
    estimatedDuration: '4-6 hours',
    parameters: {
      windSpeed: 65,
      visibility: 0.5,
      precipitation: 85,
      affectedAirports: ['ORD', 'MDW', 'MKE']
    }
  },
  {
    id: 'crew_shortage',
    name: 'Crew Shortage Crisis',
    type: 'crew',
    icon: Users,
    severity: 'medium',
    description: 'Multiple crew members called in sick, affecting flight operations',
    affectedResources: ['crew', 'flights'],
    estimatedDuration: '8-12 hours',
    parameters: {
      affectedCrew: 15,
      crewType: 'pilots',
      baseAirport: 'ORD',
      replacementAvailable: false
    }
  },
  {
    id: 'aircraft_maintenance',
    name: 'Unscheduled Maintenance',
    type: 'aircraft',
    icon: Plane,
    severity: 'medium',
    description: 'Critical aircraft maintenance issue discovered during pre-flight inspection',
    affectedResources: ['aircraft', 'flights'],
    estimatedDuration: '6-8 hours',
    parameters: {
      aircraftType: 'Boeing 737',
      maintenanceType: 'engine',
      groundTime: 480,
      replacementAvailable: true
    }
  },
  {
    id: 'gate_closure',
    name: 'Terminal Gate Closure',
    type: 'gate',
    icon: Building,
    severity: 'low',
    description: 'Terminal construction requires temporary gate closure',
    affectedResources: ['gates', 'flights'],
    estimatedDuration: '2-4 hours',
    parameters: {
      terminal: 'Terminal 1',
      affectedGates: ['A1', 'A2', 'A3'],
      alternativeGates: ['B5', 'B6'],
      passengerImpact: 'medium'
    }
  }
]

const severityColors = {
  low: 'bg-green-100 text-green-800 border-green-200',
  medium: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  high: 'bg-red-100 text-red-800 border-red-200'
}

const typeIcons = {
  weather: Cloud,
  crew: Users,
  aircraft: Plane,
  gate: Building
}

export function Scenarios({ onScenarioStart }) {
  const [selectedScenario, setSelectedScenario] = useState(null)
  const [customScenario, setCustomScenario] = useState({
    name: '',
    type: 'weather',
    severity: 'medium',
    description: '',
    affectedResources: [],
    parameters: {}
  })
  const [isRunning, setIsRunning] = useState(false)
  const { toast } = useToast()

  const handleRunScenario = async (scenario) => {
    setIsRunning(true)
    
    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 1000))
      
      onScenarioStart(scenario)
      
      toast({
        title: "Scenario Started",
        description: `${scenario.name} is now running. Monitor progress in the dashboard.`,
      })
      
      setSelectedScenario(null)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to start scenario. Please try again.",
        variant: "destructive"
      })
    } finally {
      setIsRunning(false)
    }
  }

  const handleCustomScenarioSubmit = () => {
    if (!customScenario.name || !customScenario.description) {
      toast({
        title: "Validation Error",
        description: "Please fill in all required fields.",
        variant: "destructive"
      })
      return
    }

    handleRunScenario({
      ...customScenario,
      id: `custom_${Date.now()}`,
      icon: typeIcons[customScenario.type]
    })
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Disruption Scenarios</h1>
        <p className="text-muted-foreground">
          Create and run disruption scenarios to test the recovery system
        </p>
      </div>

      <Tabs defaultValue="predefined" className="space-y-6">
        <TabsList className="grid w-full grid-cols-2">
          <TabsTrigger value="predefined">Predefined Scenarios</TabsTrigger>
          <TabsTrigger value="custom">Custom Scenario</TabsTrigger>
        </TabsList>

        <TabsContent value="predefined" className="space-y-6">
          {/* Predefined Scenarios Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {predefinedScenarios.map((scenario, index) => {
              const IconComponent = scenario.icon
              return (
                <motion.div
                  key={scenario.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.1 }}
                >
                  <Card className="cursor-pointer hover:shadow-lg transition-shadow">
                    <CardHeader>
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-3">
                          <div className="p-2 rounded-lg bg-primary/10">
                            <IconComponent className="h-5 w-5 text-primary" />
                          </div>
                          <div>
                            <CardTitle className="text-lg">{scenario.name}</CardTitle>
                            <CardDescription className="capitalize">
                              {scenario.type} disruption
                            </CardDescription>
                          </div>
                        </div>
                        <Badge className={severityColors[scenario.severity]}>
                          {scenario.severity}
                        </Badge>
                      </div>
                    </CardHeader>
                    <CardContent>
                      <p className="text-sm text-muted-foreground mb-4">
                        {scenario.description}
                      </p>
                      
                      <div className="space-y-3">
                        <div className="flex items-center justify-between text-sm">
                          <span className="text-muted-foreground">Duration:</span>
                          <span className="font-medium">{scenario.estimatedDuration}</span>
                        </div>
                        
                        <div className="flex items-center justify-between text-sm">
                          <span className="text-muted-foreground">Affected:</span>
                          <div className="flex space-x-1">
                            {scenario.affectedResources.map(resource => (
                              <Badge key={resource} variant="outline" className="text-xs">
                                {resource}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      </div>

                      <div className="flex space-x-2 mt-4">
                        <Button
                          onClick={() => setSelectedScenario(scenario)}
                          variant="outline"
                          size="sm"
                          className="flex-1"
                        >
                          <Settings className="h-4 w-4 mr-2" />
                          Configure
                        </Button>
                        <Button
                          onClick={() => handleRunScenario(scenario)}
                          disabled={isRunning}
                          size="sm"
                          className="flex-1"
                        >
                          <Play className="h-4 w-4 mr-2" />
                          Run Now
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
              )
            })}
          </div>
        </TabsContent>

        <TabsContent value="custom" className="space-y-6">
          {/* Custom Scenario Form */}
          <Card>
            <CardHeader>
              <CardTitle>Create Custom Scenario</CardTitle>
              <CardDescription>
                Define your own disruption scenario with custom parameters
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="space-y-4">
                  <div>
                    <Label htmlFor="scenario-name">Scenario Name *</Label>
                    <Input
                      id="scenario-name"
                      placeholder="Enter scenario name"
                      value={customScenario.name}
                      onChange={(e) => setCustomScenario(prev => ({
                        ...prev,
                        name: e.target.value
                      }))}
                    />
                  </div>

                  <div>
                    <Label htmlFor="scenario-type">Disruption Type</Label>
                    <Select
                      value={customScenario.type}
                      onValueChange={(value) => setCustomScenario(prev => ({
                        ...prev,
                        type: value
                      }))}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="weather">Weather</SelectItem>
                        <SelectItem value="crew">Crew</SelectItem>
                        <SelectItem value="aircraft">Aircraft</SelectItem>
                        <SelectItem value="gate">Gate</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div>
                    <Label htmlFor="scenario-severity">Severity Level</Label>
                    <Select
                      value={customScenario.severity}
                      onValueChange={(value) => setCustomScenario(prev => ({
                        ...prev,
                        severity: value
                      }))}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="low">Low</SelectItem>
                        <SelectItem value="medium">Medium</SelectItem>
                        <SelectItem value="high">High</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="space-y-4">
                  <div>
                    <Label htmlFor="scenario-description">Description *</Label>
                    <Textarea
                      id="scenario-description"
                      placeholder="Describe the disruption scenario"
                      rows={4}
                      value={customScenario.description}
                      onChange={(e) => setCustomScenario(prev => ({
                        ...prev,
                        description: e.target.value
                      }))}
                    />
                  </div>

                  <div>
                    <Label>Impact Duration (hours)</Label>
                    <div className="px-3 py-2">
                      <Slider
                        value={[customScenario.duration || 4]}
                        onValueChange={([value]) => setCustomScenario(prev => ({
                          ...prev,
                          duration: value
                        }))}
                        max={24}
                        min={1}
                        step={1}
                        className="w-full"
                      />
                      <div className="flex justify-between text-sm text-muted-foreground mt-1">
                        <span>1h</span>
                        <span>{customScenario.duration || 4}h</span>
                        <span>24h</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex justify-end space-x-2">
                <Button
                  variant="outline"
                  onClick={() => setCustomScenario({
                    name: '',
                    type: 'weather',
                    severity: 'medium',
                    description: '',
                    affectedResources: [],
                    parameters: {}
                  })}
                >
                  Reset
                </Button>
                <Button
                  onClick={handleCustomScenarioSubmit}
                  disabled={isRunning}
                >
                  <Zap className="h-4 w-4 mr-2" />
                  Run Scenario
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Scenario Configuration Modal */}
      {selectedScenario && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50"
          onClick={() => setSelectedScenario(null)}
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            className="bg-background rounded-lg p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-semibold">Configure Scenario</h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setSelectedScenario(null)}
              >
                ✕
              </Button>
            </div>

            <div className="space-y-4">
              <div className="flex items-center space-x-3">
                <selectedScenario.icon className="h-6 w-6 text-primary" />
                <div>
                  <h3 className="font-medium">{selectedScenario.name}</h3>
                  <p className="text-sm text-muted-foreground">
                    {selectedScenario.description}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">Type:</span>
                  <span className="ml-2 capitalize">{selectedScenario.type}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Severity:</span>
                  <Badge className={`ml-2 ${severityColors[selectedScenario.severity]}`}>
                    {selectedScenario.severity}
                  </Badge>
                </div>
                <div>
                  <span className="text-muted-foreground">Duration:</span>
                  <span className="ml-2">{selectedScenario.estimatedDuration}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Resources:</span>
                  <span className="ml-2">{selectedScenario.affectedResources.join(', ')}</span>
                </div>
              </div>

              <div className="border-t pt-4">
                <h4 className="font-medium mb-2">Scenario Parameters</h4>
                <div className="bg-muted/50 rounded-lg p-3">
                  <pre className="text-sm">
                    {JSON.stringify(selectedScenario.parameters, null, 2)}
                  </pre>
                </div>
              </div>

              <div className="flex justify-end space-x-2 pt-4">
                <Button
                  variant="outline"
                  onClick={() => setSelectedScenario(null)}
                >
                  Cancel
                </Button>
                <Button
                  onClick={() => handleRunScenario(selectedScenario)}
                  disabled={isRunning}
                >
                  <Play className="h-4 w-4 mr-2" />
                  Run Scenario
                </Button>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </div>
  )
}
