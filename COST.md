# Resource and Cost Estimate

## Workload Allocation (`k8s/deployment.yaml`)
- Replicas: `2`
- CPU request per pod: `100m` (`200m` total across 2 replicas)
- CPU limit per pod: `500m` (`1000m` / `1` vCPU total across 2 replicas)
- Memory request per pod: `128Mi` (`256Mi` total across 2 replicas)
- Memory limit per pod: `512Mi` (`1024Mi` / `1Gi` total across 2 replicas)
- Storage: Local minikube node disk and `campus-route:local` container image (`models/model.joblib` baked into image).

## Local vs. Cloud Comparison
- **Local (minikube):** `$0` direct cloud billing; bounded by the host machine CPU, RAM, and disk allocated to minikube.
- **Managed cloud Kubernetes (rough estimate):** Running a small single-node or two-node VM footprint (around 2 vCPU and 4 to 8 GB RAM) plus control plane and storage typically costs tens of dollars per month depending on region, instance family, and uptime hours.
