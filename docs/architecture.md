# Campus Route Architecture

```mermaid
flowchart LR
    Data["Dataset and Training\n(training.train -> models/model.joblib)"] --> Image["Docker Image\n(campus-route:local, port 8000, /health)"]
    Manifests["Git Manifests\n(k8s/deployment.yaml, k8s/service.yaml)"] --> Cluster["minikube Cluster"]
    Image --> Cluster
    Cluster --> Svc["Service: campus-route-svc\n(NodePort 8000)"]
    Svc --> Deploy["Deployment: campus-route\n(2 Replicas, FastAPI on :8000)"]
    Client["Client Requests\n(minikube service --url / HTTP)"] --> Svc
```
