"""Portable manifest checksums with the Arranger state contract."""

import copy
import hashlib
import json
from typing import Any

import yaml

from arranger_globals.k8s_manifest_labels import K8S_EPHEMERAL_LABEL_KEYS

_EPHEMERAL_LABEL_KEYS = K8S_EPHEMERAL_LABEL_KEYS


class ManifestChecksums:
    """Canonical checksums; no storage backend or cluster access required."""

    def compute_manifest_checksum(self, *, manifest_yaml: str) -> str:
        documents = [
            doc for doc in yaml.safe_load_all(manifest_yaml) if doc is not None
        ]
        return self._checksum_manifest_documents(
            self._strip_ephemeral_labels(documents)
        )

    def compute_resources(self, *, manifest_yaml: str):
        documents = [
            doc for doc in yaml.safe_load_all(manifest_yaml) if doc is not None
        ]
        return self._resource_checksums(self._strip_ephemeral_labels(documents))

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
