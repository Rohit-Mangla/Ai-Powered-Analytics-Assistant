# AI-Powered Analytics Assistant

A learning-grade, integrated full-stack foundation for multi-user dataset analytics. It includes FastAPI, SQLAlchemy, JWT authentication, CSV/Excel upload, per-user dataset ownership, Pandas EDA, Plotly dashboards, preview/approve cleaning, AI Q&A, conversation history, PDF reports, optional document RAG, tests, Alembic migration and Docker.

## Nine parts included

1. **Backend and authentication** — FastAPI, registration, login, JWT, current-user dependency.
2. **Database and dataset APIs** — SQLAlchemy models, ownership checks, Alembic initial migration, uploads and listing.
3. **Frontend** — HTML, CSS and vanilla JavaScript pages.
4. **Data processing** — Pandas overview, statistics, missing values, outliers, correlation, columns and quality heuristic.
5. **Dashboard** — Plotly charts, KPI cards, dataset selection.
6. **AI assistant** — natural-language Q&A with verified dataset context; Groq integration is optional.
7. **Workflow and human approval** — conversation persistence and explicit cleaning preview/confirm; originals are preserved.
8. **RAG and reports** — optional PDF/TXT/DOCX retrieval QA, plus PDF analytics report.
9. **Testing, security and deployment** — tests, env configuration, Docker Compose, CI workflow.

## Run locally (Windows PowerShell)

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```

Open `http://127.0.0.1:8000/docs` to inspect and test the API.

Serve the frontend from another terminal:

```powershell
cd frontend
py -m http.server 5500
```

Open `http://127.0.0.1:5500`. Register an account, sign in, upload a CSV/XLSX file and analyze it.

## Enable the LLM assistant

Add your own `GROQ_API_KEY` and optional `GROQ_MODEL` to `backend/.env`, then restart the API. Without a key, the assistant returns dataset facts and a setup message instead of pretending an LLM ran.

## Enable document RAG

Install optional packages:

```powershell
cd backend
pip install -r requirements-ai.txt
```

The first embedding-model run may download model files. Configure `GROQ_API_KEY` for generated answers. The RAG route accepts PDF, TXT and DOCX files.

## Alembic migrations

For a new database, the app can create tables automatically for easy local onboarding. To manage schema changes with Alembic:

```powershell
cd backend
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

Do not use `create_all` as your production migration strategy; remove/disable it after adopting migrations.

## Docker

Copy `backend/.env.example` to `backend/.env`, set a strong `SECRET_KEY`, then from project root:

```bash
docker compose up --build
```

For production, set secrets outside source control and configure HTTPS, restrictive CORS, rate limiting, malware scanning, backups, monitoring, retention policy, and a private object store. Review download authorization, quotas and RAG tenant isolation before public deployment.

## API groups

- `/api/v1/auth/*`
- `/api/v1/datasets/*`
- `/api/v1/analytics/{dataset_id}/*`
- `/api/v1/cleaning/{dataset_id}/*`
- `/api/v1/chat/*`
- `/api/v1/rag/ask`
- `/api/v1/reports/*`

## Important limitations / production checklist

This is a complete starter implementation, not a security-audited production product. The RAG route is request-scoped and does not persist vectors; hybrid retrieval/reranking and LangGraph orchestration are not wired into this baseline. Add rate limits, file malware scanning, encrypted storage, per-user storage quotas, background jobs, robust audit logging, CSRF protections if using cookies, refresh-token rotation, strict download ownership, and integration tests before exposing it publicly. Never commit `.env` or real user data.
