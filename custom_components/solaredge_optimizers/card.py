"""Serve the bundled dashboard card and register it as a dashboard resource."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Final

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_FILENAME: Final = "solaredge-optimizers-card.js"
CARD_PATH: Final = Path(__file__).parent / "www" / CARD_FILENAME
CARD_URL: Final = f"/{DOMAIN}/{CARD_FILENAME}"

# Sites are set up at the same time, and must not each add the card.
DATA_LOCK: HassKey[asyncio.Lock] = HassKey(f"{DOMAIN}_card_lock")
# The URL loaded through the frontend, when resources are managed in YAML.
DATA_EXTRA_URL: HassKey[str] = HassKey(f"{DOMAIN}_card_extra_url")


async def async_serve_card(hass: HomeAssistant) -> None:
    """Serve the card's file. Paths can't be removed, so call this only once."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(CARD_PATH), cache_headers=False)]
    )


async def async_register_card(hass: HomeAssistant) -> None:
    """Add the card to the dashboard resources, or update its version there."""
    integration = await async_get_integration(hass, DOMAIN)
    # The version makes browsers fetch the new file after an update.
    url = f"{CARD_URL}?v={integration.version}"

    async with hass.data.setdefault(DATA_LOCK, asyncio.Lock()):
        resources = hass.data[LOVELACE_DATA].resources
        # Loads the stored resources if nothing has yet. Adding to a collection
        # that isn't loaded would overwrite the user's other resources.
        await resources.async_get_info()
        items = resources.async_items()

        for item in items:
            path = _path(item["url"])
            if path != CARD_URL and path.endswith(f"/{CARD_FILENAME}"):
                _LOGGER.warning(
                    "The SolarEdge Optimizers card now comes with the integration, "
                    "but a separate copy is also installed (%s). Remove that copy, "
                    "or the older one may be used",
                    item["url"],
                )

        ours = next((item for item in items if _path(item["url"]) == CARD_URL), None)
        if isinstance(resources, ResourceStorageCollection):
            if ours is None:
                await resources.async_create_item({"res_type": "module", "url": url})
            elif ours["url"] != url:
                await resources.async_update_item(ours["id"], {"url": url})
        elif ours is None and DATA_EXTRA_URL not in hass.data:
            # Resources listed in YAML can't be changed from here, so have the
            # frontend load the card itself.
            add_extra_js_url(hass, url)
            hass.data[DATA_EXTRA_URL] = url


async def async_unregister_card(hass: HomeAssistant) -> None:
    """Remove the card from the dashboard resources."""
    async with hass.data.setdefault(DATA_LOCK, asyncio.Lock()):
        if (url := hass.data.pop(DATA_EXTRA_URL, None)) is not None:
            remove_extra_js_url(hass, url)

        if (lovelace := hass.data.get(LOVELACE_DATA)) is None:
            return
        resources = lovelace.resources
        if not isinstance(resources, ResourceStorageCollection):
            return
        await resources.async_get_info()
        for item in list(resources.async_items()):
            if _path(item["url"]) == CARD_URL:
                await resources.async_delete_item(item["id"])


def _path(url: str) -> str:
    """Return a resource URL without its query."""
    return url.partition("?")[0]
