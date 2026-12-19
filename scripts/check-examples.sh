#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "$0")/.." && pwd)
engine=$1
output=$(mktemp -d)
trap 'rm -rf -- "$output"' EXIT
export ARRANGER_CONFIG="$root/examples/arranger_cdktf_conf.py"

for stack in state-record network-plan local-module; do
  arranger tf.validate --tenant=example --stack="$stack" --engine="$engine" --output="$output"
done

arranger tf.diff --tenant=example --stack=network-plan --engine="$engine" --output="$output"
arranger tf.deploy --tenant=example --stack=network-plan --engine="$engine" --output="$output" --approve
"$engine" -chdir="$output/terraform/example/network-plan" state list |
  python3 -c 'import sys; assert len(sys.stdin.read().splitlines()) == 3'
arranger tf.destroy --tenant=example --stack=network-plan --engine="$engine" --output="$output" --approve
test -z "$("$engine" -chdir="$output/terraform/example/network-plan" state list)"

export ARRANGER_CONFIG="$root/examples/project.py"
arranger k8s.arranger-app.generate --environment=sandbox --output="$output"
test -s "$output/kubernetes/sandbox.yaml"
for service in web worker scheduled; do
  test -s "$output/kubernetes/sandbox/$service.k8s.yaml"
done
arranger k8s.arranger-app.generate --environment=sandbox --services=all-ui --output="$output"
cmp "$output/kubernetes/sandbox.yaml" "$output/kubernetes/sandbox/web.k8s.yaml"
arranger ontology.export > "$output/context.json"
python3 - "$output/context.json" <<'PY'
import json
import sys
with open(sys.argv[1]) as source:
    context = json.load(source)
assert len(context["stacks"]) == 3
assert len(context["services"]) == 3
PY
