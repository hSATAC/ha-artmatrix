# Distribution and review notes

The [public repository](https://github.com/hSATAC/ha-artmatrix) uses the [MIT License](../LICENSE). The development branch is available for custom installation. A tagged release and a catalog submission are separate steps.

See [CI](https://github.com/hSATAC/ha-artmatrix/actions/workflows/ci.yml) and [Validate](https://github.com/hSATAC/ha-artmatrix/actions/workflows/validate.yml) for hosted checks. The [local verification guide](local-tests.md) covers the test matrix, Hassfest and HACS file checks. Physical control tests remain pending.

## Which installation path applies?

Since **Home Assistant 2026.11**, [Marketplace](https://www.home-assistant.io/integrations/marketplace/) is built in. It shares the [HACS catalog](https://github.com/hacs/default) and `hacs.json` format. Catalog inclusion still goes through a pull request to `hacs/default`. [Adding a link](https://contributors.home-assistant.io/marketplace/guides/catalog/) lets users install while review is pending.

| Environment | Installation |
|---|---|
| 2026.11 and newer | As administrator, open Settings → Marketplace → Add from link. Connect GitHub if prompted. Enter the public GitHub URL or `hSATAC/ha-artmatrix`. Choose Integration if prompted, then Add, open the entry and install. First-time config-flow installs can load immediately. Follow restart prompts for updates or removals. |
| 2026.10.4 with [standalone HACS](https://www.hacs.xyz/docs/faq/custom_repositories/) | HACS → ⋮ → Custom repositories → repository URL → Integration → Add. Find it, download and restart. [HACS itself](https://www.hacs.xyz/docs/use/download/prerequisites/) lists 2024.4.1 as its minimum. Each integration can require a newer version. |
| Manual | Copy the checkout's `custom_components/artmatrix/` directory into `<config>/custom_components/artmatrix/`, keeping exactly one level of `artmatrix`. Restart. |

Finish under Settings → Devices & services → Add integration → Pimoroni Art Matrix. Installation and updates can need GitHub access. Day-to-day control should only need the local device.

## Before the first release

- [ ] Use one active public GitHub repository. Set its description, topics, enabled issues, an English README with setup, limitations, firewall and troubleshooting instructions, contribution guide, changelog and a GitHub-recognized OSI license. Verify rights separately for artwork. See [HACS general rules](https://www.hacs.xyz/docs/publish/start/) and [inclusion checks](https://www.hacs.xyz/docs/publish/include/).
- [ ] Place the complete integration under `custom_components/artmatrix/` including `__init__.py`, `manifest.json`, translations and images. Put `hacs.json` at the repository root with required `name` and optional `homeassistant` set to the oldest **tested** version. Use the default layout without ZIP assets. No country restriction is anticipated. See [structure](https://www.hacs.xyz/docs/publish/integration/) and [accepted keys](https://contributors.home-assistant.io/marketplace/reference/hacs-json/).
- [ ] In [manifest.json](https://contributors.home-assistant.io/core/integrations/manifest/), provide the six HACS-required keys `domain`, `name`, `version`, `documentation`, `issue_tracker`, `codeowners`. Use real URLs and maintainer handles. Add `config_flow: true`, `integration_type: device`, `iot_class: local_polling`, no extra requirements, and optional `categories: ["diy_makers.boards_hardware"]`, `connectivity: ["network"]`. Invalid categories can fail validation. Ship complete `translations/en.json` and `translations/zh-Hant.json` following the [custom integration guide](https://contributors.home-assistant.io/marketplace/guides/integrations/).
- [ ] Supply an original, trimmed 256×256 PNG at `custom_components/artmatrix/brand/icon.png`, preferably transparent. Optional `icon@2x.png` is 512×512. Supply a separate logo or dark variants only if useful. Avoid Home Assistant branding. [Local assets have been supported since 2026.3](https://contributors.home-assistant.io/core/integrations/brands/). The [HACS validator](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/validate/brands.py) retains a legacy brands fallback. The [default repository workflow](https://github.com/hacs/default/blob/01c42f0df68f6a3660e3fea8cdeec6ad5079ef8a/.github/workflows/checks.yml) explicitly fails brand-image warnings. Use local assets and fix warnings.
- [ ] Run [`hacs/action@main`](https://github.com/hacs/action) with `category: integration` and no `ignore`, plus checkout and `home-assistant/actions/hassfest@master` in a separate job. Cover push and pull request, with scheduled and manual validation. Also run Ruff, type checks and tests. [Hassfest validates integration files](https://contributors.home-assistant.io/marketplace/reference/validation/) while [HACS checks distribution](https://www.hacs.xyz/docs/publish/action/). Neither exercises hardware.

### Compatibility proposal

CI tests three isolated Python 3.14.8 environments from one lockfile. The advertised minimum in `hacs.json` is the oldest tested version. Recheck the latest release before distribution.

| HA target | Test dependency | Purpose |
|---|---|---|
| 2026.10.4 | [`pytest-homeassistant-custom-component==0.13.375`](https://pypi.org/project/pytest-homeassistant-custom-component/0.13.375/) | Requested community fixture package, pinned to this HA release. Test the standalone HACS generation. |
| 2026.11.0 and 2026.12.2 | [`pytest-homeassistant`](https://pypi.org/project/pytest-homeassistant/2026.12.2/) pinned to each matching release | First Marketplace release and stable at review time. Use a compatible Python 3.14 patch release and lock dependencies per job. |

The [official test guide](https://contributors.home-assistant.io/marketplace/guides/testing/) warns against installing both fixture providers together. Keep shared behavior tests and isolate any fixture imports. A beta job can warn of upcoming changes. [Local tests](local-tests.md) exercise this matrix with mocked HTTP. Hosted validation and hardware checks remain open.

## First release and catalog submission

These steps require the owner's authorization before any external publication.

1. Test a clean manual install and a custom repository install in disposable HA environments. Recheck the domain against [upcoming Core](https://next.home-assistant.io/integrations.json) and [the catalog](https://data-v2.hacs.xyz/integration/data.json). Update the changelog, manifest version and compatibility floor, for example version `0.1.0`.
2. Run both validation Actions on the **final commit** and save their successful run URLs. Fix failures and rerun. After success, create the matching `0.1.0` tag at that commit and publish a full, non-draft stable GitHub Release with notes and known limitations. A tag alone is insufficient. Verify installation from that release. [Version selection](https://contributors.home-assistant.io/marketplace/guides/releases/) can use a default-branch commit for an unlisted integration without releases.
3. The owner or a major contributor forks [hacs/default](https://github.com/hacs/default) under a personal account. Create an editable branch from current `master`. Add just `"hSATAC/ha-artmatrix"` in alphabetical order to the root [integration JSON array](https://github.com/hacs/default/blob/master/integration). Run `jq empty integration` and `python3 scripts/is_sorted.py` from the fork root to check JSON and case-insensitive order. The [owner check](https://github.com/hacs/default/blob/01c42f0df68f6a3660e3fea8cdeec6ad5079ef8a/scripts/check/owner.py) currently compares a contributor's count with one third of the leading non-bot contributor's count.
4. Open the PR against `master` with maintainer edits enabled. Complete the [live template](https://github.com/hacs/default/blob/master/.github/PULL_REQUEST_TEMPLATE.md) truthfully, with direct links to the full release and both green Action runs. Do not request individual reviews. Keep the repository active while queued.
5. Address failed checks. If moved to draft, fix the problem, validate and release again as needed, update links, then mark ready. Incomplete templates, ineligible submitters, ignored checks, Core overrides or alpha/beta test mirrors, missing licenses, missing releases and invalid assets risk closure. [Review can take months](https://www.hacs.xyz/docs/publish/include/). After merge, wait for the next catalog scan and check the listing.

Recent merged examples confirm the route remained active after the Marketplace change. [NETIO Legacy #15397](https://github.com/hacs/default/pull/15397) merged December 11. [Ecobee Comfort #16015](https://github.com/hacs/default/pull/16015) and [SaveEye #16033](https://github.com/hacs/default/pull/16033) merged December 14. These examples do not predict review time.

## Core outlook

Keep the typed HTTP client separate inside the integration for now. HACS does not require a standalone PyPI package. Depending on HTML for essential state makes Core acceptance unlikely under [ADR-0004](https://github.com/home-assistant/architecture/blob/master/adr/0004-webscraping.md). A documented, stable JSON status endpoint would materially improve that case.

After adoption, discuss fit with Core maintainers. Extract a [transparent, separately published Python library](https://contributors.home-assistant.io/core/integrations/api-library/) and pin it, move images to the brands repository, adapt translations, and submit a minimal first platform with tests, documentation and [Bronze requirements](https://contributors.home-assistant.io/core/integrations/create/). Revisit catalog removal and migration before any Core domain takeover.
