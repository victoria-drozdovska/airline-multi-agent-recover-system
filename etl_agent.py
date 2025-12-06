"""
ETL Agent for Multi-Agent AI Recovery System

This agent handles Extract, Transform, and Load operations, processing
raw data from staging databases and preparing it for analysis and
optimization by downstream agents.

"""

import asyncio
import logging
import json
import uuid
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import ollama
import numpy as np
import structlog

from system_config import get_agent_config, system_config
from database_manager import db_manager

# Configure structured logging
logger = structlog.get_logger(__name__)

class ETLAgent:
    """
    Extract, Transform, Load (ETL) Agent for data processing.
    
    Responsibilities:
    - Extract data from staging databases and external sources
    - Transform and normalize data structures for analytical processing
    - Load processed data into transformation and production databases
    - Handle data quality validation and cleansing operations
    - Optimize data transformations for downstream agent consumption
    """

    def __init__(self):
        """Initialize the ETL agent."""
        self.config = get_agent_config('etl')
        self.agent_id = f"etl_{uuid.uuid4().hex[:8]}"
        self.processing_stats = {
            'total_extractions': 0,
            'successful_transformations': 0,
            'data_quality_improvements': 0,
            'load_operations': 0
        }
        
        # Initialize Ollama client for AI-powered data processing
        self.ollama_client = ollama.Client(host=self.config['ollama_host'])
        
        # Transformation rules and mappings
        self.transformation_rules = self._initialize_transformation_rules()
        
        logger.info("ETL Agent initialized", agent_id=self.agent_id)

    def _initialize_transformation_rules(self) -> Dict[str, Any]:
        """Initialize transformation rules for different data types."""
        return {
            'flights': {
                'required_fields': ['flight_id', 'departure_airport', 'arrival_airport', 
                                  'scheduled_departure', 'scheduled_arrival'],
                'derived_fields': ['flight_duration', 'route', 'delay_minutes'],
                'normalization': {
                    'airport_codes': 'uppercase',
                    'timestamps': 'iso_format',
                    'status': 'uppercase'
                },
                'enrichment_sources': ['weather', 'aircraft', 'crew']
            },
            'crew': {
                'required_fields': ['crew_id', 'role', 'base_airport', 'qualifications'],
                'derived_fields': ['certification_status', 'availability_score', 'workload_score'],
                'normalization': {
                    'qualifications': 'list_uppercase',
                    'role': 'title_case',
                    'base_airport': 'uppercase'
                },
                'enrichment_sources': ['flights']
            },
            'weather': {
                'required_fields': ['airport_code', 'observation_time', 'conditions'],
                'derived_fields': ['impact_score', 'delay_probability', 'operational_risk'],
                'normalization': {
                    'airport_code': 'uppercase',
                    'conditions': 'uppercase'
                },
                'enrichment_sources': ['flights']
            },
            'aircraft': {
                'required_fields': ['aircraft_id', 'aircraft_type', 'status'],
                'derived_fields': ['maintenance_urgency', 'utilization_score', 'availability_window'],
                'normalization': {
                    'aircraft_id': 'uppercase',
                    'aircraft_type': 'title_case',
                    'status': 'uppercase'
                },
                'enrichment_sources': ['flights', 'weather']
            },
            'gates': {
                'required_fields': ['gate_id', 'airport_code', 'status'],
                'derived_fields': ['utilization_rate', 'turnaround_efficiency', 'conflict_score'],
                'normalization': {
                    'gate_id': 'uppercase',
                    'airport_code': 'uppercase',
                    'status': 'uppercase'
                },
                'enrichment_sources': ['flights']
            }
        }

    async def process_etl_workflow(self, data_types: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Execute complete ETL workflow for specified data types.
        
        Args:
            data_types: List of data types to process, or None for all types
            
        Returns:
            Dictionary containing ETL workflow results
        """
        workflow_id = str(uuid.uuid4())
        start_time = datetime.now()
        
        if data_types is None:
            data_types = ['flights', 'crew', 'weather', 'aircraft', 'gates']
            
        workflow_results = {
            'workflow_id': workflow_id,
            'agent_id': self.agent_id,
            'start_time': start_time.isoformat(),
            'data_types_processed': data_types,
            'results': {},
            'overall_status': 'success',
            'total_records_processed': 0,
            'errors': []
        }
        
        logger.info("Starting ETL workflow", workflow_id=workflow_id, data_types=data_types)
        
        try:
            # Process each data type through ETL pipeline
            for data_type in data_types:
                logger.info(f"Processing ETL for {data_type} data", workflow_id=workflow_id)
                
                etl_result = await self._process_data_type_etl(data_type, workflow_id)
                workflow_results['results'][data_type] = etl_result
                workflow_results['total_records_processed'] += etl_result.get('processed_count', 0)
                
                if etl_result.get('status') != 'success':
                    workflow_results['overall_status'] = 'partial_success'
                    
            # Generate AI-powered data insights
            insights = await self._generate_data_insights(workflow_results['results'])
            workflow_results['data_insights'] = insights
            
            # Update processing statistics
            self._update_stats(workflow_results)
            
            # Record ETL metrics
            await self._record_etl_metrics(workflow_results, start_time)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            workflow_results['processing_time'] = processing_time
            workflow_results['end_time'] = datetime.now().isoformat()
            
            logger.info("ETL workflow completed", 
                       workflow_id=workflow_id,
                       total_records=workflow_results['total_records_processed'],
                       processing_time=processing_time)
            
            return workflow_results
            
        except Exception as e:
            logger.error("ETL workflow failed", workflow_id=workflow_id, error=str(e))
            workflow_results['overall_status'] = 'error'
            workflow_results['errors'].append(str(e))
            return workflow_results

    async def _process_data_type_etl(self, data_type: str, workflow_id: str) -> Dict[str, Any]:
        """Process ETL pipeline for a specific data type."""
        etl_result = {
            'data_type': data_type,
            'workflow_id': workflow_id,
            'status': 'success',
            'extracted_count': 0,
            'processed_count': 0,
            'loaded_count': 0,
            'quality_improvements': 0,
            'errors': []
        }
        
        try:
            # Reset transform table for clean load of current state
            await db_manager.truncate_table('transform', f"transform_{data_type}")

            # EXTRACT: Get data from staging database
            raw_data = await self._extract_staging_data(data_type)
            etl_result['extracted_count'] = len(raw_data)
            
            if not raw_data:
                etl_result['status'] = 'no_data'
                return etl_result
                
            logger.info(f"Extracted {len(raw_data)} {data_type} records")
            
            # TRANSFORM: Apply transformations and enrichments
            transformed_data = await self._transform_data(data_type, raw_data)
            etl_result['processed_count'] = len(transformed_data)
            etl_result['quality_improvements'] = await self._calculate_quality_improvements(raw_data, transformed_data)
            
            logger.info(f"Transformed {len(transformed_data)} {data_type} records")
            
            # LOAD: Insert transformed data into transform database
            loaded_ids = await self._load_transformed_data(data_type, transformed_data)
            etl_result['loaded_count'] = len(loaded_ids)
            etl_result['loaded_ids'] = loaded_ids
            
            logger.info(f"Loaded {len(loaded_ids)} {data_type} records into transform database")
            
        except Exception as e:
            logger.error(f"ETL processing failed for {data_type}", error=str(e))
            etl_result['status'] = 'error'
            etl_result['errors'].append(str(e))
            
        return etl_result

    async def _extract_staging_data(self, data_type: str) -> List[Dict[str, Any]]:
        """Extract data from staging database."""
        try:
            # Read from actual staging tables
            return await db_manager.get_staging_data(data_type, limit=1000)
        except Exception as e:
            logger.error(f"Data extraction failed for {data_type}", error=str(e))
            return []

    def _generate_sample_flights(self) -> List[Dict[str, Any]]:
        """Generate sample flight data for demonstration."""
        import random
        
        airports = ['ORD', 'LAX', 'JFK', 'ATL', 'DFW', 'DEN', 'SFO']
        aircraft_types = ['Boeing 737', 'Boeing 777', 'Airbus A320', 'Airbus A350']
        
        flights = []
        for i in range(20):
            departure_time = datetime.now() + timedelta(hours=random.randint(1, 48))
            flight_duration = random.randint(90, 360)
            
            flight = {
                'id': i + 1,
                'flight_id': f'AA{1100 + i}',
                'flight_number': f'AA{1100 + i}',
                'departure_airport': random.choice(airports),
                'arrival_airport': random.choice(airports),
                'scheduled_departure': departure_time,
                'scheduled_arrival': departure_time + timedelta(minutes=flight_duration),
                'aircraft_id': f'N{random.randint(100, 999)}AA',
                'aircraft_type': random.choice(aircraft_types),
                'flight_status': random.choice(['SCHEDULED', 'DELAYED', 'ON_TIME']),
                'passenger_count': random.randint(50, 300),
                'ingested_at': datetime.now()
            }
            flights.append(flight)
            
        return flights

    def _generate_sample_crew(self) -> List[Dict[str, Any]]:
        """Generate sample crew data for demonstration."""
        import random
        
        roles = ['Captain', 'First Officer', 'Flight Attendant', 'Purser']
        qualifications = ['B737', 'B777', 'A320', 'A350']
        airports = ['ORD', 'LAX', 'JFK', 'ATL', 'DFW']
        
        crew = []
        for i in range(15):
            crew_member = {
                'id': i + 1,
                'crew_id': f'CR{2000 + i}',
                'employee_id': f'E{20000 + i}',
                'name': f'Crew Member {i+1}',
                'role': random.choice(roles),
                'base_airport': random.choice(airports),
                'qualifications': random.sample(qualifications, random.randint(1, 3)),
                'hours_worked_today': random.randint(0, 8),
                'status': random.choice(['AVAILABLE', 'ON_DUTY', 'REST']),
                'seniority': random.randint(1, 20),
                'ingested_at': datetime.now()
            }
            crew.append(crew_member)
            
        return crew

    def _generate_sample_weather(self) -> List[Dict[str, Any]]:
        """Generate sample weather data for demonstration."""
        import random
        
        airports = ['ORD', 'LAX', 'JFK', 'ATL', 'DFW']
        conditions = ['CLEAR', 'CLOUDY', 'RAIN', 'THUNDERSTORM', 'FOG']
        
        weather = []
        for i, airport in enumerate(airports):
            weather_record = {
                'id': i + 1,
                'airport_code': airport,
                'observation_time': datetime.now(),
                'conditions': random.choice(conditions),
                'temperature': random.randint(20, 90),
                'wind_speed': random.randint(0, 40),
                'visibility': round(random.uniform(1.0, 10.0), 1),
                'precipitation': round(random.uniform(0.0, 1.5), 2) if random.random() < 0.3 else 0.0,
                'impact_level': random.choice(['LOW', 'MEDIUM', 'HIGH']),
                'ingested_at': datetime.now()
            }
            weather.append(weather_record)
            
        return weather

    def _generate_sample_aircraft(self) -> List[Dict[str, Any]]:
        """Generate sample aircraft data for demonstration."""
        import random
        
        aircraft_types = ['Boeing 737', 'Boeing 777', 'Airbus A320', 'Airbus A350']
        airports = ['ORD', 'LAX', 'JFK', 'ATL', 'DFW']
        
        aircraft = []
        for i in range(10):
            aircraft_record = {
                'id': i + 1,
                'aircraft_id': f'N{random.randint(100, 999)}AA',
                'registration': f'N{random.randint(100, 999)}AA',
                'aircraft_type': random.choice(aircraft_types),
                'status': random.choice(['OPERATIONAL', 'MAINTENANCE', 'OUT_OF_SERVICE']),
                'current_location': random.choice(airports),
                'flight_hours_total': random.randint(10000, 50000),
                'cycles_total': random.randint(5000, 25000),
                'next_maintenance_due': datetime.now() + timedelta(days=random.randint(1, 90)),
                'fuel_level': round(random.uniform(20.0, 100.0), 1),
                'ingested_at': datetime.now()
            }
            aircraft.append(aircraft_record)
            
        return aircraft

    def _generate_sample_gates(self) -> List[Dict[str, Any]]:
        """Generate sample gate data for demonstration."""
        import random
        
        airports = ['ORD', 'LAX', 'JFK', 'ATL', 'DFW']
        
        gates = []
        gate_id = 1
        for airport in airports:
            for gate_num in range(1, 6):  # 5 gates per airport
                gate_record = {
                    'id': gate_id,
                    'gate_id': f'{airport}_{gate_num}',
                    'airport_code': airport,
                    'terminal': random.choice(['A', 'B', 'C']),
                    'gate_type': random.choice(['DOMESTIC', 'INTERNATIONAL', 'REGIONAL']),
                    'capacity': random.randint(100, 400),
                    'status': random.choice(['AVAILABLE', 'OCCUPIED', 'MAINTENANCE']),
                    'equipment': random.sample(['jetbridge', 'ground_power', 'air_conditioning'], 
                                            random.randint(1, 3)),
                    'ingested_at': datetime.now()
                }
                gates.append(gate_record)
                gate_id += 1
                
        return gates

    async def _transform_data(self, data_type: str, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply transformations to raw data."""
        if not raw_data:
            return []
            
        transformation_rules = self.transformation_rules.get(data_type, {})
        transformed_data = []
        
        for record in raw_data:
            try:
                # Apply basic normalization
                normalized_record = await self._normalize_record(record, transformation_rules)
                
                # Preserve any gate assignment carried from staging into the flight transform
                if data_type == 'flights':
                    gate_assigned = record.get('assigned_gate') or record.get('gate_assignment')
                    if gate_assigned and 'assigned_gate' not in normalized_record:
                        normalized_record['assigned_gate'] = gate_assigned
                
                # Add derived fields
                enriched_record = await self._add_derived_fields(normalized_record, data_type)
                
                # Apply AI-powered data enhancement
                enhanced_record = await self._enhance_with_ai(enriched_record, data_type)
                
                # Add processing metadata
                enhanced_record['processed_at'] = datetime.now()
                enhanced_record['processed_by'] = 'etl_agent'
                
                transformed_data.append(enhanced_record)
                
            except Exception as e:
                logger.warning(f"Error transforming {data_type} record", error=str(e))
                continue
                
        return transformed_data

    async def _normalize_record(self, record: Dict[str, Any], rules: Dict[str, Any]) -> Dict[str, Any]:
        """Apply normalization rules to a record."""
        normalized = record.copy()
        
        normalization_rules = rules.get('normalization', {})
        
        for field, rule in normalization_rules.items():
            if field in normalized and normalized[field] is not None:
                if rule == 'uppercase':
                    normalized[field] = str(normalized[field]).upper()
                elif rule == 'lowercase':
                    normalized[field] = str(normalized[field]).lower()
                elif rule == 'title_case':
                    normalized[field] = str(normalized[field]).title()
                elif rule == 'list_uppercase' and isinstance(normalized[field], list):
                    normalized[field] = [str(item).upper() for item in normalized[field]]
                elif rule == 'iso_format' and isinstance(normalized[field], datetime):
                    normalized[field] = normalized[field].isoformat()
                    
        return normalized

    async def _add_derived_fields(self, record: Dict[str, Any], data_type: str) -> Dict[str, Any]:
        """Add derived fields based on data type."""
        enhanced = record.copy()
        
        try:
            if data_type == 'flights':
                # Calculate flight duration
                if 'scheduled_departure' in record and 'scheduled_arrival' in record:
                    dep = record['scheduled_departure']
                    arr = record['scheduled_arrival']
                    if isinstance(dep, str):
                        dep = datetime.fromisoformat(dep.replace('Z', '+00:00'))
                    if isinstance(arr, str):
                        arr = datetime.fromisoformat(arr.replace('Z', '+00:00'))
                    
                    duration = (arr - dep).total_seconds() / 60  # minutes
                    enhanced['flight_duration'] = int(duration)
                    
                # Generate route string
                if 'departure_airport' in record and 'arrival_airport' in record:
                    enhanced['route'] = f"{record['departure_airport']}-{record['arrival_airport']}"
                    
                # Calculate distance (simplified estimation)
                enhanced['distance'] = self._estimate_flight_distance(
                    record.get('departure_airport'), record.get('arrival_airport')
                )
                
            elif data_type == 'crew':
                # Calculate availability score
                hours_worked = record.get('hours_worked_today', 0)
                enhanced['availability_score'] = max(0.0, 1.0 - (hours_worked / 14.0))  # 14 hour limit
                
                # Determine certification status
                enhanced['certification_status'] = 'CURRENT'  # Simplified
                
            elif data_type == 'weather':
                # Calculate impact score based on conditions
                conditions = record.get('conditions', '').upper()
                if conditions in ['THUNDERSTORM', 'FOG', 'SNOW']:
                    impact_score = 0.8
                elif conditions in ['RAIN', 'WINDY']:
                    impact_score = 0.5
                else:
                    impact_score = 0.1
                    
                enhanced['impact_score'] = impact_score
                enhanced['delay_probability'] = impact_score * 0.6
                
            elif data_type == 'aircraft':
                # Calculate maintenance urgency
                flight_hours = record.get('flight_hours_since_maintenance', 0)
                max_hours = 1000  # Simplified maintenance interval
                enhanced['maintenance_urgency'] = min(1.0, flight_hours / max_hours)
                
                # Calculate utilization score
                enhanced['utilization_score'] = 0.75  # Simplified
                
            elif data_type == 'gates':
                # Calculate utilization rate (simplified)
                enhanced['utilization_rate'] = 0.65  # Simplified
                enhanced['turnaround_efficiency'] = 0.85  # Simplified
                
        except Exception as e:
            logger.warning(f"Error adding derived fields for {data_type}", error=str(e))
            
        return enhanced

    def _estimate_flight_distance(self, dep_airport: str, arr_airport: str) -> int:
        """Estimate flight distance between airports (simplified)."""
        if not dep_airport or not arr_airport:
            return 0
            
        # Simplified distance estimation based on airport codes
        # In real implementation, this would use actual coordinates
        distance_map = {
            ('ORD', 'LAX'): 1745, ('LAX', 'ORD'): 1745,
            ('ORD', 'JFK'): 740, ('JFK', 'ORD'): 740,
            ('LAX', 'JFK'): 2445, ('JFK', 'LAX'): 2445,
            ('ORD', 'ATL'): 606, ('ATL', 'ORD'): 606,
            ('ORD', 'DFW'): 802, ('DFW', 'ORD'): 802,
        }
        
        return distance_map.get((dep_airport, arr_airport), 1000)  # Default distance

    async def _enhance_with_ai(self, record: Dict[str, Any], data_type: str) -> Dict[str, Any]:
        """Use AI to enhance record with additional insights."""
        try:
            # For demonstration, we'll add simple AI-generated insights
            # In full implementation, this would use more sophisticated AI analysis
            
            if data_type == 'flights':
                # AI-generated operational insights
                delay_risk = 'LOW'
                if record.get('distance', 0) > 2000:
                    delay_risk = 'MEDIUM'
                    
                record['ai_delay_risk'] = delay_risk
                record['ai_confidence'] = 0.75
                
            elif data_type == 'weather':
                # AI-generated weather impact assessment
                conditions = record.get('conditions', '')
                if 'STORM' in conditions:
                    record['ai_operational_impact'] = 'SEVERE'
                    record['ai_recommendation'] = 'Consider flight delays or cancellations'
                else:
                    record['ai_operational_impact'] = 'MINIMAL'
                    record['ai_recommendation'] = 'Normal operations'
                    
            # Add AI processing timestamp
            record['ai_enhanced_at'] = datetime.now()
            
        except Exception as e:
            logger.warning(f"AI enhancement failed for {data_type}", error=str(e))
            
        return record

    async def _calculate_quality_improvements(self, raw_data: List[Dict], 
                                           transformed_data: List[Dict]) -> int:
        """Calculate number of quality improvements made during transformation."""
        improvements = 0
        
        for i, (raw, transformed) in enumerate(zip(raw_data, transformed_data)):
            # Count fields added or corrected
            raw_fields = set(raw.keys())
            transformed_fields = set(transformed.keys())
            
            new_fields = transformed_fields - raw_fields
            improvements += len(new_fields)
            
            # Count normalization improvements (simplified)
            for field in raw_fields & transformed_fields:
                if raw.get(field) != transformed.get(field):
                    improvements += 1
                    
        return improvements

    async def _load_transformed_data(self, data_type: str, 
                                   transformed_data: List[Dict[str, Any]]) -> List[str]:
        """Load transformed data into transform database."""
        try:
            if not transformed_data:
                return []

            loaded_ids = await db_manager.insert_transform_data(data_type, transformed_data)
            logger.info(f"Loaded {len(loaded_ids)} {data_type} records into transform database")
            return loaded_ids
        except Exception as e:
            logger.error(f"Error loading {data_type} data", error=str(e))
            return []

    async def _generate_data_insights(self, etl_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate AI-powered insights from ETL processing results."""
        try:
            # Prepare summary for AI analysis
            summary = {
                'total_data_types': len(etl_results),
                'processing_summary': {}
            }
            
            for data_type, result in etl_results.items():
                summary['processing_summary'][data_type] = {
                    'extracted': result.get('extracted_count', 0),
                    'processed': result.get('processed_count', 0),
                    'loaded': result.get('loaded_count', 0),
                    'quality_improvements': result.get('quality_improvements', 0)
                }
            
            # Use AI to generate insights
            prompt = f"""
            You are an AI data analyst for an airline operational system.
            
            Analyze the following ETL processing results and provide insights:
            
            Processing Summary:
            {json.dumps(summary, indent=2)}
            
            Provide insights on:
            1. Data processing efficiency
            2. Quality improvement opportunities
            3. Potential data integration issues
            4. Recommendations for optimization
            5. Impact on downstream analytics
            
            Focus on operational implications and actionable insights.
            """
            
            response = self.ollama_client.generate(
                model=self.config['model_name'],
                prompt=prompt,
                options={
                    'temperature': 0.4,
                    'max_tokens': 1000
                }
            )
            
            insights_text = response['response']
            
            return {
                'processing_summary': summary,
                'ai_insights': insights_text,
                'recommendations': self._extract_recommendations(insights_text),
                'generated_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error("Error generating data insights", error=str(e))
            return {
                'error': str(e),
                'generated_at': datetime.now().isoformat()
            }

    def _extract_recommendations(self, insights_text: str) -> List[str]:
        """Extract actionable recommendations from AI insights."""
        # Simple recommendation extraction (in full implementation, would use NLP)
        recommendations = []
        
        if 'quality' in insights_text.lower():
            recommendations.append("Implement additional data quality checks")
        if 'efficiency' in insights_text.lower():
            recommendations.append("Optimize transformation algorithms")
        if 'integration' in insights_text.lower():
            recommendations.append("Review data integration processes")
            
        return recommendations

    def _update_stats(self, workflow_results: Dict[str, Any]):
        """Update internal processing statistics."""
        self.processing_stats['total_extractions'] += len(workflow_results.get('results', {}))
        
        if workflow_results.get('overall_status') == 'success':
            self.processing_stats['successful_transformations'] += 1
            
        # Sum quality improvements across all data types
        quality_improvements = sum(
            result.get('quality_improvements', 0) 
            for result in workflow_results.get('results', {}).values()
        )
        self.processing_stats['data_quality_improvements'] += quality_improvements
        
        # Count load operations
        load_operations = sum(
            1 for result in workflow_results.get('results', {}).values()
            if result.get('loaded_count', 0) > 0
        )
        self.processing_stats['load_operations'] += load_operations

    async def _record_etl_metrics(self, workflow_results: Dict[str, Any], start_time: datetime):
        """Record ETL performance metrics."""
        processing_time = (datetime.now() - start_time).total_seconds()
        
        metrics = [
            {
                'metric_type': 'ETL_DURATION',
                'metric_category': 'AGENT',
                'entity_name': 'etl_agent',
                'metric_value': processing_time,
                'metric_unit': 'seconds',
                'context_data': {
                    'workflow_id': workflow_results['workflow_id'],
                    'data_types': workflow_results['data_types_processed']
                }
            },
            {
                'metric_type': 'RECORDS_TRANSFORMED',
                'metric_category': 'AGENT',
                'entity_name': 'etl_agent',
                'metric_value': workflow_results['total_records_processed'],
                'metric_unit': 'count',
                'context_data': {
                    'workflow_id': workflow_results['workflow_id']
                }
            },
            {
                'metric_type': 'QUALITY_IMPROVEMENTS',
                'metric_category': 'AGENT',
                'entity_name': 'etl_agent',
                'metric_value': sum(
                    result.get('quality_improvements', 0) 
                    for result in workflow_results.get('results', {}).values()
                ),
                'metric_unit': 'count',
                'context_data': {
                    'workflow_id': workflow_results['workflow_id']
                }
            }
        ]
        
        for metric in metrics:
            await db_manager.record_performance_metric(metric)

    async def get_processing_summary(self) -> Dict[str, Any]:
        """Get current ETL processing summary and statistics."""
        return {
            'agent_id': self.agent_id,
            'statistics': self.processing_stats.copy(),
            'transformation_rules_count': len(self.transformation_rules),
            'supported_data_types': list(self.transformation_rules.keys()),
            'timestamp': datetime.now().isoformat()
        }

    async def simulate_etl_test(self) -> Dict[str, Any]:
        """Simulate ETL processing for testing purposes."""
        logger.info("Starting simulated ETL test")
        
        # Process a subset of data types for testing
        test_data_types = ['flights', 'crew', 'weather']
        
        result = await self.process_etl_workflow(test_data_types)
        
        logger.info("Simulated ETL test completed",
                   status=result['overall_status'],
                   total_records=result['total_records_processed'])
        
        return result

# Command line interface for testing
if __name__ == "__main__":
    import sys
    
    async def main():
        agent = ETLAgent()
        
        if len(sys.argv) > 1 and sys.argv[1] == '--test':
            print("🔄 Running ETL Agent Test")
            print("=" * 50)
            
            # Run simulation test
            result = await agent.simulate_etl_test()
            
            print(f"Status: {result['overall_status']}")
            print(f"Total Records Processed: {result['total_records_processed']}")
            print(f"Processing Time: {result['processing_time']:.2f} seconds")
            
            # Show detailed results
            print("\nETL Results by Data Type:")
            for data_type, type_result in result.get('results', {}).items():
                print(f"  {data_type}:")
                print(f"    Extracted: {type_result['extracted_count']}")
                print(f"    Processed: {type_result['processed_count']}")
                print(f"    Loaded: {type_result['loaded_count']}")
                print(f"    Quality Improvements: {type_result['quality_improvements']}")
                
            # Show insights
            insights = result.get('data_insights', {})
            if insights and 'ai_insights' in insights:
                print(f"\nAI Insights:")
                print(insights['ai_insights'][:500] + "..." if len(insights['ai_insights']) > 500 else insights['ai_insights'])
                
            # Show agent statistics
            summary = await agent.get_processing_summary()
            print(f"\nAgent Statistics:")
            for key, value in summary['statistics'].items():
                print(f"  {key}: {value}")
                
        else:
            print("Usage: python etl_agent.py --test")
    
    asyncio.run(main())
