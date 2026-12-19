#!/usr/bin/env bash
# Run the layered project against a disposable local database.
set -euo pipefail

cd "$(dirname "$0")/.."
api_port=${ARRANGER_API_PORT:-8000}
view_port=${ARRANGER_VIEW_PORT:-5173}
export ARRANGER_API_PORT="$api_port"
python - "$api_port" "$view_port" <<'PORTS'
import socket
import sys

sockets = []
for value in sys.argv[1:]:
    if not value.isdecimal() or not 1 <= int(value) <= 65535:
        sys.exit(f"Invalid port: {value}")
    sock = socket.socket()
    sockets.append(sock)
    try:
        sock.bind(("127.0.0.1", int(value)))
    except OSError as error:
        sys.exit(f"Cannot use local port {value}: {error}")
PORTS
scratch=$(mktemp -d)
database=
api_pid=
view_pid=

cleanup() {
  trap - EXIT
  if [[ -n "$view_pid" ]]; then kill "$view_pid" 2>/dev/null || true; fi
  if [[ -n "$api_pid" ]]; then kill "$api_pid" 2>/dev/null || true; fi
  if [[ -n "$database" ]]; then docker stop "$database" >/dev/null || true; fi
  rm -rf -- "$scratch"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

wait_http() {
  for ((try=0; try<60; try++)); do
    if ! kill -0 "$2" 2>/dev/null; then echo "Server exited before $1 was ready" >&2; exit 1; fi
    if curl --noproxy '*' -fsS --max-time 2 "$1" >/dev/null 2>&1; then return; fi
    sleep 1
  done
  echo "Timed out waiting for $1" >&2
  exit 1
}

export ARRANGER_CONFIG="$PWD/examples/layered_project.py"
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
arranger catalog.sync
# Exercise repeat synchronization and migration handling in CI.
if [[ ${1:-} == --check ]]; then arranger catalog.sync; fi
for stack in kind-cluster kubernetes-app; do
  arranger tf.synth --tenant=example --stack="$stack" --output="$scratch"
done
for environment in preview review; do
  arranger k8s.arranger-app.generate --environment="$environment" --output="$scratch"
done
unset ARRANGER_METADATA_WRITER_URL
reader_password=$(python -c 'import secrets; print(secrets.token_hex(24))')
docker exec -i "$database" psql -v ON_ERROR_STOP=1 -U postgres -d arranger <<SQL
CREATE ROLE view_reader LOGIN PASSWORD '$reader_password';
GRANT USAGE ON SCHEMA arranger_metadata TO view_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA arranger_metadata TO view_reader;
SQL
unset ARRANGER_CONTROL_PLANE_URL ARRANGER_CONTROL_PLANE_READ_TOKEN K8S_STATES_BUCKET
ARRANGER_METADATA_DATABASE_URL="postgresql://view_reader:$reader_password@$address/arranger" \
  python -m uvicorn --app-dir api app.main:create_app --factory --host 127.0.0.1 --port "$api_port" &
api_pid=$!
wait_http "http://127.0.0.1:$api_port/api/v1/health" "$api_pid"
node view/node_modules/vite/bin/vite.js preview view --host 127.0.0.1 --port "$view_port" --strictPort &
view_pid=$!
origin="http://127.0.0.1:$view_port"
wait_http "$origin/api/v1/health" "$view_pid"
echo "Arranger View is ready at $origin/operations"
if [[ ${1:-} == --check ]]; then
  python scripts/check-view.py "$origin"
else
  wait "$view_pid"
fi
