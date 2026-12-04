# CHA-BAGAN OPS AI

A beginner-friendly starter foundation for the AI Builders Hackathon 2026 challenge.

## Prerequisites
- Python 3.12 or newer
- Node.js LTS and npm
- Git
- Visual Studio Code

## Backend (PowerShell)
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```
If PowerShell blocks virtual-environment activation, run this once in that terminal:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```
Then activate the environment again.

Backend URLs:
- http://127.0.0.1:8000/
- http://127.0.0.1:8000/api/health
- http://127.0.0.1:8000/api/demo/incident
- http://127.0.0.1:8000/docs

## Frontend (open a second PowerShell terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open the local URL printed by Vite, normally http://localhost:5173.

## Notes
- The incident is fictional demo data, not a live production alert.
- No AI API key is required for this starter.
- Never put API keys in frontend code or commit `.env` files.
