"""Small, synthetic stock firmware responses."""

HOST = "matrix.test"
BASE = f"http://{HOST}"
FIXED_KEYS = (
    "display",
    "brightness_preset",
    "ambient_leds",
    "rotation_interval",
    "restart",
)
INVENTORY = {
    "plugins": ["stars", "ocean", "3d_pipes"],
    "disabled": ["ocean"],
    "names": {"stars": "Star Field", "ocean": "Ocean"},
}


def page(brightness=60, ambient=True, value=5, unit="minutes"):
    """Render the relevant controls from the stock HTML."""
    choices = "".join(
        f'<option value="{name}" {"selected" if name == unit else ""}>{name}</option>'
        for name in ("seconds", "minutes", "hours")
    )
    return f"""<!DOCTYPE html><title>Art Matrix Configuration</title>
        <div class="presets" id="brightness" data-value="{brightness}"></div>
        <input id="delay_value" value="{value}">
        <select id="delay_unit">{choices}</select>
        <select id="time_zone"><option selected>UTC</option></select>
        <input id="ambient_leds" data-value="{ambient}">
        <label>Firmware</label><small>v1.0.0</small><small>Latest</small>
        <footer></footer><script>loadPluginList();</script>"""


def entity_id(hass, entry, key):
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    return next(
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.unique_id == f"{entry.entry_id}_{key}"
    )


async def call(hass, entry, key, service, **data):
    target = entity_id(hass, entry, key)
    await hass.services.async_call(
        target.split(".")[0], service, {"entity_id": target, **data}, blocking=True
    )
