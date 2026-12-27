# Deployment commands

A reference. Set these up in order the first time. All commands run in the project folder on the **[AWS EC2 TERMINAL]** unless marked otherwise.

## 1. Build, tag and push images

Jenkins does this automatically. By hand:

```bash
docker login -u YOUR_DOCKERHUB_USERNAME          # paste an access token, not your password
export DOCKERHUB_NAMESPACE=YOUR_DOCKERHUB_USERNAME
IMAGE_TAG=1.0.0 bash scripts/build-images.sh --push
```

This creates `taskflow-frontend`, `taskflow-task-service` and `taskflow-user-service`.

## 2. Start Minikube

```bash
minikube start --driver=docker --container-runtime=containerd --cpus=2 --memory=4500 \
  --ports=30080:30080 --ports=30300:30300
minikube addons enable metrics-server
kubectl get nodes                                 # STATUS should be Ready
```

`--ports` publishes the page (30080) and Grafana (30300) on the EC2 machine. It only takes effect when the cluster is created. The autoscaler needs `metrics-server`.

## 3. Deploy

```bash
export POSTGRES_USER=taskflow
read -rsp 'Database password: ' POSTGRES_PASSWORD && export POSTGRES_PASSWORD
IMAGE_TAG=1.0.0 bash scripts/deploy.sh
unset POSTGRES_PASSWORD
bash scripts/verify-deployment.sh
```

The password is only needed for the first deployment. The last line of a good verification is `All smoke tests passed`.

## 4. Look around

```bash
kubectl -n taskflow get pods,services,hpa,pvc
kubectl -n taskflow logs deployment/task-service --tail=50
kubectl -n taskflow describe pod POD_NAME         # why is a pod not starting?
kubectl -n taskflow get events --sort-by=.lastTimestamp
```

## 5. Demonstrations

`URL` below is the page's address from the EC2 machine:

```bash
URL=http://$(minikube ip):30080
```

**Pod failure.** Terminal 1: `bash scripts/watch-availability.sh $URL`. Terminal 2:

```bash
kubectl -n taskflow get pods -l app=task-service
kubectl -n taskflow delete pod POD_NAME
kubectl -n taskflow get pods -l app=task-service --watch
```

A replacement appears at once. Ctrl+C in terminal 1 prints how many requests failed.

**Rolling update and rollback.** Keep terminal 1 running. Terminal 2:

```bash
IMAGE_TAG=NEW_TAG bash scripts/deploy.sh
kubectl -n taskflow rollout history deployment/task-service
kubectl -n taskflow rollout undo deployment/task-service
```

The `version=` column changes while requests keep succeeding.

**Persistent storage.** Create a task on the page, then:

```bash
kubectl -n taskflow delete pod -l app=postgres
kubectl -n taskflow rollout status deployment/postgres
```

Refresh the page: the task is still there.

**Autoscaling.** See [load-testing.md](load-testing.md).

## 6. Clean up

Nothing is removed unless you ask for it.

```bash
bash scripts/cleanup.sh --app          # TaskFlow in Kubernetes (database files are kept)
bash scripts/cleanup.sh --monitoring   # Prometheus and Grafana
bash scripts/cleanup.sh --docker       # TaskFlow images on this machine
```

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `ImagePullBackOff` | The tag is not on Docker Hub, or the repository is private. Check the image name in `kubectl describe pod` |
| `password authentication failed` in service logs | The Secret differs from the password the database was created with. Restore the old one, or delete the database files (see `scripts/cleanup.sh`) |
| HPA shows `cpu: <unknown>` | Wait a minute. Then check `kubectl top pods -n taskflow` and `minikube addons enable metrics-server` |
| Pod stays `Pending` | Not enough CPU or memory. `kubectl describe pod` names which |
| Page opens on EC2 but not in your browser | The security group does not allow port 30080 from your IP address |
