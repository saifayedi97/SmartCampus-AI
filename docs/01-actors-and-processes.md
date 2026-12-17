# SA-3 — Acteurs et Processus Métier

## 1. Acteurs du système

| Acteur | Description | Accès |
| :--- | :--- | :--- |
| **Visiteur (sans compte)** | Futur étudiant qui découvre les formations IIT/ISB via le chat (texte/audio, FR / Tunisien / Arabizi). | Session anonyme temporaire (cookie/token de session, TTL limité, rate-limit). |
| **Candidat identifié** | Visiteur ayant créé un compte ou s’étant connecté. Peut rattacher sa session invitée à son profil. | Authentifié (`CANDIDATE`) : profil académique, préinscription, équivalence, RDV, entretien/QCM. |
| **Responsable / Admin** | Responsable académique IIT/ISB, responsable entretien, direction ou administrateur plateforme. | Authentifié (`ADMIN` / `RESPONSIBLE` / `INTERVIEWER` / `DIRECTION`) : catalogue, tarifs, documents RAG, validation équivalences, créneaux RDV, dashboards. |

## 2. Processus métier principaux

1. **Orientation & Chat (Visiteur / Candidat)**
   - Démarrage d’une conversation sans compte → création session temporaire + mémoire bornée.
   - Collecte progressive du profil (niveau, spécialité, intérêts, contraintes, objectif).
   - Interrogation du corpus RAG officiel IIT/ISB (documents publiés uniquement) + outils catalogue/tarifs.
   - Recommandation argumentée (2–3 parcours) avec sources citées.
2. **Pré-analyse d’équivalence académique (`SA-69`)**
   - Candidat authentifié dépose relevés de notes & descriptifs de matières.
   - Extraction des matières → correction/validation par le candidat → comparaison avec les programmes du cycle ingénieur.
   - Génération du rapport (taux indicatif, matières manquantes) → statut `à examiner` → décision humaine (`validé` / `refusé`).
3. **Préinscription & Rendez-vous (`SA-73`)**
   - Sauvegarde brouillon → vérification des champs obligatoires → confirmation explicite → soumission.
   - Consultation des créneaux disponibles → réservation avec verrouillage anti-doublon → notification/rappel.
4. **Entretien intelligent & QCM ciblé (`SA-77`)**
   - Génération/sélection de questions adaptées au parcours et au profil → passage interactif → évaluation & rapport de synthèse pour le responsable d’entretien.
