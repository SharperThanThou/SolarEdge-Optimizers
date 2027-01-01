"""Config flow for the SolarEdge Optimizers integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import re
from typing import Any

from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_create_clientsession
import voluptuous as vol

from .api import CloudSource, SourceAuthError, SourceError
from .const import (
    CONF_CONSECUTIVE_SAMPLES,
    CONF_GROUPS,
    CONF_LOW_OUTPUT_PERCENT,
    CONF_MIN_PEER_POWER,
    CONF_SCAN_INTERVAL,
    CONF_SITE_ID,
    CONF_STALE_AFTER,
    DEFAULT_CONSECUTIVE_SAMPLES,
    DEFAULT_LOW_OUTPUT_PERCENT,
    DEFAULT_MIN_PEER_POWER,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STALE_AFTER,
    DOMAIN,
    MIN_SCAN_INTERVAL,
)
from .coordinator import SolarEdgeOptimizersConfigEntry
from .entity import optimizer_display_name

_LOGGER = logging.getLogger(__name__)

# Fields of the comparison group forms.
CONF_GROUP = "group"
CONF_NAME = "name"
CONF_OPTIMIZERS = "optimizers"
# An optimizer needs at least two others to be compared with.
MIN_GROUP_SIZE = 3

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SITE_ID): str,
        vol.Required(CONF_USERNAME): selector.TextSelector(
            selector.TextSelectorConfig(
                type=selector.TextSelectorType.EMAIL, autocomplete="username"
            )
        ),
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(
                type=selector.TextSelectorType.PASSWORD,
                autocomplete="current-password",
            )
        ),
    }
)

REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(
                type=selector.TextSelectorType.PASSWORD,
                autocomplete="current-password",
            )
        ),
    }
)


async def _async_validate(
    hass: HomeAssistant, username: str, password: str, site_id: str
) -> str | None:
    """Try the credentials. Return an error key, or None on success."""
    session = async_create_clientsession(hass, auto_cleanup=False)
    try:
        layout = await CloudSource(
            session, username, password, site_id
        ).async_get_layout()
    except SourceAuthError:
        return "invalid_auth"
    except SourceError:
        return "cannot_connect"
    except Exception:
        _LOGGER.exception("Unexpected error validating SolarEdge credentials")
        return "unknown"
    finally:
        session.detach()
    if not layout.optimizers:
        return "no_optimizers"
    return None


class SolarEdgeOptimizersConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for SolarEdge Optimizers."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the site ID and portal credentials."""
        errors: dict[str, str] = {}
        if user_input is not None:
            site_id = str(user_input[CONF_SITE_ID]).strip()
            await self.async_set_unique_id(site_id)
            self._abort_if_unique_id_configured()

            error = await _async_validate(
                self.hass,
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                site_id,
            )
            if error is None:
                return self.async_create_entry(
                    title=f"SolarEdge site {site_id}",
                    data={**user_input, CONF_SITE_ID: site_id},
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication after the portal rejected the credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new password."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await _async_validate(
                self.hass,
                entry.data[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                entry.data[CONF_SITE_ID],
            )
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: SolarEdgeOptimizersConfigEntry,
    ) -> SolarEdgeOptimizersOptionsFlow:
        """Return the options flow."""
        return SolarEdgeOptimizersOptionsFlow()


def _number(
    minimum: float, maximum: float, step: float, unit: str
) -> selector.NumberSelector:
    """Build a number box selector."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): _number(
            MIN_SCAN_INTERVAL, 60, 1, "min"
        ),
        vol.Required(
            CONF_LOW_OUTPUT_PERCENT, default=DEFAULT_LOW_OUTPUT_PERCENT
        ): _number(5, 95, 1, "%"),
        vol.Required(CONF_MIN_PEER_POWER, default=DEFAULT_MIN_PEER_POWER): _number(
            0, 1000, 1, "W"
        ),
        vol.Required(
            CONF_CONSECUTIVE_SAMPLES, default=DEFAULT_CONSECUTIVE_SAMPLES
        ): _number(1, 20, 1, "samples"),
        vol.Required(CONF_STALE_AFTER, default=DEFAULT_STALE_AFTER): _number(
            30, 1440, 1, "min"
        ),
    }
)


class SolarEdgeOptimizersOptionsFlow(OptionsFlowWithReload):
    """Tune polling and the health check, and manage comparison groups."""

    _editing: str | None = None

    @property
    def _groups(self) -> dict[str, list[str]]:
        """Return the saved comparison groups."""
        return self.config_entry.options.get(CONF_GROUPS, {})

    def _save(self, changes: dict[str, Any]) -> ConfigFlowResult:
        """Save changed options and keep the others."""
        return self.async_create_entry(data={**self.config_entry.options, **changes})

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose what to configure."""
        options = ["settings", "add_group"]
        if self._groups:
            options += ["edit_group", "remove_group"]
        return self.async_show_menu(step_id="init", menu_options=options)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tune polling and the health check thresholds."""
        if user_input is not None:
            return self._save({key: int(value) for key, value in user_input.items()})
        return self.async_show_form(
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )

    async def async_step_add_group(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a comparison group."""
        return self._group_form("add_group", user_input)

    async def async_step_edit_group(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the comparison group to change."""
        if user_input is not None:
            self._editing = user_input[CONF_GROUP]
            return await self.async_step_change_group()
        return self._group_picker("edit_group")

    async def async_step_change_group(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change a comparison group's name or optimizers."""
        return self._group_form("change_group", user_input)

    async def async_step_remove_group(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remove a comparison group."""
        if user_input is not None:
            groups = dict(self._groups)
            groups.pop(user_input[CONF_GROUP], None)
            return self._save({CONF_GROUPS: groups})
        return self._group_picker("remove_group")

    def _group_picker(self, step_id: str) -> ConfigFlowResult:
        """Show a form to choose one of the groups."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_GROUP): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=list(self._groups),
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    def _group_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Show or save the form for a new group or the one being edited."""
        # The optimizers to choose from are only known while connected.
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")

        others = {
            name: serials
            for name, serials in self._groups.items()
            if name != self._editing
        }
        # An optimizer can be in one group, so leave out those in other groups.
        taken = {serial for serials in others.values() for serial in serials}
        choices = [
            selector.SelectOptionDict(
                value=optimizer.serial,
                label=f"{optimizer_display_name(optimizer)} ({optimizer.string_name})"
                if optimizer.string_name
                else optimizer_display_name(optimizer),
            )
            for optimizer in sorted(
                self.config_entry.runtime_data.layout.optimizers.values(),
                key=lambda optimizer: _natural_key(optimizer.name),
            )
            if optimizer.serial not in taken
        ]
        if len(choices) < MIN_GROUP_SIZE:
            return self.async_abort(reason="too_few_ungrouped")

        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            serials = user_input[CONF_OPTIMIZERS]
            if not name:
                errors[CONF_NAME] = "name_required"
            elif name.casefold() in (other.casefold() for other in others):
                errors[CONF_NAME] = "name_exists"
            if len(serials) < MIN_GROUP_SIZE:
                errors[CONF_OPTIMIZERS] = "group_too_small"
            if not errors:
                return self._save({CONF_GROUPS: {**others, name: serials}})
            suggested = user_input
        elif self._editing is not None:
            known = {choice["value"] for choice in choices}
            suggested = {
                CONF_NAME: self._editing,
                # A replaced optimizer may be gone from the site.
                CONF_OPTIMIZERS: [
                    serial
                    for serial in self._groups.get(self._editing, [])
                    if serial in known
                ],
            }
        else:
            suggested = {}

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): selector.TextSelector(),
                vol.Required(CONF_OPTIMIZERS): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=choices,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )


def _natural_key(name: str) -> list[tuple[bool, int, str]]:
    """Sort key that puts 1.1.2 before 1.1.10."""
    return [
        (not part.isdigit(), int(part) if part.isdigit() else 0, part.casefold())
        for part in re.split(r"(\d+)", name)
        if part
    ]
