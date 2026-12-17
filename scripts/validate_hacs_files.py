"""Run HACS file validators inside its action image, without GitHub access."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from custom_components.hacs.base import HacsBase
from custom_components.hacs.repositories.integration import HacsIntegrationRepository
from custom_components.hacs.validate import (
    brands,
    hacsjson,
    information,
    integration_categories,
    integration_manifest,
)
from custom_components.hacs.validate.base import ValidationException

ROOT = Path("/repo")
COMPONENT = Path("custom_components/artmatrix")


class Checkout(HacsIntegrationRepository):
    """Supply local files for the repository methods used by these checks."""

    def __init__(self) -> None:
        super().__init__(HacsBase(), "local/artmatrix")
        self.content.path.remote = str(COMPONENT)
        files = [p for p in ROOT.iterdir() if p.is_file()]
        files.extend(p for p in (ROOT / COMPONENT).rglob("*") if p.is_file())
        self.treefiles = [str(p.relative_to(ROOT)) for p in files]
        self.tree = [SimpleNamespace(filename=p.name) for p in files]
        self.listing = self._read(ROOT / "hacs.json")
        self.integration_manifest = self._read(ROOT / COMPONENT / "manifest.json")

    @staticmethod
    def _read(path: Path) -> dict:
        return json.loads(path.read_text()) if path.is_file() else {}

    async def get_hacs_json_raw(self, *, version: str | None) -> dict:
        return self.listing

    async def async_get_loaded_integration_manifest(self) -> dict:
        return self.integration_manifest


async def validate(repo: Checkout) -> None:
    repo.repository_manifest = await repo.get_hacs_json(version=repo.ref)
    failures = 0
    for rule in (
        hacsjson,
        information,
        integration_manifest,
        integration_categories,
        brands,
    ):
        check = rule.Validator(repo)
        try:
            if (
                rule is brands
                and str(COMPONENT / "brand/icon.png") not in repo.treefiles
            ):
                raise ValidationException(
                    "Missing local icon. Remote fallback is offline."
                )
            await check.async_validate()
        except ValidationException as err:
            print(f"FAIL {check.slug} - {err}")
            failures += 1
        else:
            print(f"PASS {check.slug}")
    if failures:
        raise SystemExit(f"{failures} HACS file checks failed")


if __name__ == "__main__":
    asyncio.run(validate(Checkout()))
