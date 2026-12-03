# SmartCampus AI — Plateforme Agentique d’Orientation Universitaire (IIT & ISB)

## Architecture
- **Backend**: FastAPI + SQLAlchemy 2.0 + Alembic (`backend/`)
- **Database**: PostgreSQL 16 + `pgvector` (`docker-compose.yml`)
- **Frontend**: React + Vite + TypeScript (`frontend/`)
- **Docs**: Architecture, acteurs, API/RBAC et schéma BDD (`docs/`)

## Démarrage rapide (`run-project.ps1` / `run-project.bat`)
```powershell
.\run-project.ps1
```
*(Ou double-cliquez sur `run-project.bat` — démarre Docker `pgvector`, seed la BDD, puis lance FastAPI `:8000` et React `:5173`.)*

## Démarrage manuel (`SA-9`)

### 1. Base de données PostgreSQL + `pgvector`
```bash
cp .env.example .env
docker compose up -d db
```

### 2. Backend FastAPI
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```
Documentation Swagger : `http://localhost:8000/docs`

### 3. Frontend React
```bash
cd frontend
npm install
npm run dev
```
Interface web : `http://localhost:5173`
