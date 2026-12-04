# CHA-BAGAN OPS AI — Complete Milestone 4

This package preserves the Milestone 3 AI-assisted root cause analysis and adds a React-based human-approved remediation workflow.

## Features
- Eight fictional services and synthetic telemetry
- SQLite incident/evidence history
- Deterministic detection and AI-assisted analysis (Gemini optional, deterministic fallback always available)
- Configuration change and synthetic commit metadata analysis
- Remediation plan creation
- Human approve/reject controls in the React dashboard
- Strict allow-listed simulated execution
- Post-action telemetry verification
- Persistent action audit details
- Incident resolved only after successful verification

## Safety scope
This is a local fictional simulation. It does not connect to Kubernetes, cloud accounts, or production infrastructure. The only permitted simulated action increases the ledger connection pool maximum from 120 to 160.

## Windows setup
Backend terminal:
```powershell
cd chabagan_ops_ai\backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Frontend terminal:
```powershell
cd chabagan_ops_ai\frontend
npm install
npm run dev
```
Open http://localhost:5173.

## Demo workflow
1. Click Inject ledger incident.
2. Select the incident in the incident list.
3. Click Analyze with AI. The analysis result remains available in the incident panel.
4. Click Generate remediation plan.
5. Approve or reject the pending plan.
6. After approval, click Execute approved action.
7. Click Verify recovery.
8. Inspect the action audit details and incident status.

The dashboard displays the actual provider used. `deterministic_fallback` means no external LLM was used.

## API documentation
Open http://127.0.0.1:8000/docs.

## Git
Keep the existing `.git` directory when replacing project files. Never commit `.env`, API keys, `.venv`, or `node_modules`.
