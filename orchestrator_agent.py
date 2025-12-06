"""
Orchestrator Agent for Multi-Agent AI Recovery System

The Orchestrator Agent serves as the central coordinator for the entire
airline operational disruption recovery system. It manages workflow 
sequencing, agent communication, and ensures system coherence.

"""

import asyncio
import logging
import json
import uuid
import math
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from dataclasses import asdict, is_dataclass  
import ollama
import structlog

from system_config import get_agent_config, system_config
from database_manager import db_manager
from agent_communication import AgentMessage, MessageType
from data_ingestion_agent import DataIngestionAgent
from etl_agent import ETLAgent
from predictor_agent import PredictorAgent
from policy_agent import PolicyAgent
from optimizer_agent import OptimizerAgent  # Fixed: Uses MILP solver only (CP-SAT disabled)
from simulator_agent import SimulatorAgent
from explainer_agent import ExplainerAgent

# Configure structured logging
logger = structlog.get_logger(__name__)

class DisruptionType(Enum):
    """Types of operational disruptions the system can handle."""
    WEATHER = "weather"
    CREW = "crew"
    AIRCRAFT = "aircraft"
    GATE = "gate"
    ATC = "atc"
    MAINTENANCE = "maintenance"

class WorkflowState(Enum):
    """States of the workflow execution."""
    INITIALIZED = "initialized"
    DATA_INGESTION = "data_ingestion" 
    ETL_PROCESSING = "etl_processing"
    PREDICTION = "prediction"
    POLICY_VALIDATION = "policy_validation"
    OPTIMIZATION = "optimization"
    SIMULATION = "simulation"
    EXPLANATION = "explanation"
    COMPLETED = "completed"
    ERROR = "error"

class OrchestratorAgent:
    """
    Central orchestration agent that coordinates all other agents in the system.
    
    Responsibilities:
    - Coordinate communication between all AI agents
    - Manage decision-making cycles and workflow sequencing
    - Route disruption events to appropriate agents
    - Handle system-level error recovery
    - Ensure regulatory compliance through proper coordination
    """

    def __init__(self):
        """Initialize the orchestrator agent with configuration and connections."""
        self.config = get_agent_config('orchestrator')
        self.agent_id = f"orchestrator_{uuid.uuid4().hex[:8]}"
        self.workflow_state = WorkflowState.INITIALIZED
        self.active_workflows = {}
        self.agent_registry = {}
        self.performance_metrics = []
        
        # Callback functions for agent lifecycle events
        self._agent_started_callback = None
        self._agent_completed_callback = None
        
        # Initialize Ollama client
        self.ollama_client = ollama.Client(host=self.config['ollama_host'])
        
        # Initialize agent instances lazily (will be created when first needed)
        self._agent_instances = {}
        
        logger.info("Orchestrator Agent initialized", agent_id=self.agent_id)
    
    def _get_agent_instance(self, agent_name: str):
        """Get or create an agent instance lazily."""
        if agent_name not in self._agent_instances:
            try:
                # Create a simple communication hub if we don't have one
                if not hasattr(self, '_comm_hub'):
                    from agent_communication import AgentCommunicationHub
                    self._comm_hub = AgentCommunicationHub()
                
                if agent_name == 'data_ingestion_agent':
                    # Wrap existing agent to provide handle_message method
                    base_agent = DataIngestionAgent()
                    self._agent_instances[agent_name] = self._wrap_legacy_agent(base_agent, agent_name)
                elif agent_name == 'etl_agent':
                    # Wrap existing agent to provide handle_message method
                    base_agent = ETLAgent()
                    self._agent_instances[agent_name] = self._wrap_legacy_agent(base_agent, agent_name)
                elif agent_name == 'predictor_agent':
                    self._agent_instances[agent_name] = PredictorAgent(agent_name, self._comm_hub)
                elif agent_name == 'policy_agent':
                    self._agent_instances[agent_name] = PolicyAgent(agent_name, self._comm_hub)
                elif agent_name == 'optimizer_agent':
                    # Use real OptimizerAgent with MILP solver (CP-SAT disabled due to segfault)
                    self._agent_instances[agent_name] = OptimizerAgent(agent_name, self._comm_hub)
                elif agent_name == 'simulator_agent':
                    self._agent_instances[agent_name] = SimulatorAgent(agent_name, self._comm_hub)
                elif agent_name == 'explainer_agent':
                    self._agent_instances[agent_name] = ExplainerAgent(agent_name, self._comm_hub)
                else:
                    raise ValueError(f"Unknown agent: {agent_name}")
            except Exception as e:
                logger.error(f"Failed to create agent {agent_name}: {e}")
                raise
        
        return self._agent_instances[agent_name]

    def _wrap_legacy_agent(self, agent_instance, agent_name):
        """Wrap legacy agents to provide handle_message interface."""
        class LegacyAgentWrapper:
            def __init__(self, base_agent, name):
                self.base_agent = base_agent
                self.agent_name = name
            
            async def handle_message(self, message):
                """Route simple task messages to real agent methods."""
                from agent_communication import AgentMessage, MessageType

                payload = message.payload or {}
                task_type = payload.get('task_type')

                try:
                    if self.agent_name == 'data_ingestion_agent':
                        # Ingest disruption-specific data if provided; otherwise return current state
                        if task_type == 'ingest_disruption_data':
                            disruption_data = payload.get('disruption_data') or {}
                            if isinstance(disruption_data, dict) and any(
                                key in self.base_agent.data_models for key in disruption_data.keys()
                            ):
                                result = await self.base_agent.ingest_operational_data(disruption_data)
                            else:
                                result = {
                                    'status': 'skipped',
                                    'message': 'No structured operational data provided for ingestion'
                                }
                        elif task_type == 'load_seed':
                            seed_path = payload.get('seed_path', 'data/airport_seed.json')
                            result = await self.base_agent.load_seed_state(seed_path)
                        else:
                            result = await self.base_agent.get_current_state()
                    elif self.agent_name == 'etl_agent':
                        data_types = payload.get('data_types')
                        result = await self.base_agent.process_etl_workflow(data_types)
                    else:
                        result = {'status': 'unknown_agent', 'message': f'{self.agent_name} not implemented'}
                except Exception as e:
                    logger.error(f"{self.agent_name} failed to process task", task=task_type, error=str(e))
                    result = {'status': 'error', 'error': str(e)}

                return AgentMessage(
                    message_id=str(uuid.uuid4()),
                    sender_id=self.agent_name,
                    recipient_id=message.sender_id,
                    message_type=MessageType.TASK_RESPONSE,
                    payload=result
                )
        
        return LegacyAgentWrapper(agent_instance, agent_name)
    
    def _serialize_agent_result(self, result: Any) -> Dict[str, Any]:
        """
        Recursively serialize agent results to make them JSON-compatible.
        Handles dataclasses, nested dictionaries, lists, and other objects.
        
        Args:
            result: Agent result that may contain non-serializable objects
            
        Returns:
            JSON-serializable dictionary
        """
        if result is None:
            return None
            
        # Handle dataclasses (like OptimizationResult)
        if is_dataclass(result) and not isinstance(result, type):
            return self._serialize_agent_result(asdict(result))
        
        # Handle dictionaries
        if isinstance(result, dict):
            serialized = {}
            for key, value in result.items():
                try:
                    # Recursively serialize nested structures
                    if is_dataclass(value) and not isinstance(value, type):
                        serialized[key] = self._serialize_agent_result(asdict(value))
                    elif isinstance(value, dict):
                        serialized[key] = self._serialize_agent_result(value)
                    elif isinstance(value, (list, tuple)):
                        serialized[key] = [self._serialize_agent_result(item) for item in value]
                    elif isinstance(value, (str, int, bool)) or value is None:
                        serialized[key] = value
                    elif isinstance(value, float):
                        serialized[key] = value if math.isfinite(value) else "Infinity" if value > 0 else "NaN"
                    elif isinstance(value, datetime):
                        serialized[key] = value.isoformat()
                    else:
                        # Try to convert to dict or string representation
                        try:
                            serialized[key] = str(value)
                        except Exception:
                            serialized[key] = f"<{type(value).__name__}>"
                except Exception as e:
                    logger.warning(f"Could not serialize key '{key}': {e}")
                    serialized[key] = f"<serialization_error: {type(value).__name__}>"
            return serialized
        
        # Handle lists and tuples
        if isinstance(result, (list, tuple)):
            return [self._serialize_agent_result(item) for item in result]
        
        # Handle datetime objects
        if isinstance(result, datetime):
            return result.isoformat()
        
        # Handle primitives
        if isinstance(result, (str, int, bool)):
            return result
        if isinstance(result, float):
            return result if math.isfinite(result) else "Infinity" if result > 0 else "NaN"
        
        # Fallback: convert to string representation
        try:
            return str(result)
        except Exception:
            return f"<{type(result).__name__}>"
    
    def set_agent_callbacks(self, started_callback=None, completed_callback=None):
        """Set callback functions for agent lifecycle events."""
        self._agent_started_callback = started_callback
        self._agent_completed_callback = completed_callback
        logger.info("Agent callbacks configured")

    async def start_system(self):
        """Start the complete multi-agent system."""
        logger.info("Starting Multi-Agent AI Recovery System", agent_id=self.agent_id)
        
        try:
            # Initialize database connections
            await db_manager.init_schemas()
            
            # Register all agents
            await self._register_agents()
            
            # Start monitoring workflows
            await self._start_monitoring()
            
            logger.info("System startup completed successfully", agent_id=self.agent_id)
            return True
            
        except Exception as e:
            logger.error("System startup failed", agent_id=self.agent_id, error=str(e))
            return False

    async def _register_agents(self):
        """Register all available agents in the system."""
        agent_classes = [
            'data_ingestion_agent',
            'etl_agent', 
            'predictor_agent',
            'policy_agent',
            'optimizer_agent',
            'simulator_agent',
            'explainer_agent'
        ]
        
        for agent_class in agent_classes:
            try:
                # Map agent class names to config names
                config_name_mapping = {
                    'data_ingestion_agent': 'ingestion',
                    'etl_agent': 'etl',
                    'predictor_agent': 'predictor',
                    'policy_agent': 'policy',
                    'optimizer_agent': 'optimizer',
                    'simulator_agent': 'simulator',
                    'explainer_agent': 'explainer'
                }
                
                config_name = config_name_mapping.get(agent_class, agent_class.replace('_agent', ''))
                
                # In a full implementation, this would instantiate actual agent classes
                self.agent_registry[agent_class] = {
                    'status': 'registered',
                    'config': get_agent_config(config_name),
                    'last_heartbeat': datetime.now(),
                    'active_tasks': []
                }
                
                logger.info("Agent registered", agent=agent_class, agent_id=self.agent_id)
                
            except Exception as e:
                logger.error("Failed to register agent", agent=agent_class, error=str(e))

    async def _start_monitoring(self):
        """Start background monitoring tasks."""
        asyncio.create_task(self._monitor_agent_health())
        asyncio.create_task(self._monitor_workflow_timeouts())
        logger.info("Monitoring tasks started", agent_id=self.agent_id)

    async def _monitor_agent_health(self):
        """Monitor health status of all registered agents."""
        while True:
            try:
                for agent_name, agent_info in self.agent_registry.items():
                    # Only check agents that are currently marked as active
                    if not agent_info.get('active_tasks'):
                        continue

                    last_heartbeat = agent_info['last_heartbeat']
                    if datetime.now() - last_heartbeat > timedelta(seconds=system_config.workflow_timeout):
                        logger.warning("Agent unresponsive", agent=agent_name, 
                                     last_seen=last_heartbeat.isoformat())
                        
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                logger.error("Error in agent health monitoring", error=str(e))
                await asyncio.sleep(30)

    async def _monitor_workflow_timeouts(self):
        """Monitor and handle workflow timeouts."""
        while True:
            try:
                current_time = datetime.now()
                expired_workflows = []
                
                for workflow_id, workflow_info in self.active_workflows.items():
                    last_activity = workflow_info.get('last_activity', workflow_info['start_time'])
                    timeout = system_config.workflow_timeout
                    
                    if current_time - last_activity > timedelta(seconds=timeout):
                        expired_workflows.append(workflow_id)
                        
                for workflow_id in expired_workflows:
                    await self._handle_workflow_timeout(workflow_id)
                    
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                logger.error("Error in workflow timeout monitoring", error=str(e))
                await asyncio.sleep(60)

    async def process_disruption(self, disruption_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a complete disruption recovery workflow.
        
        Args:
            disruption_data: Dictionary containing disruption information
            
        Returns:
            Dictionary containing workflow results and recovery plan
        """
        workflow_id = str(uuid.uuid4())
        start_time = datetime.now()
        
        # Initialize workflow tracking
        self.active_workflows[workflow_id] = {
            'workflow_id': workflow_id,
            'disruption_type': disruption_data.get('type', 'unknown'),
            'start_time': start_time,
            'last_activity': start_time,
            'state': WorkflowState.INITIALIZED,
            'agents_involved': [],
            'results': {},
            'errors': []
        }
        
        logger.info("Starting disruption processing", workflow_id=workflow_id, 
                   disruption_type=disruption_data.get('type'))
        
        try:
            # Augment disruption with constraints derived from free-text description
            disruption_data = self._augment_constraints(disruption_data)

            # Determine optimal workflow sequence based on disruption type
            workflow_sequence = await self._plan_workflow(disruption_data)
            
            # Execute workflow steps
            workflow_results = await self._execute_workflow(workflow_id, workflow_sequence, disruption_data)

            # Persist recovery outputs to production schema when available
            await self._persist_production_outputs(disruption_data, workflow_results)
            
            # Generate final recommendations
            recommendations = await self._generate_recommendations(workflow_id, workflow_results)
            
            # Record performance metrics
            await self._record_workflow_metrics(workflow_id, start_time)
            
            # Cleanup workflow
            del self.active_workflows[workflow_id]
            
            logger.info("Disruption processing completed", workflow_id=workflow_id,
                       duration=(datetime.now() - start_time).total_seconds())
            
            return {
                'workflow_id': workflow_id,
                'status': 'completed',
                'results': workflow_results,
                'recommendations': recommendations,
                'processing_time': (datetime.now() - start_time).total_seconds()
            }
            
        except Exception as e:
            logger.error("Disruption processing failed", workflow_id=workflow_id, error=str(e))
            
            if workflow_id in self.active_workflows:
                self.active_workflows[workflow_id]['state'] = WorkflowState.ERROR
                self.active_workflows[workflow_id]['errors'].append(str(e))
                
            return {
                'workflow_id': workflow_id,
                'status': 'error',
                'error': str(e),
                'processing_time': (datetime.now() - start_time).total_seconds()
            }

    async def _plan_workflow(self, disruption_data: Dict[str, Any]) -> List[str]:
        """
        Plan optimal workflow sequence based on disruption type and AI reasoning.
        
        Args:
            disruption_data: Information about the disruption
            
        Returns:
            List of agent names in execution order
        """
        # Use Ollama model to determine optimal workflow
        prompt = f"""
        You are the Orchestrator Agent for an airline operational disruption recovery system.
        
        Given the following disruption information, determine the optimal sequence of agents 
        to involve in the recovery workflow:
        
        Disruption Details:
        - Type: {disruption_data.get('type', 'unknown')}
        - Severity: {disruption_data.get('severity', 'medium')}
        - Affected Resources: {disruption_data.get('affected_resources', [])}
        - Time Sensitivity: {disruption_data.get('time_sensitivity', 'medium')}
        
        Available Agents:
        1. data_ingestion_agent - Collects and validates operational data
        2. etl_agent - Processes and transforms data
        3. predictor_agent - Forecasts disruption impacts and cascading effects
        4. policy_agent - Validates regulatory compliance
        5. optimizer_agent - Generates optimal recovery plans
        6. simulator_agent - Tests and validates recovery plans
        7. explainer_agent - Provides decision explanations
        
        Respond with a JSON list of agent names in optimal execution order.
        Consider:
        - Data dependencies between agents
        - Time criticality of the disruption
        - Parallel processing opportunities
        - Regulatory compliance requirements
        
        Example response format: ["data_ingestion_agent", "etl_agent", "predictor_agent", ...]
        """
        
        try:
            response = self.ollama_client.generate(
                model=self.config['model_name'],
                prompt=prompt,
                options={
                    'temperature': self.config['temperature'],
                    'max_tokens': 500
                }
            )
            
            # Parse response to extract workflow sequence
            workflow_text = response['response']
            
            # Extract JSON from response
            import re
            json_match = re.search(r'\[.*?\]', workflow_text, re.DOTALL)
            if json_match:
                workflow_sequence = json.loads(json_match.group())
                logger.info("Workflow sequence planned", sequence=workflow_sequence)
                return workflow_sequence
            
            # Fallback to default sequence
            return self._get_default_workflow_sequence(disruption_data.get('type'))
            
        except Exception as e:
            logger.error("Error planning workflow", error=str(e))
            return self._get_default_workflow_sequence(disruption_data.get('type'))

    def _get_default_workflow_sequence(self, disruption_type: str) -> List[str]:
        """Get default workflow sequence based on disruption type."""
        sequences = {
            'weather': ['data_ingestion_agent', 'etl_agent', 'predictor_agent', 'policy_agent', 
                       'optimizer_agent', 'simulator_agent', 'explainer_agent'],
            'crew': ['data_ingestion_agent', 'etl_agent', 'policy_agent', 'optimizer_agent',
                    'simulator_agent', 'explainer_agent'],
            'aircraft': ['data_ingestion_agent', 'etl_agent', 'policy_agent', 'predictor_agent',
                        'optimizer_agent', 'simulator_agent', 'explainer_agent'],
            'gate': ['data_ingestion_agent', 'etl_agent', 'optimizer_agent', 'simulator_agent',
                    'explainer_agent']
        }
        
        return sequences.get(disruption_type, sequences['weather'])  # Default to weather sequence

    
    async def _execute_workflow(self, workflow_id: str, sequence: List[str], 
                               disruption_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the planned workflow sequence."""
        # Ensure explainer is always in the sequence (last) so plans are summarized
        if 'explainer_agent' not in sequence:
            sequence = sequence + ['explainer_agent']
        workflow_info = self.active_workflows[workflow_id]
        results = {}
        
        for agent_name in sequence:
            try:
                # Map agent names to workflow states
                state_mapping = {
                    'data_ingestion_agent': WorkflowState.DATA_INGESTION,
                    'etl_agent': WorkflowState.ETL_PROCESSING,
                    'predictor_agent': WorkflowState.PREDICTION,
                    'policy_agent': WorkflowState.POLICY_VALIDATION,
                    'optimizer_agent': WorkflowState.OPTIMIZATION,
                    'simulator_agent': WorkflowState.SIMULATION,
                    'explainer_agent': WorkflowState.EXPLANATION
                }
                
                workflow_info['state'] = state_mapping.get(agent_name, WorkflowState.INITIALIZED)
                workflow_info['agents_involved'].append(agent_name)
                workflow_info['last_activity'] = datetime.now()
                
                logger.info("Executing agent", workflow_id=workflow_id, agent=agent_name)

                # Mark agent as active and refresh heartbeat before work starts
                agent_registry_entry = self.agent_registry.get(agent_name)
                if agent_registry_entry:
                    agent_registry_entry['last_heartbeat'] = datetime.now()
                    active_tasks = agent_registry_entry.get('active_tasks', [])
                    if workflow_id not in active_tasks:
                        active_tasks.append(workflow_id)
                        agent_registry_entry['active_tasks'] = active_tasks
                
                # Notify agent started (for WebSocket broadcasting)
                if hasattr(self, '_agent_started_callback') and self._agent_started_callback:
                    await self._agent_started_callback(agent_name, workflow_id)
                
                # Execute agent (in full implementation, this would call actual agent methods)
                try:
                    agent_result = await self._execute_agent(agent_name, disruption_data, results, workflow_id)
                    results[agent_name] = agent_result
                finally:
                    # Clear active task marker after completion/error
                    if agent_registry_entry:
                        active_tasks = agent_registry_entry.get('active_tasks', [])
                        if workflow_id in active_tasks:
                            active_tasks.remove(workflow_id)
                            agent_registry_entry['active_tasks'] = active_tasks
            
                # Notify agent completed
                if hasattr(self, '_agent_completed_callback') and self._agent_completed_callback:
                    await self._agent_completed_callback(agent_name, workflow_id, agent_result)

                # After optimizer finishes, build proposed schedule for recovery plans
                if agent_name == 'optimizer_agent':
                    await self._add_recovery_plan_to_results(results, disruption_data)
                
                # Log agent decision with serialized result
                try:
                    # ✅ SERIALIZE BEFORE LOGGING
                    serialized_result = self._serialize_agent_result(agent_result)
                    
                    await db_manager.log_agent_decision(
                        agent_name=agent_name,
                        decision_data={
                            'workflow_id': workflow_id,
                            'input_data': disruption_data,
                            'output_data': serialized_result,
                            'processing_time': agent_result.get('processing_time', 0),
                            'confidence_score': agent_result.get('confidence_score', 0.5)
                        }
                    )
                except Exception as log_error:
                    logger.error(f"Failed to log decision for {agent_name}: {log_error}")
                    # Don't fail the workflow just because logging failed
                
                # Update agent heartbeat
                if agent_name in self.agent_registry:
                    self.agent_registry[agent_name]['last_heartbeat'] = datetime.now()
                
                # Record last activity for workflow progress tracking
                workflow_info['last_activity'] = datetime.now()
                    
            except Exception as e:
                logger.error("Agent execution failed", workflow_id=workflow_id, 
                           agent=agent_name, error=str(e))
                workflow_info['errors'].append(f"{agent_name}: {str(e)}")
                
                # Decide whether to continue or abort workflow
                if await self._should_continue_on_error(agent_name, str(e)):
                    results[agent_name] = {'status': 'error', 'error': str(e)}
                    continue
                else:
                    raise
                    
        workflow_info['state'] = WorkflowState.COMPLETED
        return results

    async def _execute_agent(self, agent_name: str, disruption_data: Dict[str, Any], 
                           previous_results: Dict[str, Any], workflow_id: str) -> Dict[str, Any]:
        """
        Execute a specific agent using actual agent instances.
        """
        start_time = datetime.now()
        
        try:
            # Get agent instance lazily and execute
            agent_instance = self._get_agent_instance(agent_name)

            # Create message based on agent type
            # Extract recovery_plan from optimizer results if available
            recovery_plan = previous_results.get('optimizer_agent', {}).get('recovery_plan')

            if agent_name == 'data_ingestion_agent':
                content = {'task_type': 'ingest_disruption_data', 'disruption_data': disruption_data}
            elif agent_name == 'etl_agent':
                content = {'task_type': 'process_data', 'disruption_data': disruption_data, 'previous_results': previous_results}
            elif agent_name == 'predictor_agent':
                content = {'task_type': 'predict_disruption_impact', 'disruption_data': disruption_data, 'previous_results': previous_results}
            elif agent_name == 'policy_agent':
                content = {'task_type': 'validate_compliance', 
                           'recovery_plan': recovery_plan if recovery_plan else disruption_data, 
                           'previous_results': previous_results}
            elif agent_name == 'optimizer_agent':
                content = {'task_type': 'optimize_recovery_plan', 'disruption_data': disruption_data, 'previous_results': previous_results, 'workflow_id': workflow_id}
            elif agent_name == 'simulator_agent':
                content = {'task_type': 'simulate_recovery_plan', 
                           'recovery_plan': recovery_plan if recovery_plan else disruption_data, 
                           'previous_results': previous_results}
            elif agent_name == 'explainer_agent':
                content = {'task_type': 'explain_recovery_plan', 
                           'recovery_plan': recovery_plan if recovery_plan else disruption_data,
                           'workflow_results': previous_results}
            else:
                result = {'status': 'unknown_agent', 'message': f'Agent {agent_name} not implemented'}
                return result
                
            # Create and send message to agent
            message = AgentMessage(
                message_id=str(uuid.uuid4()),
                sender_id=self.agent_id,
                recipient_id=agent_name,
                message_type=MessageType.TASK_REQUEST,
                payload=content
            )
            
            # Execute agent and get response
            response = await agent_instance.handle_message(message)
            result = response.payload
            
        except Exception as e:
            logger.error("Agent execution failed", agent_name=agent_name, error=str(e))
            result = {'status': 'error', 'error': str(e)}
            
        processing_time = (datetime.now() - start_time).total_seconds()
        result['processing_time'] = processing_time
        result['timestamp'] = datetime.now().isoformat()
        
        return result

    async def _should_continue_on_error(self, agent_name: str, error_message: str) -> bool:
        """Determine if workflow should continue after an agent error."""
        # Critical agents that must succeed
        critical_agents = ['policy_agent', 'optimizer_agent']
        
        if agent_name in critical_agents:
            return False
            
        # For non-critical agents, continue with degraded functionality
        return True

    async def _generate_recommendations(self, workflow_id: str, 
                                      workflow_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate final recommendations based on workflow results."""
        
        # Extract key metrics from results
        optimization_result = workflow_results.get('optimizer_agent', {})
        simulation_result = workflow_results.get('simulator_agent', {})
        policy_result = workflow_results.get('policy_agent', {})
        
        recommendations = {
            'implementation_ready': True,
            'confidence_level': 'high',
            'expected_benefits': {
                'cost_savings': optimization_result.get('optimization_results', {}).get('cost_savings', 0),
                'time_reduction': optimization_result.get('optimization_results', {}).get('time_reduction_minutes', 0),
                'passenger_impact': 'minimized'
            },
            'risk_assessment': simulation_result.get('robustness_score', 0.8),
            'compliance_status': policy_result.get('compliance_score', 1.0),
            'next_steps': [
                'Review and approve recovery plan',
                'Coordinate with operational teams',
                'Monitor implementation progress',
                'Prepare contingency plans'
            ]
        }
        
        # Determine overall confidence
        avg_confidence = sum([
            result.get('confidence_score', 0.5) 
            for result in workflow_results.values() 
            if isinstance(result, dict)
        ]) / len(workflow_results)
        
        if avg_confidence > 0.85:
            recommendations['confidence_level'] = 'high'
        elif avg_confidence > 0.70:
            recommendations['confidence_level'] = 'medium'
        else:
            recommendations['confidence_level'] = 'low'
            recommendations['implementation_ready'] = False
            
        return recommendations

    async def _persist_production_outputs(self, disruption_data: Dict[str, Any], workflow_results: Dict[str, Any]):
        """
        Persist optimizer outputs into production tables (recovery plan, flights, crew assignments).
        """
        optimizer_result = workflow_results.get('optimizer_agent', {})
        recovery_plan = optimizer_result.get('recovery_plan')
        if not recovery_plan:
            logger.info("No recovery plan to persist; skipping production write")
            return

        plan_id = recovery_plan.get('plan_id') or str(uuid.uuid4())

        # Insert recovery plan
        plan_record = {
            'plan_id': plan_id,
            'disruption_id': recovery_plan.get('disruption_event_id') or disruption_data.get('event_id') or str(uuid.uuid4()),
            'disruption_type': recovery_plan.get('disruption_type') or disruption_data.get('type'),
            'disruption_severity': disruption_data.get('severity'),
            'affected_flights': recovery_plan.get('affected_resources', []),
            'affected_crew': [],
            'affected_aircraft': [],
            'affected_gates': [],
            'optimization_algorithm': 'heuristic',
            'optimization_objective': 'multi_objective',
            'solution_status': 'FEASIBLE' if recovery_plan.get('feasible') else 'INFEASIBLE',
            'objective_value': recovery_plan.get('total_cost'),
            'optimization_time': int(optimizer_result.get('processing_time', 0)),
            'cost_reduction': recovery_plan.get('total_cost'),
            'time_savings': recovery_plan.get('estimated_implementation_time'),
            'customer_impact_score': None,
            'compliance_score': None,
            'implementation_start': datetime.now(),
            'implementation_duration': recovery_plan.get('estimated_implementation_time'),
            'confidence_level': recovery_plan.get('confidence_score'),
            'alternative_plans': 0,
            'simulation_results': recovery_plan.get('resource_assignments'),
            'approval_status': 'PENDING',
            'approved_by': None,
            'approved_at': None,
            'created_at': datetime.now(),
            'created_by': 'optimizer_agent'
        }

        try:
            await db_manager.insert_recovery_plan(plan_record)
        except Exception as e:
            logger.error(f"Failed to persist recovery plan: {e}")
            return

        # Build production flights only for affected flights in this disruption
        affected_flights = set(disruption_data.get('affected_resources', [])) if isinstance(disruption_data.get('affected_resources'), list) else set()
        # also include any flight_ids referenced by crew assignments
        crew_assignments = recovery_plan.get('resource_assignments', {}).get('crew_optimization', {})
        crew_assignment_list = crew_assignments.get('assignments') if isinstance(crew_assignments, dict) else []
        assignment_flights = {a.get('flight_id') for a in crew_assignment_list if a.get('flight_id')}
        flight_filter_ids = affected_flights | assignment_flights

        try:
            # If we have explicit flight ids, filter transform by those; otherwise skip production write
            if flight_filter_ids:
                transform_flights = await db_manager.get_transform_data(
                    'flights',
                    filters={'flight_id': list(flight_filter_ids)[0]} if len(flight_filter_ids) == 1 else None,
                    limit=500
                )
                if len(flight_filter_ids) > 1:
                    # Manually filter if multiple ids (simple where clause above handles one)
                    transform_flights = [f for f in transform_flights if f.get('flight_id') in flight_filter_ids]
            else:
                transform_flights = []
        except Exception as e:
            logger.error(f"Failed to read transform flights for production load: {e}")
            transform_flights = []

        production_flights = []
        for f in transform_flights:
            prod = {
                'flight_id': f.get('flight_id'),
                'flight_number': f.get('flight_number'),
                'departure_airport': f.get('departure_airport'),
                'arrival_airport': f.get('arrival_airport'),
                'scheduled_departure': f.get('scheduled_departure'),
                'scheduled_arrival': f.get('scheduled_arrival'),
                'optimized_departure': f.get('estimated_departure'),
                'optimized_arrival': f.get('estimated_arrival'),
                'aircraft_id': f.get('aircraft_id'),
                'crew_assignments': crew_assignment_list or [],
                'gate_assignment': f.get('assigned_gate'),
                'route': f.get('route'),
                'flight_status': 'RECOVERY_PLANNED',
                'optimization_score': recovery_plan.get('confidence_score'),
                'cost_impact': recovery_plan.get('total_cost'),
                'passenger_impact': f.get('passenger_count'),
                'recovery_plan_id': plan_id,
                'compliance_verified': True,
                'created_at': datetime.now(),
                'updated_at': datetime.now(),
                'created_by': 'optimizer_agent'
            }
            if prod['flight_id'] and prod['flight_number'] and prod['flight_id'] in flight_filter_ids:
                production_flights.append(prod)

        if production_flights:
            try:
                await db_manager.insert_production_flights(production_flights)
            except Exception as e:
                logger.error(f"Failed to persist production flights: {e}")

        # Build production crew assignments if available
        production_assignments = []
        if crew_assignment_list and isinstance(crew_assignment_list, list):
            for assignment in crew_assignment_list:
                if not assignment.get('flight_id') or assignment.get('flight_id') not in flight_filter_ids:
                    continue
                production_assignments.append({
                    'crew_id': assignment.get('crew_id'),
                    'flight_id': assignment.get('flight_id'),
                    'role': assignment.get('role'),
                    'assignment_start': assignment.get('start_time') or datetime.now(),
                    'assignment_end': assignment.get('end_time') or datetime.now(),
                    'duty_time': assignment.get('duty_time'),
                    'rest_time': assignment.get('rest_time'),
                    'qualification_match': True,
                    'seniority_rank': assignment.get('seniority_rank'),
                    'cost_impact': assignment.get('cost') or recovery_plan.get('total_cost'),
                    'optimization_score': recovery_plan.get('confidence_score'),
                    'recovery_plan_id': plan_id,
                    'created_at': datetime.now(),
                    'created_by': 'optimizer_agent'
                })

        if production_assignments:
            try:
                await db_manager.insert_production_crew_assignments(production_assignments)
            except Exception as e:
                logger.error(f"Failed to persist production crew assignments: {e}")

    def _build_proposed_schedule(self, disruption_data: Dict[str, Any], optimization_result: Dict[str, Any]) -> Dict[str, Any]:
        """Construct a proposed recovery schedule using optimizer outputs and affected resources."""
        base = optimization_result.get('optimization_results', {}) or {}
        actions = base.get('recovery_actions', []) or []

        # If optimizer did not supply recovery_actions, synthesize a minimal schedule
        if not actions:
            affected = disruption_data.get('affected_resources') or []
            closed_terminals = set(disruption_data.get('closed_terminals') or [])
            description = (disruption_data.get('description') or '').lower()
            # Secondary guard: infer closures from description if not already set
            if not closed_terminals:
                if 'terminal 1' in description and 'clos' in description:
                    closed_terminals.add('T1')
                if 'terminal 2' in description and 'clos' in description:
                    closed_terminals.add('T2')
                if 'terminal 3' in description and 'clos' in description:
                    closed_terminals.add('T3')

            available_terminals = [t for t in ['T1', 'T2', 'T3'] if t not in closed_terminals] or ['T1', 'T2', 'T3']
            actions = []
            for idx, res in enumerate(affected[:5]):
                terminal = available_terminals[idx % len(available_terminals)]
                actions.append({
                    "flight": res,
                    "gate": f"{terminal}-G{(idx % 5) + 1}",
                    "crew": f"CRW-{idx+1:03d}",
                    "eta_minutes": 30 + idx * 5
                })

        return {
            "actions": actions,
            "notes": "Autogenerated schedule based on optimizer outputs and affected resources."
        }

    async def _add_recovery_plan_to_results(self, workflow_results: Dict[str, Any], disruption_data: Dict[str, Any]):
        """Augment optimizer results with a proposed schedule so recovery plans are actionable."""
        optimizer_result = workflow_results.get('optimizer_agent', {}) or {}
        # Attach proposed schedule
        proposed = self._build_proposed_schedule(disruption_data, optimizer_result)
        optimizer_result.setdefault('optimization_results', {})
        optimizer_result['optimization_results']['proposed_schedule'] = proposed
        workflow_results['optimizer_agent'] = optimizer_result

    def _augment_constraints(self, disruption_data: Dict[str, Any]) -> Dict[str, Any]:
        """Derive simple constraints (like closed terminals) from free-text description."""
        data = dict(disruption_data)  # shallow copy to avoid mutating caller
        desc = (data.get('description') or '').lower()
        closed = set(data.get('closed_terminals') or [])

        if 'terminal 1' in desc and 'clos' in desc:
            closed.add('T1')
        if 'terminal 2' in desc and 'clos' in desc:
            closed.add('T2')
        if 'terminal 3' in desc and 'clos' in desc:
            closed.add('T3')

        if closed:
            data['closed_terminals'] = sorted(closed)
        return data

    async def _handle_workflow_timeout(self, workflow_id: str):
        """Handle workflow that has exceeded timeout."""
        workflow_info = self.active_workflows.get(workflow_id)
        if workflow_info:
            logger.warning("Workflow timeout", workflow_id=workflow_id, 
                         state=workflow_info['state'].value)
            
            workflow_info['state'] = WorkflowState.ERROR
            workflow_info['errors'].append('Workflow timeout exceeded')
            
            # Attempt graceful shutdown of active agents
            # In full implementation, this would send cancellation signals

    async def _record_workflow_metrics(self, workflow_id: str, start_time: datetime):
        """Record performance metrics for the completed workflow."""
        workflow_info = self.active_workflows.get(workflow_id)
        if not workflow_info:
            return
            
        total_time = (datetime.now() - start_time).total_seconds()
        
        metrics = [
            {
                'metric_type': 'WORKFLOW_DURATION',
                'metric_category': 'SYSTEM',
                'metric_value': total_time,
                'metric_unit': 'seconds',
                'context_data': {
                    'workflow_id': workflow_id,
                    'disruption_type': workflow_info['disruption_type'],
                    'agents_count': len(workflow_info['agents_involved'])
                }
            },
            {
                'metric_type': 'AGENT_COUNT',
                'metric_category': 'WORKFLOW',
                'metric_value': len(workflow_info['agents_involved']),
                'metric_unit': 'count',
                'context_data': {
                    'workflow_id': workflow_id,
                    'agents': workflow_info['agents_involved']
                }
            }
        ]
        
        for metric in metrics:
            await db_manager.record_performance_metric(metric)

    async def simulate_disruption_scenario(self, scenario_type: str) -> Dict[str, Any]:
        """
        Simulate a complete disruption scenario for testing.
        
        Args:
            scenario_type: Type of disruption to simulate
            
        Returns:
            Complete workflow execution results
        """
        scenarios = {
            'weather_disruption': {
                'type': 'weather',
                'severity': 'high',
                'affected_resources': ['flights', 'gates'],
                'time_sensitivity': 'high',
                'description': 'Severe thunderstorms causing widespread delays'
            },
            'crew_shortage': {
                'type': 'crew',
                'severity': 'medium',
                'affected_resources': ['crew', 'flights'],
                'time_sensitivity': 'medium',
                'description': 'Multiple crew members called in sick'
            },
            'aircraft_maintenance': {
                'type': 'aircraft',
                'severity': 'medium',
                'affected_resources': ['aircraft', 'flights'],
                'time_sensitivity': 'low',
                'description': 'Unscheduled maintenance required on aircraft'
            }
        }
        
        if scenario_type not in scenarios:
            raise ValueError(f"Unknown scenario type: {scenario_type}")
            
        scenario_data = scenarios[scenario_type]
        
        logger.info("Starting scenario simulation", scenario=scenario_type)
        
        # Process the disruption scenario
        result = await self.process_disruption(scenario_data)
        
        logger.info("Scenario simulation completed", scenario=scenario_type, 
                   status=result['status'])
        
        return result

    async def get_system_status(self) -> Dict[str, Any]:
        """Get current system status and health information."""
        
        # Get database health
        db_health = await db_manager.health_check()
        
        # Calculate agent health metrics
        healthy_agents = sum(1 for info in self.agent_registry.values() 
                           if (datetime.now() - info['last_heartbeat']).seconds < 300)
        
        status = {
            'system_status': 'operational' if db_health['overall_status'] == 'healthy' else 'degraded',
            'orchestrator_id': self.agent_id,
            'database_health': db_health,
            'agents': {
                'total_registered': len(self.agent_registry),
                'healthy_agents': healthy_agents,
                'agent_details': self.agent_registry
            },
            'active_workflows': len(self.active_workflows),
            'workflow_details': {
                workflow_id: {
                    'state': info['state'].value,
                    'duration': (datetime.now() - info['start_time']).total_seconds(),
                    'agents_involved': len(info['agents_involved'])
                }
                for workflow_id, info in self.active_workflows.items()
            },
            'timestamp': datetime.now().isoformat()
        }
        
        return status

# Main execution for testing and demonstration
async def main():
    """Main function for testing the orchestrator agent."""
    
    # Initialize orchestrator
    orchestrator = OrchestratorAgent()
    
    # Start system
    startup_success = await orchestrator.start_system()
    if not startup_success:
        print("Failed to start system")
        return
        
    print("Multi-Agent AI Recovery System Started Successfully")
    print("=" * 60)
    
    try:
        # Run scenario simulations
        scenarios = ['weather_disruption', 'crew_shortage', 'aircraft_maintenance']
        
        for scenario in scenarios:
            print(f"\n📊 Running Scenario: {scenario.replace('_', ' ').title()}")
            print("-" * 40)
            
            result = await orchestrator.simulate_disruption_scenario(scenario)
            
            print(f"Status: {result['status']}")
            print(f"Processing Time: {result['processing_time']:.2f} seconds")
            
            if result['status'] == 'completed':
                recommendations = result.get('recommendations', {})
                print(f"Confidence Level: {recommendations.get('confidence_level', 'unknown')}")
                print(f"Implementation Ready: {recommendations.get('implementation_ready', False)}")
                
                benefits = recommendations.get('expected_benefits', {})
                if benefits:
                    print(f"Expected Cost Savings: ${benefits.get('cost_savings', 0):,.2f}")
                    print(f"Time Reduction: {benefits.get('time_reduction', 0)} minutes")
            else:
                print(f"Error: {result.get('error', 'Unknown error')}")
                
        # Show system status
        print(f"\n🔧 System Status")
        print("-" * 40)
        status = await orchestrator.get_system_status()
        print(f"Overall Status: {status['system_status']}")
        print(f"Registered Agents: {status['agents']['total_registered']}")
        print(f"Healthy Agents: {status['agents']['healthy_agents']}")
        print(f"Database Status: {status['database_health']['overall_status']}")
        
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down system...")
        
    finally:
        # Cleanup
        await db_manager.close_connections()
        print("System shutdown complete")

if __name__ == "__main__":
    import sys

    parser = argparse.ArgumentParser(description="Orchestrator Agent CLI")
    parser.add_argument("--simulate", action="store_true", help="Run a disruption simulation")
    parser.add_argument(
        "--scenario",
        default="weather_disruption",
        help="Scenario type to simulate (e.g., weather_disruption, crew_shortage, aircraft_maintenance)",
    )
    args = parser.parse_args()

    if args.simulate:
        scenario = args.scenario

        async def run_simulation():
            orchestrator = OrchestratorAgent()
            await orchestrator.start_system()
            result = await orchestrator.simulate_disruption_scenario(scenario)
            print(json.dumps(result, indent=2, default=str))
            await db_manager.close_connections()

        asyncio.run(run_simulation())
    else:
        asyncio.run(main())
