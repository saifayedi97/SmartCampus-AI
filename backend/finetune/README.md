# Adaptation du LLM au contexte tunisien / Arabizi (LoRA · QLoRA)

Objectif du cahier des charges : *« Adapter au moins un modèle au contexte tunisien/Arabizi et évaluer objectivement compréhension, intentions et qualité des réponses. »*

## 1. Données (`build_dataset.py`)
Génération compositionnelle d'exemples **étiquetés par construction** (pas par le NLU à base de règles, pour ne pas recopier ses erreurs) :
- **Tâche NLU** : message FR / Derja (écriture arabe) / Arabizi, avec code-switching → JSON `{language, intent, slots}` (même prompt système que `app/ai/llm.py::NLU_SYSTEM`, donc le modèle s'utilise tel quel dans l'agent).
- **Tâche style** : réponse factuelle en français → même réponse en Derja ou en Arabizi (paires issues de `app/ai/responses.py`).

```bash
cd backend
python -m finetune.build_dataset --n 3000      # -> finetune/data/train.jsonl + valid.jsonl
```
Les jeux d'évaluation (`eval/*.jsonl`) sont écrits à la main et ne sont pas utilisés ici.

## 2. Entraînement QLoRA (`train_qlora.py`)
Modèle de base par défaut : `Qwen/Qwen2.5-1.5B-Instruct` (open-source, multilingue, arabe inclus). Quantification 4-bit NF4, LoRA r=16 sur toutes les projections d'attention et du MLP.
```bash
pip install -r requirements-finetune.txt
python -m finetune.train_qlora --base Qwen/Qwen2.5-1.5B-Instruct --epochs 3
```
Un GPU 8–16 Go (ou Colab T4 gratuit) suffit. `--no-4bit` pour un LoRA classique en bf16.

## 3. Déploiement
```bash
python -m finetune.merge_adapter                      # fusion adaptateur + base
# Conversion GGUF (llama.cpp) puis Ollama :
python llama.cpp/convert_hf_to_gguf.py finetune/out/smartcampus-tn-merged --outfile finetune/smartcampus-tn.gguf
llama.cpp/build/bin/llama-quantize finetune/smartcampus-tn.gguf finetune/smartcampus-tn.Q4_K_M.gguf Q4_K_M
cd finetune && ollama create smartcampus-tn -f Modelfile
```
Puis dans `backend/.env` :
```
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=smartcampus-tn
```
(Alternative : `vllm serve finetune/out/smartcampus-tn-merged` et `LLM_BASE_URL=http://localhost:8000/v1`.)

## 4. Évaluation comparative
```bash
python -m eval.run_eval --llm     # compare NLU règles vs LLM fine-tuné sur les jeux dev et holdout
```
Comparer aussi le modèle de base non adapté (`LLM_MODEL=qwen2.5:1.5b-instruct`) pour mesurer le gain du fine-tuning.
