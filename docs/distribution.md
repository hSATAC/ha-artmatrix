# Release and catalog checklist

The [public repository](https://github.com/hSATAC/ha-artmatrix) remains the source of code, issues and releases. The [MIT License](../LICENSE) allows redistribution with the copyright and license notice. The catalog lists the repository by name. Publishing a release and submitting a catalog entry require separate maintainer approval.

See [CI](https://github.com/hSATAC/ha-artmatrix/actions/workflows/ci.yml) and [Validate](https://github.com/hSATAC/ha-artmatrix/actions/workflows/validate.yml) for hosted checks. The [verification guide](local-tests.md) describes test coverage and hardware observations.

## Which installation path applies?

Since **Home Assistant 2026.11**, [Marketplace](https://www.home-assistant.io/integrations/marketplace/) is built in. It shares the [HACS catalog](https://github.com/hacs/default) and `hacs.json` format. Catalog inclusion still goes through a pull request to `hacs/default`. [Adding a link](https://contributors.home-assistant.io/marketplace/guides/catalog/) lets users install while review is pending.

| Environment | Installation |
|---|---|
| 2026.11 and newer | As administrator, open Settings → Marketplace → Add from link. Connect GitHub if prompted. Enter the public GitHub URL or `hSATAC/ha-artmatrix`. Choose Integration if prompted, then Add, open the entry and install. First-time config-flow installs can load immediately. Follow restart prompts for updates or removals. |
| 2026.10.4 with [standalone HACS](https://www.hacs.xyz/docs/faq/custom_repositories/) | HACS → ⋮ → Custom repositories → repository URL → Integration → Add. Find it, download and restart. [HACS itself](https://www.hacs.xyz/docs/use/download/prerequisites/) lists 2024.4.1 as its minimum. Each integration can require a newer version. |
| Manual | Extract the [stable release](https://github.com/hSATAC/ha-artmatrix/releases/latest) and copy `custom_components/artmatrix/` to `<config>/custom_components/artmatrix/`, keeping exactly one level of `artmatrix`. Restart. |

Finish under Settings → Devices & services → Add integration → Pimoroni Art Matrix. Installation and updates can need GitHub access. Day-to-day control should only need the local device.

## Preflight for each release

- [ ] Use one active public GitHub repository. Set its description, topics, enabled issues, an English README with setup, limitations, firewall and troubleshooting instructions, contribution guide, changelog and a GitHub-recognized OSI license. Verify rights separately for artwork. See [HACS general rules](https://www.hacs.xyz/docs/publish/start/) and [inclusion checks](https://www.hacs.xyz/docs/publish/include/).
- [ ] Place the complete integration under `custom_components/artmatrix/` including `__init__.py`, `manifest.json`, translations and images. Put `hacs.json` at the repository root with required `name` and optional `homeassistant` set to the oldest **tested** version. Use the default layout without ZIP assets. No country restriction is anticipated. See [structure](https://www.hacs.xyz/docs/publish/integration/) and [accepted keys](https://contributors.home-assistant.io/marketplace/reference/hacs-json/).
- [ ] In [manifest.json](https://contributors.home-assistant.io/core/integrations/manifest/), provide the six HACS-required keys `domain`, `name`, `version`, `documentation`, `issue_tracker`, `codeowners`. Use real URLs and maintainer handles. Add `config_flow: true`, `integration_type: device`, `iot_class: local_polling`, no extra requirements, and optional `categories: ["diy_makers.boards_hardware"]`, `connectivity: ["network"]`. Invalid categories can fail validation. Ship complete `translations/en.json` and `translations/zh-Hant.json` following the [custom integration guide](https://contributors.home-assistant.io/marketplace/guides/integrations/).
- [ ] Supply an original, trimmed 256×256 PNG at `custom_components/artmatrix/brand/icon.png`, preferably transparent. Optional `icon@2x.png` is 512×512. Supply a separate logo or dark variants only if useful. Avoid Home Assistant branding. [Local assets have been supported since 2026.3](https://contributors.home-assistant.io/core/integrations/brands/). The [HACS validator](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/validate/brands.py) retains a legacy brands fallback. The [default repository workflow](https://github.com/hacs/default/blob/01c42f0df68f6a3660e3fea8cdeec6ad5079ef8a/.github/workflows/checks.yml) explicitly fails brand-image warnings. Use local assets and fix warnings.
- [ ] Run [`hacs/action@main`](https://github.com/hacs/action) with `category: integration` and no `ignore`, plus checkout and `home-assistant/actions/hassfest@master` in a separate job. Cover push and pull request, with scheduled and manual validation. Also run Ruff, type checks and tests. [Hassfest validates integration files](https://contributors.home-assistant.io/marketplace/reference/validation/) while [HACS checks distribution](https://www.hacs.xyz/docs/publish/action/). Neither exercises hardware.

### Compatibility matrix

CI tests three isolated Python 3.14.8 environments from one lockfile. The advertised minimum in `hacs.json` is the oldest tested version. Recheck the latest release before distribution.

| HA target | Test dependency | Purpose |
|---|---|---|
| 2026.10.4 | [`pytest-homeassistant-custom-component==0.13.375`](https://pypi.org/project/pytest-homeassistant-custom-component/0.13.375/) | Requested community fixture package, pinned to this HA release. Test the standalone HACS generation. |
| 2026.11.0 and 2026.12.2 | [`pytest-homeassistant`](https://pypi.org/project/pytest-homeassistant/2026.12.2/) pinned to each matching release | First Marketplace release and stable at review time. Use a compatible Python 3.14 patch release and lock dependencies per job. |

The [official test guide](https://contributors.home-assistant.io/marketplace/guides/testing/) warns against installing both fixture providers together. Keep shared behavior tests and isolate any fixture imports. Run the [local checks](local-tests.md) before pushing.

## Publish the first stable release

The release workflow is manual. Both [CI](../.github/workflows/ci.yml) and [Validate](../.github/workflows/validate.yml) run on the candidate before publishing. GitHub supplies the source archives. The integration uses the standard directory layout, so no custom build or uploaded ZIP is needed.

1. Recheck the `artmatrix` domain against [upcoming Core](https://next.home-assistant.io/integrations.json) and the [catalog](https://data-v2.hacs.xyz/integration/data.json). Check a clean installation and an upgrade in a disposable environment. Use synthetic HTTP for control tests.
2. Update the [changelog](../CHANGELOG.md), README, translations and compatibility floor as needed. Match the release tag exactly to the [manifest](../custom_components/artmatrix/manifest.json) version. For this release both are `0.1.0`. Check that the tag and release do not already exist.
3. Run the local checks, commit the tested files and push to `main`. From a clean checkout of that commit, use the authenticated [GitHub CLI](https://cli.github.com/manual/gh_release_create) to identify the two push runs.

```sh
repo=hSATAC/ha-artmatrix
sha=$(git rev-parse HEAD)
version=$(jq -r .version custom_components/artmatrix/manifest.json)
gh run list --repo "$repo" --branch main --commit "$sha" --event push \
  --json databaseId,workflowName,headSha,conclusion,url
```

4. Wait for **CI** and **Validate** to succeed on that SHA. Check all three pytest jobs, Ruff and mypy, Hassfest and HACS validation. Save the successful job links for catalog submission. For a failed check, fix the cause and repeat validation on the new commit.
5. For the first release, the following command takes the sole dated changelog section as release notes. Review it before publishing. For subsequent releases extract only the relevant section. The command creates the tag at the verified SHA and publishes a full release marked Latest. Never move an existing release tag.

```sh
notes=$(mktemp)
sed '1,4d' CHANGELOG.md > "$notes"
cat "$notes"
gh release create "$version" --repo "$repo" --target "$sha" --latest \
  --title "Pimoroni Art Matrix $version" --notes-file "$notes"
```

6. Verify that the [latest release](https://github.com/hSATAC/ha-artmatrix/releases/latest) is published, has the expected tag and is neither a draft nor a prerelease. Fetch the tag and compare its commit with the SHA above. Download **Source code (zip)**, compare `custom_components/artmatrix/` with the tested files and run setup tests against the extracted copy. Follow the [installation guide](../README.md#installation) to verify the published version in a disposable instance.

```sh
gh release view "$version" --repo "$repo" --json tagName,isDraft,isPrerelease,url
git fetch origin "refs/tags/$version:refs/tags/$version"
test "$(git rev-parse "$version^{commit}")" = "$sha"
```

[Marketplace uses the GitHub release](https://contributors.home-assistant.io/marketplace/guides/releases/) to identify the version. If an issue appears after publication, publish a tested patch with a new version and explain the upgrade path.

## HACS default repository submission

A stable release is usable by link before catalog inclusion. Start this checklist only after the owner approves the submission.

- [ ] Read the current [inclusion rules](https://www.hacs.xyz/docs/publish/include/) and [PR template](https://github.com/hacs/default/blob/master/.github/PULL_REQUEST_TEMPLATE.md). Confirm that the submitter is the repository owner or a major contributor.
- [ ] Verify a custom repository install. Collect the full stable release link and the individual HACS and Hassfest job links from the successful **Validate** run that preceded publication. Check that HACS ran without an `ignore` key.
- [ ] Fork [hacs/default](https://github.com/hacs/default) to the submitter's personal account. Create a branch from its current `master`. Leave `hSATAC/ha-artmatrix` in its existing repository.
- [ ] Add only `"hSATAC/ha-artmatrix"` to the root [integration array](https://github.com/hacs/default/blob/master/integration) in case-insensitive alphabetical order. From the fork root run `jq empty integration`, `python3 scripts/is_sorted.py` and `git diff --check`. Review the one-line change.
- [ ] Commit and push the branch to the fork. Open a PR against `hacs/default:master`, allow maintainer edits, complete the live checklist and insert all three links. Do not request individual reviews.
- [ ] Monitor checks. If a fix is required, validate the updated integration, publish a new version when needed, update the PR links and mark it ready again. After merge, check the listing when the catalog refreshes. [Marketplace recognizes existing custom installations automatically](https://www.home-assistant.io/integrations/marketplace/#custom-repositories).

## Core outlook

Keep the typed HTTP client separate inside the integration for now. HACS does not require a standalone PyPI package. Depending on HTML for essential state makes Core acceptance unlikely under [ADR-0004](https://github.com/home-assistant/architecture/blob/master/adr/0004-webscraping.md). A documented, stable JSON status endpoint would materially improve that case.

After adoption, discuss fit with Core maintainers. Extract a [transparent, separately published Python library](https://contributors.home-assistant.io/core/integrations/api-library/) and pin it, move images to the brands repository, adapt translations, and submit a minimal first platform with tests, documentation and [Bronze requirements](https://contributors.home-assistant.io/core/integrations/create/). Revisit catalog removal and migration before any Core domain takeover.
