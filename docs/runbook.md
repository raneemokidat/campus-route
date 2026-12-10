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

- **Service check:** Run `minikube service campus-route-svc --url`. Use the printed URL to check `/ready` and send a `POST /predict` request. Keep the terminal open if Minikube starts a tunnel.

## Pod Failure and Recovery
1. With two ready Pods, watch them with `kubectl get pods -l app=campus-route -w`.
2. In the Minikube demo cluster, delete one Pod with `kubectl --context minikube delete pod POD_NAME`. Send `POST /predict` through the Service while the replacement starts.
3. Record whether the request succeeded and confirm both Pods are ready again.

## Common Issues
- **Pod not starting (`ImagePullBackOff` / `ErrImageNeverPull`):** Confirm `campus-route:local` is present in `minikube image ls` and `imagePullPolicy: Never` is set in `k8s/deployment.yaml`.
- **Pod crash or restart (`CrashLoopBackOff` / `OOMKilled`):** Inspect `kubectl describe pod -l app=campus-route` and `kubectl logs -l app=campus-route --previous`. Increase memory limits in `k8s/deployment.yaml` if `OOMKilled`.
- **Failed readiness or liveness probes:** Check `/health` for process liveness and `/ready` for model readiness on port `8000`.

## Rollback
- Check history: `kubectl rollout history deployment/campus-route`
- Roll back to previous revision (when more than one revision exists): `kubectl rollout undo deployment/campus-route`
- Restore previous Git manifest version and apply: `git checkout <commit> -- k8s/ && kubectl apply -f k8s/`
