#!/usr/bin/env sh
set -eu

registry=${REGISTRY:?Set the image registry prefix}
sha=${IMAGE_SHA:?Set the release commit SHA}
namespace=idea-validator

case "$registry" in ""|*[!a-z0-9./:-]*) echo "Invalid registry prefix" >&2; exit 1 ;; esac
case "$sha" in ""|*[!a-f0-9]*) echo "Invalid commit SHA" >&2; exit 1 ;; esac
test "${#sha}" -eq 40

release=$(mktemp)
revisions=$(mktemp)
scheduled=$(mktemp)
trap 'rm -f "$release" "$revisions" "$scheduled"' EXIT
rules="verdict-rules-$sha"
modules=$(python3 scripts/images.py deployments)
images=$(python3 scripts/images.py names)
modules=$(printf '%s' "$modules" | tr -d '\r')
images=$(printf '%s' "$images" | tr -d '\r')

kubectl apply -f k8s/namespace.yaml
kubectl -n "$namespace" get secret verdictai-postgres -o name
kubectl -n "$namespace" create configmap "$rules" \
    --from-file=config/verdict-v1.json --dry-run=client -o yaml > "$release"
kubectl apply -f "$release"

kubectl kustomize k8s > "$release"
rendered=$(sed "s|name: verdict-rules$|name: $rules|g" "$release")
for module in $modules; do
    previous=$(kubectl -n "$namespace" get deployment "$module" --ignore-not-found \
        -o 'jsonpath={.metadata.name}{" "}{.metadata.annotations.deployment\.kubernetes\.io/revision}')
    if [ "$previous" = "$module " ]; then
        echo "Deployment $module has no rollback revision yet; wait for its rollout before releasing." >&2
        exit 1
    fi
    printf '%s\n' "${previous:-$module}" >> "$revisions"
done
for module in $images; do
    rendered=$(printf '%s\n' "$rendered" | sed "s|verdictai/$module:replace-with-sha|$registry/$module:$sha|g")
done
printf '%s\n' "$rendered" > "$release"
if grep -q 'replace-with-sha' "$release"; then
    echo "A serving image is missing from config/images.json" >&2
    exit 1
fi
kubectl apply --dry-run=server -f "$release"

suspended=$(kubectl -n "$namespace" get cronjob public-corpus --ignore-not-found -o 'jsonpath={.spec.suspend}')
case "$suspended" in
    false) ;;
    true|"") suspended=true ;;
    *) echo "Unexpected ingestion schedule suspension state" >&2; exit 1 ;;
esac
tr -d '\r' < k8s/jobs/ingestion.yaml | sed \
    -e "s|verdictai/ingestion:replace-with-sha|$registry/ingestion:$sha|g" \
    -e "s|suspend: true$|suspend: $suspended|" > "$scheduled"
kubectl apply --dry-run=server -f "$scheduled"

rollout() {
    kubectl -n "$namespace" rollout status statefulset/postgres --timeout=240s || return 1
    kubectl -n "$namespace" rollout status deployment/redis --timeout=240s || return 1
    for module in $modules; do
        kubectl -n "$namespace" rollout status "deployment/$module" --timeout=240s || return 1
    done
}

smoke() {
    kubectl -n "$namespace" exec -i deployment/gateway -- python - http://127.0.0.1:8000 < scripts/smoke.py &&
    sh scripts/evaluate-release.sh
}

if kubectl apply -f "$release" && rollout && smoke && kubectl apply -f "$scheduled"; then
    exit 0
fi

echo "Test deployment failed; restoring the preceding serving release if present." >&2
all_existed=true
restored=true
while read -r module previous; do
    if [ -z "$previous" ]; then
        all_existed=false
        current=$(kubectl -n "$namespace" get deployment "$module" --ignore-not-found -o name) || restored=false
        if [ -n "$current" ]; then
            kubectl -n "$namespace" scale "deployment/$module" --replicas=0 || restored=false
        fi
    elif ! kubectl -n "$namespace" rollout undo "deployment/$module" --to-revision="$previous"; then
        echo "Rollback of $module failed" >&2
        restored=false
    fi
done < "$revisions"
if [ "$all_existed" = true ] && [ "$restored" = true ]; then
    rollout && smoke || echo "Previous release failed rollback smoke checks" >&2
fi
exit 1
