#!/usr/bin/env sh
set -eu

registry=${REGISTRY:?Set the image registry prefix}
sha=${IMAGE_SHA:?Set the release commit SHA}
namespace=idea-validator

case "$registry" in ""|*[!a-z0-9./:-]*) echo "Invalid registry prefix" >&2; exit 1 ;; esac
case "$sha" in ""|*[!a-f0-9]*) echo "Invalid commit SHA" >&2; exit 1 ;; esac
test "${#sha}" -eq 40

release=$(mktemp)
trap 'rm -f "$release"' EXIT
rules="verdict-rules-$sha"

kubectl apply -f k8s/namespace.yaml
kubectl -n "$namespace" get secret verdictai-postgres -o name
kubectl -n "$namespace" create configmap "$rules" \
    --from-file=config/verdict-v1.json --dry-run=client -o yaml > "$release"
kubectl apply -f "$release"

previous_image() {
    kubectl -n "$namespace" get deployment "$1" --ignore-not-found \
        -o 'jsonpath={.spec.template.spec.containers[0].image}'
}

previous_gateway=$(previous_image gateway)
previous_verdict=$(previous_image verdict)
previous_kb=$(previous_image kb)

kubectl kustomize k8s > "$release"
rendered=$(sed \
    -e "s|verdictai/gateway:replace-with-sha|$registry/gateway:$sha|g" \
    -e "s|verdictai/verdict:replace-with-sha|$registry/verdict:$sha|g" \
    -e "s|verdictai/kb:replace-with-sha|$registry/kb:$sha|g" \
    -e "s|name: verdict-rules$|name: $rules|g" "$release")
printf '%s\n' "$rendered" > "$release"
kubectl apply --dry-run=server -f "$release"

rollout() {
    kubectl -n "$namespace" rollout status deployment/verdict --timeout=120s &&
    kubectl -n "$namespace" rollout status deployment/kb --timeout=120s &&
    kubectl -n "$namespace" rollout status deployment/gateway --timeout=120s
}

smoke() {
    kubectl -n "$namespace" exec deployment/gateway -- python -c '
from urllib.request import urlopen
for url in ("http://127.0.0.1:8000/ready", "http://verdict:8000/ready", "http://kb:8000/ready"):
    with urlopen(url, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError(f"Readiness failed for {url}")
with urlopen("http://127.0.0.1:8000/", timeout=5) as response:
    if b"VerdictAI" not in response.read():
        raise RuntimeError("Gateway did not serve the VerdictAI interface")
'
}

if kubectl apply -f "$release" && rollout && smoke; then
    exit 0
fi

echo "Test deployment failed; restoring the preceding serving release if present." >&2
if [ -n "$previous_verdict" ] && [ "$previous_verdict" != "$(previous_image verdict)" ]; then
    kubectl -n "$namespace" rollout undo deployment/verdict || echo "Verdict rollback failed" >&2
fi
if [ -n "$previous_gateway" ] && [ "$previous_gateway" != "$(previous_image gateway)" ]; then
    kubectl -n "$namespace" rollout undo deployment/gateway || echo "Gateway rollback failed" >&2
fi
if [ -n "$previous_kb" ] && [ "$previous_kb" != "$(previous_image kb)" ]; then
    kubectl -n "$namespace" rollout undo deployment/kb || echo "KB rollback failed" >&2
fi
if [ -n "$previous_verdict" ] && [ -n "$previous_gateway" ] && [ -n "$previous_kb" ]; then
    rollout && smoke || echo "Previous release failed rollback smoke checks" >&2
fi
exit 1
