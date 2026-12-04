# Test-cluster setup

The initial manifests cover the gateway, M11, PVC-backed Postgres and a PVC-backed snapshot index. Install a NetworkPolicy-capable CNI, an ingress controller in the ingress-nginx namespace, a default StorageClass and Metrics Server. Use a test cluster where both KB rollout pods can mount the ReadWriteOnce volume on the same node. The resource limits are initial estimates pending measurement with kubectl top.

Before running delivery, apply k8s/namespace.yaml. Provision the verdictai-postgres Secret in the idea-validator namespace with a password key. Configure the cluster to pull the release images from the test registry. Configure a containerized Jenkins agent with Docker and kubectl and register the verdictai-registry and verdictai-test-kubeconfig credentials. Use a multibranch pipeline that includes main and dev. The delivery stage renders commit-tagged images and a commit-specific rules ConfigMap, waits for rolling updates and checks service readiness. It attempts to restore the preceding deployments if post-apply verification fails.

From another configured shell, the deployment script takes REGISTRY and IMAGE_SHA. Push gateway, verdict and kb images for that full commit SHA before invoking it.

```sh
sh scripts/deploy-test.sh
kubectl -n idea-validator get pods
kubectl -n idea-validator rollout status deployment/gateway
kubectl -n idea-validator top pods
```

Private registries may require an image pull Secret attached to the namespace service account. The ingress currently accepts the test-cluster endpoint and needs a host and TLS configuration before exposure beyond an isolated cluster.

The verification run must record actual rollout, rollback and policy results. M5 and the full evaluation Job are later milestones. The current nightly Jenkins stage runs the existing Python tests.
