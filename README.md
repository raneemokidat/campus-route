# Campus Route 🎓📨

[![CI](https://github.com/raneemokidat/campus-route/actions/workflows/ci.yml/badge.svg)](https://github.com/raneemokidat/campus-route/actions/workflows/ci.yml)

Students at JUST send questions to the wrong office all the time: a fees problem ends up at the
registration unit, a WiFi problem at student affairs. **Campus Route** is an ML service that reads a
student's message (Arabic, English or both) and routes it to the right department.

```
"دفعت الرسوم بس لسا طالع علي ذمة"   ->  finance   (Financial Department)
"Microsoft Teams says my account is not licensed"  ->  it_support
"hello"   ->  front_desk  (model not sure -> a human checks it)
```

AI381 Machine Learning Operations · Project Part 1 · Group 34

## Quick start (one command)

Requirements: Python 3.12 or 3.13, Docker, make.

```bash
make up
```

This creates a virtualenv, trains the model, builds the Docker image and runs it on
<http://localhost:8000>. Open <http://localhost:8000/docs> for the interactive API docs.

If your default `python3` is newer than 3.13, or port 8000 is already used, pick them yourself:

```bash
make up PYTHON=python3.13 PORT=8080
```

Try it:

```bash
curl -s -X POST localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"text": "بدي اسجل مادة بس الشعبة مسكرة"}'
```

```json
{
  "department": "registration",
  "department_name": "Admission & Registration Unit (القبول والتسجيل)",
  "confidence": 0.91,
  "needs_review": false,
  "top_3": [
    { "department": "registration", "score": 0.91 },
    { "department": "student_affairs", "score": 0.03 },
    { "department": "library", "score": 0.02 }
  ],
  "model_version": "20261124-101500"
}
```

## API

| Method | Path           | What it does                                                               |
| ------ | -------------- | -------------------------------------------------------------------------- |
| GET    | `/health`      | Liveness. 200 when the process is alive (also says if the model is loaded) |
| GET    | `/ready`       | Readiness. 200 only when the model is loaded, otherwise **503**            |
| GET    | `/departments` | The 6 departments + the fallback (`front_desk`)                            |
| POST   | `/predict`     | Body `{"text": "..."}` (1–1000 chars) → department, confidence, top 3      |

If the top confidence is below `CONFIDENCE_THRESHOLD` (default 0.35) the message is sent to
`front_desk` with `needs_review: true` instead of guessing. Sending a message to the wrong office
costs the student days, so we prefer "I'm not sure" over a wrong answer.

## Configuration

| Env var                | Default                                                      | Meaning                    |
| ---------------------- | ------------------------------------------------------------ | -------------------------- |
| `MODEL_PATH`           | `models/model.joblib` (`/app/models/model.joblib` in Docker) | Where the trained model is |
| `CONFIDENCE_THRESHOLD` | `0.35`                                                       | Below this → `front_desk`  |

## Model

- **Data:** `data/messages.csv`, 299 messages written by our group based on real questions students ask
  (about 50 per department, half Arabic / half English, Jordanian dialect included).
- **Pipeline:** text normalization (`app/text.py`) → TF-IDF on character n-grams (2–4) → Logistic Regression.
  Char n-grams handle dialect spelling differences ("مسكرة" / "مسكره") and mixed Arabic/English.
- **Evaluation:** stratified 80/20 split, seed 42. Main metric is **macro F1** because every department matters
  equally.

| Metric (test split) | Value |
| ------------------- | ----- |
| Accuracy            | 0.78  |
| Macro F1            | 0.79  |
| 5-fold CV macro F1  | 0.77  |

Known weakness: overlapping topics, e.g. "the internet in the dorms is slow" could be `housing` or
`it_support`. More data would help.

Train manually:

```bash
make train          # writes models/model.joblib and models/metrics.json
```

## Development

```bash
make install        # virtualenv + dependencies
make test           # API, model, training, golden-set, guardrail and trace tests
make lint           # ruff
make run            # uvicorn with --reload on :8000
make golden-eval    # train, then evaluate the independent Part 2 golden set
```

## Project structure

```
app/
  main.py          FastAPI app (create_app factory + endpoints)
  model.py         loads the model, makes the routing decision
  schemas.py       request/response validation (pydantic)
  config.py        settings from environment variables
  text.py          text normalization (shared by training and serving)
  departments.py   department list + fallback
training/
  train.py         train + evaluate + save model and metrics
  track.py         train + log the run in MLflow
  promote.py       promotion gate (new model vs champion)
  champion.json    scores of the production model
evaluation/        Part 2 golden cases and deterministic evaluation gate
agent/             Part 2: LLM agent
  main.py          FastAPI app (/health, /ready, /chat)
  agent.py         the agent loop: guardrails -> LLM -> tool -> LLM
  guardrails.py    input limits, prompt injection, PII redaction
  llm.py           Ollama client
  tools.py         route_message tool = Part 1 POST /predict
  metrics.py       Prometheus metrics (GET /metrics)
  tracing.py       OpenTelemetry spans and OTLP export setup
monitoring/        Prometheus config, SLO alert rules + their tests, traffic script
data/messages.csv  labeled dataset
tests/             pytest tests (train a temp model, no files needed)
Dockerfile         multi-stage, non-root, healthcheck
Dockerfile.agent   same practices, image for the agent
Makefile           one-command workflows
.github/workflows/ci.yml  CI: lint, tests, golden eval, MLflow + gate, build, Trivy scan, GHCR publish
docs/team-plan.md  who does what + interfaces between parts
docs/runbook.md    run, deploy, release, roll back, troubleshoot
COST.md            cost estimate
docker-compose.yml the API + an MLflow server with one command
docs/architecture.md, docs/branch-protection.md
k8s/               Kubernetes manifests (deployment, service, ollama, agent)
argocd/            Argo CD application (GitOps)
```

## Docker

- Multi-stage build (same pattern as Lab 2): the builder stage builds wheels, the runtime stage installs from those wheels with `--no-index` and only copies `app/` and the model.
- Base image pinned by exact version **and digest** (`python:3.12.13-slim-bookworm@sha256:...`, same as Lab 2), pinned dependency versions, `requirements.txt` copied first for layer caching.
- `apt-get upgrade` in the runtime stage to pick up OS security fixes (fewer findings in the Trivy scan).
- Runs as non-root user **10001:10001**, app files owned by that user (`COPY --chown`), `HEALTHCHECK` on `/health`, exec-form `CMD`.
- `.dockerignore` keeps tests, training code, data and `.git` out of the image.
- The image does **not** train. It copies `models/model.joblib`, which comes from `make train` locally or from
  the promotion gate in CI. This way we ship exactly the model that passed the gate.

## CI

`.github/workflows/ci.yml` runs on pull requests targeting `main` and pushes to `main`:

1. **Lint and test:** install the development requirements, run `ruff check .` and `pytest`.
2. **Golden-set evaluation:** evaluate the trained route model on `evaluation/golden_set.jsonl` without requiring
   Ollama in CI. The gate requires at least 0.75 accuracy, 0.70 macro F1 and 0.50 recall for every department;
   metrics and misclassified case IDs are added to the GitHub Actions run summary.
3. **Build and scan:** train and log the candidate with `training.track`, check it with `training.promote`,
   build the Part 1 `Dockerfile` image, and scan it with Trivy. HIGH and CRITICAL findings with a fix fail the job.
   The scan table is in the job log and the report is uploaded as a short lived workflow artifact.
4. **Publish:** after the same scanned image passes, a separate least-privilege job pushes it to GHCR on `main`
   with the full commit SHA and `latest` tags. Pull requests build and scan but never publish.

Configure `main` branch protection to require a pull request, one review and the CI checks. If CI is red,
see [docs/runbook.md](docs/runbook.md#ci-pipeline).

## MLflow and promotion gate

Every training run can be logged in MLflow (parameters, accuracy, macro F1, F1 per department, the model file):

```bash
make track    # python -m training.track
make gate     # python -m training.promote
```

To see the runs in a UI, start the MLflow server (same image as Lab 2) and point the training at it:

```bash
docker compose up -d mlflow
MLFLOW_TRACKING_URI=http://localhost:5001 python -m training.track
```

Then open <http://localhost:5001>. (If the Lab 2 MLflow server is already running on port 5001, just use that one.)

The **promotion gate** compares the new model with the **champion** (the production model, saved in
`training/champion.json`):

| New model                                                       | Decision                                                                         |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| a department F1 below 0.50, or macro F1 worse than the champion | **REJECTED**: exit code 1, the CI stops, no image is pushed                      |
| macro F1 better by at least 0.01                                | **PROMOTED**: `python -m training.promote --update` saves it as the new champion |
| same macro F1 (no model change)                                 | **KEPT**                                                                         |

`champion.json` is in Git, so a new champion always goes through a reviewed pull request.

## Deployment on minikube (GitOps)

The manifests are in `k8s/`; Argo CD (`argocd/campus-route.yaml`) keeps the cluster in sync with `main`.

- `Deployment` with 2 replicas, readiness probe on `/ready`, liveness probe on `/health`, CPU/memory requests and limits
- `Service` `campus-route-svc` of type NodePort on port 8000

```bash
minikube start
make train && make docker-build
minikube image load campus-route:local
kubectl apply -f k8s/
kubectl rollout status deployment/campus-route
minikube service campus-route-svc --url     # then open <url>/docs
```

Rollback: revert the commit in Git (Argo CD syncs it back), or in an emergency
`kubectl rollout undo deployment/campus-route`. Pod failure demo and troubleshooting: [docs/runbook.md](docs/runbook.md).

## Ollama & campus-agent on Minikube (Argo CD)

### Why Ollama instead of vLLM?

- **Hardware constraints (Minikube / local CPU & limited VRAM):** vLLM is designed for high-throughput GPU serving with continuous batching and significant GPU memory overhead. On a local Minikube environment (CPU or a laptop GPU with limited VRAM), Ollama runs reliably out of the box with quantized models (such as `qwen2.5:3b`) and a simple REST API (`/api/tags`, `/api/generate`).
- **Operational simplicity:** Ollama packages the model runtime and weights management together and persists downloaded models on a Kubernetes PVC, keeping the deployment manifests minimal for GitOps.

### Running on Minikube

1. **Start Minikube and ensure Argo CD is installed:**
   ```bash
   minikube start
   kubectl get pods -n argocd
   ```

## Part 2: LLM agent (`agent/`)

A student asks a question in Arabic or English. The agent uses an LLM served by **Ollama**
(`qwen2.5:3b`, the model `choose_model.py` picked for our laptops in Lab 6) and calls our
**Part 1 model as a tool** (`POST /predict`) to find the right department, then writes a short answer.

```
message -> guardrails -> LLM -> route_message tool (Part 1 /predict) -> LLM -> guardrails -> answer
```

Run it locally (three terminals):

```bash
ollama pull qwen2.5:3b && ollama serve        # 1. the LLM on :11434
make run                                      # 2. the Part 1 API on :8000
make agent                                    # 3. the agent on :8002, then open http://localhost:8002/docs
```

```bash
curl -s -X POST localhost:8002/chat -H 'Content-Type: application/json' \
  -d '{"message": "دفعت الرسوم بس البوابة لسا بتقول علي مبلغ"}'
```

The answer also returns the department, the tool calls, token counts and latency, so tracing, monitoring
and the cost report can use them.

| Endpoint       | What it does                                               |
| -------------- | ---------------------------------------------------------- |
| `GET /health`  | liveness: the process is alive                             |
| `GET /ready`   | readiness: 503 until both Ollama and the Part 1 API answer |
| `POST /chat`   | ask the agent (`{"message": "..."}`)                       |
| `GET /metrics` | Prometheus metrics for the SLO and alert rules             |

**Guardrails** (`agent/guardrails.py`), checked before the LLM and again on the answer:

- **Input limits:** empty messages and messages over 1000 characters are blocked.
- **Prompt injection:** phrases like "ignore previous instructions" / "تجاهل التعليمات" are blocked,
  and the LLM is never called.
- **PII:** emails, Jordan phone numbers, student and national numbers are replaced with `[EMAIL]`,
  `[PHONE]`, `[STUDENT_ID]`, `[NATIONAL_ID]` before the text reaches the LLM, the tool or the logs.

**Reliability:** if the model answers without calling the tool, the agent calls it itself. If Ollama is
down, the agent still routes the message with the Part 1 model and returns a template answer
(`reason: "llm_unavailable"`). If the Part 1 API is down, `/chat` returns 503.

| Variable          | Default                                                                  |
| ----------------- | ------------------------------------------------------------------------ |
| `OLLAMA_URL`      | `http://localhost:11434`                                                 |
| `LLM_MODEL`       | `qwen2.5:3b`                                                             |
| `ROUTER_URL`      | `http://localhost:8000` (the Part 1 API)                                 |
| `LLM_TIMEOUT`     | `120` seconds                                                            |
| `MAX_INPUT_CHARS` | `1000`                                                                   |
| `LLM_NUM_PREDICT` | empty (no limit); `128` is the FinOps optimisation in [COST.md](COST.md) |

**SLO and alerts** ([docs/slo.md](docs/slo.md)): **95% of `/chat` requests are answered in under 15 seconds.**
The agent exports Prometheus metrics on `GET /metrics` (traffic, errors, latency, tokens, drift, guardrail
blocks). `monitoring/alerts.yml` has the SLO alert plus error-rate, degraded-LLM and agent-down alerts, and
`monitoring/alerts_test.yml` tests them with promtool.

```bash
make monitoring-up    # Prometheus on http://localhost:9090/alerts
make traffic          # send real questions, prints p50 / p95
make alerts-test      # promtool unit tests for the alert rules
```

### Traces

The agent creates OpenTelemetry spans for each `/chat` run, input/output guardrail, Ollama call and Part 1
`route_message` tool call. Spans include duration, call/token counts, model name, department and error status.
They never store message text, prompts, answers, emails or IDs. Start the local Jaeger receiver and UI:

```bash
docker compose up -d jaeger
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 make agent
```

Open <http://localhost:16686> and select service `campus-route-agent`. Jaeger uses in-memory storage in this
development setup, so traces disappear when its container is restarted. OpenTelemetry export is optional; with
no `OTEL_EXPORTER_OTLP_ENDPOINT`, spans are not exported. The Python OTLP/HTTP exporter is included in both
the agent runtime and development requirements.

### Golden-set data

The 24 labeled cases in `evaluation/golden_set.jsonl` are separate from `data/messages.csv`; there are four
English/Arabic cases per department. `python -m evaluation.evaluate_golden` scores the trained classifier
through the same confidence threshold and `front_desk` fallback as the API. See
[docs/model-selection.md](docs/model-selection.md) for the comparison and measurement limits.

Image: `make agent-docker-build` (`Dockerfile.agent`, same Lab 2 practices as the Part 1 image, port 8002).
Tests: `tests/test_guardrails.py`, `tests/test_agent.py`, `tests/test_agent_api.py` use a fake LLM,
so they run in CI without Ollama; one test runs the agent against the real Part 1 model.

## Docs

- [Architecture](docs/architecture.md)
- [Runbook](docs/runbook.md): run, MLflow, CI, Kubernetes, recovery, troubleshooting
- [Cost estimate](COST.md)
- [Branch protection](docs/branch-protection.md)
- [Team plan](docs/team-plan.md)
- [SLO and alerts](docs/slo.md)
- [Model-selection memo](docs/model-selection.md)

## Team

### Part 1

| Member            | Part                                                            |
| ----------------- | --------------------------------------------------------------- |
| Raneem Okidat     | Model + FastAPI service + tests + Dockerfile                    |
| Sewar Khazaleh    | CI pipeline + security scan + image push + architecture diagram |
| Zaina Al-Hatamleh | MLflow tracking + promotion gate + COST.md                      |
| Sarah Bourini     | Kubernetes / minikube + GitOps + runbook                        |

### Part 2

| Member            | Part                                                                  |
| ----------------- | --------------------------------------------------------------------- |
| Raneem Okidat     | Agent (tool calling to Part 1 /predict) + guardrails + SLO and alerts |
| Sewar Khazaleh    | Golden-set evaluation in CI + tracing + model-selection memo          |
| Zaina Al-Hatamleh | Grafana dashboard + COST.md (measured cost, one optimisation)         |
| Sarah Bourini     | Ollama on minikube via Argo CD + Kubernetes manifests                 |

## Grafana Monitoring

Start Prometheus and Grafana:

    docker compose -f docker-compose.yml -f docker-compose.grafana.yml up -d prometheus grafana

Open http://localhost:3000 or run make grafana.
