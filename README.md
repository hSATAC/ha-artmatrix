# Pimoroni Art Matrix for Home Assistant

Control a [Pimoroni Art Matrix](https://shop.pimoroni.com/products/artmatrix) running stock firmware over local HTTP. This independent custom integration needs no additional display plugin or cloud account.

<!-- ha-marketplace:exclude-start -->

[![Install Pimoroni Art Matrix via HACS or Home Assistant Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=hSATAC&repository=ha-artmatrix&category=integration)

[Installation](#installation) · [Controls](#controls) · [Brightness shortcuts](#brightness-shortcuts) · [Troubleshooting](#troubleshooting) · [Changelog](CHANGELOG.md)

<!-- ha-marketplace:exclude-end -->

**Compatibility** — Home Assistant 2026.10.4 or newer. The integration reads the settings page on stock firmware v1.0.0. Other firmware versions may change that page. The interface is available in English and Traditional Chinese.

## Screenshots

The [device page](docs/screenshots/device-controls.jpg) shows a switch for each plugin you select in [Configure](docs/screenshots/plugin-switches.jpg). Here, **Earthquake Map** is selected but switched off, so the display skips it during rotation.

<p align="center">
  <img src="https://raw.githubusercontent.com/hSATAC/ha-artmatrix/main/docs/screenshots/device-controls.jpg" width="360" alt="Art Matrix device controls with three of four plugin switches on">
  <img src="https://raw.githubusercontent.com/hSATAC/ha-artmatrix/main/docs/screenshots/plugin-switches.jpg" width="360" alt="Choose plugin switches with Earthquake Map, Firework, Retro Rail and Weather selected">
</p>

## Controls

| Entity | What it does |
|---|---|
| Display | Adjust panel brightness. Off requests 0% brightness. The board remains powered and rotation continues. On restores the last confirmed nonzero brightness, falling back to 30%. |
| Brightness preset | Choose Off (0%), Low (30%), Medium (60%) or Full (100%). Other display levels appear as Custom. |
| Ambient LEDs | Enable the rear lighting effect independently of the panel brightness. |
| Rotation interval | Set the time per plugin in whole seconds from 1 to 86,400. After a reboot the device page may round the displayed interval down to whole minutes or hours. |
| Restart | Request a reboot. Check the board before retrying if the request times out. |
| Plugin · *name* (optional) | Include or exclude an installed plugin from rotation. Look for the puzzle icons under Configuration. |

Under **Settings → Devices & services → Pimoroni Art Matrix → Configure**, select the plugins that need switches. Start with none or choose a subset. Changing this selection only changes which switches Home Assistant creates. Turning a switch on or off changes the board's rotation. An enabled plugin may take time to appear. Keep at least one eligible plugin enabled to avoid the firmware's QR screen.

To change rotation in an automation, target the individual plugin switches by entity ID. A `switch.turn_off` action targeting the device or area turns off Ambient LEDs and leaves the plugin selection intact.

Install, order and configure plugins in the board's web interface. Stock firmware does not report the currently displayed plugin or provide an immediate selection command.

### Brightness shortcuts

Use **Display** for fine adjustments. At 50%, **Brightness preset** shows **Custom** and the display stays at 50%. Selecting Medium moves the slider to 60% and removes Custom from the list. Both controls share the same brightness reading and send a single change to the board.

For four fixed buttons, add a [Tile card with Select options](https://www.home-assistant.io/dashboards/features/#select-options) and replace the example entity ID with yours. The tile still shows Custom when the slider is between presets.

```yaml
type: tile
entity: select.art_matrix_brightness_preset
features:
  - type: select-options
    style: buttons
    options: ["off", "low", "medium", "full"]
```

Automations can call `select.select_option` with one of the four keys above. To set a custom level, use `light.turn_on` with `brightness_pct` on Display.

## Installation

Connect the Art Matrix to Wi-Fi and confirm that Home Assistant can reach its settings page. Choose one installation method.

- **Marketplace (Home Assistant 2026.11 and newer)** — As an administrator, open **Settings → Marketplace** and search for **Pimoroni Art Matrix**. Open the result, select **Install** and confirm. If it isn't listed yet, select **Add from link**, enter `https://github.com/hSATAC/ha-artmatrix` and select **Add**. Connect GitHub if prompted. If asked to choose a type, select **Integration**, then select **Add** again. Open the repository and install it.
- **Standalone HACS (Home Assistant 2026.10.4)** — Open **HACS** and search for **Pimoroni Art Matrix**. Open the result, select **Download** and confirm. If it isn't listed yet, go to **⋮ → Custom repositories** and add `https://github.com/hSATAC/ha-artmatrix` as an **Integration**. Search again and download it.
- **Manual installation** — Download **Source code (zip)** from the [latest stable release](https://github.com/hSATAC/ha-artmatrix/releases/latest). Extract it and copy only the `custom_components/artmatrix` folder into `<config>/custom_components/`. Check that `<config>/custom_components/artmatrix/manifest.json` exists, then restart Home Assistant.

### Connect a display

1. Follow any restart prompt. Open **Settings → Devices & services → Add integration** and search for **Pimoroni Art Matrix**.
2. Enter the board's IP address or hostname without a URL scheme, port or path. Add each board once. Use **Reconfigure** if its address changes.
3. Open the device page to check the brightness against the board's settings page. To add optional switches, open **Configure** on the integration entry.

### Updates

Use **Settings → Updates** in Marketplace or the repository page in HACS. If you installed from `main`, choose the stable release when offered and keep your existing integration entry. For a manual update, back up your configuration, replace the `artmatrix` folder with the one from the new release and restart Home Assistant.

When upgrading from a development build, review automations that target a whole device or area. Use explicit entity IDs to change plugin switches under **Configuration**.

## Local network and storage

Allow Home Assistant to initiate connections to the board on **TCP port 80** and allow return traffic. Across VLANs, use a reserved address or a hostname Home Assistant can resolve. The board needs no inbound access to Home Assistant. Its HTTP controls are unauthenticated, so restrict access to trusted clients and keep the board off the public internet. GitHub access is only needed for installation and updates.

The integration polls every 30 seconds. Each poll reads the settings page and, if any plugin switches are selected, one shared plugin inventory. If a working endpoint times out or disconnects, the integration waits one second and retries only that GET once. A successful retry keeps the controls available. Invalid responses skip this retry.

Settings changes can persist to flash. Prefer discrete brightness levels and avoid continuously writing from a changing sensor.

## Troubleshooting

- **Cannot add the display.** Check the host and network route from Home Assistant. A browser on another VLAN may have different access. Verify that the address opens the stock settings page and that the same board has not already been added under a different address.
- **Missing plugin switches.** Open **Configure** on the integration entry, select plugins and save. Look under **Configuration** on the device page. Refresh the browser if icons still look outdated.

### Understanding Activity

- **Restart returns to Unknown.** Home Assistant [buttons](https://www.home-assistant.io/integrations/button/#button-states) show the last press time. An unpressed button can return to Unknown after a reload or connection recovery. This does not indicate a reboot.
- **Briefly Unavailable after changing the plugin selection in Configure.** Home Assistant [reloads the integration](https://contributors.home-assistant.io/core/integrations/options-flow/) to update the list of switches. This leaves the board settings unchanged.
- **All controls become Unavailable together.** Check **Settings → System → Logs** for `GET / failed`. A failed settings poll affects every entity. With polling enabled, the integration checks again after about 5, 10, 20 and then 30 seconds until a read succeeds.
- **Only plugin switches become Unavailable.** A `GET /plugins.json failed` warning means the shared inventory could not be read. The next regular poll checks it again. If only one switch is affected, check that the plugin is still installed.

The log names the failure type. `TimeoutError` means the request exceeded its time limit. `ServerDisconnectedError` means the server closed the connection unexpectedly. `InvalidResponse` means the HTTP status or content did not match the expected format. Enable debug logging for the integration to see individual retries and successful recoveries.

During a command, a connection error reading the settings page triggers one more read after one second. The board may have applied a change even if Home Assistant could not confirm it. Check the board before repeating the command. The integration never resends a write automatically.

## Support and development

Read the [changelog](CHANGELOG.md) for release notes and the [protocol notes](docs/stock-protocol.md) for firmware limitations. The [verification guide](docs/local-tests.md) distinguishes simulated tests from hardware observations.

See [Contributing](CONTRIBUTING.md) for reporting a problem, removing private details and testing a change. Maintainers can follow the [release and catalog checklist](docs/distribution.md).

## License

[MIT License](LICENSE) © 2026 hSATAC.
