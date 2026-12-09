"""Train Campus Route and record the run in MLflow.

Usage:
    python -m training.track --data data/messages.csv --out models

Where the runs go:
    - by default MLflow's own default store in this folder
    - set MLFLOW_TRACKING_URI to use a server, e.g. the Lab 2 one:
      MLFLOW_TRACKING_URI=http://localhost:5001 python -m training.track
"""

import argparse
import os
from pathlib import Path

import mlflow

from training.train import build_pipeline, train

EXPERIMENT = "campus-route"


def run_tracking(data_path: str, out_dir: str, seed: int = 42) -> dict:
    if os.getenv("MLFLOW_TRACKING_URI"):
        mlflow.set_tracking_uri(os.environ["MLFLOW_TRACKING_URI"])
    mlflow.set_experiment(EXPERIMENT)

    params = build_pipeline(seed).get_params()

    with mlflow.start_run() as run:
        metrics = train(data_path, out_dir, seed=seed)

        mlflow.log_params(
            {
                "model": "TF-IDF char n-grams + LogisticRegression",
                "ngram_range": str(params["tfidf__ngram_range"]),
                "analyzer": params["tfidf__analyzer"],
                "C": params["clf__C"],
                "class_weight": params["clf__class_weight"],
                "seed": seed,
                "n_train": metrics["n_train"],
                "n_test": metrics["n_test"],
            }
        )
        mlflow.log_metrics({"accuracy": metrics["accuracy"], "macro_f1": metrics["macro_f1"]})
        for department, score in metrics["per_class_f1"].items():
            mlflow.log_metric(f"f1_{department}", score)
        mlflow.set_tag("model_version", metrics["model_version"])

        mlflow.log_artifact(str(Path(out_dir) / "model.joblib"), artifact_path="model")
        mlflow.log_artifact(str(Path(out_dir) / "metrics.json"), artifact_path="metrics")

        # the promotion gate reads this to tag the run with its decision
        (Path(out_dir) / "mlflow_run_id.txt").write_text(run.info.run_id)

    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and track the model in MLflow")
    parser.add_argument("--data", default="data/messages.csv")
    parser.add_argument("--out", default="models")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    metrics = run_tracking(args.data, args.out, args.seed)
    print(f"tracked run: accuracy={metrics['accuracy']} macro_f1={metrics['macro_f1']}")


if __name__ == "__main__":
    main()
