# Stock Art Matrix HTTP protocol

Research snapshot, 2026-12-17. These are private routes used by the settings page. The [official API reference](https://github.com/pimoroni/artmatrix/tree/f8d44f1fbccfbff0a2f8db64b4a06488440cb5c9/docs) covers on-device plugins. It offers no HTTP compatibility guarantee.

## Evidence and scope

Cloned [Pimoroni's firmware](https://github.com/pimoroni/artmatrix) and compared [the only published release, v1.0.0](https://github.com/pimoroni/artmatrix/releases/tag/v1.0.0) (2026-11-12, `273f265`) with [main at f8d44f1](https://github.com/pimoroni/artmatrix/compare/v1.0.0...f8d44f1fbccfbff0a2f8db64b4a06488440cb5c9). Only documentation changed. Target the observed v1.0.0 shapes. A [firmware-only UF2](https://github.com/pimoroni/artmatrix/blob/f8d44f1fbccfbff0a2f8db64b4a06488440cb5c9/README.md#updatingreflashing-firmware) can preserve the existing filesystem, so even a matching build label cannot guarantee matching HTML. Check fields at runtime.

**Physical evidence.** One provisioned v1.0.0 unit answered four sequential, unauthenticated GETs from the research workstation. No redirects, subresources, JavaScript, write requests or HA access. Timings are single observations. No raw responses, addresses or plugin inventories are included.

| GET | HTTP | Bytes | Elapsed | Observed |
|---|---|---:|---:|---|
| [`/`][settings] | 200 HTML | 23,402 | 0.50 s | Brightness and ambient attributes, firmware label and delay present. Inline script matched the checkout. |
| [`/plugins.json`][reads] | 200 JSON | 952 | 0.23 s | 12 installed, 6 disabled, hence 6 enabled. Names and hashes present. |
| [`/usage.json`][reads] | 200 JSON | 92 | 2.03 s | Four flash and heap fields. No SD fields in this sample. |
| [`/index.json`][reads] | 200 JSON | 8,833 | 0.27 s | 49 catalog entries, matching details and a Boolean offline flag. |

**Source evidence.** All write behavior, exceptional responses, persistence and light output below are from the code. Phase 1 included no physical write, reboot, power measurement or discovery capture. See [local tests](local-tests.md) for the subsequent mocked integration checks.

## Read contracts

All four GETs take no parameters. [Phew][server] defaults routes to GET, closes connections after responding and can stream the HTML without a content length. Read a bounded, complete body. Unexpected redirects, provisioning pages and incomplete markup are errors.

- [`/`][settings] renders `#brightness[data-value]` as an integer string from 0 to 100. The UI highlights the nearest preset among 0, 30, 60 and 100. Read the actual attribute. `#ambient_leds`, `#network_status` and `#plugin_label` use `data-value="True"` or `"False"`. JavaScript sets the checkboxes. Read `#delay_value[value]`, the selected option of `#delay_unit`, and `#time_zone[data-value]` for settings. The first `<small>` element after the Firmware label holds [the build tag or date][version]. No dedicated settings JSON was found.
- [`/plugins.json`][reads] returns ordered `plugins: string[]`, `disabled: string[]`, `names: {id: string}` and `hashes: {id: string|null}`. Manifest reads can leave map entries absent. Preserve order when filtering out disabled IDs. Hashes describe plugin files. They cannot identify a device.
- [`/usage.json`][reads] returns integer bytes for `flash_total`, `flash_free`, `mem_total`, `mem_free` and optionally the pair `sd_total`, `sd_free`. Flash means the root filesystem. Memory means the MicroPython heap. Compute used bytes as total minus free after checking bounds. The handler forces garbage collection and walks the heap.
- [`/index.json`][reads] returns a cached [catalog][catalog] with `plugins: {id: displayName}`, optional `details: {id: {description, author, category, hash}}` and `offline: bool`. A missing or unreadable cache yields an empty plugins map and `pending: true`, plus `offline`. Offline includes loss of internet with working LAN. Never use this flag for HA availability.
- Skip `/install.json` during inspection. [Reading a finished result clears it][install]. Skip plugin configuration pages as they import code and can contain credentials.

## Request and response reference

Use query parameters only where shown in the path. Form means `application/x-www-form-urlencoded` with content length. Phew keeps JSON bodies separate from form fields. Shorthand `OK` responses default to `text/html`. A malformed body can produce 400 or 408, a handler exception 500, and an incomplete request a disconnect. See [request handling][server] and [the browser's requests][frontend].

| Method and path | Form and behavior | Expected response | Storage effect |
|---|---|---|---|
| [`POST /brightness?value=N`][controls] | Empty body. Integer clamped to 0–100, omitted value defaults to 100. Reject invalid input locally. | 204 empty | Dirty |
| [`POST /ambient_leds`][controls] | `value=true` or `value=false`. Only literal lowercase `true` enables it. | 200 `OK` | Dirty |
| [`POST /active?plugin=ID&state=true`][order] | Empty body. Literal `false` disables, otherwise enables. Rebuilds eligible rotation. | 200 `OK`, 500 on failed enable/import | Dirty |
| [`POST /position?plugin=ID&pos=N`][order] | Empty body. Clamped zero-based index in the full list. Without `pos`, `action=up` moves up, otherwise down. | 200 `OK` | Dirty |
| [`POST /reorder`][order] | `delay_value=N&delay_unit=seconds`. Also accepts `minutes` or `hours`. UI minimum 1. Changes dwell time. | 204 empty | Dirty |
| [`GET /config?plugin=ID`][config] | No body. Imports an installed plugin to render its form or fallback. | 200 HTML, 404 unknown ID | Plugin dependent |
| [`POST /config?plugin=ID`][config] | Plugin-specific fields. Presence of `reset` deletes saved settings. Can invoke `process_config` and reload the plugin. | 303 to its config page, 404 unknown ID | Direct file write/delete, custom handler or no-op |
| [`POST /reboot`][controls] | UI sends `confirm=1`. Handler ignores it and schedules a reset after about 1 s. | 200 HTML, 409 text during installation | No explicit flush |
| [`POST /network_status`][controls] and [`POST /plugin_label`][controls] | `value=true` or `value=false`, same parsing as ambient. Toggle overlays. Neither reads status. | 200 `OK` | Dirty |
| [`POST /time_zone`][controls] | `value=KEY` from [the device's zone table][zones]. | 200 `OK`, 400 unknown zone | Dirty |
| [`POST /synctime`][controls] | UI sends `confirm=1`. Handler calls NTP. | 200 text `YYYY-MM-DD HH:MM:SS UTC±H[:MM]`, 502 text on failure | Sets clock, no config write |

**Dirty** means the handler marks the entire configuration for saving, even on identical input. A [two-second periodic task][period] checks the flag and [rewrites config.py][flush]. Multiple calls in one period can share a write. A successful response can precede the save. A fast reboot can lose pending settings. The four observed GET handlers do not mark the configuration dirty. [Request logging to file is disabled][logging]. The firmware independently [refreshes its index cache][watch] at a [15-minute interval][version] when online. No flash endurance estimate is available.

## What the device can actually do

- **Soft off.** The [browser][settings] calls 0 Off. The driver [maps 0 to zero light][light], [scales the gamma table to zero][gamma] and [scales the rear LEDs by applied light][leds]. The [power loop][target] can override the target during calibration. In normal operation the next rendered frame should be dark. The board stays active and rotation continues. No sleep or power route exists. Ambient enable persists independently of whether any LEDs are visible.
- **Rotation.** [Loading and reordering][rotation] preserve the current plugin when possible. Internet-dependent plugins can be excluded. [The draw loop][draw] advances on time or repeated failure. No HTTP field reports the current frame, and no route jumps, steps or pauses. Keeping only one eligible plugin could hold it, at the cost of rewriting user configuration. Zero delay would accelerate rotation. An empty rotation can show a QR screen.
- **Identity.** The [hostname][hostname] supports `<name>.local`. The pinned [MicroPython network stack][mdns] registers the interface name. No matching DNS-SD service registration, serial, immutable ID, MAC or RSSI was found in the HTTP API. A [wrong-host fallback][root] may expose the configured name via a 302. It is mutable and unsuitable for identification. In setup mode [provisioning replaces normal routes][boot].
- **Access.** The [server listens on TCP 80][boot]. No authentication, TLS or anti-forgery token is enforced by the settings handlers. Anyone with access could change settings or manage plugins. Restrict access even inside the IoT network. Do not expose this server to the internet.

[settings]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/html/settings.html#L15-L118
[frontend]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/html/settings.html#L121-L227
[server]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/python/phew/phew/server.py#L282-L443
[logging]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L65
[version]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L194-L239
[period]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L261
[flush]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L382-L414
[rotation]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L417-L537
[root]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L553-L587
[controls]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L622-L703
[order]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L706-L779
[config]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L840-L897
[reads]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L900-L966
[install]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L969-L979
[watch]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L1008-L1085
[draw]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L1461-L1530
[boot]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/firmware/main.py#L1566-L1596
[zones]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/python/timezones.py#L23-L87
[light]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/c/artmatrix/driver/artmatrix.cpp#L672-L708
[gamma]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/c/artmatrix/driver/artmatrix.cpp#L588-L597
[leds]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/c/artmatrix/driver/artmatrix.cpp#L858-L887
[target]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/c/artmatrix/driver/artmatrix.cpp#L981-L1002
[hostname]: https://github.com/pimoroni/artmatrix/blob/v1.0.0/modules/python/wifi.py#L51-L72
[mdns]: https://github.com/pimoroni/micropython/blob/f5a71a6f4b3e3b3527dafd31c2c1654b95e6f0f4/extmod/cyw43_config_common.h#L110-L118
[catalog]: https://github.com/pimoroni/artmatrix-plugins/blob/0e0aeaece30eb7e532aaa78e21240dbec72ee67b/index.json
