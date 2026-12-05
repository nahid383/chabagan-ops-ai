"""Explainable trend-based early warning analysis.

Statistical trend extrapolation over recorded synthetic telemetry, not a trained ML
model and not a calibrated probability of incident occurrence.
"""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import json
from .database import get_connection

METRICS = {
    "latency_ms": {"label": "Latency", "unit": "ms", "warning": 500.0, "critical": 1500.0},
    "error_rate": {"label": "Error rate", "unit": "%", "warning": 2.0, "critical": 5.0},
    "cpu_percent": {"label": "CPU utilization", "unit": "%", "warning": 75.0, "critical": 90.0},
    "memory_percent": {"label": "Memory utilization", "unit": "%", "warning": 80.0, "critical": 95.0},
}

def _slope(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xb, yb = sum(xs)/len(xs), sum(ys)/len(ys)
    denom = sum((x-xb)**2 for x in xs)
    return 0.0 if denom == 0 else sum((x-xb)*(y-yb) for x,y in points)/denom

def analyze_predictive_risk(hours: int = 6, service_id: str | None = None):
    if hours not in {1, 6, 24, 168}:
        raise ValueError("hours must be one of: 1, 6, 24, 168")
    cutoff = (datetime.now(timezone.utc)-timedelta(hours=hours)).isoformat()
    with get_connection() as conn:
        if service_id:
            known = conn.execute("SELECT service_id, display_name, dependencies_json FROM services WHERE service_id=?", (service_id,)).fetchone()
            if not known:
                raise ValueError("Unknown service_id")
            service_rows = [known]
        else:
            service_rows = conn.execute("SELECT service_id, display_name, dependencies_json FROM services ORDER BY service_id").fetchall()
        meta = {r["service_id"]: {"name":r["display_name"],"dependencies":json.loads(r["dependencies_json"])} for r in service_rows}
        ids = list(meta)
        if not ids:
            return {"generated_at":datetime.now(timezone.utc).isoformat(),"services_analyzed":0,"predictions":[],"insufficient_data":[]}
        marks = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"""SELECT service_id,timestamp,latency_ms,error_rate,cpu_percent,memory_percent,
                       active_connections,max_connections FROM telemetry
                WHERE timestamp>=? AND service_id IN ({marks})
                ORDER BY service_id,timestamp""", [cutoff,*ids]).fetchall()
    grouped = {sid:[] for sid in ids}
    for row in rows: grouped[row["service_id"]].append(dict(row))
    predictions, insufficient = [], []
    for sid, samples in grouped.items():
        if len(samples) < 3:
            insufficient.append({"service_id":sid,"service_name":meta[sid]["name"],"samples":len(samples),
                                 "required_samples":3,"message":"Collect at least three telemetry snapshots to estimate a trend."})
            continue
        try:
            times=[datetime.fromisoformat(x["timestamp"].replace("Z","+00:00")) for x in samples]
        except (TypeError,ValueError):
            continue
        origin=times[0]
        xs=[(t-origin).total_seconds()/60 for t in times]
        if max(xs)-min(xs)<0.25:
            insufficient.append({"service_id":sid,"service_name":meta[sid]["name"],"samples":len(samples),
                                 "message":"Snapshots span less than 15 seconds; more history is needed."})
            continue
        metrics={
            "latency_ms":[float(x["latency_ms"]) for x in samples],
            "error_rate":[float(x["error_rate"]) for x in samples],
            "cpu_percent":[float(x["cpu_percent"]) for x in samples],
            "memory_percent":[float(x["memory_percent"]) for x in samples],
            "pool_utilization":[float(x["active_connections"])/max(float(x["max_connections"]),1)*100 for x in samples],
        }
        metric_results=[]
        for key, values in metrics.items():
            if key=="pool_utilization":
                label,unit,warning,critical="Connection pool utilization","%",80.0,95.0
            else:
                rule=METRICS[key]
                label,unit,warning,critical=rule["label"],rule["unit"],rule["warning"],rule["critical"]
            slope=_slope(list(zip(xs,values)))
            current=values[-1]
            proximity=min(1.0,max(0.0,current/critical))*65
            trend_bonus=min(35.0,max(0.0,slope*30/max(critical,1)*35))
            score=round(min(100.0,proximity+trend_bonus),1)
            eta=round((warning-current)/slope,1) if slope>0.0001 and current<warning else None
            if current>=critical: status="critical_now"
            elif current>=warning: status="warning_now"
            elif eta is not None and eta<=60: status="early_warning"
            else: status="stable"
            metric_results.append({
                "metric":key,"label":label,"current":round(current,2),"unit":unit,
                "warning_threshold":warning,"critical_threshold":critical,
                "trend_per_minute":round(slope,4),
                "direction":"rising" if slope>0.0001 else ("falling" if slope< -0.0001 else "flat"),
                "estimated_minutes_to_warning":eta,"risk_score":score,"status":status,"samples":len(values)
            })
        risk=max((x["risk_score"] for x in metric_results),default=0)
        if any(x["status"]=="critical_now" for x in metric_results): overall="critical"
        elif any(x["status"]=="warning_now" for x in metric_results): overall="elevated"
        elif any(x["status"]=="early_warning" for x in metric_results): overall="watch"
        else: overall="low"
        predictions.append({
            "service_id":sid,"service_name":meta[sid]["name"],"overall_risk":overall,
            "risk_score":risk,"samples":len(samples),"window_hours":hours,
            "rising_metrics":sum(x["direction"]=="rising" for x in metric_results),
            "dependencies":meta[sid]["dependencies"],"metrics":metric_results,
            "interpretation":"One or more metrics are approaching configured thresholds." if overall!="low" else "No monitored metric currently indicates an imminent threshold crossing."
        })
    predictions.sort(key=lambda x:x["risk_score"],reverse=True)
    return {
        "generated_at":datetime.now(timezone.utc).isoformat(),"window_hours":hours,
        "services_analyzed":len(predictions),"insufficient_data":insufficient,
        "predictions":predictions,
        "method":"Ordinary least-squares trend slopes plus a transparent threshold-proximity heuristic.",
        "score_note":"Risk score is a prioritization heuristic, not a calibrated probability.",
        "limitations":["Requires at least three snapshots spanning 15 seconds.",
                       "Linear extrapolation may be unreliable when workloads change abruptly.",
                       "Uses synthetic simulator telemetry, not production observations.",
                       "No trained machine-learning model or validated incident probability is claimed."]
    }
