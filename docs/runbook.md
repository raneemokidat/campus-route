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

## CI pipeline

The pipeline is in `.github/workflows/ci.yml` and runs on every pull request and every push to `main`.

| Job | Steps |
|---|---|
| `Lint and test` | `ruff check .`, `pytest` |
| `Build, scan and push image` | train + MLflow (`training.track`), promotion gate (`training.promote`), `docker build`, Trivy scan, push to GHCR (only on `main`) |

Find the result: GitHub repo → **Actions** tab → click the run → click the red step to see the log.

### The CI is red. What now?

| Failed step | Usually means | Fix |
|---|---|---|
| Lint (ruff) | style problem or unused import | run `make lint` locally, fix, push again |
| Run tests (pytest) | a test broke | run `make test` locally, read the failing test, fix the code |
| Train model and log the run in MLflow | data file is broken (missing column, unknown department) | check the last change to `data/messages.csv` |
| Promotion gate | the new model is worse than the champion, or a department F1 is below 0.50 | see the gate message in the log; improve the model or revert the data/settings change |
| Build Docker image | `models/model.joblib` missing or a bad `Dockerfile` change | run `make train` then `make docker-build` locally |
| Security scan (Trivy) | a package or the base image has a HIGH/CRITICAL problem that already has a fix | read the table in the log, bump the package version in `requirements.txt` (or the base image digest), push again |
| Push image to GHCR | no permission to write packages | Settings → Actions → General → Workflow permissions → **Read and write** |

Re-run a job that failed for a random reason (network timeout): open the run → **Re-run failed jobs**.

### Where are the images?

GitHub repo → **Packages** (right side) → `campus-route`. Every push to `main` creates two tags:

- `ghcr.io/raneemokidat/campus-route:<git sha>`: one per commit, used for deploys and rollbacks
- `ghcr.io/raneemokidat/campus-route:latest`: always the newest

Run any version locally:

```bash
docker run --rm -p 8080:8000 ghcr.io/raneemokidat/campus-route:<git sha>
```

## Kubernetes on minikube

### Start the cluster and load the image
1. Start minikube (`minikube start`).
2. Build the image (`make train` then `make docker-build`) and load it into minikube (`minikube image load campus-route:local`).
3. Apply manifests (`kubectl apply -f k8s/`).

### Verify Health and Logs
- Check resources: `kubectl get deployments,pods,svc`
- Check logs: `kubectl logs -l app=campus-route`
- Check endpoints: `kubectl get endpoints campus-route-svc`
- Test health: `kubectl exec deploy/campus-route -- python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"`

- **Service check:** Run `minikube service campus-route-svc --url`. Use the printed URL to check `/ready` and send a `POST /predict` request. Keep the terminal open if Minikube starts a tunnel.

### Pod Failure and Recovery
1. With two ready Pods, watch them with `kubectl get pods -l app=campus-route -w`.
2. In the Minikube demo cluster, delete one Pod with `kubectl --context minikube delete pod POD_NAME`. Send `POST /predict` through the Service while the replacement starts.
3. Record whether the request succeeded and confirm both Pods are ready again.

### Common Issues
- **Pod not starting (`ImagePullBackOff` / `ErrImageNeverPull`):** Confirm `campus-route:local` is present in `minikube image ls` and `imagePullPolicy: Never` is set in `k8s/deployment.yaml`.
- **Pod crash or restart (`CrashLoopBackOff` / `OOMKilled`):** Inspect `kubectl describe pod -l app=campus-route` and `kubectl logs -l app=campus-route --previous`. Increase memory limits in `k8s/deployment.yaml` if `OOMKilled`.
- **Failed readiness or liveness probes:** Check `/health` for process liveness and `/ready` for model readiness on port `8000`.

### GitOps with Argo CD
1. Install Argo CD: `kubectl create namespace argocd` and
   `kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml`.
2. Register the app: `kubectl apply -f argocd/campus-route.yaml` (it watches `k8s/` on `main`).
3. Open the UI: `kubectl -n argocd port-forward svc/argocd-server 8081:443`, then `https://localhost:8081`.
   User `admin`, password: `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d`.
4. The app should be **Synced** and **Healthy**. Change the cluster through Git, not `kubectl edit`: `selfHeal` undoes manual changes.

### Rollback
- Check history: `kubectl rollout history deployment/campus-route`
- Roll back to previous revision (when more than one revision exists): `kubectl rollout undo deployment/campus-route`
- Restore previous Git manifest version and apply: `git checkout <commit> -- k8s/ && kubectl apply -f k8s/`
