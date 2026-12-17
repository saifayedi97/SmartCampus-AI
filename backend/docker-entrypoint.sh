#!/bin/sh
# Attend PostgreSQL, crée/complète le schéma, le catalogue, les comptes et l'index RAG (idempotent), puis lance l'API.
set -e

echo "[backend] attente de PostgreSQL..."
i=0
until python -c "from sqlalchemy import create_engine, text; from app.core.config import settings; create_engine(settings.database_url).connect().execute(text('select 1'))" 2>/dev/null; do
  i=$((i + 1))
  if [ "$i" -ge 60 ]; then echo "[backend] PostgreSQL injoignable après 2 min"; exit 1; fi
  sleep 2
done

echo "[backend] seed + indexation RAG..."
python -m app.seed

# Pré-télécharge le modèle Whisper en arrière-plan pour que le premier message vocal ne soit pas lent.
if [ "${PRELOAD_WHISPER:-true}" = "true" ] && [ "${STT_BACKEND:-faster-whisper}" = "faster-whisper" ]; then
  (python -c "from app.ai.stt import _local_model; _local_model(); print('[backend] Whisper prêt')" || true) &
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${UVICORN_WORKERS:-1}" --proxy-headers --forwarded-allow-ips="*"
