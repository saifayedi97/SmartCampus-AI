# SA-5 — Conception des API et Règles d’Accès (RBAC)

## 1. Matrice d’accès par rôle

| Ressource / Endpoint | Visiteur (Anonyme) | Candidat (`CANDIDATE`) | Responsable (`RESPONSIBLE`/`ADMIN`) |
| :--- | :---: | :---: | :---: |
| `GET /api/v1/health` | Public | Public | Public |
| `GET /api/v1/catalog/programs` (publiés & valides) | Lecture | Lecture | Lecture / Écriture |
| `GET /api/v1/catalog/tuitions` (publiés & valides) | Lecture | Lecture | Lecture / Écriture |
| `POST /api/v1/sessions/visitor` & `/chat` | Oui (session token) | Oui | Oui |
| `POST /api/v1/auth/register`, `/login` | Public | — | — |
| `POST /api/v1/sessions/visitor/link` | — | Oui (consentement) | — |
| `POST/GET /api/v1/pre-registrations` | — | Propre dossier | Tous les dossiers |
| `POST/GET /api/v1/equivalences` | — | Propre dossier | Tous + décision |
| `GET/POST /api/v1/appointments` | — | Créneaux / Réserver | Gérer créneaux |
| `POST/PUT/DELETE /api/v1/documents` | — | — | Oui |

## 2. Contrats de réponse et erreurs standardisés

Toutes les erreurs retournent un JSON uniforme :
```json
{
  "detail": "Message explicite",
  "code": "RESOURCE_NOT_FOUND"
}
```
Codes HTTP utilisés : `200`, `201`, `204`, `400` (validation), `401` (non authentifié), `403` (rôle insuffisant), `404` (introuvable), `409` (conflit / créneau déjà réservé), `422` (schéma invalide).
