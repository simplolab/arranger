# Arranger View API

The API reads the PostgreSQL catalog, operation journal and CLI audit trail
populated by Arranger. The catalog sync and schema migrations run on the
writer side. Use a reader role with access to the `arranger_metadata` schema
and set `ARRANGER_METADATA_DATABASE_URL` to its PostgreSQL connection string.

From the repository root, with the database initialized and the reader URL
in your environment, run the following commands.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r api/requirements.txt
python -m uvicorn --app-dir api app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Open [the API reference](http://127.0.0.1:8000/api/docs) to inspect request
parameters and try queries. The OpenAPI schema is at `/api/openapi.json`.

| Route | Result |
| --- | --- |
| `/healthz` | Process liveness |
| `/api/v1/health` | Database readiness, sync time and service count |
| `/api/v1/services?environment=preview` | Catalog services for one environment |
| `/api/v1/terraform/stacks` | Stacks and activity by tenant |
| `/api/v1/terraform/stack-dependencies` | Directed edges between stacks |
| `/api/v1/operations` | Filtered operation journal |
| `/api/v1/task-invocations` | CLI audit trail |
| `/api/v1/stats/inventory` | Catalog counts over time |

Use a same-origin proxy for `/api` or set `API_CORS_ORIGINS` to a
comma-separated list of allowed View origins. The API serves reads only.
PostgreSQL transactions also run in read-only mode.

Optional integrations use environment variables.

- `K8S_STATES_BUCKET` selects an S3 bucket with Kubernetes apply indexes.
  Without it the snapshot lists are empty. Catalog services still come from PostgreSQL.
- `API_STAND_ENVIRONMENTS` lists disposable environments for stand statistics.
  `API_STAND_TTL_DAYS` sets their default lifetime in days.
- `ARRANGER_CONTROL_PLANE_URL` and `ARRANGER_CONTROL_PLANE_READ_TOKEN`
  enable monitoring of tasks and schedules. Provide both together.

Run the API contract checks with `python -m unittest discover -s api/tests -t api`
from the repository root.
