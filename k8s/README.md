# Kubernetes

`kubectl apply -k k8s` still renders the local overlay. The AWS deployment is
separate under `k8s/overlays/aws`.

## Local

Create a real local `k8s/secrets.yaml` from `k8s/secrets.template.yaml` before
running `kubectl apply -k k8s`. The file is intentionally ignored by Git.

If using the local CloudNativePG PostgreSQL resource, also create
`k8s/postgres-secret.yaml` from `k8s/postgres-secret.template.yaml`.

The local overlay includes `job/pickyourpick-data-import`. Rerun it by deleting
the old Job before applying the overlay again:

```sh
kubectl -n pickyourpick delete job pickyourpick-data-import --ignore-not-found
kubectl apply -k k8s
```

Prometheus resources are optional and require Prometheus Operator CRDs:

```sh
kubectl apply -k k8s/observability
```

## AWS

Create the real secret manually before applying the AWS overlay:

```powershell
kubectl create namespace pickyourpick
kubectl -n pickyourpick create secret generic pickyourpick-secrets `
  --from-literal=POSTGRES_USER="pip_user" `
  --from-literal=POSTGRES_PASSWORD="<rds-password>" `
  --from-literal=MONGO_INITDB_ROOT_USERNAME="pickyourpick_mongo_user" `
  --from-literal=MONGO_INITDB_ROOT_PASSWORD="<mongo-password>" `
  --from-literal=MONGO_USERNAME="pickyourpick_mongo_user" `
  --from-literal=MONGO_PASSWORD="<mongo-password>"
```

Build and push ECR images with the tag used in
`k8s/overlays/aws/kustomization.yaml`, then deploy:

```powershell
kubectl apply -k k8s/overlays/aws
```

To rerun the AWS import Job after deployment:

```powershell
kubectl -n pickyourpick delete job pickyourpick-data-import --ignore-not-found
kubectl apply -f k8s/overlays/aws/data-import-job.yaml
```
