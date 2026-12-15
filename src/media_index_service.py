"""Index storefront media using image metadata returned by Infrai."""

import base64
from dataclasses import dataclass
import json
import os
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class MediaAsset:
    object_key: str
    image: dict[str, str]
    expected_format: str = "webp"


@dataclass(frozen=True)
class IndexedMedia:
    object_key: str
    width: int
    height: int
    format: str
    needs_resize: bool


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                if status == 429 and attempt < 3:
                    retry_after = error.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                raise InfraiError("transport", str(error), status) from error
            except URLError as error:
                raise InfraiError("transport", str(error), 0) from error

            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "request_rejected"}
                raise InfraiError(str(error.get("code", "request_rejected")), error, status)
            return envelope
        raise InfraiError("rate_limited", "retry budget exhausted", 429)

    def ensure_bucket(self, bucket: str) -> dict[str, Any]:
        return self._request("POST", "/v1/storage/bucket/create", {"name": bucket})

    def list_objects(self, bucket: str) -> list[dict[str, Any]]:
        envelope = self._request("GET", f"/v1/storage/object/list/{bucket}")
        return list(envelope.get("data", {}).get("items", []))

    def image_metadata(self, image: dict[str, str]) -> dict[str, Any]:
        envelope = self._request("POST", "/v1/image/metadata", {"image": image})
        return dict(envelope.get("data", {}))


def index_asset(asset: MediaAsset, metadata: dict[str, Any]) -> IndexedMedia:
    """The storefront decision: non-web assets or oversized images enter resizing."""
    width = int(metadata.get("width", 0))
    height = int(metadata.get("height", 0))
    image_format = str(metadata.get("format", ""))
    needs_resize = image_format.lower() != asset.expected_format.lower() or width > 2400 or height > 2400
    return IndexedMedia(asset.object_key, width, height, image_format, needs_resize)


def build_index(asset: MediaAsset, client: InfraiClient, reporter: Callable[[IndexedMedia], None] | None = None) -> IndexedMedia:
    result = index_asset(asset, client.image_metadata(asset.image))
    if reporter:
        reporter(result)
    return result


def main() -> None:
    api_key = os.environ["INFRAI_API_KEY"]
    bucket = os.environ.get("INFRAI_MEDIA_BUCKET", "storefront-media")
    client = InfraiClient(api_key)
    client.ensure_bucket(bucket)
    objects = client.list_objects(bucket)
    demo_image = {
        "base64": base64.b64encode(
            bytes.fromhex(
                "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c02"
                "0000000b4944415478da6364f80f00010501012718e3760000000049454e44ae426082"
            )
        ).decode("ascii")
    }
    indexed = build_index(MediaAsset("demo-image", demo_image), client)
    print(json.dumps({"bucket": bucket, "items": objects, "indexed": indexed.__dict__}, indent=2))


if __name__ == "__main__":
    main()
