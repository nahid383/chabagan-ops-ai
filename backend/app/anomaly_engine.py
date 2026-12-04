"""Deterministic multi-service anomaly detection for synthetic telemetry."""
from __future__ import annotations
from datetime import datetime, timezone
from .database import get_connection
from .simulator import latest_telemetry

THRESHOLDS = {
    "latency_ms": {"warning": 500, "critical": 1500, "unit": "ms", "label": "Latency"},
    "error_rate": {"warning": 2.0, "critical": 5.0, "unit": "%", "label": "Error rate"},
    "cpu_percent": {"warning": 75.0, "critical": 90.0, "unit": "%", "label": "CPU utilization"},
    "memory_percent": {"warning": 80.0, "critical": 95.0, "unit": "%", "label": "Memory utilization"},
    "pool_utilization": {"warning": 80.0, "critical": 95.0, "unit": "%", "label": "Connection pool utilization"},
}

def analyze_latest_anomalies():
    telemetry = latest_telemetry()
    by_id = {row["service_id"]: row for row in telemetry}
    with get_connection() as conn:
        service_rows = conn.execute("SELECT service_id, display_name, dependencies_json FROM services").fetchall()
    import json
    services = {row["service_id"]: {"name": row["display_name"], "dependencies": json.loads(row["dependencies_json"])} for row in service_rows}
    findings = []
    for service_id, row in by_id.items():
        metrics = {
            "latency_ms": float(row["latency_ms"]),
            "error_rate": float(row["error_rate"]),
            "cpu_percent": float(row["cpu_percent"]),
            "memory_percent": float(row["memory_percent"]),
            "pool_utilization": (float(row["active_connections"]) / max(float(row["max_connections"]), 1)) * 100,
        }
        for metric, value in metrics.items():
            rule = THRESHOLDS[metric]
            if value >= rule["critical"]:
                level = "critical"
            elif value >= rule["warning"]:
                level = "warning"
            else:
                continue
            findings.append({
                "service_id": service_id,
                "service_name": services.get(service_id, {}).get("name", service_id),
                "metric": metric,
                "metric_label": rule["label"],
                "value": round(value, 2),
                "unit": rule["unit"],
                "threshold": rule[level],
                "severity": level,
                "timestamp": row["timestamp"],
                "scenario": row.get("scenario", "unknown"),
                "explanation": f'{rule["label"]} is {round(value, 2)} {rule["unit"]}, crossing the {level} threshold of {rule[level]} {rule["unit"]}.',
            })
    # Dependency context is a relationship clue, not a causal proof.
    for finding in findings:
        deps = services.get(finding["service_id"], {}).get("dependencies", [])
        finding["dependencies"] = deps
        finding["upstream_anomalies"] = [
            {"service_id": dep, "service_name": services.get(dep, {}).get("name", dep)}
            for dep in deps
            if any(x["service_id"] == dep for x in findings)
        ]
    findings.sort(key=lambda x: (0 if x["severity"] == "critical" else 1, x["service_id"], x["metric"]))
    critical = sum(1 for x in findings if x["severity"] == "critical")
    warning = sum(1 for x in findings if x["severity"] == "warning")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_source": "latest_recorded_synthetic_telemetry",
        "services_checked": len(telemetry),
        "anomaly_count": len(findings),
        "critical_count": critical,
        "warning_count": warning,
        "findings": findings,
        "method": "Fixed, explainable metric thresholds plus declared dependency context.",
        "limitations": [
            "This is deterministic threshold detection, not a trained machine-learning model.",
            "Dependency overlap is contextual evidence, not proof of causation.",
            "Only the latest recorded synthetic telemetry per service is evaluated."
        ]
    }
