# 🧪 UI Testing Suite - Quick Start

## 📋 Available Test Resources

You now have **4 ways** to test the Multi-Agent AI Recovery System UI:

### 1. **Interactive Test Menu** (Easiest) ⭐
```bash
python interactive_test.py
```
- Beautiful menu-driven interface
- Run individual scenarios or full suites
- Check system status
- View documentation
- Perfect for beginners!

### 2. **Automated Test Script** (Comprehensive)
```bash
# Run first 3 scenarios (Quick test)
python run_test_scenarios.py

# Run all 6 scenarios (Full test suite)
python run_test_scenarios.py --all

# Run specific scenario
python run_test_scenarios.py --scenario 3
```
- Colored terminal output
- Automatic monitoring
- Performance metrics
- Test results summary

### 3. **Manual Web UI Testing** (Visual)
1. Open: http://localhost:8000
2. Use scenarios from: `QUICK_TEST_GUIDE.txt`
3. Copy & paste scenario details into form
4. Watch real-time progress

### 4. **API Testing** (Developers)
```bash
python test_web_api.py
```
- Direct API calls
- Real-time monitoring
- JSON responses

---

## 🎯 Quick Start (30 seconds)

### Option A: Interactive (Recommended)
```bash
python interactive_test.py
# Select: 1 (Weather scenario)
# Select: 1 (Run automated)
# Wait ~90 seconds
# Done! ✅
```

### Option B: Automated
```bash
python run_test_scenarios.py
# Automatically runs 3 scenarios
# ~4-5 minutes total
# Results summary at end
```

### Option C: Manual
```bash
# 1. Open browser: http://localhost:8000
# 2. Fill out form:
Type: WEATHER_DELAY
Severity: high
Description: Severe thunderstorm with 50mph winds
Resources: ✓ Flights ✓ Gates ✓ Crew
# 3. Click "Launch Scenario"
# 4. Watch progress ~90 seconds
```

---

## 📚 Documentation Files

| File | Purpose |
|------|---------|
| `TEST_SCENARIOS.md` | Detailed test scenarios with expected results |
| `QUICK_TEST_GUIDE.txt` | Copy-paste scenarios for manual testing |
| `SYSTEM_STATUS.md` | Complete system status and architecture |
| `interactive_test.py` | Interactive menu for easy testing |
| `run_test_scenarios.py` | Automated test script |

---

## 🎓 Test Scenarios Overview

### 🟢 Easy Tests (Start Here)
1. **Weather Disruption** ⛈️ - High severity, 3 resources (~90s)
2. **Gate Conflict** 🚪 - Low severity, 2 resources (~80s)

### 🟡 Intermediate Tests
3. **Aircraft Maintenance** 🔧 - Medium severity (~88s)
4. **Crew Shortage** 🚑 - Critical severity (~85s)

### 🔴 Advanced Tests
5. **ATC Ground Stop** 🛑 - Critical, all resources (~95s)
6. **Perfect Storm** 🌪️ - Most complex scenario (~100s)

---

## ✅ What You'll See

### During Test:
- 🔄 Real-time agent activity tracker (bottom right)
- 📊 Workflow visualization showing all 7 agents
- ⏱️ Progress indicators for each agent
- 💬 Live WebSocket updates

### After Completion:
- ✅ Success/completion status
- ⏱️ Total processing time
- 📋 Results viewable in "Results" page
- 💾 Database entries in agent_decisions table

### Agent Execution Order:
```
1. 📊 Data Ingestion    (<1s)   - Fetches data
2. 🔄 ETL               (<1s)   - Transforms data
3. 🧠 Predictor (AI)    (~30s)  - AI forecasting ← Ollama
4. 🛡️ Policy            (<1s)   - Validates rules
5. ⚙️  Optimizer (MILP)  (~1s)   - Optimizes plan ← OR-Tools
6. 🧪 Simulator         (<1s)   - Tests scenarios
7. 💡 Explainer (AI)    (~30s)  - Generates explanation ← Ollama
```

---

## 🎯 Success Criteria

Your test is successful if you see:

✅ All 7 agents execute in sequence  
✅ No "mock optimizer" warnings  
✅ AI agents (Predictor + Explainer) process successfully  
✅ Workflow status: "completed"  
✅ Processing time: 75-100 seconds  
✅ No errors in browser console  
✅ Results appear in Results page  
✅ Human-readable explanation generated  

---

## 🚨 Troubleshooting

### Problem: "System not responding"
**Solution:** Start web UI first
```bash
python web_ui.py
```

### Problem: "Workflow hangs at Predictor or Explainer"
**Solution:** Ensure Ollama is running
```bash
ollama serve
```

### Problem: "OR-Tools segmentation fault"
**Solution:** Already fixed! Using lazy import. If still occurs, reinstall OR-Tools:
```bash
pip install --upgrade ortools
```

### Problem: "WebSocket disconnected"
**Solution:** Refresh browser page

### Problem: "Slow processing"
**Solution:** Normal! AI agents take 30s each (total ~60s for both)

---

## 💡 Testing Tips

1. **Start Simple**: Begin with Scenario 1 (Weather)
2. **Watch the UI**: Keep browser visible to see agent activity
3. **Check Console**: Press F12 to monitor WebSocket messages
4. **Wait Between Tests**: Allow 2-3 minutes between scenarios
5. **Verify Results**: Check Results page after each test
6. **Monitor Logs**: Watch terminal where web_ui.py runs
7. **Test Different Browsers**: Try Chrome, Firefox, Safari

---

## 📈 Expected Performance

| Scenario | Severity | Resources | Time | Complexity |
|----------|----------|-----------|------|------------|
| Weather | High | 3 | ~90s | Medium |
| Crew | Critical | 2 | ~85s | Medium |
| Maintenance | Medium | 3 | ~88s | Medium |
| Gate | Low | 2 | ~80s | Low |
| ATC | Critical | 4 | ~95s | High |
| Perfect Storm | Critical | 4 | ~100s | Very High |

---

## 🎉 Ready to Test!

Choose your preferred method:

**For Quick Start:**
```bash
python interactive_test.py
```

**For Full Automation:**
```bash
python run_test_scenarios.py --all
```

**For Manual Testing:**
- Open: http://localhost:8000
- Use: QUICK_TEST_GUIDE.txt

---

## 📞 Support

If you encounter issues:
1. Check `SYSTEM_STATUS.md` for system health
2. Review `TEST_SCENARIOS.md` for scenario details
3. Verify web_ui.py is running
4. Confirm PostgreSQL and Ollama are available
5. Check browser console for errors

---

**Happy Testing! 🚀✨**

*Multi-Agent AI Recovery System - Production Ready*
