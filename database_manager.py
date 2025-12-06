"""
Database Manager for Multi-Agent AI Recovery System

This module handles all database operations including schema creation,
connection management, and data access layer functionality for the
airline operational disruption recovery system.


"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from contextlib import asynccontextmanager
import uuid
import json
import re
from sqlalchemy import create_engine, text, bindparam
from sqlalchemy.dialects.postgresql import JSONB

from system_config import db_config, get_database_url, system_config

# Configure logging
logging.basicConfig(level=getattr(logging, system_config.log_level))
logger = logging.getLogger(__name__)

# SQLAlchemy base class for ORM models (kept for potential ORM usage)
Base = declarative_base()


class DatabaseManager:
    """
    Central database management class handling connections, schemas,
    and data operations across all database instances (staging, transform, production).
    """

    def __init__(self):
        """Initialize database manager with connection pools for all schemas."""
        self.engines: Dict[str, Any] = {}
        self.async_engines: Dict[str, Any] = {}
        self.session_makers: Dict[str, Any] = {}
        self.async_session_makers: Dict[str, Any] = {}

        # Initialize connections for all schemas
        self._setup_connections()

    def _setup_connections(self):
        """Setup database connections and session makers for all schemas."""
        schemas = ['staging', 'transform', 'production']

        for schema in schemas:
            try:
                # Synchronous connections
                connection_url = get_database_url(schema)
                self.engines[schema] = create_engine(
                    connection_url,
                    pool_size=db_config.pool_size,
                    max_overflow=db_config.max_overflow,
                    pool_timeout=db_config.pool_timeout,
                    echo=False  # Set to True for SQL query logging
                )

                # Asynchronous connections (SQLAlchemy + asyncpg)
                async_connection_url = connection_url.replace('postgresql://', 'postgresql+asyncpg://')
                self.async_engines[schema] = create_async_engine(
                    async_connection_url,
                    pool_size=db_config.pool_size,
                    max_overflow=db_config.max_overflow
                )

                # Session makers
                self.session_makers[schema] = sessionmaker(bind=self.engines[schema])
                self.async_session_makers[schema] = async_sessionmaker(
                    bind=self.async_engines[schema],
                    class_=AsyncSession,
                    expire_on_commit=False
                )

                logger.info(f"Database connection established for {schema} schema")

            except Exception as e:
                logger.error(f"Failed to setup connection for {schema} schema: {e}")
                raise

    async def init_schemas(self):
        """Initialize database schemas and create all tables."""
        logger.info("Initializing database schemas...")

        try:
            await self._create_staging_schema()
            await self._create_transform_schema()
            await self._create_production_schema()
            # 👇 Add this line
            await self._apply_post_deploy_migrations()
            logger.info("All database schemas initialized successfully")
        except Exception as e:
            logger.error(f"Schema initialization failed: {e}")
            raise

    async def _create_staging_schema(self):
        """Create staging database schema for raw data ingestion."""
        schema_sql = """
        -- Staging schema for raw ingested data

        -- Raw flight schedule data
        CREATE TABLE IF NOT EXISTS staging_flights (
            id SERIAL PRIMARY KEY,
            flight_id VARCHAR(10) NOT NULL,
            flight_number VARCHAR(10) NOT NULL,
            departure_airport VARCHAR(4) NOT NULL,
            arrival_airport VARCHAR(4) NOT NULL,
            scheduled_departure TIMESTAMP NOT NULL,
            scheduled_arrival TIMESTAMP NOT NULL,
            aircraft_id VARCHAR(10),
            aircraft_type VARCHAR(50),
            route VARCHAR(50),
            flight_status VARCHAR(20) DEFAULT 'SCHEDULED',
            passenger_count INTEGER DEFAULT 0,
            raw_data JSONB,
            ingested_at TIMESTAMP DEFAULT NOW(),
            ingested_by VARCHAR(50) DEFAULT 'ingestion_agent'
        );

        -- Raw crew data
        CREATE TABLE IF NOT EXISTS staging_crew (
            id SERIAL PRIMARY KEY,
            crew_id VARCHAR(10) NOT NULL,
            employee_id VARCHAR(20) NOT NULL,
            name VARCHAR(100) NOT NULL,
            role VARCHAR(30) NOT NULL,
            qualifications TEXT[],
            base_airport VARCHAR(4) NOT NULL,
            hours_worked INTEGER DEFAULT 0,
            hours_worked_today INTEGER DEFAULT 0,
            duty_start TIMESTAMP,
            last_rest TIMESTAMP,
            status VARCHAR(20) DEFAULT 'AVAILABLE',
            seniority INTEGER,
            raw_data JSONB,
            ingested_at TIMESTAMP DEFAULT NOW(),
            ingested_by VARCHAR(50) DEFAULT 'ingestion_agent'
        );

        -- Raw weather data
        CREATE TABLE IF NOT EXISTS staging_weather (
            id SERIAL PRIMARY KEY,
            airport_code VARCHAR(4) NOT NULL,
            observation_time TIMESTAMP NOT NULL,
            conditions VARCHAR(50),
            temperature INTEGER,
            wind_speed INTEGER,
            wind_direction INTEGER,
            visibility DECIMAL(4,2),
            precipitation DECIMAL(4,2),
            impact_level VARCHAR(20) DEFAULT 'LOW',
            weather_alerts TEXT[],
            forecast_data JSONB,
            raw_data JSONB,
            ingested_at TIMESTAMP DEFAULT NOW(),
            ingested_by VARCHAR(50) DEFAULT 'ingestion_agent'
        );

        -- Raw aircraft data
        CREATE TABLE IF NOT EXISTS staging_aircraft (
            id SERIAL PRIMARY KEY,
            aircraft_id VARCHAR(10) NOT NULL,
            registration VARCHAR(10) NOT NULL,
            aircraft_type VARCHAR(20) NOT NULL,
            status VARCHAR(30) DEFAULT 'OPERATIONAL',
            location VARCHAR(4),
            maintenance_due TIMESTAMP,
            flight_hours INTEGER DEFAULT 0,
            cycles INTEGER DEFAULT 0,
            last_maintenance TIMESTAMP,
            maintenance_type VARCHAR(50),
            availability_start TIMESTAMP,
            availability_end TIMESTAMP,
            raw_data JSONB,
            ingested_at TIMESTAMP DEFAULT NOW(),
            ingested_by VARCHAR(50) DEFAULT 'ingestion_agent'
        );

        -- Raw gate data
        CREATE TABLE IF NOT EXISTS staging_gates (
            id SERIAL PRIMARY KEY,
            gate_id VARCHAR(10) NOT NULL,
            airport_code VARCHAR(4) NOT NULL,
            terminal VARCHAR(5),
            gate_type VARCHAR(20),
            capacity INTEGER,
            equipment TEXT[],
            status VARCHAR(20) DEFAULT 'AVAILABLE',
            assigned_flight VARCHAR(10),
            assignment_start TIMESTAMP,
            assignment_end TIMESTAMP,
            raw_data JSONB,
            ingested_at TIMESTAMP DEFAULT NOW(),
            ingested_by VARCHAR(50) DEFAULT 'ingestion_agent'
        );

        -- Create indexes for performance
        CREATE INDEX IF NOT EXISTS idx_staging_flights_flight_id ON staging_flights(flight_id);
        CREATE INDEX IF NOT EXISTS idx_staging_flights_departure ON staging_flights(scheduled_departure);
        CREATE INDEX IF NOT EXISTS idx_staging_crew_crew_id ON staging_crew(crew_id);
        CREATE INDEX IF NOT EXISTS idx_staging_crew_status ON staging_crew(status);
        CREATE INDEX IF NOT EXISTS idx_staging_weather_airport ON staging_weather(airport_code, observation_time);
        CREATE INDEX IF NOT EXISTS idx_staging_aircraft_id ON staging_aircraft(aircraft_id);
        CREATE INDEX IF NOT EXISTS idx_staging_gates_airport ON staging_gates(airport_code, gate_id);
        """

        await self._execute_schema_sql('staging', schema_sql)

    async def _apply_post_deploy_migrations(self):
        """
        One-time lightweight migrations to reconcile old vs new column types.
        - Ensure agent_decisions.reasoning is TEXT (not JSON/JSONB).
        - Ensure transform tables carry metadata columns used by ETL inserts.
        Safe to run repeatedly.
        """
        try:
            async with self.get_async_session('production') as session:
                # Check current type of agent_decisions.reasoning
                check_sql = text("""
                    SELECT data_type
                    FROM information_schema.columns
                    WHERE table_name = 'agent_decisions'
                      AND column_name = 'reasoning'
                    LIMIT 1
                """)
                result = await session.execute(check_sql)
                row = result.first()
                current_type = row[0] if row else None

                if current_type in ('json', 'jsonb'):
                    logger.info("Migrating agent_decisions.reasoning from %s to TEXT...", current_type)
                    alter_sql = text("""
                        ALTER TABLE agent_decisions
                        ALTER COLUMN reasoning TYPE text
                        USING reasoning::text
                    """)
                    await session.execute(alter_sql)
                    await session.commit()
                    logger.info("Migration complete: agent_decisions.reasoning is now TEXT.")
                else:
                    logger.info(
                        "No migration needed for agent_decisions.reasoning (current type: %s).",
                        current_type
                    )

        except Exception as e:
            logger.error(f"Post-deploy migration failed: {e}")
            raise
        try:
            transform_migrations = {
                "transform_flights": [
                    ("raw_data", "JSONB"),
                    ("ingested_at", "TIMESTAMP"),
                    ("ingested_by", "VARCHAR(50)"),
                    ("ai_delay_risk", "VARCHAR(20)"),
                    ("ai_confidence", "DECIMAL(4,2)"),
                    ("ai_enhanced_at", "TIMESTAMP"),
                    ("transformed_at", "TIMESTAMP DEFAULT NOW()"),
                    ("transformed_by", "VARCHAR(50) DEFAULT 'etl_agent'")
                ],
                "transform_crew": [
                    ("hours_worked", "INTEGER DEFAULT 0"),
                    ("raw_data", "JSONB"),
                    ("ingested_at", "TIMESTAMP"),
                    ("ingested_by", "VARCHAR(50)"),
                    ("availability_score", "DECIMAL(6,3)"),
                    ("certification_status", "VARCHAR(30)"),
                    ("ai_enhanced_at", "TIMESTAMP"),
                    ("transformed_at", "TIMESTAMP DEFAULT NOW()"),
                    ("transformed_by", "VARCHAR(50) DEFAULT 'etl_agent'")
                ],
                "transform_weather": [
                    ("forecast_data", "JSONB"),
                    ("raw_data", "JSONB"),
                    ("ingested_at", "TIMESTAMP"),
                    ("ingested_by", "VARCHAR(50)"),
                    ("impact_score", "DECIMAL(4,2)"),
                    ("ai_operational_impact", "VARCHAR(50)"),
                    ("ai_recommendation", "VARCHAR(200)"),
                    ("ai_enhanced_at", "TIMESTAMP"),
                    ("transformed_at", "TIMESTAMP DEFAULT NOW()"),
                    ("transformed_by", "VARCHAR(50) DEFAULT 'etl_agent'")
                ],
                "transform_aircraft": [
                    ("location", "VARCHAR(4)"),
                    ("maintenance_due", "TIMESTAMP"),
                    ("flight_hours", "INTEGER"),
                    ("cycles", "INTEGER"),
                    ("last_maintenance", "TIMESTAMP"),
                    ("maintenance_type", "VARCHAR(50)"),
                    ("availability_start", "TIMESTAMP"),
                    ("availability_end", "TIMESTAMP"),
                    ("raw_data", "JSONB"),
                    ("ingested_at", "TIMESTAMP"),
                    ("ingested_by", "VARCHAR(50)"),
                    ("maintenance_urgency", "DECIMAL(5,2)"),
                    ("utilization_score", "DECIMAL(5,2)"),
                    ("ai_enhanced_at", "TIMESTAMP"),
                    ("transformed_at", "TIMESTAMP DEFAULT NOW()"),
                    ("transformed_by", "VARCHAR(50) DEFAULT 'etl_agent'")
                ],
                "transform_gates": [
                    ("turnaround_efficiency", "DECIMAL(3,2)"),
                    ("raw_data", "JSONB"),
                    ("ingested_at", "TIMESTAMP"),
                    ("ingested_by", "VARCHAR(50)"),
                    ("ai_enhanced_at", "TIMESTAMP"),
                    ("transformed_at", "TIMESTAMP DEFAULT NOW()"),
                    ("transformed_by", "VARCHAR(50) DEFAULT 'etl_agent'")
                ]
            }

            async with self.get_async_session('transform') as session:
                for table, columns in transform_migrations.items():
                    for column, definition in columns:
                        alter_sql = text(
                            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {definition}"
                        )
                        await session.execute(alter_sql)
                await session.commit()
                logger.info("Transform schema metadata migration complete.")

        except Exception as e:
            logger.error(f"Transform schema migration failed: {e}")
            raise



    async def _create_transform_schema(self):
        """Create transformation database schema for ETL processed data."""
        schema_sql = """
        -- Transformation schema for ETL processed data

        -- Processed flight data with enrichment
        CREATE TABLE IF NOT EXISTS transform_flights (
            id SERIAL PRIMARY KEY,
            flight_id VARCHAR(10) NOT NULL UNIQUE,
            flight_number VARCHAR(10) NOT NULL,
            departure_airport VARCHAR(4) NOT NULL,
            arrival_airport VARCHAR(4) NOT NULL,
            scheduled_departure TIMESTAMP NOT NULL,
            scheduled_arrival TIMESTAMP NOT NULL,
            estimated_departure TIMESTAMP,
            estimated_arrival TIMESTAMP,
            aircraft_id VARCHAR(10),
            assigned_crew TEXT[],
            assigned_gate VARCHAR(10),
            route VARCHAR(50),
            flight_duration INTEGER,
            distance INTEGER,
            flight_status VARCHAR(20) DEFAULT 'SCHEDULED',
            delay_minutes INTEGER DEFAULT 0,
            delay_reason VARCHAR(100),
            passenger_count INTEGER,
            aircraft_type VARCHAR(20),
            fuel_required INTEGER,
            weather_impact VARCHAR(20),
            compliance_status VARCHAR(20) DEFAULT 'COMPLIANT',
            processed_at TIMESTAMP DEFAULT NOW(),
            processed_by VARCHAR(50) DEFAULT 'etl_agent',
            raw_data JSONB,
            ingested_at TIMESTAMP,
            ingested_by VARCHAR(50),
            ai_delay_risk VARCHAR(20),
            ai_confidence DECIMAL(4,2),
            ai_enhanced_at TIMESTAMP,
            transformed_at TIMESTAMP DEFAULT NOW(),
            transformed_by VARCHAR(50) DEFAULT 'etl_agent'
        );

        -- Processed crew data with qualifications and availability
        CREATE TABLE IF NOT EXISTS transform_crew (
            id SERIAL PRIMARY KEY,
            crew_id VARCHAR(10) NOT NULL UNIQUE,
            employee_id VARCHAR(20) NOT NULL,
            name VARCHAR(100) NOT NULL,
            role VARCHAR(30) NOT NULL,
            qualifications TEXT[],
            certifications TEXT[],
            base_airport VARCHAR(4) NOT NULL,
            seniority INTEGER,
            hours_worked INTEGER DEFAULT 0,
            hours_worked_today INTEGER DEFAULT 0,
            hours_worked_week INTEGER DEFAULT 0,
            hours_worked_month INTEGER DEFAULT 0,
            duty_start TIMESTAMP,
            duty_end TIMESTAMP,
            last_rest TIMESTAMP,
            next_required_rest TIMESTAMP,
            status VARCHAR(20) DEFAULT 'AVAILABLE',
            current_location VARCHAR(4),
            assigned_flights TEXT[],
            languages TEXT[],
            medical_status VARCHAR(20) DEFAULT 'CURRENT',
            training_status VARCHAR(20) DEFAULT 'CURRENT',
            certification_status VARCHAR(30),
            availability_score DECIMAL(6,3),
            compliance_status VARCHAR(20) DEFAULT 'COMPLIANT',
            raw_data JSONB,
            ingested_at TIMESTAMP,
            ingested_by VARCHAR(50),
            processed_at TIMESTAMP DEFAULT NOW(),
            processed_by VARCHAR(50) DEFAULT 'etl_agent',
            ai_enhanced_at TIMESTAMP,
            transformed_at TIMESTAMP DEFAULT NOW(),
            transformed_by VARCHAR(50) DEFAULT 'etl_agent'
        );

        -- Processed weather data with impact analysis
        CREATE TABLE IF NOT EXISTS transform_weather (
            id SERIAL PRIMARY KEY,
            airport_code VARCHAR(4) NOT NULL,
            observation_time TIMESTAMP NOT NULL,
            conditions VARCHAR(50),
            temperature INTEGER,
            wind_speed INTEGER,
            wind_direction INTEGER,
            visibility DECIMAL(4,2),
            precipitation DECIMAL(4,2),
            impact_score DECIMAL(4,2),
            weather_alerts TEXT[],
            impact_level VARCHAR(20),
            affected_operations TEXT[],
            delay_probability DECIMAL(3,2),
            closure_probability DECIMAL(3,2),
            forecast_data JSONB,
            forecast_next_6h JSONB,
            forecast_next_24h JSONB,
            ai_operational_impact VARCHAR(50),
            ai_recommendation VARCHAR(200),
            raw_data JSONB,
            ingested_at TIMESTAMP,
            ingested_by VARCHAR(50),
            processed_at TIMESTAMP DEFAULT NOW(),
            processed_by VARCHAR(50) DEFAULT 'etl_agent',
            ai_enhanced_at TIMESTAMP,
            transformed_at TIMESTAMP DEFAULT NOW(),
            transformed_by VARCHAR(50) DEFAULT 'etl_agent',
            UNIQUE(airport_code, observation_time)
        );

        -- Processed aircraft data with maintenance tracking
        CREATE TABLE IF NOT EXISTS transform_aircraft (
            id SERIAL PRIMARY KEY,
            aircraft_id VARCHAR(10) NOT NULL UNIQUE,
            registration VARCHAR(10) NOT NULL,
            aircraft_type VARCHAR(20) NOT NULL,
            manufacturer VARCHAR(30),
            model VARCHAR(30),
            seat_count INTEGER,
            cargo_capacity INTEGER,
            fuel_capacity INTEGER,
            max_range INTEGER,
            status VARCHAR(30) DEFAULT 'OPERATIONAL',
            location VARCHAR(4),
            current_location VARCHAR(4),
            maintenance_due TIMESTAMP,
            flight_hours INTEGER,
            cycles INTEGER,
            last_maintenance TIMESTAMP,
            maintenance_type VARCHAR(50),
            availability_start TIMESTAMP,
            availability_end TIMESTAMP,
            flight_hours_total INTEGER DEFAULT 0,
            flight_hours_since_maintenance INTEGER DEFAULT 0,
            cycles_total INTEGER DEFAULT 0,
            cycles_since_maintenance INTEGER DEFAULT 0,
            last_maintenance_date TIMESTAMP,
            last_maintenance_type VARCHAR(50),
            next_maintenance_due TIMESTAMP,
            next_maintenance_type VARCHAR(50),
            maintenance_hours_required INTEGER DEFAULT 0,
            availability_start TIMESTAMP,
            availability_end TIMESTAMP,
            assigned_routes TEXT[],
            fuel_level DECIMAL(5,2),
            maintenance_urgency DECIMAL(5,2),
            utilization_score DECIMAL(5,2),
            compliance_status VARCHAR(20) DEFAULT 'COMPLIANT',
            raw_data JSONB,
            ingested_at TIMESTAMP,
            ingested_by VARCHAR(50),
            processed_at TIMESTAMP DEFAULT NOW(),
            processed_by VARCHAR(50) DEFAULT 'etl_agent',
            ai_enhanced_at TIMESTAMP,
            transformed_at TIMESTAMP DEFAULT NOW(),
            transformed_by VARCHAR(50) DEFAULT 'etl_agent'
        );

        -- Processed gate data with assignment optimization
        CREATE TABLE IF NOT EXISTS transform_gates (
            id SERIAL PRIMARY KEY,
            gate_id VARCHAR(10) NOT NULL,
            airport_code VARCHAR(4) NOT NULL,
            terminal VARCHAR(5),
            concourse VARCHAR(5),
            gate_type VARCHAR(20),
            capacity INTEGER,
            jetbridge BOOLEAN DEFAULT false,
            ground_power BOOLEAN DEFAULT false,
            aircraft_types TEXT[],
            equipment TEXT[],
            status VARCHAR(20) DEFAULT 'AVAILABLE',
            assigned_flight VARCHAR(10),
            assignment_start TIMESTAMP,
            assignment_end TIMESTAMP,
            turnaround_time INTEGER,
            utilization_rate DECIMAL(3,2),
            turnaround_efficiency DECIMAL(3,2),
            maintenance_required BOOLEAN DEFAULT false,
            accessibility BOOLEAN DEFAULT true,
            raw_data JSONB,
            ingested_at TIMESTAMP,
            ingested_by VARCHAR(50),
            processed_at TIMESTAMP DEFAULT NOW(),
            processed_by VARCHAR(50) DEFAULT 'etl_agent',
            ai_enhanced_at TIMESTAMP,
            transformed_at TIMESTAMP DEFAULT NOW(),
            transformed_by VARCHAR(50) DEFAULT 'etl_agent',
            UNIQUE(airport_code, gate_id)
        );

        -- Create indexes for performance
        CREATE INDEX IF NOT EXISTS idx_transform_flights_departure ON transform_flights(scheduled_departure);
        CREATE INDEX IF NOT EXISTS idx_transform_flights_status ON transform_flights(flight_status);
        CREATE INDEX IF NOT EXISTS idx_transform_crew_status ON transform_crew(status);
        CREATE INDEX IF NOT EXISTS idx_transform_crew_base ON transform_crew(base_airport);
        CREATE INDEX IF NOT EXISTS idx_transform_weather_impact ON transform_weather(airport_code, impact_level);
        CREATE INDEX IF NOT EXISTS idx_transform_aircraft_status ON transform_aircraft(status);
        CREATE INDEX IF NOT EXISTS idx_transform_gates_available ON transform_gates(airport_code, status);
        """

        await self._execute_schema_sql('transform', schema_sql)

    async def _create_production_schema(self):
        """Create production database schema for optimized recovery plans."""
        schema_sql = """
        -- Production schema for optimized recovery plans and operational data

        -- Final optimized flight schedules
        CREATE TABLE IF NOT EXISTS production_flights (
            id SERIAL PRIMARY KEY,
            flight_id VARCHAR(10) NOT NULL UNIQUE,
            flight_number VARCHAR(10) NOT NULL,
            departure_airport VARCHAR(4) NOT NULL,
            arrival_airport VARCHAR(4) NOT NULL,
            scheduled_departure TIMESTAMP NOT NULL,
            scheduled_arrival TIMESTAMP NOT NULL,
            optimized_departure TIMESTAMP,
            optimized_arrival TIMESTAMP,
            aircraft_id VARCHAR(10) NOT NULL,
            crew_assignments JSONB NOT NULL,
            gate_assignment VARCHAR(10),
            route VARCHAR(50),
            flight_status VARCHAR(20) DEFAULT 'SCHEDULED',
            optimization_score DECIMAL(5,2),
            cost_impact DECIMAL(10,2),
            passenger_impact INTEGER DEFAULT 0,
            recovery_plan_id UUID,
            compliance_verified BOOLEAN DEFAULT true,
            created_at TIMESTAMP DEFAULT NOW(),
            updated_at TIMESTAMP DEFAULT NOW(),
            created_by VARCHAR(50) DEFAULT 'optimizer_agent'
        );

        -- Optimized crew assignments
        CREATE TABLE IF NOT EXISTS production_crew_assignments (
            id SERIAL PRIMARY KEY,
            assignment_id UUID DEFAULT gen_random_uuid(),
            crew_id VARCHAR(10) NOT NULL,
            flight_id VARCHAR(10) NOT NULL,
            role VARCHAR(30) NOT NULL,
            assignment_start TIMESTAMP NOT NULL,
            assignment_end TIMESTAMP NOT NULL,
            duty_time INTEGER,
            rest_time INTEGER,
            qualification_match BOOLEAN DEFAULT true,
            seniority_rank INTEGER,
            cost_impact DECIMAL(8,2),
            optimization_score DECIMAL(5,2),
            recovery_plan_id UUID,
            created_at TIMESTAMP DEFAULT NOW(),
            created_by VARCHAR(50) DEFAULT 'optimizer_agent',
            FOREIGN KEY (flight_id) REFERENCES production_flights(flight_id)
        );

        -- Recovery plans and optimization results
        CREATE TABLE IF NOT EXISTS recovery_plans (
            plan_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            disruption_id VARCHAR(50) NOT NULL,
            disruption_type VARCHAR(50) NOT NULL,
            disruption_severity VARCHAR(20) NOT NULL,
            affected_flights TEXT[] NOT NULL,
            affected_crew TEXT[],
            affected_aircraft TEXT[],
            affected_gates TEXT[],
            optimization_algorithm VARCHAR(50),
            optimization_objective VARCHAR(50),
            solution_status VARCHAR(20),
            objective_value DECIMAL(12,2),
            optimization_time INTEGER,
            cost_reduction DECIMAL(10,2),
            time_savings INTEGER,
            customer_impact_score DECIMAL(5,2),
            compliance_score DECIMAL(3,2),
            implementation_start TIMESTAMP,
            implementation_duration INTEGER,
            confidence_level DECIMAL(3,2),
            alternative_plans INTEGER DEFAULT 0,
            simulation_results JSONB,
            approval_status VARCHAR(20) DEFAULT 'PENDING',
            approved_by VARCHAR(50),
            approved_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT NOW(),
            created_by VARCHAR(50) DEFAULT 'optimizer_agent'
        );

        -- Disruption events and tracking
        CREATE TABLE IF NOT EXISTS disruption_events (
            event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            disruption_type VARCHAR(50) NOT NULL,
            severity_level VARCHAR(20) NOT NULL,
            source_system VARCHAR(50),
            event_time TIMESTAMP NOT NULL,
            detection_time TIMESTAMP DEFAULT NOW(),
            resolution_time TIMESTAMP,
            affected_resources JSONB,
            impact_analysis JSONB,
            root_cause VARCHAR(200),
            corrective_actions JSONB,
            lessons_learned TEXT,
            recovery_plan_id UUID,
            status VARCHAR(20) DEFAULT 'ACTIVE',
            created_at TIMESTAMP DEFAULT NOW(),
            updated_at TIMESTAMP DEFAULT NOW(),
            created_by VARCHAR(50) DEFAULT 'predictor_agent'
        );

        -- Agent decision logs and audit trail
        CREATE TABLE IF NOT EXISTS agent_decisions (
            decision_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            agent_name VARCHAR(50) NOT NULL,
            decision_type VARCHAR(50),
            workflow_id UUID,
            input_data JSONB,
            output_data JSONB,
            processing_time DECIMAL(10,6),
            confidence_score DECIMAL(3,2),
            model_used VARCHAR(50),
            reasoning TEXT,
            validation_results JSONB,
            parent_workflow_id UUID,
            recovery_plan_id UUID,
            created_at TIMESTAMP DEFAULT NOW(),
            created_by VARCHAR(50) NOT NULL
        );

        -- System performance metrics
        CREATE TABLE IF NOT EXISTS performance_metrics (
            metric_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            metric_type VARCHAR(50) NOT NULL,
            metric_category VARCHAR(50) NOT NULL,
            entity_name VARCHAR(50),
            metric_value DECIMAL(12,4) NOT NULL,
            metric_unit VARCHAR(20),
            measurement_time TIMESTAMP NOT NULL,
            context_data JSONB,
            recovery_plan_id UUID,
            created_at TIMESTAMP DEFAULT NOW()
        );

        -- Create indexes for performance and queries
        CREATE INDEX IF NOT EXISTS idx_production_flights_departure ON production_flights(scheduled_departure);
        CREATE INDEX IF NOT EXISTS idx_production_flights_recovery ON production_flights(recovery_plan_id);
        CREATE INDEX IF NOT EXISTS idx_crew_assignments_crew ON production_crew_assignments(crew_id);
        CREATE INDEX IF NOT EXISTS idx_crew_assignments_flight ON production_crew_assignments(flight_id);
        CREATE INDEX IF NOT EXISTS idx_recovery_plans_type ON recovery_plans(disruption_type);
        CREATE INDEX IF NOT EXISTS idx_recovery_plans_status ON recovery_plans(approval_status);
        CREATE INDEX IF NOT EXISTS idx_disruption_events_type ON disruption_events(disruption_type, event_time);
        CREATE INDEX IF NOT EXISTS idx_agent_decisions_agent ON agent_decisions(agent_name, created_at);
        CREATE INDEX IF NOT EXISTS idx_performance_metrics_type ON performance_metrics(metric_type, measurement_time);
        """

        await self._execute_schema_sql('production', schema_sql)

    async def _execute_schema_sql(self, schema: str, sql: str):
        """Execute SQL schema creation commands for specified schema."""
        try:
            async with self.async_engines[schema].begin() as conn:
                # Remove SQL comment lines that start with --
                cleaned = "\n".join(
                    line for line in sql.splitlines()
                    if not line.strip().startswith("--")
                )

                # Split on semicolon but keep safety for semicolons inside $$ or strings:
                # For typical DDL this naive split is sufficient. Use a regex to split on semicolons followed by optional whitespace/newline.
                statements = [stmt.strip() for stmt in re.split(r";\s*(?=(?:[^']*'[^']*')*[^']*$)", cleaned) if stmt.strip()]

                for statement in statements:
                    # ensure we only run executable SQL statements
                    if statement:
                        await conn.execute(text(statement))

            logger.info(f"Schema creation completed for {schema}")

        except Exception as e:
            logger.error(f"Error creating {schema} schema: {e}")
            raise

    @asynccontextmanager
    async def get_async_session(self, schema: str):
        """Get async database session for specified schema."""
        if schema not in self.async_session_makers:
            raise ValueError(f"Invalid schema: {schema}")

        async_session_maker = self.async_session_makers[schema]
        async with async_session_maker() as session:
            try:
                yield session
                await session.commit()
            except Exception as e:
                await session.rollback()
                logger.error(f"Database session error for {schema}: {e}")
                raise
            finally:
                await session.close()

    def get_session(self, schema: str):
        """Get synchronous database session for specified schema."""
        if schema not in self.session_makers:
            raise ValueError(f"Invalid schema: {schema}")

        return self.session_makers[schema]()

    async def truncate_table(self, schema: str, table_name: str):
        """
        Truncate a table and restart identity safely.

        Args:
            schema: Database schema ('staging', 'transform', or 'production')
            table_name: Table name within that schema
        """
        if schema not in self.async_session_makers:
            raise ValueError(f"Invalid schema: {schema}")

        async with self.get_async_session(schema) as session:
            try:
                await session.execute(text(f"TRUNCATE TABLE {table_name} RESTART IDENTITY CASCADE"))
                await session.commit()
                logger.info(f"Truncated {schema}.{table_name}")
            except Exception as e:
                await session.rollback()
                logger.error(f"Error truncating {schema}.{table_name}: {e}")
                raise

    async def insert_staging_data(self, table: str, data: List[Dict[str, Any]]) -> List[str]:
        """
        Insert data into staging tables.

        Args:
            table: Table name ('flights', 'crew', 'weather', 'aircraft', 'gates')
            data: List of dictionaries containing data to insert

        Returns:
            List of record IDs that were inserted
        """
        table_name = f"staging_{table}"
        record_ids: List[str] = []

        async with self.get_async_session('staging') as session:
            try:
                for record in data:
                    # Add metadata
                    record['ingested_at'] = datetime.now()
                    record['ingested_by'] = 'ingestion_agent'

                    # Prepare columns and named parameters
                    cols = ", ".join(record.keys())
                    placeholders = ", ".join(f":{k}" for k in record.keys())
                    sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) RETURNING id"
                    
                    # Handle different data types for PostgreSQL
                    params = {}
                    for k, v in record.items():
                        if isinstance(v, list) and k in ['qualifications', 'weather_alerts', 'equipment']:
                            # Keep as list for PostgreSQL array fields
                            params[k] = v
                        elif isinstance(v, (dict, list)):
                            # Convert other complex types to JSON
                            params[k] = json.dumps(v)
                        else:
                            params[k] = v

                    result = await session.execute(text(sql), params)
                    inserted_id = result.scalar_one()
                    record_ids.append(str(inserted_id))

                # commit happens in context manager, but keep explicit for clarity
                await session.commit()
                logger.info(f"Inserted {len(data)} records into {table_name}")

            except Exception as e:
                await session.rollback()
                logger.error(f"Error inserting data into {table_name}: {e}")
                raise

        return record_ids

    async def insert_transform_data(self, table: str, data: List[Dict[str, Any]]) -> List[str]:
        """
        Insert data into transform tables.

        Args:
            table: Table name ('flights', 'crew', 'weather', 'aircraft', 'gates')
            data: List of dictionaries containing transformed data to insert

        Returns:
            List of record IDs that were inserted
        """
        table_name = f"transform_{table}"
        record_ids: List[str] = []

        async with self.get_async_session('transform') as session:
            try:
                for record in data:
                    # Do not carry staging primary keys into transform tables (use serial)
                    record = {k: v for k, v in record.items() if k != 'id'}
                    # Add metadata
                    record['transformed_at'] = datetime.now()
                    record['transformed_by'] = 'etl_agent'

                    cols = ", ".join(record.keys())
                    placeholders = ", ".join(f":{k}" for k in record.keys())
                    sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) RETURNING id"

                    params = {}
                    for k, v in record.items():
                        if isinstance(v, list) and k in ['qualifications', 'weather_alerts', 'equipment']:
                            params[k] = v
                        elif isinstance(v, (dict, list)):
                            params[k] = json.dumps(v)
                        else:
                            params[k] = v

                    result = await session.execute(text(sql), params)
                    inserted_id = result.scalar_one()
                    record_ids.append(str(inserted_id))

                await session.commit()
                logger.info(f"Inserted {len(data)} records into {table_name}")

            except Exception as e:
                await session.rollback()
                logger.error(f"Error inserting data into {table_name}: {e}")
                raise

        return record_ids

    async def insert_recovery_plan(self, plan: Dict[str, Any]) -> str:
        """Insert a recovery plan into production.recovery_plans."""
        table_name = "recovery_plans"
        async with self.get_async_session('production') as session:
            try:
                cols = ", ".join(plan.keys())
                placeholders = ", ".join(f":{k}" for k in plan.keys())
                sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) RETURNING plan_id"

                params = {}
                for k, v in plan.items():
                    if isinstance(v, dict) and k in (
                        "affected_flights", "affected_crew", "affected_aircraft", "affected_gates"
                    ):
                        # Flatten dict of arrays into a single list for TEXT[] columns
                        flattened = []
                        for value in v.values():
                            if isinstance(value, list):
                                flattened.extend(value)
                            elif value is not None:
                                flattened.append(str(value))
                        params[k] = flattened
                    else:
                        params[k] = v

                result = await session.execute(text(sql), params)
                inserted_id = result.scalar_one()
                await session.commit()
                logger.info("Inserted recovery plan", plan_id=inserted_id)
                return str(inserted_id)
            except Exception as e:
                await session.rollback()
                logger.error(f"Error inserting recovery plan: {e}")
                raise

    async def insert_production_flights(self, flights: List[Dict[str, Any]]) -> List[str]:
        """Insert production flight records tied to a recovery plan."""
        if not flights:
            return []

        table_name = "production_flights"
        record_ids: List[str] = []

        async with self.get_async_session('production') as session:
            try:
                for flight in flights:
                    cols = ", ".join(flight.keys())
                    placeholders = ", ".join(f":{k}" for k in flight.keys())
                    sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) RETURNING id"

                    params = {}
                    for k, v in flight.items():
                        if isinstance(v, (dict, list)):
                            params[k] = v
                        else:
                            params[k] = v

                    result = await session.execute(text(sql), params)
                    inserted_id = result.scalar_one()
                    record_ids.append(str(inserted_id))

                await session.commit()
                logger.info(f"Inserted {len(record_ids)} production flights")
                return record_ids
            except Exception as e:
                await session.rollback()
                logger.error(f"Error inserting production flights: {e}")
                raise

    async def insert_production_crew_assignments(self, assignments: List[Dict[str, Any]]) -> List[str]:
        """Insert production crew assignments tied to a recovery plan."""
        if not assignments:
            return []

        table_name = "production_crew_assignments"
        record_ids: List[str] = []

        async with self.get_async_session('production') as session:
            try:
                for assignment in assignments:
                    cols = ", ".join(assignment.keys())
                    placeholders = ", ".join(f":{k}" for k in assignment.keys())
                    sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders}) RETURNING assignment_id"

                    params = {}
                    for k, v in assignment.items():
                        if isinstance(v, (dict, list)):
                            params[k] = v
                        else:
                            params[k] = v

                    result = await session.execute(text(sql), params)
                    inserted_id = result.scalar_one()
                    record_ids.append(str(inserted_id))

                await session.commit()
                logger.info(f"Inserted {len(record_ids)} production crew assignments")
                return record_ids
            except Exception as e:
                await session.rollback()
                logger.error(f"Error inserting production crew assignments: {e}")
                raise

    async def get_transform_data(self, table: str, filters: Optional[Dict[str, Any]] = None, limit: int = 500) -> List[Dict[str, Any]]:
        """
        Retrieve data from transform tables with optional filtering.

        Args:
            table: Table name ('flights', 'crew', 'weather', 'aircraft', 'gates')
            filters: Optional dictionary of filter conditions

        Returns:
            List of records as dictionaries
        """
        table_name = f"transform_{table}"

        async with self.get_async_session('transform') as session:
            try:
                base_query = f"SELECT * FROM {table_name}"
                params = {}
                if filters:
                    conditions = []
                    for k, v in filters.items():
                        # Use named parameter style
                        param_name = f"f_{k}"
                        conditions.append(f"{k} = :{param_name}")
                        params[param_name] = v
                    base_query += " WHERE " + " AND ".join(conditions)

                base_query += f" LIMIT {min(limit, 2000)}"

                result = await session.execute(text(base_query), params)
                # mappings().all() returns list of dict-like rows
                rows = result.mappings().all()
                records = [dict(r) for r in rows]

                logger.info(f"Retrieved {len(records)} records from {table_name}")
                return records
            except Exception as e:
                logger.error(f"Error getting transform data from {table_name}: {e}")
                raise

    async def get_staging_data(self, table: str, filters: Optional[Dict[str, Any]] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Retrieve data from staging tables with optional filtering.

        Args:
            table: Table name ('flights', 'crew', 'weather', 'aircraft', 'gates')
            filters: Optional dictionary of filter conditions
            limit: max rows to return

        Returns:
            List of records as dictionaries
        """
        table_name = f"staging_{table}"

        async with self.get_async_session('staging') as session:
            try:
                base_query = f"SELECT * FROM {table_name}"
                params = {}
                if filters:
                    conditions = []
                    for k, v in filters.items():
                        param_name = f"f_{k}"
                        conditions.append(f"{k} = :{param_name}")
                        params[param_name] = v
                    base_query += " WHERE " + " AND ".join(conditions)

                base_query += f" LIMIT {min(limit, 500)}"

                result = await session.execute(text(base_query), params)
                rows = result.mappings().all()
                return [dict(r) for r in rows]
            except Exception as e:
                logger.error(f"Error getting staging data from {table_name}: {e}")
                raise

            except Exception as e:
                logger.error(f"Error retrieving data from {table_name}: {e}")
                raise

    async def save_recovery_plan(self, plan_data: Dict[str, Any]) -> str:
        """
        Save optimized recovery plan to production database.

        Args:
            plan_data: Dictionary containing recovery plan details

        Returns:
            UUID of the saved recovery plan
        """
        plan_id = str(uuid.uuid4())

        async with self.get_async_session('production') as session:
            try:
                plan_data = dict(plan_data)  # copy to avoid mutating caller
                plan_data['plan_id'] = plan_id
                plan_data['created_at'] = datetime.now()
                plan_data['created_by'] = 'optimizer_agent'

                cols = ", ".join(plan_data.keys())
                placeholders = ", ".join(f":{k}" for k in plan_data.keys())
                sql = f"INSERT INTO recovery_plans ({cols}) VALUES ({placeholders})"

                # Bind JSONB only if present in this INSERT
                stmt = text(sql)
                if "simulation_results" in plan_data:
                    stmt = stmt.bindparams(bindparam("simulation_results", type_=JSONB))

                array_columns = {'affected_flights', 'affected_crew', 'affected_aircraft', 'affected_gates'}

                params = {}
                for k, v in plan_data.items():
                    if k in array_columns and isinstance(v, list):
                        params[k] = v  # PostgreSQL array
                    elif k == "simulation_results" and isinstance(v, (dict, list)):
                        params[k] = v  # JSONB as native dict/list
                    else:
                        params[k] = v

                await session.execute(stmt, params)
                await session.commit()
                logger.info(f"Recovery plan saved with ID: {plan_id}")
                return plan_id

            except Exception as e:
                await session.rollback()
                logger.error(f"Error saving recovery plan: {e}")
                raise

    async def log_agent_decision(self, agent_name: str, decision_data: Dict[str, Any]) -> str:
        """
        Log agent decision for audit trail.

        Args:
            agent_name: Name of the agent making the decision
            decision_data: Dictionary containing decision details

        Returns:
            UUID of the logged decision
        """
        decision_id = str(uuid.uuid4())

        async with self.get_async_session('production') as session:
            try:
                log_entry = {
                    'decision_id': decision_id,
                    'agent_name': agent_name,
                    'created_at': datetime.now(),
                    'created_by': agent_name,
                    **decision_data
                }

                cols = ", ".join(log_entry.keys())
                placeholders = ", ".join(f":{k}" for k in log_entry.keys())
                sql = f"INSERT INTO agent_decisions ({cols}) VALUES ({placeholders})"

                # Bind only JSONB params that are present in this INSERT
                jsonb_keys = {"input_data", "output_data", "validation_results"}
                present_jsonb = [k for k in jsonb_keys if k in log_entry]

                stmt = text(sql)
                for k in present_jsonb:
                    stmt = stmt.bindparams(bindparam(k, type_=JSONB))

                params = {}
                for k, v in log_entry.items():
                    if k in jsonb_keys:
                        params[k] = v  # pass dict/list directly for JSONB
                    elif k == "reasoning" and isinstance(v, (dict, list)):
                        # reasoning is TEXT; if structured, store a compact JSON string for readability
                        params[k] = json.dumps(v)
                    else:
                        params[k] = v

                await session.execute(stmt, params)
                await session.commit()
                logger.debug(f"Agent decision logged: {decision_id}")

                return decision_id

            except Exception as e:
                await session.rollback()
                logger.error(f"Error logging agent decision: {e}")
                raise

    async def get_recovery_plans(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get recovery plans from the database.

        Args:
            limit: Maximum number of plans to retrieve

        Returns:
            List of recovery plan dictionaries
        """
        async with self.get_async_session('production') as session:
            try:
                sql = """
                    SELECT plan_id, disruption_id, disruption_type, disruption_severity,
                           affected_flights, optimization_algorithm, solution_status,
                           objective_value, cost_reduction, time_savings, confidence_level,
                           created_at, created_by
                    FROM recovery_plans 
                    ORDER BY created_at DESC 
                    LIMIT :limit
                """
                
                result = await session.execute(text(sql), {"limit": limit})
                rows = result.fetchall()
                
                plans = []
                for row in rows:
                    plan = {
                        'plan_id': str(row.plan_id),
                        'disruption_id': row.disruption_id,
                        'disruption_type': row.disruption_type,
                        'disruption_severity': row.disruption_severity,
                        'affected_flights': list(row.affected_flights) if row.affected_flights else [],
                        'optimization_algorithm': row.optimization_algorithm,
                        'solution_status': row.solution_status,
                        'objective_value': float(row.objective_value) if row.objective_value else None,
                        'cost_reduction': float(row.cost_reduction) if row.cost_reduction else None,
                        'time_savings': row.time_savings,
                        'confidence_level': float(row.confidence_level) if row.confidence_level else None,
                        'created_at': row.created_at.isoformat() if row.created_at else None,
                        'created_by': row.created_by
                    }
                    plans.append(plan)
                
                return plans
                
            except Exception as e:
                logger.error(f"Error retrieving recovery plans: {e}")
                raise

    async def get_agent_decisions(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get agent decisions from the database.

        Args:
            limit: Maximum number of decisions to retrieve

        Returns:
            List of agent decision dictionaries
        """
        async with self.get_async_session('production') as session:
            try:
                sql = """
                    SELECT decision_id, agent_name, workflow_id, input_data, output_data,
                           processing_time, confidence_score, created_at, created_by
                    FROM agent_decisions 
                    ORDER BY created_at DESC 
                    LIMIT :limit
                """
                
                result = await session.execute(text(sql), {"limit": limit})
                rows = result.fetchall()
                
                decisions = []
                for row in rows:
                    decision = {
                        'decision_id': str(row.decision_id),
                        'agent_name': row.agent_name,
                        'workflow_id': row.workflow_id,
                        'input_data': row.input_data,
                        'output_data': row.output_data,
                        'processing_time': float(row.processing_time) if row.processing_time else None,
                        'confidence_score': float(row.confidence_score) if row.confidence_score else None,
                        'created_at': row.created_at.isoformat() if row.created_at else None,
                        'created_by': row.created_by
                    }
                    decisions.append(decision)
                
                return decisions
                
            except Exception as e:
                logger.error(f"Error retrieving agent decisions: {e}")
                raise

# Command line interface for schema initialization

    async def record_performance_metric(self, metric_data: Dict[str, Any]):
        """Record system performance metric."""
        async with self.get_async_session('production') as session:
            try:
                metric_data = dict(metric_data)
                metric_data['metric_id'] = str(uuid.uuid4())
                metric_data['measurement_time'] = datetime.now()
                metric_data['created_at'] = datetime.now()

                cols = ", ".join(metric_data.keys())
                placeholders = ", ".join(f":{k}" for k in metric_data.keys())
                sql = f"INSERT INTO performance_metrics ({cols}) VALUES ({placeholders})"

                # Bind JSONB only if present in this INSERT
                stmt = text(sql)
                if "context_data" in metric_data:
                    stmt = stmt.bindparams(bindparam("context_data", type_=JSONB))

                params = {}
                for k, v in metric_data.items():
                    if k == "context_data":
                        params[k] = v  # pass dict/list directly for JSONB
                    else:
                        params[k] = v

                await session.execute(stmt, params)
                await session.commit()

            except Exception as e:
                await session.rollback()
                logger.error(f"Error recording performance metric: {e}")
                raise

    async def cleanup_old_data(self, days_to_keep: int = None):
        """Clean up old data based on retention policy."""
        if days_to_keep is None:
            days_to_keep = system_config.data_retention_days

        cutoff_date = datetime.now() - timedelta(days=days_to_keep)

        cleanup_tables = [
            # for staging use 'ingested_at'
            ('staging', 'staging_flights', 'ingested_at'),
            ('staging', 'staging_crew', 'ingested_at'),
            ('staging', 'staging_weather', 'ingested_at'),
            ('staging', 'staging_aircraft', 'ingested_at'),
            ('staging', 'staging_gates', 'ingested_at'),
            # for production use 'created_at'
            ('production', 'agent_decisions', 'created_at'),
            ('production', 'performance_metrics', 'created_at')
        ]

        for schema, table, ts_column in cleanup_tables:
            async with self.get_async_session(schema) as session:
                try:
                    sql = f"DELETE FROM {table} WHERE {ts_column} < :cutoff"
                    result = await session.execute(text(sql), {'cutoff': cutoff_date})
                    # rowcount may be None for some drivers - guard
                    deleted_count = getattr(result, 'rowcount', None)
                    await session.commit()

                    if deleted_count:
                        logger.info(f"Cleaned up {deleted_count} records from {table}")

                except Exception as e:
                    await session.rollback()
                    logger.error(f"Error cleaning up {table}: {e}")

    async def health_check(self) -> Dict[str, Any]:
        """Perform database health check across all schemas."""
        health_status = {
            'overall_status': 'healthy',
            'schemas': {},
            'timestamp': datetime.now().isoformat()
        }

        for schema in ['staging', 'transform', 'production']:
            try:
                async with self.get_async_session(schema) as session:
                    result = await session.execute(text("SELECT 1"))
                    val = result.scalar_one_or_none()
                    if val is None:
                        raise Exception("No response from DB")

                    health_status['schemas'][schema] = {
                        'status': 'healthy',
                        'connection': 'active'
                    }

            except Exception as e:
                health_status['schemas'][schema] = {
                    'status': 'unhealthy',
                    'error': str(e)
                }
                health_status['overall_status'] = 'unhealthy'

        return health_status

    async def close_connections(self):
        """Close all database connections."""
        for schema in ['staging', 'transform', 'production']:
            if schema in self.async_engines:
                await self.async_engines[schema].dispose()
            if schema in self.engines:
                self.engines[schema].dispose()

        logger.info("All database connections closed")


# Global database manager instance
db_manager = DatabaseManager()

# Command line interface for schema initialization
if __name__ == "__main__":
    import sys

    async def main():
        if len(sys.argv) > 1 and sys.argv[1] == '--init-schemas':
            print("Initializing database schemas...")
            await db_manager.init_schemas()
            print("Database schemas initialized successfully!")
        elif len(sys.argv) > 1 and sys.argv[1] == '--health-check':
            print("Performing database health check...")
            status = await db_manager.health_check()
            print(json.dumps(status, indent=2, default=str))
        else:
            print("Usage:")
            print("  python database_manager.py --init-schemas")
            print("  python database_manager.py --health-check")

    asyncio.run(main())
