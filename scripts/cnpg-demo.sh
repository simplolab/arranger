#!/usr/bin/env bash
# Apply the demo only to the local kind cluster owned by the demo stack.
set -euo pipefail

root=$(cd -- "$(dirname -- "$0")/.." && pwd)
output=${1:-"$root/out/cnpg"}
mkdir -p "$output"
output=$(cd -- "$output" && pwd)
config="$root/examples/cnpg_project.py"
kubeconfig="$output/terraform/demo/kind-cluster/kubeconfig"
arranger tf.deploy --config "$config" --tenant demo --stack kind-cluster --output "$output" --approve

k=(kubectl --kubeconfig "$kubeconfig" --context kind-arranger-cnpg)
endpoint=$("${k[@]}" config view --minify -o jsonpath='{.clusters[0].cluster.server}')
case "$endpoint" in
  https://127.0.0.1:*) ;;
  *) printf 'Expected a loopback kind cluster.\n' >&2; exit 1 ;;
esac
operator="https://github.com/cloudnative-pg/cloudnative-pg/releases/download/v1.31.0/cnpg-1.31.0.yaml"
"${k[@]}" apply --server-side -f "$operator"
"${k[@]}" wait --for=condition=Established --timeout=120s crd/clusters.postgresql.cnpg.io
"${k[@]}" -n cnpg-system rollout status deployment/cnpg-controller-manager --timeout=240s

for env in preview review; do
  arranger k8s.arranger-app.generate --config "$config" --environment "$env" --output "$output"
  "${k[@]}" create namespace "$env" --dry-run=client -o yaml | "${k[@]}" apply -f -
  "${k[@]}" -n "$env" apply --server-side -f "$output/kubernetes/$env/postgres.k8s.yaml"
done
for env in preview review; do
  "${k[@]}" -n "$env" wait --for=condition=Ready --timeout=420s cluster/postgres
  "${k[@]}" -n "$env" apply --server-side -f "$output/kubernetes/$env/release-board.k8s.yaml"
  "${k[@]}" -n "$env" rollout status deployment/release-board --timeout=240s
done
printf 'Forward the preview board to localhost with:\n'
printf 'kubectl --kubeconfig %q -n preview port-forward svc/release-board 8080:8080\n' "$kubeconfig"
