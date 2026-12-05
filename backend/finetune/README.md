# Adaptation du LLM au contexte tunisien / Arabizi (QLoRA)

Objectif du cahier des charges : *« Adapter au moins un modèle au contexte tunisien/Arabizi et évaluer objectivement
compréhension, intentions et qualité des réponses. »*

**Chemin recommandé : le notebook [`SmartCampus_finetune.ipynb`](SmartCampus_finetune.ipynb) sur Google Colab (GPU T4 gratuit).**
Il enchaîne toutes les étapes ci-dessous et produit `smartcampus-tn.Q4_K_M.gguf` à déposer dans `models/` sur le serveur
(voir `deploy/DEPLOIEMENT.md`).

## 1. Données (`build_dataset.py`)
Exemples générés à partir de fragments écrits à la main, **étiquetés par construction** (pas par le NLU à base de règles,
pour ne pas recopier ses erreurs), sans aucune donnée réelle de candidat :
- **Compréhension** : message FR / Derja (écriture arabe) / Arabizi, avec code-switching → JSON `{language, intent, slots}`.
- **Reformulation** : brouillon de réponse en français → même réponse en Derja ou en Arabizi, chiffres conservés.

Les deux tâches utilisent **exactement les prompts de production** (`app/ai/llm.py::nlu_messages` et `rewrite_messages`) :
le modèle est entraîné sur ce qu'il recevra réellement. Les textes sont dédoublonnés et le découpage train/validation est
fait avant le sur-échantillonnage (aucun exemple de validation n'est vu à l'entraînement). Les jeux d'évaluation
`eval/*.jsonl` sont écrits à la main et ne sont pas utilisés ici.

```bash
cd backend
python -m finetune.build_dataset --n 3000      # ~3 170 train / ~160 validation
```

## 2. Entraînement (`train_qlora.py`)
`Qwen/Qwen2.5-1.5B-Instruct` (open-source, multilingue, arabe inclus) quantifié en 4 bits NF4, LoRA r=16 sur toutes les
projections d'attention et du MLP. La perte n'est calculée que sur la réponse (pas sur le long prompt système).
Précision choisie automatiquement : bf16 si le GPU le permet, sinon fp16 (T4, GTX 16xx).

```bash
pip install -r requirements-finetune.txt
python -m finetune.train_qlora                      # Colab T4 / GPU ≥ 8 Go
python -m finetune.train_qlora --preset 4gb         # GTX 1650 Ti (batch 1 × 16, plus lent)
```

## 3. Fusion, conversion GGUF, Ollama
```bash
python -m finetune.merge_adapter
python llama.cpp/convert_hf_to_gguf.py finetune/out/smartcampus-tn-merged --outfile smartcampus-tn.f16.gguf --outtype f16
llama.cpp/build/bin/llama-quantize smartcampus-tn.f16.gguf smartcampus-tn.Q4_K_M.gguf Q4_K_M
```
Sur le serveur, il suffit de déposer le `.gguf` dans `models/` : le conteneur Ollama l'importe avec le gabarit ChatML de
`Modelfile` (identique à celui de l'entraînement). Usage manuel : `ollama create smartcampus-tn -f Modelfile`.

## 4. Utilisation par l'agent (hybride règles + LLM)
- **Compréhension** : les règles d'abord ; le LLM complète (`app/ai/nlu.py::merge_nlu`) : langue seulement si les règles
  hésitent, intention seulement si elle est générique, emplacements de profil manquants, valeurs validées contre le vocabulaire.
- **Reformulation** dans la langue du candidat, rejetée si un chiffre (frais, durée, date) est modifié, omis ou inventé
  (`preserves_facts`) ; les réponses libres doivent citer uniquement des chiffres présents dans les documents (`grounded`).
- Si le serveur LLM est absent, lent ou renvoie n'importe quoi : retour automatique au mode règles.

## 5. Évaluation comparative
```bash
python -m eval.run_eval --nlu-only --tag rules
LLM_MODEL=qwen2.5:1.5b-instruct python -m eval.run_eval --nlu-only --llm --tag base
LLM_MODEL=smartcampus-tn        python -m eval.run_eval --nlu-only --llm --tag finetuned
python -m eval.compare          # -> eval/comparison.md : règles / LLM seul / hybride, sur dev et holdout
```
Le jeu **holdout** est la mesure honnête (jamais utilisé pour ajuster les règles ni pour générer les données).
