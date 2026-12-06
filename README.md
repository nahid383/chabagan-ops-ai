# CHA-BAGAN OPS AI

A local, synthetic AI incident commander for a service mesh. Core workflow: OBSERVE → ATTRIBUTE → DECIDE → REMEDIATE → VERIFY.

## Windows setup

Backend terminal:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Frontend terminal:
```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL, normally http://localhost:5173. API docs: http://127.0.0.1:8000/docs.

If this is a fresh checkout, create the virtual environment and install dependencies first:
```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Critical challenge demo: Ledger pool regression

1. Open Scenario Lab and inject `ledger_pool_saturation`.
2. The simulator changes Ledger `max_connections` from 200 to 20 and sets active connections to 20/20.
3. Detection requires the Ledger pool to be saturated, the pool maximum to be 20 or lower, and Payments API errors to exceed 5%.
4. Open AI Investigations. Review evidence, the exact configuration diff (`CFG-LEDGER-017`), related commit, direct/indirect blast radius, and user-visible SLI/error-budget burn.
5. Generate the remediation plan. It must propose `ledger-service.max_connections: 20 → 200`.
6. Approve the plan as an operator. Execute once. Replayed execution is blocked.
7. Verify that the pool maximum is exactly 200, active connections are below capacity, Ledger latency is below 500 ms and Payments API errors are below 5%.
8. Only successful verification resolves the incident. Inspect Audit History.

## Challenge capabilities

- R1: user-visible request SLI, exclusions, error rate and 1-hour/6-hour error-budget burn against a 99.9% SLO.
- R2: service attribution, exact configuration field/value change and related commit evidence.
- R3: dependency-based direct and indirect blast radius.
- R4: allow-listed recovery proposal and risk classification.
- R5: operator approval, atomic execution claim, duplicate execution prevention and before/after audit.
- R6: post-action telemetry verification; failed verification does not resolve the incident.

## Safety and scope

All telemetry, logs, traces, configuration changes and remediation effects in this package are synthetic and local. No production cluster, GitOps controller or payment system is modified. AI analysis is advisory; backend policy controls approval and execution. Do not commit `.env` or expose API tokens.

## Notes

The SLI data is synthetic request-observation data. The forensic logs and spans are scenario fixtures. They demonstrate evidence correlation but are not production observability integrations.


## Public deployment

See [DEPLOY_PUBLIC.md](DEPLOY_PUBLIC.md) for the Vercel + Render free-tier deployment steps and important data persistence limitations.
