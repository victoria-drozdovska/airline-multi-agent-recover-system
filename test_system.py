#!/usr/bin/env python3
"""
Multi-Agent AI Recovery System - End-to-End Testing Script

This script demonstrates the complete functionality of the multi-agent system
including data ingestion, ETL processing, optimization, and simulation.

Usage:
    python test_system.py
    python test_system.py --scenario weather_disruption
    python test_system.py --full-demo
"""

import asyncio
import json
import sys
import time
from datetime import datetime
from typing import Dict, Any

# Import all agents
from orchestrator_agent import OrchestratorAgent
from data_ingestion_agent import DataIngestionAgent
from etl_agent import ETLAgent
from database_manager import db_manager

async def run_complete_system_test():
    """Run a complete end-to-end system test."""
    
    print("🚀 Multi-Agent AI Recovery System - Complete Test")
    print("=" * 60)
    print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    try:
        # Initialize system components
        print("🔧 Initializing system components...")
        orchestrator = OrchestratorAgent()
        ingestion_agent = DataIngestionAgent()
        etl_agent = ETLAgent()
        
        # Start the system
        print("🔄 Starting multi-agent system...")
        startup_success = await orchestrator.start_system()
        
        if not startup_success:
            print("❌ System startup failed!")
            return False
            
        print("✅ System startup completed successfully\n")

        # Seed baseline operational state (lightweight day-of-ops snapshot)
        try:
            print("Seeding baseline operational state from data/airport_seed.json ...")
            seed_result = await ingestion_agent.load_seed_state("data/airport_seed.json")
            seed_status = seed_result.get("overall_status") or seed_result.get("status")
            print(f"Seed status: {seed_status}, total records: {seed_result.get('total_records')}")
        except Exception as e:
            print(f"⚠️  Seed load skipped/failed: {e}")
            seed_result = {}
        
        # Test 1: Data Ingestion
        print("📥 Test 1: Data Ingestion Agent")
        print("-" * 40)
        
        ingestion_result = await ingestion_agent.simulate_data_ingestion_test()
        print(f"Status: {ingestion_result['overall_status']}")
        print(f"Records Ingested: {ingestion_result['total_records']}")
        print(f"Processing Time: {ingestion_result['processing_time']:.2f}s")
        
        quality = ingestion_result.get('data_quality_assessment', {})
        print(f"Data Quality: {quality.get('quality_level', 'UNKNOWN')} "
              f"({quality.get('quality_score', 0):.3f})\n")
        
        # Test 2: ETL Processing
        print("⚙️ Test 2: ETL Agent")
        print("-" * 40)
        
        etl_result = await etl_agent.simulate_etl_test()
        print(f"Status: {etl_result['overall_status']}")
        print(f"Records Processed: {etl_result['total_records_processed']}")
        print(f"Processing Time: {etl_result['processing_time']:.2f}s\n")
        
        # Test 3: Disruption Scenarios
        scenarios = [
            ('weather_disruption', 'Weather-Related Disruption'),
            ('crew_shortage', 'Crew Shortage Scenario'),
            ('aircraft_maintenance', 'Aircraft Maintenance Issue')
        ]
        
        for scenario_id, scenario_name in scenarios:
            print(f"🌪️ Test 3.{scenarios.index((scenario_id, scenario_name)) + 1}: {scenario_name}")
            print("-" * 40)
            
            scenario_result = await orchestrator.simulate_disruption_scenario(scenario_id)
            
            print(f"Status: {scenario_result['status']}")
            print(f"Processing Time: {scenario_result['processing_time']:.2f}s")
            
            if scenario_result['status'] == 'completed':
                recommendations = scenario_result.get('recommendations', {})
                print(f"Confidence: {recommendations.get('confidence_level', 'unknown')}")
                print(f"Implementation Ready: {recommendations.get('implementation_ready', False)}")
                
                benefits = recommendations.get('expected_benefits', {})
                if benefits:
                    cost_savings = benefits.get('cost_savings', 0)
                    time_reduction = benefits.get('time_reduction', 0)
                    print(f"Cost Savings: ${cost_savings:,.2f}")
                    print(f"Time Reduction: {time_reduction} minutes")
            else:
                print(f"Error: {scenario_result.get('error', 'Unknown error')}")
                
            print()
        
        # Test 4: System Status and Health
        print("🔍 Test 4: System Status Check")
        print("-" * 40)
        
        system_status = await orchestrator.get_system_status()
        print(f"Overall Status: {system_status['system_status']}")
        print(f"Registered Agents: {system_status['agents']['total_registered']}")
        print(f"Healthy Agents: {system_status['agents']['healthy_agents']}")
        print(f"Database Status: {system_status['database_health']['overall_status']}")
        print(f"Active Workflows: {system_status['active_workflows']}\n")
        
        # Test 5: Performance Metrics
        print("📊 Test 5: Performance Summary")
        print("-" * 40)
        
        # Get agent summaries
        ingestion_summary = await ingestion_agent.get_current_state()
        etl_summary = await etl_agent.get_processing_summary()
        
        print("Data Ingestion Agent:")
        for key, value in ingestion_summary['statistics'].items():
            print(f"  {key}: {value}")
            
        print("\nETL Agent:")
        for key, value in etl_summary['statistics'].items():
            print(f"  {key}: {value}")
        
        print("\n✅ All system tests completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ System test failed: {str(e)}")
        return False
        
    finally:
        # Cleanup
        print("\n🧹 Cleaning up system resources...")
        await db_manager.close_connections()
        print("✅ Cleanup completed")

async def run_scenario_demo(scenario_type: str):
    """Run a specific scenario demonstration."""
    
    print(f"🎭 Scenario Demo: {scenario_type.replace('_', ' ').title()}")
    print("=" * 60)
    
    try:
        orchestrator = OrchestratorAgent()
        await orchestrator.start_system()
        
        print(f"🔄 Running {scenario_type} scenario...")
        
        result = await orchestrator.simulate_disruption_scenario(scenario_type)
        
        print("\n📋 Scenario Results:")
        print(f"Status: {result['status']}")
        print(f"Processing Time: {result['processing_time']:.2f} seconds")
        
        if result['status'] == 'completed':
            recommendations = result.get('recommendations', {})
            print(f"\n🎯 Recommendations:")
            print(f"Confidence Level: {recommendations.get('confidence_level', 'unknown')}")
            print(f"Implementation Ready: {recommendations.get('implementation_ready', False)}")
            
            benefits = recommendations.get('expected_benefits', {})
            if benefits:
                print(f"\n💰 Expected Benefits:")
                print(f"Cost Savings: ${benefits.get('cost_savings', 0):,.2f}")
                print(f"Time Reduction: {benefits.get('time_reduction', 0)} minutes")
                print(f"Passenger Impact: {benefits.get('passenger_impact', 'unknown')}")
                
            next_steps = recommendations.get('next_steps', [])
            if next_steps:
                print(f"\n📝 Next Steps:")
                for i, step in enumerate(next_steps, 1):
                    print(f"  {i}. {step}")
        else:
            print(f"❌ Scenario failed: {result.get('error', 'Unknown error')}")
            
    except Exception as e:
        print(f"❌ Scenario demo failed: {str(e)}")
        
    finally:
        await db_manager.close_connections()

def print_system_info():
    """Print system information and capabilities."""
    
    print("🤖 Multi-Agent AI Recovery System")
    print("=" * 60)
    print("System Components:")
    print("  🎯 Orchestrator Agent - Central workflow coordination")
    print("  📥 Data Ingestion Agent - Data collection and validation")
    print("  ⚙️ ETL Agent - Extract, Transform, Load operations")
    print("  📋 Policy Agent - Regulatory compliance validation")
    print("  🔮 Predictor Agent - Disruption forecasting")
    print("  🎯 Optimizer Agent - Resource optimization (MILP/CP-SAT)")
    print("  🧪 Simulator Agent - Recovery plan testing")
    print("  💬 Explainer Agent - Decision explanation")
    print()
    print("Database Components:")
    print("  🗄️ Staging Database - Raw operational data")
    print("  🗄️ Transform Database - Processed analytical data")
    print("  🗄️ Production Database - Optimized recovery plans")
    print()
    print("AI Integration:")
    print("  🧠 Ollama Local AI Models (3B-11B parameters)")
    print("  🔧 Model-specific optimization for each agent role")
    print("  📊 Real-time decision making and reasoning")
    print()
    print("Available Test Scenarios:")
    print("  🌪️ weather_disruption - Severe weather impact")
    print("  👥 crew_shortage - Crew availability issues")
    print("  ✈️ aircraft_maintenance - Aircraft maintenance needs")
    print()

async def main():
    """Main function to handle command line arguments and run tests."""
    
    if len(sys.argv) == 1:
        # Run complete system test
        await run_complete_system_test()
        
    elif len(sys.argv) == 2:
        arg = sys.argv[1]
        
        if arg == '--help' or arg == '-h':
            print_system_info()
            print("Usage:")
            print("  python test_system.py                    # Run complete system test")
            print("  python test_system.py --scenario TYPE    # Run specific scenario")
            print("  python test_system.py --full-demo        # Run comprehensive demo")
            print("  python test_system.py --info             # Show system information")
            
        elif arg == '--info':
            print_system_info()
            
        elif arg == '--full-demo':
            print_system_info()
            await asyncio.sleep(2)
            await run_complete_system_test()
            
        else:
            print("Unknown argument. Use --help for usage information.")
            
    elif len(sys.argv) == 3 and sys.argv[1] == '--scenario':
        scenario_type = sys.argv[2]
        valid_scenarios = ['weather_disruption', 'crew_shortage', 'aircraft_maintenance']
        
        if scenario_type in valid_scenarios:
            await run_scenario_demo(scenario_type)
        else:
            print(f"Invalid scenario type: {scenario_type}")
            print(f"Valid scenarios: {', '.join(valid_scenarios)}")
            
    else:
        print("Invalid arguments. Use --help for usage information.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n🛑 Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Test execution failed: {str(e)}")
