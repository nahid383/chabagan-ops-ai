# CHA-BAGAN OPS AI — Milestone 3

Milestone 3 adds evidence-grounded incident analysis using telemetry, fictional configuration-change records, and fictional commit-history records. The deterministic analysis path works without an AI API key. Optional Gemini integration is available through backend environment variables.

## Backend setup (Windows PowerShell)

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

The `.env` file can be left unchanged. This uses the deterministic evidence-analysis fallback.

### Optional Gemini configuration

1. Create an API key in Google AI Studio.
2. Open `backend/.env`.
3. Set `GEMINI_API_KEY` to your key.
4. Set `GEMINI_MODEL` to a model name currently enabled for your API key.
5. Restart the backend.

Never put the key in frontend code or commit `.env`. The Gemini call is optional and may fail because of network, quota, model, or API errors. In that case the deterministic analysis fallback is used. Only fictional challenge data should be sent to an external AI provider.

## Frontend setup (second PowerShell terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL, normally http://localhost:5173.

## Milestone 3 workflow

1. Click **Inject ledger incident**.
2. Select the detected incident.
3. Click **Analyze with AI**.
4. Review the root-cause explanation, evidence references, configuration changes, commit history, alternative hypotheses, next checks, and limitations.

The challenge fixture includes a fictional ledger pool configuration change and a fictional related commit. Their temporal relationship is a clue, not proof of causation.

## New API endpoints

- `GET /api/ai/status`
- `POST /api/incidents/{incident_id}/analyze`
- `GET /api/incidents/{incident_id}/analysis`
- `GET /api/incidents/{incident_id}/change-context`

Interactive API docs: http://127.0.0.1:8000/docs

## Safety and scope

- AI analysis is advisory only.
- It does not execute remediation.
- Backend rules remain authoritative for detection and safety controls.
- Synthetic telemetry, config changes, and commits are demonstration fixtures, not real production evidence.


## Milestone 11

Milestone 11 adds an extensible incident category registry, developer-token protected category registration and incident signal injection, telemetry-driven classification into P1–P4, and a guarded P4 CPU/memory baseline restoration policy. See `README_MILESTONE11.md` for API examples and safety boundaries.
