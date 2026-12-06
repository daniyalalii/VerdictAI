#!/usr/bin/env sh
set -eu

namespace=idea-validator
running_image=$(kubectl -n "$namespace" get deployment gateway -o 'jsonpath={.spec.template.spec.containers[0].image}')
registry=${running_image%/gateway:*}
sha=${running_image##*:}
case "$registry" in "" | "$running_image" | *[!a-z0-9./:-]*) echo "Unexpected gateway image" >&2; exit 1 ;; esac
case "$sha" in "" | *[!a-f0-9]*) echo "Unexpected commit SHA" >&2; exit 1 ;; esac
test "${#sha}" -eq 40

document=$(mktemp)
trap 'rm -f "$document"' EXIT
job="evaluation-$(date -u +%Y%m%d%H%M%S)-$$"
sed -e "s|verdictai/evaluation:replace-with-sha|$registry/evaluation:$sha|" \
    -e "s|name: verdict-evaluation$|name: $job|" k8s/jobs/evaluation.yaml > "$document"
kubectl create -f "$document" >&2
if kubectl -n "$namespace" wait --for=condition=complete "job/$job" --timeout=140s >&2; then
    kubectl -n "$namespace" logs "job/$job"
else
    kubectl -n "$namespace" logs "job/$job" || true
    kubectl -n "$namespace" describe "job/$job" >&2 || true
    exit 1
fi
