# Pimoroni Art Matrix for Home Assistant

**Research and architecture proposal · 2026-12-17 · Phases 1–2**

The first release includes **Display**, **Brightness preset**, **Ambient LEDs**, **Restart** and **Rotation interval** for each Art Matrix. Users can add individual **Plugin switches** under Configure. Setup and option changes preserve the existing rotation. Use stock firmware and local HTTP only.

See [local verification and CI](docs/local-tests.md) for the implementation checks and their limits.

## 1. Existing work and names

No equivalent stock-firmware custom integration surfaced in [Core](https://github.com/home-assistant/core/tree/2026.12.2/homeassistant/components), [upcoming Core](https://next.home-assistant.io/integrations.json), [HACS defaults](https://github.com/hacs/default/blob/master/integration), the [live catalog](https://data-v2.hacs.xyz/integration/data.json) or [GitHub](https://github.com/search?q=artmatrix+homeassistant&type=code). Searches included `artmatrix`, `art matrix`, Pimoroni, Home Assistant and HACS across repositories, code, issues, PRs, the [HA forum](https://community.home-assistant.io/search?q=artmatrix), [Pimoroni forum](https://forums.pimoroni.com/search?q=artmatrix), [firmware issues](https://github.com/pimoroni/artmatrix/issues?q=is%3Aissue) and [pull requests](https://github.com/pimoroni/artmatrix/pulls?q=is%3Apr). Public search cannot rule out private or unindexed work.

Two related projects matter. [Art Matrix Bridge](https://github.com/Meerdog/ha-portal-addons/blob/main/art_matrix_bridge/DOCS.md) is an HA add-on with a frame token, custom modes and alerts. [HomeCanvas](https://github.com/vwillcox/HomeCanvas/blob/main/lib/services/art_matrix_service.dart) uses the `/display` route added by a [firmware fork](https://github.com/vwillcox/artmatrix). Stock v1.0.0 lacks that route.

The [repository](https://github.com/hSATAC/ha-artmatrix) uses the name `ha-artmatrix` and the integration domain `artmatrix`. No conflict appeared in the initial searches. Recheck the domain before catalog submission.

## 2. What was verified

[Source and HTTP evidence](docs/stock-protocol.md) covers all proposed endpoints, responses and persistence. The only official release is [v1.0.0](https://github.com/pimoroni/artmatrix/releases/tag/v1.0.0). The current main branch adds documentation only.

Four read-only GETs to a physical v1.0.0 device succeeded. The settings HTML provided brightness, ambient enable and firmware. Of 12 installed plugins, 6 were enabled. The catalog listed 49. Phase 1 involved no write requests or HA tests. All control behavior below comes from source inspection.

## 3. What belongs in Home Assistant?

Use the Display `light`, Brightness preset `select` and Ambient LEDs `switch` for everyday controls. Put a stateless Restart `button` and a Rotation interval `number` under Configuration. Create these five entities by default. Place optional plugin switches under Configuration so [device and area actions](https://contributors.home-assistant.io/blog/2021/10/26/config-entity/#entity-categories) leave rotation membership intact. Start with no plugin switches selected.

| Household need | First release |
|---|---|
| Dim the display at sunset or select a reading scene | Set an explicit brightness on the display light. Use HA scenes and automations for schedules. |
| Pick a stock brightness level | Select Off (0%), Low (30%), Medium (60%) or Full (100%). The slider follows the selected level. |
| Go to bed or leave home | Turn off the display by setting brightness to zero. The board stays powered and rotation continues. |
| Return home | When the display is off, restore the last confirmed nonzero brightness. An explicit scene level takes priority. |
| Watch a movie without rear lighting | Disable Ambient LEDs without changing the display brightness. The switch shows whether the effect is enabled. It can remain on while the display is dark. |
| Restart a responsive board | Press Restart once to reboot that Art Matrix. Report a busy device or an uncertain outcome without repeating the command. |
| Change how long each plugin stays on screen | Set Rotation interval in whole seconds. The same interval applies to every plugin. |
| Automate a subset of installed plugins | In Configure, select the plugins that need switches. Turn a switch on to include that plugin in rotation, or off to exclude it. Removing a switch leaves the device setting intact. |
| Change settings in a browser | Reflect the new values in HA on the next successful poll. Do not write the old values back. |
| Diagnose a problem or change the playlist | Show the firmware label in device information, reflect availability on affected entities and link to the local settings page. Use the stock web UI for maintenance. |

**Release condition.** [The driver](docs/stock-protocol.md#what-the-device-can-actually-do) indicates soft off. Before release, verify on hardware that zero darkens both the panel and the rear LEDs, that turning back on restores the level, and that both operations preserve ambient enable and the playlist. If zero leaves the panel lit, reconsider a brightness-only `number` before shipping. Do not expose both controls.

### Features to leave out

- **Plugin management.** Leave installation, removal, ordering and per-plugin settings in the web UI. [Rotation membership](https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L497-L537) cannot reveal or select the displayed plugin. Never rewrite a playlist to simulate selection. Revisit selection, next/previous and pause if firmware adds direct controls and state feedback.
- **Maintenance.** Omit time synchronization, status overlays, plugin counts, memory and storage sensors. The stock UI already provides maintenance controls and resource information. Storage usage cannot measure wear. Only revisit storage monitoring if users need an actionable low-space alert.
- **Redundant or unavailable state.** Use native entity availability and device information. Omit separate connectivity, firmware, brightness and power sensors. Stock HTTP exposes neither RSSI nor sleep state.

## 4. Architecture

- **Setup.** Use a native config flow with one manual config entry per device. Accept an IP or hostname, probe the settings page and validate its structure. [Reject duplicate normalized hosts](https://contributors.home-assistant.io/core/quality-scale/unique-config-entry/) and warn on address aliases. Leave the config entry unique ID unset. Use [entry ID plus entity key](https://contributors.home-assistant.io/core/entities/registry/) and a shared device identifier scoped to that entry. Reconfigure in place with explicit target confirmation and reload. IDs survive an address change but cannot follow deletion and re-addition.
- **Read path.** Inject [HA's shared aiohttp session](https://contributors.home-assistant.io/core/quality-scale/inject-websession/) into a typed, HA-independent client. Use a bounded standard-library HTML parser, five-second total timeout, no redirects and one request at a time per board. Use `GET /` for setup, polling and confirmation. Validate the device page and parse brightness, ambient enable and rotation timing separately. If an optional field is missing or invalid, mark only the affected control unavailable. Firmware metadata is optional.
- **Synchronization.** Store a [DataUpdateCoordinator](https://contributors.home-assistant.io/core/integrations/fetching-data/) in typed `ConfigEntry.runtime_data`. Start with `local_polling` every 30 seconds while subscribed, subject to a rendering and latency check. One settings read covers all fixed controls. Add one shared inventory read per poll only when a plugin is selected. Read back changes immediately after a successful settings write. Restart requires no additional periodic polling.
- **Display.** Use `POST /brightness?value=N`. Map HA 1–255 to 1–100% with rounding and a minimum of 1%. Reserve zero for off. For a plain turn-on, keep an existing nonzero level, otherwise use the last confirmed nonzero level from HA restore state or 30% (the stock Low preset) if unknown.
- **Brightness preset.** Derive the [Select](https://contributors.home-assistant.io/core/entities/select/) from the exact confirmed device percentage. For other levels, insert `custom` in brightness order so next and previous reach the adjacent presets. Only the four stock options request changes. Reuse the Display write path and shared settings poll.
- **Ambient LEDs.** Read `#ambient_leds[data-value]` as `True` or `False`. Send `POST /ambient_leds` with form data `value=true` or `value=false` and expect 200 with body `OK`. The rear LEDs follow panel colors and brightness. Never change the switch when the display turns off or on.
- **Rotation interval.** Read `#delay_value` and the selected `#delay_unit`. Use a numeric input from 1 to 86,400 whole seconds. This is an HA input range. The stock form has no explicit maximum. Send only the duration via `POST /reorder` with form fields `delay_value` and `delay_unit`. This route preserves plugin order. After reboot the [firmware rounds the displayed duration down](https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L216-L224) to whole minutes or hours. HA can only report what the page exposes. Prefer exact multiples of the displayed unit.
- **Plugin switches.** Fetch `GET /plugins.json` on opening the per-device Options Flow. Offer a multi-select of all installed plugins, including disabled ones. Use plugin IDs for registry identity and manifest names for labels. Saving changes only HA entities. A switch is on when installed and absent from `disabled`. Confirm installation before writing `POST /active?plugin=ID&state=true|false`, then refresh membership, including after a failed import. A missing plugin or inventory failure affects only the relevant switches. Enabling does not force immediate display. Offline filters can still exclude enabled plugins. Enable a replacement before disabling the last eligible plugin to avoid the QR screen.
- **Restart.** Use the restart button device class and require an explicit press. A connection loss must trigger no automatic restart. Finish pending settings writes and allow a full two-second flush interval after the last acknowledged change before sending one `POST /reboot` with form data `confirm=1`. This reduces the risk of losing a pending save. The [firmware provides no durable-save acknowledgment](docs/stock-protocol.md#request-and-response-reference). Reject duplicate presses during restart. Report HTTP 409 as installation in progress. Treat 200 as acceptance and a timeout as uncertain. In either case, allow time for the scheduled reset, then use bounded read retries to check availability. Never resend the restart automatically.
- **Flash protection.** Compare values in device units and skip redundant writes against fresh state. Coalesce slider bursts, drop queued brightness changes when turning off, and serialize reads and writes. Avoid transitions, startup writes and automatic POST retries. Re-read after an ambiguous timeout. Recommend discrete brightness bands with hysteresis for lux automations. The [firmware flush](https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L382-L414) can persist repeated changes even with rate limiting.
- **Recovery and diagnostics.** Use `async_config_entry_first_refresh`, `CoordinatorEntity` and translated errors. Mark invalid or unreachable state unavailable, retry reads with bounded backoff and recover on a valid response. Cancel pending work on unload without closing the shared session. Limit diagnostics to cached firmware, availability and sanitized error categories. Exclude addresses, identifiers and raw pages. Diagnostics trigger no requests. Never poll the catalog or storage usage.
- **References.** Compare [NETIO Legacy](https://github.com/redkanoon/netio-legacy/blob/79b88674d5cd3cf51bdffc394f57fbde5b55b8ed/custom_components/netio_legacy/__init__.py) for coordinator lifecycle, [Bambu Lab](https://github.com/greghesp/ha-bambulab/blob/7000afec7de96de3cc42cc89c454ab31826cee19/custom_components/bambu_lab/config_flow.py) for reconfiguration and [AWTRIX](https://github.com/MiguelAngelLV/ha-awtrix/blob/a4662a5fa8f92be6060d3fc6cb234182cfdb75bb/custom_components/awtrix/__init__.py) for display features that depend on a different protocol.

## 5. Distribution

[Marketplace and HACS checklist](docs/distribution.md) covers installation, validation, first release and default submission. Since HA 2026.11, Marketplace uses the same HACS catalog. Start with custom installation. Pursue Core only after replacing HTML-dependent state reads with a stable API and extracting the client.

## 6. Risks and open questions

- The HTTP server is unauthenticated. On [UniFi](https://help.ui.com/hc/en-us/articles/115003173168-Zone-Based-Firewalls-in-UniFi), reserve an address and allow HA → board TCP 80 with return traffic. Restrict other clients, including IoT peers. No inbound connection to HA is needed. Workstation access does not prove the Pi can reach the VLAN.
- Hostname mDNS exists, with no suitable DNS-SD advertisement found. Prefer local DNS or reserved IP. Avoid enabling [cross-VLAN multicast](https://help.ui.com/hc/en-us/articles/12648701398807-UniFi-Gateway-Multicast-DNS-mDNS-Proxy) for this alone. A reassigned address could target another unit. No stable hardware identifier is exposed.
- Unknown HTML must fail safely. Request a versioned JSON status route with identity, current plugin and settings, plus volatile brightness and explicit rotation commands, if upstream collaboration becomes possible.

## 7. Proposed delivery sequence

1. **Read path.** Pin dependencies for [both test environments](docs/distribution.md#compatibility-proposal). Write failing tests from sanitized fixtures for parsing, malformed responses, timeouts, retries and recovery. Implement the async client and coordinator.
2. **Registration.** Test multiple devices, duplicates, reconfiguration, reload, unload, redaction and English/Traditional Chinese translations.
3. **Controls.** Mock the five fixed entities and selected plugin switches per board. Verify that opting in or out never changes rotation. Test interval conversions, missing plugins and failed imports. Cover external edits, slider and preset synchronization, brightness restore and rounding, off during a slider burst, ambient independence, missing fields and redundant writes. Test restart after a pending save, duplicate presses, 409, timeout and recovery without replay. Assert that setup, polling and diagnostics never write. Limit traffic to the seven routes in section 4. Verify physical controls, reboot and polling impact only with separate permission.
4. **Distribution.** Run Ruff, type checks, pytest, Hassfest and HACS validation. Test clean installs and upgrades in a disposable HA instance. Obtain explicit approval before publishing or submitting anything.

The [future MicroPython display plugin](docs/future-plugin.md) is independent. Begin with a small local snapshot and evaluate MQTT separately for event delivery.
