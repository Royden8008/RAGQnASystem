from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from job_config import load_config
from job_rag_pipeline import run_job_rag
from job_skill_normalizer import flatten_entities


DEFAULT_CASES = Path(__file__).resolve().parent / "job_eval_cases.csv"
DEFAULT_REPORT = Path(__file__).resolve().parent / "job_eval_report.json"


def _contains_expected_entity(actual_entities: dict[str, Any], expected: str) -> bool:
    actual = set(flatten_entities(actual_entities))
    expected_parts = [part.strip() for part in expected.split("+") if part.strip()]
    return all(part in actual for part in expected_parts)


def _keyword_hit_rate(text: str, keywords: str) -> float:
    parts = [part.strip() for part in keywords.split("|") if part.strip()]
    if not parts:
        return 1.0
    hits = sum(1 for part in parts if part.lower() in text.lower())
    return hits / len(parts)


def _recall_from_evidence(evidence: list[dict[str, Any]], keywords: str, source_prefix: str) -> float:
    text = "\n".join(item.get("text", "") for item in evidence if item.get("source_type", "").startswith(source_prefix))
    return _keyword_hit_rate(text, keywords)


def run_eval(cases_path: Path, no_llm: bool = False) -> dict[str, Any]:
    config = load_config()
    if no_llm:
        config.ollama.enabled = False

    rows: list[dict[str, str]] = []
    with cases_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows.extend(reader)

    details: list[dict[str, Any]] = []
    start = time.perf_counter()
    for row in rows:
        result = run_job_rag(row["question"], config=config)
        answer_and_evidence = result.get("answer", "") + "\n" + "\n".join(item.get("text", "") for item in result.get("evidence", []))
        details.append(
            {
                "question": row["question"],
                "expected_entity": row["expected_entity"],
                "actual_entities": result.get("entities", {}),
                "entity_ok": _contains_expected_entity(result.get("entities", {}), row["expected_entity"]),
                "expected_intent": row["expected_intent"],
                "actual_intent": result.get("intent", ""),
                "intent_ok": result.get("intent", "") == row["expected_intent"],
                "graph_recall_at_k": _recall_from_evidence(result.get("evidence", []), row["expected_answer_keywords"], "graph"),
                "vector_recall_at_k": _recall_from_evidence(result.get("evidence", []), row["expected_answer_keywords"], "vector"),
                "answer_keyword_hit_rate": _keyword_hit_rate(answer_and_evidence, row["expected_answer_keywords"]),
                "latency_ms": result.get("latency_ms", 0),
                "warnings": result.get("warnings", []),
            }
        )

    total = max(1, len(details))
    report = {
        "case_count": len(details),
        "entity_accuracy": sum(1 for item in details if item["entity_ok"]) / total,
        "intent_accuracy": sum(1 for item in details if item["intent_ok"]) / total,
        "graph_recall_at_k": sum(item["graph_recall_at_k"] for item in details) / total,
        "vector_recall_at_k": sum(item["vector_recall_at_k"] for item in details) / total,
        "answer_keyword_hit_rate": sum(item["answer_keyword_hit_rate"] for item in details) / total,
        "avg_latency_ms": sum(float(item["latency_ms"]) for item in details) / total,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
        "details": details,
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate job matching hybrid RAG pipeline.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--out", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--no-llm", action="store_true", help="Disable Ollama generation during evaluation.")
    args = parser.parse_args()

    report = run_eval(args.cases, no_llm=args.no_llm)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "details"}, ensure_ascii=False, indent=2))
    print(f"detail report: {args.out}")


if __name__ == "__main__":
    main()
