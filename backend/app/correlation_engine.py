"""Dependency-aware grouping of active incidents and telemetry anomalies."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import json
from .database import get_connection
from .anomaly_engine import analyze_latest_anomalies

def build_incident_correlations(window_minutes: int = 60):
    if window_minutes not in {15, 30, 60, 180, 360}:
        raise ValueError("window_minutes must be one of: 15, 30, 60, 180, 360")
    cutoff = (datetime.now(timezone.utc)-timedelta(minutes=window_minutes)).isoformat()
    with get_connection() as conn:
        service_rows=conn.execute("SELECT service_id,display_name,dependencies_json FROM services").fetchall()
        incidents=conn.execute(
            """SELECT incident_id,title,severity,affected_service,probable_root_cause,status,summary,created_at,updated_at
               FROM incidents WHERE status NOT IN ('resolved','closed') AND created_at>=?
               ORDER BY created_at DESC""",(cutoff,)).fetchall()
    services={r["service_id"]:{"name":r["display_name"],"dependencies":json.loads(r["dependencies_json"])} for r in service_rows}
    reverse={sid:[] for sid in services}
    for sid,meta in services.items():
        for dep in meta["dependencies"]:
            reverse.setdefault(dep,[]).append(sid)
    anomaly=analyze_latest_anomalies()
    findings=anomaly.get("findings",[])
    by_service={}
    for f in findings: by_service.setdefault(f["service_id"],[]).append(f)

    def downstream(root):
        seen=set()
        stack=list(reverse.get(root,[]))
        while stack:
            item=stack.pop()
            if item in seen: continue
            seen.add(item)
            stack.extend(reverse.get(item,[]))
        return sorted(seen)

    # Candidate root services are anomalous services with downstream symptoms,
    # or explicit incident probable-root-cause matches.
    candidates=set()
    for sid in by_service:
        if downstream(sid): candidates.add(sid)
    for incident in incidents:
        root_text=(incident["probable_root_cause"] or "").lower()
        for sid in services:
            if sid.lower() in root_text: candidates.add(sid)
    groups=[]
    assigned_incidents=set()
    for root in sorted(candidates, key=lambda x: (0 if by_service.get(x) else 1,x)):
        impacted=downstream(root)
        related=[i for i in incidents if i["affected_service"] in impacted or i["affected_service"]==root]
        related_ids=[i["incident_id"] for i in related]
        assigned_incidents.update(related_ids)
        root_findings=by_service.get(root,[])
        downstream_findings=[f for sid in impacted for f in by_service.get(sid,[])]
        # Avoid creating empty groups from dependency metadata alone.
        if not (root_findings or related): continue
        groups.append({
            "group_id":f"CORR-{root.upper()}",
            "root_service":root,
            "root_service_name":services.get(root,{}).get("name",root),
            "root_evidence":root_findings,
            "related_incidents":related,
            "related_incident_ids":related_ids,
            "potentially_impacted_services":[{"service_id":sid,"name":services.get(sid,{}).get("name",sid),
                "has_anomaly":sid in by_service,"anomalies":by_service.get(sid,[])} for sid in impacted],
            "severity":"critical" if any(f["severity"]=="critical" for f in root_findings) else ("warning" if root_findings else "investigating"),
            "relationship_basis":"Declared service dependency graph and co-occurring telemetry anomalies.",
            "causality_warning":"This is a correlation hypothesis, not proof that the root service caused downstream symptoms."
        })
    ungrouped=[dict(i) for i in incidents if i["incident_id"] not in assigned_incidents]
    return {
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "window_minutes":window_minutes,
        "active_incident_count":len(incidents),
        "correlation_group_count":len(groups),
        "groups":groups,
        "ungrouped_incidents":ungrouped,
        "method":"Dependency graph traversal plus latest metric anomaly overlap.",
        "limitations":["Synthetic local environment only.","Dependency relationships indicate possible impact, not confirmed causality.",
                       "Only active incidents created inside the selected time window are included."]
    }
