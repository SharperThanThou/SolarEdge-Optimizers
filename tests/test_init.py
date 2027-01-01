"""Tests for setup, entities and error handling."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.solaredge_optimizers.api import (
    OptimizerReading,
    SourceAuthError,
    SourceError,
)
from custom_components.solaredge_optimizers.const import DOMAIN
from custom_components.solaredge_optimizers.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import INVERTER, STRING_A, make_readings


def entity_id(hass: HomeAssistant, serial: str, key: str) -> str:
    """Look up an entity id by its unique id."""
    platform = (
        "binary_sensor" if key in ("problem", "any_optimizer_problem") else "sensor"
    )
    result = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{serial}_{key}")
    assert result is not None, f"{serial}_{key}"
    return result


def get_device(
    hass: HomeAssistant, entry: MockConfigEntry, identifier: str
) -> dr.DeviceEntry:
    """Look up one of the entry's devices."""
    return next(
        device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        if (DOMAIN, identifier) in device.identifiers
    )


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up the integration."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_creates_entities(
    hass: HomeAssistant,
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    now: datetime,
) -> None:
    freezer.move_to(now)
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    serial = STRING_A[0]
    assert hass.states.get(entity_id(hass, serial, "power")).state == "300.0"
    assert hass.states.get(entity_id(hass, serial, "module_voltage")).state == "38.0"
    assert hass.states.get(entity_id(hass, serial, "optimizer_voltage")).state == "40.0"
    assert hass.states.get(entity_id(hass, serial, "current")).state == "8.0"
    assert hass.states.get(entity_id(hass, serial, "health")).state == "ok"
    assert hass.states.get(entity_id(hass, serial, "peer_ratio")).state == "100.0"
    assert hass.states.get(entity_id(hass, serial, "problem")).state == STATE_OFF
    health = hass.states.get(entity_id(hass, serial, "health"))
    assert health.attributes["string"] == "String 1.1"
    assert health.attributes["panel_model"] == "Silfab SLA-M 320"
    assert health.attributes["panel_power"] == 320.0
    assert health.attributes["panels"] == 1
    assert hass.states.get(entity_id(hass, INVERTER, "max_ac_power")).state == "7600.0"

    site = config_entry.unique_id
    assert hass.states.get(entity_id(hass, site, "unhealthy_optimizers")).state == "0"
    assert (
        hass.states.get(entity_id(hass, site, "any_optimizer_problem")).state
        == STATE_OFF
    )

    optimizer_device = get_device(hass, config_entry, serial)
    inverter_device = get_device(hass, config_entry, INVERTER)
    assert optimizer_device.name == "Optimizer 1.1.1"
    assert optimizer_device.model == "P401"
    assert optimizer_device.serial_number == serial
    assert optimizer_device.via_device_id == inverter_device.id
    assert inverter_device.via_device_id == get_device(hass, config_entry, site).id


async def test_no_deprecated_calls(
    hass: HomeAssistant,
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Home Assistant logs a warning when an integration uses an old API."""
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    assert "deprecated" not in caplog.text
    assert "Detected that custom integration" not in caplog.text


async def test_comparison_group_is_shown(
    hass: HomeAssistant, mock_source: AsyncMock, config_entry: MockConfigEntry
) -> None:
    """The card reads the group from the health sensor."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={"groups": {"East": STRING_A[:3]}}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    grouped = hass.states.get(entity_id(hass, STRING_A[0], "health"))
    assert grouped.attributes["comparison_group"] == "East"
    other = hass.states.get(entity_id(hass, STRING_A[3], "health"))
    assert other.attributes["comparison_group"] is None


async def test_problem_is_reported(
    hass: HomeAssistant,
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    now: datetime,
) -> None:
    freezer.move_to(now)
    await setup(hass, config_entry)
    bad = STRING_A[0]

    for sample in range(1, 4):
        freezer.tick(timedelta(minutes=15))
        mock_source.async_get_readings.return_value = make_readings(
            now + sample * timedelta(minutes=15), overrides={bad: 0.0}
        )
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    assert hass.states.get(entity_id(hass, bad, "health")).state == "no_output"
    assert hass.states.get(entity_id(hass, bad, "problem")).state == STATE_ON
    site = config_entry.unique_id
    assert hass.states.get(entity_id(hass, site, "unhealthy_optimizers")).state == "1"
    site_problem = hass.states.get(entity_id(hass, site, "any_optimizer_problem"))
    assert site_problem.state == STATE_ON
    assert site_problem.attributes["unhealthy_optimizers"] == [
        {"name": "Optimizer 1.1.1", "serial": bad, "status": "no_output"}
    ]


async def test_stale_readings_report_zero_power(
    hass: HomeAssistant,
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    now: datetime,
) -> None:
    freezer.move_to(now)
    mock_source.async_get_readings.return_value = make_readings(
        now - timedelta(hours=6)
    )
    await setup(hass, config_entry)
    serial = STRING_A[0]
    assert hass.states.get(entity_id(hass, serial, "power")).state == "0.0"
    assert hass.states.get(entity_id(hass, serial, "module_voltage")).state == "unknown"
    assert (
        hass.states.get(entity_id(hass, serial, "last_measurement")).state != "unknown"
    )


async def test_setup_retries_on_connection_error(
    hass: HomeAssistant, mock_source: AsyncMock, config_entry: MockConfigEntry
) -> None:
    mock_source.async_get_layout.side_effect = SourceError("down")
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant, mock_source: AsyncMock, config_entry: MockConfigEntry
) -> None:
    mock_source.async_get_readings.side_effect = SourceAuthError("expired")
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_unload(
    hass: HomeAssistant, mock_source: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await setup(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics_redacts_credentials(
    hass: HomeAssistant, mock_source: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await setup(hass, config_entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diagnostics["entry"]["data"]["password"] == "**REDACTED**"
    assert diagnostics["entry"]["data"]["username"] == "**REDACTED**"
    assert len(diagnostics["readings"]) == 10


async def test_disabled_device_is_ignored(
    hass: HomeAssistant,
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    now: datetime,
) -> None:
    """A replaced optimizer the portal still lists can be silenced."""
    freezer.move_to(now)
    ghost = STRING_A[0]
    readings = make_readings(now - timedelta(minutes=5))
    readings[ghost] = OptimizerReading(
        serial=ghost,
        power=0.0,
        voltage=44.0,
        optimizer_voltage=1.0,
        last_measurement=now - timedelta(days=30),
    )
    mock_source.async_get_readings.return_value = readings
    await setup(hass, config_entry)

    site = config_entry.unique_id
    assert hass.states.get(entity_id(hass, site, "unhealthy_optimizers")).state == "1"
    assert hass.states.get(entity_id(hass, ghost, "health")).state == "safe_mode"

    devices = dr.async_get(hass)
    device = get_device(hass, config_entry, ghost)
    devices.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get(entity_id(hass, site, "unhealthy_optimizers")).state == "0"
    site_problem = hass.states.get(entity_id(hass, site, "any_optimizer_problem"))
    assert site_problem.state == STATE_OFF
    assert site_problem.attributes["unhealthy_optimizers"] == []
    # It no longer counts as a peer either.
    assert config_entry.runtime_data.data.health[STRING_A[1]].peer_count == 3
