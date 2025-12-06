# Multi-Agent AI Recovery System for Airline Operations

## Overview

This is a comprehensive multi-agent AI system designed for airline operational disruption management. The system implements the architecture defined in the provided system diagram, featuring autonomous agents that collaborate through defined interfaces to handle data ingestion, ETL operations, and production database management.

## System Architecture

The system follows a modular, agent-based architecture with the following components:

### Core Agents

1. **Orchestrator Agent** - Central coordinator managing workflow and decision routing
2. **Data Ingestion/State Agent** - Handles data parsing and state management  
3. **ETL Agent** - Performs extract, transform, load operations
4. **Predictor Agent** - Impact analysis and delay calculations
5. **Policy Agent** - Regulatory compliance validation
6. **Optimizer Agent** - Resource assignment optimization using MILP/CP-SAT
7. **Simulator Agent** - Recovery plan testing and scenario generation
8. **Explainer Agent** - Translates decisions to natural language

### Database Schema

- **Staging Database** - Raw ingested data
- **Transformation Database** - Processed ETL data  
- **Production Database** - Final operational data

### AI Integration

Each agent utilizes Ollama for local AI model hosting with role-specific model assignments:
- Smaller models (3B-7B) for data processing and ETL parsing
- Larger models (11B-70B) for reasoning, optimization, and orchestration

## Installation and Setup

### Prerequisites

- Python 3.8+
- PostgreSQL 13+
- Ollama (for local AI model hosting)
- 8GB+ RAM recommended
- 4+ CPU cores for optimal performance

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Setup Ollama

```bash
# Install Ollama (visit https://ollama.com for platform-specific instructions)
# Pull required models
ollama pull llama3.2:3b #ETL/data processing
ollama pull llama3:latest #general reasoning
ollama pull openhermes:latest #optimization/strategy

```

### Step 3: Database Setup

```bash
# Create PostgreSQL databases
createdb airline_staging
createdb airline_transform  
createdb airline_production
# Confirm database creation 
\l

# Run schema initialization
python database_manager.py --init-schemas
```

### Step 4: Configuration

Create a `.env` file:

```bash
# Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_USER=your_username
DB_PASSWORD=your_password
STAGING_DB=airline_staging
TRANSFORM_DB=airline_transform
PRODUCTION_DB=airline_production

# Ollama Configuration
OLLAMA_HOST=http://localhost:11434
ORCHESTRATOR_MODEL=llama3:latest         # main coordinator / general reasoning
INGESTION_MODEL=llama3.2:3b              # ingestion & parsing
ETL_MODEL=llama3.2:3b                    # data transformation
PREDICTOR_MODEL=llama3:latest            # analytical inference
POLICY_MODEL=openhermes:latest           # decision-making / heuristic policies
OPTIMIZER_MODEL=openhermes:latest        # optimization & strategy
SIMULATOR_MODEL=llama3:latest            # scenario reasoning
EXPLAINER_MODEL=llama3:latest            # explanation / reporting

# System Configuration
LOG_LEVEL=INFO
MAX_RETRY_ATTEMPTS=3
WORKFLOW_TIMEOUT=300
```

### Step 5: Seed a Lightweight Day-of-Ops Baseline (for local runs)

Use the included seed (split across multiple files to mimic separate operational sources) to preload flights, crew, aircraft, gates, and weather so scenarios start from a realistic state:

```bash
# Ingest the seed directory (staging) and trigger ETL transforms
python data_ingestion_agent.py --load-seed data/seed_sources
```

## Running the System

### Authentication & Security

The system features enterprise-grade authentication to secure access to the operational dashboard and administrative functions.

#### Default Credentials
- **Username**: `admin`
- **Password**: `AirlineRecovery2025!`

#### Security Features
- **Session Management**: Secure token-based authentication with 1-hour sessions
- **Password Hashing**: SHA-256 with salt protection
- **Failed Attempt Protection**: Account lockout after 5 failed attempts
- **IP Blocking**: Automatic IP blocking for suspicious activity
- **Role-Based Access**: Admin and user role separation

#### First Access
1. Start the system: `python web_ui.py`
2. Open your browser to: `http://localhost:8000`
3. An authentication modal will appear automatically
4. Enter the credentials above to access the dashboard

> **Production Note**: Change the default password immediately in production environments. Update the password in `auth_manager.py` or use environment variables for enhanced security.

### run all agents with UI
```bash
python web_ui.py
```
#### Access UI via terminal
```bash
open http://localhost:8000
```

### Start All Agents backend

```bash
# Start the complete system
python orchestrator_agent.py
```

### Individual Agent Testing

```bash
# Test data ingestion
python data_ingestion_agent.py --test

# Test ETL processing
python etl_agent.py --test

# Test optimization
python optimizer_agent.py --test
```

## Agent Responsibilities

### Orchestrator Agent
- **Role**: System coordinator and workflow manager
- **Model**: llama3.2:11b (large model for complex reasoning)
- **Functions**:
  - Coordinate communication between all agents
  - Manage decision-making cycles and workflow sequencing
  - Route disruption events to appropriate agents
  - Handle system-level error recovery

### Data Ingestion/State Agent  
- **Role**: Data collection and state management
- **Model**: llama3.2:3b (efficient for data parsing)
- **Functions**:
  - Ingest flight schedules, crew data, weather, aircraft status
  - Parse and validate incoming data streams
  - Maintain current operational state
  - Detect data quality issues and anomalies

### ETL Agent
- **Role**: Data transformation and processing  
- **Model**: llama3.2:7b (balanced for processing tasks)
- **Functions**:
  - Extract data from staging database
  - Transform and normalize data structures
  - Load processed data to transformation database
  - Handle data quality validation and cleansing

### Predictor Agent
- **Role**: Disruption forecasting and impact analysis
- **Model**: llama3.2:7b (good for analytical reasoning)
- **Functions**:
  - Forecast potential flight delays based on patterns
  - Analyze disruption cascading effects
  - Calculate probability and impact metrics
  - Generate predictive insights for proactive planning

### Policy Agent  
- **Role**: Regulatory compliance validation
- **Model**: llama3.2:7b (regulatory knowledge processing)
- **Functions**:
  - Validate FAA regulatory compliance
  - Check crew time and rest requirements  
  - Verify aircraft maintenance scheduling
  - Enforce gate assignment feasibility rules

### Optimizer Agent
- **Role**: Resource optimization and recovery planning
- **Model**: llama3.2:11b (complex optimization reasoning)
- **Functions**:
  - Generate optimal crew, aircraft, and gate recovery plans
  - Apply Mixed-Integer Linear Programming (MILP) algorithms
  - Optimize resource assignments under constraints
  - Balance multiple objectives (cost, time, compliance)

### Simulator Agent
- **Role**: Recovery plan testing and validation
- **Model**: llama3.2:7b (scenario processing)
- **Functions**:
  - Create realistic disruption scenarios for testing
  - Process various disruption types (crew, weather, aircraft, gates)
  - Test recovery plans under different conditions
  - Validate plan effectiveness and robustness

### Explainer Agent
- **Role**: Decision transparency and communication
- **Model**: llama3.2:7b (natural language generation)
- **Functions**:
  - Provide clear rationale for AI recommendations
  - Highlight critical constraints influencing decisions
  - Translate technical decisions to natural language
  - Generate user-friendly reports and explanations

## Data Flow

1. **Data Ingestion**: Raw operational data flows into staging database
2. **ETL Processing**: Data transformed and loaded into transformation database
3. **Analysis**: Predictor and Policy agents analyze transformed data
4. **Optimization**: Optimizer agent generates recovery plans
5. **Simulation**: Simulator tests and validates plans
6. **Production**: Validated data loaded into production database
7. **Explanation**: Explainer agent provides decision rationale

## Sample Data and Testing

The system includes comprehensive sample data for testing:

- **Flight Schedules**: Route information, times, aircraft assignments
- **Crew Data**: Qualifications, hours, availability, regulatory constraints
- **Weather Data**: Conditions, forecasts, disruption probabilities  
- **Aircraft Status**: Availability, maintenance schedules, mechanical issues
- **Gate Availability**: Terminal constraints, scheduling conflicts

### Running End-to-End Simulation

#### choose a scenario
```bash
python orchestrator_agent.py --simulate weather_disruption
python orchestrator_agent.py --simulate crew_shortage
python orchestrator_agent.py --simulate aircraft_maintenance
```

#### (If parser updated) Alternative named-flag form:
```bash
python orchestrator_agent.py --simulate --scenario=weather_disruption
python orchestrator_agent.py --simulate --scenario=crew_shortage
python orchestrator_agent.py --simulate --scenario=aircraft_maintenance
```

## Logging and Monitoring

The system provides comprehensive logging at multiple levels:

- **System Level**: Overall workflow and agent coordination
- **Agent Level**: Individual agent decisions and processing
- **Data Level**: Data quality, transformations, and validations
- **Error Level**: Exception handling and recovery attempts

Logs are structured and include:
- Timestamp and log level
- Agent identification  
- Processing context
- Performance metrics
- Decision rationale

## Database Schemas

### Staging Schema
```sql
-- Raw flight data
CREATE TABLE staging_flights (
    flight_id VARCHAR(10),
    departure_time TIMESTAMP,
    arrival_time TIMESTAMP, 
    aircraft_id VARCHAR(10),
    crew_ids TEXT[],
    gate_id VARCHAR(10),
    status VARCHAR(20),
    ingested_at TIMESTAMP DEFAULT NOW()
);

-- Raw crew data  
CREATE TABLE staging_crew (
    crew_id VARCHAR(10),
    name VARCHAR(100),
    qualifications TEXT[],
    hours_worked INTEGER,
    last_rest TIMESTAMP,
    status VARCHAR(20),
    ingested_at TIMESTAMP DEFAULT NOW()
);
```

### Production Schema
```sql
-- Optimized flight schedules
CREATE TABLE production_flights (
    flight_id VARCHAR(10) PRIMARY KEY,
    departure_time TIMESTAMP NOT NULL,
    arrival_time TIMESTAMP NOT NULL,
    aircraft_id VARCHAR(10) NOT NULL,
    crew_ids TEXT[] NOT NULL,
    gate_id VARCHAR(10) NOT NULL,
    status VARCHAR(20) NOT NULL,
    recovery_plan_id UUID,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Recovery plans
CREATE TABLE recovery_plans (
    plan_id UUID PRIMARY KEY,
    disruption_type VARCHAR(50),
    affected_flights TEXT[],
    optimization_results JSONB,
    cost_impact DECIMAL(10,2),
    implementation_time INTEGER,
    confidence_score DECIMAL(3,2),
    created_by VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);
```

## Performance Metrics

The system tracks key performance indicators:

- **Response Time**: Agent processing and overall workflow duration
- **Accuracy**: Prediction and optimization success rates
- **Compliance**: Regulatory adherence percentage  
- **Cost Impact**: Financial optimization achieved
- **System Availability**: Uptime and error rates

## Security and Compliance

- **Data Encryption**: All database connections use TLS encryption
- **Access Control**: Role-based permissions for agent operations
- **Audit Logging**: Complete audit trail of all system decisions
- **Regulatory Compliance**: Built-in FAA and union regulation validation
- **Privacy Protection**: Simulated data only, no real passenger information

## Troubleshooting

### Common Issues

1. **Ollama Connection Failed**
   ```bash
   # Check if Ollama is running
   ollama list
   # Restart Ollama service if needed
   ```

2. **Database Connection Error**
   ```bash
   # Verify PostgreSQL is running
   pg_isready -h localhost -p 5432
   # Check credentials in .env file
   ```

3. **Agent Communication Timeout**  
   ```bash
   # Check system resources and increase timeout values
   # Review logs for specific agent errors
   ```

4. **Memory Issues**
   ```bash
   # Monitor system memory usage
   # Consider using smaller Ollama models for resource-constrained environments
   ```

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/agent-enhancement`)
3. Commit changes (`git commit -am 'Add new agent capability'`)
4. Push to branch (`git push origin feature/agent-enhancement`)
5. Create Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For questions and support:
- Review system logs in the `/logs` directory
- Check agent-specific documentation in source files
- Verify Ollama model availability and performance
- Ensure database schemas are properly initialized

## Acknowledgments

- Northwestern University 
- Ollama community for local AI model hosting
- SQLAlchemy and PostgreSQL communities
- OR-Tools for optimization algorithms
