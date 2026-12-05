"""Milestone 12: incident log and distributed trace correlation.

The current implementation creates deterministic synthetic forensic records from
known incident evidence. It does not claim to ingest production logs or traces.
"""
from datetime import datetime, timezone, timedelta
import uuid
from .database import get_connection

def _now():
    return datetime.now(timezone.utc)

def ensure_forensic_fixtures(incident_id: str):
    with get_connection() as conn:
        incident = conn.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
        if incident is None:
            raise ValueError("Incident not found")
        existing = conn.execute("SELECT COUNT(*) FROM incident_logs WHERE incident_id=?", (incident_id,)).fetchone()[0]
        if existing:
            return
        evidence = conn.execute("SELECT * FROM evidence WHERE incident_id=? ORDER BY evidence_id", (incident_id,)).fetchall()
    ts = _now()
    service = incident["affected_service"]
    scenario = incident["scenario"]
    templates = {
        "ledger_pool_saturation": [
            ("ledger-service","ERROR","connection acquisition timed out: pool capacity reached","db-pool"),
            ("ledger-service","WARN","pool wait duration exceeded 1500ms","connection-manager"),
            ("payments-api","ERROR","ledger dependency returned upstream timeout","payment-handler"),
        ],
        "api_latency_spike": [
            ("payments-api","WARN","request processing duration exceeded latency budget","request-handler"),
            ("payments-api","ERROR","upstream request deadline exceeded","gateway-client"),
        ],
        "memory_pressure": [
            ("ledger-service","WARN","heap usage crossed configured warning threshold","runtime"),
            ("ledger-service","ERROR","allocation pressure and garbage collection delay observed","runtime"),
        ],
        "cpu_overload": [
            ("payments-api","WARN","worker CPU utilization above warning threshold","worker-pool"),
            ("payments-api","ERROR","request queue wait time increased under CPU pressure","scheduler"),
        ],
        "network_degradation": [
            ("edge-gateway","WARN","upstream connection latency increased","network-client"),
            ("payments-api","ERROR","dependency request timed out","http-client"),
        ],
        "cache_failure": [
            ("fx-cache","ERROR","cache lookup failed; fallback path activated","cache-client"),
            ("fx-service","WARN","fallback lookup increased response duration","rate-handler"),
        ],
        "deployment_regression": [
            ("payments-api","ERROR","request handler returned elevated 5xx responses after release","application"),
            ("payments-api","WARN","new deployment version differs from last known good","release-controller"),
        ],
    }
    records = templates.get(scenario, [(service,"WARN","service telemetry crossed an incident threshold","telemetry-rule")])
    logs=[]
    for offset,(sid,level,message,source) in enumerate(records):
        logs.append((incident_id,sid,(ts+timedelta(seconds=offset*2)).isoformat(),level,message,source))
    trace_id = "tr-" + uuid.uuid4().hex[:12]
    spans=[]
    for idx,(sid,level,message,source) in enumerate(records):
        spans.append(("sp-"+uuid.uuid4().hex[:10],trace_id,incident_id,sid,
                      spans[idx-1][0] if idx else None,
                      source, 180.0 + idx*420.0 if level=="ERROR" else 90.0+idx*35.0,
                      "error" if level=="ERROR" else "ok",(ts+timedelta(seconds=idx*2)).isoformat()))
    with get_connection() as conn:
        conn.executemany("""INSERT INTO incident_logs
            (incident_id,service_id,timestamp,level,message,source) VALUES (?,?,?,?,?,?)""",logs)
        conn.executemany("""INSERT INTO trace_spans
            (span_id,trace_id,incident_id,service_id,parent_span_id,operation,duration_ms,status,timestamp)
            VALUES (?,?,?,?,?,?,?,?,?)""",spans)

def get_forensic_report(incident_id: str):
    ensure_forensic_fixtures(incident_id)
    with get_connection() as conn:
        incident=conn.execute("SELECT * FROM incidents WHERE incident_id=?",(incident_id,)).fetchone()
        logs=conn.execute("SELECT * FROM incident_logs WHERE incident_id=? ORDER BY timestamp",(incident_id,)).fetchall()
        spans=conn.execute("SELECT * FROM trace_spans WHERE incident_id=? ORDER BY timestamp",(incident_id,)).fetchall()
        evidence=conn.execute("SELECT * FROM evidence WHERE incident_id=? ORDER BY evidence_id",(incident_id,)).fetchall()
        changes=conn.execute("SELECT * FROM config_changes WHERE scenario=? ORDER BY changed_at DESC",(incident["scenario"],)).fetchall()
        commits=conn.execute("SELECT * FROM commit_history WHERE scenario=? ORDER BY committed_at DESC",(incident["scenario"],)).fetchall()
        services=conn.execute("SELECT * FROM services").fetchall()
    logs=[dict(x) for x in logs]; spans=[dict(x) for x in spans]; evidence=[dict(x) for x in evidence]
    changes=[dict(x) for x in changes]; commits=[dict(x) for x in commits]; services=[dict(x) for x in services]
    errors=[x for x in logs if x["level"]=="ERROR"]
    slow=[x for x in spans if x["duration_ms"]>=500]
    counts={}
    for span in spans: counts[span["service_id"]]=counts.get(span["service_id"],0)+1
    # A service with direct error logs and slow spans is surfaced as a candidate,
    # never asserted as a proven root cause.
    candidates=[]
    for sid in sorted(set([x["service_id"] for x in errors]+[x["service_id"] for x in slow])):
        ecount=sum(1 for x in errors if x["service_id"]==sid)
        slow_count=sum(1 for x in slow if x["service_id"]==sid)
        score=min(0.95,0.45+0.18*ecount+0.12*slow_count)
        candidates.append({"service_id":sid,"error_log_count":ecount,"slow_span_count":slow_count,
                           "correlation_score":round(score,2),
                           "interpretation":"Candidate based on correlated synthetic error logs and trace latency."})
    candidates.sort(key=lambda x:x["correlation_score"],reverse=True)
    import json
    dependencies={row["service_id"]:json.loads(row["dependencies_json"]) for row in services}
    root_service="ledger-service" if incident["scenario"]=="ledger_pool_saturation" else incident["affected_service"]
    direct=[]; indirect=[]; frontier={root_service}; seen={root_service}
    depth=0
    while frontier and depth<5:
        next_frontier=set()
        for candidate_service, deps in dependencies.items():
            if candidate_service in seen: continue
            if any(dep in frontier for dep in deps):
                next_frontier.add(candidate_service)
        if depth==0: direct=sorted(next_frontier)
        else: indirect.extend(sorted(next_frontier))
        seen.update(next_frontier); frontier=next_frontier; depth+=1
    return {"incident_id":incident_id,"data_source":"synthetic_forensic_fixtures",
            "scenario":incident["scenario"],"logs":logs,"trace_spans":spans,
            "summary":{"log_count":len(logs),"error_count":len(errors),"trace_count":len(spans),
                       "slow_span_count":len(slow),"trace_ids":sorted(set(x["trace_id"] for x in spans))},
            "root_cause_candidates":candidates,
            "attribution":{"probable_origin_service":root_service,
                           "configuration_changes":changes,"related_commits":commits,
                           "basis":"Exact service ID, scenario-linked configuration revision and commit fixture."},
            "blast_radius":{"root_service":root_service,"directly_affected_services":direct,
                            "indirectly_affected_services":sorted(set(indirect)),
                            "all_affected_services":sorted(set(direct+indirect)),
                            "user_visible":incident["scenario"]=="ledger_pool_saturation",
                            "severity":"SEV-2" if incident["scenario"]=="ledger_pool_saturation" else incident["severity"]},
            "evidence_links":[{"evidence_id":x["evidence_id"],"service_id":x["service_id"],
                               "type":x["evidence_type"],"observation":x["observation"]} for x in evidence],
            "limitations":["Logs and traces are synthetic fixtures generated for this incident scenario.",
                           "Correlation scores are heuristic ranking signals, not causal probabilities.",
                           "No production log collector, tracing backend or external observability platform is connected."]}
