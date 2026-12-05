#!/bin/sh
# Démarre Ollama, importe le modèle fine-tuné depuis /models/*.gguf (une seule fois, ou quand le fichier change),
# et, si demandé, télécharge le modèle de base non adapté pour l'évaluation comparative.
set -e

ollama serve &
SERVER_PID=$!

until ollama list >/dev/null 2>&1; do sleep 1; done
echo "[ollama] serveur prêt"

NAME="${LLM_MODEL:-smartcampus-tn}"
GGUF="${GGUF_FILE:-}"
if [ -z "$GGUF" ]; then
  GGUF=$(ls /models/*.gguf 2>/dev/null | head -n 1 || true)
fi

if [ -n "$GGUF" ] && [ -f "$GGUF" ]; then
  SIGNATURE="$NAME|$GGUF|$(stat -c '%s-%Y' "$GGUF")"
  if [ "$(cat /root/.ollama/.smartcampus-import 2>/dev/null)" != "$SIGNATURE" ] || ! ollama show "$NAME" >/dev/null 2>&1; then
    echo "[ollama] import de $GGUF sous le nom '$NAME'..."
    # Gabarit ChatML identique à celui du fine-tuning (Qwen2.5) ; le prompt système vient toujours du backend.
    cat > /tmp/Modelfile <<MODELFILE
FROM $GGUF
TEMPLATE """{{- range .Messages }}<|im_start|>{{ .Role }}
{{ .Content }}<|im_end|>
{{ end }}<|im_start|>assistant
"""
PARAMETER stop "<|im_end|>"
PARAMETER stop "<|im_start|>"
PARAMETER temperature 0.3
PARAMETER num_ctx ${NUM_CTX:-4096}
MODELFILE
    ollama create "$NAME" -f /tmp/Modelfile
    echo "$SIGNATURE" > /root/.ollama/.smartcampus-import
    echo "[ollama] modèle '$NAME' prêt"
  else
    echo "[ollama] modèle '$NAME' déjà importé"
  fi
else
  echo "[ollama] aucun fichier .gguf dans /models : le backend fonctionnera en mode règles (sans LLM)."
fi

# Modèle de base non adapté (même quantification Q4_K_M) pour mesurer le gain du fine-tuning
if [ -n "${PULL_BASE_MODEL:-}" ]; then
  ollama show "$PULL_BASE_MODEL" >/dev/null 2>&1 || ollama pull "$PULL_BASE_MODEL" || echo "[ollama] échec du pull de $PULL_BASE_MODEL"
fi

wait $SERVER_PID
