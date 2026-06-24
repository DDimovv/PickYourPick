# PickYourPick - Docker, CI/CD и Kubernetes deployment на Dota 2 recommendation апликација

**Факултет:** Факултет за информатички науки и компјутерско инженерство - ФИНКИ  
**Предмет:** Континуирана интеграција и испорака / КИИИ  
**Проект:** PickYourPick - Docker, CI/CD и Kubernetes deployment на Dota 2 recommendation апликација  
**Студент:** Димитар Димов, 231099  
**Наставници/асистенти:** <внеси наставници/асистенти>  
**Датум:** јуни 2026

http://k8s-pickyour-pickyour-50ac5ab20c-1739502478.eu-central-1.elb.amazonaws.com/

---

## 1. Краток опис на проектот

PickYourPick е Dota 2 recommendation апликација која му помага на корисникот да избере херои и следни предмети според моменталната состојба на натпреварот. Корисникот внесува allied heroes, enemy heroes, моментален hero, current items, gold и game minute, а системот враќа препораки за херои и предмети. Апликацијата е составена од React/Vite frontend, FastAPI backend, PostgreSQL за структурирани податоци, MongoDB за сурови и полу-структурирани Dota/OpenDota/Kaggle податоци, како и ML/MLOps дел со S3 и SageMaker-style training/inference конфигурација. Во моменталната AWS deployment верзија апликацијата работи јавно преку EKS и ALB Ingress, а препораките се служат преку локален PostgreSQL fallback додека SageMaker training quota е во процес на одобрување.

## 2. Архитектура

Системот е поставен како повеќе-сервисна апликација. Frontend делот е React + Vite + TypeScript апликација која во продукција се сервира преку Nginx. Backend делот е Python/FastAPI сервис кој ги изложува REST API endpoints за metadata, health checks и recommendations. PostgreSQL се користи за херои, предмети и структурирани metadata табели, додека MongoDB се користи за recommendation logs и сурови/полу-структурирани податоци. S3 е предвиден за raw Kaggle/OpenDota податоци и processed ML metadata, а SageMaker делот е подготвен за training pipeline и inference endpoints.

Текстуален архитектурен дијаграм:

```text
User Browser
  -> AWS ALB / Kubernetes Ingress
  -> Frontend Service / Nginx / React static files
  -> /api requests
  -> FastAPI Backend Service
  -> PostgreSQL / Amazon RDS
  -> MongoDB StatefulSet
  -> Amazon S3 data bucket
  -> SageMaker endpoints или local fallback recommender
```

Главни компоненти:

- **Frontend service:** React/Vite/TypeScript апликација, build-ната како static files и сервирана преку Nginx.
- **Backend service:** FastAPI апликација која работи со Uvicorn на port 8000 и содржи business logic за recommendation endpoints.
- **PostgreSQL:** релациона база за херои, предмети и структурирани metadata записи; во AWS се користи Amazon RDS PostgreSQL.
- **MongoDB:** документ база за raw/semi-structured податоци и logs; во Kubernetes е дефинирана како StatefulSet.
- **S3:** storage за raw Kaggle/OpenDota dataset и processed ML data.
- **SageMaker:** ML pipeline/inference интеграција е подготвена во кодот, но во моменталната deployment верзија се користи fallback затоа што training quota е се уште блокирачка.
- **ECR/DockerHub:** registry за Docker images. GitHub Actions workflow-от пушта кон DockerHub, а AWS overlay користи ECR images за live EKS deployment.
- **EKS/Kubernetes:** cloud deployment средина за frontend, backend, MongoDB, Jobs/CronJobs и Ingress.
- **AWS Load Balancer Controller / ALB:** ја изложува Kubernetes Ingress конфигурацијата кон интернет.

## 3. Git repository

Апликацијата е поставена во јавен Git repository:

```text
https://github.com/DDimovv/PickYourPick.git
```

Repository-то содржи:

- source code за backend и frontend;
- `backend/Dockerfile` и `frontend/Dockerfile`;
- `docker-compose.yml` за локална orchestration средина;
- GitHub Actions workflow во `.github/workflows/docker-build-push.yml`;
- Kubernetes manifests во `k8s/base`, `k8s/overlays/local`, `k8s/overlays/aws` и `k8s/observability`;
- configuration и secret templates;
- AWS deployment notes во `docs/aws-deployment-plan.md`.

## 4. Dockerization

### Backend Dockerfile

Backend image-от е дефиниран во `backend/Dockerfile`. Тој користи `python:3.11-slim-bookworm` base image за `linux/amd64`, поставува working directory `/app`, копира `requirements.txt` и `requirements-ml.txt`, ги инсталира Python dependencies, го копира backend source code и ја стартува FastAPI апликацијата со:

```text
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Image-от изложува port `8000`. Dockerfile-от сам по себе не креира посебен non-root user, но Kubernetes Deployment-от го стартува backend container-от со `runAsNonRoot: true`, `runAsUser: 10001` и `runAsGroup: 10001`, што ја подобрува runtime security во cluster-от.

### Frontend Dockerfile

Frontend image-от е дефиниран во `frontend/Dockerfile` и е multi-stage build:

1. **Build stage:** користи `node:20-alpine`, извршува `npm ci`, го копира frontend source code-от и прави `npm run build`. Build argument-от `VITE_API_BASE_URL` дозволува во Kubernetes/Docker да се постави API base path како `/api`.
2. **Production stage:** користи `nginx:1.27-alpine`, ги копира build-натите static files во `/usr/share/nginx/html` и ја користи `frontend/nginx.conf` конфигурацијата.

Nginx конфигурацијата сервира React single-page application и proxy-ра `/api/` барања кон backend service:

```text
location /api/ {
    proxy_pass http://backend:8000/;
}
```

Dockerization е корисна затоа што овозможува repeatable builds, иста runtime средина локално и во cloud, полесна CI/CD автоматизација и полесно Kubernetes deployment сценарио.

## 5. Docker Compose orchestration

Локалната orchestration е дефинирана во `docker-compose.yml`. Compose конфигурацијата содржи повеќе сервиси:

- `postgres` - PostgreSQL 16 база со persistent volume `postgres_data`;
- `mongo` - MongoDB 7 база со persistent volume `mongo_data`;
- `backend` - FastAPI backend кој зависи од PostgreSQL и MongoDB health checks;
- `frontend` - Nginx/React frontend кој се изложува на локален port `5173`;
- `seed-demo` profile - job-style service за демо seed на metadata;
- `data-import` profile - job-style service за import од S3/Kaggle data.

Сервисите се поврзани преку bridge network `pickyourpick-network`. Backend сервисот добива environment variables за PostgreSQL, MongoDB, OpenDota, S3, SageMaker и fallback recommender. PostgreSQL и MongoDB имаат health checks за да се осигура дека backend стартува откако базите се подготвени.

Команди за локално стартување:

```powershell
docker compose up --build
docker compose ps
docker compose logs backend
```

Локални URL адреси:

```text
Frontend:     http://localhost:5173
Backend docs: http://localhost:8000/docs
Health:       http://localhost:8000/health
```

За seed на демо податоци може да се користи profile:

```powershell
docker compose --profile seed up --build seed-demo
```

## 6. CI/CD pipeline

CI/CD workflow-от е во `.github/workflows/docker-build-push.yml` и се стартува на:

- `pull_request` кон `main`;
- `push` кон `main`;
- рачно преку `workflow_dispatch`.

Workflow-от има три jobs:

### validate-app

Овој job ја проверува апликацијата:

- поставува Python 3.11;
- инсталира backend dependencies;
- извршува `python -m compileall` за backend source и ML pipeline scripts;
- вчитува FastAPI app за import validation;
- поставува Node 20;
- извршува `npm ci`, `npm run lint` и `npm run build` за frontend.

### validate-kubernetes

Овој job ги проверува infrastructure files:

- `yamllint` за `.github/workflows`, `k8s`, `docker-compose.yml` и `backend/docker-compose.yml`;
- `docker compose config --quiet` за Compose конфигурации;
- `kubeconform` за Kubernetes manifests;
- проверка дека Kubernetes manifests не користат `:latest` image tags.

### build-and-push

Овој job се извршува само за non-pull-request events. Workflow-от се логира во DockerHub, креира 7-character short commit SHA tag, build-нува backend и frontend images и ги push-нува како:

```text
ddimovvv/pickyourpick-backend:latest
ddimovvv/pickyourpick-backend:<short-sha>
ddimovvv/pickyourpick-frontend:latest
ddimovvv/pickyourpick-frontend:<short-sha>
```

Исто така се render-ираат SHA-pinned Kubernetes manifests во `dist/k8s` и се upload-ираат како GitHub Actions artifact. Ова е CI pipeline со подготвени CD/EKS deployment артефакти. Live AWS deployment-от во овој проект дополнително користи ECR repositories и `k8s/overlays/aws` overlay.

## 7. Kubernetes manifests

Kubernetes конфигурацијата е поделена на base и overlays. Base manifests се општи за апликацијата, а overlays ги адаптираат за локално или AWS deployment сценарио.

### `k8s/base/namespace.yml`

Креира посебен namespace:

```text
pickyourpick
```

Ова ја изолира апликацијата од други workload-и во cluster-от и го олеснува управувањето со pods, services, secrets и logs.

### `k8s/base/configmap.yml`

Содржи non-sensitive configuration:

- app name/version/debug;
- PostgreSQL host/port/database;
- MongoDB host/port/database;
- OpenDota base URL;
- AWS region;
- S3/SageMaker bucket и prefixes;
- SageMaker endpoint/model package group имиња;
- `ENABLE_LOCAL_RECOMMENDER_FALLBACK=true`.

### `k8s/secrets.template.yaml` и `k8s/overlays/aws/secrets.template.yaml`

Овие files се templates за sensitive values како database users/passwords, MongoDB root credentials и други secrets. Реалните `secrets.yaml` files не треба да се commit-уваат во јавен repository. Во live deployment-от Kubernetes Secret `pickyourpick-secrets` се користи од backend, MongoDB и jobs.

### `k8s/base/backend-deployment.yml`

Дефинира FastAPI backend Deployment:

- `replicas: 2` во base, а AWS overlay го намалува на 1 replica за помал cloud cost;
- image `ddimovvv/pickyourpick-backend:52ed8a3` во base;
- environment variables од ConfigMap и Secret;
- readiness probe на `/ready`;
- liveness probe на `/health`;
- resource requests/limits;
- security context со non-root user и dropped Linux capabilities.

### `k8s/base/backend-service.yaml` и `backend-alias-service.yaml`

`pickyourpick-backend` е ClusterIP Service кој го изложува backend на port `8000` внатре во cluster-от. `backend-alias-service.yaml` додава и Service со име `backend`, затоа што Nginx конфигурацијата во frontend очекува upstream DNS име `backend:8000`.

### `k8s/base/frontend-deployment.yaml`

Дефинира frontend Deployment со Nginx image:

- `replicas: 1`;
- container port `80`;
- readiness/liveness probes на `/`;
- resource requests/limits.

### `k8s/base/frontend-service.yaml`

ClusterIP Service кој го изложува frontend на port `80` внатре во cluster-от.

### `k8s/overlays/aws/ingress.yaml`

AWS overlay додава Kubernetes Ingress со `ingressClassName: alb` и ALB annotations:

```text
alb.ingress.kubernetes.io/scheme: internet-facing
alb.ingress.kubernetes.io/target-type: ip
alb.ingress.kubernetes.io/listen-ports: [{"HTTP":80}]
```

Routing правилата се:

- `/api` -> `pickyourpick-backend:8000`;
- `/` -> `pickyourpick-frontend:80`.

Live public URL:

```text
http://k8s-pickyour-pickyour-50ac5ab20c-1739502478.eu-central-1.elb.amazonaws.com
```

### `k8s/base/mongo-statefulset.yaml`

MongoDB е дефиниран како StatefulSet затоа што база на податоци има потреба од стабилен identity и persistent storage. File-от содржи:

- headless Service `pickyourpick-mongo`;
- StatefulSet `pickyourpick-mongo`;
- MongoDB image `mongo:7`;
- credentials од Kubernetes Secret;
- readiness/liveness probes преку `mongosh`;
- PVC template `mongo-storage`.

AWS overlay додава `storageClassName: gp3` и ја зголемува storage request вредноста на `20Gi`.

### PostgreSQL manifests

Во `k8s/overlays/local` постојат две PostgreSQL опции:

- `postgres-cluster.yaml` - CloudNativePG `Cluster` resource за локално/demo Kubernetes сценарио;
- `postgres-statefulset.yaml` - PostgreSQL StatefulSet file, присутен како алтернативна локална/demo опција.

Live AWS deployment-от не користи PostgreSQL pod во Kubernetes, туку Amazon RDS PostgreSQL. Затоа AWS overlay го patch-ува `POSTGRES_HOST` кон RDS endpoint:

```text
pickyourpick-postgres.c34yo220y4bc.eu-central-1.rds.amazonaws.com
```

### Jobs и CronJobs

`k8s/overlays/aws/data-import-job.yaml` дефинира one-time Kubernetes Job за import од S3/Kaggle data во базите. Job-от користи backend image, ConfigMap и Secrets и ја стартува командата `python import_csv_data.py --source s3`.

`k8s/base/opendota-cronjob.yml` дефинира scheduled job за OpenDota updates секој ден во 03:00:

```text
0 3 * * *
```

`k8s/base/sagemaker-retrain-cronjob.yml` дефинира weekly retraining/integration job за SageMaker:

```text
0 4 * * 0
```

Во коментар е наведено дека image-от мора да ги содржи ML dependencies од `requirements-ml.txt`; во построга продукциска поставка би било подобро да има посебен ML image.

### Observability

Во `k8s/observability` има:

- `backend-servicemonitor.yaml` - Prometheus ServiceMonitor за scrape на `/metrics`;
- `backend-alerts.yaml` - PrometheusRule за backend down и high 5xx error rate alerts.

## 8. AWS deployment

### Amazon EKS

Апликацијата е deploy-ната во Amazon EKS cluster:

```text
Cluster: pickyourpick
Region:  eu-central-1
```

Current node groups:

```text
app-workers   ACTIVE   t3.medium   desired 2
ng-695bc304   ACTIVE   t3.small    desired 1
```

Namespace-от `pickyourpick` содржи backend, frontend, MongoDB и scheduled job pods. Пример од live cluster:

```text
pickyourpick-backend-65c956b857-q7nmb    1/1 Running
pickyourpick-frontend-7d574bfbb8-k5tv2   1/1 Running
pickyourpick-mongo-0                     1/1 Running
```

### Amazon ECR

ECR repositories за AWS deployment:

```text
611858317917.dkr.ecr.eu-central-1.amazonaws.com/pickyourpick-backend
611858317917.dkr.ecr.eu-central-1.amazonaws.com/pickyourpick-frontend
```

Live deployment image tags:

```text
Backend:  jsonfix-20260619-3
Frontend: jsonfix-20260619-2
```

### Amazon RDS PostgreSQL

Во AWS deployment-от PostgreSQL е managed преку Amazon RDS. RDS мора да биде во ист VPC како EKS cluster-от или да има коректно поврзување преку networking. Security Group за RDS мора да дозволи TCP 5432 од EKS worker node security group. Во live конфигурацијата backend се поврзува кон:

```text
pickyourpick-postgres.c34yo220y4bc.eu-central-1.rds.amazonaws.com
```

### MongoDB / DocumentDB limitation

AWS-native опција за Mongo-compatible база би била Amazon DocumentDB. Во овој проект DocumentDB не беше практично користен поради account/availability/cost ограничувања. Затоа за демонстрација и за исполнување на StatefulSet/database барањето се користи MongoDB StatefulSet во EKS. Ова е чесна и доволна Kubernetes демонстрација за stateful database workload.

### Amazon S3

S3 bucket-от се користи за raw Kaggle/OpenDota податоци и processed ML data:

```text
sagemaker-pickyourpick-611858317917-eu-central-1
```

S3 prefix-ите се користат во ConfigMap и data import jobs, на пример:

```text
kaggle/dota
pickyourpick
```

### Amazon SageMaker

Backend кодот има конфигурација за SageMaker endpoints:

```text
pickyourpick-hero-xgboost-endpoint
pickyourpick-item-xgboost-endpoint
```

Има и ML pipeline scripts во `backend/ml_pipeline`. Моменталната live апликација користи `ENABLE_LOCAL_RECOMMENDER_FALLBACK=true` затоа што SageMaker training quota за account-от во `eu-central-1` се уште не е одобрена. Кога quota ќе биде одобрена, следниот чекор е да се изврши SageMaker pipeline, да се deploy-нат endpoints и да се поправи IAM role/IRSA пристапот за backend service account.

### AWS Load Balancer Controller / ALB

AWS Load Balancer Controller го reconcile-ира Kubernetes Ingress-от и креира Application Load Balancer. Live Ingress:

```text
pickyourpick-ingress   alb   k8s-pickyour-pickyour-50ac5ab20c-1739502478.eu-central-1.elb.amazonaws.com   80
```

### Security

Проектот ги користи следните security практики:

- ConfigMaps за non-sensitive configuration;
- Kubernetes Secrets за passwords и credentials;
- template files за secrets, наместо hardcoded production values;
- non-root backend runtime во Kubernetes;
- readiness/liveness probes;
- AWS IAM/service account annotations во AWS overlay.

Ограничување: во моменталниот AWS account не постојат IAM roles `pickyourpick-eks-backend-role` и `pickyourpick-eks-data-jobs-role`, и затоа IRSA пристапот кон S3/SageMaker треба дополнително да се поправи пред целосна ML интеграција.

## 9. Команди и демонстрација

### Docker Compose

```powershell
docker compose up --build
docker compose ps
docker compose logs backend
docker compose --profile seed up --build seed-demo
docker compose --profile import up --build data-import
```

### Kubernetes / EKS

```powershell
kubectl get nodes
kubectl get pods -n pickyourpick
kubectl get svc -n pickyourpick
kubectl get ingress -n pickyourpick
kubectl logs -n pickyourpick -l app=pickyourpick-backend
kubectl port-forward service/pickyourpick-frontend 5173:80 -n pickyourpick
kubectl port-forward service/pickyourpick-backend 8000:8000 -n pickyourpick
```

Пример live output за services:

```text
backend                 ClusterIP   10.100.186.218   <none>   8000/TCP
pickyourpick-backend    ClusterIP   10.100.102.154   <none>   8000/TCP
pickyourpick-frontend   ClusterIP   10.100.109.76    <none>   80/TCP
pickyourpick-mongo      ClusterIP   None             <none>   27017/TCP
```

### ECR

```powershell
aws ecr describe-repositories --region eu-central-1
aws ecr describe-images --repository-name pickyourpick-backend --region eu-central-1
aws ecr describe-images --repository-name pickyourpick-frontend --region eu-central-1
```

### EKS

```powershell
eksctl get cluster --region eu-central-1
eksctl get nodegroup --cluster pickyourpick --region eu-central-1
```

### RDS connectivity test

```powershell
kubectl -n pickyourpick run pgcheck --rm -i --restart=Never --image=postgres:16 -- `
  pg_isready -h <rds-endpoint> -p 5432 -d pickyourpick -U pickyourpick_user -t 5
```

### Public URL

```text
http://k8s-pickyour-pickyour-50ac5ab20c-1739502478.eu-central-1.elb.amazonaws.com
```

Слика: почетен екран на PickYourPick апликацијата.  
Слика: Kubernetes pods во namespace `pickyourpick`.  
Слика: Kubernetes Ingress со ALB hostname.  
Слика: GitHub Actions build-and-push workflow run.  
Слика: ECR repositories за backend и frontend images.

## 10. Како се исполнети барањата

| Барање | Имплементација |
|---|---|
| Public Git repository | `https://github.com/DDimovv/PickYourPick.git` со source code, Docker, Compose, CI и Kubernetes manifests |
| Dockerized application | `backend/Dockerfile` и `frontend/Dockerfile` |
| Docker Compose orchestration | `docker-compose.yml` со frontend, backend, PostgreSQL, MongoDB, seed и import profiles |
| CI/CD pipeline | GitHub Actions workflow валидира backend/frontend/Kubernetes, build-нува и push-нува Docker images кон DockerHub |
| Registry images | DockerHub workflow images и ECR repositories за AWS deployment |
| Kubernetes namespace | `namespace.yml` креира `pickyourpick` namespace |
| Deployment + ConfigMaps/Secrets | Backend и frontend deployments користат ConfigMap/Secret; backend има probes и security context |
| Service | Services за backend, frontend и MongoDB |
| Ingress | AWS overlay Ingress со ALB routing `/api` кон backend и `/` кон frontend |
| StatefulSet/database | MongoDB StatefulSet; локални PostgreSQL Kubernetes manifests; AWS користи RDS PostgreSQL |
| Jobs/CronJobs | Data import Job, OpenDota CronJob и SageMaker retraining CronJob |
| Observability | ServiceMonitor и PrometheusRule manifests |
| AWS deployment | EKS cluster, ECR images, RDS PostgreSQL, MongoDB StatefulSet, S3, ALB Ingress |
| Demonstration | `kubectl get pods/svc/ingress`, ECR commands, public ALB URL и screenshots/placeholders |

## 11. Ограничувања и идни подобрувања

Проектот е функционално deploy-нат и јавно достапен, но постојат неколку реални ограничувања:

- SageMaker training quota во `eu-central-1` се уште не е одобрена, па ML endpoints не се активни.
- Backend моментално враќа препораки преку local PostgreSQL fallback.
- AWS IRSA roles наведени во overlay-от треба да се креираат или да се поправи trust policy за S3/SageMaker пристап.
- `data-import-job.yaml` во AWS overlay користи конкретен ECR image tag и треба да се синхронизира со најновиот production backend tag.
- GitHub Actions workflow пушта images кон DockerHub; ECR deployment делот е подготвен преку AWS overlay и мануелни deployment чекори.
- За production setup би било добро ML retraining job-от да користи посебен ML image наместо истиот backend image.

## 12. Заклучок

PickYourPick демонстрира целосен DevOps lifecycle за повеќе-сервисна web апликација: containerization со Docker, локална orchestration со Docker Compose, CI pipeline со GitHub Actions, Kubernetes manifests со ConfigMaps, Secrets, Deployments, Services, Ingress, StatefulSet, Jobs и CronJobs, како и AWS cloud deployment преку EKS, ECR, RDS, S3 и ALB. Проектот користи професионални концепти како immutable image tags, separate namespace, health probes, resource limits, persistent volumes, public ingress routing и cloud managed services. Иако SageMaker делот е ограничен од AWS quota, апликацијата е deploy-ната и работи јавно со fallback recommendation логика, што овозможува демонстрација на инфраструктурата и апликацискиот flow.

## 13. Линкови

- GitHub repository: `https://github.com/DDimovv/PickYourPick.git`
- ECR backend image: `611858317917.dkr.ecr.eu-central-1.amazonaws.com/pickyourpick-backend`
- ECR frontend image: `611858317917.dkr.ecr.eu-central-1.amazonaws.com/pickyourpick-frontend`
- DockerHub backend image: `ddimovvv/pickyourpick-backend`
- DockerHub frontend image: `ddimovvv/pickyourpick-frontend`
- Public ALB/Ingress URL: `http://k8s-pickyour-pickyour-50ac5ab20c-1739502478.eu-central-1.elb.amazonaws.com`
- Screenshots: <внеси screenshots од апликација, Kubernetes pods/services/ingress, GitHub Actions и ECR ако се бараат>
