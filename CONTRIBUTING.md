# Contributing

This integration controls the Pimoroni Art Matrix through its stock local HTTP interface. Keep setup and polling read-only. The [protocol notes](docs/stock-protocol.md) describe what the firmware exposes and which requests may write to flash.

## Report a problem

Search [existing issues](https://github.com/hSATAC/ha-artmatrix/issues) first. For a new report, include the following details.

- Home Assistant, integration and firmware versions, and how you installed the integration.
- Steps to reproduce, expected behavior and actual behavior.
- For connection failures, include the approximate duration, which entities were affected and the failing endpoint and error type from **Settings → System → Logs**.

Review diagnostics and logs before sharing. Remove addresses, hostnames, identifiers, credentials, room names and personal information. Avoid posting raw settings pages or entire Home Assistant logs. For a security issue, use [private vulnerability reporting](https://github.com/hSATAC/ha-artmatrix/security/advisories/new) if available, or ask the maintainer for a private channel without disclosing exploit details.

## Test a change

1. Fork the repository and create a focused branch from `main`. Use English for code, documentation and pull requests.
2. Add a regression test under `tests/` with synthetic responses. Reuse `tests/fixtures.py` and the mocked HTTP session. Keep real board addresses and credentials out of fixtures.
3. Implement the smallest change that passes. Preserve entity IDs and check upgrade behavior. Keep the English and Traditional Chinese translation keys and placeholders in sync.
4. Run the checks below from the repository root. The [local verification guide](docs/local-tests.md) covers the complete Home Assistant matrix, actionlint, Hassfest and HACS.

```sh
uv sync --locked
uv pip check
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/python -m pytest -q
```

Only test writes or restarts on hardware you have permission to operate. Check the current setting after a timeout before sending another command.

## Submit a pull request

Describe the user-visible change, tests run, compatibility implications and any hardware checks separately. For UI changes, include screenshots with private information removed. Add user-facing changes under an **Unreleased** heading in [CHANGELOG.md](CHANGELOG.md). Leave version changes to the [release process](docs/distribution.md).
