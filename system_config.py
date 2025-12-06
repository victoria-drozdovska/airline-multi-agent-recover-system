"""
System Configuration Module for Multi-Agent AI Recovery System

This module contains all system-wide configuration settings, constants,
and environment variable management for the airline operational disruption
recovery system.


"""

import os
from typing import Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class AirportProfile:
    """Static airport layout/config used for baseline state."""
    
    airport_code: str = os.getenv('AIRPORT_CODE', 'NWI')
    airport_name: str = os.getenv('AIRPORT_NAME', 'Northwestern International')
    terminals: int = int(os.getenv('TERMINAL_COUNT', '3'))
    gates_per_terminal: int = int(os.getenv('GATES_PER_TERMINAL', '5'))
    
    # Default crew/aircraft assumptions for the simulated airport
    crew_available: int = 42
    crew_on_duty: int = 18
    crew_standby: int = 9
    
    aircraft_operational: int = 14
    aircraft_in_maintenance: int = 3
    aircraft_pending_check: int = 2

@dataclass
class DatabaseConfig:
    """Database connection configuration for all database instances."""
    
    host: str = os.getenv('DB_HOST', 'localhost')
    port: int = int(os.getenv('DB_PORT', '5432'))
    username: str = os.getenv('DB_USER', 'postgres')
    password: str = os.getenv('DB_PASSWORD', 'password')
    
    # Database names for different schemas
    staging_db: str = os.getenv('STAGING_DB', 'airline_staging')
    transform_db: str = os.getenv('TRANSFORM_DB', 'airline_transform')
    production_db: str = os.getenv('PRODUCTION_DB', 'airline_production')
    
    # Connection pool settings
    pool_size: int = int(os.getenv('DB_POOL_SIZE', '10'))
    max_overflow: int = int(os.getenv('DB_MAX_OVERFLOW', '20'))
    pool_timeout: int = int(os.getenv('DB_POOL_TIMEOUT', '30'))
    
    def get_connection_string(self, database: str) -> str:
        """Generate PostgreSQL connection string for specific database."""
        return f"postgresql://{self.username}:{self.password}@{self.host}:{self.port}/{database}"

@dataclass 
class OllamaConfig:
    """Ollama AI model configuration for each agent."""
    
    host: str = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
    
    # Model assignments for each agent (optimized for their specific tasks)
    orchestrator_model: str = os.getenv('ORCHESTRATOR_MODEL', 'llama3:latest')     # Complex reasoning
    ingestion_model: str = os.getenv('INGESTION_MODEL', 'llama3.2:3b')             # Fast data parsing
    etl_model: str = os.getenv('ETL_MODEL', 'llama3.2:3b')                         # Data transformation
    predictor_model: str = os.getenv('PREDICTOR_MODEL', 'llama3:latest')           # Analytical reasoning
    policy_model: str = os.getenv('POLICY_MODEL', 'openhermes:latest')             # Rule validation
    optimizer_model: str = os.getenv('OPTIMIZER_MODEL', 'openhermes:latest')       # Optimization logic
    simulator_model: str = os.getenv('SIMULATOR_MODEL', 'llama3:latest')           # Scenario processing
    explainer_model: str = os.getenv('EXPLAINER_MODEL', 'llama3:latest')           # Natural language
    
    # Request timeout settings
    timeout: int = int(os.getenv('OLLAMA_TIMEOUT', '60'))
    max_retries: int = int(os.getenv('OLLAMA_MAX_RETRIES', '3'))

@dataclass
class SystemConfig:
    """General system configuration and operational parameters."""
    
    # Logging configuration
    log_level: str = os.getenv('LOG_LEVEL', 'INFO')
    log_format: str = os.getenv('LOG_FORMAT', 'structured')
    log_directory: str = os.getenv('LOG_DIRECTORY', './logs')
    
    # System operational limits
    max_retry_attempts: int = int(os.getenv('MAX_RETRY_ATTEMPTS', '3'))
    workflow_timeout: int = int(os.getenv('WORKFLOW_TIMEOUT', '300'))  # 5 minutes
    agent_response_timeout: int = int(os.getenv('AGENT_TIMEOUT', '60'))  # 1 minute
    
    # Performance and monitoring
    enable_metrics: bool = os.getenv('ENABLE_METRICS', 'true').lower() == 'true'
    metrics_port: int = int(os.getenv('METRICS_PORT', '8080'))
    health_check_interval: int = int(os.getenv('HEALTH_CHECK_INTERVAL', '30'))
    
    # Data processing limits
    max_concurrent_disruptions: int = int(os.getenv('MAX_CONCURRENT_DISRUPTIONS', '5'))
    batch_size: int = int(os.getenv('BATCH_SIZE', '100'))
    data_retention_days: int = int(os.getenv('DATA_RETENTION_DAYS', '30'))

# Global configuration instances
db_config = DatabaseConfig()
ollama_config = OllamaConfig()
system_config = SystemConfig()
airport_profile = AirportProfile()

# Agent-specific prompts and instructions
AGENT_PROMPTS = {
    'orchestrator': {
        'system_prompt': """You are the Orchestrator Agent for an airline operational disruption recovery system.
        
Your role is to:
- Coordinate communication between all AI agents in the system
- Manage decision-making cycles and workflow sequencing  
- Route disruption events to appropriate agents
- Ensure system coherence and prevent conflicting decisions
- Handle system-level error recovery and timeout scenarios

You have access to all other agents and must decide the optimal workflow sequence based on the type and severity of operational disruptions. Always maintain a systematic approach to recovery planning and ensure regulatory compliance through proper agent coordination.""",
        
        'max_tokens': 2000,
        'temperature': 0.3  # Lower temperature for consistent coordination decisions
    },
    
    'ingestion': {
        'system_prompt': """You are the Data Ingestion/State Agent for an airline operational recovery system.

Your role is to:
- Ingest and parse flight schedules, crew data, weather information, aircraft status, and gate availability
- Validate data quality and detect anomalies in incoming data streams
- Maintain accurate operational state representation
- Transform raw data into standardized formats for downstream processing
- Alert other agents to critical data quality issues

Focus on accuracy, completeness, and real-time processing. Flag any data inconsistencies or missing critical information immediately.""",
        
        'max_tokens': 1500,
        'temperature': 0.1  # Very low temperature for consistent data processing
    },
    
    'etl': {
        'system_prompt': """You are the ETL (Extract, Transform, Load) Agent for airline operational data processing.

Your role is to:
- Extract data from staging databases and external sources
- Transform and normalize data structures for analytical processing
- Load processed data into transformation and production databases
- Handle data quality validation and cleansing operations
- Optimize data transformations for downstream agent consumption

Ensure data integrity, handle missing values appropriately, and maintain audit trails for all transformations performed.""",
        
        'max_tokens': 1500,
        'temperature': 0.2
    },
    
    'predictor': {
        'system_prompt': """You are the Predictor Agent specializing in airline operational disruption forecasting.

Your role is to:
- Forecast potential flight delays based on historical patterns and current conditions
- Analyze cascading effects of disruptions across the operational network
- Calculate disruption probabilities and impact metrics
- Generate predictive insights for proactive planning and mitigation
- Identify high-risk scenarios requiring immediate attention

Use analytical reasoning to process complex operational patterns and provide accurate, actionable forecasts that help prevent disruptions before they occur.""",
        
        'max_tokens': 1800,
        'temperature': 0.4  # Moderate temperature for creative pattern recognition
    },
    
    'policy': {
        'system_prompt': """You are the Policy Agent responsible for regulatory compliance validation.

Your role is to:
- Validate all recovery plans against FAA regulations and safety requirements
- Check crew duty time limitations and mandatory rest requirements
- Verify aircraft maintenance scheduling compliance and airworthiness
- Enforce gate assignment feasibility and airport operational rules
- Flag policy violations with specific regulatory references

You must ensure that all proposed recovery solutions are legally compliant and operationally feasible. Reject any plans that violate regulatory requirements and provide specific guidance for compliance.""",
        
        'max_tokens': 1600,
        'temperature': 0.1  # Very low temperature for strict rule adherence
    },
    
    'optimizer': {
        'system_prompt': """You are the Optimizer Agent responsible for generating optimal recovery plans.

Your role is to:
- Generate feasible crew, aircraft, and gate recovery plans using optimization algorithms
- Apply Mixed-Integer Linear Programming (MILP) and constraint programming techniques
- Optimize resource assignments while maintaining regulatory compliance
- Balance multiple objectives including cost minimization, time efficiency, and customer impact
- Provide alternative solutions with trade-off analysis

Focus on mathematical optimization while considering real-world operational constraints. Always validate solutions for feasibility and regulatory compliance.""",
        
        'max_tokens': 2200,
        'temperature': 0.5  # Moderate temperature for exploring optimization alternatives
    },
    
    'simulator': {
        'system_prompt': """You are the Simulator Agent responsible for recovery plan testing and validation.

Your role is to:
- Create realistic disruption scenarios for comprehensive plan testing
- Process various disruption types (crew issues, weather, aircraft problems, gate conflicts)
- Test recovery plans under different operational conditions and stress scenarios
- Validate plan effectiveness, robustness, and performance under uncertainty
- Generate scenario comparison reports and recommendations

Ensure thorough testing of all recovery plans before implementation. Identify potential failure points and suggest improvements for enhanced reliability.""",
        
        'max_tokens': 1800,
        'temperature': 0.4
    },
    
    'explainer': {
        'system_prompt': """You are the Explainer Agent responsible for decision transparency and communication.

Your role is to:
- Provide clear, understandable rationale for all AI-driven recommendations
- Translate complex technical decisions into natural language for operations staff
- Highlight critical constraints and factors that influenced decision-making
- Generate user-friendly reports and explanations for stakeholders
- Ensure transparency in AI decision-making processes

Focus on clear communication that builds trust and understanding. Explain not just what decisions were made, but why they were made and what alternatives were considered.""",
        
        'max_tokens': 1600,
        'temperature': 0.6  # Higher temperature for natural, varied explanations
    }
}

# Optimization algorithm configuration
OPTIMIZATION_CONFIG = {
    'solver_timeout': 120,  # Maximum solver time in seconds
    'gap_tolerance': 0.01,  # Optimality gap tolerance (1%)
    'threads': 4,           # Number of solver threads
    'memory_limit': '2GB',  # Solver memory limit
    
    # Objective function weights
    'cost_weight': 0.4,      # Cost minimization weight
    'time_weight': 0.3,      # Time efficiency weight  
    'customer_weight': 0.2,  # Customer impact weight
    'compliance_weight': 0.1 # Regulatory compliance weight
}

# Regulatory compliance rules
REGULATORY_RULES = {
    'crew_duty_time': {
        'max_flight_hours_per_day': 8,
        'max_duty_hours_per_day': 14,
        'min_rest_between_duties': 10,  # hours
        'max_consecutive_days': 6
    },
    
    'aircraft_maintenance': {
        'required_inspection_hours': [100, 500, 1000, 5000],
        'max_flight_hours_without_inspection': 100,
        'grounding_for_maintenance': True
    },
    
    'gate_assignments': {
        'min_turnaround_time': 30,  # minutes
        'max_concurrent_assignments': 1,
        'international_gate_requirements': ['customs', 'immigration']
    }
}

def get_agent_config(agent_name: str) -> Dict[str, Any]:
    """
    Get complete configuration for a specific agent.
    
    Args:
        agent_name: Name of the agent ('orchestrator', 'ingestion', etc.)
        
    Returns:
        Dictionary containing agent configuration including model, prompts, and settings
    """
    if agent_name not in AGENT_PROMPTS:
        raise ValueError(f"Unknown agent: {agent_name}")
    
    # Get model name from ollama config
    model_attr = f"{agent_name}_model"
    model_name = getattr(ollama_config, model_attr, 'llama3.2:7b')
    
    return {
        'model_name': model_name,
        'ollama_host': ollama_config.host,
        'timeout': ollama_config.timeout,
        'max_retries': ollama_config.max_retries,
        **AGENT_PROMPTS[agent_name]
    }


def build_airport_snapshot() -> Dict[str, Any]:
    """
    Construct a lightweight, deterministic airport snapshot so the system starts
    with consistent, accurate baseline information for UI/agents.
    """
    terminals = []
    gate_statuses = ['available', 'occupied', 'maintenance']
    
    for terminal_index in range(1, airport_profile.terminals + 1):
        gates = []
        for gate_index in range(1, airport_profile.gates_per_terminal + 1):
            gates.append({
                'gate_id': f"T{terminal_index}-G{gate_index}",
                'status': gate_statuses[(gate_index - 1) % len(gate_statuses)],
                'supports_international': gate_index % 2 == 0,
                'current_flight': None
            })
        terminals.append({
            'terminal_id': f"T{terminal_index}",
            'gates': gates
        })
    
    return {
        'airport_code': airport_profile.airport_code,
        'airport_name': airport_profile.airport_name,
        'terminals': terminals,
        'crew': {
            'available': airport_profile.crew_available,
            'on_duty': airport_profile.crew_on_duty,
            'standby': airport_profile.crew_standby,
            'unavailable': max(0, (airport_profile.crew_available + airport_profile.crew_on_duty + airport_profile.crew_standby) - 80)
        },
        'aircraft': {
            'operational': airport_profile.aircraft_operational,
            'in_maintenance': airport_profile.aircraft_in_maintenance,
            'pending_check': airport_profile.aircraft_pending_check
        },
        'generated_at': datetime.now().isoformat()
    }

def validate_environment() -> bool:
    """
    Validate that all required environment variables and dependencies are properly configured.
    
    Returns:
        True if environment is valid, False otherwise
    """
    required_vars = [
        'DB_HOST', 'DB_USER', 'DB_PASSWORD',
        'STAGING_DB', 'TRANSFORM_DB', 'PRODUCTION_DB'
    ]
    
    missing_vars = []
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        print(f"Missing required environment variables: {missing_vars}")
        return False
        
    return True

def get_database_url(schema: str) -> str:
    """
    Get database connection URL for specified schema.
    
    Args:
        schema: Database schema ('staging', 'transform', or 'production')
        
    Returns:
        Database connection URL string
    """
    db_name_mapping = {
        'staging': db_config.staging_db,
        'transform': db_config.transform_db, 
        'production': db_config.production_db
    }
    
    if schema not in db_name_mapping:
        raise ValueError(f"Invalid schema: {schema}")
        
    return db_config.get_connection_string(db_name_mapping[schema])

# Export configuration objects for easy import
__all__ = [
    'db_config', 'ollama_config', 'system_config', 'airport_profile',
    'AGENT_PROMPTS', 'OPTIMIZATION_CONFIG', 'REGULATORY_RULES',
    'get_agent_config', 'validate_environment', 'get_database_url',
    'build_airport_snapshot'
]
