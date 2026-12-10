# Campus Route Architecture

```mermaid
flowchart LR
    Data["Dataset and training<br/>models/model.joblib"] --> Image["Docker image<br/>campus-route:local"]
    Git["Git main<br/>k8s/"] --> Argo
    subgraph Cluster["Minikube"]
        Argo["Argo CD"]
        Service["campus-route-svc<br/>Service port 8000, assigned NodePort"]
        Deployment["campus-route Deployment"]
        Pods["2 FastAPI Pods<br/>port 8000"]
        Argo --> Deployment
        Argo --> Service
        Deployment -->|manages| Pods
        Service -->|forwards traffic| Pods
    end
    Image -->|loaded into Minikube| Pods
    Client["Client using minikube service --url"] --> Service
```
