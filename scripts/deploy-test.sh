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
trap 'rm -f "$release" "$revisions"' EXIT
rules="verdict-rules-$sha"
modules=$(python3 scripts/images.py deployments)
images=$(python3 scripts/images.py names)

kubectl apply -f k8s/namespace.yaml
kubectl -n "$namespace" get secret verdictai-postgres -o name
kubectl -n "$namespace" create configmap "$rules" \
    --from-file=config/verdict-v1.json --dry-run=client -o yaml > "$release"
kubectl apply -f "$release"

revision() {
    kubectl -n "$namespace" get deployment "$1" --ignore-not-found \
        -o 'jsonpath={.metadata.annotations.deployment\.kubernetes\.io/revision}'
}

kubectl kustomize k8s > "$release"
rendered=$(sed "s|name: verdict-rules$|name: $rules|g" "$release")
for module in $modules; do
    previous=$(revision "$module")
    printf '%s %s\n' "$module" "$previous" >> "$revisions"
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

rollout() {
    for module in $modules; do
        kubectl -n "$namespace" rollout status "deployment/$module" --timeout=120s || return 1
    done
}

smoke() {
    kubectl -n "$namespace" exec -i deployment/gateway -- python - http://127.0.0.1:8000 < scripts/smoke.py &&
    sh scripts/evaluate-release.sh
}

if kubectl apply -f "$release" && rollout && smoke; then
    exit 0
fi

echo "Test deployment failed; restoring the preceding serving release if present." >&2
all_existed=true
while read -r module previous; do
    if [ -z "$previous" ]; then
        all_existed=false
    elif [ "$previous" != "$(revision "$module")" ]; then
        kubectl -n "$namespace" rollout undo "deployment/$module" --to-revision="$previous" ||
            echo "Rollback of $module failed" >&2
    fi
done < "$revisions"
if [ "$all_existed" = true ]; then
    rollout && smoke || echo "Previous release failed rollback smoke checks" >&2
fi
exit 1
