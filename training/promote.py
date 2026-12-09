"""Promotion gate: only a model that is at least as good as the champion can ship.

The champion is the model in production. Its scores are saved in
training/champion.json (committed to Git, so every change to it is reviewed).

Rules (the candidate is models/metrics.json from the last training run):
    1. every department F1 must be >= MIN_CLASS_F1, otherwise REJECTED
    2. macro F1 lower than the champion (more than TOLERANCE) -> REJECTED
    3. macro F1 better by >= MIN_IMPROVEMENT -> PROMOTED (new champion)
    4. otherwise -> KEPT (same model as the champion, safe to ship)

REJECTED exits with code 1, so the CI stops and no image is built or pushed.

Usage:
    python -m training.promote            # check only (what CI runs)
    python -m training.promote --update   # also save a PROMOTED model as the new champion
"""

import argparse
import json
from pathlib import Path

MIN_CLASS_F1 = 0.50
MIN_IMPROVEMENT = 0.01
# same data + same seed can give tiny float differences on another machine
TOLERANCE = 0.005

CHAMPION_PATH = Path("training/champion.json")


def decide(candidate: dict, champion: dict) -> tuple[str, str]:
    """Return (decision, reason). decision is PROMOTED, KEPT or REJECTED."""
    weak = {name: score for name, score in candidate["per_class_f1"].items() if score < MIN_CLASS_F1}
    if weak:
        return "REJECTED", f"department F1 below {MIN_CLASS_F1}: {weak}"

    new, old = candidate["macro_f1"], champion["macro_f1"]
    if new < old - TOLERANCE:
        return "REJECTED", f"macro F1 {new} is worse than the champion {old}"
    if new >= old + MIN_IMPROVEMENT:
        return "PROMOTED", f"macro F1 {new} beats the champion {old} by at least {MIN_IMPROVEMENT}"
    return "KEPT", f"macro F1 {new} is the same as the champion {old}"


def tag_mlflow_run(run_id_path: Path, decision: str) -> None:
    """Write the gate decision on the MLflow run (skipped if MLflow is not used)."""
    if not run_id_path.exists():
        return
    import mlflow  # imported here so the gate itself does not need MLflow

    with mlflow.start_run(run_id=run_id_path.read_text().strip()):
        mlflow.set_tag("gate", decision)


def main() -> None:
    parser = argparse.ArgumentParser(description="Promotion gate")
    parser.add_argument("--metrics", default="models/metrics.json")
    parser.add_argument("--champion", default=str(CHAMPION_PATH))
    parser.add_argument("--run-id", default="models/mlflow_run_id.txt")
    parser.add_argument("--update", action="store_true", help="save a PROMOTED model as the new champion")
    args = parser.parse_args()

    candidate = json.loads(Path(args.metrics).read_text())
    champion = json.loads(Path(args.champion).read_text())

    decision, reason = decide(candidate, champion)
    print(f"Promotion gate: {decision} - {reason}")
    tag_mlflow_run(Path(args.run_id), decision)

    if decision == "REJECTED":
        raise SystemExit(1)
    if decision == "PROMOTED":
        if args.update:
            Path(args.champion).write_text(json.dumps(candidate, indent=2, ensure_ascii=False) + "\n")
            print(f"Saved the new champion to {args.champion}. Commit it in your pull request.")
        else:
            print("Run `python -m training.promote --update` and commit training/champion.json.")


if __name__ == "__main__":
    main()
