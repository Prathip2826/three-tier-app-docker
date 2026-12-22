# Three-Tier Task Tracker on Docker

A containerised three-tier web application: **Nginx** (web tier) → **Flask + Gunicorn** (application tier) → **PostgreSQL** (data tier), orchestrated with **Docker Compose**.

The focus of this project is the container setup: small and secure images, service health checks, network isolation and persistent data.

[![CI](https://github.com/Prathip2826/three-tier-app-docker/actions/workflows/ci.yml/badge.svg)](https://github.com/Prathip2826/three-tier-app-docker/actions/workflows/ci.yml)
[![CI](https://github.com/Prathip2826/three-tier-app-docker/actions/workflows/ci.yml/badge.svg)](https://github.com/Prathip2826/three-tier-app-docker/actions/workflows/ci.yml)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Compose](https://img.shields.io/badge/Docker%20Compose-2496ED?logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

---

## Architecture

```
                 ┌───────────────────────── Docker host ─────────────────────────┐
                 │                                                                │
  Browser ──:8080──▶  nginx  ──/api/──▶  backend (Gunicorn + Flask)  ──▶  db (Postgres)
                 │   (static UI,          2 workers, non-root           volume: pgdata
                 │    reverse proxy)                                                │
                 │   └──── frontend-net ────┘└──────── backend-net (internal) ─────┘│
                 └────────────────────────────────────────────────────────────────┘
```

| Tier | Service | Image | Role |
|------|---------|-------|------|
| Web | `nginx` | `nginx:1.27-alpine` | Serves the UI, proxies `/api/*` to the backend |
| Application | `backend` | Custom, multi-stage | REST API for tasks, served by Gunicorn |
| Data | `db` | `postgres:16-alpine` | Stores tasks in a named volume |

---

## Quick Start

```bash
git clone https://github.com/Prathip2826/three-tier-app-docker.git
cd three-tier-app-docker
cp .env.example .env          # set your own POSTGRES_PASSWORD
docker compose up -d --build
docker compose ps             # all three services should show (healthy)
```

Open **http://localhost:8080**

```bash
docker compose logs -f backend   # follow API logs
docker compose down              # stop (data is kept in the volume)
docker compose down -v           # stop and delete the data volume
```

---

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | App and database status (used by the health check) |
| GET | `/api/tasks` | List tasks |
| POST | `/api/tasks` | Create a task: `{"title": "..."}` |
| PATCH | `/api/tasks/<id>` | Toggle done / not done |
| DELETE | `/api/tasks/<id>` | Delete a task |

```bash
curl localhost:8080/api/health
curl -X POST localhost:8080/api/tasks -H "Content-Type: application/json" -d '{"title":"Deploy to AWS"}'
```

---

## Design Decisions

**Multi-stage Dockerfile.** Dependencies are installed in a builder stage and only the installed packages are copied into a clean `python:3.12-slim` runtime. Build tools and pip cache never reach the final image.

**Layer ordering for caching.** `requirements.txt` is copied and installed before the source code, so code changes rebuild only the last layer.

**Non-root container.** The backend runs as `appuser` (UID 10001). If the app is compromised, the attacker does not get root inside the container.

**Gunicorn instead of the Flask dev server.** The Flask built-in server is single-threaded and not meant for production. Gunicorn runs 2 worker processes.

**Exec-form `CMD`.** `CMD ["gunicorn", ...]` lets Gunicorn receive `SIGTERM` directly, so `docker stop` shuts it down gracefully instead of force-killing after 10 seconds.

**Health checks and startup order.** Postgres is checked with `pg_isready`, the backend with `/api/health` (which also queries the DB), and Nginx with its own endpoint. `depends_on: condition: service_healthy` makes each tier wait for the one below it, so the app never starts against a database that is not ready.

**Network isolation.** Two networks: `frontend-net` (nginx ↔ backend) and `backend-net` (backend ↔ db, marked `internal`). Nginx cannot reach the database, and the database has no route outside Docker. Only Nginx publishes a port.

**Persistent data.** Postgres data lives in the named volume `pgdata`, so containers can be recreated without losing data. `db/init.sql` creates the schema on first start.

**Configuration through environment.** Credentials come from `.env` (git-ignored); `.env.example` documents the required variables.

**Resource limit.** The backend is limited to 256 MB of memory to protect the host from a runaway process.

---

## Results

| Metric | Value |
|--------|-------|
| Backend image size (multi-stage, slim) | 206 MB (50.5 MB compressed) |
| Same app on full `python:3.12`, single stage | 1.68 GB (434 MB compressed) |
| Rebuild after a code change (cached deps) | ~5 s (pip layer cached) |

---

## Verification

```bash
# 1. All services healthy
docker compose ps

# 2. Backend runs as non-root
docker compose exec backend whoami                 # appuser

# 3. Database is not reachable from the web tier
docker compose exec nginx ping -c 1 db             # fails: bad address 'db'

# 4. Data survives container recreation
docker compose down && docker compose up -d
curl localhost:8080/api/tasks                      # tasks still there

# 5. Self-recovery: crash the app process, Docker restarts it
docker compose exec backend python -c "import os,signal; os.kill(1, signal.SIGTERM)"
sleep 10 && docker compose ps                     # backend is back (restart policy)

# 6. Image vulnerability scan
trivy image prathip2826/three-tier-backend:v1.0.0
```

---
## CI Pipeline

Every pull request and every push to `main` runs a GitHub Actions workflow ([`ci.yml`](.github/workflows/ci.yml)) on a fresh Ubuntu runner:

| Job | What it does |
|-----|--------------|
| Build backend image | Builds the multi-stage backend image |
| Compose smoke test | Starts the full stack with `docker compose up --wait`, then calls `/api/health` and `/api/tasks` through Nginx. Shows container logs if anything fails and always tears the stack down |

The smoke test reuses the services' own health checks, so the pipeline passes only if all three tiers come up healthy.

![CI runs](docs/screenshots/05-ci-pr-checks.png)

---
## Docker Hub

```bash
docker login
docker compose build
docker compose push backend
```
Image: `docker.io/prathip2826/three-tier-backend:v1.0.0`

---

## Screenshots

| | |
|---|---|
| ![Services healthy](docs/screenshots/01-compose-ps.png) | ![App UI](docs/screenshots/02-app-ui.png) |
| `docker compose ps`: all services healthy | Task tracker UI through Nginx |
| ![Image size](docs/screenshots/03-image-size.png) | ![Network isolation](docs/screenshots/04-network-isolation.png) |
| Image size comparison | Nginx cannot reach the database |

---

## Project Structure

```
three-tier-app-docker/
├── compose.yaml
├── .env.example
├── backend/
│   ├── Dockerfile          # multi-stage, non-root, healthcheck
│   ├── .dockerignore
│   ├── requirements.txt
│   ├── wsgi.py
│   └── app/
│       ├── __init__.py     # app factory
│       ├── db.py           # connection pool
│       └── routes.py       # REST endpoints
├── nginx/
│   ├── nginx.conf          # static files + reverse proxy
│   └── html/index.html     # minimal UI
├── db/
│   └── init.sql            # schema and seed data
└── docs/screenshots/
```

---

## What's Next
- CI pipeline with GitHub Actions: build, scan with Trivy, push to Docker Hub on every tag
- Deploy to AWS EC2
- Move to Kubernetes
