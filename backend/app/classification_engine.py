"""Milestone 11: explainable incident classification and guarded P4 automation.

This engine uses explicit, auditable threshold policies rather than claiming to
train a machine-learning model. An external LLM is not trusted to set priority
or authorize remediation.
"""
from __future__ import annotations
import json
import uuid
import math
from datetime import datetime, timezone
from .database import get_connection
from .simulator import latest_telemetry, BASELINE

ALLOWED_METRICS = {"cpu_percent", "memory_percent", "latency_ms", "error_rate", "pool_utilization"}
SAFE_AUTO_METRICS = {"cpu_percent", "memory_percent"}


def now():
    return datetime.now(timezone.utc).isoformat()


def _audit(event_type, actor, resource_id, details):
    with get_connection() as conn:
        conn.execute("INSERT INTO platform_audit_events(event_type,actor,resource_id,details_json,created_at) VALUES (?,?,?,?,?)",
                     (event_type,actor,resource_id,json.dumps(details),now()))


BUILTIN_CATEGORIES = [
    ("builtin_ledger_pool_saturation","Database connection pool saturation","Ledger connection pool exhaustion with downstream payment impact.","ledger-service","pool_utilization",95,100,"%"),
    ("builtin_api_latency_spike","API latency spike","Payments API response latency is above its normal operating range.","payments-api","latency_ms",500,1500,"ms"),
    ("builtin_memory_pressure","Memory pressure","Ledger memory utilization is approaching capacity.","ledger-service","memory_percent",80,95,"%"),
    ("builtin_cpu_overload","CPU overload","Payments API CPU utilization is approaching saturation.","payments-api","cpu_percent",75,95,"%"),
    ("builtin_network_degradation","Network degradation","Gateway and dependent service latency indicate network degradation.","edge-gateway","latency_ms",500,1000,"ms"),
    ("builtin_cache_failure","Cache failure","FX cache error rate is elevated.","fx-cache","error_rate",5,10,"%"),
    ("builtin_deployment_regression","Deployment regression","Application errors increased after a deployment change.","payments-api","error_rate",5,10,"%"),
]


def seed_builtin_categories():
    ts=now()
    with get_connection() as conn:
        for item in BUILTIN_CATEGORIES:
            conn.execute("""INSERT OR IGNORE INTO incident_categories
                (category_id,name,description,service_id,metric,warning_threshold,critical_threshold,unit,
                 auto_remediation_enabled,active,created_by,created_at)
                VALUES (?,?,?,?,?,?,?,?,0,1,'system',?)""", (*item,ts))


def classify_existing_incident(incident_id, category_id, row):
    categories={x["category_id"]:x for x in list_categories(active_only=True)}
    category=categories.get(category_id)
    if not category: raise ValueError("Classification category not found")
    value=metric_value(row,category["metric"])
    warning=float(category["warning_threshold"]); critical=float(category["critical_threshold"])
    ratio=max(0.0,min(1.0,(value-warning)/(critical-warning)))
    score=int(round(25+75*ratio)); priority=_priority(score)
    confidence=round(min(0.97,0.82+(0.08 if value>=critical else 0.0)+(0.04 if row.get("status") in ("degraded","critical") else 0.0)),2)
    rationale=[f"{category['metric']} measured {value:g} {category['unit']}.",
        f"Warning threshold is {warning:g} {category['unit']} and critical threshold is {critical:g} {category['unit']}.",
        f"Normalized risk score {score}/100 maps to {priority}.",
        "This built-in scenario is classified by the deterministic evidence policy; human approval remains required."]
    decision="human_approval_required"
    with get_connection() as conn:
        conn.execute("UPDATE incidents SET severity=?,status='awaiting_approval',updated_at=? WHERE incident_id=?",(priority,now(),incident_id))
        conn.execute("""INSERT OR REPLACE INTO incident_classifications
            (incident_id,category_id,priority,risk_score,confidence,rationale_json,decision,classified_at)
            VALUES (?,?,?,?,?,?,?,?)""",(incident_id,category_id,priority,score,confidence,json.dumps(rationale),decision,now()))
    return {"incident_id":incident_id,"category":category_id,"priority":priority,"risk_score":score,
            "confidence":confidence,"decision":decision,"rationale":rationale}


def list_categories(active_only=False):
    query = "SELECT * FROM incident_categories" + (" WHERE active=1" if active_only else "") + " ORDER BY created_at DESC"
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
    return [{**dict(row), "auto_remediation_enabled": bool(row["auto_remediation_enabled"]),
             "active": bool(row["active"])} for row in rows]


def create_category(data, created_by):
    category_id = data.category_id.strip().lower()
    if not data.name.strip() or len(data.name.strip()) > 100:
        raise ValueError("Category name must contain 1 to 100 characters")
    if not data.description.strip() or len(data.description.strip()) > 500:
        raise ValueError("Category description must contain 1 to 500 characters")
    if not data.unit.strip() or len(data.unit.strip()) > 16:
        raise ValueError("Unit must contain 1 to 16 characters")
    if not category_id or len(category_id) > 64 or not all(c.isalnum() or c in "-_" for c in category_id):
        raise ValueError("category_id must contain only lowercase letters, numbers, hyphens or underscores (max 64 characters)")
    if data.metric not in ALLOWED_METRICS:
        raise ValueError(f"metric must be one of: {', '.join(sorted(ALLOWED_METRICS))}")
    if not math.isfinite(data.warning_threshold) or not math.isfinite(data.critical_threshold):
        raise ValueError("Thresholds must be finite numbers")
    if data.warning_threshold < 0 or data.critical_threshold <= data.warning_threshold:
        raise ValueError("critical_threshold must be greater than warning_threshold, and thresholds cannot be negative")
    if data.metric in {"cpu_percent","memory_percent","error_rate","pool_utilization"} and data.critical_threshold > 100:
        raise ValueError("Percentage thresholds cannot exceed 100")
    if data.metric == "latency_ms" and data.critical_threshold > 1000000:
        raise ValueError("Latency threshold cannot exceed 1,000,000 ms")
    if data.auto_remediation_enabled and data.metric not in SAFE_AUTO_METRICS:
        raise ValueError("Automatic remediation is restricted to CPU and memory baseline restoration")
    with get_connection() as conn:
        service = conn.execute("SELECT service_id FROM services WHERE service_id=?", (data.service_id,)).fetchone()
        if not service:
            raise ValueError("Unknown service_id")
        if conn.execute("SELECT 1 FROM incident_categories WHERE category_id=?", (category_id,)).fetchone():
            raise ValueError("category_id already exists")
        conn.execute("""INSERT INTO incident_categories
            (category_id,name,description,service_id,metric,warning_threshold,critical_threshold,unit,
             auto_remediation_enabled,active,created_by,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,1,?,?)""",
            (category_id,data.name.strip(),data.description.strip(),data.service_id,data.metric,
             data.warning_threshold,data.critical_threshold,data.unit.strip(),int(data.auto_remediation_enabled),
             created_by,now()))
    _audit("incident_category_registered",created_by,category_id,{"service_id":data.service_id,"metric":data.metric,
           "auto_remediation_enabled":bool(data.auto_remediation_enabled)})
    return next(x for x in list_categories() if x["category_id"] == category_id)


def metric_value(row, metric):
    if metric == "pool_utilization":
        return 100.0 * float(row.get("active_connections", 0)) / max(float(row.get("max_connections", 1)), 1.0)
    return float(row.get(metric, 0))


def _priority(score):
    if score >= 85: return "P1"
    if score >= 65: return "P2"
    if score >= 35: return "P3"
    return "P4"


def _safe_p4_restore(incident_id, category, current, measured):
    """Perform only a hard-coded synthetic CPU/memory baseline restore."""
    service_id = category["service_id"]
    baseline = BASELINE.get(service_id)
    if not baseline:
        return {"decision": "human_approval_required", "reason": "No safe baseline is defined for this service."}
    cpu, memory, latency, error, active, maximum = baseline
    # Only the signal metric is guaranteed to improve; all other fields return
    # to the repository's declared synthetic baseline for this demo service.
    after = {"cpu_percent": cpu, "memory_percent": memory, "latency_ms": latency,
             "error_rate": error, "active_connections": active, "max_connections": maximum}
    if category["metric"] == "cpu_percent" and after["cpu_percent"] >= category["warning_threshold"]:
        return {"decision": "human_approval_required", "reason": "Baseline does not clear the CPU warning threshold."}
    if category["metric"] == "memory_percent" and after["memory_percent"] >= category["warning_threshold"]:
        return {"decision": "human_approval_required", "reason": "Baseline does not clear the memory warning threshold."}
    ts = now()
    with get_connection() as conn:
        conn.execute("""INSERT INTO telemetry
            (service_id,timestamp,cpu_percent,memory_percent,latency_ms,error_rate,
             active_connections,max_connections,status,scenario)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (service_id,ts,cpu,memory,latency,error,active,maximum,"healthy","p4_auto_remediation"))
        check_value = after[category["metric"]]
        verified = check_value < category["warning_threshold"]
        verification = {"verified": verified, "checks": {f"{category['metric']}_below_warning": verified},
                        "observed_value": check_value, "warning_threshold": category["warning_threshold"],
                        "note": "Synthetic baseline restoration only; no production service was changed."}
        action_id = "ACT-AUTO-" + uuid.uuid4().hex[:8].upper()
        conn.execute("""INSERT INTO remediation_actions
            (action_id,incident_id,action_type,parameters_json,risk_level,status,requested_by,
             before_state_json,after_state_json,created_at,executed_at,verified_at,verification_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (action_id,incident_id,"auto_safe_baseline_restore",
             json.dumps({"service_id":service_id,"metric":category["metric"],"strategy":"restore_synthetic_baseline"}),
             "low","verified" if verified else "verification_failed","policy-engine",
             json.dumps({"measured_value":measured}),json.dumps(after),ts,ts,ts,json.dumps(verification)))
        if verified:
            conn.execute("UPDATE incidents SET status='resolved', updated_at=? WHERE incident_id=?", (ts,incident_id))
    return {"decision": "auto_remediated" if verified else "automatic_remediation_failed", "action_id": action_id,
            "verification": verification, "reason": "P4 safe baseline restoration was executed and checked."}


def classify_observation(category, row, measured=None, force=False):
    value = metric_value(row, category["metric"]) if measured is None else float(measured)
    warning = float(category["warning_threshold"])
    critical = float(category["critical_threshold"])
    if value < warning and not force:
        return {"detected": False, "message": "Signal is below the category warning threshold.", "observed_value": value}
    ratio = max(0.0, min(1.0, (value - warning) / (critical - warning)))
    score = int(round(25 + 75 * ratio))
    priority = _priority(score)
    confidence = round(min(0.97, 0.82 + (0.08 if value >= critical else 0.0) + (0.04 if row.get("status") in ("degraded","critical") else 0.0)), 2)
    rationale = [f"{category['metric']} measured {value:g} {category['unit']}.",
                 f"Warning threshold is {warning:g} {category['unit']} and critical threshold is {critical:g} {category['unit']}.",
                 f"Normalized risk score {score}/100 maps to {priority}.",
                 "Priority is computed by the deterministic policy engine; AI text cannot override this safety decision."]
    now_value = now()
    with get_connection() as conn:
        duplicate = conn.execute("""SELECT i.incident_id FROM incidents i
            JOIN incident_classifications c ON c.incident_id=i.incident_id
            WHERE c.category_id=? AND i.affected_service=? AND i.status NOT IN ('resolved','closed')
            ORDER BY i.created_at DESC LIMIT 1""", (category["category_id"],category["service_id"])).fetchone()
        if duplicate:
            return {"detected": True, "duplicate": True, "incident_id": duplicate["incident_id"],
                    "priority": priority, "risk_score": score, "message": "An active incident already exists for this category and service."}
        incident_id = "INC-" + category["category_id"].upper()[:20] + "-" + uuid.uuid4().hex[:8].upper()
        status = "awaiting_approval"
        conn.execute("""INSERT INTO incidents
            (incident_id,title,severity,affected_service,probable_root_cause,status,summary,scenario,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (incident_id,category["name"],priority,category["service_id"],
             f"Threshold anomaly in {category['metric']} for {category['service_id']}",status,
             category["description"],"developer_injected:"+category["category_id"],now_value,now_value))
        conn.execute("""INSERT INTO evidence
            (incident_id,service_id,evidence_type,observation,measured_value,threshold_value,created_at)
            VALUES (?,?,?,?,?,?,?)""",
            (incident_id,category["service_id"],category["metric"],
             f"{category['metric']} measured {value:g} {category['unit']} against warning threshold {warning:g} {category['unit']}.",
             str(value),str(warning),now_value))
        conn.execute("""INSERT INTO incident_classifications
            (incident_id,category_id,priority,risk_score,confidence,rationale_json,decision,classified_at)
            VALUES (?,?,?,?,?,?,?,?)""",
            (incident_id,category["category_id"],priority,score,confidence,json.dumps(rationale),
             "human_approval_required",now_value))
    decision = {"decision":"human_approval_required","reason":"P1–P3 incidents and categories without an explicitly enabled safe P4 policy require operator review."}
    if priority == "P4" and category["auto_remediation_enabled"]:
        decision = _safe_p4_restore(incident_id,category,row,value)
        with get_connection() as conn:
            conn.execute("UPDATE incident_classifications SET decision=? WHERE incident_id=?", (decision["decision"],incident_id))
    _audit("incident_classified","detection-engine",incident_id,{"category_id":category["category_id"],"priority":priority,
           "risk_score":score,"decision":decision["decision"]})
    return {"detected":True,"incident_id":incident_id,"category":category["category_id"],
            "priority":priority,"risk_score":score,"confidence":confidence,
            "decision":decision["decision"],"decision_details":decision,
            "rationale":rationale,"message":"Incident detected and classified by the explainable policy engine."}


def scan_latest_telemetry():
    rows = {r["service_id"]:r for r in latest_telemetry()}
    findings=[]
    for category in list_categories(active_only=True):
        row=rows.get(category["service_id"])
        if not row: continue
        value=metric_value(row,category["metric"])
        if value >= category["warning_threshold"]:
            findings.append(classify_observation(category,row,value))
    return {"services_scanned":len(rows),"categories_scanned":len(list_categories(active_only=True)),
            "findings":findings,"detected_count":sum(1 for x in findings if x.get("detected")),
            "data_source":"latest_recorded_synthetic_telemetry"}


def inject_category_signal(category_id, measured_value):
    categories={x["category_id"]:x for x in list_categories(active_only=True)}
    category=categories.get(category_id)
    if not category: raise ValueError("Active category not found")
    rows={r["service_id"]:r for r in latest_telemetry()}
    current=rows.get(category["service_id"])
    if not current: raise ValueError("No telemetry exists for the selected service")
    value=float(measured_value)
    if not math.isfinite(value) or value < 0: raise ValueError("measured_value must be a finite non-negative number")
    if category["metric"] in {"cpu_percent","memory_percent","error_rate","pool_utilization"} and value > 100:
        raise ValueError("Percentage metrics cannot exceed 100")
    if category["metric"] == "latency_ms" and value > 1000000:
        raise ValueError("Latency value cannot exceed 1,000,000 ms")
    updated={k:current[k] for k in ("cpu_percent","memory_percent","latency_ms","error_rate","active_connections","max_connections")}
    if category["metric"] == "pool_utilization":
        if value > 100: raise ValueError("pool_utilization cannot exceed 100")
        updated["active_connections"]=round(updated["max_connections"]*value/100)
    else:
        updated[category["metric"]]=value
    status="critical" if value >= category["critical_threshold"] else "degraded"
    ts=now()
    with get_connection() as conn:
        conn.execute("""INSERT INTO telemetry
            (service_id,timestamp,cpu_percent,memory_percent,latency_ms,error_rate,
             active_connections,max_connections,status,scenario)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (category["service_id"],ts,updated["cpu_percent"],updated["memory_percent"],
             updated["latency_ms"],updated["error_rate"],updated["active_connections"],
             updated["max_connections"],status,"developer_injected:"+category_id))
    _audit("developer_telemetry_injected","developer-token",category_id,{"service_id":category["service_id"],"metric":category["metric"],"measured_value":value})
    result=classify_observation(category,{**updated,"status":status},value)
    return {"telemetry_recorded":True,"service_id":category["service_id"],"metric":category["metric"],
            "measured_value":value,"classification":result}


def get_classification(incident_id):
    with get_connection() as conn:
        row=conn.execute("""SELECT c.*,k.name AS category_name,k.description AS category_description
            FROM incident_classifications c JOIN incident_categories k ON k.category_id=c.category_id
            WHERE c.incident_id=?""",(incident_id,)).fetchone()
    if not row:return None
    item=dict(row); item["rationale"]=json.loads(item.pop("rationale_json")); return item
