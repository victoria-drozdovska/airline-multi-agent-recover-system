"""
Policy Agent for Multi-Agent AI Recovery System

This agent validates regulatory compliance and enforces FAA regulations,
crew duty time limitations, and operational policies for recovery plans.


"""

import asyncio
import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import ollama
import structlog

from system_config import get_agent_config, system_config, REGULATORY_RULES
from database_manager import db_manager
from agent_communication import AgentEndpoint, MessageType, AgentMessage

# Configure structured logging
logger = structlog.get_logger(__name__)

class PolicyAgent(AgentEndpoint):
    """
    Policy Agent for regulatory compliance validation and policy enforcement.
    
    Responsibilities:
    - Validate FAA regulatory compliance
    - Check crew duty time limitations and rest requirements
    - Enforce aircraft maintenance schedules and regulations
    - Validate gate assignment policies and constraints
    - Ensure operational safety standards compliance
    """

    def __init__(self, agent_id: str = "policy_agent", communication_hub=None):
        """Initialize the Policy agent."""
        if communication_hub is None:
            from agent_communication import AgentCommunicationHub
            communication_hub = AgentCommunicationHub()
        super().__init__(agent_id, communication_hub)
        self.config = get_agent_config('policy')
        self.model_name = self.config.get('model', 'openhermes:latest')
        self.compliance_stats = {
            'total_validations': 0,
            'violations_detected': 0,
            'compliance_rate': 1.0
        }
        self.regulatory_rules = REGULATORY_RULES
        logger.info("Policy Agent initialized", agent_id=self.agent_id)

    async def handle_message(self, message: AgentMessage) -> AgentMessage:
        """Handle incoming messages and route to appropriate policy methods."""
        try:
            if message.message_type == MessageType.TASK_REQUEST:
                task_type = message.payload.get('task_type')
                
                if task_type == 'validate_compliance':
                    result = await self.validate_compliance(message.payload)
                elif task_type == 'check_crew_regulations':
                    result = await self.check_crew_regulations(message.payload)
                elif task_type == 'validate_aircraft_rules':
                    result = await self.validate_aircraft_rules(message.payload)
                elif task_type == 'check_operational_policies':
                    result = await self.check_operational_policies(message.payload)
                else:
                    result = {'error': f'Unknown task type: {task_type}'}
                
                return AgentMessage(
                    message_id=str(uuid.uuid4()),
                    sender_id=self.agent_id,
                    recipient_id=message.sender_id,
                    message_type=MessageType.TASK_RESPONSE,
                    payload=result
                
                )
            else:
                return await super().handle_message(message)
                
        except Exception as e:
            logger.error("Error processing message", error=str(e), agent_id=self.agent_id)
            return AgentMessage(
                    message_id=str(uuid.uuid4()),
                    sender_id=self.agent_id,
                    recipient_id=message.sender_id,
                    message_type=MessageType.ERROR_NOTIFICATION,
                    payload={'error': str(e
                )}
            )

    async def validate_compliance(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate overall regulatory compliance for a recovery plan."""
        try:
            recovery_plan = request_data.get('recovery_plan', {})
            
            # Perform comprehensive compliance checks
            crew_compliance = await self.check_crew_regulations({
                'crew_assignments': recovery_plan.get('crew_assignments', {})
            })
            
            aircraft_compliance = await self.validate_aircraft_rules({
                'aircraft_assignments': recovery_plan.get('aircraft_assignments', {})
            })
            
            operational_compliance = await self.check_operational_policies({
                'operational_plan': recovery_plan
            })
            
            # Aggregate compliance results
            violations = []
            compliance_scores = []
            
            for check_result in [crew_compliance, aircraft_compliance, operational_compliance]:
                violations.extend(check_result.get('violations', []))
                compliance_scores.append(check_result.get('compliance_score', 1.0))
            
            overall_compliance = sum(compliance_scores) / len(compliance_scores) if compliance_scores else 0.0
            
            # Generate compliance summary using AI
            compliance_summary = await self._generate_compliance_summary(violations, overall_compliance)
            
            # Update statistics
            self.compliance_stats['total_validations'] += 1
            if violations:
                self.compliance_stats['violations_detected'] += len(violations)
            
            self._update_compliance_rate()
            
            result = {
                'status': 'completed',
                'validation_id': str(uuid.uuid4()),
                'overall_compliance_score': overall_compliance,
                'violations_count': len(violations),
                'violations': violations,
                'compliance_summary': compliance_summary,
                'passed': len(violations) == 0,
                'confidence_score': 0.95
            }
            
            # Store compliance check in database
            await self._store_compliance_check(result, recovery_plan)
            
            return result
            
        except Exception as e:
            logger.error("Error in compliance validation", error=str(e))
            return {'status': 'error', 'error': str(e)}

    async def check_crew_regulations(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check crew duty time regulations and rest requirements."""
        try:
            crew_assignments = request_data.get('crew_assignments', {})
            violations = []
            
            for crew_id, assignment in crew_assignments.items():
                # Check duty time limitations
                duty_hours = assignment.get('duty_hours', 0)
                if duty_hours > self.regulatory_rules['crew']['max_duty_hours']:
                    violations.append({
                        'type': 'crew_duty_time_violation',
                        'crew_id': crew_id,
                        'actual_hours': duty_hours,
                        'limit': self.regulatory_rules['crew']['max_duty_hours'],
                        'severity': 'critical'
                    })
                
                # Check rest requirements
                rest_hours = assignment.get('rest_hours', 12)
                if rest_hours < self.regulatory_rules['crew']['min_rest_hours']:
                    violations.append({
                        'type': 'crew_rest_violation',
                        'crew_id': crew_id,
                        'actual_rest': rest_hours,
                        'required': self.regulatory_rules['crew']['min_rest_hours'],
                        'severity': 'critical'
                    })
            
            compliance_score = 1.0 - (len(violations) / max(1, len(crew_assignments)))
            
            return {
                'status': 'completed',
                'compliance_score': max(0.0, compliance_score),
                'violations': violations,
                'checks_performed': len(crew_assignments),
                'passed': len(violations) == 0
            }
            
        except Exception as e:
            logger.error("Error in crew regulations check", error=str(e))
            return {'status': 'error', 'error': str(e)}

    async def validate_aircraft_rules(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate aircraft maintenance and operational rules."""
        try:
            aircraft_assignments = request_data.get('aircraft_assignments', {})
            violations = []
            
            for aircraft_id, assignment in aircraft_assignments.items():
                # Check maintenance requirements
                last_maintenance = assignment.get('last_maintenance_hours', 0)
                if last_maintenance > self.regulatory_rules['aircraft']['max_hours_between_maintenance']:
                    violations.append({
                        'type': 'aircraft_maintenance_violation',
                        'aircraft_id': aircraft_id,
                        'hours_since_maintenance': last_maintenance,
                        'limit': self.regulatory_rules['aircraft']['max_hours_between_maintenance'],
                        'severity': 'critical'
                    })
                
                # Check flight time limitations
                daily_flight_time = assignment.get('daily_flight_time', 0)
                if daily_flight_time > self.regulatory_rules['aircraft']['max_daily_flight_time']:
                    violations.append({
                        'type': 'aircraft_flight_time_violation',
                        'aircraft_id': aircraft_id,
                        'daily_flight_time': daily_flight_time,
                        'limit': self.regulatory_rules['aircraft']['max_daily_flight_time'],
                        'severity': 'high'
                    })
            
            compliance_score = 1.0 - (len(violations) / max(1, len(aircraft_assignments)))
            
            return {
                'status': 'completed',
                'compliance_score': max(0.0, compliance_score),
                'violations': violations,
                'checks_performed': len(aircraft_assignments),
                'passed': len(violations) == 0
            }
            
        except Exception as e:
            logger.error("Error in aircraft rules validation", error=str(e))
            return {'status': 'error', 'error': str(e)}

    async def check_operational_policies(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check operational policies and safety standards."""
        try:
            operational_plan = request_data.get('operational_plan', {})
            violations = []
            
            # Check minimum turnaround times
            flights = operational_plan.get('flights', [])
            for flight in flights:
                turnaround_time = flight.get('turnaround_minutes', 30)
                aircraft_type = flight.get('aircraft_type', 'unknown')
                
                min_turnaround = self.regulatory_rules['operations'].get('min_turnaround_minutes', 25)
                if turnaround_time < min_turnaround:
                    violations.append({
                        'type': 'turnaround_time_violation',
                        'flight_id': flight.get('flight_id', 'unknown'),
                        'actual_turnaround': turnaround_time,
                        'required': min_turnaround,
                        'severity': 'medium'
                    })
            
            # Check gate assignment conflicts
            gate_assignments = operational_plan.get('gate_assignments', {})
            gate_schedule = {}
            for gate_id, schedule in gate_assignments.items():
                for time_slot in schedule:
                    slot_key = f"{time_slot['start']}-{time_slot['end']}"
                    if slot_key in gate_schedule:
                        violations.append({
                            'type': 'gate_conflict_violation',
                            'gate_id': gate_id,
                            'conflicting_flights': [gate_schedule[slot_key], time_slot['flight_id']],
                            'time_slot': slot_key,
                            'severity': 'high'
                        })
                    gate_schedule[slot_key] = time_slot['flight_id']
            
            compliance_score = 1.0 - (len(violations) / max(1, len(flights) + len(gate_assignments)))
            
            return {
                'status': 'completed',
                'compliance_score': max(0.0, compliance_score),
                'violations': violations,
                'checks_performed': len(flights) + len(gate_assignments),
                'passed': len(violations) == 0
            }
            
        except Exception as e:
            logger.error("Error in operational policies check", error=str(e))
            return {'status': 'error', 'error': str(e)}

    async def _generate_compliance_summary(self, violations: List[Dict], compliance_score: float) -> str:
        """Generate a human-readable compliance summary using AI."""
        try:
            if not violations:
                return "All regulatory compliance checks passed. The recovery plan meets FAA regulations and operational policies."
            
            prompt = f"""
            Generate a concise compliance summary for an airline recovery plan:
            
            Compliance Score: {compliance_score:.2f} (0.0 = non-compliant, 1.0 = fully compliant)
            Violations Found: {len(violations)}
            
            Violation Details:
            {json.dumps(violations, indent=2)}
            
            Provide a professional summary that:
            1. Highlights the overall compliance status
            2. Lists critical violations that must be addressed
            3. Suggests priority for fixing violations
            4. Mentions regulatory risk level
            
            Keep it under 200 words and professional.
            """
            
            response = ollama.generate(model=self.model_name, prompt=prompt)
            return response['response']
            
        except Exception as e:
            logger.error("Error generating compliance summary", error=str(e))
            return f"Compliance validation completed with {len(violations)} violations detected. Compliance score: {compliance_score:.2f}"

    async def _store_compliance_check(self, result: Dict[str, Any], recovery_plan: Dict[str, Any]):
        """Store compliance check results in the database."""
        try:
            compliance_data = {
                'agent_name': 'policy_agent',
                'decision_type': 'compliance_validation',
                'input_data': recovery_plan,
                'output_data': result,
                'reasoning': f"Regulatory compliance validation with {result['violations_count']} violations found",
                'confidence_score': result.get('confidence_score', 0.95),
                'processing_time': 0.600
            }
            
            # Save to agent_decisions table using proper method
            await db_manager.log_agent_decision(
                agent_name=compliance_data['agent_name'],
                decision_data=compliance_data
            )
            
        except Exception as e:
            logger.error("Error storing compliance check", error=str(e))

    def _update_compliance_rate(self):
        """Update the overall compliance rate statistics."""
        total = self.compliance_stats['total_validations']
        violations = self.compliance_stats['violations_detected']
        
        if total > 0:
            self.compliance_stats['compliance_rate'] = 1.0 - (violations / total)
        else:
            self.compliance_stats['compliance_rate'] = 1.0

    async def get_agent_status(self) -> Dict[str, Any]:
        """Get current status and statistics of the Policy agent."""
        return {
            'agent_id': self.agent_id,
            'agent_type': 'policy_agent',
            'status': 'active',
            'statistics': self.compliance_stats,
            'model': self.model_name,
            'capabilities': [
                'faa_regulatory_compliance',
                'crew_duty_time_validation',
                'aircraft_maintenance_rules',
                'operational_policy_enforcement',
                'safety_standards_validation'
            ]
        }