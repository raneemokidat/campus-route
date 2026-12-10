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
