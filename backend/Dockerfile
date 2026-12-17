# SmartCampus AI — API FastAPI + agent LangGraph (+ Whisper sur CPU)
# Build depuis la racine du dépôt :  docker build -f backend/Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/cache/huggingface

WORKDIR /app/backend

COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

# Whisper local (faster-whisper / CTranslate2, sans PyTorch). Désactivable : --build-arg INSTALL_WHISPER=false
ARG INSTALL_WHISPER=true
RUN if [ "$INSTALL_WHISPER" = "true" ]; then pip install "faster-whisper>=1.1.0"; fi

COPY backend/ ./
# Pages officielles IIT indexées par le RAG
COPY frontend/public/iit-twin /app/frontend/public/iit-twin
ENV IIT_TWIN_DIR=/app/frontend/public/iit-twin

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /cache/huggingface \
    && chown -R app:app /app /cache \
    && chmod +x docker-entrypoint.sh
USER app

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"
ENTRYPOINT ["./docker-entrypoint.sh"]
