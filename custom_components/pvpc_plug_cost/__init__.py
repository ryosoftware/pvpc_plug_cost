"""The PVPC Plug Cost integration."""

from __future__ import annotations

from datetime import timedelta
from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_extract_config_entry_ids
from homeassistant.helpers.storage import Store

from .cleanup import async_clear_entry_statistics
from .const import (
    CONF_BILLING_DAY,
    CONF_POWER_ENTITY,
    CONF_PRICE_ENTITY,
    CONF_SCAN_INTERVAL,
    DOMAIN,
    PLATFORMS,
    SERVICE_RESET_METRICS,
    STORAGE_VERSION,
)
from .manager import PVPCCostManager


async def async_setup(hass: HomeAssistant, _config: dict[str, Any]) -> bool:
    """Register the integration services."""

    hass.services.async_register(
        DOMAIN,
        SERVICE_RESET_METRICS,
        partial(_async_reset_metrics, hass),
        schema=cv.make_entity_service_schema({}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up PVPC Plug Cost from a config entry."""

    config = {**entry.data, **entry.options}
    manager = PVPCCostManager(
        hass=hass,
        entry=entry,
        power_entity=config[CONF_POWER_ENTITY],
        price_entity=config[CONF_PRICE_ENTITY],
        billing_day=int(config[CONF_BILLING_DAY]),
        scan_interval=timedelta(seconds=int(config[CONF_SCAN_INTERVAL])),
    )

    await manager.async_load()
    await manager.async_start()
    entry.runtime_data = manager

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await manager.async_stop()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_stop()
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove persisted data and statistics when a config entry is deleted."""

    async_clear_entry_statistics(hass, entry.entry_id)
    store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    await store.async_remove()


async def _async_reset_metrics(
    hass: HomeAssistant, call: ServiceCall
) -> dict[str, Any]:
    """Reset every metric of the targeted config entries."""

    entry_ids = await async_extract_config_entry_ids(hass, call)
    entries = [
        entry
        for entry_id in entry_ids
        if (entry := hass.config_entries.async_get_entry(entry_id)) is not None
        and entry.domain == DOMAIN
    ]
    if not entries:
        raise ServiceValidationError(
            "No PVPC Plug Cost entry was found for the targeted entities"
        )

    reset: list[str] = []
    for entry in sorted(entries, key=lambda item: item.title):
        manager = getattr(entry, "runtime_data", None)
        if manager is None:
            raise ServiceValidationError(
                f"The PVPC Plug Cost entry {entry.title} is not loaded"
            )
        await manager.async_reset()
        async_clear_entry_statistics(hass, entry.entry_id)
        reset.append(entry.entry_id)
    return {"reset": reset}
