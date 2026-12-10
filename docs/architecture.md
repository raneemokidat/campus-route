# Campus Route Architecture

```mermaid
flowchart LR
    Data["Dataset and Training\n(training.train -> models/model.joblib)"] --> Image["Docker Image\n(campus-route:local, port 8000, /health)"]
    Manifests["Git Manifests\n(k8s/deployment.yaml, k8s/service.yaml)"] --> Cluster["minikube Cluster"]
    Image --> Cluster
    Cluster --> Svc["Service: campus-route-svc\n(Service port 8000, assigned NodePort)"]
    Cluster --> Deploy["Deployment: campus-route"]
    Deploy -->|manages| Pods["2 FastAPI Pods on port 8000"]
    Svc -->|routes traffic to| Pods
    Client["Client Requests\n(minikube service --url / HTTP)"] --> Svc
```
