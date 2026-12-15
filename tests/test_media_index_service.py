from src.media_index_service import MediaAsset, index_asset


def test_large_png_is_marked_for_storefront_resize() -> None:
    asset = MediaAsset("products/red-shoe", "image-data", "webp")
    result = index_asset(asset, {"width": 3200, "height": 1800, "format": "png"})
    assert result.needs_resize is True
    assert result.width == 3200
    assert result.format == "png"
