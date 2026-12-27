# TaskFlow

A small task management application built as three microservices, with an automated pipeline that tests it, publishes it and deploys it to Kubernetes.

University project: CSC336 Parallel and Distributed Computing (DevOps), COMSATS University Islamabad.

| Part | Technology | Responsibility |
|---|---|---|
| `frontend` | HTML, CSS, JavaScript, Nginx | The web page. Forwards API calls to the services |
| `task-service` | Python, FastAPI | Tasks and statistics. Checks assignees with User Service |
| `user-service` | Python, FastAPI | Users |
| `database` | PostgreSQL 17 | One schema per service |

## Run it locally

You need Docker Desktop (Windows) or Docker with Compose (Linux).

**[WINDOWS POWERSHELL]** in the project folder:

```powershell
Copy-Item .env.example .env      # first time only; edit the password if you like
docker compose up --build -d
docker compose ps                # all four services should become "healthy"
```

Open <http://localhost:8080>. API documentation: <http://localhost:8080/api/tasks/docs> and <http://localhost:8080/api/users/docs>.

```powershell
docker compose logs -f task-service   # follow one service's log (Ctrl+C to stop)
docker compose down                   # stop; data is kept
docker compose down -v                # stop and DELETE the database
```

PostgreSQL reads the password only when it first creates the database. If you change `POSTGRES_PASSWORD` later, run `docker compose down -v` first.

## Run the tests

Unit tests use an in-memory database, so nothing else has to be running. **[WINDOWS POWERSHELL]**

```powershell
docker run --rm -v "${PWD}/task-service:/src" -w /src python:3.12-slim sh -c "pip install -q -r requirements-dev.txt && pytest -v"
docker run --rm -v "${PWD}/user-service:/src" -w /src python:3.12-slim sh -c "pip install -q -r requirements-dev.txt && pytest -v"
```

Browser tests, with TaskFlow running and Google Chrome and Python installed:

```powershell
pip install -r tests/functional/requirements.txt
pytest tests/functional -v
```

Failed browser tests save a screenshot in `reports/screenshots`.

## Documentation

| File | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Structure, request flow, API list, design decisions |
| [docs/deployment-commands.md](docs/deployment-commands.md) | Every build, deploy, demonstration and cleanup command |
| [docs/jenkins-configuration.md](docs/jenkins-configuration.md) | Plugins, credentials and pipeline stages |
| [docs/monitoring.md](docs/monitoring.md) | Prometheus and Grafana |
| [docs/load-testing.md](docs/load-testing.md) | Locust profiles and the comparison template |

## Project structure

```
frontend/ task-service/ user-service/   one folder and Dockerfile per microservice
database/init.sql                       tables, indexes, sample users
tests/functional/                       Selenium tests
kubernetes/                             manifests, by component
monitoring/                             Prometheus configuration, Grafana dashboard
load-testing/                           Locust workload and result comparison
scripts/                                build, deploy, verify, load-test, clean up
Jenkinsfile  docker-compose.yml  .env.example
```

No password or token belongs in this repository. `.env` is ignored by Git.
