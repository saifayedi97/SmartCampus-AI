# SA-4 — Architecture Technique du Système

## 1. Vue d'ensemble des composants

```text
+-------------------+       HTTPS / REST        +---------------------------+
|  Frontend React   | <-----------------------> |     Backend FastAPI       |
|  (Vite + TS)      |                           |  - Auth & RBAC (JWT)      |
+-------------------+                           |  - Catalog & Pricing API  |
                                                |  - Visitor Sessions       |
                                                |  - Docs & Sync Worker     |
                                                |  - LLM / RAG / Agent      |
                                                +-------------+-------------+
                                                              |
                          +-----------------------------------+-----------------------------------+
                          |                                   |                                   |
                          v                                   v                                   v
             +------------------------+          +------------------------+          +------------------------+
             |  PostgreSQL + pgvector |          |   Stockage Fichiers    |          |   LLM & Embeddings     |
             |  - Données métier      |          |   (Local / S3/MinIO)   |          |   (API / Open-Source)  |
             |  - Vecteurs & Chunks   |          |   - PDF / DOCX         |          |   - FR / TN / Arabizi  |
             +------------------------+          +------------------------+          +------------------------+
```

## 2. Justification des choix technologiques

- **FastAPI (Backend)** : typage fort (Pydantic v2), async natif pour les appels LLM/RAG, documentation OpenAPI automatique (`/docs`), écosystème Python idéal pour LangGraph/embeddings.
- **React + Vite + TypeScript (Frontend)** : SPA rapide, modulaire, séparation claire entre l’espace Visiteur/Candidat et le Dashboard Responsable.
- **PostgreSQL 16 + `pgvector` (Base relationnelle & vectorielle)** :
  - **Pourquoi `pgvector` plutôt que Qdrant ?**
    1. **Base unique & cohérence ACID** : Les métadonnées des documents (`status = PUBLISHED`, `formation_id`, `version`) vivent dans la même base que les embeddings. Pas de désynchronisation réseau entre deux moteurs.
    2. **Simplification de `SA-47` (Synchronisation PG ↔ Vector)** : Les mises à jour et suppressions de chunks se font dans une transaction PostgreSQL atomique, avec zéro risque d’orphelins.
    3. **Déploiement léger** : Un seul conteneur Docker (`pgvector/pgvector:pg16`) suffit pour tout le projet.
    4. *(Évolutivité)* : L’accès vectoriel est encapsulé derrière une interface `VectorStore` dans FastAPI, permettant de migrer vers Qdrant si la volumétrie dépassait plusieurs millions de vecteurs.

## 3. Implémentation de l'agent (v0.2)

```text
message (texte | audio → Whisper)
   │
   ▼
perceive : langue (fr / tn_arabizi / tn_arabic / ar / en, code-switching), intention, slots de profil
   │        (règles multilingues + LLM optionnel), mise à jour du profil progressif
   ▼
plan : choisit l'action selon intention + état mémoire (flux en cours : préinscription, réservation)
   │
   ├─ ask_profile     question suivante pour compléter le profil
   ├─ recommend       2–3 parcours scorés et justifiés (jamais imposés) → Recommendation (PROPOSED)
   ├─ rag_answer      recherche hybride pgvector + lexicale, citation des sources ;
   │                  si couverture insuffisante → HumanTask QUESTION_UNANSWERED
   ├─ list_programs / compare
   ├─ prereg          nom → email → téléphone → consentement → PreRegistration + email + QCM ciblé
   ├─ qcm_info / appointment
   ├─ escalate        HumanTask ESCALATION (human-in-the-loop)
   └─ smalltalk
   ▼
compose : réponse dans la langue du candidat (+ reformulation LLM optionnelle), suggestions, cartes UI
   │
   ▼
AgentTrace (langue, intention, action, latence, sources) — visible en Administration
```

Les décisions officielles (validation des recommandations, admission, inscription) restent humaines dans l'espace staff.
Le service de relance (`services/followup.py`) envoie jusqu'à `FOLLOWUP_MAX_REMINDERS` relances après
`FOLLOWUP_INACTIVITY_DAYS` jours d'inactivité, puis crée une tâche INACTIVE_CANDIDATE pour un humain.
