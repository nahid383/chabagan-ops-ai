"""Evidence-grounded incident analysis with an optional Gemini provider.

The deterministic path is always available. The LLM path may explain evidence,
but it cannot execute remediation or override backend safety rules.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from .database import get_connection


def _load_context(incident_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        incident = conn.execute(
            "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
        ).fetchone()
        if incident is None:
            raise ValueError("Incident not found")
        evidence = conn.execute(
            "SELECT * FROM evidence WHERE incident_id = ? ORDER BY evidence_id",
            (incident_id,),
        ).fetchall()
        config_changes = conn.execute(
            "SELECT * FROM config_changes WHERE scenario = ? ORDER BY change_id",
            (incident["scenario"],),
        ).fetchall()
        commits = conn.execute(
            "SELECT * FROM commit_history WHERE scenario = ? ORDER BY commit_id",
            (incident["scenario"],),
        ).fetchall()
        return {
            "incident": dict(incident),
            "evidence": [dict(row) for row in evidence],
            "config_changes": [dict(row) for row in config_changes],
            "commits": [dict(row) for row in commits],
        }


def _deterministic_analysis(context: dict[str, Any]) -> dict[str, Any]:
    """Transparent fallback; does not claim that seeded history proves causality."""
    evidence = context["evidence"]
    ledger_evidence = [e for e in evidence if e["service_id"] == "ledger-service"]
    payment_evidence = [e for e in evidence if e["service_id"] == "payments-api"]
    config_changes = context["config_changes"]
    commits = context["commits"]

    pool = next((e for e in ledger_evidence if e["evidence_type"] == "connection_pool"), None)
    latency = next((e for e in ledger_evidence if e["evidence_type"] == "latency"), None)
    errors = next((e for e in payment_evidence if e["evidence_type"] == "error_rate"), None)

    findings = []
    if pool:
        findings.append({
            "claim": "Ledger connection pool is saturated.",
            "evidence_ids": [pool["evidence_id"]],
            "interpretation": pool["observation"],
        })
    if latency:
        findings.append({
            "claim": "Ledger latency is elevated.",
            "evidence_ids": [latency["evidence_id"]],
            "interpretation": latency["observation"],
        })
    if errors:
        findings.append({
            "claim": "Payments API is experiencing elevated errors.",
            "evidence_ids": [errors["evidence_id"]],
            "interpretation": errors["observation"],
        })

    if pool and errors:
        root_cause = "ledger-service connection pool saturation"
        confidence = 0.86
        explanation = (
            "The ledger service has direct resource saturation evidence, while the downstream "
            "payments API has elevated errors. The service dependency graph shows that payments-api "
            "depends on ledger-service. This supports ledger saturation as the leading hypothesis, "
            "but the synthetic scenario alone does not prove causality in a real environment."
        )
    else:
        root_cause = "Insufficient evidence to identify a root cause"
        confidence = 0.25
        explanation = (
            "The available observations do not establish a sufficiently supported causal chain. "
            "Collect additional telemetry and inspect recent changes before selecting a root cause."
        )

    change_summary = [
        {
            "change_id": row["change_id"],
            "service_id": row["service_id"],
            "description": row["description"],
            "risk": row["risk"],
            "note": "Scenario fixture; temporal association is not proof of causation.",
        }
        for row in config_changes
    ]
    commit_summary = [
        {
            "commit_hash": row["commit_hash"],
            "service_id": row["service_id"],
            "message": row["message"],
            "author": row["author"],
            "note": "Synthetic commit metadata supplied for this demonstration.",
        }
        for row in commits
    ]

    return {
        "provider": "deterministic_fallback",
        "root_cause": root_cause,
        "affected_service": context["incident"]["affected_service"],
        "confidence": confidence,
        "explanation": explanation,
        "findings": findings,
        "configuration_changes": change_summary,
        "related_commits": commit_summary,
        "alternative_hypotheses": [
            "A network or downstream dependency issue could produce similar symptoms; no network-path evidence is included in this scenario."
        ],
        "recommended_next_checks": [
            "Inspect ledger connection acquisition timeouts and pool wait duration.",
            "Compare the ledger pool configuration with the last known healthy configuration.",
            "Correlate the incident start time with the recorded deployment and configuration timestamps.",
        ],
        "limitations": [
            "Telemetry, configuration changes and commits are synthetic challenge fixtures.",
            "The listed change and commit are temporally relevant clues, not verified causes.",
            "This analysis recommends investigation only; it does not execute remediation.",
        ],
    }


def _gemini_analysis(context: dict[str, Any]) -> dict[str, Any] | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip()
    if not api_key or not model:
        return None

    prompt = """You are an SRE incident analyst. Analyze only the supplied fictional evidence.
Return ONLY valid JSON with keys: root_cause, affected_service, confidence (0 to 1),
explanation, findings (array of {claim,evidence_ids,interpretation}),
configuration_changes (array), related_commits (array), alternative_hypotheses (array),
recommended_next_checks (array), limitations (array).
Do not invent evidence IDs, metrics, changes, commits, or causal certainty. Distinguish
observed facts from hypotheses. A nearby configuration change or commit is not proof
of causation. Never propose executing a change. If evidence is insufficient, say so.

INPUT DATA:\n""" + json.dumps(context, ensure_ascii=False, default=str)

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + model
        + ":generateContent?key="
        + api_key
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        parsed["provider"] = "gemini"
        # Validate the most important output fields before accepting model output.
        if not isinstance(parsed.get("root_cause"), str):
            return None
        confidence = float(parsed.get("confidence", 0))
        parsed["confidence"] = min(1.0, max(0.0, confidence))
        parsed.setdefault("findings", [])
        parsed.setdefault("configuration_changes", [])
        parsed.setdefault("related_commits", [])
        parsed.setdefault("alternative_hypotheses", [])
        parsed.setdefault("recommended_next_checks", [])
        parsed.setdefault("limitations", [])
        # Do not allow the model to cite evidence, changes, or commits absent from the database.
        valid_evidence_ids = {row["evidence_id"] for row in context["evidence"]}
        for finding in parsed.get("findings", []):
            if isinstance(finding, dict):
                finding["evidence_ids"] = [
                    item for item in finding.get("evidence_ids", []) if item in valid_evidence_ids
                ]
        valid_change_ids = {row["change_id"] for row in context["config_changes"]}
        parsed["configuration_changes"] = [
            item for item in parsed.get("configuration_changes", [])
            if isinstance(item, dict) and item.get("change_id") in valid_change_ids
        ]
        valid_commit_hashes = {row["commit_hash"] for row in context["commits"]}
        parsed["related_commits"] = [
            item for item in parsed.get("related_commits", [])
            if isinstance(item, dict) and item.get("commit_hash") in valid_commit_hashes
        ]
        parsed["affected_service"] = context["incident"]["affected_service"]
        return parsed
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
        return None


def analyze_incident(incident_id: str) -> dict[str, Any]:
    context = _load_context(incident_id)
    analysis = _gemini_analysis(context)
    if analysis is None:
        analysis = _deterministic_analysis(context)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO analysis_runs (incident_id, provider, result_json, created_at)
               VALUES (?, ?, ?, ?)""",
            (incident_id, analysis["provider"], json.dumps(analysis), now),
        )
    return {"incident_id": incident_id, "analysis": analysis, "created_at": now}


def latest_analysis(incident_id: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM analysis_runs WHERE incident_id = ? ORDER BY analysis_id DESC LIMIT 1",
            (incident_id,),
        ).fetchone()
    if row is None:
        return None
    return {"analysis_id": row["analysis_id"], "provider": row["provider"],
            "analysis": json.loads(row["result_json"]), "created_at": row["created_at"]}
