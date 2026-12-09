# Campus Route Runbook

How to run, deploy, check and roll back the service, and what to do when something breaks.

## Local setup

1. Install Python 3.12 or 3.13, Docker Desktop and Git.
2. One command: `make up` (or `make up PYTHON=python3.13 PORT=8080`). It installs, trains, builds and runs the image.
3. Check `http://localhost:8000/health`, `http://localhost:8000/ready` and `http://localhost:8000/docs`.

Without make: `python -m pip install -r requirements-dev.txt`, `python -m training.train`, then `docker compose up --build -d`
(starts the API on port 8000 and an MLflow server on port 5001).
If the Lab 2 containers are still running they use the same ports: stop them first, or use `PORT=8080`.

## MLflow and the promotion gate

- Train and log a run: `make track` (same as `python -m training.track`).
- See the runs in a UI: start the MLflow server with `docker compose up -d mlflow` (same image as Lab 2, or use the
  Lab 2 server if it is already running on port 5001), then
  `MLFLOW_TRACKING_URI=http://localhost:5001 python -m training.track` and open `http://localhost:5001`.
- Run the gate: `make gate` (same as `python -m training.promote`). It compares `models/metrics.json` with the
  champion in `training/champion.json`:
  - any department F1 below 0.50, or macro F1 worse than the champion → **REJECTED** (exit code 1, CI stops)
  - macro F1 better by at least 0.01 → **PROMOTED**
  - same macro F1 → **KEPT**
- The gate also writes its decision on the MLflow run as the tag `gate`.

### Ship a better model (new data or new settings)

1. Change the data or the settings in a branch, then run `make track` and `make gate`.
2. If the gate says PROMOTED, run `python -m training.promote --update`. This saves the new scores in
   `training/champion.json`.
3. Commit `champion.json` with your change and open a pull request. The reviewer sees the old and new scores in the diff.

### Roll back a model

Revert the pull request that changed the model (data, settings and `champion.json` together):
`git revert <commit-sha>`, push in a pull request, merge. The CI builds the old model again.
