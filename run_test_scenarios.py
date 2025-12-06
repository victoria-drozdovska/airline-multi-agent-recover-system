#!/usr/bin/env python3
"""
Automated UI Test Scenarios for Multi-Agent AI Recovery System
Runs comprehensive test scenarios through the API
"""
import requests
import time
import json
from datetime import datetime
import os

USERNAME = os.getenv("UI_USERNAME", "admin")
PASSWORD = os.getenv("UI_PASSWORD", "AirlineRecovery2025!")
BASE_URL = "http://localhost:8000"
SEED_PATH = os.getenv("SEED_PATH", "data/seed_sources")

session = requests.Session()

def login():
    """Authenticate with the API"""
    print(f"   Attempting login with username: {USERNAME}")
    payload = {"username": USERNAME, "password": PASSWORD}
    
    resp = session.post(
        f"{BASE_URL}/api/auth/login",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    
    print(f"   Response status: {resp.status_code}")
    print(f"   Response headers: {dict(resp.headers)}")
    
    if resp.status_code != 200:
        print(f"   Response body: {resp.text}")
        print(f"   Request headers sent: {resp.request.headers}")
        print(f"   Request body sent: {resp.request.body}")
        raise RuntimeError(f"Login failed: {resp.status_code} {resp.text}")
    
    # The token is returned in the response, but we need to set it as a cookie
    response_data = resp.json()
    token = response_data.get("token")
    
    if token:
        # Set the session token as a cookie for future requests
        session.cookies.set("session_token", token)
        print(f"   Session token set: {token[:20]}...")
    
    return response_data

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def print_header(text):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(70)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.ENDC}\n")

def print_scenario(number, name, emoji):
    print(f"\n{Colors.CYAN}{Colors.BOLD}📋 Scenario {number}: {name} {emoji}{Colors.ENDC}")
    print(f"{Colors.CYAN}{'-'*70}{Colors.ENDC}")

def print_success(text):
    print(f"{Colors.GREEN}✅ {text}{Colors.ENDC}")

def print_warning(text):
    print(f"{Colors.YELLOW}⚠️  {text}{Colors.ENDC}")

def print_error(text):
    print(f"{Colors.RED}❌ {text}{Colors.ENDC}")

def print_info(text):
    print(f"{Colors.BLUE}ℹ️  {text}{Colors.ENDC}")

def load_seed_via_api(path: str = SEED_PATH):
    """Load baseline seed via API (requires auth)."""
    try:
        print_info(f"Loading seed from {path} ...")
        resp = session.post(
            f"{BASE_URL}/api/seed/load",
            json={"path": path},
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        if resp.status_code != 200:
            print_warning(f"Seed load failed: {resp.status_code} {resp.text}")
            return False
        data = resp.json()
        status = data.get("status")
        if status != "ok":
            print_warning(f"Seed load response not ok: {data}")
            return False
        total = data.get("result", {}).get("total_records")
        print_success(f"Seed loaded successfully (total records: {total})")
        return True
    except Exception as e:
        print_warning(f"Seed load error: {e}")
        return False

# Test scenarios
SCENARIOS = [
    {
        "id": 1,
        "name": "Weather Disruption - Thunderstorm",
        "emoji": "⛈️",
        "data": {
            "type": "weather",
            "severity": "high",
            "description": "Severe thunderstorm with 50mph winds and poor visibility affecting departure and arrival operations. Lightning detected within 5 miles of airport.",
            "affected_resources": ["flights", "gates", "crew"]
        },
        "expected_time": 90
    },
    {
        "id": 2,
        "name": "Crew Shortage - Medical Emergency",
        "emoji": "🚑",
        "data": {
            "type": "crew",
            "severity": "critical",
            "description": "Emergency crew shortage - 5 pilots and 8 flight attendants unavailable due to food poisoning outbreak. Immediate replacement required for 12 scheduled flights in next 4 hours.",
            "affected_resources": ["crew", "flights"]
        },
        "expected_time": 85
    },
    {
        "id": 3,
        "name": "Aircraft Maintenance - Unscheduled",
        "emoji": "🔧",
        "data": {
            "type": "aircraft",
            "severity": "medium",
            "description": "Unscheduled maintenance required on 3 Boeing 737s due to hydraulic system alerts. Aircraft must be immediately grounded. Need to reassign 8 scheduled flights to alternate aircraft.",
            "affected_resources": ["aircraft", "flights", "gates"]
        },
        "expected_time": 88
    },
    {
        "id": 4,
        "name": "Gate Conflict - Terminal Overcrowding",
        "emoji": "🚪",
        "data": {
            "type": "gate",
            "severity": "low",
            "description": "Gate congestion at Terminal B - 4 delayed departures occupying gates needed for incoming flights. Ground operations requesting immediate gate reassignments to avoid further delays.",
            "affected_resources": ["gates", "flights"]
        },
        "expected_time": 80
    },
    {
        "id": 5,
        "name": "Air Traffic Control - Ground Stop",
        "emoji": "🛑",
        "data": {
            "type": "atc",
            "severity": "critical",
            "description": "FAA ground stop issued for next 2 hours due to severe weather in airspace. All departures halted. 35 flights affected. Need comprehensive recovery plan for crew duty times, gate assignments, and passenger connections.",
            "affected_resources": ["flights", "crew", "gates", "aircraft"]
        },
        "expected_time": 95
    },
    {
        "id": 6,
        "name": "Multiple Cascading Issues - Perfect Storm",
        "emoji": "🌪️",
        "data": {
            "type": "weather",
            "severity": "critical",
            "description": "Perfect storm scenario - Severe weather delays combined with crew shortage (3 crews unavailable) and 2 aircraft maintenance issues. 45+ flights affected with cascading delays across next 6 hours. Emergency response required.",
            "affected_resources": ["flights", "crew", "aircraft", "gates"]
        },
        "expected_time": 100
    }
]

def check_system_status():
    """Check if the system is online and ready"""
    try:
        # Use the health endpoint instead which doesn't require auth
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        return response.status_code == 200
    except:
        return False

def trigger_scenario(scenario_data):
    """Trigger a disruption scenario"""
    try:
        response = session.post(
            f"{BASE_URL}/api/scenarios/run",
            json=scenario_data,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            print_error(f"API Error: {response.status_code}")
            print(f"Response: {response.text}")
            return None
    except Exception as e:
        print_error(f"Request failed: {e}")
        return None

def check_workflow_status(workflow_id, timeout=120):
    """Monitor workflow status until completion or timeout"""
    start_time = time.time()
    last_status = None
    dots = 0
    
    while time.time() - start_time < timeout:
        try:
            # Keep the read timeout short so a busy backend doesn't block the client loop
            response = session.get(f"{BASE_URL}/api/workflows/{workflow_id}", timeout=10)

            if response.status_code == 200:
                result = response.json()
                status = result.get('status')
                
                if status != last_status:
                    elapsed = time.time() - start_time
                    print(f"\n   Status: {status.upper()} (elapsed: {elapsed:.1f}s)")
                    last_status = status
                else:
                    # Print progress dots
                    print(".", end="", flush=True)
                    dots += 1
                    if dots % 60 == 0:
                        elapsed = time.time() - start_time
                        print(f" ({elapsed:.0f}s)")
                
                if status == 'completed':
                    processing_time = result.get('processing_time', time.time() - start_time)
                    return True, processing_time, result
                elif status in ('failed', 'error'):
                    return False, time.time() - start_time, result
            
            time.sleep(2)
        except Exception as e:
            print_warning(f"Status check error: {e}")
            time.sleep(2)
    
    return False, timeout, {'error': 'Timeout'}

def run_scenario_test(scenario, workflow_timeout=300):
    """Run a single scenario test"""
    print_scenario(scenario["id"], scenario["name"], scenario["emoji"])
    
    print_info(f"Type: {scenario['data']['type']}")
    print_info(f"Severity: {scenario['data']['severity'].upper()}")
    print_info(f"Resources: {', '.join(scenario['data']['affected_resources'])}")
    print_info(f"Description: {scenario['data']['description'][:80]}...")
    
    print(f"\n{Colors.YELLOW}🚀 Launching scenario...{Colors.ENDC}")
    
    # Trigger the scenario
    result = trigger_scenario(scenario["data"])
    
    if not result:
        print_error("Failed to trigger scenario")
        return False
    
    workflow_id = result.get('workflow_id')
    print_success(f"Scenario triggered! Workflow ID: {workflow_id}")
    
    expected_time = scenario["expected_time"]
    print(f"\n{Colors.YELLOW}⏳ Monitoring workflow (expected ~{expected_time}s)...{Colors.ENDC}")
    
    # Monitor workflow
    success, actual_time, workflow_result = check_workflow_status(workflow_id, timeout=workflow_timeout)
    
    print()  # New line after progress dots
    
    if success:
        print_success(f"Scenario completed successfully!")
        print_info(f"Processing time: {actual_time:.1f}s (expected ~{expected_time}s)")
        
        # Show deviation from expected time
        deviation = abs(actual_time - expected_time)
        deviation_pct = (deviation / expected_time) * 100
        
        if deviation_pct < 10:
            print_success(f"Performance: Within expected range ({deviation_pct:.1f}% deviation)")
        elif deviation_pct < 25:
            print_warning(f"Performance: Slightly off expected ({deviation_pct:.1f}% deviation)")
        else:
            print_warning(f"Performance: Significant deviation ({deviation_pct:.1f}% deviation)")
        
        return True
    else:
        print_error(f"Scenario failed or timed out after {actual_time:.1f}s")
        if 'error' in workflow_result:
            print_error(f"Error: {workflow_result['error']}")
        return False

def run_all_tests(test_all=False, workflow_timeout=300, load_seed=False):
    """Run all test scenarios"""
    print_header("Multi-Agent AI Recovery System - UI Test Suite")
    
    print(f"{Colors.BOLD}Test Configuration:{Colors.ENDC}")
    print(f"  Base URL: {BASE_URL}")
    print(f"  Total Scenarios: {len(SCENARIOS)}")
    print(f"  Mode: {'Full Test Suite' if test_all else 'Quick Test (First 3)'}")
    
    # Check system status
    print(f"\n{Colors.YELLOW}🔍 Checking system status...{Colors.ENDC}")
    if not check_system_status():
        print_error("System is not responding!")
        print_info("Please ensure web_ui.py is running on http://localhost:8000")
        return
    
    print_success("System is online and ready!")
    
    # Login
    print(f"\n{Colors.YELLOW}🔐 Logging in...{Colors.ENDC}")
    try:
        login()
        print_success("Successfully authenticated!")
    except Exception as e:
        print_error(f"Login failed: {e}")
        return

    if load_seed:
        load_seed_via_api()
    
    # Run scenarios
    scenarios_to_test = SCENARIOS if test_all else SCENARIOS[:3]
    results = []
    
    for i, scenario in enumerate(scenarios_to_test):
        if i > 0:
            wait_time = 5
            print(f"\n{Colors.YELLOW}⏸️  Waiting {wait_time} seconds before next scenario...{Colors.ENDC}")
            time.sleep(wait_time)
        
        success = run_scenario_test(scenario, workflow_timeout=workflow_timeout)
        results.append({
            'scenario': scenario['name'],
            'success': success
        })
    
    # Print summary
    print_header("Test Results Summary")
    
    total = len(results)
    passed = sum(1 for r in results if r['success'])
    failed = total - passed
    
    for i, result in enumerate(results):
        status = "✅ PASSED" if result['success'] else "❌ FAILED"
        color = Colors.GREEN if result['success'] else Colors.RED
        print(f"{color}{i+1}. {result['scenario']}: {status}{Colors.ENDC}")
    
    print(f"\n{Colors.BOLD}Final Score: {passed}/{total} scenarios passed{Colors.ENDC}")
    
    if passed == total:
        print(f"\n{Colors.GREEN}{Colors.BOLD}🎉 ALL TESTS PASSED! System is working perfectly!{Colors.ENDC}")
    elif passed > total / 2:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠️  PARTIAL SUCCESS - Some tests failed{Colors.ENDC}")
    else:
        print(f"\n{Colors.RED}{Colors.BOLD}❌ TESTS FAILED - System needs attention{Colors.ENDC}")
    
    print(f"\n{Colors.CYAN}💡 Tip: Check the web UI at {BASE_URL} for detailed results{Colors.ENDC}")
    print(f"{Colors.CYAN}💡 Review logs in terminal where web_ui.py is running{Colors.ENDC}")

def main():
    import argparse
    parser = argparse.ArgumentParser(description='Test Multi-Agent AI Recovery System UI')
    parser.add_argument('--all', action='store_true', help='Run all 6 test scenarios (default: first 3)')
    parser.add_argument('--scenario', type=int, choices=range(1, 7), help='Run specific scenario (1-6)')
    parser.add_argument('--timeout', type=int, default=300, help='Per-workflow timeout in seconds (default: 300)')
    parser.add_argument('--load-seed', action='store_true', help='Load baseline seed via API before running scenarios')
    
    args = parser.parse_args()
    
    if args.scenario:
        # Run specific scenario
        scenario = SCENARIOS[args.scenario - 1]
        print_header(f"Running Single Scenario Test #{args.scenario}")
        
        if not check_system_status():
            print_error("System is not responding!")
            return
        
        print_success("System is online and ready!")
        
        # Login
        print(f"\n{Colors.YELLOW}🔐 Logging in...{Colors.ENDC}")
        try:
            login()
            print_success("Successfully authenticated!")
        except Exception as e:
            print_error(f"Login failed: {e}")
            return
        
        if args.load_seed:
            load_seed_via_api()
        run_scenario_test(scenario, workflow_timeout=args.timeout)
    else:
        # Run test suite
        run_all_tests(test_all=args.all, workflow_timeout=args.timeout, load_seed=args.load_seed)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}⚠️  Test interrupted by user{Colors.ENDC}")
    except Exception as e:
        print(f"\n\n{Colors.RED}❌ Unexpected error: {e}{Colors.ENDC}")
        import traceback
        traceback.print_exc()
