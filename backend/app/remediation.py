"""Safe, allow-listed remediation workflow for the fictional demo environment.

All actions are simulated. This module never connects to Kubernetes, cloud APIs,
or real production services.
"""
from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
from .database import get_connection
from .simulator import latest_telemetry

CUSTOM_STRATEGY_MAP = {
    ("payments-api", "cpu_percent"): "cpu_overload",
    ("ledger-service", "memory_percent"): "memory_pressure",
    ("payments-api", "latency_ms"): "api_latency_spike",
    ("edge-gateway", "latency_ms"): "network_degradation",
    ("fx-cache", "error_rate"): "cache_failure",
    ("payments-api", "error_rate"): "deployment_regression",
    ("ledger-service", "pool_utilization"): "ledger_pool_saturation",
}

def now():
    return datetime.now(timezone.utc).isoformat()

def _incident(incident_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
    if row is None:
        raise ValueError("Incident not found")
    return dict(row)

def _state():
    rows = latest_telemetry()
    return {r["service_id"]: r for r in rows}

REMEDIATION_CATALOG = {
    "ledger_pool_saturation": {
        "action_type": "increase_ledger_connection_pool",
        "title": "Increase ledger connection pool",
        "service_id": "ledger-service", "risk": "medium",
        "setting": "max_connections", "from": 20, "to": 200,
        "checks": ["ledger_pool_capacity_restored_to_200", "ledger_pool_below_capacity", "ledger_latency_below_500ms", "payments_error_rate_below_5pct"],
        "recovery": {"ledger-service": (43, 58, 118, 0.3, 58, 200), "payments-api": (36, 51, 92, 0.4, 42, 150)},
    },
    "api_latency_spike": {
        "action_type": "reduce_api_processing_load", "title": "Reduce simulated API processing load",
        "service_id": "payments-api", "risk": "low", "setting": "request_load",
        "from": "elevated", "to": "normalized",
        "checks": ["payments_latency_below_500ms", "payments_error_rate_below_5pct"],
        "recovery": {"payments-api": (38, 52, 180, 0.5, 48, 150)},
    },
    "memory_pressure": {
        "action_type": "restart_memory_pressure_service", "title": "Restart ledger service in simulation",
        "service_id": "ledger-service", "risk": "medium", "setting": "memory_pressure",
        "from": "97%", "to": "58%",
        "checks": ["ledger_memory_below_80pct"],
        "recovery": {"ledger-service": (42, 58, 190, 0.4, 55, 120)},
    },
    "cpu_overload": {
        "action_type": "reduce_cpu_workload", "title": "Reduce simulated CPU workload",
        "service_id": "payments-api", "risk": "low", "setting": "cpu_workload",
        "from": "97%", "to": "42%",
        "checks": ["payments_cpu_below_90pct"],
        "recovery": {"payments-api": (42, 55, 210, 0.4, 54, 150)},
    },
    "network_degradation": {
        "action_type": "restore_network_path", "title": "Restore simulated network path",
        "service_id": "edge-gateway", "risk": "medium", "setting": "network_latency",
        "from": "elevated", "to": "normal",
        "checks": ["gateway_latency_below_500ms", "payments_latency_below_500ms"],
        "recovery": {"edge-gateway": (35, 42, 110, 0.2, 30, 100), "payments-api": (38, 50, 180, 0.3, 42, 150), "ledger-service": (40, 54, 210, 0.3, 48, 120)},
    },
    "cache_failure": {
        "action_type": "restore_fx_cache", "title": "Restore FX cache service",
        "service_id": "fx-cache", "risk": "low", "setting": "cache_health",
        "from": "degraded", "to": "healthy",
        "checks": ["fx_cache_error_below_5pct", "fx_service_latency_below_500ms"],
        "recovery": {"fx-cache": (32, 45, 12, 0.1, 18, 100), "fx-service": (38, 48, 95, 0.2, 25, 80)},
    },
    "deployment_regression": {
        "action_type": "rollback_simulated_deployment", "title": "Rollback simulated deployment",
        "service_id": "payments-api", "risk": "high", "setting": "deployment_version",
        "from": "regressed", "to": "last_known_good",
        "checks": ["payments_latency_below_500ms", "payments_error_rate_below_5pct"],
        "recovery": {"payments-api": (38, 52, 175, 0.3, 44, 150), "ledger-service": (40, 55, 210, 0.3, 50, 120)},
    },
}

def create_plan(incident_id: str):
    incident = _incident(incident_id)
    if incident["status"] in ("resolved", "closed"):
        raise ValueError("This incident is already resolved or closed")
    scenario = incident.get("scenario")
    spec = REMEDIATION_CATALOG.get(scenario)
    if not spec and scenario.startswith("developer_injected:"):
        category_id = scenario.split(":", 1)[1]
        with get_connection() as conn:
            category = conn.execute("SELECT * FROM incident_categories WHERE category_id=? AND active=1", (category_id,)).fetchone()
            classification = conn.execute("SELECT priority FROM incident_classifications WHERE incident_id=?", (incident_id,)).fetchone()
        if not category:
            raise ValueError("The incident category is no longer active")
        category = dict(category)
        service_id = category["service_id"]
        strategy_scenario = CUSTOM_STRATEGY_MAP.get((service_id, category["metric"]))
        strategy = REMEDIATION_CATALOG.get(strategy_scenario)
        if not strategy:
            raise ValueError("No remediation strategy is allow-listed for this service and metric. Keep the incident under manual investigation.")
        state = _state(); current = state.get(service_id)
        expected_scenario = "developer_injected:" + category_id
        if not current or current.get("scenario") != expected_scenario:
            raise ValueError("The incident telemetry is stale. Inject a fresh signal before preparing remediation.")
        priority = classification["priority"] if classification else "P2"
        action_id = "ACT-" + uuid.uuid4().hex[:8].upper()
        params = {"scenario":"custom_category", "strategy_scenario":strategy_scenario,
                  "category_id":category_id,"service_id":service_id,"metric":category["metric"],
                  "warning_threshold":category["warning_threshold"],"expected_scenario":expected_scenario,
                  "verification_checks":strategy["checks"]}
        before = {sid:{key:row.get(key) for key in ("cpu_percent","memory_percent","latency_ms","error_rate","active_connections","max_connections")}
                  for sid,row in state.items() if sid in strategy["recovery"]}
        with get_connection() as conn:
            conn.execute("""INSERT INTO remediation_actions
                (action_id,incident_id,action_type,parameters_json,risk_level,status,requested_by,before_state_json,created_at)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (action_id,incident_id,"approved_custom_category_remediation",json.dumps(params),
                 "high" if priority in {"P1","P2"} else "medium","pending_approval","demo-operator",json.dumps(before),now()))
        return get_action(action_id)
    if not spec:
        raise ValueError(f"No approved remediation strategy exists for scenario: {scenario}")
    state = _state()
    service_id = spec["service_id"]
    current = state.get(service_id)
    if not current:
        raise ValueError(f"Telemetry for {service_id} is unavailable")
    # Require the selected incident's scenario to be the latest recorded state
    # for its target service. This prevents applying a stale plan to a newer scenario.
    if current.get("scenario") != scenario:
        raise ValueError("The selected incident is no longer the latest telemetry scenario for its service. Refresh the incident and inject it again before planning remediation.")
    if scenario == "ledger_pool_saturation":
        if int(current["max_connections"]) != 20:
            raise ValueError("Expected the challenge fault: ledger max_connections must be 20 before proposing rollback.")
        if int(current["active_connections"]) < int(current["max_connections"]):
            raise ValueError("Ledger pool saturation is not present in the latest telemetry; refusing this demo action.")
    action_id = "ACT-" + uuid.uuid4().hex[:8].upper()
    before = {sid: {key: row.get(key) for key in ("cpu_percent","memory_percent","latency_ms","error_rate","active_connections","max_connections")}
              for sid,row in state.items() if sid in spec["recovery"]}
    params = {"service_id": service_id, "setting": spec["setting"],
              "from": spec["from"], "to": spec["to"], "scenario": scenario,
              "expected_current_value": 20 if scenario == "ledger_pool_saturation" else spec["from"],
              "affected_services": list(spec["recovery"]), "verification_checks": spec["checks"]}
    with get_connection() as conn:
        conn.execute("""INSERT INTO remediation_actions
        (action_id,incident_id,action_type,parameters_json,risk_level,status,requested_by,
         before_state_json,created_at)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (action_id, incident_id, spec["action_type"], json.dumps(params),
         spec["risk"], "pending_approval", "demo-operator", json.dumps(before), now()))
    action = get_action(action_id)
    action["title"] = spec["title"]
    return action

def get_action(action_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM remediation_actions WHERE action_id=?", (action_id,)).fetchone()
    if row is None:
        raise ValueError("Remediation action not found")
    item = dict(row)
    for key in ("parameters_json", "before_state_json", "after_state_json", "verification_json"):
        raw = item.pop(key)
        item[key.replace("_json","")] = json.loads(raw) if raw else None
    scenario = (item.get("parameters") or {}).get("scenario")
    item["title"] = REMEDIATION_CATALOG.get(scenario, {}).get("title", item["action_type"].replace("_", " "))
    return item

def list_actions(incident_id):
    with get_connection() as conn:
        rows = conn.execute("SELECT action_id FROM remediation_actions WHERE incident_id=? ORDER BY created_at DESC",
                            (incident_id,)).fetchall()
    return [get_action(r["action_id"]) for r in rows]

def approve_action(action_id, approved_by: str, note: str = ""):
    if not approved_by.strip():
        raise ValueError("approved_by is required")
    action = get_action(action_id)
    if action["status"] != "pending_approval":
        raise ValueError("Only pending actions can be approved")
    with get_connection() as conn:
        conn.execute("""UPDATE remediation_actions SET status='approved', approved_by=?,
                     approval_note=?, approved_at=? WHERE action_id=?""",
                     (approved_by, note, now(), action_id))
    return get_action(action_id)

def reject_action(action_id, rejected_by: str, note: str = ""):
    if not rejected_by.strip():
        raise ValueError("rejected_by is required")
    action = get_action(action_id)
    if action["status"] != "pending_approval":
        raise ValueError("Only pending actions can be rejected")
    with get_connection() as conn:
        conn.execute("""UPDATE remediation_actions SET status='rejected', approved_by=?,
                     approval_note=?, approved_at=? WHERE action_id=?""",
                     (rejected_by, note or "Rejected by operator", now(), action_id))
    return get_action(action_id)

def _execute_action_claimed(action_id):
    action = get_action(action_id)
    if action["status"] != "executing":
        raise ValueError("Action execution claim is missing")
    params = action["parameters"]
    if action["action_type"] == "approved_custom_category_remediation":
        strategy = REMEDIATION_CATALOG.get(params.get("strategy_scenario"))
        if not strategy:
            raise ValueError("Custom remediation strategy is not in the allow-list")
        category_id=params.get("category_id")
        with get_connection() as conn:
            category_row=conn.execute("SELECT * FROM incident_categories WHERE category_id=? AND active=1",(category_id,)).fetchone()
        if not category_row: raise ValueError("Category is missing or inactive")
        category=dict(category_row); state=_state(); target=state.get(category["service_id"])
        if not target or target.get("scenario") != params.get("expected_scenario"):
            raise ValueError("Telemetry changed after approval. Reject this stale action and create a fresh plan.")
        ts=now(); after={}
        with get_connection() as conn:
            for service_id,values in strategy["recovery"].items():
                cpu,memory,latency,error,active,maximum=values
                status="healthy" if error<2 and latency<500 and memory<80 and cpu<75 else "degraded"
                conn.execute("""INSERT INTO telemetry
                    (service_id,timestamp,cpu_percent,memory_percent,latency_ms,error_rate,active_connections,max_connections,status,scenario)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (service_id,ts,cpu,memory,latency,error,active,maximum,status,"approved_custom_remediation"))
                after[service_id]={"cpu_percent":cpu,"memory_percent":memory,"latency_ms":latency,
                    "error_rate":error,"active_connections":active,"max_connections":maximum}
            conn.execute("UPDATE remediation_actions SET status='executed',after_state_json=?,executed_at=? WHERE action_id=?",
                         (json.dumps(after),ts,action_id))
        return get_action(action_id)
    spec = REMEDIATION_CATALOG.get(params.get("scenario"))
    if not spec or action["action_type"] != spec["action_type"]:
        raise ValueError("Action is not in the permitted remediation allow-list")
    # Confirm the target service still reflects the same scenario before execution.
    state = _state()
    target = state.get(spec["service_id"])
    if not target or target.get("scenario") != params.get("scenario"):
        raise ValueError("Scenario state changed after approval. Reject this stale action and create a new plan.")
    ts = now()
    after = {}
    with get_connection() as conn:
        for service_id, values in spec["recovery"].items():
            cpu, memory, latency, error, active, maximum = values
            status = "healthy" if error < 2 and latency < 500 and memory < 80 and cpu < 75 else "degraded"
            conn.execute("""INSERT INTO telemetry
                (service_id,timestamp,cpu_percent,memory_percent,latency_ms,error_rate,
                 active_connections,max_connections,status,scenario)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (service_id,ts,cpu,memory,latency,error,active,maximum,status,"remediation_simulation"))
            after[service_id] = {"cpu_percent":cpu,"memory_percent":memory,"latency_ms":latency,
                                 "error_rate":error,"active_connections":active,"max_connections":maximum}
        conn.execute("""UPDATE remediation_actions SET status='executed',
                     after_state_json=?, executed_at=? WHERE action_id=?""",
                     (json.dumps(after),ts,action_id))
    return get_action(action_id)

def execute_action(action_id):
    """Atomically claim an approved action so concurrent/replayed requests cannot repeat side effects."""
    action = get_action(action_id)
    if action["status"] != "approved":
        raise ValueError("Action must be approved and not previously executed")
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE remediation_actions SET status='executing' WHERE action_id=? AND status='approved'",
            (action_id,))
        if cursor.rowcount != 1:
            raise ValueError("Action was already claimed or executed; duplicate execution blocked")
    try:
        return _execute_action_claimed(action_id)
    except Exception:
        with get_connection() as conn:
            conn.execute(
                "UPDATE remediation_actions SET status='execution_failed' WHERE action_id=? AND status='executing'",
                (action_id,))
        raise

def verify_action(action_id):
    action = get_action(action_id)
    if action["status"] != "executed":
        raise ValueError("Only executed actions can be verified")
    params = action["parameters"]
    if action["action_type"] == "approved_custom_category_remediation":
        strategy=REMEDIATION_CATALOG.get(params.get("strategy_scenario"))
        if not strategy: raise ValueError("Custom verification strategy is not in the allow-list")
        state=_state(); checks={}; observed={}
        for service_id in strategy["recovery"]:
            row=state.get(service_id,{})
            observed[service_id]={key:row.get(key) for key in ("cpu_percent","memory_percent","latency_ms","error_rate","active_connections","max_connections")}
            if service_id=="ledger-service":
                checks["ledger_memory_below_80pct"]=row.get("memory_percent",999)<80
                checks["ledger_pool_below_capacity"]=row.get("active_connections",999)<row.get("max_connections",0)
                checks["ledger_latency_below_500ms"]=row.get("latency_ms",999999)<500
            if service_id=="payments-api":
                checks["payments_latency_below_500ms"]=row.get("latency_ms",999999)<500
                checks["payments_error_rate_below_5pct"]=row.get("error_rate",999)<5
                checks["payments_cpu_below_90pct"]=row.get("cpu_percent",999)<90
            if service_id=="edge-gateway": checks["gateway_latency_below_500ms"]=row.get("latency_ms",999999)<500
            if service_id=="fx-cache": checks["fx_cache_error_below_5pct"]=row.get("error_rate",999)<5
            if service_id=="fx-service": checks["fx_service_latency_below_500ms"]=row.get("latency_ms",999999)<500
        checks={key:checks.get(key,False) for key in strategy["checks"]}
        verified=bool(checks) and all(checks.values()); ts=now()
        result={"verified":verified,"checks":checks,"observed":observed,
                "note":"Synthetic approved category remediation; no production infrastructure was changed."}
        with get_connection() as conn:
            conn.execute("UPDATE remediation_actions SET status=?,verification_json=?,verified_at=? WHERE action_id=?",
                         ("verified" if verified else "verification_failed",json.dumps(result),ts,action_id))
            if verified: conn.execute("UPDATE incidents SET status='resolved',updated_at=? WHERE incident_id=?",(ts,action["incident_id"]))
        return get_action(action_id)
    spec = REMEDIATION_CATALOG.get(params.get("scenario"))
    if not spec:
        raise ValueError("No verification policy exists for this action")
    state = _state()
    checks = {}
    observed = {}
    for service_id, values in spec["recovery"].items():
        row = state.get(service_id, {})
        observed[service_id] = {key:row.get(key) for key in ("cpu_percent","memory_percent","latency_ms","error_rate","active_connections","max_connections","scenario")}
        if service_id == "ledger-service":
            checks["ledger_memory_below_80pct"] = row.get("memory_percent",999) < 80
            if params["scenario"] == "ledger_pool_saturation":
                checks["ledger_pool_capacity_restored_to_200"] = row.get("max_connections") == 200
                checks["ledger_pool_below_capacity"] = row.get("active_connections",999) < row.get("max_connections",0)
                checks["ledger_latency_below_500ms"] = row.get("latency_ms",999999) < 500
        if service_id == "payments-api":
            checks["payments_latency_below_500ms"] = row.get("latency_ms",999999) < 500
            checks["payments_error_rate_below_5pct"] = row.get("error_rate",999) < 5
            checks["payments_cpu_below_90pct"] = row.get("cpu_percent",999) < 90
        if service_id == "edge-gateway":
            checks["gateway_latency_below_500ms"] = row.get("latency_ms",999999) < 500
        if service_id == "fx-cache":
            checks["fx_cache_error_below_5pct"] = row.get("error_rate",999) < 5
        if service_id == "fx-service":
            checks["fx_service_latency_below_500ms"] = row.get("latency_ms",999999) < 500
    # Only evaluate checks relevant to this strategy.
    checks = {key:checks.get(key,False) for key in spec["checks"]}
    recovered = bool(checks) and all(checks.values())
    result = {"verified": recovered, "checks": checks, "observed": observed,
              "note": "Synthetic post-remediation telemetry; verifies this demonstration only."}
    ts = now()
    with get_connection() as conn:
        conn.execute("""UPDATE remediation_actions SET status=?, verification_json=?, verified_at=?
                     WHERE action_id=?""",
                     ("verified" if recovered else "verification_failed",json.dumps(result),ts,action_id))
        if recovered:
            conn.execute("""UPDATE incidents SET status='resolved', updated_at=?
                         WHERE incident_id=?""",(ts,action["incident_id"]))
    return get_action(action_id)
