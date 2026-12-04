# Test-cluster setup

The manifests deploy the gateway, profile service, durable workflow worker, scoring and critic services, analyst and ideation services, scouts and tool layer, PostgreSQL, Redis and a PVC-backed trace store. PostgreSQL keeps application state, the evidence corpus and the sparse chunk vectors on its persistent volume. The ingestion cursor retains its separate volume. Install a NetworkPolicy-capable CNI, an ingress controller in the ingress-nginx namespace, a default StorageClass and Metrics Server. Use a test cluster where rollout pods sharing a ReadWriteOnce volume can run on the same node. The resource limits are initial estimates pending measurement with kubectl top.

Before running delivery, apply k8s/namespace.yaml. Provision the verdictai-postgres Secret in the idea-validator namespace with a password key. Configure the cluster to pull the release images from the test registry. Configure a containerized Jenkins agent with Python 3, Docker and kubectl. Register the verdictai-registry and verdictai-test-kubeconfig credentials and install the Lockable Resources plugin for the shared test-cluster lock. Use a multibranch pipeline that includes main and dev with SCM polling. The delivery stage renders commit-tagged images and a commit-specific rules ConfigMap, waits for rolling updates, runs the HTTP smoke flow and starts the evaluation Job. It attempts to restore the preceding deployment revisions if post-apply verification fails.

From another configured shell, the deployment script takes REGISTRY and IMAGE_SHA. Build and push the images in config/images.json for that full commit SHA before invoking it.

```sh
sh scripts/deploy-test.sh
kubectl -n idea-validator get pods
kubectl -n idea-validator rollout status deployment/gateway
kubectl -n idea-validator top pods
sh scripts/verify-egress.sh
```

Private registries may require an image pull Secret attached to the namespace service account. The ingress currently accepts the test-cluster endpoint and needs a host and TLS configuration before exposure beyond an isolated cluster.

The nightly main build starts the evaluation Job using the SHA deployed on the test cluster and archives its JSON output without deploying a release. The Job runs the worked example, retrieval regression and recorded failure cases. The separate human-labelled evaluation requires the reviewed data described in docs/model-training.md.

Use the GitHub Actions **PR quality gate** as the required check for main after its first execution. It requires successful lint, type checking, API and UI tests, retrieval and worked-example evaluations, per-image build and scan, manifest schemas and a Compose integration smoke test using PostgreSQL.

The Compose job also tests retrieval and verdict caching through real Redis. It checks that new imports invalidate cached searches, that profile changes invalidate verdicts, and that a reused verdict still carries the current run and idea IDs. The test uses disposable CI records.

The delivery script applies the scheduled ingestion manifest only after the serving release, smoke test and evaluation pass. It preserves the operator's existing suspension setting. If verification fails, the script restores each preceding Deployment template or scales a newly introduced Deployment to zero. Local release tests cover a successful promotion, a failed smoke, a failed evaluation and a failed first release using a simulated Kubernetes client.

Record actual successful and failed Actions and Jenkins runs, along with cluster rollout, rollback and policy results. Jenkins supports a manual dev rehearsal through the REHEARSE parameter. A rehearsal uses the isolated test namespace and the same deployment lock as main.
