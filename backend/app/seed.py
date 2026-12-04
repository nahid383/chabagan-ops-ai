from datetime import datetime, timezone
from .database import get_connection

SERVICES = [
    ("edge-gateway", "Edge Gateway", "TEAM-PLATFORM", ["payments-api", "kyc-service"]),
    ("payments-api", "Payments API", "TEAM-PAYMENTS", ["ledger-service", "kyc-service", "fx-service", "notification-service"]),
    ("ledger-service", "Ledger Service", "TEAM-LEDGER", ["settlement-service"]),
    ("settlement-service", "Settlement Service", "TEAM-SETTLEMENT", ["ledger-service"]),
    ("kyc-service", "Identity and KYC", "TEAM-RISK", []),
    ("notification-service", "Notifications", "TEAM-PLATFORM", []),
    ("fx-service", "FX Rates", "TEAM-PLATFORM", ["fx-cache"]),
    ("fx-cache", "FX Rates Cache", "TEAM-PLATFORM", []),
]

def seed_services():
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
        if count:
            return
        for service_id, name, owner, dependencies in SERVICES:
            conn.execute(
                "INSERT INTO services(service_id, display_name, owner_team, dependencies_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (service_id, name, owner, __import__('json').dumps(dependencies), now),
            )
