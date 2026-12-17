# Local verification

The test suite exercises Home Assistant with synthetic Art Matrix responses. The HTTP session is mocked. Pytest blocks network sockets while allowing local Unix sockets. The tests need no board address, running HA server or device credentials.

## Run the tests

Use `uv` 0.13.8 from the repository root. The project pins Python 3.14.8 in `.python-version` and the development dependencies in `uv.lock`. These dependencies are for tests only. The default environment includes the newest tested HA version, Ruff and mypy.

```sh
uv sync --locked
uv pip check
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
```

[CI](../.github/workflows/ci.yml) uses a separate environment for each HA version. Run the same matrix locally with the following commands in a POSIX shell.

```sh
(
  set -eu
  for group in ha-2026-10 ha-2026-11 ha-2026-12
  do
    export UV_PROJECT_ENVIRONMENT=".venv-$group"
    uv sync --locked --only-group "$group"
    uv pip check --python "$UV_PROJECT_ENVIRONMENT/bin/python"
    "$UV_PROJECT_ENVIRONMENT/bin/python" -m pytest -q
  done
)
```

The [test matrix](distribution.md#compatibility-matrix) uses mutually exclusive dependency groups. Pytest loads HA's import aliases early so the same command works with both fixture providers. When updating versions, edit `pyproject.toml`, run `uv lock` and rerun all three groups.

## Validate the repository

The [validation workflow](../.github/workflows/validate.yml) has separate jobs for [Hassfest](https://github.com/home-assistant/actions/blob/master/hassfest/action.yml) and the [HACS Action](https://www.hacs.xyz/docs/publish/action/). Both workflows run on push, pull request, manual dispatch and a weekly schedule. They use read-only repository permissions. The HACS job disables PR comments and passes no ignored checks.

Run `actionlint` from the repository root to lint both workflows. The following commands exercise the Docker images used for the local review. Mount a clean checkout read-only. Docker can download the images on the first run. The validators themselves run without network access.

```sh
docker run --rm --platform linux/amd64 --network none \
  -v "$PWD:/github/workspace:ro" \
  ghcr.io/home-assistant/hassfest@sha256:21979164a54e845adcc8e9683fa8c58c88e5ded5ea2d9ae47c64e92c8fa041f5

docker run --rm -i --platform linux/amd64 --network none \
  -v "$PWD:/repo:ro" --entrypoint python3 \
  ghcr.io/hacs/action@sha256:cd00fe11ceb74bd469c8511c32d37020c6bb42542d42d37a75be0878c28912a1 \
  - < scripts/validate_hacs_files.py
```

Hassfest runs its normal entrypoint. The [local HACS adapter](../scripts/validate_hacs_files.py) supplies files from this checkout to five upstream validators. It checks the HACS listing, information file, integration manifest, categories and local brand icon. The tests also verify both PNG sizes and the minimum HA version. The adapter requires a local icon because a remote brand lookup is unavailable offline.

The [full HACS Action](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/action/action.py) checks GitHub metadata and requires a public repository. It checks archive status, description, topics, the issue tracker and GitHub's license detection. The hosted workflows track upstream validators, so review these image digests and the adapter when upstream changes.

## What to verify

- Setup, polling, reconfiguration and diagnostics produce no POST requests. Unloading stops polling and cancels unsent slider changes.
- One settings read every 30 seconds covers the fixed entities. With at least one selected plugin, all switches share one additional inventory read. Opening Configure fetches the current inventory. No catalog or usage polling occurs.
- A transport failure during normal polling retries the affected GET once after one second. Invalid responses, initial setup and ongoing outages skip this extra request. Check that failure logs identify the endpoint and exception type without disclosing the address or response body.
- A slider burst settles for 500 ms. The integration compares settings in device units, refreshes settings older than five seconds before a change, and reads back the affected resource. A timeout never repeats a POST.
- The rotation input accepts 1 to 86,400 whole seconds. The upper bound is a UI choice. Stock firmware converts the displayed interval to whole minutes or hours after boot. For example, an interval stored as 90 seconds can be reported as 60 seconds after a restart. Polling never writes the reported value back.
- Choosing or removing plugin switches changes HA only. Before a membership write, the integration checks installation and current membership. Failed imports trigger a fresh read. Uninstalled plugins stay unavailable until reinstalled or deselected.

## Verification for 0.1.0

**Simulated HTTP.** All 123 tests passed locally in each of the three Home Assistant environments on 2026-12-17. HA 2026.11.0 and 2026.12.2 emitted five upstream deprecation warnings per run from Home Assistant and `backoff`. Dependency checks, Ruff, strict mypy and actionlint passed.

**Distribution.** Hassfest detected one integration with no errors or warnings. All five local HACS file checks passed. The [CI](https://github.com/hSATAC/ha-artmatrix/actions/workflows/ci.yml) and [Validate](https://github.com/hSATAC/ha-artmatrix/actions/workflows/validate.yml) workflows record the hosted results per commit.

**Hardware.** [Read-only checks](stock-protocol.md) on one board running stock firmware v1.0.0 confirmed the settings and plugin inventory formats. During development, the owner exercised display on/off and brightness, Ambient LEDs, the rotation interval and optional plugin switches in Home Assistant. Short connection failures prompted the polling retry tests. These observations do not establish long-term reliability. Restart behavior was tested with simulated responses only.

## Boundaries

The local tests check the integration's requests, state transitions and error handling. They cannot establish optical brightness, storage durability, reboot timing, rendering performance or reachability on another network. Obtain permission from the device owner before any hardware writes or restarts.

Follow the [release checklist](distribution.md) before tagging a version or applying for catalog inclusion.
