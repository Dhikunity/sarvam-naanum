"""Zoho Catalyst's file storage, Stratus, through its own Python library."""

from collections.abc import Callable, Mapping
from types import SimpleNamespace


class Stratus:
    """One bucket, opened with the headers Catalyst adds to a request. The library keeps those by thread, so every call signs in again."""

    def __init__(self, bucket: str, headers: Mapping[str, str]):
        self._name, self._headers = bucket, dict(headers)

    def _bucket(self):
        import zcatalyst_sdk  # only installed where it is needed

        app = zcatalyst_sdk.initialize(req=SimpleNamespace(headers=self._headers), scope="admin")
        return app.stratus().bucket(self._name)

    def names(self) -> set[str]:
        bucket, found, token = self._bucket(), set(), None
        while True:
            page = bucket.list_paged_objects(max_keys=1000, next_token=token)
            found |= {item.object_details["key"] for item in page["contents"]}
            token = page.get("next_continuation_token")
            if not token:
                return found

    def read(self, name: str) -> bytes:
        return self._bucket().get_object(name)

    def write(self, name: str, data: bytes) -> None:
        self._bucket().put_object(name, data, {"overwrite": "true", "content_type": "application/octet-stream"})

    def delete(self, names: list[str]) -> None:
        self._bucket().delete_objects([{"key": name} for name in names])


def opener(bucket: str) -> Callable[[Mapping[str, str]], Stratus]:
    return lambda headers: Stratus(bucket, headers)
