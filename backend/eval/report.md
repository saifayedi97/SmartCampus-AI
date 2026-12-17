# Rapport d'évaluation SmartCampus AI

## Compréhension (nlu_rules_dev) — 55 énoncés FR / Derja / Arabizi / AR / EN

*Jeu de développement : les règles ont été ajustées à partir de ses erreurs (score optimiste).*

| Métrique | Valeur |
|---|---|
| Identification de la langue (accuracy) | 98.2% |
| Détection d'intention (accuracy) | 100.0% |
| Détection d'intention (macro-F1) | 1.000 |
| Extraction de profil (précision / rappel / F1) | 0.82 / 0.98 / 0.89 |

Intent accuracy par langue : fr 100%, tn_arabizi 100%, tn_arabic 100%, ar 100%, en 100%

## Compréhension (nlu_rules_holdout) — 30 énoncés FR / Derja / Arabizi / AR / EN

*Jeu tenu à l'écart : écrit avant de mesurer, jamais utilisé pour ajuster les règles.*

| Métrique | Valeur |
|---|---|
| Identification de la langue (accuracy) | 96.7% |
| Détection d'intention (accuracy) | 90.0% |
| Détection d'intention (macro-F1) | 0.822 |
| Extraction de profil (précision / rappel / F1) | 0.88 / 1.00 / 0.93 |

Intent accuracy par langue : fr 90%, tn_arabizi 91%, tn_arabic 80%, ar 100%, en 100%

## RAG — 20 questions

| hit@1 | hit@3 | MRR |
|---|---|---|
| 95% | 95% | 0.950 |

## Orientation — 12 profils de référence

| top-1 | top-3 |
|---|---|
| 100% | 100% |

## Latence d'un tour d'agent (55 tours, sans LLM)

p50 = 2.3 ms, p95 = 18.5 ms

Le détail des erreurs est dans `eval/results.json`.
