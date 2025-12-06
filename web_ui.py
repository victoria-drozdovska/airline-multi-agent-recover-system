"""
Web UI for Multi-Agent AI Recovery System
Provides a dashboard for monitoring and controlling the airline recovery system.
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import logging
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException, Depends, Cookie
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import uvicorn
from sqlalchemy import text, inspect
import httpx

from database_manager import DatabaseManager, db_manager as shared_db_manager
from orchestrator_agent import OrchestratorAgent
from system_config import system_config, build_airport_snapshot
from auth_manager import auth_manager
from data_ingestion_agent import DataIngestionAgent
from etl_agent import ETLAgent


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Global instances
db_manager = shared_db_manager
orchestrator = None
active_workflows = {}
websocket_connections = []


class DisruptionRequest(BaseModel):
    type: str
    severity: str
    description: str
    affected_resources: List[str]
    custom_parameters: Optional[Dict[str, Any]] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class SystemStatus(BaseModel):
    overall_status: str
    active_workflows: int
    registered_agents: int
    healthy_agents: int
    database_status: str
    uptime: str


class SeedRequest(BaseModel):
    path: str = "data/seed_sources"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown."""
    global db_manager, orchestrator
    
    # Startup
    try:
        app.state.start_time = datetime.now()
        app.state.airport_snapshot = build_airport_snapshot()
        app.state.seed_loaded = False
        
        # Initialize database manager
        await db_manager.init_schemas()
        
        # Initialize orchestrator
        orchestrator = OrchestratorAgent()
        startup_ok = await orchestrator.start_system()
        if not startup_ok:
            raise RuntimeError("Orchestrator failed to start with accurate configuration")
        
        # Set up agent lifecycle callbacks for real-time tracking
        async def agent_started_callback(agent_name: str, workflow_id: str):
            """Broadcast when an agent starts processing."""
            message = {
                "type": "agent_started",
                "agent_name": agent_name,
                "workflow_id": workflow_id,
                "timestamp": datetime.now().isoformat()
            }
            await manager.broadcast(message)
            logger.info(f"Broadcasting agent_started: {agent_name}")
        
        async def agent_completed_callback(agent_name: str, workflow_id: str, result: dict):
            """Broadcast when an agent completes processing."""
            message = {
                "type": "agent_completed",
                "agent_name": agent_name,
                "workflow_id": workflow_id,
                "status": result.get("status", "completed"),
                "timestamp": datetime.now().isoformat()
            }
            await manager.broadcast(message)
            logger.info(f"Broadcasting agent_completed: {agent_name}")
        
        orchestrator.set_agent_callbacks(agent_started_callback, agent_completed_callback)
        
        logger.info("Web UI system initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize system: {e}")
        raise
    
    yield
    
    # Shutdown
    try:
        if db_manager:
            await db_manager.close_connections()
        
        logger.info("Web UI shutdown complete")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI app with lifespan
app = FastAPI(
    title="Multi-Agent AI Recovery System",
    version="1.0.0",
    lifespan=lifespan
)


# Setup templates and static files
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")


# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception as e:
                logger.warning(f"Failed to send message to WebSocket: {e}")
                disconnected.append(connection)
        
        # Remove disconnected connections
        for connection in disconnected:
            self.disconnect(connection)


manager = ConnectionManager()


def get_airport_snapshot(refresh: bool = False) -> Dict[str, Any]:
    """Return a fresh airport snapshot augmented with live workflow context."""
    baseline = getattr(app.state, 'airport_snapshot', None)
    if baseline is None or refresh:
        baseline = build_airport_snapshot()
        app.state.airport_snapshot = baseline
    
    snapshot = {
        'airport_code': baseline['airport_code'],
        'airport_name': baseline['airport_name'],
        'generated_at': datetime.now().isoformat(),
        'crew': {'available': 0, 'on_duty': 0, 'standby': 0, 'unavailable': 0},
        'aircraft': {'operational': 0, 'in_maintenance': 0, 'pending_check': 0},
        'terminals': [],
        'flights': []
    }

    if db_manager:
        try:
            session = db_manager.get_session('staging')
            # Crew counts by status
            crew_rows = session.execute(text("SELECT status, COUNT(*) FROM staging_crew GROUP BY status")).fetchall()
            crew_counts = {row[0].upper(): row[1] for row in crew_rows}
            snapshot['crew'] = {
                'available': crew_counts.get('AVAILABLE', 0),
                'on_duty': crew_counts.get('ON_DUTY', 0),
                'standby': crew_counts.get('STANDBY', 0),
                'unavailable': crew_counts.get('UNAVAILABLE', 0)
            }

            # Aircraft counts by status
            ac_rows = session.execute(text("SELECT status, COUNT(*) FROM staging_aircraft GROUP BY status")).fetchall()
            ac_counts = {row[0].upper(): row[1] for row in ac_rows}
            snapshot['aircraft'] = {
                'operational': ac_counts.get('OPERATIONAL', 0),
                'in_maintenance': ac_counts.get('MAINTENANCE', 0) + ac_counts.get('MAINTENANCE_DUE', 0),
                'pending_check': ac_counts.get('PENDING_CHECK', 0) + ac_counts.get('AOG', 0)
            }

            # Gates and terminals
            gate_rows = session.execute(text("SELECT gate_id, airport_code, terminal, gate_type, status, equipment FROM staging_gates")).fetchall()
            terminals = {}
            for row in gate_rows:
                term = row[2] or 'T1'
                terminals.setdefault(term, []).append({
                    'gate_id': row[0],
                    'airport_code': row[1],
                    'terminal': term,
                    'gate_type': row[3],
                    'status': row[4] or 'AVAILABLE',
                    'equipment': row[5] or []
                })
            snapshot['terminals'] = [
                {'terminal_id': term, 'gates': gates}
                for term, gates in terminals.items()
            ]

            flight_rows = session.execute(text("SELECT flight_number, departure_airport, arrival_airport, scheduled_departure, scheduled_arrival, NULL as assigned_gate, flight_status FROM staging_flights ORDER BY scheduled_departure LIMIT 100")).fetchall()
            snapshot['flights'] = [
                {
                    'flight_number': row[0],
                    'departure_airport': row[1],
                    'arrival_airport': row[2],
                    'scheduled_departure': row[3],
                    'scheduled_arrival': row[4],
                    'assigned_gate': row[5],
                    'flight_status': row[6]
                } for row in flight_rows
            ]
            session.close()
        except Exception as e:
            logger.warning(f"Could not update snapshot from staging: {e}")

    return snapshot


def apply_resource_changes_to_snapshot(assignments: Dict[str, Any]):
    """Apply accepted resource changes into the cached airport snapshot so stats reflect approvals."""
    snapshot = getattr(app.state, 'airport_snapshot', None)
    if snapshot is None:
        return

    try:
        terminals = snapshot.get('terminals', [])
        gate_lookup = {}
        for terminal in terminals:
            for gate in terminal.get('gates', []):
                gate_lookup[gate.get('gate_id')] = gate

        gate_reassign = assignments.get('gate_optimization', {}).get('gate_reassignments') \
            or assignments.get('gate_reassignments') \
            or {}
        for flight_id, gate_id in gate_reassign.items():
            gate = gate_lookup.get(gate_id)
            if gate:
                gate['status'] = 'occupied'
                gate['current_flight'] = flight_id

        crew_assign = assignments.get('crew_optimization', {}).get('crew_to_flight') \
            or assignments.get('crew_to_flight') \
            or {}
        if crew_assign and snapshot.get('crew'):
            used = len(crew_assign)
            snapshot['crew']['available'] = max(0, snapshot['crew'].get('available', 0) - used)
            snapshot['crew']['on_duty'] = snapshot['crew'].get('on_duty', 0) + used

    except Exception as e:
        logger.warning(f"Failed to apply resource changes to snapshot: {e}")


# Authentication helper functions
async def get_current_user(request: Request, session_token: str = Cookie(None)) -> Optional[dict]:
    """Get current authenticated user from session token"""
    if not session_token:
        return None
    
    client_ip = request.client.host
    user_info = auth_manager.validate_session(session_token, client_ip)
    return user_info


async def require_auth(request: Request, session_token: str = Cookie(None)):
    """Dependency to require authentication"""
    user = await get_current_user(request, session_token)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


async def require_admin(request: Request, session_token: str = Cookie(None)):
    """Dependency to require admin authentication"""
    user = await require_auth(request, session_token)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def get_client_ip(request: Request) -> str:
    """Get client IP address from request"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host


# Authentication Routes
@app.post("/api/auth/login")
async def login(request: Request, login_data: LoginRequest):
    """Authenticate user and create session"""
    client_ip = get_client_ip(request)
    
    # Check if IP is blocked
    if auth_manager.is_ip_blocked(client_ip):
        raise HTTPException(
            status_code=429, 
            detail="Too many failed attempts. Please try again later."
        )
    
    # Authenticate user
    auth_result = auth_manager.authenticate(
        login_data.username, 
        login_data.password, 
        client_ip
    )
    
    if not auth_result:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Issue session cookie directly from the server to keep it consistent across page loads
    response = JSONResponse({
        "success": True,
        "user": {
            "username": auth_result["username"],
            "role": auth_result["role"]
        },
        "token": auth_result["token"]
    })
    response.set_cookie(
        "session_token",
        auth_result["token"],
        max_age=3600,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/"
    )
    return response


@app.post("/api/auth/logout")
async def logout(request: Request, session_token: str = Cookie(None)):
    """Logout user and invalidate session"""
    if session_token:
        auth_manager.logout(session_token)
    
    response = JSONResponse({"success": True, "message": "Logged out successfully"})
    response.delete_cookie("session_token", path="/")
    return response


@app.get("/api/auth/status")
async def auth_status(request: Request, session_token: str = Cookie(None)):
    """Check authentication status"""
    user = await get_current_user(request, session_token)
    if user:
        return {
            "authenticated": True,
            "user": {
                "username": user["username"],
                "role": user["role"]
            }
        }
    return {"authenticated": False}


# Routes (Refactored for usability with authentication)
@app.get("/", response_class=HTMLResponse)
async def main_page(request: Request):
    """Main page: Guide + Run Scenarios."""
    user = await get_current_user(request)
    return templates.TemplateResponse("index.html", {
        "request": request, 
        "user": user
    })


@app.get("/results", response_class=HTMLResponse)
async def results_page(request: Request):
    """Results, Metrics, Logs page."""
    user = await get_current_user(request)
    return templates.TemplateResponse("results.html", {
        "request": request,
        "user": user
    })


@app.get("/database", response_class=HTMLResponse)
async def database_page(request: Request):
    """Database info page."""
    user = await get_current_user(request)
    return templates.TemplateResponse("database.html", {
        "request": request,
        "user": user
    })


@app.get("/statistics", response_class=HTMLResponse)
async def statistics_page(request: Request):
    """Operational statistics and visualizations."""
    user = await get_current_user(request)
    return templates.TemplateResponse("statistics.html", {
        "request": request,
        "user": user
    })


# API Endpoints (Existing + New for DB)
@app.get("/api/system/status")
async def get_system_status() -> SystemStatus:
    """Get current system status."""
    try:
        if orchestrator:
            try:
                system_status = await orchestrator.get_system_status()
                agent_health = system_status.get('agents', {
                    'healthy_agents': 0, 'total_registered': 0, 'agent_details': {}
                })
            except Exception as e:
                logger.warning(f"Could not get orchestrator system status: {e}")
                agent_health = {'healthy_agents': 0, 'total_registered': 0, 'agent_details': {}}
        else:
            agent_health = {'healthy_agents': 0, 'total_registered': 0, 'agent_details': {}}
        
        start_time = getattr(app.state, 'start_time', datetime.now())
        uptime_seconds = (datetime.now() - start_time).total_seconds()
        uptime_str = f"{int(uptime_seconds // 3600)}h {int((uptime_seconds % 3600) // 60)}m"
        
        status = SystemStatus(
            overall_status="operational" if orchestrator and db_manager else "offline",
            active_workflows=len([w for w in active_workflows.values() if w["status"] in ["running", "processing"]]),
            registered_agents=agent_health['total_registered'],
            healthy_agents=agent_health['healthy_agents'],
            database_status="healthy" if db_manager else "disconnected",
            uptime=uptime_str
        )
        
        return status
        
    except Exception as e:
        logger.error(f"Failed to get system status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/airport/snapshot")
async def airport_snapshot() -> Dict[str, Any]:
    """Provide airport baseline + live utilization for statistics UI."""
    try:
        return get_airport_snapshot(refresh=True)
    except Exception as e:
        logger.error(f"Failed to build airport snapshot: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/scenarios/run")
async def run_scenario(
    request: Request, 
    disruption: DisruptionRequest,
    user: dict = Depends(require_auth)
) -> Dict[str, Any]:
    """Run a disruption scenario (requires authentication)."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not available")

    # Fast health check for DB + Ollama before starting work
    health = await _full_health_snapshot()
    if health["overall_status"] != "healthy":
        raise HTTPException(status_code=503, detail={"message": "System not ready", "health": health})
    
    try:
        workflow_id = str(uuid.uuid4())
        
        disruption_data = {
            "type": disruption.type,
            "severity": disruption.severity,
            "description": disruption.description,
            "affected_resources": disruption.affected_resources,
            "time_sensitivity": "high",
            **(disruption.custom_parameters or {})
        }
        
        active_workflows[workflow_id] = {
            "id": workflow_id,
            "status": "running",
            "scenario": {
                "type": disruption.type,
                "severity": disruption.severity,
                "affected_resources": disruption.affected_resources,
                "description": disruption.description
            },
            "start_time": datetime.now(),
            "disruption_data": disruption_data
        }
        
        await manager.broadcast({
            "type": "workflow_started",
            "workflow_id": workflow_id,
            "scenario": disruption.type
        })
        
        asyncio.create_task(process_disruption_async(workflow_id, disruption_data))
        
        logger.info(f"Active workflows after start: {list(active_workflows.keys())}")
        
        return {
            "workflow_id": workflow_id,
            "status": "started",
            "message": "Disruption scenario processing started"
        }
        
    except Exception as e:
        logger.error(f"Failed to start scenario: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
# ---------------------------------------------------------
# Compatibility route for older scripts expecting /api/scenario
# ---------------------------------------------------------
@app.post("/api/scenario")
async def trigger_scenario_alias(request: Request, disruption: DisruptionRequest):
    """Alias for backward compatibility with automated scripts."""
    return await run_scenario(request, disruption)


@app.post("/api/seed/load")
async def load_seed(request: Request, payload: SeedRequest, user: dict = Depends(require_auth)):
    """Load baseline seed data into staging and run ETL to transform it."""
    try:
        ingestion_agent = DataIngestionAgent()
        etl_agent = ETLAgent()

        # Notify UI that seed ingestion is starting
        await manager.broadcast({
            "type": "seed_status",
            "phase": "ingestion_start",
            "path": payload.path,
            "timestamp": datetime.now().isoformat()
        })

        ingestion_result = await ingestion_agent.load_seed_state(payload.path)
        ingestion_status = ingestion_result.get("overall_status") or ingestion_result.get("status")
        if ingestion_status == "error":
            await manager.broadcast({
                "type": "seed_status",
                "phase": "ingestion_error",
                "path": payload.path,
                "error": ingestion_result,
                "timestamp": datetime.now().isoformat()
            })
            raise HTTPException(status_code=500, detail=ingestion_result)

        await manager.broadcast({
            "type": "seed_status",
            "phase": "ingestion_complete",
            "path": payload.path,
            "total_records": ingestion_result.get("total_records"),
            "timestamp": datetime.now().isoformat()
        })

        await manager.broadcast({
            "type": "seed_status",
            "phase": "etl_start",
            "path": payload.path,
            "timestamp": datetime.now().isoformat()
        })

        etl_result = await etl_agent.process_etl_workflow()
        etl_status = etl_result.get("overall_status") or etl_result.get("status")
        if etl_status == "error":
            await manager.broadcast({
                "type": "seed_status",
                "phase": "etl_error",
                "path": payload.path,
                "error": etl_result,
                "timestamp": datetime.now().isoformat()
            })
            raise HTTPException(status_code=500, detail=etl_result)

        await manager.broadcast({
            "type": "seed_status",
            "phase": "etl_complete",
            "path": payload.path,
            "total_processed": etl_result.get("total_records_processed"),
            "timestamp": datetime.now().isoformat()
        })

        app.state.seed_loaded = True

        return {"status": "ok", "ingestion_result": ingestion_result, "etl_result": etl_result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to load seed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/seed/clear")
async def clear_seed(user: dict = Depends(require_auth)):
    """Erase seed data and reset snapshots to base state."""
    try:
        # Truncate staging/transform/production tables
        tables_by_schema = {
            'staging': ['staging_flights', 'staging_crew', 'staging_weather', 'staging_aircraft', 'staging_gates'],
            'transform': ['transform_flights', 'transform_crew', 'transform_weather', 'transform_aircraft', 'transform_gates'],
            'production': ['production_crew_assignments', 'production_flights', 'recovery_plans', 'disruption_events', 'agent_decisions', 'performance_metrics']
        }

        for schema, tables in tables_by_schema.items():
            try:
                async with db_manager.get_async_session(schema) as session:
                    for table in tables:
                        await session.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
                    await session.commit()
            except Exception as e:
                logger.warning(f"Failed to truncate {schema} tables: {e}")

        # Reset snapshots and seed flag
        app.state.airport_snapshot = build_airport_snapshot()
        app.state.seed_loaded = False

        await manager.broadcast({
            "type": "seed_status",
            "phase": "cleared",
            "timestamp": datetime.now().isoformat()
        })
        return {"status": "ok", "cleared": True}
    except Exception as e:
        logger.error(f"Failed to clear seed data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def process_disruption_async(workflow_id: str, disruption_data: Dict[str, Any]):
    """Process disruption scenario asynchronously with enhanced agent step broadcasts."""
    if workflow_id not in active_workflows:
        logger.warning(f"Workflow {workflow_id} not found")
        return

    workflow = active_workflows[workflow_id]
    workflow["status"] = "processing"

    # Simulate agent steps (enhance in orchestrator for real progress)
    agent_steps = [
        ("data_ingestion_agent", "Ingesting flight disruption data", "Semantics: Loading real-time airline data from APIs/DB for affected resources."),
        ("etl_agent", "Transforming and cleaning data", "Semantics: ETL process normalizes delays, routes; handles missing values."),
        ("predictor_agent", "Predicting impact", "Semantics: ML model forecasts delay propagation, resource needs."),
        ("policy_agent", "Applying recovery policies", "Semantics: Rule-based decisions for rerouting, staffing."),
        ("optimizer_agent", "Optimizing recovery plan", "Semantics: Genetic algorithm minimizes cost/time; constraints on fuel/crew."),
        ("simulator_agent", "Simulating outcomes", "Semantics: Monte Carlo sim tests plan robustness under scenarios."),
        ("explainer_agent", "Generating explanations", "Semantics: LIME/SHAP interprets decisions for human review.")
    ]

    try:
        for agent, step, semantics in agent_steps:
            # Broadcast each step (in real: await orchestrator.call_agent(agent, ...))
            await manager.broadcast({
                "type": "agent_step",
                "workflow_id": workflow_id,
                "agent": agent,
                "step": step,
                "semantics": semantics,
                "progress": f"{agent_steps.index((agent, step, semantics)) + 1}/{len(agent_steps)}"
            })
            await asyncio.sleep(1)  # Simulate processing time

        logger.info(f"Starting processing for workflow {workflow_id}")
        # Run orchestration on the current event loop to avoid cross-loop futures
        result = await orchestrator.process_disruption(disruption_data)
        
        workflow["status"] = "completed" if result.get("status") == "completed" else result.get("status", "completed")
        workflow["end_time"] = datetime.now()
        workflow["processing_time"] = (workflow["end_time"] - workflow["start_time"]).total_seconds()
        workflow["result"] = result
        
        logger.info(f"Workflow {workflow_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Error processing {workflow_id}: {e}")
        
        workflow["status"] = "error"
        workflow["end_time"] = datetime.now()
        workflow["processing_time"] = (workflow["end_time"] - workflow["start_time"]).total_seconds()
        workflow["error"] = str(e)
        workflow["result"] = {"status": "error", "error": str(e)}
    
    # Broadcast completion
    msg_type = "workflow_completed" if workflow["status"] == "completed" else "workflow_error" if workflow["status"] == "error" else "workflow_finished"
    completion_message = {
        "type": msg_type,
        "workflow_id": workflow_id,
        "status": workflow["status"],
        "result": workflow.get("result", {})
    }
    
    logger.info(f"Broadcasting {msg_type}: {completion_message}")
    await manager.broadcast(completion_message)


# Existing workflow APIs (unchanged for brevity)
@app.get("/api/workflows")
async def get_workflows() -> List[Dict[str, Any]]:
    try:
        workflows = []
        for workflow_id, workflow in active_workflows.items():
            workflow_info = {
                "id": workflow_id,
                "scenario": workflow["scenario"],
                "status": workflow["status"],
                "start_time": workflow["start_time"].isoformat(),
                "processing_time": workflow.get("processing_time"),
            }
            
            if "end_time" in workflow:
                workflow_info["end_time"] = workflow["end_time"].isoformat()
            
            if "result" in workflow:
                workflow_info["result"] = workflow["result"]
            
            if "error" in workflow:
                workflow_info["error"] = workflow["error"]
            
            workflows.append(workflow_info)
        
        # Always return newest workflows first so dashboards show latest runs
        workflows.sort(
            key=lambda w: w.get("start_time", ""),
            reverse=True
        )
        
        return workflows
        
    except Exception as e:
        logger.error(f"Failed to get workflows: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _fallback_recovery_plans() -> List[Dict[str, Any]]:
    """Build lightweight recovery plan summaries from in-memory workflows when DB results are unavailable."""
    plans: List[Dict[str, Any]] = []
    for workflow_id, workflow in active_workflows.items():
        scenario = workflow.get("scenario", {})
        result = workflow.get("result", {}) or {}
        optimizer = result.get("results", {}).get("optimizer_agent", {}) or {}
        optimization = optimizer.get("optimization_results", {}) or {}

        plans.append({
            "plan_id": workflow_id,
            "workflow_id": workflow_id,
            "disruption_id": workflow_id,
            "disruption_type": scenario.get("type", "unknown"),
            "disruption_severity": scenario.get("severity", "medium"),
            "affected_flights": scenario.get("affected_resources", []),
            "optimization_algorithm": optimizer.get("algorithm", "MILP Optimization"),
            "solution_status": result.get("status", workflow.get("status", "pending")),
            "approval_status": result.get("approval_status"),
            "objective_value": optimization.get("objective_value"),
            "cost_reduction": optimization.get("cost_savings"),
            "time_savings": optimization.get("time_savings"),
            "confidence_level": optimizer.get("confidence_score"),
            "created_at": workflow.get("start_time").isoformat() if workflow.get("start_time") else None,
            "created_by": "orchestrator"
        })
    return plans


@app.get("/api/workflows/{workflow_id}")
async def get_workflow(workflow_id: str) -> Dict[str, Any]:
    if workflow_id not in active_workflows:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    return active_workflows[workflow_id]


@app.delete("/api/workflows/{workflow_id}")
async def stop_workflow(
    workflow_id: str,
    request: Request,
    user: dict = Depends(require_admin)
) -> Dict[str, str]:
    """Stop a workflow (admin only)."""
    if workflow_id not in active_workflows:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    active_workflows[workflow_id]["status"] = "stopped"
    
    await manager.broadcast({
        "type": "workflow_stopped",
        "workflow_id": workflow_id
    })
    
    return {"status": "stopped", "workflow_id": workflow_id}


@app.post("/api/workflows/{workflow_id}/approve")
async def approve_workflow(
    workflow_id: str,
    request: Request,
    user: dict = Depends(require_auth)
) -> Dict[str, str]:
    """Mark a workflow's recovery plan as approved (manual acceptance)."""
    if workflow_id not in active_workflows:
        raise HTTPException(status_code=404, detail="Workflow not found")

    workflow = active_workflows[workflow_id]
    result = workflow.setdefault("result", {})
    result["approval_status"] = "approved"

    # Apply resource changes into airport snapshot for statistics view
    optimizer = result.get("results", {}).get("optimizer_agent", {}) if isinstance(result, dict) else {}
    opt_results = optimizer.get("optimization_results", {}) if isinstance(optimizer, dict) else {}
    assignments = optimizer.get("recovery_plan", {}).get("resource_assignments") if isinstance(optimizer, dict) else {}
    if not assignments:
        assignments = opt_results.get("resource_assignments", {}) if isinstance(opt_results, dict) else {}
    apply_resource_changes_to_snapshot(assignments or {})

    await manager.broadcast({
        "type": "workflow_approved",
        "workflow_id": workflow_id
    })

    return {"status": "approved", "workflow_id": workflow_id}


@app.get("/api/recovery-plans")
async def get_recovery_plans() -> List[Dict[str, Any]]:
    try:
        plans: List[Dict[str, Any]] = []
        if db_manager:
            try:
                plans = await db_manager.get_recovery_plans(limit=50)
            except Exception as e:
                logger.error(f"Failed to get recovery plans from DB, falling back to active workflows: {e}")
        
        # Fallback to in-memory workflows so analytics page has data on RunPod even if DB is unavailable
        if not plans:
            plans = _fallback_recovery_plans()
        
        return plans
        
    except Exception as e:
        logger.error(f"Failed to get recovery plans: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/agent-decisions")
async def get_agent_decisions(limit: int = 100) -> List[Dict[str, Any]]:
    try:
        decisions = await db_manager.get_agent_decisions(limit=limit)
        return decisions
        
    except Exception as e:
        logger.error(f"Failed to get agent decisions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/metrics/performance")
async def get_performance_metrics() -> Dict[str, Any]:
    try:
        all_workflows = list(active_workflows.values())
        completed_workflows = [w for w in all_workflows if w["status"] == "completed"]
        error_workflows = [w for w in all_workflows if w["status"] == "error"]
        running_workflows = [w for w in all_workflows if w["status"] in ["running", "processing"]]
        
        processing_times = [w["processing_time"] for w in all_workflows if "processing_time" in w]
        avg_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
        
        total_finished = len(completed_workflows) + len(error_workflows)
        success_rate = (len(completed_workflows) / total_finished * 100) if total_finished > 0 else 100
        
        if orchestrator:
            try:
                system_status = await orchestrator.get_system_status()
                agent_health = system_status.get('agents', {
                    'healthy_agents': 0, 'total_registered': 0, 'agent_details': {}
                })
                agent_health['response_times'] = {}
            except Exception as e:
                logger.warning(f"Could not get orchestrator system status: {e}")
                agent_health = {'healthy_agents': 0, 'total_registered': 0, 'response_times': {}}
        else:
            agent_health = {'healthy_agents': 0, 'total_registered': 0, 'response_times': {}}
        
        response_times = list(agent_health.get('response_times', {}).values())
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        
        timestamps = []
        for w in completed_workflows[-10:]:
            end_time = w.get('end_time')
            if end_time:
                timestamps.append(end_time.strftime("%H:%M:%S"))
            else:
                timestamps.append('')
        
        metrics = {
            "total_workflows": len(all_workflows),
            "completed_workflows": len(completed_workflows),
            "error_workflows": len(error_workflows),
            "running_workflows": len(running_workflows),
            "success_rate": round(success_rate, 1),
            "average_processing_time": round(avg_processing_time, 2),
            "average_response_time": round(avg_response_time * 1000, 1),
            "database_connections": 3,
            "active_agents": agent_health['healthy_agents'],
            "total_agents": agent_health['total_registered'],
            "processing_times": processing_times[-10:] if processing_times else [],
            "timestamps": timestamps
        }
        
        return metrics
        
    except Exception as e:
        logger.error(f"Failed to get performance metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/agents/status")
async def get_agent_status() -> Dict[str, Any]:
    try:
        if not orchestrator:
            return {"agents": [], "message": "Orchestrator not available"}
        
        try:
            system_status = await orchestrator.get_system_status()
            agent_health = system_status.get('agents', {})
            agent_details = agent_health.get('agent_details', {})
        except Exception as e:
            logger.warning(f"Could not get orchestrator system status: {e}")
            agent_health = {'healthy_agents': 0, 'total_registered': 0}
            agent_details = {}
        
        standard_agents = [
            'data_ingestion_agent',
            'etl_agent', 
            'predictor_agent',
            'policy_agent',
            'optimizer_agent',
            'simulator_agent',
            'explainer_agent'
        ]
        
        agents_info = []
        
        for agent_name in standard_agents:
            if agent_name in agent_details:
                agent_info = agent_details[agent_name]
                last_heartbeat = agent_info.get('last_heartbeat')
                
                if last_heartbeat:
                    time_since_heartbeat = (datetime.now() - last_heartbeat).total_seconds()
                    status = "healthy" if time_since_heartbeat < 300 else "stale"
                    last_seen = last_heartbeat.strftime("%H:%M:%S")
                else:
                    status = "registered"
                    last_seen = "Never"
                
                agents_info.append({
                    "name": agent_name,
                    "display_name": agent_name.replace('_', ' ').title(),
                    "status": status,
                    "last_seen": last_seen,
                    "response_time": agent_info.get('response_time', 0),
                    "total_requests": agent_info.get('total_requests', 0),
                    "successful_requests": agent_info.get('successful_requests', 0),
                    "error_count": agent_info.get('error_count', 0)
                })
            else:
                agents_info.append({
                    "name": agent_name,
                    "display_name": agent_name.replace('_', ' ').title(),
                    "status": "not_registered",
                    "last_seen": "Never",
                    "response_time": 0,
                    "total_requests": 0,
                    "successful_requests": 0,
                    "error_count": 0
                })
        
        return {
            "agents": agents_info,
            "summary": {
                "total": len(agents_info),
                "healthy": len([a for a in agents_info if a["status"] == "healthy"]),
                "registered": len([a for a in agents_info if a["status"] in ["healthy", "stale", "registered"]]),
                "offline": len([a for a in agents_info if a["status"] == "not_registered"])
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get agent status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            logger.info(f"Received WebSocket message: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/api/recovery-plans/{plan_id}")
async def get_recovery_plan_details(plan_id: str):
    """Get detailed information about a specific recovery plan"""
    try:
        if db_manager is None:
            raise HTTPException(status_code=503, detail="Database manager not available")
        
        query = """
        SELECT plan_id,
               disruption_id,
               disruption_type,
               disruption_severity,
               affected_flights,
               optimization_algorithm,
               optimization_objective,
               solution_status,
               cost_reduction,
               time_savings,
               confidence_level,
               created_at
        FROM recovery_plans
        WHERE plan_id = :plan_id
        """
        
        async with db_manager.get_async_session('production') as conn:
            result = await conn.execute(text(query), {"plan_id": plan_id})
            plan = result.fetchone()
            
            if not plan:
                raise HTTPException(status_code=404, detail="Recovery plan not found")
            
            return {
                "id": plan.plan_id,
                "disruption_id": plan.disruption_id,
                "disruption_type": plan.disruption_type,
                "severity": plan.disruption_severity,
                "affected_flights": plan.affected_flights,
                "recovery_actions": None,
                "algorithm": plan.optimization_algorithm,
                "status": plan.solution_status,
                "cost_reduction": float(plan.cost_reduction) if plan.cost_reduction else 0,
                "time_savings": float(plan.time_savings) if plan.time_savings else 0,
                "confidence": float(plan.confidence_level) if plan.confidence_level else 0,
                "created_at": plan.created_at.isoformat() if plan.created_at else None
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching recovery plan details: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# New: Database info endpoint
@app.get("/api/database/info")
async def get_database_info(schema: str = "production") -> Dict[str, Any]:
    """Get DB tables, samples, and semantics."""
    try:
        if db_manager is None:
            logger.error("Database manager is None")
            raise HTTPException(status_code=503, detail="Database manager not available")
        
        logger.info(f"Fetching database info for schema: {schema}")
        logger.info(f"Available engines: {list(db_manager.async_engines.keys())}")
        
        # Get info from all schemas
        all_schemas = ["staging", "transform", "production"]
        schema_tables = 0
        schema_records = 0
        db_info = {}
        
        for current_schema in all_schemas:
            engine = db_manager.async_engines.get(current_schema)
            if not engine:
                logger.warning(f"No engine found for schema: {current_schema}")
                continue
            
            try:
                async with engine.begin() as conn:
                    # Get tables using raw SQL
                    # Tables are in the 'public' schema within each database
                    tables_query = text("""
                        SELECT table_name 
                        FROM information_schema.tables 
                        WHERE table_schema = 'public'
                        AND table_type = 'BASE TABLE'
                        ORDER BY table_name
                    """)
                    tables_result = await conn.execute(tables_query)
                    tables = [row[0] for row in tables_result.fetchall()]
                    
                    logger.info(f"Found {len(tables)} tables in {current_schema} database: {tables}")
                    if current_schema == schema:
                        schema_tables = len(tables)
                    
                    # Only show detailed info for requested schema
                    if current_schema == schema:
                        for table in tables:
                            # Get columns
                            columns_query = text("""
                                SELECT column_name, data_type, is_nullable
                                FROM information_schema.columns
                                WHERE table_schema = 'public' AND table_name = :table
                                ORDER BY ordinal_position
                            """)
                            cols_result = await conn.execute(columns_query, {"table": table})
                            columns = []
                            for col_row in cols_result.fetchall():
                                columns.append({
                                    "name": col_row[0],
                                    "type": col_row[1],
                                    "nullable": col_row[2] == 'YES',
                                    "description": f"Column for {col_row[0]} data"
                                })
                            
                            # Get row count
                            count_query = text(f"SELECT COUNT(*) FROM {table}")
                            try:
                                count_result = await conn.execute(count_query)
                                row_count = count_result.scalar() or 0
                                schema_records += row_count
                            except Exception as count_error:
                                row_count = 0
                                logger.warning(f"Could not count rows in {table}: {count_error}")
                            
                            # Sample 5 rows
                            sample_query = text(f"SELECT * FROM {table} LIMIT 5")
                            try:
                                sample_result = await conn.execute(sample_query)
                                samples = [dict(row._mapping) for row in sample_result.fetchall()]
                            except Exception as sample_error:
                                samples = []
                                logger.warning(f"Could not fetch samples from {table}: {sample_error}")
                            
                            db_info[table] = {
                                "columns": columns,
                                "semantics": f"Table {table} in {current_schema} schema stores {table.replace('_', ' ')} related data for airline recovery operations.",
                                "sample_rows": samples,
                                "row_count": row_count
                            }
                    else:
                        # Skip counting other schemas to keep page focused on selected schema
                        continue
                                
            except Exception as schema_error:
                logger.warning(f"Error processing schema {current_schema}: {schema_error}")
                continue
        
        return {
            "schema": schema,
            "tables": db_info,
            "table_count": schema_tables,
            "record_count": schema_records,
            "all_schemas": all_schemas
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get DB info: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.post("/api/database/initialize")
async def initialize_database(
    request: Request,
    user: dict = Depends(require_admin)
):
    """Manually initialize database schemas and tables (admin only)."""
    try:
        if db_manager is None:
            raise HTTPException(status_code=503, detail="Database manager not available")
        
        logger.info(f"Manual database initialization requested by {user['username']}")
        await db_manager.init_schemas()
        
        return {
            "status": "success",
            "message": "Database schemas initialized successfully",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise HTTPException(status_code=500, detail=f"Initialization failed: {str(e)}")


@app.get("/api/database/query")
async def query_database(schema: str = "production", table: str = "", filter: str = "", limit: int = 10):
    """Query database table with optional filtering."""
    try:
        if db_manager is None:
            raise HTTPException(status_code=503, detail="Database manager not available")
        
        if not table:
            raise HTTPException(status_code=400, detail="Table name required")
        
        # Sanitize table name to prevent SQL injection
        if not table.replace('_', '').isalnum():
            raise HTTPException(status_code=400, detail="Invalid table name")
        
        engine = db_manager.async_engines.get(schema)
        if not engine:
            raise HTTPException(status_code=404, detail=f"Schema '{schema}' not found")
        
        async with engine.begin() as conn:
            # Build query
            base_query = f"SELECT * FROM {table}"
            
            # Add WHERE clause if filter provided
            if filter:
                # Basic sanitization - in production, use parameterized queries
                base_query += f" WHERE {filter}"
            
            base_query += f" LIMIT {min(limit, 100)}"  # Cap at 100 rows
            
            logger.info(f"Executing query: {base_query}")
            
            result = await conn.execute(text(base_query))
            rows = [dict(row._mapping) for row in result.fetchall()]
            
            return {
                "schema": schema,
                "table": table,
                "rows": rows,
                "count": len(rows),
                "filter": filter or "none",
                "timestamp": datetime.now().isoformat()
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to query database: {e}")
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


async def _full_health_snapshot():
    db_health = await db_manager.health_check() if db_manager else {"overall_status": "unavailable"}

    ollama_status = "unavailable"
    models_available = []
    required_models = []
    if hasattr(system_config, "orchestrator_model"):
        required_models = [
            system_config.orchestrator_model,
            system_config.ingestion_model,
            system_config.etl_model,
            system_config.predictor_model,
            system_config.policy_model,
            system_config.optimizer_model,
            system_config.simulator_model,
            system_config.explainer_model
        ]

    try:
        ollama_host = getattr(system_config, "ollama_host", "http://localhost:11434")
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{ollama_host}/api/tags")
            if resp.status_code == 200:
                ollama_status = "healthy"
                tags = resp.json().get("models", [])
                model_names = [m.get("name") for m in tags if isinstance(m, dict)]
                models_available = [m for m in required_models if m in model_names]
            else:
                ollama_status = f"error:{resp.status_code}"
    except Exception as e:
        ollama_status = f"error:{e}"

    overall = "healthy" if db_health.get("overall_status") == "healthy" and ollama_status == "healthy" else "degraded"

    return {
        "overall_status": overall,
        "database": db_health,
        "ollama_status": ollama_status,
        "required_models": required_models,
        "models_available": models_available,
        "timestamp": datetime.now().isoformat()
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "orchestrator": orchestrator is not None,
        "database": db_manager is not None
    }


@app.get("/api/health/full")
async def health_full():
    """Extended health status including DB and Ollama model presence."""
    return await _full_health_snapshot()


if __name__ == "__main__":
    # Create necessary directories
    Path("templates").mkdir(exist_ok=True)
    Path("static").mkdir(exist_ok=True)
    Path("static/css").mkdir(exist_ok=True)
    Path("static/js").mkdir(exist_ok=True)
    
    # Run the server
    uvicorn.run(
        "web_ui:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
