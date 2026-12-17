"""Manual setup and address changes for a local Art Matrix."""

import re
from ipaddress import ip_address
from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import ArtMatrixClient, ArtMatrixError, InvalidResponse
from .const import CONF_PLUGINS, DOMAIN
from .coordinator import ArtMatrixEntry


def _normalize_host(value: str) -> str:
    """Accept a bare address or DNS name. Reject URL parts and scoped addresses."""
    host = value.strip().lower().removesuffix(".")
    if "%" not in host:
        try:
            return str(ip_address(host))
        except ValueError:
            pass
    if (
        len(host) > 253
        or re.fullmatch(r"[0-9.]+", host)
        or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        )
    ):
        raise ValueError("Invalid host")
    return host


class ArtMatrixConfigFlow(ConfigFlow, domain=DOMAIN):
    """Identify entries by normalized host until firmware exposes a stable ID."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._host_form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._host_form("reconfigure", user_input)

    async def _host_form(
        self, step: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry() if step == "reconfigure" else None
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                host = _normalize_host(user_input[CONF_HOST])
                self._async_abort_entries_match({CONF_HOST: host})
                await ArtMatrixClient(
                    async_get_clientsession(self.hass), host
                ).settings()
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            except InvalidResponse:
                errors["base"] = "invalid_device"
            except ArtMatrixError:
                errors["base"] = "cannot_connect"
            else:
                self._async_abort_entries_match({CONF_HOST: host})
                if entry:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={CONF_HOST: host},
                        title=f"Art Matrix ({host})"
                        if entry.title == f"Art Matrix ({entry.data[CONF_HOST]})"
                        else entry.title,
                    )
                return self.async_create_entry(
                    title=f"Art Matrix ({host})", data={CONF_HOST: host}
                )

        schema = probatio.Schema({probatio.Required(CONF_HOST): str})
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or (entry.data if entry else {})
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ArtMatrixEntry) -> OptionsFlowWithReload:
        return ArtMatrixOptionsFlow()


class ArtMatrixOptionsFlow(OptionsFlowWithReload):
    """Expose a subset of installed plugins without changing device settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry: ArtMatrixEntry = self.config_entry
        if user_input is not None:
            selected = list(dict.fromkeys(user_input.get(CONF_PLUGINS, [])))
            return self.async_create_entry(title="", data={CONF_PLUGINS: selected})

        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="inventory_failed")
        try:
            plugins = await entry.runtime_data.async_installed_plugins()
        except ArtMatrixError:
            return self.async_abort(reason="inventory_failed")

        selected = list(entry.runtime_data.selected)
        options = [
            SelectOptionDict(value=key, label=plugin.name)
            for key, plugin in plugins.items()
        ]
        # Keep a missing selection visible until the user explicitly removes it.
        options.extend(
            SelectOptionDict(value=key, label=key)
            for key in selected
            if key not in plugins
        )
        selector = SelectSelector(
            SelectSelectorConfig(
                options=options, multiple=True, mode=SelectSelectorMode.LIST
            )
        )
        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(CONF_PLUGINS, default=selected): selector,
                }
            ),
        )
