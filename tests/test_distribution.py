"""Keep the HACS listing consistent with the tested integration."""

import json
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "artmatrix"


def test_listing_matches_integration():
    listing = json.loads((ROOT / "hacs.json").read_text())
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    assert listing["name"] == manifest["name"]
    assert manifest["domain"] == COMPONENT.name
    assert not listing.get("content_in_root", False)


def test_minimum_ha_matches_oldest_locked_test_environment():
    listing = json.loads((ROOT / "hacs.json").read_text())
    packages = tomllib.loads((ROOT / "uv.lock").read_text())["package"]
    oldest = min(
        Version(p["version"]) for p in packages if p["name"] == "homeassistant"
    )
    assert Version(listing["homeassistant"]) == oldest


@pytest.mark.parametrize(("name", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_brand_images(name, size):
    with Image.open(COMPONENT / "brand" / name) as icon:
        assert icon.format == "PNG"
        assert icon.size == (size, size)
        icon.verify()
