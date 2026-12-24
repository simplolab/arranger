#!/usr/bin/env bash
# Run after installing the core and example project wheels in one isolated environment.
set -euo pipefail

unset ARRANGER_TASKS ARRANGER_CONFIG PYTHONPATH ARRANGER_METADATA_WRITER_URL
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
arranger --list >tasks.txt
grep -q 'quality.check-replicas' tasks.txt
arranger quality.check-replicas --environment review --service web --minimum 2
board-ops quality.check-replicas --environment preview --service web
if arranger quality.check-replicas --environment preview --service web --minimum 2 >policy.log 2>&1; then
  echo "Expected the replica policy to fail" >&2
  exit 1
fi
grep -q 'CalledProcessError' policy.log
arranger tf.synth --tenant demo --stack state-record
test -s out/terraform/demo/state-record/cdk.tf.json
arranger k8s.arranger-app.generate --environment review --services web
grep -q 'replicas: 2' out/kubernetes/review/web.k8s.yaml
