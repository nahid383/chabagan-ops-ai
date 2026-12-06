# CHA-BAGAN OPS AI — Public free-tier deployment

This deployment uses:
- Vercel Hobby for the Vite/React frontend.
- Render Free Web Service for the FastAPI backend.

Both have free options. This is a hackathon/demo deployment, not production hosting.

## Important free-tier limitations

Render Free Web Services spin down after 15 minutes without inbound traffic and can take about a minute to wake. Their filesystem is ephemeral. This project uses SQLite, so the database and demo history can be lost after a restart, spin-down, or redeploy. The backend will initialize and seed a fresh demo database on startup. Do not use this free SQLite deployment for persistent production data.

## 1. Push the project to GitHub

1. Create a new GitHub repository, for example `cha-bagan-ops-ai`.
2. Extract this ZIP.
3. Open the extracted `cha-bagan-ops-ai` folder in VS Code.
4. In PowerShell, run:

```powershell
git init
git add .
git commit -m "Prepare CHA-BAGAN OPS AI for public deployment"
git branch -M main
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/cha-bagan-ops-ai.git
git push -u origin main
```

Replace `YOUR_GITHUB_USERNAME` with your GitHub username. Do not commit `.env`, API keys, tokens, databases, `.venv`, or `node_modules`.

## 2. Deploy the backend on Render

1. Sign in at https://render.com/.
2. Choose **New → Blueprint**.
3. Connect the GitHub repository you just created.
4. Render detects `render.yaml` at the repository root.
5. Review the `chabagan-ops-ai-api` service and select the Free plan.
6. Create/deploy the Blueprint.
7. Wait for deployment to finish.
8. Open the Render service URL, for example `https://chabagan-ops-ai-api.onrender.com`.
9. Test `https://YOUR-RENDER-SERVICE.onrender.com/api/health`. It should return JSON with `"status":"ok"`.

Render generates an `OPS_TOKEN` from the Blueprint. Find it under the service's **Environment** settings and keep it private. The frontend asks for this token only for protected developer category/injection operations; do not paste it into public source code or Vercel build variables.

Optional: set `GEMINI_API_KEY` in Render Environment if you have a key. Leave it blank to use deterministic analysis. Save changes and redeploy if Render requests it.

## 3. Deploy the frontend on Vercel

1. Sign in at https://vercel.com/.
2. Choose **Add New → Project** and import the same GitHub repository.
3. Set **Root Directory** to `frontend`.
4. Framework preset: **Vite**.
5. Build command: `npm run build`.
6. Output directory: `dist`.
7. Add this Environment Variable:

```text
VITE_API_BASE_URL=https://YOUR-RENDER-SERVICE.onrender.com
```

Use your actual Render service URL. Do not add a trailing slash.
8. Deploy.
9. Open the generated Vercel URL, for example `https://cha-bagan-ops-ai.vercel.app`.

## 4. Allow the Vercel domain in backend CORS

1. Copy the exact deployed Vercel origin, e.g. `https://cha-bagan-ops-ai.vercel.app`.
2. Open Render → `chabagan-ops-ai-api` → **Environment**.
3. Set:

```text
CORS_ORIGINS=https://YOUR-PROJECT.vercel.app
```

If you also use a Vercel preview domain, add it as a comma-separated origin. Do not include a path or trailing slash.
4. Save changes and redeploy the Render backend.

## 5. Verify the public deployment

1. Open the Vercel URL in an incognito/private browser window.
2. Wait for the Render backend to wake if it has been idle.
3. Confirm the dashboard loads services and telemetry.
4. Open Scenario Lab and inject the Ledger pool saturation scenario.
5. Confirm the displayed Ledger pool maximum becomes 20.
6. Open AI Investigations and inspect the evidence.
7. Generate a recovery plan and approve it.
8. Execute and verify the simulated recovery to 200.
9. Check Audit History.

If the browser shows a CORS error, recheck `CORS_ORIGINS` against the exact Vercel origin and redeploy the backend. If API calls return 502/503 immediately after idle, wait for Render's free service cold start and retry.

## 6. Local development remains available

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

For local development, `VITE_API_BASE_URL` can be omitted; the frontend defaults to `http://127.0.0.1:8000`.

## Deployment architecture

```text
Judges' browser
      |
      v
Vercel static React frontend
      |
      | HTTPS API requests
      v
Render FastAPI backend
      |
      v
SQLite database (/tmp on free tier)
```

## Scope and security notes

The current application is a synthetic service-mesh incident simulation. Its remediation changes simulated local application state; it does not modify a real Kubernetes cluster, Istio control plane, GitOps repository, or payment service.

The free Render SQLite deployment is suitable for a short-lived demo only. For durable multi-user operation, migrate the SQLite data layer to managed PostgreSQL and add appropriate authentication, authorization, backups, and production monitoring before public production use.
