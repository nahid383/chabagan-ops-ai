"""R1 user-visible SLI and error-budget burn calculations."""
from datetime import datetime, timezone, timedelta
from .database import get_connection

DEFAULT_SLO = 99.9
def calculate_sli(service_id="payments-api", slo_target=DEFAULT_SLO):
    now=datetime.now(timezone.utc)
    with get_connection() as conn:
        rows=conn.execute("""SELECT * FROM request_observations
            WHERE service_id=? ORDER BY timestamp DESC""",(service_id,)).fetchall()
    def window(hours):
        cutoff=(now-timedelta(hours=hours)).isoformat()
        selected=[dict(r) for r in rows if r["timestamp"]>=cutoff]
        total=sum(max(0,int(r["total_requests"])-int(r["excluded_requests"])) for r in selected)
        failed=sum(min(int(r["failed_requests"]),max(0,int(r["total_requests"])-int(r["excluded_requests"]))) for r in selected)
        good=max(0,total-failed)
        sli=(good/total*100) if total else None
        error_rate=(failed/total*100) if total else None
        allowed_error=max(0.000001,100-float(slo_target))
        burn=(error_rate/allowed_error) if error_rate is not None else None
        budget_consumed=(error_rate/allowed_error*100) if error_rate is not None else None
        return {"window_hours":hours,"total_user_requests":total,"failed_user_requests":failed,
                "successful_user_requests":good,"excluded_requests":sum(int(r["excluded_requests"]) for r in selected),
                "sli_percent":round(sli,4) if sli is not None else None,
                "error_rate_percent":round(error_rate,4) if error_rate is not None else None,
                "slo_target_percent":float(slo_target),"error_budget_burn_rate":round(burn,2) if burn is not None else None,
                "error_budget_consumed_percent":round(budget_consumed,2) if budget_consumed is not None else None}
    return {"service_id":service_id,"source":"synthetic_request_observations",
            "short_window":window(1),"long_window":window(6),
            "formula":"SLI = successful eligible user requests / total eligible user requests × 100",
            "exclusions":["health checks","internal service probes","excluded requests are removed from the denominator"],
            "note":"Synthetic challenge telemetry; burn rate is relative to the configured 99.9% SLO."}
