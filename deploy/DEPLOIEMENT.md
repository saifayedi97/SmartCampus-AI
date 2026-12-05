# Déploiement de SmartCampus AI sur le serveur (GPU GTX 1650 Ti)

```
Google Colab (GPU T4)                          Serveur (Docker)
  notebook de fine-tuning  ── .gguf (~1 Go) ──►  models/smartcampus-tn.Q4_K_M.gguf
                                                   │
                                                   ▼
                       frontend (Nginx :80) ─► backend (FastAPI + agent + Whisper CPU) ─► PostgreSQL + pgvector
                                                   │
                                                   └─► ollama (LLM fine-tuné, GPU 1650 Ti)
```

Le modèle tourne **entièrement sur votre serveur** : aucune donnée de candidat n'est envoyée à un service externe.

## 0. Pré-requis du serveur

| Élément | Minimum |
|---|---|
| OS | Ubuntu 22.04 / 24.04 (ou Debian 12) |
| GPU | NVIDIA avec ≥ 4 Go (GTX 1650 Ti : OK pour Qwen2.5-1.5B ou 3B en Q4) |
| RAM | 8 Go (16 Go conseillés) |
| Disque | 15 Go libres |
| Réseau | ports 80 (et 443 si domaine) ouverts |

## 1. Installer le driver NVIDIA, Docker et nvidia-container-toolkit (une seule fois)

```bash
sudo ubuntu-drivers install && sudo reboot
```

```bash
nvidia-smi
```
(doit afficher la GTX 1650 Ti)

```bash
curl -fsSL https://get.docker.com | sh
```

```bash
sudo usermod -aG docker $USER && newgrp docker
```

```bash
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
  | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
  | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
```

```bash
sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker
```

Vérification (doit afficher la carte depuis un conteneur) :
```bash
docker run --rm --gpus all ubuntu nvidia-smi
```

## 2. Entraîner le modèle (Colab)

Ouvrez `backend/finetune/SmartCampus_finetune.ipynb` dans Google Colab (Fichier → Importer un notebook → GitHub,
ou en l'envoyant depuis votre PC), choisissez le GPU T4 et exécutez les cellules dans l'ordre.
Résultat dans Google Drive : `MyDrive/SmartCampus-AI/smartcampus-tn.Q4_K_M.gguf` + `comparison.md` (évaluation).

## 3. Installer l'application sur le serveur

Le dépôt est privé : `git` demandera votre nom d'utilisateur GitHub et, comme mot de passe, un *Personal Access Token*
(GitHub → Settings → Developer settings → Fine-grained tokens, accès en lecture au dépôt).

```bash
git clone -b claude/vibrant-darwin-eyxz5o https://github.com/saifayedi97/SmartCampus-AI.git
```

```bash
cd SmartCampus-AI
```

Copiez le modèle dans `models/` (depuis votre PC) :
```bash
scp smartcampus-tn.Q4_K_M.gguf user@IP_DU_SERVEUR:~/SmartCampus-AI/models/
```

Lancez :
```bash
./deploy/deploy.sh
```

Le script crée `.env.prod` (mots de passe générés automatiquement), vérifie le GPU, construit les images et démarre tout.
Premier lancement : 5–10 minutes (téléchargement des images et du modèle Whisper).

Ouvrez `http://IP_DU_SERVEUR/` — espace staff : `/#/staff` (comptes de démonstration dans le README principal ;
**changez leurs mots de passe** avant une utilisation réelle).

## 4. HTTPS avec un nom de domaine (nécessaire pour le micro)

Les navigateurs n'autorisent le micro que sur `https://` (ou `localhost`). Avec un domaine qui pointe vers l'IP du serveur :

```bash
sed -i 's/^DOMAIN=.*/DOMAIN=smartcampus.mondomaine.tn/' .env.prod
```

```bash
./deploy/deploy.sh
```

Caddy obtient et renouvelle automatiquement le certificat Let's Encrypt.

## 5. Vérifier que le modèle est utilisé

- **Espace staff → Administration → Paramètres IA** : `status.model_available` doit être `true`.
- Ou en ligne de commande :

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec ollama ollama ps
```
(la colonne PROCESSOR doit indiquer `100% GPU`)

```bash
./deploy/deploy.sh logs
```

## 6. Évaluation sur le serveur (même modèle, même quantification que la production)

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python -m eval.run_eval --nlu-only --llm --tag finetuned
```

Pour comparer au modèle de base non adapté, mettez `PULL_BASE_MODEL=qwen2.5:1.5b-instruct` dans `.env.prod`, relancez
`./deploy/deploy.sh`, puis :

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -e LLM_MODEL=qwen2.5:1.5b-instruct backend python -m eval.run_eval --nlu-only --llm --tag base
```

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python -m eval.compare
```

## 7. Opérations courantes

| Action | Commande |
|---|---|
| Logs | `./deploy/deploy.sh logs` |
| État des services | `./deploy/deploy.sh status` |
| Arrêter | `./deploy/deploy.sh stop` |
| Mettre à jour le code | `git pull && ./deploy/deploy.sh` |
| Changer de modèle | remplacer le `.gguf` dans `models/` puis `./deploy/deploy.sh` (import automatique) |
| Sauvegarder la base | `docker compose --env-file .env.prod -f docker-compose.prod.yml exec db pg_dump -U smartcampus smartcampus > sauvegarde.sql` |
| Sans GPU (test) | `./deploy/deploy.sh --cpu` |

## 8. Budget mémoire GPU (4 Go)

| Composant | VRAM |
|---|---|
| Qwen2.5-1.5B fine-tuné Q4_K_M + contexte 4096 | ~1,5 Go |
| Qwen2.5-3B fine-tuné Q4_K_M + contexte 4096 | ~2,5 Go |
| Whisper `small` | 0 (tourne sur le CPU, pour laisser la VRAM au LLM) |

Si la réponse est lente : `LLM_REWRITE=false` dans `.env.prod` (le LLM ne sert plus qu'à la compréhension, les réponses
viennent des modèles de phrases), ou `NUM_CTX=2048`.

## 9. Dépannage

| Symptôme | Cause / solution |
|---|---|
| `could not select device driver "nvidia"` | nvidia-container-toolkit non installé ou Docker non redémarré (§1) |
| Paramètres IA : `model_available: false` | pas de `.gguf` dans `models/`, ou nom différent de `LLM_MODEL` : voir `docker compose ... logs ollama` |
| `ollama ps` indique `CPU` | VRAM insuffisante (autre programme sur le GPU ?) : `nvidia-smi` |
| Le micro ne s'active pas | site ouvert en `http://IP` : configurer un domaine + HTTPS (§4) |
| Le LLM ne répond pas / est coupé | l'agent repasse automatiquement en mode règles ; voir `./deploy/deploy.sh logs` |
