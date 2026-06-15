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

Seed or import metadata in a second terminal:

```powershell
docker compose --profile seed up --build data-import
```

For the Kaggle `Dota 2 Matches` dataset by Devin Anzelmo, put CSV files under `backend/data` or mount a data directory and run:

```powershell
docker compose exec backend python import_csv_data.py --data-dir /data/dota
```

The importer looks for `hero_names.csv`, `item_ids.csv`, and `match.csv`, with backward-compatible aliases for `heroes.csv`, `items.csv`, and `matches.csv`. `item_ids.csv` is used only for item ID and item name mapping; it does not provide item price/cost. Item `cost` is nullable in PostgreSQL and is not required by recommendation features.

To enrich nullable item costs from OpenDota constants, run:

```powershell
docker compose exec backend python import_csv_data.py --data-dir /data/dota --enrich-item-costs
```

If hero/item CSV files are absent, the importer seeds demo metadata so the UI can be demonstrated.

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

## ML/SageMaker Local Workflow

This workflow uses the existing local Docker Compose databases and the raw Kaggle files already uploaded to S3.

Data sources:

- S3 raw Kaggle files from `Dota 2 Matches` by Devin Anzelmo:
  - `s3://<bucket>/kaggle/dota/match.csv`
  - `s3://<bucket>/kaggle/dota/players.csv`
  - `s3://<bucket>/kaggle/dota/hero_names.csv`
  - `s3://<bucket>/kaggle/dota/item_ids.csv`
- PostgreSQL: cleaned `heroes` and `items` metadata.
- MongoDB: imported `kaggle_matches_raw` and `kaggle_players_raw`.

Important item metadata rule: Kaggle `item_ids.csv` has item IDs and names only. It does not contain price/cost. Item cost is nullable and is enriched from OpenDota constants when available. The app, fallback recommender, and item model do not require cost.

Enrich local PostgreSQL item costs from OpenDota:

```powershell
docker compose exec backend python -m app.importers.enrich_opendota_metadata
```

Verify item metadata:

```powershell
docker compose exec postgres psql -U pickyourpick_user -d pickyourpick -c "SELECT COUNT(*) FROM items;"
docker compose exec postgres psql -U pickyourpick_user -d pickyourpick -c "SELECT COUNT(*) FROM items WHERE cost IS NOT NULL;"
```

For an existing database where `items.cost` was created as non-nullable, use a production migration such as `ALTER TABLE items ALTER COLUMN cost DROP NOT NULL;`. For a local disposable reset only:

```powershell
docker compose down -v
docker compose up --build
```

Install ML dependencies outside the runtime backend image:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements-ml.txt
```

Preprocess and upload processed datasets to S3:

```powershell
$env:AWS_REGION="eu-central-1"
$env:SAGEMAKER_BUCKET="sagemaker-pickyourpick-611858317917-eu-central-1"
$env:SAGEMAKER_ROLE_ARN="<role-arn>"
$env:SAGEMAKER_PREFIX="pickyourpick"
python -m ml_pipeline.src.preprocess
```

Quick local smoke test without S3 upload:

```powershell
python -m ml_pipeline.src.preprocess --limit-matches 1000 --skip-s3-upload
```

Processed S3 outputs:

- `s3://<bucket>/processed/hero/train.csv`
- `s3://<bucket>/processed/hero/validation.csv`
- `s3://<bucket>/processed/hero/test.csv`
- `s3://<bucket>/processed/item/train.csv`
- `s3://<bucket>/processed/item/validation.csv`
- `s3://<bucket>/processed/item/test.csv`
- `s3://<bucket>/processed/metadata/hero_feature_metadata.json`
- `s3://<bucket>/processed/metadata/item_feature_metadata.json`
- `s3://<bucket>/processed/metadata/feature_metadata.json`

Verify processed S3 data:

```powershell
aws s3 ls s3://sagemaker-pickyourpick-611858317917-eu-central-1/processed/ --recursive
```

Feature format:

- Hero model: one-hot `ally_hero_<hero_id>` and `enemy_hero_<hero_id>`, label first in CSV.
- Item model: one-hot `hero_<hero_id>`, `enemy_hero_<hero_id>`, `current_item_<item_name>`, plus `minute`, `gold`, `gold_per_min`, `xp_per_min`, and minute bucket columns. Item cost is exported as optional metadata only and is excluded from mandatory model features.

The Kaggle `players.csv` data contains final held item columns, not purchase order. The first item model is therefore a common/core item prediction model from final inventory and context, not a true sequential next-item model.

Create/update and start the SageMaker Pipeline:

```powershell
python -m ml_pipeline.src.upsert_pipeline
python -m ml_pipeline.start_pipeline
```

Approve and deploy latest registered models:

```powershell
python -m ml_pipeline.approve_models
python -m ml_pipeline.deploy_models
```

Verify endpoints:

```powershell
aws sagemaker describe-endpoint --endpoint-name pickyourpick-hero-xgboost-endpoint --region eu-central-1
aws sagemaker describe-endpoint --endpoint-name pickyourpick-item-xgboost-endpoint --region eu-central-1
```

The local backend uses boto3 `sagemaker-runtime:InvokeEndpoint` with feature metadata from `s3://<bucket>/processed/metadata/feature_metadata.json`. If SageMaker is unavailable and `ENABLE_LOCAL_RECOMMENDER_FALLBACK=true`, responses use PostgreSQL-backed fallback recommendations and include `source`.

Local backend AWS credential check:

```powershell
docker compose exec backend python -c "import boto3; print(boto3.client('sts').get_caller_identity())"
```

Open `http://localhost:8000/docs` and test recommendation endpoints. SageMaker endpoints cost money while running; delete endpoints after testing if they are no longer needed.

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

PostgreSQL is deployed as one writable primary plus a separate hot-standby replica StatefulSet. Do not scale `statefulset/pickyourpick-postgres` above one replica; that would create independent writable databases, not a PostgreSQL cluster. Scale `statefulset/pickyourpick-postgres-replica` for read-only capacity. For production-grade automatic failover, use a PostgreSQL operator such as CloudNativePG/Zalando or a managed database service.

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
python -m ml_pipeline.src.preprocess
python -m ml_pipeline.src.upsert_pipeline
python -m ml_pipeline.start_pipeline
python -m ml_pipeline.approve_models
python -m ml_pipeline.deploy_models
python -m ml_pipeline.run_retraining
```

`python -m ml_pipeline.run_retraining` runs preprocessing, creates/updates the SageMaker pipeline, and starts execution.
