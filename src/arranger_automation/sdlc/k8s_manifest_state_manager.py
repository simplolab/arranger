from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from typing import Any
import uuid

from botocore.exceptions import ClientError
import yaml

from arranger_globals.k8s_manifest_labels import K8S_EPHEMERAL_LABEL_KEYS

_EPHEMERAL_LABEL_KEYS = K8S_EPHEMERAL_LABEL_KEYS


@dataclass(frozen=True)
class ManifestStateChecksumContract:
    algorithm: str
    basis: str
    excludes: dict[str, Any]


DEFAULT_CHECKSUM_CONTRACT = ManifestStateChecksumContract(
    algorithm="md5",
    basis="canonical_json_sorted_docs_without_ephemeral_labels",
    excludes={
        "metadata.labels": list(_EPHEMERAL_LABEL_KEYS),
    },
)

# Optimistic concurrency for merged _index.json (If-Match / If-None-Match).
_INDEX_CAS_MAX_ATTEMPTS = 8

_IMAGE_TAGS_ANNOTATION = "image.tags"
_SKIP_IMAGE_TAGS = frozenset({"", "undefined"})


def _parse_image_tags(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        values = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if text.lower() in _SKIP_IMAGE_TAGS:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                return [text]
            values = parsed if isinstance(parsed, list) else [text]
        else:
            values = [text]
    else:
        values = [raw]
    tags: list[str] = []
    for item in values:
        tag = str(item).strip()
        if tag and tag.lower() not in _SKIP_IMAGE_TAGS:
            tags.append(tag)
    return tags


def manifest_image_tags(manifest: list[Any] | None) -> list[str]:
    """Tags from every `image.tags` annotation in the manifest, first-seen order."""
    found: list[Any] = []

    def walk(item: Any) -> None:
        if isinstance(item, dict):
            meta = item.get("metadata")
            if isinstance(meta, dict):
                annotations = meta.get("annotations")
                if (
                    isinstance(annotations, dict)
                    and _IMAGE_TAGS_ANNOTATION in annotations
                ):
                    found.append(annotations[_IMAGE_TAGS_ANNOTATION])
            for value in item.values():
                walk(value)
        elif isinstance(item, list):
            for child in item:
                walk(child)

    walk(manifest or [])
    tags: list[str] = []
    for raw in found:
        for tag in _parse_image_tags(raw):
            if tag not in tags:
                tags.append(tag)
    return tags


# A concrete DNS name. A leading wildcard and a bare IP are not a page to open.
_INGRESS_HOST = re.compile(
    r"^(?=.{1,253}$)(?=.*[a-z])"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)


def manifest_ingress_hosts(manifest: list[Any] | None) -> list[str]:
    """Hostnames from Ingress `spec.rules[].host`, first-seen order.

    Only the rule host is copied. Secret and ConfigMap bodies are not walked,
    and the index never stores the Ingress document itself.
    """
    hosts: list[str] = []
    for doc in manifest or []:
        if not isinstance(doc, dict) or doc.get("kind") != "Ingress":
            continue
        spec = doc.get("spec")
        rules = spec.get("rules") if isinstance(spec, dict) else None
        if not isinstance(rules, list):
            continue
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            raw = rule.get("host")
            if not isinstance(raw, str):
                continue
            host = raw.strip().lower().rstrip(".")
            if not host or host.startswith("*.") or not _INGRESS_HOST.match(host):
                continue
            if host not in hosts:
                hosts.append(host)
    return hosts


# Certificates and image-pull tokens are not the service's application secrets.
_SKIP_SECRET_TYPES = frozenset(
    {
        "kubernetes.io/dockercfg",
        "kubernetes.io/dockerconfigjson",
        "kubernetes.io/service-account-token",
        "kubernetes.io/tls",
    }
)
_SECRET_NAME_LIMIT = 253


def _secret_key_names(*blobs: Any) -> list[str]:
    names: list[str] = []
    for blob in blobs:
        if not isinstance(blob, dict):
            continue
        for key in blob:
            if not isinstance(key, str):
                continue
            text = key.strip()
            if not text or len(text) > _SECRET_NAME_LIMIT or text in names:
                continue
            names.append(text)
    names.sort(key=str.casefold)
    return names


def _secret_row(name: Any, keys: list[str]) -> dict[str, Any] | None:
    if not isinstance(name, str):
        return None
    text = name.strip()
    if not text or len(text) > _SECRET_NAME_LIMIT:
        return None
    return {"name": text, "keys": keys}


def _manifest_k8s_secret(doc: dict[str, Any]) -> dict[str, Any] | None:
    if doc.get("type") in _SKIP_SECRET_TYPES:
        return None
    meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
    return _secret_row(
        meta.get("name"), _secret_key_names(doc.get("data"), doc.get("stringData"))
    )


def _manifest_external_secret(doc: dict[str, Any]) -> dict[str, Any] | None:
    meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
    spec = doc.get("spec") if isinstance(doc.get("spec"), dict) else {}
    target = spec.get("target") if isinstance(spec.get("target"), dict) else {}
    template = (
        target.get("template") if isinstance(target.get("template"), dict) else {}
    )
    if template.get("type") in _SKIP_SECRET_TYPES:
        return None
    keys = _secret_key_names(template.get("data"))
    data = spec.get("data")
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            key = item.get("secretKey")
            if isinstance(key, str) and key.strip() and key.strip() not in keys:
                keys.append(key.strip())
        keys.sort(key=str.casefold)
    name = (
        target.get("name") if isinstance(target.get("name"), str) else meta.get("name")
    )
    return _secret_row(name, keys)


def manifest_secrets(manifest: list[Any] | None) -> list[dict[str, Any]]:
    """Secret names and key names from this service's manifest.

    `data` and `stringData` values are never copied. TLS and image-pull
    secrets are left out: they are not the application secrets the catalog
    lists. Order is A–Z, ignoring case.
    """
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for doc in manifest or []:
        if not isinstance(doc, dict):
            continue
        kind = doc.get("kind")
        if kind == "Secret":
            row = _manifest_k8s_secret(doc)
        elif kind == "ExternalSecret":
            row = _manifest_external_secret(doc)
        else:
            continue
        if row is None or row["name"] in seen:
            continue
        seen.add(row["name"])
        rows.append(row)
    rows.sort(key=lambda row: row["name"].casefold())
    return rows


def manifest_resource_kinds(manifest: list[Any] | None) -> list[str]:
    """Unique Kubernetes `kind` values in the manifest, first-seen order."""
    kinds: list[str] = []
    for doc in manifest or []:
        if not isinstance(doc, dict):
            continue
        kind = str(doc.get("kind") or "").strip()
        if kind and kind not in kinds:
            kinds.append(kind)
    return kinds


def resource_change_counts(
    *, local: dict[str, str], previous: dict[str, str]
) -> tuple[int, int]:
    """Resources the manifest adds to a service, and resources whose checksum moved."""
    added = sum(1 for key in local if key not in previous)
    changed = sum(1 for key in local if key in previous and previous[key] != local[key])
    return added, changed


def manifest_change_payload(change: dict[str, Any] | None) -> dict[str, Any]:
    """Fields for `deployment.finished`. Unknown counts are left out, not written as zero."""
    if change is None:
        return {}
    payload: dict[str, Any] = {"manifest_changed": change["manifest_changed"]}
    for key in ("resources_added", "resources_changed"):
        if change[key] is not None:
            payload[key] = change[key]
    return payload


class ManifestIndexCasConflict(Exception):
    """S3 precondition failed while writing `<environment>/_index.json`."""


class K8sManifestStateManager:
    def __init__(
        self,
        environment: str,
        bucket_name: str | None = None,
        run_id: str | None = None,
    ) -> None:
        self.environment = environment.strip().lower()
        self.bucket_name = bucket_name
        self.run_id = (
            run_id.strip()
            if run_id and run_id.strip()
            else (os.getenv("ARRANGER_RUN_ID") or uuid.uuid4().hex)
        )

    def upload_apply_state(
        self,
        *,
        services: str,
        manifest_yaml: str,
        action_successful: bool,
        kubectl_exit_code: int,
    ) -> list[dict[str, Any]]:
        docs_by_service_raw, shared_raw = self._split_by_file_headers(
            environment=self.environment, manifest_yaml=manifest_yaml
        )
        docs_by_service = {
            service: self._strip_ephemeral_labels(docs)
            for service, docs in docs_by_service_raw.items()
        }
        shared = self._strip_ephemeral_labels(shared_raw)
        self._assert_no_shared_documents(shared)

        requested_services = self._parse_requested_services(services)
        if requested_services is None:
            services_to_write = sorted(docs_by_service.keys())
        else:
            services_to_write = requested_services

        git_ref = self._git_ref()
        git_branch = self._git_branch()
        timestamp_utc = self._timestamp_utc()
        build_meta = self._build_metadata()
        aws_caller_identity = self._aws_caller_identity()

        records: list[dict[str, Any]] = []

        for service in services_to_write:
            manifest_for_service = (
                docs_by_service[service] if service in docs_by_service else []
            )
            payload = self._build_payload(
                environment=self.environment,
                service=service,
                action="apply",
                action_successful=action_successful,
                kubectl_exit_code=kubectl_exit_code,
                timestamp_utc=timestamp_utc,
                arranger_git_ref=git_ref,
                arranger_git_branch=git_branch,
                additional_env={"INCLUDE_EPHEMERAL_LABELS": "false"},
                aws_caller_identity=aws_caller_identity,
                manifest=manifest_for_service,
                checksum_contract=DEFAULT_CHECKSUM_CONTRACT,
                build=build_meta,
            )
            key = self._key_for_service(environment=self.environment, service=service)
            self._put_json_to_s3(key=key, payload=payload)
            records.append(
                self._payload_record(bucket=self.bucket_name, key=key, payload=payload)
            )

        index_payload = self._write_merged_index(
            action="apply",
            action_successful=action_successful,
            kubectl_exit_code=kubectl_exit_code,
            timestamp_utc=timestamp_utc,
            arranger_git_ref=git_ref,
            arranger_git_branch=git_branch,
            aws_caller_identity=aws_caller_identity,
            checksum_contract=DEFAULT_CHECKSUM_CONTRACT,
            build=build_meta,
            service_records=records,
            # Full-stand apply: drop services that left generation so compare
            # does not treat index-only orphans as forever-changed.
            prune_missing=requested_services is None and action_successful,
        )
        index_key = self._index_key(environment=self.environment)
        records.append(
            {
                "bucket": self.bucket_name,
                "key": index_key,
                "environment": index_payload["environment"],
                "service": "_index",
                "run_id": index_payload["run_id"],
                "action": index_payload["action"],
                "action_successful": index_payload["action_successful"],
                "kubectl_exit_code": index_payload["kubectl_exit_code"],
                "timestamp_utc": index_payload["timestamp_utc"],
                "arranger_git_ref": index_payload["arranger_git_ref"],
                "arranger_git_branch": index_payload["arranger_git_branch"],
                "checksum_algorithm": index_payload["checksum_algorithm"],
                "checksum_basis": index_payload["checksum_basis"],
                "manifest_stats": {
                    "documents": index_payload["services_total_documents"]
                },
                "checksum": None,
            }
        )

        return records

    def upload_delete_state(
        self,
        *,
        services: str,
        manifest_yaml: str,
        action_successful: bool,
        kubectl_exit_code: int,
    ) -> list[dict[str, Any]]:
        docs_by_service_raw, shared_raw = self._split_by_file_headers(
            environment=self.environment, manifest_yaml=manifest_yaml
        )
        docs_by_service = {
            service: self._strip_ephemeral_labels(docs)
            for service, docs in docs_by_service_raw.items()
        }
        shared = self._strip_ephemeral_labels(shared_raw)
        self._assert_no_shared_documents(shared)

        requested_services = self._parse_requested_services(services)
        if requested_services is None:
            services_to_write = sorted(docs_by_service.keys())
        else:
            services_to_write = requested_services

        git_ref = self._git_ref()
        git_branch = self._git_branch()
        timestamp_utc = self._timestamp_utc()
        build_meta = self._build_metadata()
        aws_caller_identity = self._aws_caller_identity()

        records: list[dict[str, Any]] = []

        for service in services_to_write:
            manifest_for_service = (
                docs_by_service[service] if service in docs_by_service else []
            )
            payload = self._build_payload(
                environment=self.environment,
                service=service,
                action="delete",
                action_successful=action_successful,
                kubectl_exit_code=kubectl_exit_code,
                timestamp_utc=timestamp_utc,
                arranger_git_ref=git_ref,
                arranger_git_branch=git_branch,
                additional_env={"INCLUDE_EPHEMERAL_LABELS": "false"},
                aws_caller_identity=aws_caller_identity,
                manifest=None if action_successful else manifest_for_service,
                checksum_contract=DEFAULT_CHECKSUM_CONTRACT,
                build=build_meta,
            )
            key = self._key_for_service(environment=self.environment, service=service)
            self._put_json_to_s3(key=key, payload=payload)
            records.append(
                self._payload_record(bucket=self.bucket_name, key=key, payload=payload)
            )

        index_payload = self._write_merged_index(
            action="delete",
            action_successful=action_successful,
            kubectl_exit_code=kubectl_exit_code,
            timestamp_utc=timestamp_utc,
            arranger_git_ref=git_ref,
            arranger_git_branch=git_branch,
            aws_caller_identity=aws_caller_identity,
            checksum_contract=DEFAULT_CHECKSUM_CONTRACT,
            build=build_meta,
            service_records=records,
            prune_missing=False,
        )
        index_key = self._index_key(environment=self.environment)
        records.append(
            {
                "bucket": self.bucket_name,
                "key": index_key,
                "environment": index_payload["environment"],
                "service": "_index",
                "run_id": index_payload["run_id"],
                "action": index_payload["action"],
                "action_successful": index_payload["action_successful"],
                "kubectl_exit_code": index_payload["kubectl_exit_code"],
                "timestamp_utc": index_payload["timestamp_utc"],
                "arranger_git_ref": index_payload["arranger_git_ref"],
                "arranger_git_branch": index_payload["arranger_git_branch"],
                "checksum_algorithm": index_payload["checksum_algorithm"],
                "checksum_basis": index_payload["checksum_basis"],
                "manifest_stats": {
                    "documents": index_payload["services_total_documents"]
                },
                "checksum": None,
            }
        )

        return records

    def compute_manifest_checksum(self, *, manifest_yaml: str) -> str:
        """
        Compute checksum for an arbitrary manifest YAML stream using the same
        canonicalization rules as S3 state writes (sorted docs, ephemeral labels removed).
        """
        documents = self._manifest_yaml_to_documents(manifest_yaml)
        documents = self._strip_ephemeral_labels(documents)
        return self._checksum_manifest_documents(documents)

    def compute_service_checksums(
        self, *, services: str, manifest_yaml: str
    ) -> list[dict[str, Any]]:
        """
        Compute per-service checksums from a generator output stream.

        Service attribution is based on generator section headers (`# <env>:<filename>`),
        matching the semantics of state uploads.
        """
        docs_by_service_raw, shared_raw = self._split_by_file_headers(
            environment=self.environment, manifest_yaml=manifest_yaml
        )
        docs_by_service = {
            service: self._strip_ephemeral_labels(docs)
            for service, docs in docs_by_service_raw.items()
        }
        shared = self._strip_ephemeral_labels(shared_raw)
        self._assert_no_shared_documents(shared)

        requested_services = self._parse_requested_services(services)
        if requested_services is None:
            services_to_report = sorted(docs_by_service.keys())
        else:
            services_to_report = requested_services

        rows: list[dict[str, Any]] = []
        for service in services_to_report:
            docs = docs_by_service[service] if service in docs_by_service else []
            normalized = self._sort_manifest_documents(docs)
            resources_total, resource_checksums_checksum, resource_rows = (
                self._resource_checksums(normalized)
            )
            rows.append(
                {
                    "service": service,
                    "documents": len(normalized),
                    "checksum": self._checksum_manifest_documents(normalized),
                    "resources_total": resources_total,
                    "resource_checksums_checksum": resource_checksums_checksum,
                    "resource_checksums": self._resource_checksums_by_kind_and_name(
                        resource_rows
                    ),
                }
            )
        return rows

    def manifest_change_since_last_apply(
        self, *, services: str, manifest_yaml: str
    ) -> dict[str, Any]:
        """
        Whether the manifest for `services` differs from the last apply recorded in
        `_index.json`, and how many resources moved. Reads S3 only, never the cluster.

        A service whose baseline is not reliable counts as changed: a failed earlier
        apply cannot show that the cluster matches this manifest. An all-services run
        also counts as changed when the index holds a service the manifest no longer
        renders; apply does not prune it, so its resources stay out of the counts. A
        resource count is None when the stored per-resource state of a changed service
        is missing.
        """
        rows = self.compute_service_checksums(
            services=services, manifest_yaml=manifest_yaml
        )
        previous_by_service = self.index_service_checksums()
        manifest_changed = False
        added: int | None = 0
        changed: int | None = 0
        if self._parse_requested_services(services) is None:
            rendered = {row["service"] for row in rows}
            if any(name not in rendered for name in previous_by_service):
                manifest_changed = True
        for row in rows:
            service = row["service"]
            previous = (
                previous_by_service[service] if service in previous_by_service else None
            )
            if (
                previous is not None
                and row["checksum"] == previous["checksum"]
                and self.index_service_baseline_is_reliable(previous)
            ):
                continue
            manifest_changed = True
            previous_resources: dict[str, str] | None = {}
            if previous is not None:
                state = self.get_service_state(service=service)
                if (
                    state is None
                    or "resource_checksums" not in state
                    or state["resource_checksums"] is None
                ):
                    previous_resources = None
                else:
                    previous_resources = self.resource_rows_to_kind_name_map(
                        resource_rows=state["resource_checksums"]
                    )
            if previous_resources is None:
                added = changed = None
            elif added is not None:
                new, moved = resource_change_counts(
                    local=row["resource_checksums"], previous=previous_resources
                )
                added += new
                changed += moved
        return {
            "manifest_changed": manifest_changed,
            "resources_added": added,
            "resources_changed": changed,
        }

    def _resource_checksums_by_kind_and_name(
        self, resource_rows: list[dict[str, str]]
    ) -> dict[str, str]:
        """
        Convert internal resource rows (`id`, `checksum`) into a friendly mapping.

        Primary key format: `<kind>/<name>`.
        If collisions occur within a service, key becomes `<kind>/<namespace>/<name>`
        (with `_cluster` for empty namespace).

        If collisions still occur (possible when resources differ only by `apiVersion`),
        key becomes `<kind>/<apiVersion>/<namespace>/<name>`.
        """
        parsed: list[tuple[str, str, str, str, str]] = []
        for row in resource_rows:
            rid = str(row["id"])
            checksum = str(row["checksum"])
            parts = rid.split("|", maxsplit=3)
            if len(parts) != 4:
                raise ValueError(f">> Invalid resource id format: {rid}.")
            api_version, kind, namespace, name = parts
            parsed.append((api_version, kind, namespace, name, checksum))

        base_counts: dict[str, int] = {}
        for _api_version, kind, _namespace, name, _checksum in parsed:
            base_key = f"{kind}/{name}"
            base_counts[base_key] = (
                base_counts[base_key] + 1 if base_key in base_counts else 1
            )

        stage1: list[tuple[str, tuple[str, str, str, str, str]]] = []
        for api_version, kind, namespace, name, checksum in parsed:
            base_key = f"{kind}/{name}"
            if base_counts[base_key] == 1:
                key1 = base_key
            else:
                ns = namespace if namespace else "_cluster"
                key1 = f"{kind}/{ns}/{name}"
            stage1.append((key1, (api_version, kind, namespace, name, checksum)))

        chosen_counts: dict[str, int] = {}
        for key1, _row in stage1:
            chosen_counts[key1] = (
                chosen_counts[key1] + 1 if key1 in chosen_counts else 1
            )

        out: dict[str, str] = {}
        for key1, row in stage1:
            api_version, kind, namespace, name, checksum = row
            if chosen_counts[key1] == 1:
                key = key1
            else:
                ns = namespace if namespace else "_cluster"
                key = f"{kind}/{api_version}/{ns}/{name}"
                if key in out:
                    raise ValueError(
                        f">> Resource key collision after disambiguation: {key}."
                    )
            out[key] = checksum

        return dict(sorted(out.items(), key=lambda x: x[0]))

    def get_index_state(self) -> dict[str, Any] | None:
        payload, _etag = self._get_index_state_with_etag()
        return payload

    def _get_index_state_with_etag(self) -> tuple[dict[str, Any] | None, str | None]:
        return self._get_json_from_s3_with_etag(
            key=self._index_key(environment=self.environment)
        )

    def index_unhealthy_reasons(
        self, *, index_payload: dict[str, Any] | None = None
    ) -> list[str]:
        """
        Human-readable reasons the index is not a healthy apply baseline.

        Empty list means healthy. Callers that already treat a missing index as
        changed should pass a non-None payload (or handle None themselves).
        """
        payload = index_payload if index_payload is not None else self.get_index_state()
        if payload is None:
            return ["index is missing"]

        reasons: list[str] = []
        required = ("action", "action_successful", "kubectl_exit_code")
        missing = [k for k in required if k not in payload]
        if missing:
            reasons.append(f"top-level missing fields: {','.join(missing)}")
            return reasons

        action = str(payload["action"])
        action_successful = bool(payload["action_successful"])
        kubectl_exit_code = int(payload["kubectl_exit_code"])
        if not (action == "apply" and action_successful and kubectl_exit_code == 0):
            reasons.append(
                "top-level "
                f"action={action}, action_successful={action_successful}, "
                f"kubectl_exit_code={kubectl_exit_code}"
            )

        if "services" not in payload:
            return reasons
        services_raw = payload["services"]
        if not isinstance(services_raw, list):
            reasons.append("services is not a list")
            return reasons

        unreliable: list[str] = []
        for item in services_raw:
            if not isinstance(item, dict):
                reasons.append("services contains a non-dict item")
                return reasons
            if "service" not in item:
                reasons.append("services item missing service")
                continue
            service = str(item["service"])
            if not self.index_service_baseline_is_reliable(item):
                detail_parts: list[str] = []
                if "action" in item:
                    detail_parts.append(f"action={item['action']}")
                if "action_successful" in item:
                    detail_parts.append(
                        f"action_successful={bool(item['action_successful'])}"
                    )
                if "kubectl_exit_code" in item:
                    detail_parts.append(
                        f"kubectl_exit_code={int(item['kubectl_exit_code'])}"
                    )
                detail = (
                    ", ".join(detail_parts) if detail_parts else "unreliable baseline"
                )
                unreliable.append(f"{service} ({detail})")
        if unreliable:
            reasons.append(
                "unreliable per-service baseline: " + ", ".join(sorted(unreliable))
            )
        return reasons

    def index_is_healthy(self, *, index_payload: dict[str, Any] | None = None) -> bool:
        """
        Return True when `<environment>/_index.json` is a reliable apply baseline.

        Top-level fields must show a successful apply. Schema v4 also stores per-service
        `action` / `action_successful` / `kubectl_exit_code`: any service still marked
        unsuccessful (e.g. left behind after a failed apply, then a successful partial
        apply flipped only the top-level) makes the index unhealthy so auto-deploy
        cannot treat failed-run checksums as “unchanged”.
        """
        return not self.index_unhealthy_reasons(index_payload=index_payload)

    def get_service_state(self, *, service: str) -> dict[str, Any] | None:
        key = self._key_for_service(environment=self.environment, service=service)
        return self._get_json_from_s3(key=key)

    def resource_rows_to_kind_name_map(
        self, *, resource_rows: list[dict[str, Any]]
    ) -> dict[str, str]:
        """
        Convert a `resource_checksums` list from the service payload into a mapping.

        Output keys are stable and human-friendly:
        - primary: `<kind>/<name>`
        - if collisions occur: `<kind>/<namespace>/<name>` (namespace uses `_cluster` when empty)
        - if collisions still occur: `<kind>/<apiVersion>/<namespace>/<name>`
        """
        if not isinstance(resource_rows, list):
            raise ValueError(">> resource_rows must be a list.")
        normalized: list[dict[str, str]] = []
        for row in resource_rows:
            if not isinstance(row, dict):
                raise ValueError(">> resource_rows item is not a dict.")
            normalized.append({"id": str(row["id"]), "checksum": str(row["checksum"])})
        return self._resource_checksums_by_kind_and_name(normalized)

    def index_service_checksums(
        self, *, index_payload: dict[str, Any] | None = None
    ) -> dict[str, dict[str, Any]]:
        """
        Return a service->metadata mapping based on `<environment>/_index.json`.

        Shape:
        {
          "svc-a": {"key": "...", "checksum": "...", "documents": 12},
          ...
        }
        """
        payload = index_payload if index_payload is not None else self.get_index_state()
        if payload is None:
            return {}

        services_raw = payload["services"]
        if not isinstance(services_raw, list):
            raise ValueError(">> Invalid index payload: services is not a list.")

        out: dict[str, dict[str, Any]] = {}
        for item in services_raw:
            if not isinstance(item, dict):
                raise ValueError(
                    ">> Invalid index payload: services item is not a dict."
                )
            service = str(item["service"])
            entry: dict[str, Any] = {
                "key": str(item["key"]),
                "checksum": item["checksum"],
                "documents": int(item["documents"]),
                "resources_total": (
                    int(item["resources_total"]) if "resources_total" in item else None
                ),
                "resource_checksums_checksum": (
                    item["resource_checksums_checksum"]
                    if "resource_checksums_checksum" in item
                    else None
                ),
            }
            if "action_successful" in item:
                entry["action_successful"] = bool(item["action_successful"])
            if "action" in item:
                entry["action"] = str(item["action"])
            if "kubectl_exit_code" in item:
                entry["kubectl_exit_code"] = int(item["kubectl_exit_code"])
            out[service] = entry
        return out

    @staticmethod
    def index_service_baseline_is_reliable(service_meta: dict[str, Any]) -> bool:
        """
        True when an index service row is safe to treat as an applied baseline.

        Failed apply/delete rows keep intended checksums; matching them must not
        skip redeploy.
        """
        if "action" in service_meta and str(service_meta["action"]) != "apply":
            return False
        if "action_successful" in service_meta and not bool(
            service_meta["action_successful"]
        ):
            return False
        if (
            "kubectl_exit_code" in service_meta
            and int(service_meta["kubectl_exit_code"]) != 0
        ):
            return False
        return True

    def _parse_requested_services(self, services: str) -> list[str] | None:
        parts = [s.strip().lower() for s in services.split(",") if s.strip()]
        if not parts:
            raise ValueError(">> services must not be empty.")
        if parts == ["all-services"]:
            return None
        if "all-services" in parts:
            raise ValueError(
                ">> services must be either 'all-services' or a list of services."
            )
        unique = []
        for s in parts:
            if s not in unique:
                unique.append(s)
        return unique

    def _build_payload(
        self,
        *,
        environment: str,
        service: str,
        action: str,
        action_successful: bool,
        kubectl_exit_code: int,
        timestamp_utc: str,
        arranger_git_ref: str,
        arranger_git_branch: str,
        additional_env: dict[str, str],
        aws_caller_identity: dict[str, str] | None,
        manifest: list[Any] | None,
        checksum_contract: ManifestStateChecksumContract,
        build: dict[str, str] | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": 3,
            "environment": environment,
            "service": service,
            "run_id": self.run_id,
            "action": action,
            "action_successful": action_successful,
            "kubectl_exit_code": kubectl_exit_code,
            "timestamp_utc": timestamp_utc,
            "arranger_git_ref": arranger_git_ref,
            "arranger_git_branch": arranger_git_branch,
            "additional_env": dict(additional_env),
            "aws_caller_identity": (
                dict(aws_caller_identity) if aws_caller_identity else None
            ),
            "checksum_algorithm": checksum_contract.algorithm,
            "checksum_basis": checksum_contract.basis,
            "checksum_excludes": copy.deepcopy(checksum_contract.excludes),
        }

        if build:
            payload["build"] = dict(build)

        if manifest is None:
            payload["manifest"] = None
            payload["checksum"] = None
            payload["resources_total"] = None
            payload["resource_checksums_checksum"] = None
            payload["resource_checksums"] = None
            payload["image_tags"] = []
            payload["resource_kinds"] = []
            payload["ingress_hosts"] = []
            payload["secrets"] = []
            return payload

        normalized_manifest = self._sort_manifest_documents(manifest)
        payload["manifest"] = normalized_manifest
        payload["image_tags"] = manifest_image_tags(normalized_manifest)
        payload["resource_kinds"] = manifest_resource_kinds(normalized_manifest)
        payload["ingress_hosts"] = manifest_ingress_hosts(normalized_manifest)
        payload["secrets"] = manifest_secrets(normalized_manifest)
        payload["manifest_stats"] = {"documents": len(normalized_manifest)}
        payload["checksum"] = self._checksum_manifest_documents(normalized_manifest)
        (
            payload["resources_total"],
            payload["resource_checksums_checksum"],
            payload["resource_checksums"],
        ) = self._resource_checksums(normalized_manifest)
        return payload

    def _payload_record(
        self, *, bucket: str, key: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "bucket": bucket,
            "key": key,
            "environment": payload["environment"],
            "service": payload["service"],
            "run_id": payload["run_id"],
            "action": payload["action"],
            "action_successful": payload["action_successful"],
            "kubectl_exit_code": payload["kubectl_exit_code"],
            "timestamp_utc": payload["timestamp_utc"],
            "arranger_git_ref": payload["arranger_git_ref"],
            "arranger_git_branch": payload["arranger_git_branch"],
            "checksum_algorithm": payload["checksum_algorithm"],
            "checksum_basis": payload["checksum_basis"],
        }

        if "manifest_stats" in payload:
            record["manifest_stats"] = payload["manifest_stats"]
        else:
            record["manifest_stats"] = None

        record["checksum"] = payload["checksum"]
        record["resources_total"] = payload["resources_total"]
        record["resource_checksums_checksum"] = payload["resource_checksums_checksum"]
        record["image_tags"] = payload["image_tags"]
        record["resource_kinds"] = payload["resource_kinds"]
        record["ingress_hosts"] = payload["ingress_hosts"]
        record["secrets"] = payload["secrets"]
        return record

    def _index_key(self, *, environment: str) -> str:
        return f"{environment}/_index.json"

    def _index_service_entry_from_record(
        self, *, record: dict[str, Any]
    ) -> dict[str, Any]:
        manifest_stats = record["manifest_stats"] if record["manifest_stats"] else {}
        docs = (
            int(manifest_stats["documents"])
            if "documents" in manifest_stats and manifest_stats["documents"] is not None
            else 0
        )
        resources_total = (
            int(record["resources_total"])
            if record["resources_total"] is not None
            else 0
        )
        return {
            "service": record["service"],
            "key": record["key"],
            "checksum": record["checksum"],
            "documents": docs,
            "resources_total": resources_total,
            "resource_checksums_checksum": record["resource_checksums_checksum"],
            "run_id": record["run_id"],
            "action": record["action"],
            "action_successful": record["action_successful"],
            "kubectl_exit_code": record["kubectl_exit_code"],
            "timestamp_utc": record["timestamp_utc"],
            "arranger_git_ref": record["arranger_git_ref"],
            "arranger_git_branch": record["arranger_git_branch"],
            "image_tags": record["image_tags"],
            "resource_kinds": record["resource_kinds"],
            "ingress_hosts": record["ingress_hosts"],
            "secrets": record["secrets"],
        }

    def _merge_index_services(
        self,
        *,
        previous_index: dict[str, Any] | None,
        service_records: list[dict[str, Any]],
        action: str,
        action_successful: bool,
        prune_missing: bool,
    ) -> list[dict[str, Any]]:
        """
        Build a stand-level services list: keep prior index entries, upsert this run.

        Successful delete removes the touched services; failed delete / apply upserts.
        When prune_missing is True (successful all-services apply), drop any prior
        services not present in this run so generation removals do not leave
        index-only orphans that forever look "changed" to auto-deploy compare.
        Checksum fields keep the same consumer shape as before.
        """
        by_service: dict[str, dict[str, Any]] = {}
        if previous_index is not None and "services" in previous_index:
            previous_services = previous_index["services"]
            if not isinstance(previous_services, list):
                raise ValueError(">> Invalid previous index: services is not a list.")
            for item in previous_services:
                if not isinstance(item, dict):
                    raise ValueError(
                        ">> Invalid previous index: services item is not a dict."
                    )
                by_service[str(item["service"])] = dict(item)

        remove_on_success = action == "delete" and action_successful
        current_services: set[str] = set()
        for record in service_records:
            service = str(record["service"])
            current_services.add(service)
            if remove_on_success:
                by_service.pop(service, None)
                continue
            by_service[service] = self._index_service_entry_from_record(record=record)

        if prune_missing:
            for name in list(by_service.keys()):
                if name not in current_services:
                    by_service.pop(name, None)

        return [by_service[name] for name in sorted(by_service.keys())]

    def _build_index_payload(
        self,
        *,
        previous_index: dict[str, Any] | None,
        action: str,
        action_successful: bool,
        kubectl_exit_code: int,
        timestamp_utc: str,
        arranger_git_ref: str,
        arranger_git_branch: str,
        aws_caller_identity: dict[str, str] | None,
        checksum_contract: ManifestStateChecksumContract,
        build: dict[str, str] | None,
        service_records: list[dict[str, Any]],
        prune_missing: bool = False,
    ) -> dict[str, Any]:
        services = self._merge_index_services(
            previous_index=previous_index,
            service_records=service_records,
            action=action,
            action_successful=action_successful,
            prune_missing=prune_missing,
        )
        total_docs = 0
        total_resources = 0
        for entry in services:
            total_docs += (
                int(entry["documents"]) if entry["documents"] is not None else 0
            )
            total_resources += (
                int(entry["resources_total"])
                if entry["resources_total"] is not None
                else 0
            )

        payload: dict[str, Any] = {
            "schema_version": 4,
            "environment": self.environment,
            "run_id": self.run_id,
            "action": action,
            "action_successful": action_successful,
            "kubectl_exit_code": kubectl_exit_code,
            "timestamp_utc": timestamp_utc,
            "arranger_git_ref": arranger_git_ref,
            "arranger_git_branch": arranger_git_branch,
            "aws_caller_identity": (
                dict(aws_caller_identity) if aws_caller_identity else None
            ),
            "checksum_algorithm": checksum_contract.algorithm,
            "checksum_basis": checksum_contract.basis,
            "checksum_excludes": copy.deepcopy(checksum_contract.excludes),
            "services": services,
            "services_total": len(services),
            "services_total_documents": total_docs,
            "services_total_resources": total_resources,
        }
        if build:
            payload["build"] = dict(build)
        return payload

    def _write_merged_index(
        self,
        *,
        action: str,
        action_successful: bool,
        kubectl_exit_code: int,
        timestamp_utc: str,
        arranger_git_ref: str,
        arranger_git_branch: str,
        aws_caller_identity: dict[str, str] | None,
        checksum_contract: ManifestStateChecksumContract,
        build: dict[str, str] | None,
        service_records: list[dict[str, Any]],
        prune_missing: bool,
    ) -> dict[str, Any]:
        """
        Merge this run into `_index.json` with S3 conditional put (CAS).

        Overlapping apply/delete for the same environment re-read and re-merge on
        412/409 so a later writer cannot drop earlier upserts from a stale base.
        """
        index_key = self._index_key(environment=self.environment)
        last_conflict: Exception | None = None
        for attempt in range(1, _INDEX_CAS_MAX_ATTEMPTS + 1):
            previous_index, etag = self._get_index_state_with_etag()
            payload = self._build_index_payload(
                previous_index=previous_index,
                action=action,
                action_successful=action_successful,
                kubectl_exit_code=kubectl_exit_code,
                timestamp_utc=timestamp_utc,
                arranger_git_ref=arranger_git_ref,
                arranger_git_branch=arranger_git_branch,
                aws_caller_identity=aws_caller_identity,
                checksum_contract=checksum_contract,
                build=build,
                service_records=service_records,
                prune_missing=prune_missing,
            )
            try:
                if etag is None:
                    self._put_json_to_s3(
                        key=index_key, payload=payload, if_none_match="*"
                    )
                else:
                    self._put_json_to_s3(key=index_key, payload=payload, if_match=etag)
                return payload
            except ManifestIndexCasConflict as exc:
                last_conflict = exc
                continue
        raise RuntimeError(
            f">> Failed to write merged index s3://{self.bucket_name}/{index_key} "
            f"after {_INDEX_CAS_MAX_ATTEMPTS} CAS attempts "
            f"(last conflict: {last_conflict})."
        ) from last_conflict

    def _timestamp_utc(self) -> str:
        dt = datetime.now(timezone.utc).replace(microsecond=0)
        return dt.isoformat().replace("+00:00", "Z")

    def _build_metadata(self) -> dict[str, str] | None:
        out: dict[str, str] = {}
        for key in (
            "CODEBUILD_BUILD_ID",
            "CODEBUILD_BUILD_ARN",
            "CODEBUILD_BUILD_NUMBER",
            "CODEBUILD_INITIATOR",
            "CODEBUILD_SOURCE_REPO_URL",
            "CODEBUILD_WEBHOOK_EVENT",
        ):
            value = os.getenv(key)
            if value:
                out[key.lower()] = value
        return out or None

    def _git_ref(self) -> str:
        return os.getenv("ARRANGER_GIT_REF", "")

    def _git_branch(self) -> str:
        return os.getenv("ARRANGER_GIT_BRANCH", "")

    def _key_for_service(self, *, environment: str, service: str) -> str:
        return f"{environment}/{service}.json"

    def _put_json_to_s3(
        self,
        *,
        key: str,
        payload: dict[str, Any],
        if_match: str | None = None,
        if_none_match: str | None = None,
    ) -> None:
        s3 = self._s3_client()
        put_kwargs: dict[str, Any] = {
            "Bucket": self.bucket_name,
            "Key": key,
            "Body": json.dumps(payload).encode("utf-8"),
            "ContentType": "application/json",
        }
        if if_match is not None:
            put_kwargs["IfMatch"] = if_match
        if if_none_match is not None:
            put_kwargs["IfNoneMatch"] = if_none_match
        try:
            s3.client.put_object(**put_kwargs)
        except ClientError as e:
            if self._is_s3_cas_conflict(e):
                raise ManifestIndexCasConflict(
                    f">> Conditional put conflict for s3://{self.bucket_name}/{key}: {e}."
                ) from e
            raise RuntimeError(
                f">> Error writing {key} to S3 bucket {self.bucket_name}: {e}."
            ) from e

    @staticmethod
    def _is_s3_cas_conflict(error: ClientError) -> bool:
        code = None
        try:
            code = str(error.response["Error"]["Code"])
        except Exception:
            code = None
        if code in {
            "PreconditionFailed",
            "412",
            "ConditionalRequestConflict",
            "409",
        }:
            return True
        http_status = None
        try:
            http_status = int(error.response["ResponseMetadata"]["HTTPStatusCode"])
        except Exception:
            http_status = None
        return http_status in {409, 412}

    def _get_json_from_s3(self, *, key: str) -> dict[str, Any] | None:
        payload, _etag = self._get_json_from_s3_with_etag(key=key)
        return payload

    def _get_json_from_s3_with_etag(
        self, *, key: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        s3 = self._s3_client()
        try:
            obj = s3.client.get_object(Bucket=self.bucket_name, Key=key)
            data = obj["Body"].read()
            payload = json.loads(data)
            if not isinstance(payload, dict):
                raise ValueError(
                    f">> Invalid JSON payload in s3://{self.bucket_name}/{key}."
                )
            etag = obj["ETag"] if "ETag" in obj else None
            if etag is not None:
                etag = str(etag)
            return payload, etag
        except ClientError as e:
            code = None
            try:
                code = e.response["Error"]["Code"]
            except Exception:
                code = None
            if code in {"NoSuchKey", "404"}:
                return None, None
            raise

    def _s3_client(self):
        if not self.bucket_name:
            raise ValueError(
                "An explicit S3 bucket is required to store manifest state."
            )
        from types import SimpleNamespace
        import boto3

        return SimpleNamespace(client=boto3.client("s3"))

    def _aws_caller_identity(self) -> dict[str, str] | None:
        # Project-independent operation: identity is not required for state storage.
        return None

    @staticmethod
    def _manifest_yaml_to_documents(manifest_content: str) -> list[Any]:
        docs = list(yaml.safe_load_all(manifest_content))
        return [doc for doc in docs if doc is not None]

    @staticmethod
    def _assert_no_shared_documents(documents: list[Any]) -> None:
        if not documents:
            return

        examples: list[str] = []
        for doc in documents[:10]:
            if not isinstance(doc, dict):
                examples.append(f"<non-dict:{type(doc).__name__}>")
                continue
            kind = doc["kind"] if "kind" in doc else "<no-kind>"
            name = "<no-name>"
            namespace = "<no-namespace>"
            if "metadata" in doc and isinstance(doc["metadata"], dict):
                meta = doc["metadata"]
                if "name" in meta:
                    name = meta["name"]
                if "namespace" in meta:
                    namespace = meta["namespace"]
            examples.append(f"{kind}/{namespace}/{name}")

        raise ValueError(
            ">> Found manifest documents outside per-service sections. "
            "This should not happen (shared must be empty). "
            f"Count={len(documents)} Examples={examples}."
        )

    def _split_by_file_headers(
        self, *, environment: str, manifest_yaml: str
    ) -> tuple[dict[str, list[Any]], list[Any]]:
        """
        Split the generator output stream into per-service document lists.

        The generator prints section headers like:
            ---
            # <environment>:<filename>
        followed by YAML docs (each doc prefixed by ---).

        We treat <filename> as the service source of truth and assign all docs
        in that section to the derived service name.
        """
        env = environment.strip().lower()
        header_re = re.compile(rf"^#\s*{re.escape(env)}:(?P<filename>.+?)\s*$")

        leading_lines: list[str] = []
        current_filename: str | None = None
        current_lines: list[str] = []
        sections: list[tuple[str, str]] = []

        for raw_line in manifest_yaml.splitlines(keepends=True):
            line = raw_line.rstrip("\n")
            m = header_re.match(line.strip())
            if m:
                if current_filename is not None:
                    sections.append((current_filename, "".join(current_lines)))
                current_filename = m.group("filename").strip()
                current_lines = [raw_line]
                continue

            if current_filename is None:
                leading_lines.append(raw_line)
                continue

            current_lines.append(raw_line)

        if current_filename is not None:
            sections.append((current_filename, "".join(current_lines)))

        by_service: dict[str, list[Any]] = {}

        for filename, section_text in sections:
            service = self._service_from_filename(filename)
            docs = self._manifest_yaml_to_documents(section_text)
            if service not in by_service:
                by_service[service] = []
            by_service[service].extend(docs)

        shared = self._manifest_yaml_to_documents("".join(leading_lines))
        by_service = {
            k: self._sort_manifest_documents(v) for k, v in by_service.items()
        }
        shared = self._sort_manifest_documents(shared)
        return by_service, shared

    def _service_from_filename(self, filename: str) -> str:
        name = filename.strip()
        if name.endswith(".k8s.yaml"):
            base = name[: -len(".k8s.yaml")]
        elif name.endswith(".yaml"):
            base = name[: -len(".yaml")]
        else:
            base = name
        return base.strip().lower()

    def _strip_ephemeral_labels(self, documents: list[Any]) -> list[Any]:
        docs = copy.deepcopy(documents)

        def _visit(obj: Any) -> None:
            if isinstance(obj, list):
                for item in obj:
                    _visit(item)
                return

            if not isinstance(obj, dict):
                return

            if "metadata" in obj and isinstance(obj["metadata"], dict):
                meta = obj["metadata"]
                if "labels" in meta and isinstance(meta["labels"], dict):
                    labels = meta["labels"]
                    for k in _EPHEMERAL_LABEL_KEYS:
                        if k in labels:
                            del labels[k]

            for v in obj.values():
                _visit(v)

        for doc in docs:
            _visit(doc)

        return docs

    def _checksum_manifest_documents(self, manifest_documents: list[Any]) -> str:
        canonical_json = json.dumps(
            self._sort_manifest_documents(manifest_documents),
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.md5(canonical_json.encode("utf-8")).hexdigest()

    def _sort_manifest_documents(self, manifest_documents: list[Any]) -> list[Any]:
        def _canonical_doc_digest(document: Any) -> str:
            canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
            return hashlib.md5(canonical.encode("utf-8")).hexdigest()

        def _sort_key(document: Any) -> tuple[str, str, str, str, str]:
            if not isinstance(document, dict):
                return ("", "", "", "", _canonical_doc_digest(document))

            metadata = document["metadata"] if "metadata" in document else None
            metadata = metadata if isinstance(metadata, dict) else {}

            return (
                str(document["apiVersion"]) if "apiVersion" in document else "",
                str(document["kind"]) if "kind" in document else "",
                str(metadata["namespace"]) if "namespace" in metadata else "",
                str(metadata["name"]) if "name" in metadata else "",
                _canonical_doc_digest(document),
            )

        return sorted(manifest_documents, key=_sort_key)

    def _resource_checksums(
        self, manifest_documents: list[Any]
    ) -> tuple[int, str, list[dict[str, str]]]:
        """
        Compute per-resource checksums and an aggregate checksum for a service.

        The aggregate checksum changes when any individual resource changes, while the
        per-resource list allows pinpointing which objects changed.
        """
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        resources_total = 0

        for doc in manifest_documents:
            if not isinstance(doc, dict):
                raise ValueError(
                    f">> Manifest document is not a dict: {type(doc).__name__}."
                )

            api_version = str(doc["apiVersion"])
            kind = str(doc["kind"])
            metadata = doc["metadata"]
            if not isinstance(metadata, dict):
                raise ValueError(">> Manifest metadata is not a dict.")
            name = str(metadata["name"])
            namespace = str(metadata["namespace"]) if "namespace" in metadata else ""

            identity = f"{api_version}|{kind}|{namespace}|{name}"
            if identity in seen:
                raise ValueError(
                    f">> Duplicate resource identity in manifest: {identity}."
                )
            seen.add(identity)

            canonical = json.dumps(doc, sort_keys=True, separators=(",", ":"))
            checksum = hashlib.md5(canonical.encode("utf-8")).hexdigest()
            rows.append({"id": identity, "checksum": checksum})
            resources_total += 1

        rows = sorted(rows, key=lambda x: x["id"])
        canonical_rows = json.dumps(rows, sort_keys=True, separators=(",", ":"))
        aggregate = hashlib.md5(canonical_rows.encode("utf-8")).hexdigest()
        return resources_total, aggregate, rows
