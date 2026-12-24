#!/usr/bin/env bash
# End-to-end fleet scan using local Terraform data records and a disposable View DB.
set -euo pipefail

cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
database=
api_pid=
view_pid=
cleanup() {
  trap - EXIT
  [[ -z "$view_pid" ]] || kill "$view_pid" 2>/dev/null || true
  [[ -z "$api_pid" ]] || kill "$api_pid" 2>/dev/null || true
  [[ -z "$database" ]] || docker stop "$database" >/dev/null || true
  rm -rf -- "$scratch"
}
trap cleanup EXIT
api_port=${ARRANGER_API_PORT:-28171}
view_port=${ARRANGER_VIEW_PORT:-28172}

node view/node_modules/vite/bin/vite.js build view --config view/vite.config.js > "$scratch/build.log"
for unit in alpha:state-record alpha:network-plan beta:state-record; do
  tenant=${unit%%:*}
  stack=${unit#*:}
  arranger tf.deploy --config examples/fleet_drift_project.py --tenant "$tenant" \
    --stack "$stack" --output "$scratch/out" --approve > "$scratch/$tenant-$stack.log"
done
cp examples/fleet_drift_project.py "$scratch/changed.py"
python - "$scratch/changed.py" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
p.write_text(p.read_text().replace("192.0.2.", "198.51.100."))
PY

export POSTGRES_PASSWORD
POSTGRES_PASSWORD=$(python -c 'import secrets; print(secrets.token_hex(24))')
database=$(docker run --rm -d -p 127.0.0.1::5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=arranger postgres:16)
address=$(docker port "$database" 5432/tcp)
for ((try=0; try<60; try++)); do
  if docker exec "$database" pg_isready -q -h 127.0.0.1 -U postgres -d arranger; then break; fi
  sleep 1
done
export ARRANGER_METADATA_WRITER_URL="postgresql://postgres:$POSTGRES_PASSWORD@$address/arranger"
unset POSTGRES_PASSWORD
export ARRANGER_METADATA_SPOOL_DIR="$scratch/spool"
arranger catalog.sync --config "$scratch/changed.py" > "$scratch/catalog.json"
# Failed non-mutating tasks must not be counted as failed deployments in findings.
python - <<'PYTEST'
from arranger_metadata.journal import operation
for kind, task, fields in (
    ("terraform", "tf.synth", {"action": "synth", "tenant": "alpha", "stack": "state-record"}),
    ("deployment", "k8s.arranger-app.checksum", {
        "action": "checksum", "environment": "preview", "services": ["example"]
    }),
):
    try:
        with operation(kind, task, **fields):
            raise RuntimeError("test failure")
    except RuntimeError:
        pass
PYTEST
arranger tf.scan-drift --config "$scratch/changed.py" --output "$scratch/out" --workers 3 > "$scratch/fleet.json"

export ARRANGER_METADATA_DATABASE_URL="$ARRANGER_METADATA_WRITER_URL"
export ARRANGER_API_PORT="$api_port"
python -m uvicorn --app-dir api app.main:create_app --factory --host 127.0.0.1 --port "$api_port" > "$scratch/api.log" 2>&1 &
api_pid=$!
wait_http() {
  for ((try=0; try<60; try++)); do
    if curl --noproxy '*' -fsS --max-time 2 "$1" >/dev/null 2>&1; then return; fi
    kill -0 "$2"
    sleep 1
  done
  echo "Timed out waiting for $1" >&2
  exit 1
}
wait_http "http://127.0.0.1:$api_port/api/v1/health" "$api_pid"
node view/node_modules/vite/bin/vite.js preview view --host 127.0.0.1 --port "$view_port" --strictPort > "$scratch/view.log" 2>&1 &
view_pid=$!
wait_http "http://127.0.0.1:$view_port/api/v1/health" "$view_pid"

python - "$scratch/fleet.json" "$view_port" <<'PY'
import json
import sys
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

client = build_opener(ProxyHandler({}))
def get(path):
    with client.open(f"http://127.0.0.1:{sys.argv[2]}/api/v1/" + path, timeout=10) as response:
        return json.load(response)

summary = json.loads(Path(sys.argv[1]).read_text())
run = get("terraform/drift-runs/latest")
stacks = get("terraform/drift-runs/latest/stacks")
assert run["run_id"] == stacks["run_id"] == summary["run_id"], (run, stacks, summary)
assert summary["findings_snapshot_error"] is None, summary
assert summary["findings_snapshot"]["findings_drift"] == 1, summary
history = get("stats/drift?days=1")
assert history["days"][-1]["run_id"] == summary["run_id"], history
assert history["days"][-1]["findings_terraform"] == 0, history
assert history["days"][-1]["findings_kubernetes"] == 0, history
assert (run["stacks_clean"], run["stacks_drift"], run["stacks_error"], run["stacks_skipped"]) == (2, 1, 0, 1), run
assert {(x["tenant"], x["stack"], x["drift_status"]) for x in stacks["items"]} == {
    ("alpha", "network-plan", "drift"), ("alpha", "state-record", "clean"),
    ("beta", "network-plan", "skipped"), ("beta", "state-record", "clean"),
}, stacks
print("View reports one fleet run: 2 clean, 1 pending change, 1 missing state.")
PY

arranger tf.scan-drift --config "$scratch/changed.py" --output "$scratch/out" \
  --tenant beta --stack state-record > "$scratch/targeted.json"
python - "$scratch/fleet.json" "$view_port" <<'PY'
import json
import sys
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
client = build_opener(ProxyHandler({}))
with client.open(f"http://127.0.0.1:{sys.argv[2]}/api/v1/terraform/drift-runs/latest", timeout=10) as response:
    latest = json.load(response)
fleet = json.loads(Path(sys.argv[1]).read_text())
assert latest["run_id"] == fleet["run_id"], latest
print("A targeted scan does not replace the fleet run.")
PY

export ARRANGER_RUN_ID
ARRANGER_RUN_ID=$(python -c 'from uuid import uuid4; print(uuid4().hex)')
for shard in 0 1; do
  arranger tf.scan-drift --config "$scratch/changed.py" --output "$scratch/out" \
    --shard-index "$shard" --shard-count 2 --workers 2 > "$scratch/shard-$shard.json"
done
python - "$scratch" "$view_port" <<'PY'
import json
import sys
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
root = Path(sys.argv[1])
shards = [json.loads((root / f"shard-{i}.json").read_text()) for i in range(2)]
assert shards[0]["run_id"] == shards[1]["run_id"]
assert all(x["undelivered_events"] == 0 and x["event_journal_available"] for x in shards), shards
assert all(x["findings_snapshot_error"] is None for x in shards), shards
assert shards[-1]["findings_snapshot"]["findings_drift"] == 1, shards
rows = [row for shard in shards for row in shard["stacks"]]
assert len(rows) == 4 and len({(row["tenant"], row["stack"]) for row in rows}) == 4, rows
client = build_opener(ProxyHandler({}))
with client.open(f"http://127.0.0.1:{sys.argv[2]}/api/v1/terraform/drift-runs/latest", timeout=10) as response:
    latest = json.load(response)
assert latest["run_id"] == shards[0]["run_id"], latest
assert (latest["stacks_clean"], latest["stacks_drift"], latest["stacks_error"], latest["stacks_skipped"]) == (2, 1, 0, 1), latest
print("Two shards form one complete fleet run in View.")
PY

unset ARRANGER_RUN_ID
cp "$scratch/changed.py" "$scratch/discovery-error.py"
cat >> "$scratch/discovery-error.py" <<'PY'
    class Gamma(Defaults):
        ALL_STACKS = ["state-record"]
        BACKEND = {"unsupported": {}}
PY
arranger catalog.sync --config "$scratch/discovery-error.py" > "$scratch/error-catalog.json"
if arranger tf.scan-drift --config "$scratch/discovery-error.py" --output "$scratch/out" \
    --tenant gamma --stack state-record > "$scratch/error-scan.json"; then
  echo "Discovery failure should return a failing exit status." >&2
  exit 1
fi
python - "$scratch" "$view_port" <<'PY'
import json
import sys
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
root = Path(sys.argv[1])
summary = json.loads((root / "error-scan.json").read_text())
assert summary["counts"]["error"] == 1 and summary["fatal_errors"] == 1, summary
assert summary["stacks"][0]["error_stage"] == "discovery", summary
client = build_opener(ProxyHandler({}))
with client.open(f"http://127.0.0.1:{sys.argv[2]}/api/v1/terraform/drift-runs/latest/stacks", timeout=10) as response:
    rows = json.load(response)["items"]
assert any(row["tenant"] == "gamma" and row["stack"] == "state-record" and row["drift_status"] == "error" for row in rows), rows
print("Discovery failure is visible in View and returns an error.")
PY
