# PickYourPick

PickYourPick is a Dota 2 recommendation system with a React TypeScript frontend, a FastAPI backend, PostgreSQL metadata storage, MongoDB raw/update/log storage, and SageMaker/XGBoost MLOps scripts.

## Repository Layout

- `frontend/` - React + TypeScript + Vite app served by nginx in Docker.
- `backend/` - FastAPI API, database models, importers, OpenDota updater, and SageMaker integration.
- `backend/ml_pipeline/` - SageMaker preprocessing, evaluation, pipeline creation, approval, deployment, and retraining scripts.
- `k8s/` - Kubernetes namespace, config, secrets template, deployments, services, ingress, StatefulSets, jobs, CronJobs, and monitoring manifests.
- `.github/workflows/docker-build-push.yml` - GitHub Actions pipeline that validates, builds, tags, and pushes Docker images.
- `docker-compose.yml` - Local full-stack orchestration.

## Local Docker Compose Demo

The root Compose file starts:

- frontend: `http://localhost:5173`
- backend: `http://localhost:8000`
- PostgreSQL: `localhost:5432`
- MongoDB: `localhost:27017`

Backend health endpoints:

- `GET /health` - process liveness.
- `GET /ready` - readiness check for PostgreSQL and MongoDB connectivity.

Run the stack:

```powershell
docker compose up --build
```

Seed metadata in a second terminal:

```powershell
docker compose --profile seed up --build data-import
```

If `backend/data/heroes.csv`, `backend/data/items.csv`, or `backend/data/matches.csv` exist, the importer uses them. If hero/item CSV files are absent, the importer seeds demo metadata so the UI can be demonstrated.

If you previously started MongoDB without auth, reset the old local volumes before using the new authenticated setup:

```powershell
docker compose down -v
docker compose up --build
```

## Backend Commands

```powershell
cd backend
pip install -r requirements.txt
$env:PICKYOURPICK_DEBUG = "true"
python -m compileall app ml_pipeline import_csv_data.py run_daily_update.py seed_demo_data.py
python -c "from app.main import app; print(app.title)"
python seed_demo_data.py
uvicorn app.main:app --reload
```

## Frontend Commands

```powershell
cd frontend
npm ci
npm run lint
npm run build
npm run dev
```

For local Vite development, the frontend defaults to `http://127.0.0.1:8000`. Docker and Kubernetes builds use `VITE_API_BASE_URL=/api` and route API requests through nginx or ingress.

## Kubernetes Demo

Create a real secret from the template:

```powershell
Copy-Item k8s/secrets.template.yaml k8s/secrets.yaml
# Edit k8s/secrets.yaml and replace CHANGE_ME values.
```

For the cleanest deployment, use the SHA-pinned Kubernetes artifact from the successful GitHub Actions run. The artifact is named `pickyourpick-k8s-<short-sha>` and contains the same manifests with backend/frontend image tags replaced by the pushed short SHA tag.

Apply the manifests:

```powershell
kubectl apply -f k8s/namespace.yml
kubectl apply -f k8s/secrets.yaml
kubectl apply -k .\pickyourpick-k8s-<short-sha>\
```

The checked-in `k8s/` manifests use `sha-placeholder` to prevent accidental `latest` deployments. The CI workflow renders the deployable SHA-pinned copy after the Docker images are pushed.

The `k8s/kustomization.yaml` base excludes `secrets.template.yaml`; create and apply `k8s/secrets.yaml` first as shown above. The Prometheus `ServiceMonitor` and `PrometheusRule` manifests are optional and require Prometheus Operator CRDs:

```powershell
kubectl apply -f k8s/backend-servicemonitor.yaml
kubectl apply -f k8s/backend-alerts.yaml
```

Check the namespace:

```powershell
kubectl -n pickyourpick get pods,svc,ingress,pvc,jobs,cronjobs
kubectl -n pickyourpick logs deploy/pickyourpick-backend
kubectl -n pickyourpick logs job/pickyourpick-data-import
```

For a local ingress demo, point `pickyourpick.local` to your cluster ingress address, then open:

```text
http://pickyourpick.local
http://pickyourpick.local/api/health
```

The base manifests use `latest` for a simple university demo. For reproducible deployments, patch the image tags to a short commit SHA pushed by GitHub Actions:

```powershell
kubectl -n pickyourpick set image deployment/pickyourpick-backend backend=ddimovvv/pickyourpick-backend:<short-sha>
kubectl -n pickyourpick set image deployment/pickyourpick-frontend frontend=ddimovvv/pickyourpick-frontend:<short-sha>
```

## CI/CD

The GitHub Actions workflow runs on pushes to `main` and manual dispatch. It:

1. Installs backend dependencies.
2. Compiles/import-checks backend code.
3. Runs frontend lint and production build.
4. Lints YAML files.
5. Validates Docker Compose files.
6. Validates Kubernetes manifests with kubeconform.
7. Builds backend and frontend Docker images.
8. Pushes `latest` and short commit SHA tags to DockerHub.
9. Publishes a SHA-pinned Kubernetes manifest artifact.

Pull requests run validation only. Pushes to `main` and manual runs also publish Docker images.

Required repository secrets:

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

## SageMaker Workflow

Useful commands from `backend/`:

```powershell
python -m ml_pipeline.src.export_source_data
python -m ml_pipeline.src.upsert_pipeline
python -m ml_pipeline.start_pipeline
python -m ml_pipeline.approve_models
python -m ml_pipeline.deploy_models
python -m ml_pipeline.run_retraining
```

The Kubernetes retraining CronJob runs `python -m ml_pipeline.run_retraining`, which exports source data, creates/updates the SageMaker pipeline, and starts execution.
