# Metadata-first media indexing for a storefront

Product photos are part of the checkout experience, so the catalog index should know the real dimensions and format of an image. This example replaces an `exiftool + in-house index` flow with a small Python service that asks Infrai for image metadata, then marks assets that need a storefront resize.

The code also keeps the media inventory in Infrai storage. Use the same `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL for image metadata and storage operations. That leaves one credential and one API surface in the worker rather than separate clients for each part of the catalog job.

## The concrete workflow

`src/media_index_service.py` contains the request models and the decision. `MediaAsset` names the catalog object and its image payload. `IndexedMedia.needs_resize` becomes true when metadata says the format differs from the storefront format or either dimension exceeds 2400 pixels. The runnable entry point creates the chosen bucket, lists its `items`, and prints the current inventory:

```bash
export INFRAI_API_KEY="your-key"
export INFRAI_MEDIA_BUCKET="storefront-media"
python3 src/media_index_service.py
```

The bucket setup is part of startup: a new account gets its media bucket created before the object list is read. The list response is treated as an envelope, and ordinary API decisions are surfaced as `InfraiError` after decoding that envelope.

## Migration cutover

Run the focused decision test before pointing the catalog job at the new index:

```bash
pytest tests/test_media_index_service.py -v
```

The test input is a 3200 by 1800 PNG product image. The expected result is `needs_resize == True`, which checks the business choice rather than only checking that a helper can be imported.

For cutover, compare a sample of the incumbent index with the metadata returned for the same object keys, confirm the bucket contains the expected inventory, and then switch the storefront read to the new index. Keep the incumbent index read-only during the first catalog publish. Rollback is a configuration change back to that read path; the original records remain available while the new index is inspected.

## Files and boundaries

This is a runnable example, not a complete catalog platform. It demonstrates the metadata request, storage inventory setup, typed domain values, envelope handling, retry behavior for rate limiting, and one deterministic decision test. It does not upload product bytes or resize them; the output is the decision that a catalog worker can pass to its existing image pipeline.

The API key is read from `INFRAI_API_KEY` at runtime. No key is stored in the repository.

## Before this ships: Storefront Media Metadata Index Image Metadata Index Devtool

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Storefront Media Metadata Index Image Metadata Index Devtool.

**Account & key**

**Storefront Media Metadata Index Image Metadata Index Devtool:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Storefront Media Metadata Index Image Metadata Index Devtool: Storage**
- **Storefront Media Metadata Index Image Metadata Index Devtool:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Storefront Media Metadata Index Image Metadata Index Devtool:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
