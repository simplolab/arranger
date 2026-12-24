#!/usr/bin/env bash
# Apply the demo only to the local kind cluster owned by the demo stack.
set -euo pipefail

root=$(cd -- "$(dirname -- "$0")/.." && pwd)
output=${1:-"$root/out/cnpg"}
mkdir -p "$output"
output=$(cd -- "$output" && pwd)
config="$root/examples/cnpg_project.py"
kubeconfig="$output/terraform/demo/kind-cluster/kubeconfig"
arranger layers.deploy --config "$config" --environments preview,review \
  --services release-board --output "$output" --create-namespaces --approve
printf 'Forward the preview board to localhost with:\n'
printf 'kubectl --kubeconfig %q -n preview port-forward svc/release-board 8080:8080\n' "$kubeconfig"
