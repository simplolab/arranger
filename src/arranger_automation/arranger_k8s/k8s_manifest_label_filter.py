import json
import re
from typing import Any, Dict, List, Optional, Union

LabelValue = Union[str, List[str]]
LabelsDict = Dict[str, str]
LogicRule = Dict[str, Any]
Manifest = Dict[str, Any]


class K8sManifestLabelFilter:
    """
    Universal label-based filter for Kubernetes manifests.

    Supports:
      - simple key/value pairs
      - logical operators: and, or, not
      - lists of values (interpreted as OR within the key)
      - regular expressions (if the value starts with ^ or contains .*)

    Filter examples:

        {"app.kubernetes.io/resource_type": "Ingress"}
        {"or":[{"app.kubernetes.io/resource_type":"Ingress"},{"app.kubernetes.io/resource_type":"Service"}]}
        {"and":[{"app.kubernetes.io/environment":"d1"},{"not":{"app.kubernetes.io/resource_type":"Service"}}]}
        {"not":{"or":[{"app.kubernetes.io/resource_type":"Ingress"},{"app.kubernetes.io/resource_type":"Service"}]}}
    """

    def __init__(
        self,
        labels: Optional[Union[str, LogicRule, List[LogicRule]]] = None,
        skip_labels: Optional[Union[str, LogicRule, List[LogicRule]]] = None,
    ) -> None:
        self.labels: Optional[Union[LogicRule, List[LogicRule]]] = self._parse(labels)
        self.skip_labels: Optional[Union[LogicRule, List[LogicRule]]] = self._parse(
            skip_labels
        )

    @staticmethod
    def _parse(
        param: Optional[Union[str, Dict[str, Any], List[Any]]],
    ) -> Optional[Union[Dict[str, Any], List[Any]]]:
        if not param:
            return None

        if isinstance(param, (dict, list)):
            return param

        try:
            parsed = json.loads(param)
            if not isinstance(parsed, (dict, list)):
                raise ValueError("Labels filter must be a dict or list.")
            return parsed
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON for labels filter: {e}.")

    def match(self, manifest: Manifest) -> bool:
        """Return True if the manifest matches the include filter and does not match the exclude filter."""
        if not isinstance(manifest, dict):
            return False

        labels: LabelsDict = manifest.get("metadata", {}).get("labels", {}) or {}

        if self.labels and not self._matches_logic(labels, self.labels):
            return False

        if self.skip_labels and self._matches_logic(labels, self.skip_labels):
            return False

        return True

    def _matches_logic(
        self, labels: LabelsDict, rule: Union[LogicRule, List[LogicRule]]
    ) -> bool:
        if isinstance(rule, list):
            return any(self._matches_logic(labels, r) for r in rule)

        if not isinstance(rule, dict):
            return False

        if "and" in rule:
            return all(self._matches_logic(labels, r) for r in rule["and"])

        if "or" in rule:
            return any(self._matches_logic(labels, r) for r in rule["or"])

        if "not" in rule:
            return not self._matches_logic(labels, rule["not"])

        # Simple key/value comparison
        return all(self._match_value(labels.get(k), v) for k, v in rule.items())

    @staticmethod
    def _match_value(actual: Optional[str], expected: LabelValue) -> bool:
        """Support for simple values, lists, and regular expressions."""
        if actual is None:
            return False

        if isinstance(expected, list):
            return any(K8sManifestLabelFilter._match_value(actual, v) for v in expected)

        if isinstance(expected, str) and (expected.startswith("^") or ".*" in expected):
            return re.fullmatch(expected, actual or "") is not None

        return str(actual) == str(expected)
