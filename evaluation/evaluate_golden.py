"""Evaluate the trained Part 1 router on the Part 2 CI golden set.

The deterministic router is evaluated here because CI has no Ollama service. The
agent uses this router as its required tool, so this checks the classification
boundary without making the workflow depend on a local LLM download.
"""

import argparse
import json
import sys
from pathlib import Path

from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

from app.departments import DEPARTMENTS
from app.model import RouterModel

DEFAULT_GOLDEN_SET = Path("evaluation/golden_set.jsonl")
DEFAULT_MODEL = Path("models/model.joblib")


def load_cases(path: str | Path) -> list[dict[str, str]]:
    """Read and validate the JSONL golden cases."""
    cases = []
    ids = set()
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as err:
                raise ValueError(f"Invalid JSON on line {line_number}: {err.msg}") from err
            required = {"id", "text", "expected_department"}
            if not required.issubset(case):
                raise ValueError(f"Line {line_number} must contain {sorted(required)}")
            if not isinstance(case["id"], str) or not case["id"].strip() or case["id"] in ids:
                raise ValueError(f"Line {line_number} has a blank or duplicate id")
            if not isinstance(case["text"], str) or not case["text"].strip():
                raise ValueError(f"Line {line_number} has empty text")
            if case["expected_department"] not in DEPARTMENTS:
                raise ValueError(f"Line {line_number} has unknown department {case['expected_department']!r}")
            ids.add(case["id"])
            cases.append(case)
    if not cases:
        raise ValueError("Golden set is empty")
    return cases


def evaluate_predictions(
    cases: list[dict[str, str]],
    predictions: list[dict],
    *,
    min_accuracy: float = 0.75,
    min_macro_f1: float = 0.70,
    min_department_recall: float = 0.50,
) -> dict:
    """Compute the CI gate from predictions returned by the real router."""
    if len(cases) != len(predictions):
        raise ValueError("Prediction count does not match golden-set size")

    labels = sorted(DEPARTMENTS)
    expected = [case["expected_department"] for case in cases]
    predicted = [item["department"] for item in predictions]
    precision, recall, f1, support = precision_recall_fscore_support(
        expected, predicted, labels=labels, zero_division=0
    )
    per_department = {
        label: {
            "precision": round(float(p), 4),
            "recall": round(float(r), 4),
            "f1": round(float(score), 4),
            "support": int(count),
        }
        for label, p, r, score, count in zip(labels, precision, recall, f1, support, strict=True)
    }
    failures = [
        {
            "id": case["id"],
            "expected": case["expected_department"],
            "predicted": prediction["department"],
            "confidence": prediction["confidence"],
        }
        for case, prediction in zip(cases, predictions, strict=True)
        if case["expected_department"] != prediction["department"]
    ]
    accuracy = float(accuracy_score(expected, predicted))
    macro_f1 = float(f1_score(expected, predicted, labels=labels, average="macro", zero_division=0))
    thresholds = {
        "accuracy": min_accuracy,
        "macro_f1": min_macro_f1,
        "department_recall": min_department_recall,
    }
    checks = {
        "accuracy": accuracy >= min_accuracy,
        "macro_f1": macro_f1 >= min_macro_f1,
        "department_recall": all(
            value["recall"] >= min_department_recall for value in per_department.values()
        ),
    }
    return {
        "sample_count": len(cases),
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_department": per_department,
        "thresholds": thresholds,
        "checks": checks,
        "passed": all(checks.values()),
        "failures": failures,
    }


def append_summary(summary_file: str | Path, result: dict) -> None:
    """Append a readable result table to GitHub's step summary or a local file."""
    lines = [
        "### Part 2 golden-set evaluation",
        "",
        f"Samples: **{result['sample_count']}** · accuracy: **{result['accuracy']:.3f}** · "
        f"macro F1: **{result['macro_f1']:.3f}** · result: **{'PASS' if result['passed'] else 'FAIL'}**",
        "",
        "| Department | Precision | Recall | F1 | Samples |",
        "|---|---:|---:|---:|---:|",
    ]
    for department, values in result["per_department"].items():
        lines.append(
            f"| {department} | {values['precision']:.3f} | {values['recall']:.3f} | "
            f"{values['f1']:.3f} | {values['support']} |"
        )
    if result["failures"]:
        lines.extend(["", "Misclassified case IDs: " + ", ".join(item["id"] for item in result["failures"])])
    with Path(summary_file).open("a", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the trained router on the Part 2 golden set")
    parser.add_argument("--golden-set", type=Path, default=DEFAULT_GOLDEN_SET)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--threshold", type=float, default=0.35, help="Router confidence threshold")
    parser.add_argument("--min-accuracy", type=float, default=0.75)
    parser.add_argument("--min-macro-f1", type=float, default=0.70)
    parser.add_argument("--min-department-recall", type=float, default=0.50)
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--summary-file", type=Path)
    args = parser.parse_args()

    cases = load_cases(args.golden_set)
    router = RouterModel(str(args.model), args.threshold)
    router.load()
    predictions = [router.predict(case["text"]) for case in cases]
    result = evaluate_predictions(
        cases,
        predictions,
        min_accuracy=args.min_accuracy,
        min_macro_f1=args.min_macro_f1,
        min_department_recall=args.min_department_recall,
    )
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    print(rendered)
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(rendered + "\n", encoding="utf-8")
    if args.summary_file:
        append_summary(args.summary_file, result)
    if not result["passed"]:
        print("Golden-set gate failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
