# Kubernetes

Create a real local `k8s/secrets.yaml` from `k8s/secrets.template.yaml` before
running `kubectl apply -k k8s`. The file is intentionally ignored by Git.

The data import workload is a suspended CronJob so normal deploys can be
reapplied safely. Run it manually when needed:

```sh
kubectl create job -n pickyourpick \
  --from=cronjob/pickyourpick-data-import \
  pickyourpick-data-import-manual
```

Prometheus resources are optional and require Prometheus Operator CRDs:

```sh
kubectl apply -k k8s/observability
```
