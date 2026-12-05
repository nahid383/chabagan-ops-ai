"""Allow-listed synthetic incident scenario catalog and injection."""
from datetime import datetime, timezone
import uuid
from .database import get_connection
from .simulator import record_snapshot, latest_telemetry
from .classification_engine import classify_existing_incident
from .detection import run_detection

SCENARIOS = {
 "ledger_pool_saturation": {"name":"Database connection pool saturation","service":"ledger-service","affected":"payments-api","severity":"SEV-2","cause":"ledger-service max_connections configuration reduced from 200 to 20","summary":"Ledger max_connections was reduced from 200 to 20. The pool is fully occupied, ledger requests are rejected or delayed, and downstream payments-api errors have increased.","evidence_metric":"connection_pool","value":"20/20","threshold":"95%","observation":"Ledger connection pool maximum was reduced from 200 to 20; all 20 available connections are occupied while payment errors are elevated."},
 "api_latency_spike": {"name":"API latency spike","service":"payments-api","affected":"payments-api","severity":"SEV-2","cause":"payments-api request processing latency","summary":"Payments API latency has increased sharply and may affect request completion.","evidence_metric":"latency","value":"1250 ms","threshold":"500 ms","observation":"Payments API latency is above the warning threshold."},
 "memory_pressure": {"name":"Ledger memory pressure","service":"ledger-service","affected":"ledger-service","severity":"SEV-2","cause":"ledger-service memory pressure","summary":"Ledger memory utilization is critically high and may lead to instability.","evidence_metric":"memory","value":"97%","threshold":"80%","observation":"Ledger memory utilization is above the warning threshold."},
 "cpu_overload": {"name":"Payments API CPU overload","service":"payments-api","affected":"payments-api","severity":"SEV-2","cause":"payments-api CPU saturation","summary":"Payments API CPU utilization is critically high and may increase request latency.","evidence_metric":"cpu","value":"97%","threshold":"90%","observation":"Payments API CPU utilization is above the critical threshold."},
 "network_degradation": {"name":"Network communication degradation","service":"edge-gateway","affected":"payments-api","severity":"SEV-2","cause":"network path latency between gateway and services","summary":"Multiple dependent services show increased latency consistent with network degradation.","evidence_metric":"latency","value":"1150 ms","threshold":"500 ms","observation":"Gateway and downstream service latency are elevated."},
 "cache_failure": {"name":"FX cache failure","service":"fx-cache","affected":"fx-service","severity":"SEV-2","cause":"fx-cache service failure","summary":"FX cache is degraded and the FX service is experiencing elevated latency and errors.","evidence_metric":"error_rate","value":"6.4%","threshold":"5%","observation":"FX cache error rate is above the critical threshold."},
 "deployment_regression": {"name":"Deployment regression","service":"payments-api","affected":"payments-api","severity":"SEV-2","cause":"payments-api deployment regression","summary":"Payments API errors and latency increased after a synthetic deployment event.","evidence_metric":"error_rate","value":"9.1%","threshold":"5%","observation":"Payments API error rate is above the critical threshold."}
}

def list_scenarios():
    return [{"scenario":key,**value} for key,value in SCENARIOS.items()]

def inject_scenario(scenario):
    if scenario not in SCENARIOS:
        raise ValueError("Unsupported scenario")
    spec=SCENARIOS[scenario]
    snapshot=record_snapshot(scenario)
    if scenario == "ledger_pool_saturation":
        detected = run_detection()
        if not detected.get("detected"):
            raise ValueError("The injected 200-to-20 ledger regression did not satisfy incident detection rules.")
        return {"simulation":snapshot,"detection":detected}
    now=datetime.now(timezone.utc).isoformat()
    incident_id=f"INC-{scenario.upper()}-{uuid.uuid4().hex[:8].upper()}"
    with get_connection() as conn:
        conn.execute("""INSERT INTO incidents
          (incident_id,title,severity,affected_service,probable_root_cause,status,summary,scenario,created_at,updated_at)
          VALUES (?,?,?,?,?,?,?,?,?,?)""",
          (incident_id,spec["name"],spec["severity"],spec["affected"],spec["cause"],"investigating",spec["summary"],scenario,now,now))
        conn.execute("""INSERT INTO evidence
          (incident_id,service_id,evidence_type,observation,measured_value,threshold_value,created_at)
          VALUES (?,?,?,?,?,?,?)""",
          (incident_id,spec["service"],spec["evidence_metric"],spec["observation"],spec["value"],spec["threshold"],now))
    current={row["service_id"]:row for row in latest_telemetry()}.get(spec["service"])
    classification=classify_existing_incident(incident_id,"builtin_"+scenario,current or {})
    return {"simulation":snapshot,"detection":{"detected":True,"incident_id":incident_id,
      "probable_root_cause":spec["cause"],"affected_service":spec["affected"],
      "evidence_count":1,"classification":classification,
      "message":"Scenario-specific synthetic incident injected, detected and classified."}}
