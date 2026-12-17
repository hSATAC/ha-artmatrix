"""Only explicitly chosen rotation switches belong in Home Assistant."""

import json
import logging
from unittest.mock import AsyncMock, patch

import pytest
from custom_components.artmatrix.diagnostics import async_get_config_entry_diagnostics
from homeassistant.const import EntityCategory
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .fixtures import BASE, FIXED_KEYS, INVENTORY, call, entity_id, page


async def choose(hass, board, keys):
    form = await hass.config_entries.options.async_init(board.entry_id)
    assert form["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {"plugins": keys}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


def plugin_states(hass, board):
    registry = er.async_get(hass)
    prefix = board.entry_id + "_plugin_"
    return {
        item.unique_id.removeprefix(prefix): hass.states.get(item.entity_id).state
        for item in er.async_entries_for_config_entry(registry, board.entry_id)
        if item.unique_id.startswith(prefix)
    }


@pytest.fixture
async def selected(hass, board, aioclient_mock):
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    await choose(hass, board, ["stars", "ocean"])
    return board


async def test_options_list(hass, board, aioclient_mock):
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    form = await hass.config_entries.options.async_init(board.entry_id)
    selector = form["data_schema"].schema["plugins"]
    assert selector.config["multiple"]
    assert selector.config["options"] == [
        {"label": "Star Field", "value": "stars"},
        {"label": "Ocean", "value": "ocean"},
        {"label": "3d_pipes", "value": "3d_pipes"},
    ]
    assert plugin_states(hass, board) == {}
    assert aioclient_mock.call_count == 2


async def test_plugin_labels_group_in_configuration(hass, board, aioclient_mock):
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    await choose(hass, board, ["stars", "ocean", "3d_pipes"])
    entries = er.async_entries_for_config_entry(er.async_get(hass), board.entry_id)
    assert sorted(e.original_name for e in entries if e.entity_category is None) == [
        "Ambient LEDs",
        "Brightness preset",
        "Display",
    ]
    assert sorted(
        e.original_name for e in entries if e.entity_category is EntityCategory.CONFIG
    ) == [
        "Plugin · 3d_pipes",
        "Plugin · Ocean",
        "Plugin · Star Field",
        "Restart",
        "Rotation interval",
    ]


async def test_plugin_label_upgrade_preserves_ids_and_names(
    hass, board, aioclient_mock
):
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "switch",
        "artmatrix",
        f"{board.entry_id}_plugin_ocean",
        config_entry=board,
        suggested_object_id="art_matrix_ocean_in_rotation",
        original_name="Ocean in rotation",
        has_entity_name=True,
    )
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    await choose(hass, board, ["ocean"])
    assert entity_id(hass, board, "plugin_ocean") == old.entity_id
    assert registry.async_get(old.entity_id).original_name == "Plugin · Ocean"
    assert registry.async_get(old.entity_id).entity_category is EntityCategory.CONFIG
    registry.async_update_entity(old.entity_id, name="Waves")
    await choose(hass, board, ["ocean", "stars"])
    assert registry.async_get(old.entity_id).name == "Waves"
    assert all(method == "GET" for method, *_ in aioclient_mock.mock_calls)


@pytest.mark.parametrize("target", ["device_id", "area_id"])
async def test_bulk_switch_command_leaves_rotation_intact(
    hass, selected, aioclient_mock, target
):
    ambient = entity_id(hass, selected, "ambient_leds")
    device_id = er.async_get(hass).async_get(ambient).device_id
    area = ar.async_get(hass).async_get_or_create("Office")
    dr.async_get(hass).async_update_device(device_id, area_id=area.id)
    aioclient_mock.clear_requests()
    aioclient_mock.post(BASE + "/ambient_leds", text="OK")
    aioclient_mock.get(BASE + "/", text=page(60, False))
    await hass.services.async_call(
        "switch",
        "turn_off",
        {target: device_id if target == "device_id" else area.id},
        blocking=True,
    )
    assert hass.states.get(ambient).state == "off"
    assert plugin_states(hass, selected) == {"stars": "on", "ocean": "off"}
    assert [(method, url.path) for method, url, *_ in aioclient_mock.mock_calls] == [
        ("POST", "/ambient_leds"),
        ("GET", "/"),
    ]


async def test_selection_is_local_and_cleans_registry(hass, selected, aioclient_mock):
    assert plugin_states(hass, selected) == {"stars": "on", "ocean": "off"}
    ocean = entity_id(hass, selected, "plugin_ocean")
    assert "Ocean" in hass.states.get(ocean).name
    await choose(hass, selected, ["ocean"])
    assert plugin_states(hass, selected) == {"ocean": "off"}
    assert entity_id(hass, selected, "plugin_ocean") == ocean
    await choose(hass, selected, [])
    assert plugin_states(hass, selected) == {}
    assert len(
        er.async_entries_for_config_entry(er.async_get(hass), selected.entry_id)
    ) == len(FIXED_KEYS)
    assert all(method == "GET" for method, *_ in aioclient_mock.mock_calls)
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    await selected.runtime_data.async_refresh()
    assert aioclient_mock.call_count == 1


async def test_shared_inventory_poll_and_diagnostics(hass, selected, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(BASE + "/plugins.json", json=dict(INVENTORY, disabled=["stars"]))
    await selected.runtime_data.async_refresh()
    assert plugin_states(hass, selected) == {"stars": "off", "ocean": "on"}
    diagnostics = await async_get_config_entry_diagnostics(hass, selected)
    assert "stars" not in json.dumps(diagnostics)
    assert [(method, url.path) for method, url, *_ in aioclient_mock.mock_calls] == [
        ("GET", "/"),
        ("GET", "/plugins.json"),
    ]


@pytest.mark.parametrize("path", ["/", "/plugins.json"])
async def test_poll_only_retries_the_failed_resource(
    hass, selected, aioclient_mock, path
):
    aioclient_mock.clear_requests()
    settings = aioclient_mock.request("get", BASE + "/", text=page(0))
    inventory = aioclient_mock.request("get", BASE + "/plugins.json", json=INVENTORY)
    failed = settings if path == "/" else inventory
    failed.side_effect = AsyncMock(side_effect=[TimeoutError(), failed])
    with patch("custom_components.artmatrix.coordinator.sleep") as pause:
        await selected.runtime_data.async_refresh()
    pause.assert_awaited_once_with(1)
    assert [(method, url.path) for method, url, *_ in aioclient_mock.mock_calls] == [
        ("GET", "/"),
        ("GET", path),
        ("GET", "/plugins.json"),
    ]
    assert plugin_states(hass, selected) == {"stars": "on", "ocean": "off"}
    assert hass.states.get(entity_id(hass, selected, "display")).state == "off"


async def test_inventory_outage_warns_once_and_preserves_display(
    hass, selected, aioclient_mock, caplog
):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(BASE + "/plugins.json", exc=TimeoutError("private-data"))
    caplog.clear()
    with patch("custom_components.artmatrix.coordinator.sleep") as pause:
        await selected.runtime_data.async_refresh()
        await selected.runtime_data.async_refresh()
    pause.assert_awaited_once_with(1)
    assert plugin_states(hass, selected) == {
        "stars": "unavailable",
        "ocean": "unavailable",
    }
    assert hass.states.get(entity_id(hass, selected, "display")).state == "on"
    warnings = [r.message for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert "GET /plugins.json" in warnings[0]
    assert "TimeoutError" in warnings[0]
    assert "private-data" not in caplog.text


@pytest.mark.parametrize("failed", [True, False])
async def test_missing_plugin_or_inventory_and_recovery(
    hass, selected, aioclient_mock, failed
):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(
        BASE + "/plugins.json",
        json={"plugins": ["stars"], "disabled": []},
        exc=TimeoutError if failed else None,
    )
    await selected.runtime_data.async_refresh()
    assert plugin_states(hass, selected) == {
        "stars": "unavailable" if failed else "on",
        "ocean": "unavailable",
    }
    assert hass.states.get(entity_id(hass, selected, "display")).state == "on"
    if failed:
        form = await hass.config_entries.options.async_init(selected.entry_id)
        assert form["reason"] == "inventory_failed"
        assert selected.options["plugins"] == ["stars", "ocean"]
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    await selected.runtime_data.async_refresh()
    assert plugin_states(hass, selected) == {"stars": "on", "ocean": "off"}


@pytest.mark.parametrize(
    ("key", "service", "disabled", "state"),
    [
        ("ocean", "turn_on", [], "true"),
        ("stars", "turn_off", ["stars", "ocean"], "false"),
    ],
)
async def test_membership_only(
    hass, selected, aioclient_mock, key, service, disabled, state
):
    aioclient_mock.clear_requests()
    before = aioclient_mock.request("get", BASE + "/plugins.json", json=INVENTORY)
    after = aioclient_mock.request(
        "get", BASE + "/plugins.json", json=dict(INVENTORY, disabled=disabled)
    )
    responses = iter([before, after])

    async def inventory(*args):
        return next(responses)

    before.side_effect = inventory
    aioclient_mock.post(BASE + "/active", text="OK")
    await call(hass, selected, f"plugin_{key}", service)
    assert [
        (method, str(url.relative()), data)
        for method, url, data, _ in aioclient_mock.mock_calls
    ] == [
        ("GET", "/plugins.json", None),
        ("POST", f"/active?plugin={key}&state={state}", None),
        ("GET", "/plugins.json", None),
    ]
    assert plugin_states(hass, selected)[key] == ("on" if state == "true" else "off")


async def test_noop_and_uninstalled_do_not_write(hass, selected, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        BASE + "/plugins.json", json={"plugins": ["stars"], "disabled": []}
    )
    await call(hass, selected, "plugin_stars", "turn_on")
    assert plugin_states(hass, selected)["ocean"] == "unavailable"
    assert aioclient_mock.call_count == 1


async def test_removed_after_poll_skips_write(hass, selected, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        BASE + "/plugins.json", json={"plugins": ["stars"], "disabled": []}
    )
    with pytest.raises(HomeAssistantError):
        await call(hass, selected, "plugin_ocean", "turn_on")
    assert plugin_states(hass, selected)["ocean"] == "unavailable"
    assert aioclient_mock.call_count == 1


async def test_failed_plugin_import_refreshes_state(hass, selected, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    aioclient_mock.post(
        BASE + "/active", status=500, text="This plugin failed to start"
    )
    with pytest.raises(HomeAssistantError):
        await call(hass, selected, "plugin_ocean", "turn_on")
    assert plugin_states(hass, selected)["ocean"] == "off"
    assert [m for m, *_ in aioclient_mock.mock_calls] == ["GET", "POST", "GET"]


async def test_settings_change_skips_plugin_manifest_reads(
    hass, selected, aioclient_mock
):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(60, False))
    aioclient_mock.post(BASE + "/ambient_leds", text="OK")
    await call(hass, selected, "ambient_leds", "turn_off")
    assert [url.path for _, url, *_ in aioclient_mock.mock_calls] == [
        "/ambient_leds",
        "/",
    ]
    assert plugin_states(hass, selected) == {"stars": "on", "ocean": "off"}


async def test_initial_inventory_failure_is_recoverable(hass, entry, aioclient_mock):
    hass.config_entries.async_update_entry(entry, options={"plugins": ["ocean"]})
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(BASE + "/plugins.json", exc=TimeoutError)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert plugin_states(hass, entry) == {"ocean": "unavailable"}
    assert hass.states.get(entity_id(hass, entry, "display")).state == "on"
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    await entry.runtime_data.async_refresh()
    assert plugin_states(hass, entry) == {"ocean": "off"}


async def test_empty_inventory_allows_removing_missing_switches(
    hass, selected, aioclient_mock
):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page())
    aioclient_mock.get(BASE + "/plugins.json", json={"plugins": [], "disabled": []})
    await choose(hass, selected, [])
    assert plugin_states(hass, selected) == {}
    assert all(method == "GET" for method, *_ in aioclient_mock.mock_calls)


async def test_pending_selection_retains_missing_ids(hass, selected, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        BASE + "/plugins.json", json={"plugins": ["stars"], "disabled": []}
    )
    form = await hass.config_entries.options.async_init(selected.entry_id)
    schema = form["data_schema"]
    assert schema({})["plugins"] == ["stars", "ocean"]
    assert schema({"plugins": []}) == {"plugins": []}


async def test_inventory_failure_never_writes_or_hides_display(
    hass, selected, aioclient_mock
):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/plugins.json", text="incomplete")
    with pytest.raises(HomeAssistantError) as error:
        await call(hass, selected, "plugin_ocean", "turn_on")
    assert error.value.translation_key == "inventory_failed"
    assert aioclient_mock.call_count == 1
    assert hass.states.get(entity_id(hass, selected, "display")).state == "on"
    assert (await async_get_config_entry_diagnostics(hass, selected))[
        "error"
    ] == "inventory_failed"
