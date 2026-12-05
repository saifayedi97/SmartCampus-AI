# SmartCampus AI — Plateforme agentique d’orientation universitaire (IIT & ISB)

Assistant conversationnel multilingue (français, dialecte tunisien en arabe ou en Arabizi, arabe, anglais ; texte ou audio) qui
oriente le candidat, répond à partir du corpus officiel (RAG avec citation des sources), gère la préinscription, génère un QCM ciblé,
planifie l’entretien, envoie les emails, relance les candidats inactifs et transmet à un humain ce qu’il ne doit pas décider seul.

## Architecture

| Couche | Technologies | Dossier |
|---|---|---|
| Frontend | React 19 + Vite + TypeScript : site vitrine + widget agent, espace candidat `#/espace`, espace staff `#/staff` | `frontend/` |
| API | FastAPI, JWT + RBAC (CANDIDATE, RESPONSIBLE par établissement, INTERVIEWER, DIRECTION, ADMIN) | `backend/app/routers` |
| Agent | LangGraph : `perceive → plan → action → compose`, mémoire de conversation en base, trace de chaque tour | `backend/app/agent` |
| IA | NLU multilingue (langue, intention, profil), orientation explicable, RAG pgvector, QCM adaptatif, LLM optionnel, Whisper | `backend/app/ai` |
| Workflow | préinscription, QCM, créneaux, entretiens, emails + ICS, relances, tâches humaines | `backend/app/services` |
| Données | PostgreSQL 16 + pgvector | `docker-compose.yml` |
| Évaluation | jeux de test NLU (dev + holdout), RAG, orientation → `eval/report.md` | `backend/eval` |
| Adaptation | dataset Arabizi/Derja + fine-tuning QLoRA d’un LLM open-source | `backend/finetune` |

Détails : `docs/01-actors-and-processes.md`, `docs/02-architecture.md`, `docs/03-api-and-rbac.md`, `docs/04-database-schema.md`.

## Déploiement sur serveur (Docker + GPU)

```bash
./deploy/deploy.sh
```

Toute la plateforme en conteneurs (`docker-compose.prod.yml`) : PostgreSQL/pgvector, backend, frontend Nginx, et **Ollama sur
le GPU** qui sert le modèle fine-tuné déposé dans `models/`. Guide complet (driver NVIDIA, HTTPS, évaluation, dépannage) :
[`deploy/DEPLOIEMENT.md`](deploy/DEPLOIEMENT.md). Entraînement du modèle sur Colab :
[`backend/finetune/SmartCampus_finetune.ipynb`](backend/finetune/SmartCampus_finetune.ipynb).

## Démarrage rapide en développement (Windows)

```powershell
.\run-project.ps1
```

Ou double-cliquez sur `run-project.bat` : démarre PostgreSQL/pgvector (Docker), installe les dépendances, crée le schéma,
insère le catalogue et les comptes de démo, indexe le corpus RAG, puis lance FastAPI (`:8000`) et React (`:5173`).

## Démarrage manuel

```bash
cp .env.example .env
docker compose up -d db
```

```bash
cd backend
python -m venv .venv          # Windows : .venv\Scripts\activate  — Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
python -m app.seed            # schéma + catalogue + comptes + créneaux + indexation RAG (--reset pour tout reconstruire)
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

| Page | URL |
|---|---|
| Site + agent (visiteur) | http://localhost:5173/ |
| Espace candidat | http://localhost:5173/#/espace |
| Espace staff | http://localhost:5173/#/staff |
| API (Swagger) | http://localhost:8000/docs |

> Si vous aviez déjà une base créée par l’ancienne version, lancez `python -m app.seed --reset` (le seed le détecte et le fait automatiquement).

## Comptes de démonstration

| Rôle | Email | Mot de passe |
|---|---|---|
| Admin | admin@smartcampus.tn | Admin123! |
| Responsable IIT | responsable.iit@smartcampus.tn | Admin123! |
| Responsable ISB | responsable.isb@smartcampus.tn | Admin123! |
| Responsable entretien | entretien@smartcampus.tn | Admin123! |
| Direction | direction@smartcampus.tn | Admin123! |
| Candidat | candidat.demo@smartcampus.tn | Demo123! |

## Scénario de démonstration

1. Ouvrez le widget sur la page d’accueil et écrivez par exemple : `aslema, 3andi bac math w n7eb l'informatique, mtardad bin prepa w licence`.
2. L’agent complète le profil progressivement puis propose 2 à 3 parcours avec un score et des justifications (jamais imposés).
3. Posez une question factuelle (`9adeh el frais mta3 el licence big data ?`) : réponse issue du corpus, avec sources.
4. `nheb nsajel` : préinscription dans la conversation (nom, email, téléphone, consentement) → email de confirmation + QCM ciblé.
5. Dans l’espace candidat : passer le QCM, réserver un créneau d’entretien (invitation + fichier ICS).
6. Dans l’espace staff : synthèse du parcours, recommandations à valider, résultats du QCM et points à approfondir, compte rendu d’entretien,
   décision humaine, tableau de bord (entonnoir, KPI), interventions humaines (questions sans réponse, demandes de conseiller, candidats inactifs).
7. Administration : utilisateurs et rôles, documents RAG (upload/réindexation/recherche), traces de l’agent, boîte d’envoi, relances, paramètres IA.

## Briques IA optionnelles

Tout fonctionne sans GPU ni service externe (règles + embeddings par hachage). Pour activer les briques complètes :

| Brique | Activation |
|---|---|
| LLM open-source (reformulation, NLU complémentaire, réponses RAG) | `ollama pull qwen2.5:7b-instruct` puis `LLM_BASE_URL=http://localhost:11434/v1` dans `backend/.env` |
| Modèle adapté à l’Arabizi / Derja | notebook Colab `backend/finetune/SmartCampus_finetune.ipynb` (QLoRA), puis `.gguf` dans `models/` (voir `deploy/DEPLOIEMENT.md`) |
| Embeddings neuronaux | `pip install -r requirements-ml.txt` puis `EMBEDDING_BACKEND=sentence-transformers` et `python -m app.seed` |
| Audio (Whisper) | `pip install -r requirements-ml.txt` (faster-whisper, `STT_BACKEND=faster-whisper`) |
| Emails réels | renseigner `SMTP_*` ; sinon les emails restent consultables dans Administration → Boîte d’envoi |

## Tests et évaluation

```bash
cd backend
pytest -q
python -m eval.run_eval          # ajoutez --llm pour évaluer la NLU avec le LLM configuré
python -m eval.compare           # tableau règles / Qwen de base / Qwen fine-tuné (après des runs --tag)
```

Le rapport est écrit dans `backend/eval/report.md`. Le jeu `nlu_holdout` n’a jamais servi à ajuster les règles : ce sont
ses chiffres qu’il faut présenter comme mesure honnête (le jeu `dev` est optimiste).
