"""Comparison table of several evaluation runs (rules vs base LLM vs fine-tuned LLM).

    python -m eval.run_eval --nlu-only --tag rules
    LLM_MODEL=qwen2.5:1.5b-instruct python -m eval.run_eval --nlu-only --llm --tag base
    LLM_MODEL=smartcampus-tn        python -m eval.run_eval --nlu-only --llm --tag finetuned
    python -m eval.compare          # -> eval/comparison.md

The holdout set is the honest measure: it was never used to tune the rules nor to build the training data.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent


def row(name: str, r: dict, ms: float | None) -> str:
    by_lang = r["intent_accuracy_by_language"]
    dialect = [by_lang[k] for k in ("tn_arabizi", "tn_arabic") if k in by_lang]
    dialect_acc = sum(dialect) / len(dialect) if dialect else 0.0
    return (f"| {name} | {r['language_accuracy']:.1%} | {r['intent_accuracy']:.1%} | {r['intent_macro_f1']:.3f} | "
            f"{dialect_acc:.0%} | {r['slot_f1']:.2f} | {'' if ms is None else f'{ms:.0f} ms'} |")


def main() -> None:
    runs = {p.stem.removeprefix("results-"): json.loads(p.read_text(encoding="utf-8")) for p in sorted(HERE.glob("results-*.json"))}
    if not runs:
        raise SystemExit("Aucun eval/results-*.json : lancez d'abord eval.run_eval avec --tag.")
    lines = ["# Comparaison des systèmes de compréhension (NLU)", ""]
    for split, title in (("holdout", "Jeu holdout (30 énoncés, mesure honnête)"), ("dev", "Jeu dev (55 énoncés, ayant servi à ajuster les règles)")):
        lines += [f"## {title}", "",
                  "| Système | Langue (acc.) | Intention (acc.) | Intention (macro-F1) | Intention Derja+Arabizi | Profil (F1) | Latence/message |",
                  "|---|---|---|---|---|---|---|"]
        rules_done = False
        for tag, res in runs.items():
            if not rules_done and f"nlu_rules_{split}" in res:
                lines.append(row("Règles (sans LLM)", res[f"nlu_rules_{split}"], None))
                rules_done = True
            if f"nlu_llm_{split}" in res:
                model = res.get("meta", {}).get("llm_model") or tag
                lines.append(row(f"LLM seul `{model}` ({tag})", res[f"nlu_llm_{split}"], res.get("meta", {}).get("llm_ms_per_message")))
            if f"nlu_hybrid_{split}" in res:
                lines.append(row(f"**Hybride règles + `{model}`** ({tag}, utilisé par l'agent)", res[f"nlu_hybrid_{split}"], None))
        lines.append("")
    lines += ["Détail des erreurs : `eval/results-<tag>.json` (clé `errors`)."]
    (HERE / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
