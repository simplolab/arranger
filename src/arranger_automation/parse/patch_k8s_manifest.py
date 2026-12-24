"""Inject patches to K8s manifests."""

from typing import Dict, List, Union


class PatchK8sManifest:
    """Apply a patch to the given k8s manifest."""

    def __init__(self, struct: Dict, patch: Union[Dict, None] = None):
        self.struct = struct
        self.patch = patch

    def add(self) -> Dict:
        """
        Add a patch.
        This will recursively find occurrences of a given key and value and replace an old value with the given new value.
        """
        if not self.patch:
            return self.struct

        return self._patch(struct=self.struct)

    @property
    def _patch_key(self) -> Union[str, None]:
        return self.patch.get("key")

    @property
    def _patch_value(self) -> Union[str, None]:
        return self.patch.get("value")

    @property
    def _patch_new_value(self) -> Union[str, None]:
        return self.patch.get("new_value")

    def _patch(self, struct: Dict) -> Dict:
        for key, value in struct.items():
            if key == self._patch_key and value == self._patch_value:
                struct[key] = self._patch_new_value
            elif isinstance(value, dict):
                self._patch(struct=value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        self._patch(struct=item)
        return struct

    def __repr__(self) -> str:
        return f"{super().__repr__()}: {self.__dict__}"
