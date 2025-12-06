#!/usr/bin/env python3
"""
Interactive Test Menu for Multi-Agent AI Recovery System
Easy-to-use menu for running test scenarios
"""
import os
import sys

def clear_screen():
    os.system('clear' if os.name != 'nt' else 'cls')

def print_menu():
    clear_screen()
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║   Multi-Agent AI Recovery System - Interactive Test Menu       ║")
    print("╚════════════════════════════════════════════════════════════════╝")
    print()
    print("🌐 Web UI: http://localhost:8000")
    print()
    print("┌────────────────────────────────────────────────────────────────┐")
    print("│                      TEST SCENARIOS                            │")
    print("├────────────────────────────────────────────────────────────────┤")
    print("│  1. ⛈️  Weather Disruption (High, ~90s)                         │")
    print("│  2. 🚑  Crew Shortage (Critical, ~85s)                         │")
    print("│  3. 🔧  Aircraft Maintenance (Medium, ~88s)                    │")
    print("│  4. 🚪  Gate Conflict (Low, ~80s)                              │")
    print("│  5. 🛑  ATC Ground Stop (Critical, ~95s)                       │")
    print("│  6. 🌪️  Perfect Storm (Critical, ~100s)                         │")
    print("├────────────────────────────────────────────────────────────────┤")
    print("│                      TEST SUITES                               │")
    print("├────────────────────────────────────────────────────────────────┤")
    print("│  Q. Quick Test Suite (First 3 scenarios)                       │")
    print("│  A. All Scenarios (Complete test suite)                        │")
    print("├────────────────────────────────────────────────────────────────┤")
    print("│                      INFORMATION                               │")
    print("├────────────────────────────────────────────────────────────────┤")
    print("│  H. Help & Documentation                                       │")
    print("│  S. System Status                                              │")
    print("│  L. View Logs                                                  │")
    print("│  X. Exit                                                       │")
    print("└────────────────────────────────────────────────────────────────┘")
    print()

def show_scenario_details(num):
    scenarios = {
        1: {
            "name": "Weather Disruption - Thunderstorm ⛈️",
            "type": "WEATHER_DELAY",
            "severity": "high",
            "resources": "Flights, Gates, Crew",
            "desc": "Severe thunderstorm with 50mph winds and poor visibility"
        },
        2: {
            "name": "Crew Shortage - Medical Emergency 🚑",
            "type": "CREW_SHORTAGE",
            "severity": "critical",
            "resources": "Crew, Flights",
            "desc": "5 pilots and 8 flight attendants unavailable due to food poisoning"
        },
        3: {
            "name": "Aircraft Maintenance - Unscheduled 🔧",
            "type": "AIRCRAFT_MAINTENANCE",
            "severity": "medium",
            "resources": "Aircraft, Flights, Gates",
            "desc": "3 Boeing 737s grounded for hydraulic system maintenance"
        },
        4: {
            "name": "Gate Conflict - Terminal Overcrowding 🚪",
            "type": "GATE_CONFLICT",
            "severity": "low",
            "resources": "Gates, Flights",
            "desc": "Gate congestion at Terminal B with delayed departures"
        },
        5: {
            "name": "Air Traffic Control - Ground Stop 🛑",
            "type": "AIR_TRAFFIC_CONTROL",
            "severity": "critical",
            "resources": "Flights, Crew, Gates, Aircraft",
            "desc": "FAA ground stop for 2 hours affecting all departures"
        },
        6: {
            "name": "Multiple Issues - Perfect Storm 🌪️",
            "type": "WEATHER_DELAY",
            "severity": "critical",
            "resources": "All Resources",
            "desc": "Weather + Crew Shortage + Maintenance affecting 45+ flights"
        }
    }
    
    if num in scenarios:
        s = scenarios[num]
        print(f"\n{'='*65}")
        print(f"📋 {s['name']}")
        print(f"{'='*65}")
        print(f"Type:         {s['type']}")
        print(f"Severity:     {s['severity'].upper()}")
        print(f"Resources:    {s['resources']}")
        print(f"Description:  {s['desc']}")
        print(f"{'='*65}\n")

def show_help():
    clear_screen()
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║                      HELP & DOCUMENTATION                      ║")
    print("╚════════════════════════════════════════════════════════════════╝")
    print()
    print("📚 AVAILABLE DOCUMENTATION:")
    print()
    print("  • TEST_SCENARIOS.md       - Detailed test scenarios")
    print("  • QUICK_TEST_GUIDE.txt    - Quick reference guide")
    print("  • SYSTEM_STATUS.md        - System status and architecture")
    print()
    print("🧪 HOW TO TEST:")
    print()
    print("  1. Ensure web_ui.py is running")
    print("  2. Open http://localhost:8000 in browser")
    print("  3. Select a scenario from this menu OR")
    print("  4. Manually enter scenario in web UI")
    print()
    print("📊 WHAT EACH SCENARIO TESTS:")
    print()
    print("  Scenario 1-3: Quick validation (~5 min total)")
    print("  Scenario 4-6: Advanced testing (~5 min total)")
    print("  Quick Suite:  Automated test of first 3")
    print("  All Suite:    Complete automated testing")
    print()
    print("⏱️  EXPECTED TIMING:")
    print()
    print("  • Low Severity:     75-85 seconds")
    print("  • Medium Severity:  85-92 seconds")
    print("  • High/Critical:    90-100 seconds")
    print()
    print("✨ AGENT EXECUTION ORDER:")
    print()
    print("  1. Data Ingestion (<1s)")
    print("  2. ETL (<1s)")
    print("  3. Predictor AI (~30s) ← Ollama")
    print("  4. Policy (<1s)")
    print("  5. Optimizer (~1s) ← OR-Tools MILP")
    print("  6. Simulator (<1s)")
    print("  7. Explainer AI (~30s) ← Ollama")
    print()
    input("\nPress Enter to return to menu...")

def check_system():
    import requests
    print("\n🔍 Checking system status...\n")
    
    try:
        # Check web UI
        print("  Checking Web UI...", end=" ")
        response = requests.get("http://localhost:8000/api/auth/status", timeout=3)
        if response.status_code == 200:
            print("✅ Online")
        else:
            print(f"⚠️  Status: {response.status_code}")
        
        # Check workflows
        print("  Checking Workflows API...", end=" ")
        response = requests.get("http://localhost:8000/api/workflows", timeout=3)
        if response.status_code == 200:
            workflows = response.json()
            print(f"✅ {len(workflows)} workflows found")
        else:
            print("⚠️  Error")
        
        print("\n✅ System is operational and ready for testing!")
        
    except requests.exceptions.ConnectionError:
        print("❌ FAILED - Cannot connect")
        print("\n⚠️  Please start the web UI:")
        print("     python web_ui.py")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print()
    input("Press Enter to return to menu...")

def run_scenario(num):
    show_scenario_details(num)
    print("🚀 Launching scenario...")
    print()
    print("Options:")
    print("  1. Run via automated script")
    print("  2. Open web UI for manual testing")
    print("  3. Cancel")
    print()
    
    choice = input("Select option (1-3): ").strip()
    
    if choice == "1":
        os.system(f"python run_test_scenarios.py --scenario {num}")
        input("\nPress Enter to return to menu...")
    elif choice == "2":
        import webbrowser
        webbrowser.open("http://localhost:8000")
        print("\n✓ Web UI opened in browser")
        print("📝 Copy the scenario details shown above into the form")
        input("\nPress Enter to return to menu...")
    else:
        print("Cancelled")

def run_quick_suite():
    print("\n🚀 Running Quick Test Suite (Scenarios 1-3)")
    print("   Expected time: ~5 minutes\n")
    confirm = input("Continue? (y/n): ").strip().lower()
    if confirm == 'y':
        os.system("python run_test_scenarios.py")
    input("\nPress Enter to return to menu...")

def run_all_suite():
    print("\n🚀 Running Complete Test Suite (All 6 Scenarios)")
    print("   Expected time: ~10 minutes\n")
    confirm = input("Continue? (y/n): ").strip().lower()
    if confirm == 'y':
        os.system("python run_test_scenarios.py --all")
    input("\nPress Enter to return to menu...")

def view_logs():
    print("\n📋 Recent Logs:")
    print("\nTo view live logs, check the terminal where web_ui.py is running")
    print("\nOr use: tail -f /path/to/logfile (if logging to file)")
    input("\nPress Enter to return to menu...")

def main():
    while True:
        print_menu()
        choice = input("Select option: ").strip().upper()
        
        if choice in ['1', '2', '3', '4', '5', '6']:
            run_scenario(int(choice))
        elif choice == 'Q':
            run_quick_suite()
        elif choice == 'A':
            run_all_suite()
        elif choice == 'H':
            show_help()
        elif choice == 'S':
            check_system()
        elif choice == 'L':
            view_logs()
        elif choice == 'X':
            print("\n👋 Goodbye!\n")
            sys.exit(0)
        else:
            print("\n❌ Invalid option. Press Enter to continue...")
            input()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!\n")
        sys.exit(0)
