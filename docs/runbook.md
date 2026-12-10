# Campus Route Runbook

## Build and load the image

Run these commands from the repository root in PowerShell with Python 3.13, Docker running in Linux container mode, Minikube, and kubectl. Start with a fresh local virtual environment.

```powershell
py -3.13 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
& .\.venv\Scripts\python.exe -m training.train --data data/messages.csv --out models
docker build -t campus-route:local .
minikube start --driver=docker
minikube image load --daemon campus-route:local
```

The Docker build copies the generated model into the image. The Deployment uses `imagePullPolicy: Never` for `campus-route:local`, so load the image into Minikube before deploying.

## Deploy and verify

For a local demo from the checked-out branch, apply the manifests directly. For a cluster managed by Argo CD, use the [GitOps setup](#gitops-with-argo-cd) below.

```powershell
kubectl --context minikube -n default apply -f k8s/
kubectl --context minikube -n default rollout status deployment/campus-route --timeout=180s
kubectl --context minikube -n default get deployment,pods,svc
minikube service campus-route-svc --url
```

Keep the terminal running if Minikube opens a tunnel. In a second PowerShell terminal, set `$serviceUrl` to the exact URL printed by Minikube and check the API through the Service.

```powershell
$serviceUrl = Read-Host 'Enter the full URL from minikube service'
Invoke-RestMethod "$serviceUrl/health"
Invoke-RestMethod "$serviceUrl/ready"
$body = @{ text = 'The campus Wi-Fi is down' } | ConvertTo-Json
Invoke-RestMethod "$serviceUrl/predict" -Method Post -ContentType 'application/json' -Body $body
```

Expect two available replicas, a loaded model at `/ready`, and a prediction response through the Service. `/health` checks process liveness. `/ready` returns HTTP 503 until the model is loaded and controls whether the Pod receives Service traffic.

## Demonstrate Pod recovery

With both Pods ready, run `kubectl --context minikube -n default get pods -l app=campus-route -w` in a separate terminal. Keep the Service tunnel open. In the terminal where you set `$serviceUrl` and `$body`, run:

```powershell
1..20 | ForEach-Object {
    $prediction = Invoke-RestMethod "$serviceUrl/predict" -Method Post -ContentType 'application/json' -Body $body -ErrorAction Stop
    '{0:HH:mm:ss} {1}' -f (Get-Date), $prediction.department
    Start-Sleep -Seconds 1
}
```

While requests are running, use another terminal to delete one of the two Pods in the demo cluster:

```powershell
$pod = Read-Host 'Enter the name of one campus-route Pod'
kubectl --context minikube -n default delete pod $pod
```

Record the original and replacement Pod names, whether requests succeeded during recovery, and when the replacement became ready. Confirm that the Deployment returns to two available replicas.

## GitOps with Argo CD

Install [Argo CD](https://argo-cd.readthedocs.io/en/stable/getting_started/) in the `argocd` namespace on Minikube and load the local image as shown above. After `k8s/` is merged into `main`, apply the Application. Argo CD will sync `k8s/` from `main` into the `default` namespace.

```powershell
kubectl --context minikube apply -f argocd/campus-route.yaml
kubectl --context minikube -n argocd get application campus-route
```

For a GitOps demo before the merge, apply a local copy of the Application with its source revision set to the branch under review.

Check that the Application becomes `Synced` and `Healthy`, then verify the API through the Service. When the team's registry image is available, use a versioned image tag or digest in the Deployment and use `imagePullPolicy: IfNotPresent` so Minikube can pull it.

## Roll back

For a manual deployment, load distinct image versions and deploy each with its own tag. Once there are at least two Deployment revisions, check the history, roll back, and test `/ready` and `/predict` again.

```powershell
kubectl --context minikube -n default rollout history deployment/campus-route
kubectl --context minikube -n default rollout undo deployment/campus-route
kubectl --context minikube -n default rollout status deployment/campus-route --timeout=180s
```

For Argo CD, revert the image change in Git and merge that revert into `main`. Verify that Argo CD syncs the previous version and that predictions succeed.

## Troubleshoot

- **Image unavailable:** Run `minikube image ls` and compare the loaded tag with `spec.template.spec.containers[0].image` in the Deployment.
- **Pod unready or restarting:** Run `kubectl --context minikube -n default describe pods -l app=campus-route` and check `kubectl --context minikube -n default logs -l app=campus-route`. Look for model-loading errors or `OOMKilled`.
- **Service unreachable:** Run `kubectl --context minikube -n default get endpointslices -l kubernetes.io/service-name=campus-route-svc`. Check Pod readiness and keep the Minikube service tunnel open if one was started.
