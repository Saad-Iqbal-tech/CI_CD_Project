# Architecture

```mermaid
flowchart LR
  B[Browser] -->|port 80| F[Frontend<br>Nginx]
  F -->|/api/tasks| T[Task Service<br>port 8001]
  F -->|/api/users| U[User Service<br>port 8002]
  T -->|GET /api/users/id| U
  T -->|schema taskflow_tasks| D[(PostgreSQL)]
  U -->|schema taskflow_users| D
```

## Creating a task

1. The page sends `POST /api/tasks` to Nginx, which forwards it to Task Service.
2. Task Service asks User Service for the assigned user over REST.
3. If the user exists, Task Service stores the task in PostgreSQL and returns it.
4. If not, it returns `422`. If User Service cannot be reached, it returns `503`. Nothing is stored in either case.

Tasks with nobody assigned do not need User Service, so they still work when it is down.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/tasks` | List tasks. Optional `status`, `assigned_user_id`, `limit` |
| `POST /api/tasks` | Create a task |
| `GET`, `PUT`, `DELETE /api/tasks/{id}` | Read, replace, delete a task |
| `PATCH /api/tasks/{id}/status` | Change only the status |
| `GET /api/tasks/stats` | Totals, overdue count, completion percentage |
| `GET`, `POST /api/users` | List, create users |
| `GET`, `PUT`, `DELETE /api/users/{id}` | Read, replace, delete a user |

Each FastAPI service also has these paths, which the frontend does not expose:

| Path | Purpose |
|---|---|
| `/health` | Is the process alive? Kubernetes restarts the container if not |
| `/ready` | Can it reach the database? Kubernetes stops sending traffic if not |
| `/metrics` | Request counts, durations and status codes for Prometheus |

## Kubernetes

| Component | Replicas | Exposure |
|---|---|---|
| frontend | 2 | NodePort 30080 |
| task-service | 2 to 5 (autoscaler, 60% CPU) | Inside the cluster |
| user-service | 1 | Inside the cluster |
| postgres | 1 | Inside the cluster, 2 GiB PersistentVolume |

## Design decisions

- **One database, two schemas.** Each service only touches its own schema. A task's user is checked through the API, not with a foreign key, because the data belongs to another service.
- **Deleting a user keeps their tasks.** The page shows them as assigned to a removed user.
- **Liveness and readiness differ.** If the database goes down, pods stop receiving traffic but are not restarted, since restarting them would not help.
- **Rolling updates never reduce capacity.** `maxUnavailable: 0` means a new pod must be ready before an old one stops.
- **PostgreSQL takes a file lock.** When its pod is deleted, Kubernetes starts the replacement before the old one has finished. The lock stops two servers from using the same files.
- **The page footer and the `X-Served-By` and `X-App-Version` headers** show which pod and version answered, which makes load balancing and rolling updates visible.

## Known limits

- One PostgreSQL pod: the application is unavailable for the seconds it takes to restart.
- One Minikube node: this demonstrates pod recovery, not recovery from losing a machine.
- No login. Anyone who can open the page can change data, so restrict access with the security group.
