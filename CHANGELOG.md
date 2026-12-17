# Changelog

## 0.1.0 — 2026-12-17

First stable release for Pimoroni Art Matrix with stock firmware v1.0.0. Requires Home Assistant 2026.10.4 or newer.

### Upgrading from a development build

Keep the existing configuration entry. Plugin switches now appear under **Configuration** with puzzle icons and names such as **Plugin · Aurora**. Existing entity IDs and custom names are preserved. To change rotation in an automation, target individual switches by entity ID. Device and area actions now skip them.

### Features

- Add one or more displays by IP address or hostname and reconfigure a board when its address changes.
- Adjust the display with a brightness slider or choose Off, Low, Medium or Full. Other levels appear as Custom. Turning the display back on restores its last known nonzero level.
- Control the rear Ambient LEDs, set the rotation interval and request a restart.
- Choose which installed plugins have switches in Home Assistant. Change rotation membership independently for each plugin.
- Poll the local settings page every 30 seconds. Retry a transient read failure once, limit repeated slider writes and never replay a write automatically.
- Use English or Traditional Chinese translations and export diagnostics without addresses or raw device responses.

### Known limitations

- Off sets brightness to zero. The board stays powered and rotation continues.
- Enabling a plugin adds it to rotation. Stock firmware provides no current-plugin readout or immediate selection command.
- The firmware may round a rotation interval down to whole minutes or hours after a reboot. Its settings page can change between firmware versions.
- Device settings can persist to flash. Avoid frequent writes from sensor-driven automations.
