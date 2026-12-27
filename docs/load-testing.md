# Load testing

`load-testing/locustfile.py` simulates people who list, create, move and delete tasks.

| Profile | Users | Pause between actions |
|---|---|---|
| `normal` | 10 | 1 to 3 seconds |
| `increased` | 100 | 0.1 to 0.5 seconds |

## Prepare

**[AWS EC2 TERMINAL]**

```bash
sudo apt-get install -y python3-venv
python3 -m venv ~/locust-venv && source ~/locust-venv/bin/activate
pip install -r load-testing/requirements.txt
URL=http://$(minikube ip):30080
```

## Measure before and after autoscaling

Keep `kubectl -n taskflow get hpa task-service --watch` running in a second terminal, or Grafana open.

```bash
bash scripts/load-test.sh normal normal-load $URL

bash scripts/autoscaling.sh off                    # fixed at 2 pods
bash scripts/load-test.sh increased before-hpa $URL

bash scripts/autoscaling.sh on                     # 2 to 5 pods
```

Wait until `kubectl -n taskflow get hpa` shows 2 replicas and CPU below 60%, so the second test starts from the same point. Then:

```bash
bash scripts/load-test.sh increased after-hpa $URL
python3 load-testing/compare_results.py load-testing/results/{normal-load,before-hpa,after-hpa}
```

Use `DURATION=5m` in front of a command for a longer run. Scale-down begins about two minutes after the load stops and removes one pod every 30 seconds.

Each run writes `load-testing/results/LABEL/`: `report.html` (Locust's charts), `locust_*.csv`, and `cluster.csv` (CPU, memory and replicas every few seconds).

## Comparison template

Fill this only from `compare_results.py`, or paste its output instead.

| Measurement | Normal load | Increased, fixed at 2 pods | Increased, autoscaling |
|---|---|---|---|
| Total requests | | | |
| Requests per second | | | |
| Average response time (ms) | | | |
| 95th percentile response time (ms) | | | |
| Failure rate (%) | | | |
| Peak Task Service CPU (millicores) | | | |
| Peak Task Service memory (MiB) | | | |
| Ready replicas (start to highest) | | | |

Record with it: EC2 instance type, test duration, image tag, date.

Locust runs on the same machine as the cluster and competes with it for CPU. On a small instance, extra pods can stop helping once the whole machine is busy. If the results show that, it is a valid finding to explain in the report.
