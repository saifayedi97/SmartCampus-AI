# SA-12 / SA-13 / SA-14 — Modèle Relationnel PostgreSQL

## 1. Catalogue Académique (`SA-12`)
- **`institutions`**: `id`, `code` (`IIT`, `ISB`), `name`, `created_at`
- **`programs`** (formations) : `id`, `institution_id` (FK), `code`, `title`, `cycle` (`LICENCE`, `PREPA`, `INGENIEUR`, `MASTER`, `ISB`), `duration_years`, `description`, `admission_requirements`, `is_published`, `created_at`, `updated_at`
- **`specialties`** : `id`, `program_id` (FK), `code`, `name`, `description`
- **`courses`** (matières) : `id`, `program_id` (FK), `specialty_id` (FK nullable), `code`, `title`, `credits`, `hours_volume`, `semester`, `syllabus`
- **`tuition_fees`** (tarifs officiels) : `id`, `program_id` (FK), `academic_year`, `amount_tnd`, `payment_terms`, `valid_from`, `valid_to`, `is_published`

## 2. Utilisateurs, Sessions & Candidatures (`SA-13`)
- **`users`** : `id`, `email` (unique), `password_hash`, `full_name`, `role` (`CANDIDATE`, `RESPONSIBLE`, `INTERVIEWER`, `DIRECTION`, `ADMIN`), `is_active`, `created_at`
- **`visitor_sessions`** : `id`, `session_token` (unique), `expires_at`, `linked_user_id` (FK nullable), `created_at`
- **`conversations`** : `id`, `user_id` (FK nullable), `visitor_session_id` (FK nullable), `title`, `detected_language`, `created_at`
- **`messages`** : `id`, `conversation_id` (FK), `sender` (`USER`, `ASSISTANT`, `SYSTEM`), `content`, `sources_json`, `created_at`
- **`candidate_profiles`** : `id`, `user_id` (FK unique), `education_level`, `current_track`, `interests`, `career_goal`, `constraints`, `updated_at`
- **`pre_registrations`** : `id`, `user_id` (FK), `program_id` (FK), `specialty_id` (FK nullable), `status` (`DRAFT`, `SUBMITTED`, `REVIEWED`, `ACCEPTED`, `REJECTED`), `form_data`, `submitted_at`
- **`equivalence_requests`** : `id`, `user_id` (FK), `target_program_id` (FK), `status` (`PENDING_REVIEW`, `APPROVED`, `REJECTED`), `match_rate`, `report_json`, `decision_notes`, `created_at`
- **`appointment_slots`** & **`appointments`** : gestion des créneaux et réservations avec contrainte unique sur `slot_id` actif.
- **`interviews`** : `id`, `user_id` (FK), `program_id` (FK), `status`, `questions_json`, `answers_json`, `report_json`, `score`

## 3. Documents & Synchronisation Vectorielle (`SA-14`)
- **`documents`** : `id`, `program_id` (FK nullable), `title`, `category`, `file_path`, `mime_type`, `version`, `status` (`DRAFT`, `PUBLISHED`, `ARCHIVED`), `uploaded_by` (FK), `created_at`, `updated_at`
- **`document_chunks`** : `id`, `document_id` (FK), `chunk_index`, `content`, `metadata_json`, `embedding` (`vector(384)` / `vector(1536)`)
- **`document_sync_jobs`** : `id`, `document_id` (FK), `action` (`INDEX`, `REINDEX`, `DELETE`), `status` (`PENDING`, `PROCESSING`, `DONE`, `FAILED`), `error_message`, `attempts`, `created_at`, `updated_at`
