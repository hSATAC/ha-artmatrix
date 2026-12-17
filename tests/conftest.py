"""Local Home Assistant fixtures for both supported test providers."""

import pytest
from homeassistant.config_entries import ConfigEntryState

try:
    from pytest_homeassistant.common import MockConfigEntry
except ImportError:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

from .fixtures import BASE, HOST, page


@pytest.fixture
def entry(hass, enable_custom_integrations):
    entry = MockConfigEntry(domain="artmatrix", title="Art Matrix", data={"host": HOST})
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def board(hass, entry, aioclient_mock):
    aioclient_mock.get(BASE + "/", text=page())
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry
