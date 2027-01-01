"""Tests for serving and registering the bundled dashboard card."""

from __future__ import annotations

from http import HTTPStatus
import json
import re
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.solaredge_optimizers.card import CARD_PATH, CARD_URL

MANIFEST = json.loads((CARD_PATH.parents[1] / "manifest.json").read_text())
VERSIONED_URL = f"{CARD_URL}?v={MANIFEST['version']}"
OTHER = {"id": "other", "type": "module", "url": "/local/other-card.js"}


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up the integration."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def store_resources(hass_storage: dict[str, Any], *items: dict[str, str]) -> None:
    """Pretend these dashboard resources were saved earlier."""
    hass_storage["lovelace_resources"] = {
        "version": 1,
        "minor_version": 1,
        "key": "lovelace_resources",
        "data": {"items": list(items)},
    }


def resource_urls(hass: HomeAssistant) -> list[str]:
    """Return the URLs of the dashboard resources."""
    return [item["url"] for item in hass.data[LOVELACE_DATA].resources.async_items()]


def test_card_version_matches_integration() -> None:
    """The card logs its version, so it has to follow the manifest's."""
    match = re.search(r'^const VERSION = "(.+)";$', CARD_PATH.read_text(), re.M)
    assert match is not None
    assert match[1] == MANIFEST["version"]


async def test_card_is_served(
    hass: HomeAssistant,
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    await setup(hass, config_entry)
    client = await hass_client_no_auth()
    response = await client.get(VERSIONED_URL)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.headers["Content-Type"]
    assert await response.read() == CARD_PATH.read_bytes()


async def test_card_is_added_and_other_resources_kept(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
) -> None:
    store_resources(hass_storage, OTHER)
    await setup(hass, config_entry)
    items = hass.data[LOVELACE_DATA].resources.async_items()
    assert [(item["type"], item["url"]) for item in items] == [
        ("module", OTHER["url"]),
        ("module", VERSIONED_URL),
    ]

    await hass.config_entries.async_reload(config_entry.entry_id)
    assert resource_urls(hass) == [OTHER["url"], VERSIONED_URL]


async def test_card_is_updated_to_new_version(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
) -> None:
    old = {"id": "card", "type": "module", "url": f"{CARD_URL}?v=0.0.1"}
    store_resources(hass_storage, old, OTHER)
    await setup(hass, config_entry)
    assert resource_urls(hass) == [VERSIONED_URL, OTHER["url"]]


async def test_separate_copy_is_reported_and_kept(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    url = (
        "/hacsfiles/SolarEdge-Optimizers-Card/solaredge-optimizers-card.js?hacstag=123"
    )
    store_resources(hass_storage, {"id": "hacs", "type": "module", "url": url})
    await setup(hass, config_entry)
    assert resource_urls(hass) == [url, VERSIONED_URL]
    assert f"a separate copy is also installed ({url})" in caplog.text


async def test_card_is_removed_with_the_last_site(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_source: AsyncMock,
    config_entry: MockConfigEntry,
) -> None:
    store_resources(hass_storage, OTHER)
    second = MockConfigEntry(
        domain=config_entry.domain, unique_id="7654321", data=dict(config_entry.data)
    )
    # Setting up the component sets up both sites at once.
    config_entry.add_to_hass(hass)
    second.add_to_hass(hass)
    assert await async_setup_component(hass, config_entry.domain, {})
    await hass.async_block_till_done()
    assert resource_urls(hass) == [OTHER["url"], VERSIONED_URL]

    await hass.config_entries.async_remove(second.entry_id)
    assert resource_urls(hass) == [OTHER["url"], VERSIONED_URL]
    await hass.config_entries.async_remove(config_entry.entry_id)
    assert resource_urls(hass) == [OTHER["url"]]


async def test_card_with_yaml_resources(
    hass: HomeAssistant, mock_source: AsyncMock, config_entry: MockConfigEntry
) -> None:
    """Resources in YAML are read-only, so the frontend loads the card."""
    resource = {"type": "module", "url": OTHER["url"]}
    assert await async_setup_component(
        hass, "lovelace", {"lovelace": {"mode": "yaml", "resources": [resource]}}
    )
    await setup(hass, config_entry)
    assert resource_urls(hass) == [OTHER["url"]]
    assert VERSIONED_URL in hass.data[DATA_EXTRA_MODULE_URL].urls

    await hass.config_entries.async_remove(config_entry.entry_id)
    assert VERSIONED_URL not in hass.data[DATA_EXTRA_MODULE_URL].urls
