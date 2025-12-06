"""
Data Ingestion Agent for Multi-Agent AI Recovery System

This agent is responsible for collecting, parsing, and validating operational
data from various sources including flight schedules, crew information,
weather data, aircraft status, and gate availability.


"""

import asyncio
import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
import ollama
import pandas as pd
from pydantic import BaseModel, ValidationError
import structlog

from system_config import get_agent_config, system_config
from database_manager import db_manager

# Configure structured logging
logger = structlog.get_logger(__name__)

class FlightData(BaseModel):
    """Data model for flight information."""
    flight_id: str
    flight_number: str
    departure_airport: str
    arrival_airport: str
    scheduled_departure: datetime
    scheduled_arrival: datetime
    aircraft_id: Optional[str] = None
    aircraft_type: Optional[str] = None
    flight_status: str = "SCHEDULED"
    passenger_count: Optional[int] = None

class CrewData(BaseModel):
    """Data model for crew information."""
    crew_id: str
    employee_id: str
    name: str
    role: str
    base_airport: str
    qualifications: List[str]
    hours_worked_today: int = 0
    status: str = "AVAILABLE"
    seniority: Optional[int] = None

class WeatherData(BaseModel):
    """Data model for weather information."""
    airport_code: str
    observation_time: datetime
    conditions: str
    temperature: Optional[int] = None
    wind_speed: Optional[int] = None
    visibility: Optional[float] = None
    precipitation: Optional[float] = None
    impact_level: str = "LOW"

class AircraftData(BaseModel):
    """Data model for aircraft information."""
    aircraft_id: str
    registration: str
    aircraft_type: str
    status: str = "OPERATIONAL"
    current_location: Optional[str] = None
    flight_hours_total: Optional[int] = None
    next_maintenance_due: Optional[datetime] = None
    fuel_level: Optional[float] = None

class GateData(BaseModel):
    """Data model for gate information."""
    gate_id: str
    airport_code: str
    terminal: Optional[str] = None
    gate_type: str = "DOMESTIC"
    capacity: Optional[int] = None
    status: str = "AVAILABLE"
    equipment: List[str] = []

class DataIngestionAgent:
    """
    Data Ingestion and State Management Agent.
    
    Responsibilities:
    - Ingest flight schedules, crew data, weather, aircraft status, and gate availability
    - Parse and validate incoming data streams
    - Maintain accurate operational state representation
    - Alert other agents to critical data quality issues
    """

    def __init__(self):
        """Initialize the data ingestion agent."""
        self.config = get_agent_config('ingestion')
        self.agent_id = f"ingestion_{uuid.uuid4().hex[:8]}"
        self.ingestion_stats = {
            'total_records': 0,
            'successful_ingestions': 0,
            'validation_errors': 0,
            'data_quality_issues': 0
        }
        
        # Initialize Ollama client for AI-powered data validation
        self.ollama_client = ollama.Client(host=self.config['ollama_host'])
        
        # Data models mapping
        self.data_models = {
            'flights': FlightData,
            'crew': CrewData,
            'weather': WeatherData,
            'aircraft': AircraftData,
            'gates': GateData
        }
        
        logger.info("Data Ingestion Agent initialized", agent_id=self.agent_id)

    async def ingest_operational_data(self, data_sources: Dict[str, Any], use_ai: bool = True) -> Dict[str, Any]:
        """
        Main method to ingest operational data from multiple sources.
        
        Args:
            data_sources: Dictionary mapping data types to their sources/data
            
        Returns:
            Dictionary containing ingestion results and statistics
        """
        start_time = datetime.now()
        ingestion_results = {
            'ingestion_id': str(uuid.uuid4()),
            'start_time': start_time.isoformat(),
            'agent_id': self.agent_id,
            'results': {},
            'overall_status': 'success',
            'total_records': 0,
            'errors': []
        }
        
        logger.info("Starting data ingestion", ingestion_id=ingestion_results['ingestion_id'])
        
        try:
            # Process each data source
            for data_type, data_source in data_sources.items():
                if data_type in self.data_models:
                    logger.info(f"Processing {data_type} data", count=len(data_source) if isinstance(data_source, list) else 1)
                    
                    result = await self._process_data_type(data_type, data_source, use_ai=use_ai)
                    ingestion_results['results'][data_type] = result
                    ingestion_results['total_records'] += result.get('processed_count', 0)
                    
                    if result.get('status') != 'success':
                        ingestion_results['overall_status'] = 'partial_success'
                        
                else:
                    logger.warning(f"Unknown data type: {data_type}")
                    ingestion_results['errors'].append(f"Unknown data type: {data_type}")
            
            # Perform AI-powered data quality assessment
            if use_ai:
                quality_assessment = await self._assess_data_quality(ingestion_results['results'])
                ingestion_results['data_quality_assessment'] = quality_assessment
            
            # Update ingestion statistics
            self._update_stats(ingestion_results)
            
            # Record ingestion metrics
            await self._record_ingestion_metrics(ingestion_results, start_time)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            ingestion_results['processing_time'] = processing_time
            ingestion_results['end_time'] = datetime.now().isoformat()
            
            logger.info("Data ingestion completed", 
                       ingestion_id=ingestion_results['ingestion_id'],
                       total_records=ingestion_results['total_records'],
                       processing_time=processing_time)
            
            return ingestion_results
            
        except Exception as e:
            logger.error("Data ingestion failed", error=str(e))
            ingestion_results['overall_status'] = 'error'
            ingestion_results['errors'].append(str(e))
            return ingestion_results

    async def _process_data_type(self, data_type: str, data_source: Union[List[Dict], Dict], use_ai: bool = True) -> Dict[str, Any]:
        """Process a specific data type using its corresponding data model."""
        result = {
            'data_type': data_type,
            'status': 'success',
            'processed_count': 0,
            'validation_errors': 0,
            'inserted_ids': [],
            'errors': []
        }
        
        try:
            # Clear existing staging data for this type so each ingestion represents current state
            await db_manager.truncate_table('staging', f"staging_{data_type}")

            # Ensure data_source is a list
            if isinstance(data_source, dict):
                data_source = [data_source]
            elif not isinstance(data_source, list):
                raise ValueError(f"Invalid data source format for {data_type}")
            
            data_model = self.data_models[data_type]
            validated_records = []
            
            # Validate each record using Pydantic models
            for record in data_source:
                try:
                    validated_record = data_model(**record)
                    normalized = validated_record.model_dump()

                    # Normalize fields to match staging schema
                    if data_type == 'aircraft':
                        # Map to schema columns and drop extras
                        normalized['location'] = normalized.pop('current_location', None)
                        normalized['flight_hours'] = normalized.pop('flight_hours_total', normalized.get('flight_hours', 0))
                        normalized['maintenance_due'] = normalized.pop('next_maintenance_due', None)
                        normalized.pop('fuel_level', None)
                        # Keep any remaining unknowns as raw_data
                        extras = {k: v for k, v in normalized.items() if k not in {
                            'aircraft_id', 'registration', 'aircraft_type', 'status',
                            'location', 'maintenance_due', 'flight_hours', 'cycles',
                            'last_maintenance', 'maintenance_type',
                            'availability_start', 'availability_end', 'raw_data'
                        }}
                        if extras:
                            normalized['raw_data'] = extras

                    if data_type == 'gates':
                        # Ensure equipment stays as list for TEXT[]
                        if 'equipment' in normalized and isinstance(normalized['equipment'], str):
                            normalized['equipment'] = [normalized['equipment']]

                    validated_records.append(normalized)
                    result['processed_count'] += 1
                    
                except ValidationError as e:
                    result['validation_errors'] += 1
                    result['errors'].append(f"Validation error: {str(e)}")
                    logger.warning(f"Validation error for {data_type}", error=str(e))
            
            # Insert validated records into staging database
            if validated_records:
                try:
                    inserted_ids = await db_manager.insert_staging_data(data_type, validated_records)
                    result['inserted_ids'] = inserted_ids
                    
                    logger.info(f"Inserted {len(inserted_ids)} {data_type} records into staging database")
                    
                except Exception as e:
                    result['status'] = 'error'
                    result['errors'].append(f"Database insertion error: {str(e)}")
                    logger.error(f"Failed to insert {data_type} data", error=str(e))
            
            # Perform AI-powered anomaly detection
            if validated_records and use_ai:
                anomalies = await self._detect_anomalies(data_type, validated_records)
                result['anomalies_detected'] = len(anomalies)
                result['anomalies'] = anomalies
                
        except Exception as e:
            result['status'] = 'error'
            result['errors'].append(str(e))
            logger.error(f"Error processing {data_type} data", error=str(e))
            
        return result

    async def _detect_anomalies(self, data_type: str, records: List[Dict]) -> List[Dict[str, Any]]:
        """Use AI to detect anomalies in the ingested data."""
        if not records or len(records) < 5:  # Need sufficient data for anomaly detection
            return []
            
        try:
            # Prepare data summary for AI analysis
            sample_size = min(10, len(records))
            sample_records = records[:sample_size]
            
            prompt = f"""
            You are an AI agent specialized in detecting data anomalies for airline operational data.
            
            Analyze the following {data_type} data for potential anomalies, inconsistencies, or quality issues:
            
            Data Sample ({sample_size} of {len(records)} records):
            {json.dumps(sample_records, indent=2, default=str)}
            
            Look for:
            1. Missing or null critical values
            2. Values outside expected ranges
            3. Inconsistent data formats
            4. Logical inconsistencies (e.g., arrival before departure)
            5. Duplicate records
            6. Unusual patterns that might indicate data errors
            
            Respond with a JSON array of anomaly objects. Each object should have:
            - "type": type of anomaly
            - "description": description of the issue
            - "severity": "LOW", "MEDIUM", or "HIGH"
            - "affected_records": number or percentage of affected records
            
            If no anomalies are found, return an empty array [].
            """
            
            response = self.ollama_client.generate(
                model=self.config['model_name'],
                prompt=prompt,
                options={
                    'temperature': self.config['temperature'],
                    'max_tokens': 1000
                }
            )
            
            # Extract JSON from response
            response_text = response['response']
            
            # Find JSON array in response
            import re
            json_match = re.search(r'\[.*?\]', response_text, re.DOTALL)
            if json_match:
                anomalies = json.loads(json_match.group())
                
                if anomalies:
                    logger.warning(f"Anomalies detected in {data_type} data", 
                                 anomaly_count=len(anomalies))
                    
                return anomalies
            
            return []
            
        except Exception as e:
            logger.error(f"Error in anomaly detection for {data_type}", error=str(e))
            return []

    async def _assess_data_quality(self, ingestion_results: Dict[str, Any]) -> Dict[str, Any]:
        """Perform overall data quality assessment using AI."""
        try:
            # Calculate basic quality metrics
            total_records = sum(result.get('processed_count', 0) for result in ingestion_results.values())
            total_errors = sum(result.get('validation_errors', 0) for result in ingestion_results.values())
            total_anomalies = sum(result.get('anomalies_detected', 0) for result in ingestion_results.values())
            
            quality_score = max(0.0, 1.0 - (total_errors + total_anomalies) / max(total_records, 1))
            
            # Use AI for qualitative assessment
            prompt = f"""
            You are a data quality analyst for an airline operational system.
            
            Assess the overall data quality based on the following ingestion results:
            
            Total Records Processed: {total_records}
            Validation Errors: {total_errors}
            Anomalies Detected: {total_anomalies}
            Quality Score: {quality_score:.3f}
            
            Detailed Results:
            {json.dumps(ingestion_results, indent=2, default=str)}
            
            Provide an assessment with:
            1. Overall quality level (EXCELLENT, GOOD, FAIR, POOR)
            2. Key concerns (if any)
            3. Recommendations for improvement
            4. Impact on downstream processing
            
            Respond in a structured format focusing on operational implications.
            """
            
            response = self.ollama_client.generate(
                model=self.config['model_name'],
                prompt=prompt,
                options={
                    'temperature': 0.3,  # Lower temperature for consistent assessment
                    'max_tokens': 800
                }
            )
            
            assessment_text = response['response']
            
            return {
                'quality_score': round(quality_score, 3),
                'total_records': total_records,
                'validation_errors': total_errors,
                'anomalies_detected': total_anomalies,
                'assessment': assessment_text,
                'quality_level': self._determine_quality_level(quality_score),
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error("Error in data quality assessment", error=str(e))
            return {
                'quality_score': 0.0,
                'quality_level': 'UNKNOWN',
                'error': str(e)
            }

    def _determine_quality_level(self, score: float) -> str:
        """Determine quality level based on score."""
        if score >= 0.95:
            return 'EXCELLENT'
        elif score >= 0.85:
            return 'GOOD'
        elif score >= 0.70:
            return 'FAIR'
        else:
            return 'POOR'

    def _update_stats(self, ingestion_results: Dict[str, Any]):
        """Update internal statistics."""
        self.ingestion_stats['total_records'] += ingestion_results.get('total_records', 0)
        
        if ingestion_results.get('overall_status') == 'success':
            self.ingestion_stats['successful_ingestions'] += 1
        
        # Count validation errors across all data types
        validation_errors = sum(
            result.get('validation_errors', 0) 
            for result in ingestion_results.get('results', {}).values()
        )
        self.ingestion_stats['validation_errors'] += validation_errors
        
        # Count data quality issues
        anomalies = sum(
            result.get('anomalies_detected', 0) 
            for result in ingestion_results.get('results', {}).values()
        )
        self.ingestion_stats['data_quality_issues'] += anomalies

    async def _record_ingestion_metrics(self, ingestion_results: Dict[str, Any], start_time: datetime):
        """Record performance metrics for this ingestion."""
        processing_time = (datetime.now() - start_time).total_seconds()
        
        metrics = [
            {
                'metric_type': 'INGESTION_DURATION',
                'metric_category': 'AGENT',
                'entity_name': 'data_ingestion_agent',
                'metric_value': processing_time,
                'metric_unit': 'seconds',
                'context_data': {
                    'ingestion_id': ingestion_results['ingestion_id'],
                    'total_records': ingestion_results['total_records'],
                    'data_types_processed': len(ingestion_results['results'])
                }
            },
            {
                'metric_type': 'RECORDS_PROCESSED',
                'metric_category': 'AGENT',
                'entity_name': 'data_ingestion_agent',
                'metric_value': ingestion_results['total_records'],
                'metric_unit': 'count',
                'context_data': {
                    'ingestion_id': ingestion_results['ingestion_id']
                }
            },
            {
                'metric_type': 'DATA_QUALITY_SCORE',
                'metric_category': 'AGENT',
                'entity_name': 'data_ingestion_agent',
                'metric_value': ingestion_results.get('data_quality_assessment', {}).get('quality_score', 0.0),
                'metric_unit': 'score',
                'context_data': {
                    'ingestion_id': ingestion_results['ingestion_id']
                }
            }
        ]
        
        for metric in metrics:
            await db_manager.record_performance_metric(metric)

    async def get_current_state(self) -> Dict[str, Any]:
        """Get current operational state summary."""
        try:
            state_summary = {
                'agent_id': self.agent_id,
                'timestamp': datetime.now().isoformat(),
                'statistics': self.ingestion_stats.copy(),
                'operational_data': {}
            }
            
            # Get counts from each staging table
            data_types = ['flights', 'crew', 'weather', 'aircraft', 'gates']
            
            for data_type in data_types:
                try:
                    # In a full implementation, this would query the staging database
                    # For now, we'll simulate the counts
                    count = await self._get_staging_count(data_type)
                    state_summary['operational_data'][data_type] = {
                        'total_records': count,
                        'last_updated': datetime.now().isoformat()
                    }
                except Exception as e:
                    logger.error(f"Error getting count for {data_type}", error=str(e))
                    state_summary['operational_data'][data_type] = {
                        'total_records': 0,
                        'error': str(e)
                    }
                    
            return state_summary
            
        except Exception as e:
            logger.error("Error getting current state", error=str(e))
            return {
                'agent_id': self.agent_id,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

    async def _get_staging_count(self, data_type: str) -> int:
        """Get count of records in staging table for data type."""
        # This is a simplified simulation - in full implementation would query database
        return self.ingestion_stats.get('total_records', 0) // 5

    async def simulate_data_ingestion_test(self) -> Dict[str, Any]:
        """Simulate data ingestion for testing purposes."""
        
        # Generate sample data
        sample_data = {
            'flights': [
                {
                    'flight_id': 'AA1001',
                    'flight_number': 'AA1001', 
                    'departure_airport': 'ORD',
                    'arrival_airport': 'LAX',
                    'scheduled_departure': '2025-10-05T08:00:00',
                    'scheduled_arrival': '2025-10-05T11:30:00',
                    'aircraft_id': 'N123AA',
                    'aircraft_type': 'Boeing 737',
                    'passenger_count': 156
                },
                {
                    'flight_id': 'AA1002',
                    'flight_number': 'AA1002',
                    'departure_airport': 'LAX', 
                    'arrival_airport': 'JFK',
                    'scheduled_departure': '2025-10-05T14:00:00',
                    'scheduled_arrival': '2025-10-05T22:15:00',
                    'aircraft_id': 'N456AA',
                    'aircraft_type': 'Boeing 777',
                    'passenger_count': 289
                }
            ],
            'crew': [
                {
                    'crew_id': 'CR001',
                    'employee_id': 'E12345',
                    'name': 'Captain Smith',
                    'role': 'Captain',
                    'base_airport': 'ORD',
                    'qualifications': ['B737', 'B777'],
                    'hours_worked_today': 2,
                    'status': 'AVAILABLE'
                }
            ],
            'weather': [
                {
                    'airport_code': 'ORD',
                    'observation_time': '2025-10-05T06:00:00',
                    'conditions': 'CLEAR',
                    'temperature': 72,
                    'wind_speed': 8,
                    'visibility': 10.0,
                    'impact_level': 'LOW'
                }
            ]
        }
        
        logger.info("Starting simulated data ingestion test")
        
        # Process the sample data
        result = await self.ingest_operational_data(sample_data)
        
        logger.info("Simulated data ingestion test completed", 
                   status=result['overall_status'],
                   total_records=result['total_records'])
        
        return result

    async def load_seed_state(self, seed_path: str = "data/seed_sources") -> Dict[str, Any]:
        """
        Load a lightweight day-of-operations seed file and ingest it as initial state.
        
        Args:
            seed_path: Path to a JSON seed file or a directory of JSON files containing flights, crew, aircraft, gates, weather.
        
        Returns:
            Ingestion result dictionary.
        """
        # Resolve path relative to repository root so RunPod/other hosts load reliably
        seed_path_obj = Path(seed_path)
        if not seed_path_obj.is_absolute():
            seed_path_obj = Path(__file__).resolve().parent / seed_path_obj

        try:
            if seed_path_obj.is_dir():
                # Merge multiple JSON seed fragments into a combined payload
                combined_seed = {'flights': [], 'crew': [], 'weather': [], 'aircraft': [], 'gates': []}
                files = sorted(seed_path_obj.glob("*.json"))
                if not files:
                    raise FileNotFoundError(f"No JSON seed files found in {seed_path_obj}")

                for file_path in files:
                    with open(file_path, "r") as f:
                        fragment = json.load(f)
                    if not isinstance(fragment, dict):
                        logger.warning("Seed fragment not a dict, skipping", path=str(file_path))
                        continue
                    for key, value in fragment.items():
                        if key not in combined_seed:
                            combined_seed[key] = []
                        if isinstance(value, list):
                            combined_seed[key].extend(value)
                        else:
                            combined_seed[key].append(value)

                # Drop empty keys to avoid ingesting blank datasets
                seed_data = {k: v for k, v in combined_seed.items() if v}
            else:
                with open(seed_path_obj, "r") as f:
                    seed_data = json.load(f)
        except Exception as e:
            logger.error("Failed to read seed file", path=str(seed_path_obj), error=str(e))
            return {"status": "error", "error": str(e), "path": str(seed_path_obj)}

        logger.info("Loading seed state", path=str(seed_path_obj))
        result = await self.ingest_operational_data(seed_data, use_ai=False)
        logger.info("Seed state loaded", status=result.get("overall_status"), total_records=result.get("total_records"))
        return result

# Command line interface for testing
if __name__ == "__main__":
    import sys
    
    async def main():
        agent = DataIngestionAgent()
        
        if len(sys.argv) > 1 and sys.argv[1] == '--test':
            print("🔄 Running Data Ingestion Agent Test")
            print("=" * 50)
            
            # Run simulation test
            result = await agent.simulate_data_ingestion_test()
            
            print(f"Status: {result['overall_status']}")
            print(f"Total Records: {result['total_records']}")
            print(f"Processing Time: {result['processing_time']:.2f} seconds")
            
            # Show quality assessment
            quality = result.get('data_quality_assessment', {})
            if quality:
                print(f"Data Quality Score: {quality.get('quality_score', 0):.3f}")
                print(f"Quality Level: {quality.get('quality_level', 'UNKNOWN')}")
                
            # Show detailed results
            print("\nDetailed Results:")
            for data_type, type_result in result.get('results', {}).items():
                print(f"  {data_type}: {type_result['processed_count']} records, "
                      f"{type_result['validation_errors']} errors, "
                      f"{type_result.get('anomalies_detected', 0)} anomalies")
                      
            # Show current state
            state = await agent.get_current_state()
            print(f"\nAgent Statistics:")
            for key, value in state['statistics'].items():
                print(f"  {key}: {value}")

        elif len(sys.argv) > 1 and sys.argv[1] == '--load-seed':
            seed_path = sys.argv[2] if len(sys.argv) > 2 else "data/seed_sources"
            print(f"🔄 Loading seed state from {seed_path}")
            print("=" * 50)
            result = await agent.load_seed_state(seed_path)
            status = result.get("overall_status", result.get("status"))
            print(f"Status: {status}")
            print(f"Total Records: {result.get('total_records')}")
        else:
            print("Usage:")
            print("  python data_ingestion_agent.py --test")
            print("  python data_ingestion_agent.py --load-seed [path]")
    
    asyncio.run(main())
