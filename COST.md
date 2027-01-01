# Campus Route — Cost Estimate

## Local development / demonstration

| Item | Estimated monthly cost | Assumption |
|---|---:|---|
| Minikube | $0 | Runs on an existing student laptop; electricity and internet excluded. |
| Docker Desktop | $0 | Personal/educational use subject to Docker licensing terms. |
| GitHub Actions | $0 within allowance | Public repository and included GitHub-hosted runner allowance; usage beyond allowance may be billed. |
| GHCR | $0 within allowance | Small demonstration image; storage and transfer allowances depend on GitHub plan. |
| MLflow | $0 | Local file-based tracking on the laptop / CI cache; no managed tracking server. |

## Illustrative small cloud deployment

This is a planning estimate, not a live quote. Assumes one small Kubernetes worker, two application replicas requesting 256 MiB each, a small persistent volume, and modest student-project traffic in a low-cost region. A realistic planning range is approximately **$50–$120 per month**, before taxes, data egress, support, backups and discounts. Actual cost depends heavily on provider, region, uptime, node size and load balancer pricing.

## Workload Allocation (`k8s/deployment.yaml`)
- Replicas: `2`
- CPU request per pod: `100m` (`200m` total across 2 replicas)
- CPU limit per pod: `500m` (`1000m` / `1` vCPU total across 2 replicas)
- Memory request per pod: `256Mi` (`512Mi` total across 2 replicas)
- Memory limit per pod: `512Mi` (`1024Mi` / `1Gi` total across 2 replicas)
- Storage: Local minikube node disk and `campus-route:local` container image (`models/model.joblib` baked into image).

## Resource assumptions

- Application request per pod: 100m CPU and 256 MiB memory (`k8s/deployment.yaml`).
- Application limit per pod: 500m CPU and 512 MiB memory.
- Two replicas are configured for basic availability.
- Measured locally: model file ~370 KB, ~150 MB RAM for Python + model (~200 MB with FastAPI/uvicorn), ~0.5 ms per prediction. The 256 MiB request is enough with headroom.
- Local Minikube is the intended demonstration target; the cloud range is only a comparison.

To estimate a real deployment, select a cloud provider/region and use its official pricing calculator with the assumptions above.

## Part 2: LLM Agent Cost

### Measured performance

| Metric | Before | After |
|---|---:|---:|
| p50 latency | 16.01 s | 12.87 s |
| p95 latency | 26.95 s | 20.56 s |
| Requests under 15 s | 38% | 88% |

### Optimization

Tested qwen2.5:1.5b with a generation limit of 128 tokens.
Median latency decreased by 19.6% and p95 by 23.7%.
The 95% latency SLO was not achieved.
The benchmark contains eight requests; quality and guardrail equivalence require further validation.

### Measured token usage

- Successful requests: 7
- Blocked requests: 1
- Prompt tokens: 5695
- Completion tokens: 405
- Total tokens: 6100
- Average tokens per successful request: 871.43

### Resource usage

- Model: qwen2.5:1.5b
- Loaded model size reported by Ollama: 1.2 GB
- Inference: CPU only
- Context size: 4096
- CPU utilization during inference: not yet measured.

### Estimated cost per 1000 requests

Local Ollama inference has no per-token API fee.
Measured total request latency: 100.36 seconds for 8 requests.
Mean latency: 12.545 seconds.
Estimated sequential processing time for 1000 requests: 3.48 hours.
Assumed VM price: USD 0.05/hour.
Estimated compute cost: USD 0.174 per 1000 requests.
This is a runtime-based estimate, not an actual cloud bill.

### Benchmark evidence

- docs/benchmarks/before.txt
- docs/benchmarks/after.txt (unsuccessful optimization)
- docs/benchmarks/after-new.txt (improved performance)

### Resource measurements during inference
- System-wide CPU utilization: 52%.
- Ollama process RAM: 57.94 MB.
- Ollama app RAM: 41.39 MB.
- Loaded model size: 1.2 GB.
- Individual request latency: 11.318 seconds.
- RAM values are process snapshots, not total inference memory.

### Reproducing the optimization
1. Run: ollama pull qwen2.5:1.5b
2. Set PowerShell environment variable: $env:LLM_MODEL = "qwen2.5:1.5b"
3. Restart the agent on port 8005.
4. Set PowerShell environment variable: $env:LLM_NUM_PREDICT = "128" (no code change needed).
5. Run: python -m monitoring.traffic -n 5 --seed 7 --url http://localhost:8005

The default model remains qwen2.5:3b.
The benchmark used eight requests. The SLO target was not fully achieved.
Golden-set quality and reproducibility after restoring the traffic script remain to be validated.
