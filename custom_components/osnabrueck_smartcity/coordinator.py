"""Data update coordinator for the Osnabrück Smart City integration."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import OsnabrueckApi, OsnabrueckApiError
from .const import CONF_SCAN_INTERVAL, CONF_THING_IDS, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class OsnabrueckCoordinator(DataUpdateCoordinator[dict[int, list[dict[str, Any]]]]):
    """Polls the latest observations for all selected Things.

    ``data`` maps thing_id -> list of datastream dicts
    (id, name, unit, value, time).
    """

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, api: OsnabrueckApi
    ) -> None:
        self.api = api
        self.thing_ids: list[int] = [int(t) for t in entry.data[CONF_THING_IDS]]
        self.locations: dict[int, tuple[float, float] | None] = {}
        self.details: dict[int, dict[str, Any]] = {}
        self._metadata_loaded = False
        interval = entry.options.get(
            CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=interval),
        )

    async def _async_update_data(self) -> dict[int, list[dict[str, Any]]]:
        try:
            if not self._metadata_loaded:
                locations = await asyncio.gather(
                    *(
                        self.api.async_get_thing_location(thing_id)
                        for thing_id in self.thing_ids
                    ),
                    return_exceptions=True,
                )
                self.locations = {
                    thing_id: (loc if not isinstance(loc, BaseException) else None)
                    for thing_id, loc in zip(self.thing_ids, locations)
                }
                details = await asyncio.gather(
                    *(
                        self.api.async_get_thing_details(thing_id)
                        for thing_id in self.thing_ids
                    ),
                    return_exceptions=True,
                )
                self.details = {
                    thing_id: (
                        det
                        if not isinstance(det, BaseException)
                        else {"description": "", "properties": {}}
                    )
                    for thing_id, det in zip(self.thing_ids, details)
                }
                self._metadata_loaded = True

            results = await asyncio.gather(
                *(
                    self.api.async_get_thing_datastreams(thing_id)
                    for thing_id in self.thing_ids
                )
            )
        except OsnabrueckApiError as err:
            raise UpdateFailed(str(err)) from err
        return dict(zip(self.thing_ids, results))
