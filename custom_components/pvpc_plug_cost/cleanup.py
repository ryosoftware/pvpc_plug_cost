"""Cleanup helpers for PVPC Plug Cost."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.recorder import get_instance

_LOGGER = logging.getLogger(__name__)


@callback
def async_entry_entity_ids(hass: HomeAssistant, entry_id: str) -> list[str]:
    """Return the entity IDs registered for a config entry."""

    registry = er.async_get(hass)
    return [
        entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry_id)
    ]


@callback
def async_clear_entry_statistics(hass: HomeAssistant, entry_id: str) -> None:
    """Clear the long-term statistics of every entity in a config entry."""

    entity_ids = async_entry_entity_ids(hass, entry_id)
    if not entity_ids:
        return

    if "recorder" not in hass.config.components:
        return

    try:
        recorder = get_instance(hass)
    except KeyError:
        _LOGGER.debug("Recorder is not ready; skipping statistics cleanup")
        return

    recorder.async_clear_statistics(entity_ids)
