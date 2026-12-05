"""Objective evaluation of SmartCampus AI.

    python -m eval.run_eval              # rule-based NLU + RAG + orientation (default stack)
    python -m eval.run_eval --llm        # also evaluate the LLM NLU (needs LLM_BASE_URL)
    python -m eval.run_eval --nlu-only --llm --tag finetuned   # NLU only (no database), saved as results-finetuned.json
    python -m eval.compare               # comparison table of every results-*.json -> eval/comparison.md

Metrics
  * Language identification: accuracy + confusion matrix (fr / tn_arabizi / tn_arabic / ar / en)
  * Intent detection: accuracy + macro-F1
  * Profile slot extraction: micro precision / recall / F1 over (slot, value) pairs
  * RAG retrieval: hit@1, hit@3, MRR on official-corpus questions
  * Orientation: top-1 / top-3 hit rate on reference profiles
  * Latency of the full agent turn (p50 / p95)
Results are written to eval/results.json and eval/report.md.
The test sets are hand-written and disjoint from the fine-tuning data (finetune/build_dataset.py).
nlu_testset.jsonl is a *development* set (rules were adjusted on its errors); nlu_holdout.jsonl is the
honest held-out set and must not be used to tune rules.
"""

import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from app.ai.nlu import analyze
from app.ai.orientation import recommend
from app.ai.rag import search
from app.core.database import SessionLocal

HERE = Path(__file__).parent


def load(name: str) -> list[dict]:
    return [json.loads(line) for line in (HERE / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def slot_pairs(slots: dict) -> set[tuple]:
    pairs = set()
    for key in ("level", "bac_section", "average", "pedagogy"):
        if slots.get(key) is not None:
            value = slots[key]
            pairs.add((key, float(value) if key == "average" else str(value).upper()))
    for key in ("interests", "dislikes", "considered"):
        for v in slots.get(key) or []:
            pairs.add((key, v))
    if slots.get("career_goal"):
        pairs.add(("career_goal", "present"))
    return pairs


def macro_f1(gold: list[str], pred: list[str]) -> float:
    labels = sorted(set(gold) | set(pred))
    f1s = []
    for label in labels:
        tp = sum(1 for g, p in zip(gold, pred) if g == label and p == label)
        fp = sum(1 for g, p in zip(gold, pred) if g != label and p == label)
        fn = sum(1 for g, p in zip(gold, pred) if g == label and p != label)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return sum(f1s) / len(f1s)


def eval_nlu(predict, dataset: str = "nlu_testset.jsonl") -> dict:
    data = load(dataset)
    gold_lang, pred_lang, gold_int, pred_int = [], [], [], []
    tp = fp = fn = 0
    errors = []
    per_lang_intent: dict[str, list[int]] = defaultdict(list)
    for ex in data:
        p = predict(ex["text"])
        gold_lang.append(ex["language"])
        pred_lang.append(p["language"])
        gold_int.append(ex["intent"])
        pred_int.append(p["intent"])
        per_lang_intent[ex["language"]].append(int(p["intent"] == ex["intent"]))
        g, s = slot_pairs(ex["slots"]), slot_pairs(p["slots"])
        tp += len(g & s)
        fp += len(s - g)
        fn += len(g - s)
        if p["language"] != ex["language"] or p["intent"] != ex["intent"] or g - s:
            errors.append({"text": ex["text"], "gold": [ex["language"], ex["intent"], sorted(g)], "pred": [p["language"], p["intent"], sorted(s)]})
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    confusion = Counter(f"{g}->{p}" for g, p in zip(gold_lang, pred_lang) if g != p)
    return {
        "n": len(data),
        "language_accuracy": round(sum(g == p for g, p in zip(gold_lang, pred_lang)) / len(data), 3),
        "language_confusions": dict(confusion),
        "intent_accuracy": round(sum(g == p for g, p in zip(gold_int, pred_int)) / len(data), 3),
        "intent_macro_f1": round(macro_f1(gold_int, pred_int), 3),
        "intent_accuracy_by_language": {k: round(sum(v) / len(v), 3) for k, v in per_lang_intent.items()},
        "slot_precision": round(precision, 3),
        "slot_recall": round(recall, 3),
        "slot_f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
        "errors": errors,
    }


def rules_predict(text: str) -> dict:
    r = analyze(text)
    return {"language": r.language, "intent": r.intent, "slots": r.slots}


def llm_predict(text: str) -> dict:
    from app.ai.llm import llm_nlu

    out = llm_nlu(text) or {}
    return {"language": out.get("language", "?"), "intent": out.get("intent", "?"), "slots": out.get("slots") or {}}


def hybrid_predict(text: str) -> dict:
    """What the agent actually uses: rules + LLM merged by app.ai.nlu.merge_nlu."""
    from app.ai.llm import llm_nlu
    from app.ai.nlu import merge_nlu

    language, intent, slots = merge_nlu(analyze(text), llm_nlu(text))
    return {"language": language, "intent": intent, "slots": slots}


def eval_rag(db) -> dict:
    data = load("rag_testset.jsonl")
    hit1 = hit3 = 0
    rr = []
    misses = []
    for ex in data:
        results = search(db, ex["q"], k=5)
        rank = next((i for i, r in enumerate(results, start=1) if any(e.lower() in r.title.lower() for e in ex["expect"])), None)
        hit1 += int(rank == 1)
        hit3 += int(rank is not None and rank <= 3)
        rr.append(1 / rank if rank else 0.0)
        if not rank or rank > 3:
            misses.append({"q": ex["q"], "got": [r.title for r in results[:3]]})
    n = len(data)
    return {"n": n, "hit@1": round(hit1 / n, 3), "hit@3": round(hit3 / n, 3), "mrr": round(sum(rr) / n, 3), "misses": misses}


def eval_orientation(db) -> dict:
    data = load("orientation_testset.jsonl")
    top1 = top3 = 0
    misses = []
    for ex in data:
        codes = [m.code for m in recommend(db, ex["profile"], limit=3)]
        top1 += int(bool(codes) and codes[0] in ex["acceptable"])
        top3 += int(any(c in ex["acceptable"] for c in codes))
        if not codes or codes[0] not in ex["acceptable"]:
            misses.append({"profile": ex["profile"], "got": codes})
    n = len(data)
    return {"n": n, "top1": round(top1 / n, 3), "top3": round(top3 / n, 3), "misses": misses}


def eval_latency(db) -> dict:
    from app.agent.graph import run_agent
    from app.models.users import Conversation

    texts = [ex["text"] for ex in load("nlu_testset.jsonl")]
    timings = []
    conv = Conversation(state_json={})
    db.add(conv)
    db.flush()
    for text in texts:
        conv.state_json = {}
        start = time.perf_counter()
        run_agent(db, conversation=conv, message=text, user_id=None)
        timings.append((time.perf_counter() - start) * 1000)
    db.rollback()
    timings.sort()
    return {"turns": len(timings), "p50_ms": round(statistics.median(timings), 1), "p95_ms": round(timings[int(len(timings) * 0.95) - 1], 1)}


def arg_value(name: str) -> str | None:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv and sys.argv.index(name) + 1 < len(sys.argv) else None


def main() -> None:
    from app.core.config import settings

    tag = arg_value("--tag")
    nlu_only = "--nlu-only" in sys.argv
    results = {
        "meta": {"tag": tag or "default", "llm_model": settings.llm_model if "--llm" in sys.argv else None},
        "nlu_rules_dev": eval_nlu(rules_predict, "nlu_testset.jsonl"),
        "nlu_rules_holdout": eval_nlu(rules_predict, "nlu_holdout.jsonl"),
    }
    if "--llm" in sys.argv:
        from app.ai.llm import health

        status = health()
        if not status["model_available"]:
            sys.exit(f"LLM indisponible ({status['detail']}). Vérifiez LLM_BASE_URL / LLM_MODEL.")
        start = time.perf_counter()
        results["nlu_llm_dev"] = eval_nlu(llm_predict, "nlu_testset.jsonl")
        results["nlu_llm_holdout"] = eval_nlu(llm_predict, "nlu_holdout.jsonl")
        n = results["nlu_llm_dev"]["n"] + results["nlu_llm_holdout"]["n"]
        results["meta"]["llm_ms_per_message"] = round((time.perf_counter() - start) * 1000 / n, 1)
        results["nlu_hybrid_dev"] = eval_nlu(hybrid_predict, "nlu_testset.jsonl")
        results["nlu_hybrid_holdout"] = eval_nlu(hybrid_predict, "nlu_holdout.jsonl")
    if tag:
        (HERE / f"results-{tag}.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"-> eval/results-{tag}.json")
    if nlu_only:
        for key in [k for k in results if k.startswith("nlu")]:
            r = results[key]
            print(f"{key:20s} langue {r['language_accuracy']:.1%}  intention {r['intent_accuracy']:.1%} (F1 {r['intent_macro_f1']:.3f})  slots F1 {r['slot_f1']:.2f}")
        return
    with SessionLocal() as db:
        results["rag"] = eval_rag(db)
        results["orientation"] = eval_orientation(db)
        results["latency"] = eval_latency(db)
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    lines = ["# Rapport d'évaluation SmartCampus AI", ""]
    for key in [k for k in results if k.startswith("nlu")]:
        r = results[key]
        lines += [
            f"## Compréhension ({key}) — {r['n']} énoncés FR / Derja / Arabizi / AR / EN", "",
            ("*Jeu de développement : les règles ont été ajustées à partir de ses erreurs (score optimiste).*" if key.endswith("dev")
             else "*Jeu tenu à l'écart : écrit avant de mesurer, jamais utilisé pour ajuster les règles.*"), "",
            "| Métrique | Valeur |", "|---|---|",
            f"| Identification de la langue (accuracy) | {r['language_accuracy']:.1%} |",
            f"| Détection d'intention (accuracy) | {r['intent_accuracy']:.1%} |",
            f"| Détection d'intention (macro-F1) | {r['intent_macro_f1']:.3f} |",
            f"| Extraction de profil (précision / rappel / F1) | {r['slot_precision']:.2f} / {r['slot_recall']:.2f} / {r['slot_f1']:.2f} |",
            "", "Intent accuracy par langue : " + ", ".join(f"{k} {v:.0%}" for k, v in r["intent_accuracy_by_language"].items()), "",
        ]
    rag, ori, lat = results["rag"], results["orientation"], results["latency"]
    lines += [
        f"## RAG — {rag['n']} questions", "", "| hit@1 | hit@3 | MRR |", "|---|---|---|", f"| {rag['hit@1']:.0%} | {rag['hit@3']:.0%} | {rag['mrr']:.3f} |", "",
        f"## Orientation — {ori['n']} profils de référence", "", "| top-1 | top-3 |", "|---|---|", f"| {ori['top1']:.0%} | {ori['top3']:.0%} |", "",
        f"## Latence d'un tour d'agent ({lat['turns']} tours, sans LLM)", "", f"p50 = {lat['p50_ms']} ms, p95 = {lat['p95_ms']} ms", "",
        "Le détail des erreurs est dans `eval/results.json`.",
    ]
    (HERE / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
