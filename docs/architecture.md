# Campus Route — System Architecture

## Overview

Campus Route is a small text-classification service. A student or another API client sends a message to the FastAPI application. The application normalizes the text, passes it to the trained TF-IDF and Logistic Regression pipeline, and returns the predicted university department with a confidence score. If the confidence is below the configured threshold, the request is sent to the front desk for human review.

## Application flow

```mermaid
flowchart TD
    A[Student / API client] -->|POST /predict| B[FastAPI application]
    B --> C[Request validation]
    C --> D[Text normalization]
    D --> E[TF-IDF character n-grams]
    E --> F[Logistic Regression model]
    F --> G{Confidence >= threshold?}
    G -->|Yes| H[Predicted department]
    G -->|No| I[Front desk / needs review]
    H --> J[JSON response]
    I --> J
```

The training code reads the labeled CSV dataset, creates a stratified train/test split, trains the same text-classification pipeline, evaluates it, and writes `model.joblib` and `metrics.json` to the selected output directory.

## Continuous integration flow

```mermaid
flowchart TD
    A[Pull request to main or push to main] --> B[GitHub Actions]
    B --> C[Lint and test<br/>ruff + pytest]
    C --> D[Train candidate<br/>training.track]
    D --> E[Golden-set evaluation<br/>24 held-out cases]
    E -->|Below quality thresholds| X[CI fails<br/>no image published]
    E -->|Pass| P[Promotion gate<br/>training.promote]
    P -->|Rejected| X
    P -->|Kept or promoted| F[Build Part 1 Docker image]
    F --> G[Trivy scan<br/>HIGH / CRITICAL fail]
    G --> H{Push event on main?}
    H -->|No: pull request| I[Checks and scan report]
    H -->|Yes| J[Publish same scanned image<br/>to GHCR]
    J --> K[Full commit SHA tag]
    J --> L[latest tag]
```

## CI jobs

1. **Lint and test:** installs the development requirements and runs `ruff check .` and `pytest`.
2. **Build and scan** (only if job 1 passed):
   - trains the candidate model and logs the run in MLflow (`python -m training.track`)
   - evaluates the generated router against `evaluation/golden_set.jsonl`; CI fails below 0.75 accuracy,
     0.70 macro F1 or 0.50 recall for any department
   - runs the promotion gate (`python -m training.promote`); a worse model fails the job here
   - builds the Part 1 image from `Dockerfile` and scans it with Trivy
   - prints the Trivy table in the run log and uploads a report artifact (14-day retention)
3. **Publish image to GHCR:** runs only on `main` after a successful scan; loads and publishes the exact image
   artifact that Trivy scanned. Pull requests never receive package-write permission and never publish images.

The agent image built from `Dockerfile.agent` is not part of this workflow; the CI release artifact is the Part 1
`campus-route` image used by the Kubernetes manifest. This keeps the workflow aligned with the member 2 Part 1
scope in `docs/team-plan.md`.

## Promotion gate

The champion is the model in production. Its scores are stored in `training/champion.json`, so every change of
champion goes through a reviewed pull request.

| Candidate | Decision | CI |
|---|---|---|
| any department F1 below 0.50 | REJECTED | fails |
| macro F1 lower than the champion (by more than 0.005) | REJECTED | fails |
| macro F1 better by at least 0.01 | PROMOTED: run `python -m training.promote --update` and commit `champion.json` | passes |
| same macro F1 (no model change, e.g. a docs change) | KEPT | passes |

## Security and permissions

- Pull requests are built and scanned but never publish images.
- The test and build/scan jobs have read-only repository permissions. Only the `publish` job receives `packages: write`.
- GHCR login uses the temporary `GITHUB_TOKEN` from GitHub Actions. No personal token is stored in the repository.
- The exact image scanned by Trivy is passed to the publish job as a short-lived workflow artifact; it is not rebuilt
  between scan and push.
- Main images are tagged with the full Git commit SHA and `latest`. The SHA tag identifies a specific source commit.
- Trivy fails the job on CRITICAL/HIGH findings that already have a fix (`ignore-unfixed` skips findings without a fix).

## Runtime endpoints

- `GET /health`: liveness endpoint.
- `GET /ready`: readiness endpoint; returns an unavailable response until the model is loaded.
- `GET /departments`: lists supported departments and the fallback department.
- `POST /predict`: classifies a student message.

The FastAPI service, model, training code and Dockerfile are maintained by Member 1. MLflow tracking and the promotion-gate implementation belong to Member 3. Kubernetes deployment and GitOps belong to Member 4.

## Deployment on minikube

```mermaid
flowchart LR
    Data["Dataset and training<br/>(training.track -> models/model.joblib)"] --> Image["Docker image<br/>campus-route:local, port 8000"]
    Image -->|minikube image load| Cluster["minikube cluster"]
    Manifests["Git manifests<br/>k8s/deployment.yaml, k8s/service.yaml"] --> Argo["Argo CD<br/>argocd/campus-route.yaml"]
    Argo -->|syncs main| Cluster
    Cluster --> Deploy["Deployment: campus-route"]
    Deploy -->|manages| Pods["2 FastAPI pods on port 8000"]
    Svc["Service: campus-route-svc<br/>NodePort"] -->|routes traffic to ready pods| Pods
    Client["Client<br/>minikube service --url"] --> Svc
```

- **Image:** the cluster runs `campus-route:local`, built from this repository and loaded into minikube with
  `minikube image load` (`imagePullPolicy: Never`). The same image is also pushed to GHCR by the CI.
- **GitOps:** Argo CD watches the `k8s/` folder on `main` and keeps the cluster equal to Git (`selfHeal: true`).
  A change to the deployment is a reviewed pull request; a rollback is `git revert` of that commit
  (or `kubectl rollout undo` in an emergency).

## Kubernetes reliability

- **2 replicas**, so one pod can die while the other keeps answering.
- **Readiness probe** on `/ready`: a pod gets traffic only after the model is loaded.
- **Liveness probe** on `/health`: a stuck process is restarted.
- **Requests and limits:** 100m CPU / 256Mi memory requested, 500m CPU / 512Mi memory limit per pod.
- The image runs as the non-root user 10001 (set in the `Dockerfile`).

## Part 2: agent flow

```mermaid
flowchart TD
    S[Student] -->|POST /chat| A[Agent API<br/>agent/main.py, port 8002]
    A --> G1{Input guardrails<br/>length, prompt injection}
    G1 -->|blocked| R[Polite refusal<br/>LLM is not called]
    G1 -->|allowed| P[PII redaction<br/>EMAIL, PHONE, IDs]
    P --> L[LLM on Ollama<br/>qwen2.5:3b]
    L -->|tool call: route_message| T[Part 1 API<br/>POST /predict, port 8000]
    T -->|department + confidence| L
    L --> G2[Output guardrail<br/>remove PII]
    G2 --> J[JSON answer<br/>department, tool calls, tokens, latency]
    A -.->|GET /metrics scrape| M[Prometheus<br/>SLO and alert rules]
    A -.->|OTLP spans<br/>no prompt/message text| J[Jaeger trace receiver and UI]
```

The agent never sends the original message to the LLM or the tool, only the cleaned text. If Ollama is down,
the agent still calls the Part 1 model and answers with a template (graceful degradation).
Prometheus scrapes `/metrics` and evaluates the alert rules in `monitoring/alerts.yml`; this project snapshot
does not include a Grafana deployment or dashboard configuration.

OpenTelemetry spans cover `agent.run`, both guardrails, each Ollama chat call and each route tool call. Only
duration, token/call counts, model, department and status metadata are recorded. Export is enabled by setting
`OTEL_EXPORTER_OTLP_ENDPOINT`; local Jaeger is available with `docker compose up -d jaeger`. The 24-case
golden set evaluates the deterministic Part 1 routing tool in CI without requiring an Ollama model download.
See [docs/model-selection.md](model-selection.md) for the 3B/7B comparison and the unmeasured criteria.
