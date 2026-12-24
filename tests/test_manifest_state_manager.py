import json

from arranger_automation.sdlc.k8s_manifest_state_manager import (
    K8sManifestStateManager,
    ManifestIndexCasConflict,
    manifest_change_payload,
    manifest_ingress_hosts,
    manifest_secrets,
    resource_change_counts,
)
from arranger_globals.k8s_manifest_labels import K8S_EPHEMERAL_LABEL_KEYS


def _doc(service_name: str | None, name: str) -> dict[str, object]:
    labels = {}
    if service_name is not None:
        labels["app.kubernetes.io/service_name"] = service_name
    labels["app.kubernetes.io/arranger_git_ref"] = "abc"
    labels["app.kubernetes.io/generated_at"] = "20260101T000000Z"
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": name, "namespace": "test", "labels": labels},
        "data": {"k": "v"},
    }


def test_timestamp_utc_format():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    ts = m._timestamp_utc()
    assert ts.endswith("Z")
    assert "." not in ts


def test_strip_ephemeral_labels_removes_known_keys():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    docs = [_doc("svc-a", "a")]
    stripped = m._strip_ephemeral_labels(docs)
    labels = stripped[0]["metadata"]["labels"]
    for k in K8S_EPHEMERAL_LABEL_KEYS:
        assert k not in labels


def test_strip_ephemeral_labels_removes_known_keys_nested_metadata_labels():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    doc = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": "x",
            "namespace": "test",
            "labels": {"app.kubernetes.io/arranger_git_ref": "abc"},
        },
        "spec": {
            "template": {
                "metadata": {
                    "labels": {
                        "app.kubernetes.io/generated_at": "20260101T000000Z",
                        "keep": "1",
                    }
                }
            }
        },
    }
    stripped = m._strip_ephemeral_labels([doc])
    top = stripped[0]["metadata"]["labels"]
    nested = stripped[0]["spec"]["template"]["metadata"]["labels"]
    assert "app.kubernetes.io/arranger_git_ref" not in top
    assert "app.kubernetes.io/generated_at" not in nested
    assert nested["keep"] == "1"


def test_split_by_service_label_creates_shared_bucket():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a")),
            "---",
            "# testenv:svc-b.k8s.yaml",
            "---",
            json.dumps(_doc(None, "b")),
        ]
    )
    by_service, shared = m._split_by_file_headers(
        environment="testenv", manifest_yaml=manifest_yaml
    )
    assert "svc-a" in by_service
    assert "svc-b" in by_service
    assert len(by_service["svc-a"]) == 1
    assert len(by_service["svc-b"]) == 1
    assert shared == []


def test_checksum_stable_when_document_order_changes():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    docs_a = [_doc("svc-a", "a"), _doc("svc-b", "b")]
    docs_b = [_doc("svc-b", "b"), _doc("svc-a", "a")]
    ca = m._checksum_manifest_documents(m._strip_ephemeral_labels(docs_a))
    cb = m._checksum_manifest_documents(m._strip_ephemeral_labels(docs_b))
    assert ca == cb


def test_compute_manifest_checksum_ignores_ephemeral_labels():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        [
            "---",
            json.dumps(_doc("svc-a", "a")),
        ]
    )
    checksum_a = m.compute_manifest_checksum(manifest_yaml=manifest_yaml)

    doc_changed = _doc("svc-a", "a")
    doc_changed["metadata"]["labels"]["app.kubernetes.io/arranger_git_ref"] = "zzz"
    manifest_yaml_changed = "\n".join(["---", json.dumps(doc_changed)])
    checksum_b = m.compute_manifest_checksum(manifest_yaml=manifest_yaml_changed)

    assert checksum_a == checksum_b


def test_compute_service_checksums_splits_by_headers():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a")),
            "---",
            "# testenv:svc-b.k8s.yaml",
            "---",
            json.dumps(_doc(None, "b")),
        ]
    )
    rows = m.compute_service_checksums(
        services="all-services", manifest_yaml=manifest_yaml
    )
    by_service = {r["service"]: r for r in rows}
    assert set(by_service.keys()) == {"svc-a", "svc-b"}
    assert by_service["svc-a"]["documents"] == 1
    assert by_service["svc-a"]["checksum"]
    assert by_service["svc-a"]["resources_total"] == 1
    assert by_service["svc-a"]["resource_checksums_checksum"]
    assert by_service["svc-a"]["resource_checksums"]["ConfigMap/a"]


def test_index_service_checksums_parses_index_payload(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    payload = {
        "schema_version": 1,
        "environment": "testenv",
        "run_id": "run1",
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "timestamp_utc": "2026-05-13T14:00:00Z",
        "arranger_git_ref": "gitref",
        "checksum_algorithm": "md5",
        "checksum_basis": "x",
        "checksum_excludes": {},
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "aaa",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "bbb",
            }
        ],
        "services_total": 1,
        "services_total_documents": 1,
    }
    out = m.index_service_checksums(index_payload=payload)
    assert out["svc-a"]["checksum"] == "aaa"
    assert out["svc-a"]["key"] == "testenv/svc-a.json"
    assert out["svc-a"]["documents"] == 1
    assert out["svc-a"]["resources_total"] == 1
    assert out["svc-a"]["resource_checksums_checksum"] == "bbb"


def test_index_is_healthy_requires_successful_apply():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    base = {"action": "apply", "action_successful": True, "kubectl_exit_code": 0}
    assert m.index_is_healthy(index_payload=dict(base)) is True

    assert (
        m.index_is_healthy(
            index_payload={
                "action": "apply",
                "action_successful": False,
                "kubectl_exit_code": 0,
            }
        )
        is False
    )
    assert (
        m.index_is_healthy(
            index_payload={
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 1,
            }
        )
        is False
    )
    assert (
        m.index_is_healthy(
            index_payload={
                "action": "delete",
                "action_successful": True,
                "kubectl_exit_code": 0,
            }
        )
        is False
    )
    assert m.index_is_healthy(index_payload={"action": "apply"}) is False


def test_index_is_healthy_rejects_failed_per_service_rows():
    """
    Successful partial apply must not hide leftover failed-apply checksums.

    Top-level healthy + per-service action_successful=False would otherwise let
    auto-deploy compare report unchanged and skip redeploy.
    """
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    healthy_top = {
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "services": [
            {
                "service": "svc-ok",
                "key": "testenv/svc-ok.json",
                "checksum": "ok",
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            },
            {
                "service": "svc-failed",
                "key": "testenv/svc-failed.json",
                "checksum": "failed-intent",
                "documents": 1,
                "action": "apply",
                "action_successful": False,
                "kubectl_exit_code": 1,
            },
        ],
    }
    assert m.index_is_healthy(index_payload=healthy_top) is False

    all_ok = {
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "services": [
            {
                "service": "svc-ok",
                "key": "testenv/svc-ok.json",
                "checksum": "ok",
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            }
        ],
    }
    assert m.index_is_healthy(index_payload=all_ok) is True

    # Legacy index rows without per-service outcome fields stay valid.
    legacy = {
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "a",
                "documents": 1,
            }
        ],
    }
    assert m.index_is_healthy(index_payload=legacy) is True


def test_index_unhealthy_reasons_reports_failed_per_service_when_top_level_ok():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    payload = {
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "services": [
            {
                "service": "svc-ok",
                "key": "testenv/svc-ok.json",
                "checksum": "ok",
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            },
            {
                "service": "svc-failed",
                "key": "testenv/svc-failed.json",
                "checksum": "failed-intent",
                "documents": 1,
                "action": "apply",
                "action_successful": False,
                "kubectl_exit_code": 1,
            },
        ],
    }
    reasons = m.index_unhealthy_reasons(index_payload=payload)
    assert reasons
    joined = "; ".join(reasons)
    assert "top-level" not in joined
    assert "svc-failed" in joined
    assert "action_successful=False" in joined
    assert (
        m.index_unhealthy_reasons(
            index_payload={
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
                "services": [
                    {
                        "service": "svc-ok",
                        "checksum": "ok",
                        "documents": 1,
                        "key": "testenv/svc-ok.json",
                        "action": "apply",
                        "action_successful": True,
                        "kubectl_exit_code": 0,
                    }
                ],
            }
        )
        == []
    )


def test_index_service_baseline_is_reliable():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    assert (
        m.index_service_baseline_is_reliable(
            {"checksum": "x", "action": "apply", "action_successful": True}
        )
        is True
    )
    assert (
        m.index_service_baseline_is_reliable(
            {
                "checksum": "x",
                "action": "apply",
                "action_successful": False,
                "kubectl_exit_code": 1,
            }
        )
        is False
    )
    assert m.index_service_baseline_is_reliable({"checksum": "x"}) is True


def test_resource_rows_to_kind_name_map_disambiguates_api_version_collisions():
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    out = m.resource_rows_to_kind_name_map(
        resource_rows=[
            {"id": "v1|ConfigMap|test|same", "checksum": "aaa"},
            {"id": "v2|ConfigMap|test|same", "checksum": "bbb"},
        ]
    )
    assert out["ConfigMap/v1/test/same"] == "aaa"
    assert out["ConfigMap/v2/test/same"] == "bbb"
    assert len(out) == 2


def test_upload_apply_state_merges_previous_index_services(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run2")
    written = {}

    previous_index = {
        "schema_version": 3,
        "environment": "testenv",
        "run_id": "run1",
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "timestamp_utc": "2026-05-13T13:00:00Z",
        "arranger_git_ref": "old",
        "arranger_git_branch": "main",
        "checksum_algorithm": "md5",
        "checksum_basis": "x",
        "checksum_excludes": {},
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "old-a",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "old-a-res",
                "run_id": "run1",
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
                "timestamp_utc": "2026-05-13T13:00:00Z",
            },
            {
                "service": "svc-b",
                "key": "testenv/svc-b.json",
                "checksum": "old-b",
                "documents": 2,
                "resources_total": 2,
                "resource_checksums_checksum": "old-b-res",
                "run_id": "run1",
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
                "timestamp_utc": "2026-05-13T13:00:00Z",
            },
        ],
        "services_total": 2,
        "services_total_documents": 3,
        "services_total_resources": 3,
    }

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(
        m, "_get_index_state_with_etag", lambda: (previous_index, '"e0"')
    )
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref2")
    monkeypatch.setattr(m, "_git_branch", lambda: "branch2")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T15:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a2")),
        ]
    )
    m.upload_apply_state(
        services="svc-a",
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )

    index_payload = written["testenv/_index.json"]
    assert index_payload["schema_version"] == 4
    assert index_payload["run_id"] == "run2"
    assert index_payload["action"] == "apply"
    by_service = {s["service"]: s for s in index_payload["services"]}
    assert set(by_service) == {"svc-a", "svc-b"}
    assert by_service["svc-b"]["checksum"] == "old-b"
    assert by_service["svc-b"]["run_id"] == "run1"
    assert by_service["svc-a"]["run_id"] == "run2"
    assert by_service["svc-a"]["action"] == "apply"
    assert by_service["svc-a"]["action_successful"] is True
    assert by_service["svc-a"]["timestamp_utc"] == "2026-05-13T15:00:00Z"
    assert by_service["svc-a"]["checksum"] != "old-a"
    assert index_payload["services_total"] == 2
    # Checksum consumer shape unchanged.
    checksums = m.index_service_checksums(index_payload=index_payload)
    assert checksums["svc-a"]["checksum"] == by_service["svc-a"]["checksum"]
    assert checksums["svc-b"]["checksum"] == "old-b"


def test_upload_apply_all_services_prunes_index_orphans(monkeypatch):
    """
    Full-stand apply must drop services that left generation.

    Otherwise compare treats index-only services as changed forever and
    auto-deploy re-applies indefinitely without an explicit delete.
    """
    m = K8sManifestStateManager(environment="testenv", run_id="run4")
    written = {}
    previous_index = {
        "schema_version": 4,
        "environment": "testenv",
        "run_id": "run1",
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "timestamp_utc": "2026-05-13T13:00:00Z",
        "arranger_git_ref": "old",
        "arranger_git_branch": "main",
        "checksum_algorithm": "md5",
        "checksum_basis": "x",
        "checksum_excludes": {},
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "old-a",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "ra",
            },
            {
                "service": "svc-orphan",
                "key": "testenv/svc-orphan.json",
                "checksum": "orphan",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "ro",
            },
        ],
        "services_total": 2,
        "services_total_documents": 2,
        "services_total_resources": 2,
    }

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(
        m, "_get_index_state_with_etag", lambda: (previous_index, '"e0"')
    )
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref4")
    monkeypatch.setattr(m, "_git_branch", lambda: "branch4")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T17:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a")),
        ]
    )
    m.upload_apply_state(
        services="all-services",
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )

    index_payload = written["testenv/_index.json"]
    assert {s["service"] for s in index_payload["services"]} == {"svc-a"}
    assert index_payload["services_total"] == 1


def test_upload_apply_all_services_failed_keeps_index_orphans(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run5")
    written = {}
    previous_index = {
        "schema_version": 4,
        "environment": "testenv",
        "run_id": "run1",
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "timestamp_utc": "2026-05-13T13:00:00Z",
        "arranger_git_ref": "old",
        "arranger_git_branch": "main",
        "checksum_algorithm": "md5",
        "checksum_basis": "x",
        "checksum_excludes": {},
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "old-a",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "ra",
            },
            {
                "service": "svc-orphan",
                "key": "testenv/svc-orphan.json",
                "checksum": "orphan",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "ro",
            },
        ],
        "services_total": 2,
        "services_total_documents": 2,
        "services_total_resources": 2,
    }

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(
        m, "_get_index_state_with_etag", lambda: (previous_index, '"e0"')
    )
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref5")
    monkeypatch.setattr(m, "_git_branch", lambda: "branch5")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T18:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a")),
        ]
    )
    m.upload_apply_state(
        services="all-services",
        manifest_yaml=manifest_yaml,
        action_successful=False,
        kubectl_exit_code=1,
    )

    index_payload = written["testenv/_index.json"]
    assert {s["service"] for s in index_payload["services"]} == {"svc-a", "svc-orphan"}


def test_write_merged_index_retries_on_cas_conflict(monkeypatch):
    """
    Concurrent writers must re-read and re-merge on If-Match failure.

    Otherwise a later put from a stale base drops the earlier run's upserts while
    per-service objects already exist in S3.
    """
    m = K8sManifestStateManager(environment="testenv", run_id="run-b")
    written = {}
    base_v0 = {
        "schema_version": 4,
        "environment": "testenv",
        "run_id": "run0",
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "timestamp_utc": "2026-05-13T12:00:00Z",
        "arranger_git_ref": "old",
        "arranger_git_branch": "main",
        "checksum_algorithm": "md5",
        "checksum_basis": "x",
        "checksum_excludes": {},
        "services": [],
        "services_total": 0,
        "services_total_documents": 0,
        "services_total_resources": 0,
    }
    # After concurrent run-A wrote svc-a into the index.
    base_after_a = {
        **base_v0,
        "run_id": "run-a",
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "from-a",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "ra",
                "run_id": "run-a",
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
                "timestamp_utc": "2026-05-13T12:30:00Z",
            }
        ],
        "services_total": 1,
        "services_total_documents": 1,
        "services_total_resources": 1,
    }
    reads = {"n": 0}
    puts = {"n": 0}

    def _get_index_state_with_etag():
        reads["n"] += 1
        if reads["n"] == 1:
            return base_v0, '"e0"'
        return base_after_a, '"e1"'

    def _put_json_to_s3(*, key, payload, if_match=None, if_none_match=None, **_kwargs):
        if key.endswith("/_index.json"):
            puts["n"] += 1
            if puts["n"] == 1:
                assert if_match == '"e0"'
                raise ManifestIndexCasConflict("stale etag")
            assert if_match == '"e1"'
            written[key] = payload
            return
        written[key] = payload

    monkeypatch.setattr(m, "_get_index_state_with_etag", _get_index_state_with_etag)
    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref-b")
    monkeypatch.setattr(m, "_git_branch", lambda: "branch-b")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T13:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-b.k8s.yaml",
            "---",
            json.dumps(_doc(None, "b")),
        ]
    )
    m.upload_apply_state(
        services="svc-b",
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )

    assert puts["n"] == 2
    assert reads["n"] == 2
    index_payload = written["testenv/_index.json"]
    assert {s["service"] for s in index_payload["services"]} == {"svc-a", "svc-b"}
    by_service = {s["service"]: s for s in index_payload["services"]}
    assert by_service["svc-a"]["checksum"] == "from-a"
    assert by_service["svc-b"]["run_id"] == "run-b"


def test_upload_delete_state_removes_service_from_merged_index(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run3")
    written = {}
    previous_index = {
        "schema_version": 4,
        "environment": "testenv",
        "run_id": "run2",
        "action": "apply",
        "action_successful": True,
        "kubectl_exit_code": 0,
        "timestamp_utc": "2026-05-13T15:00:00Z",
        "arranger_git_ref": "gitref2",
        "arranger_git_branch": "branch2",
        "checksum_algorithm": "md5",
        "checksum_basis": "x",
        "checksum_excludes": {},
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "aaa",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "ra",
            },
            {
                "service": "svc-b",
                "key": "testenv/svc-b.json",
                "checksum": "bbb",
                "documents": 1,
                "resources_total": 1,
                "resource_checksums_checksum": "rb",
            },
        ],
        "services_total": 2,
        "services_total_documents": 2,
        "services_total_resources": 2,
    }

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(
        m, "_get_index_state_with_etag", lambda: (previous_index, '"e0"')
    )
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref3")
    monkeypatch.setattr(m, "_git_branch", lambda: "branch3")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T16:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    m.upload_delete_state(
        services="svc-a",
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )

    index_payload = written["testenv/_index.json"]
    assert index_payload["schema_version"] == 4
    assert index_payload["action"] == "delete"
    assert {s["service"] for s in index_payload["services"]} == {"svc-b"}
    assert index_payload["services_total"] == 1


def test_upload_apply_state_writes_per_service_and_shared_payloads(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")

    written = {}

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(m, "_get_index_state_with_etag", lambda: (None, None))
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref")
    monkeypatch.setattr(m, "_git_branch", lambda: "gitbranch")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T14:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: {"codebuild_build_id": "1"})
    monkeypatch.setattr(
        m,
        "_aws_caller_identity",
        lambda: {"account": "111", "arn": "arn:aws:iam::111:user/x", "user_id": "A"},
    )

    # Generator output groups docs by section header: "# <env>:<filename>"
    # We intentionally omit service labels in metadata and rely on the header.
    doc_a = _doc(None, "a")
    doc_b = _doc(None, "b")
    shared_doc = _doc(None, "shared")
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(doc_a),
            "---",
            "# testenv:svc-b.k8s.yaml",
            "---",
            json.dumps(doc_b),
        ]
    )

    m.upload_apply_state(
        services="svc-a,svc-b",
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )

    assert "testenv/svc-a.json" in written
    assert "testenv/svc-b.json" in written
    assert "testenv/shared.json" not in written
    assert "testenv/_index.json" in written

    payload = written["testenv/svc-a.json"]
    assert payload["schema_version"] == 3
    assert payload["environment"] == "testenv"
    assert payload["service"] == "svc-a"
    assert payload["run_id"] == "run1"
    assert payload["action"] == "apply"
    assert payload["action_successful"] is True
    assert payload["kubectl_exit_code"] == 0
    assert payload["timestamp_utc"] == "2026-05-13T14:00:00Z"
    assert payload["arranger_git_ref"] == "gitref"
    assert payload["arranger_git_branch"] == "gitbranch"
    assert payload["aws_caller_identity"] == {
        "account": "111",
        "arn": "arn:aws:iam::111:user/x",
        "user_id": "A",
    }
    assert payload["additional_env"] == {"INCLUDE_EPHEMERAL_LABELS": "false"}
    assert isinstance(payload["manifest"], list)
    assert payload["checksum_algorithm"] == "md5"
    assert payload["checksum"] is not None
    assert payload["resources_total"] == len(payload["manifest"])
    assert isinstance(payload["resource_checksums_checksum"], str)
    assert payload["resource_checksums_checksum"]
    assert isinstance(payload["resource_checksums"], list)
    assert len(payload["resource_checksums"]) == len(payload["manifest"])
    assert all("id" in x and "checksum" in x for x in payload["resource_checksums"])

    index_payload = written["testenv/_index.json"]
    assert index_payload["schema_version"] == 4
    assert index_payload["environment"] == "testenv"
    assert index_payload["run_id"] == "run1"
    assert index_payload["action"] == "apply"
    assert index_payload["action_successful"] is True
    assert index_payload["kubectl_exit_code"] == 0
    assert index_payload["arranger_git_ref"] == "gitref"
    assert index_payload["arranger_git_branch"] == "gitbranch"
    assert index_payload["aws_caller_identity"] == {
        "account": "111",
        "arn": "arn:aws:iam::111:user/x",
        "user_id": "A",
    }
    assert index_payload["services_total"] == 2
    assert {s["service"] for s in index_payload["services"]} == {"svc-a", "svc-b"}
    for svc in index_payload["services"]:
        assert svc["action"] == "apply"
        assert svc["action_successful"] is True
        assert svc["run_id"] == "run1"
        assert svc["timestamp_utc"] == "2026-05-13T14:00:00Z"
        assert svc["arranger_git_ref"] == "gitref"
        assert svc["arranger_git_branch"] == "gitbranch"


def _workload(name: str, image_tags: str) -> dict[str, object]:
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": name, "namespace": "test"},
        "spec": {
            "template": {
                "metadata": {"annotations": {"image.tags": image_tags}},
                "spec": {"containers": [{"name": name, "image": "x"}]},
            }
        },
    }


def _secret(name: str) -> dict[str, object]:
    return {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": name, "namespace": "test"},
        "data": {"password": "c2VjcmV0LXZhbHVl"},
    }


def _apply_and_capture(monkeypatch, manifest_yaml: str, services: str = "svc-a"):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    written = {}

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(m, "_get_index_state_with_etag", lambda: (None, None))
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref")
    monkeypatch.setattr(m, "_git_branch", lambda: "gitbranch")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T14:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)
    m.upload_apply_state(
        services=services,
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )
    return written


def test_index_entry_carries_image_tags_and_resource_kinds(monkeypatch):
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_workload("web", json.dumps(["a03279a", "latest"]))),
            "---",
            json.dumps(_workload("worker", json.dumps(["latest", "v0.6.0"]))),
            "---",
            json.dumps(_secret("svc-a-secret")),
        ]
    )

    written = _apply_and_capture(monkeypatch, manifest_yaml)

    entry = written["testenv/_index.json"]["services"][0]
    assert entry["image_tags"] == ["a03279a", "latest", "v0.6.0"]
    assert entry["resource_kinds"] == ["Deployment", "Secret"]
    assert entry["ingress_hosts"] == []
    service = written["testenv/svc-a.json"]
    assert service["image_tags"] == entry["image_tags"]
    assert service["resource_kinds"] == entry["resource_kinds"]


def test_index_skips_undefined_image_tags(monkeypatch):
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_workload("web", "undefined")),
        ]
    )

    written = _apply_and_capture(monkeypatch, manifest_yaml)

    entry = written["testenv/_index.json"]["services"][0]
    assert entry["image_tags"] == []
    assert entry["resource_kinds"] == ["Deployment"]


def _ingress(name: str, hosts: list[str]) -> dict[str, object]:
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {"name": name, "namespace": "test"},
        "spec": {"rules": [{"host": host} for host in hosts]},
    }


def test_manifest_ingress_hosts_keeps_rule_hosts_only():
    hosts = manifest_ingress_hosts(
        [
            _ingress(
                "web",
                [
                    "App.Example.com",
                    "app.example.com.",
                    "*.example.com",
                    "",
                    "10.0.0.1",
                    "not a host",
                ],
            ),
            _ingress("api", ["api.example.com", "app.example.com"]),
            {
                "kind": "Secret",
                "data": {"host": "secret.example.com", "password": "c2VjcmV0LXZhbHVl"},
            },
            {"kind": "ConfigMap", "data": {"host": "cm.example.com"}},
        ]
    )

    assert hosts == ["app.example.com", "api.example.com"]


def test_index_entry_carries_ingress_hosts_without_the_document(monkeypatch):
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_ingress("web", ["ui.example.com", "*.example.com"])),
            "---",
            json.dumps(_secret("svc-a-secret")),
        ]
    )

    written = _apply_and_capture(monkeypatch, manifest_yaml)

    entry = written["testenv/_index.json"]["services"][0]
    assert entry["ingress_hosts"] == ["ui.example.com"]
    assert entry["resource_kinds"] == ["Ingress", "Secret"]
    rendered = json.dumps(written["testenv/_index.json"])
    assert "c2VjcmV0LXZhbHVl" not in rendered
    assert '"spec"' not in rendered
    service = written["testenv/svc-a.json"]
    assert service["ingress_hosts"] == ["ui.example.com"]
    assert service["manifest"][0]["spec"]["rules"][0]["host"] == "ui.example.com"


def test_manifest_secrets_keep_key_names_and_drop_values():
    rows = manifest_secrets(
        [
            {
                "kind": "Secret",
                "type": "Opaque",
                "metadata": {"name": "app"},
                "data": {"token": "eA==", "password": "c2VjcmV0LXZhbHVl"},
                "stringData": {"username": "root"},
            },
            {
                "kind": "Secret",
                "type": "kubernetes.io/tls",
                "metadata": {"name": "app-tls"},
                "data": {"tls.crt": "Y2VydA==", "tls.key": "a2V5"},
            },
            {"kind": "ConfigMap", "data": {"password": "c2VjcmV0LXZhbHVl"}},
            {
                "kind": "ExternalSecret",
                "metadata": {"name": "pull"},
                "spec": {
                    "target": {
                        "name": "dockerconfigjson",
                        "template": {"type": "kubernetes.io/dockerconfigjson"},
                    }
                },
            },
            {
                "kind": "ExternalSecret",
                "metadata": {"name": "db-remote"},
                "spec": {
                    "target": {"name": "db"},
                    "data": [
                        {
                            "secretKey": "password",
                            "remoteRef": {"key": "develop1/db", "property": "password"},
                        }
                    ],
                },
            },
        ]
    )

    assert rows == [
        {"name": "app", "keys": ["password", "token", "username"]},
        {"name": "db", "keys": ["password"]},
    ]
    rendered = json.dumps(rows)
    assert "c2VjcmV0LXZhbHVl" not in rendered
    assert "develop1/db" not in rendered


def test_index_entry_carries_secret_names_without_values(monkeypatch):
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(
                {
                    "apiVersion": "v1",
                    "kind": "Secret",
                    "type": "Opaque",
                    "metadata": {"name": "app", "namespace": "test"},
                    "data": {"password": "c2VjcmV0LXZhbHVl"},
                }
            ),
        ]
    )

    written = _apply_and_capture(monkeypatch, manifest_yaml)

    entry = written["testenv/_index.json"]["services"][0]
    assert entry["secrets"] == [{"name": "app", "keys": ["password"]}]
    rendered = json.dumps(written["testenv/_index.json"])
    assert "c2VjcmV0LXZhbHVl" not in rendered
    service = written["testenv/svc-a.json"]
    assert service["secrets"] == entry["secrets"]
    assert service["manifest"][0]["data"]["password"] == "c2VjcmV0LXZhbHVl"


def test_index_never_holds_manifest_bodies_or_secret_values(monkeypatch):
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_secret("svc-a-secret")),
            "---",
            json.dumps(_doc(None, "svc-a-config")),
        ]
    )

    written = _apply_and_capture(monkeypatch, manifest_yaml)

    rendered = json.dumps(written["testenv/_index.json"])
    assert "c2VjcmV0LXZhbHVl" not in rendered
    assert '"data"' not in rendered
    assert '"manifest"' not in rendered
    assert '"resource_checksums"' not in rendered


def test_upload_delete_state_writes_null_manifest(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    written = {}

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(m, "_get_index_state_with_etag", lambda: (None, None))
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref")
    monkeypatch.setattr(m, "_git_branch", lambda: "gitbranch")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T14:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    m.upload_delete_state(
        services="svc-a",
        manifest_yaml=manifest_yaml,
        action_successful=True,
        kubectl_exit_code=0,
    )

    payload = written["testenv/svc-a.json"]
    assert payload["action"] == "delete"
    assert payload["action_successful"] is True
    assert payload["kubectl_exit_code"] == 0
    assert payload["manifest"] is None
    assert payload["checksum"] is None
    assert payload["resources_total"] is None
    assert payload["resource_checksums_checksum"] is None
    assert payload["resource_checksums"] is None
    assert payload["image_tags"] == []
    assert payload["resource_kinds"] == []
    assert payload["ingress_hosts"] == []
    assert payload["secrets"] == []
    assert "testenv/_index.json" in written


def test_apply_raises_if_shared_documents_exist(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    monkeypatch.setattr(m, "_put_json_to_s3", lambda **_kw: None)
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T14:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    # A doc before the first "# testenv:<file>" header becomes "shared"
    manifest_yaml = "\n".join(
        [
            "---",
            json.dumps(_doc(None, "oops")),
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a")),
        ]
    )

    try:
        m.upload_apply_state(
            services="svc-a",
            manifest_yaml=manifest_yaml,
            action_successful=True,
            kubectl_exit_code=0,
        )
        assert False, "expected ValueError for shared documents"
    except ValueError as exc:
        assert "shared must be empty" in str(exc)


def test_upload_delete_state_failed_keeps_manifest(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    written = {}

    def _put_json_to_s3(*, key, payload, **_kwargs):
        written[key] = payload

    monkeypatch.setattr(m, "_put_json_to_s3", _put_json_to_s3)
    monkeypatch.setattr(m, "_get_index_state_with_etag", lambda: (None, None))
    monkeypatch.setattr(m, "_git_ref", lambda: "gitref")
    monkeypatch.setattr(m, "_timestamp_utc", lambda: "2026-05-13T14:00:00Z")
    monkeypatch.setattr(m, "_build_metadata", lambda: None)
    monkeypatch.setattr(m, "_aws_caller_identity", lambda: None)

    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    m.upload_delete_state(
        services="svc-a",
        manifest_yaml=manifest_yaml,
        action_successful=False,
        kubectl_exit_code=1,
    )

    payload = written["testenv/svc-a.json"]
    assert payload["action"] == "delete"
    assert payload["action_successful"] is False
    assert payload["kubectl_exit_code"] == 1
    assert isinstance(payload["manifest"], list)
    assert payload["checksum"] is not None


def test_resource_change_counts_split_new_and_moved_resources():
    added, changed = resource_change_counts(
        local={"ConfigMap/a": "new", "ConfigMap/b": "same", "ConfigMap/c": "x"},
        previous={"ConfigMap/b": "same", "ConfigMap/c": "old", "ConfigMap/gone": "z"},
    )
    assert (added, changed) == (1, 1)


def test_manifest_change_payload_leaves_unknown_counts_out():
    assert manifest_change_payload(None) == {}
    assert manifest_change_payload(
        {"manifest_changed": True, "resources_added": None, "resources_changed": None}
    ) == {"manifest_changed": True}
    assert manifest_change_payload(
        {"manifest_changed": False, "resources_added": 0, "resources_changed": 0}
    ) == {"manifest_changed": False, "resources_added": 0, "resources_changed": 0}


def test_manifest_change_is_false_when_the_index_matches_and_reads_no_resources(
    monkeypatch,
):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    local = m.compute_service_checksums(services="svc-a", manifest_yaml=manifest_yaml)
    index = {
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": local[0]["checksum"],
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            }
        ]
    }
    monkeypatch.setattr(m, "get_index_state", lambda: index)

    def _no_service_read(*, service):
        raise AssertionError(f"unchanged service {service} must not be read")

    monkeypatch.setattr(m, "get_service_state", _no_service_read)

    change = m.manifest_change_since_last_apply(
        services="svc-a", manifest_yaml=manifest_yaml
    )
    assert change == {
        "manifest_changed": False,
        "resources_added": 0,
        "resources_changed": 0,
    }


def test_manifest_change_counts_added_and_moved_resources(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        [
            "---",
            "# testenv:svc-a.k8s.yaml",
            "---",
            json.dumps(_doc(None, "a")),
            "---",
            json.dumps(_doc(None, "b")),
        ]
    )
    index = {
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": "stale",
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            }
        ]
    }
    monkeypatch.setattr(m, "get_index_state", lambda: index)
    monkeypatch.setattr(
        m,
        "get_service_state",
        lambda *, service: {
            "schema_version": 3,
            "resource_checksums": [{"id": "v1|ConfigMap|test|a", "checksum": "old"}],
        },
    )

    change = m.manifest_change_since_last_apply(
        services="svc-a", manifest_yaml=manifest_yaml
    )
    assert change == {
        "manifest_changed": True,
        "resources_added": 1,
        "resources_changed": 1,
    }


def test_manifest_change_of_an_unreliable_baseline_is_changed_with_unknown_counts(
    monkeypatch,
):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    local = m.compute_service_checksums(services="svc-a", manifest_yaml=manifest_yaml)
    index = {
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": local[0]["checksum"],
                "documents": 1,
                "action": "apply",
                "action_successful": False,
                "kubectl_exit_code": 1,
            }
        ]
    }
    monkeypatch.setattr(m, "get_index_state", lambda: index)
    monkeypatch.setattr(m, "get_service_state", lambda *, service: None)

    change = m.manifest_change_since_last_apply(
        services="svc-a", manifest_yaml=manifest_yaml
    )
    assert change == {
        "manifest_changed": True,
        "resources_added": None,
        "resources_changed": None,
    }


def test_manifest_change_of_an_all_services_run_counts_a_service_that_left(monkeypatch):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    local = m.compute_service_checksums(services="svc-a", manifest_yaml=manifest_yaml)
    index = {
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": local[0]["checksum"],
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            },
            {
                "service": "svc-gone",
                "key": "testenv/svc-gone.json",
                "checksum": "gone",
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            },
        ]
    }
    monkeypatch.setattr(m, "get_index_state", lambda: index)

    def _no_service_read(*, service):
        raise AssertionError(f"unchanged service {service} must not be read")

    monkeypatch.setattr(m, "get_service_state", _no_service_read)

    change = m.manifest_change_since_last_apply(
        services="all-services", manifest_yaml=manifest_yaml
    )
    assert change == {
        "manifest_changed": True,
        "resources_added": 0,
        "resources_changed": 0,
    }


def test_manifest_change_of_a_subset_run_ignores_services_it_does_not_render(
    monkeypatch,
):
    m = K8sManifestStateManager(environment="testenv", run_id="run1")
    manifest_yaml = "\n".join(
        ["---", "# testenv:svc-a.k8s.yaml", "---", json.dumps(_doc(None, "a"))]
    )
    local = m.compute_service_checksums(services="svc-a", manifest_yaml=manifest_yaml)
    index = {
        "services": [
            {
                "service": "svc-a",
                "key": "testenv/svc-a.json",
                "checksum": local[0]["checksum"],
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            },
            {
                "service": "svc-other",
                "key": "testenv/svc-other.json",
                "checksum": "other",
                "documents": 1,
                "action": "apply",
                "action_successful": True,
                "kubectl_exit_code": 0,
            },
        ]
    }
    monkeypatch.setattr(m, "get_index_state", lambda: index)
    monkeypatch.setattr(m, "get_service_state", lambda *, service: None)

    change = m.manifest_change_since_last_apply(
        services="svc-a", manifest_yaml=manifest_yaml
    )
    assert change == {
        "manifest_changed": False,
        "resources_added": 0,
        "resources_changed": 0,
    }


def test_task_writes_only_explicitly_configured_service_state(monkeypatch, tmp_path):
    import subprocess
    from types import SimpleNamespace
    from pathlib import Path
    from importlib import import_module

    from arranger_tasks import k8s

    calls = []

    def compare(self, *, services, manifest_yaml):
        calls.append(("compare", self.bucket_name, services, manifest_yaml))
        return {"manifest_changed": True, "resources_added": 2, "resources_changed": 0}

    def save(self, *, services, manifest_yaml, action_successful, kubectl_exit_code):
        calls.append(
            ("save", self.bucket_name, services, manifest_yaml, action_successful)
        )
        return [{"key": "preview/web.json", "service": "web", "checksum": "abcd"}]

    monkeypatch.setattr(
        K8sManifestStateManager, "manifest_change_since_last_apply", compare
    )
    monkeypatch.setattr(K8sManifestStateManager, "upload_apply_state", save)
    module = import_module("arranger_tasks.k8s.generate")
    monkeypatch.setattr(
        module,
        "subprocess",
        SimpleNamespace(run=lambda args: subprocess.CompletedProcess(args, 0)),
    )
    monkeypatch.delenv("ARRANGER_METADATA_WRITER_URL", raising=False)
    kubeconfig = tmp_path / "kubeconfig"
    kubeconfig.touch()
    root = Path(__file__).parents[1]
    k8s.do.body(
        None,
        "apply",
        environment="preview",
        services="web",
        config=str(root / "examples/context_project.py"),
        context="local",
        kubeconfig_file=str(kubeconfig),
        approve=True,
        state_bucket="example-bucket",
    )
    assert [row[0] for row in calls] == ["compare", "save"]
    assert calls[0][1:3] == ("example-bucket", "web")
    assert "# preview:web.k8s.yaml" in calls[0][3]
    assert calls[1][-1] is True
