#!/usr/bin/env bash
# Déploiement SmartCampus AI sur le serveur.
#   ./deploy/deploy.sh            # build + lancement (GPU NVIDIA)
#   ./deploy/deploy.sh --cpu      # sans GPU
#   ./deploy/deploy.sh logs       # suivre les logs
#   ./deploy/deploy.sh stop       # arrêter
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE=.env.prod
if [ ! -f "$ENV_FILE" ]; then
  cp deploy/env.prod.example "$ENV_FILE"
  echo "→ $ENV_FILE créé à partir de deploy/env.prod.example"
fi
gen() { head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 40; }
grep -q '^POSTGRES_PASSWORD=.\+' "$ENV_FILE" || sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(gen)|" "$ENV_FILE"
grep -q '^SECRET_KEY=.\+' "$ENV_FILE" || sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$(gen)$(gen)|" "$ENV_FILE"
chmod 600 "$ENV_FILE"

env_get() { grep -E "^$1=" "$ENV_FILE" | tail -n 1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//'; }
DOMAIN=$(env_get DOMAIN)
HTTP_PORT=$(env_get HTTP_PORT)
FILES=(-f docker-compose.prod.yml)
PROFILES=()
CPU=false
CMD=up
for arg in "$@"; do
  case "$arg" in
    --cpu) CPU=true ;;
    logs|stop|status) CMD=$arg ;;
  esac
done
$CPU && FILES+=(-f deploy/docker-compose.cpu.yml)
if [ -n "${DOMAIN:-}" ]; then
  PROFILES=(--profile https)
  export HTTP_PORT=127.0.0.1:8080   # Caddy occupe 80/443 et relaie vers le frontend
  export PUBLIC_URL="https://$DOMAIN"
fi
DC=(docker compose --env-file "$ENV_FILE" "${FILES[@]}" "${PROFILES[@]}")

case "$CMD" in
  logs) exec "${DC[@]}" logs -f --tail=100 ;;
  stop) exec "${DC[@]}" down ;;
  status) exec "${DC[@]}" ps ;;
esac

if ! $CPU; then
  if ! command -v nvidia-smi >/dev/null; then
    echo "✗ nvidia-smi introuvable : installez le driver NVIDIA, ou lancez avec --cpu"; exit 1
  fi
  if ! docker info 2>/dev/null | grep -qi nvidia; then
    echo "✗ Docker ne voit pas le runtime NVIDIA : installez nvidia-container-toolkit (voir deploy/DEPLOIEMENT.md §1)"; exit 1
  fi
  nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
fi

if ! ls models/*.gguf >/dev/null 2>&1; then
  echo "⚠ Aucun modèle dans models/*.gguf : la plateforme démarre en mode règles (sans LLM)."
  echo "  Déposez smartcampus-tn.Q4_K_M.gguf dans models/ puis relancez ce script."
fi

"${DC[@]}" up -d --build
echo
echo "✓ SmartCampus AI démarre (premier lancement : quelques minutes)."
if [ -n "${DOMAIN:-}" ]; then
  echo "  URL : https://$DOMAIN"
elif [[ "${HTTP_PORT:-80}" == *:* ]]; then
  # Bound to a local address only (e.g. behind a Cloudflare Tunnel): reachable from the server itself
  echo "  URL locale : http://${HTTP_PORT}  (à exposer via votre tunnel / reverse proxy)"
else
  echo "  URL : http://$(hostname -I 2>/dev/null | awk '{print $1}'):${HTTP_PORT:-80}"
fi
echo "  Logs : ./deploy/deploy.sh logs"
