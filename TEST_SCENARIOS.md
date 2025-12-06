# 🧪 Multi-Agent AI Recovery System - UI Test Scenarios

## Test Scenarios for Web UI Testing

### Scenario 1: Weather Disruption - Thunderstorm ⛈️
**Severity:** High  
**Description:** Severe thunderstorm with high winds causing multiple flight delays and cancellations  
**Affected Resources:** ✅ Flights, ✅ Gates, ✅ Crew  
**Expected Processing Time:** ~90 seconds  
**Expected Agents:** All 7 agents should execute in sequence  

**Test Details:**
```
Type: WEATHER_DELAY
Severity: high
Description: Severe thunderstorm with 50mph winds and poor visibility affecting departure and arrival operations. Lightning detected within 5 miles of airport.
Affected Resources: flights, gates, crew
```

**Expected Results:**
- Predictor should forecast 15-25 affected flights
- Optimizer should generate crew reassignments
- Policy should validate FAA weather regulations
- Explainer should provide clear recovery instructions

---

### Scenario 2: Crew Shortage - Medical Emergency 🚑
**Severity:** Critical  
**Description:** Multiple crew members unavailable due to medical emergency requiring immediate replacement  
**Affected Resources:** ✅ Crew, ✅ Flights  
**Expected Processing Time:** ~85 seconds  
**Expected Behavior:** High urgency workflow  

**Test Details:**
```
Type: CREW_SHORTAGE
Severity: critical
Description: Emergency crew shortage - 5 pilots and 8 flight attendants unavailable due to food poisoning outbreak. Immediate replacement required for 12 scheduled flights in next 4 hours.
Affected Resources: crew, flights
```

**Expected Results:**
- Predictor should identify cascading flight delays
- Optimizer should find optimal crew replacements from standby pool
- Policy should validate crew rest requirements and certifications
- Simulator should test backup crew scenarios

---

### Scenario 3: Aircraft Maintenance - Unscheduled Inspection 🔧
**Severity:** Medium  
**Description:** Three aircraft grounded for unscheduled maintenance requiring aircraft swaps  
**Affected Resources:** ✅ Aircraft, ✅ Flights, ✅ Gates  
**Expected Processing Time:** ~88 seconds  

**Test Details:**
```
Type: AIRCRAFT_MAINTENANCE
Severity: medium
Description: Unscheduled maintenance required on 3 Boeing 737s due to hydraulic system alerts. Aircraft must be immediately grounded. Need to reassign 8 scheduled flights to alternate aircraft.
Affected Resources: aircraft, flights, gates
```

**Expected Results:**
- Predictor should analyze maintenance impact timeline
- Optimizer should generate aircraft swap plan
- Simulator should test maintenance window scenarios
- Policy should validate maintenance regulations

---

### Scenario 4: Gate Conflict - Terminal Overcrowding 🚪
**Severity:** Low  
**Description:** Gate assignment conflicts due to delayed departures causing terminal congestion  
**Affected Resources:** ✅ Gates, ✅ Flights  
**Expected Processing Time:** ~80 seconds  

**Test Details:**
```
Type: GATE_CONFLICT
Severity: low
Description: Gate congestion at Terminal B - 4 delayed departures occupying gates needed for incoming flights. Ground operations requesting immediate gate reassignments to avoid further delays.
Affected Resources: gates, flights
```

**Expected Results:**
- Predictor should forecast minimal cascading effects
- Optimizer should generate optimal gate reassignments
- Simulator should validate turnaround times
- Lower processing priority compared to critical scenarios

---

### Scenario 5: Air Traffic Control - Ground Stop 🛑
**Severity:** Critical  
**Description:** ATC ground stop issued for 2 hours affecting all departures  
**Affected Resources:** ✅ Flights, ✅ Crew, ✅ Gates, ✅ Aircraft  
**Expected Processing Time:** ~95 seconds  
**Expected Behavior:** All resources affected, complex optimization  

**Test Details:**
```
Type: AIR_TRAFFIC_CONTROL
Severity: critical
Description: FAA ground stop issued for next 2 hours due to severe weather in airspace. All departures halted. 35 flights affected. Need comprehensive recovery plan for crew duty times, gate assignments, and passenger connections.
Affected Resources: flights, crew, gates, aircraft
```

**Expected Results:**
- Predictor should model 2+ hour recovery timeline
- Optimizer should handle complex multi-resource problem
- Policy should validate crew duty time limits
- Explainer should provide detailed passenger communication plan

---

### Scenario 6: Multiple Cascading Issues - Perfect Storm 🌪️
**Severity:** Critical  
**Description:** Combination of weather, crew shortage, and maintenance issues  
**Affected Resources:** ✅ All (Flights, Crew, Aircraft, Gates)  
**Expected Processing Time:** ~100 seconds  
**Expected Behavior:** Most complex scenario, all agents working intensively  

**Test Details:**
```
Type: WEATHER_DELAY
Severity: critical
Description: Perfect storm scenario - Severe weather delays combined with crew shortage (3 crews unavailable) and 2 aircraft maintenance issues. 45+ flights affected with cascading delays across next 6 hours. Emergency response required.
Affected Resources: flights, crew, aircraft, gates
```

**Expected Results:**
- Predictor should identify extensive cascading effects
- Optimizer should generate comprehensive multi-resource recovery plan
- All agents should show extended processing times
- Explainer should provide detailed step-by-step recovery procedure

---

## 🎯 Testing Checklist

### For Each Scenario:

#### Before Running:
- [ ] Web UI is loaded at http://localhost:8000
- [ ] Browser console is open (F12) to monitor WebSocket messages
- [ ] All 7 agents show "Active" status in the dashboard
- [ ] No existing workflows in progress

#### During Execution:
- [ ] Form submission successful
- [ ] Real-time progress panel appears
- [ ] Agent activity tracker shows current agent
- [ ] Workflow visualization updates in real-time
- [ ] WebSocket connection remains stable
- [ ] No JavaScript errors in console

#### After Completion:
- [ ] Workflow status shows "COMPLETED"
- [ ] All 7 agent nodes show checkmarks
- [ ] Processing time displayed (should be 80-100 seconds)
- [ ] Workflow appears in "Recent Workflows" section
- [ ] Results can be viewed in Results page
- [ ] Database shows new entries in agent_decisions table

### Expected Agent Sequence:
1. ✅ Data Ingestion Agent (< 1s)
2. ✅ ETL Agent (< 1s)
3. ✅ Predictor Agent (~30s with AI)
4. ✅ Policy Agent (< 1s)
5. ✅ Optimizer Agent (~1s with MILP)
6. ✅ Simulator Agent (< 1s)
7. ✅ Explainer Agent (~30s with AI)

---

## 🔍 What to Look For

### Success Indicators:
✅ No "mock optimizer" warnings in logs
✅ All 7 agents execute in sequence
✅ Real-time activity tracker updates smoothly
✅ Database logging occurs without errors
✅ AI models (Predictor + Explainer) show processing activity
✅ Workflow completes with "completed" status
✅ Clear, human-readable explanations generated

### Red Flags:
❌ Segmentation faults (OR-Tools)
❌ Database connection errors
❌ Agent timeout or hanging
❌ WebSocket disconnections
❌ Missing agent execution
❌ Error messages in UI or console

---

## 📊 Performance Benchmarks

### Expected Timings:
- **Light Scenario** (Low severity, 1-2 resources): 75-85 seconds
- **Medium Scenario** (Medium severity, 2-3 resources): 85-92 seconds
- **Heavy Scenario** (High/Critical, 3-4 resources): 90-100 seconds

### Agent Processing Times:
- Data Ingestion: < 0.5s
- ETL: < 0.5s
- **Predictor (AI)**: 25-35s ⏱️
- Policy: < 0.5s
- Optimizer (MILP): 0.5-2s
- Simulator: < 0.5s
- **Explainer (AI)**: 25-35s ⏱️

**Note:** AI agents (Predictor & Explainer) use Ollama and take the most time

---

## 🚀 Quick Test Commands

### Test via UI:
1. Open http://localhost:8000
2. Fill out the "Run Disruption Scenario" form
3. Click "Launch Scenario"
4. Watch real-time progress

### Test via API:
```bash
python test_web_api.py
```

### Monitor Logs:
```bash
# In terminal where web_ui.py is running
# Watch for agent execution sequence and timing
```

---

## 💡 Tips for Testing

1. **Test in order** - Start with Scenario 1, progress to Scenario 6
2. **Wait between tests** - Allow 2-3 minutes between scenarios
3. **Monitor resources** - Check CPU/memory during AI processing
4. **Check database** - Verify entries in agent_decisions table
5. **Test WebSocket** - Open browser console to see real-time messages
6. **Try different browsers** - Test in Chrome, Firefox, Safari
7. **Mobile responsive** - Test on different screen sizes

---

## 🎓 Learning Outcomes

After completing all test scenarios, you should see:
- How different severity levels affect processing
- How agents coordinate in the workflow
- Real-time progress tracking in action
- AI models (Ollama) processing disruptions
- Mathematical optimization (OR-Tools) generating plans
- Complete system working end-to-end

---

**Happy Testing! 🧪✨**
