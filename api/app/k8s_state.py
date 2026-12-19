"""Read one environment's Kubernetes apply index from S3, with image tags and kinds."""

from __future__ import annotations

import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from .normalize import short_initiator

log = logging.getLogger(__name__)

_MISSING_OBJECT_CODES = frozenset({"NoSuchKey", "404", "NotFound"})

# S3 reads in flight at once inside one /k8s-states request.
BULK_READ_WORKERS = 8


class K8sStateError(Exception):
    """The k8s-states bucket could not be read."""


def normalize_environment_name(environment: str) -> str:
    return environment.strip().lower()


def index_key(environment: str) -> str:
    return f"{normalize_environment_name(environment)}/_index.json"


def _service_baseline_is_reliable(service_meta: dict[str, Any]) -> bool:
    if "action" in service_meta and str(service_meta["action"]) != "apply":
        return False
    if "action_successful" in service_meta and not bool(service_meta["action_successful"]):
        return False
    if "kubectl_exit_code" in service_meta and int(service_meta["kubectl_exit_code"]) != 0:
        return False
    return True


def index_is_healthy(payload: dict[str, Any]) -> bool:
    """True when the index is a reliable apply baseline, matching Arranger."""
    required = ("action", "action_successful", "kubectl_exit_code")
    if any(key not in payload for key in required):
        return False
    if not (
        str(payload["action"]) == "apply"
        and bool(payload["action_successful"])
        and int(payload["kubectl_exit_code"]) == 0
    ):
        return False
    if "services" not in payload:
        return True
    services = payload["services"]
    if not isinstance(services, list):
        return False
    for item in services:
        if not isinstance(item, dict) or not _service_baseline_is_reliable(item):
            return False
    return True


def shape_k8s_index(payload: dict[str, Any]) -> dict[str, Any]:
    body = dict(payload)
    body["healthy"] = index_is_healthy(payload)
    identity = body.get("aws_caller_identity")
    if isinstance(identity, dict) and identity.get("arn"):
        identity = dict(identity)
        identity["caller"] = short_initiator(identity["arn"])
        body["aws_caller_identity"] = identity
    return body


def _string_list(value: Any) -> list[str]:
    """A row field written by Arranger: a list of non-empty strings, else []."""
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        if isinstance(item, str) and item:
            out.append(item)
    return out


def _secret_rows(value: Any) -> list[dict[str, Any]]:
    """Index secret rows: a name and key names. Any other field is dropped."""
    if not isinstance(value, list):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 253:
            continue
        text = name.strip()
        if text in seen:
            continue
        seen.add(text)
        out.append({"name": text, "keys": _string_list(item.get("keys"))})
    return out


def attach_row_tags(index: dict[str, Any]) -> dict[str, Any]:
    """Copy index summary lists onto each row, defaulting to [].

    Arranger writes `image_tags`, `resource_kinds`, `ingress_hosts`, and
    `secrets` on the index row at apply time. The API never opens
    `{environment}/{service}.json`: those objects hold full manifests.
    `secrets` is names and key names only.
    """
    services = index.get("services")
    if not isinstance(services, list):
        return index
    for row in services:
        if not isinstance(row, dict):
            continue
        row["image_tags"] = _string_list(row.get("image_tags"))
        row["resource_kinds"] = _string_list(row.get("resource_kinds"))
        row["ingress_hosts"] = _string_list(row.get("ingress_hosts"))
        row["secrets"] = _secret_rows(row.get("secrets"))
    return index


def index_contains_service(payload: dict[str, Any] | None, service: str) -> bool:
    if not payload or not service:
        return False
    rows = payload.get("services")
    if not isinstance(rows, list):
        return False
    return any(isinstance(row, dict) and row.get("service") == service for row in rows)


def read_all_indexes(
    store: Any, names: list[str], *, workers: int = BULK_READ_WORKERS
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Read and shape the index of every stand in `names`, a few at a time.

    Returns `(environments, errors)`: a stand whose read failed lands in
    `errors` with the reason, the others are still answered. A stand whose
    index vanished since it was listed is left out. At most `workers` reads
    are in flight, so the caller's thread pool stays free for other requests.
    """

    def read_one(name: str) -> tuple[str, dict[str, Any] | None, str | None]:
        try:
            payload = store.get_index(name)
        except K8sStateError as exc:
            log.warning("k8s-states: read of %s failed: %s", name, exc)
            return name, None, str(exc)
        if payload is None:
            return name, None, None
        return name, attach_row_tags(shape_k8s_index(payload)), None

    environments: dict[str, dict[str, Any]] = {}
    errors: dict[str, str] = {}
    if not names:
        return environments, errors
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(names)))) as pool:
        for name, shaped, error in pool.map(read_one, names):
            if error is not None:
                errors[name] = error
            elif shaped is not None:
                environments[name] = shaped
    return environments, errors


class S3K8sStateStore:
    def __init__(self, bucket: str, client: Any | None = None):
        self.bucket = bucket
        self._client = client
        self._client_lock = threading.Lock()

    def _s3(self) -> Any:
        # The bulk read calls this from several threads at once; creating the
        # boto3 client is not safe to race, so it is created exactly once.
        with self._client_lock:
            if self._client is None:
                import boto3

                self._client = boto3.client("s3")
            return self._client

    def _get_json(self, key: str, *, what: str) -> dict[str, Any] | None:
        log.info("s3 get_object start bucket=%s key=%s", self.bucket, key)
        try:
            obj = self._s3().get_object(Bucket=self.bucket, Key=key)
            payload = json.loads(obj["Body"].read())
        except ClientError as exc:
            code = ""
            error = exc.response.get("Error") if isinstance(exc.response, dict) else None
            if isinstance(error, dict) and "Code" in error:
                code = str(error["Code"])
            if code in _MISSING_OBJECT_CODES:
                log.info("s3 get_object missing bucket=%s key=%s", self.bucket, key)
                return None
            log.exception("s3 get_object failed bucket=%s key=%s code=%s", self.bucket, key, code)
            raise K8sStateError(code or str(exc)) from exc
        except json.JSONDecodeError as exc:
            log.exception("s3 get_object invalid json bucket=%s key=%s", self.bucket, key)
            raise K8sStateError(f"{what} is not valid JSON") from exc
        except BotoCoreError as exc:
            log.exception("s3 get_object failed bucket=%s key=%s", self.bucket, key)
            raise K8sStateError(str(exc)) from exc
        if not isinstance(payload, dict):
            log.error("s3 get_object invalid bucket=%s key=%s: not an object", self.bucket, key)
            raise K8sStateError(f"{what} is not a JSON object")
        log.info("s3 get_object ok bucket=%s key=%s", self.bucket, key)
        return payload

    def list_index_environments(self) -> list[str]:
        """Environment names that have `{name}/_index.json` in the bucket."""
        log.info("s3 list indexes start bucket=%s", self.bucket)
        found: list[str] = []
        token: str | None = None
        try:
            while True:
                kwargs: dict[str, Any] = {"Bucket": self.bucket}
                if token:
                    kwargs["ContinuationToken"] = token
                page = self._s3().list_objects_v2(**kwargs)
                for obj in page.get("Contents") or []:
                    key = str(obj.get("Key") or "")
                    if key.endswith("/_index.json"):
                        found.append(normalize_environment_name(key[: -len("/_index.json")]))
                if not page.get("IsTruncated"):
                    break
                token = page.get("NextContinuationToken")
                if not token:
                    break
        except ClientError as exc:
            code = ""
            error = exc.response.get("Error") if isinstance(exc.response, dict) else None
            if isinstance(error, dict) and "Code" in error:
                code = str(error["Code"])
            log.exception("s3 list indexes failed bucket=%s code=%s", self.bucket, code)
            raise K8sStateError(code or str(exc)) from exc
        except BotoCoreError as exc:
            log.exception("s3 list indexes failed bucket=%s", self.bucket)
            raise K8sStateError(str(exc)) from exc
        found.sort()
        log.info("s3 list indexes ok bucket=%s count=%s", self.bucket, len(found))
        return found

    def get_index(self, environment: str) -> dict[str, Any] | None:
        # Only the index is read. Per-service objects hold rendered manifests.
        return self._get_json(index_key(environment), what="k8s state index")
