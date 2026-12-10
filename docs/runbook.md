# Campus Route Runbook

## Start Cluster and Load Image
1. Start minikube (`minikube start`).
2. Build or load `campus-route:local` into minikube (`minikube image load campus-route:local`).
3. Apply manifests (`kubectl apply -f k8s/`).

## Verify Health and Logs
- Check resources: `kubectl get deployments,pods,svc`
- Check logs: `kubectl logs -l app=campus-route`
- Check endpoints: `kubectl get endpoints campus-route-svc`
- Test health: `kubectl exec deploy/campus-route -- python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"`

## Common Issues
- **Pod not starting (`ImagePullBackOff` / `ErrImageNeverPull`):** Confirm `campus-route:local` is present in `minikube image ls` and `imagePullPolicy: Never` is set in `k8s/deployment.yaml`.
- **Pod crash or restart (`CrashLoopBackOff` / `OOMKilled`):** Inspect `kubectl describe pod -l app=campus-route` and `kubectl logs -l app=campus-route --previous`. Increase memory limits in `k8s/deployment.yaml` if `OOMKilled`.
- **Failed readiness or liveness probes:** Verify port `8000` and `/health` respond inside the container.

## Rollback
- Check history: `kubectl rollout history deployment/campus-route`
- Roll back to previous revision (when more than one revision exists): `kubectl rollout undo deployment/campus-route`
- Restore previous Git manifest version and apply: `git checkout <commit> -- k8s/ && kubectl apply -f k8s/`
