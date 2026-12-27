# Monitoring

| Source | Provides |
|---|---|
| Task Service and User Service `/metrics` | Request counts, response times, status codes |
| cAdvisor (inside the kubelet) | CPU and memory per container |
| kube-state-metrics | Replicas, pod phase and readiness, restarts, CPU requests |

## Deploy

**[AWS EC2 TERMINAL]**, with TaskFlow already running:

```bash
read -rsp 'Choose a Grafana password: ' GRAFANA_ADMIN_PASSWORD && export GRAFANA_ADMIN_PASSWORD
bash scripts/deploy-monitoring.sh
unset GRAFANA_ADMIN_PASSWORD
kubectl -n taskflow-monitoring get pods           # three pods, all Running
```

## Check Prometheus

Prometheus has no login, so it is not published. Reach it through an SSH tunnel.

**[AWS EC2 TERMINAL]** `kubectl -n taskflow-monitoring port-forward svc/prometheus 9090:9090`

**[WINDOWS POWERSHELL]** `ssh -i YOUR_KEY.pem -L 9090:localhost:9090 ubuntu@EC2_PUBLIC_IP`

Open <http://localhost:9090/targets>. Every target should be **UP**.

## Connect Grafana

**[GRAFANA WEB INTERFACE]** at `http://EC2_PUBLIC_IP:30300`, user `admin`:

1. Connections, Data sources, Add data source, **Prometheus**.
2. Server URL: `http://prometheus:9090`. Select **Save & test**. It should report success.
3. Dashboards, New, Import. Upload `monitoring/grafana/taskflow-dashboard.json`.
4. Choose the Prometheus data source, then **Import**.

Use the page or run a load test so there are requests to show. Rates need about a minute of data.

## Panels

Running pods, pods ready, container restarts (total and by pod), CPU utilization, memory utilization, desired versus available replicas, request throughput, HTTP response duration (average and 95th percentile), HTTP status codes.

CPU is shown as a percentage of the pod's request, which is the figure the autoscaler acts on. It can exceed 100%, because a pod may use up to its limit.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "No data" in the replica, pod and restart panels | The `kube-state-metrics` target is down. Check its pod |
| "No data" in CPU and memory only | The `cadvisor` target is down, or Minikube was not started with `--container-runtime=containerd` |
| "No data" in request panels | No traffic yet, or the `taskflow-services` targets are down |
