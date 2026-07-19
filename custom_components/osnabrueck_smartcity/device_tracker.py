"""Device tracker platform: puts every station on the Home Assistant map."""
from __future__ import annotations

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_THING_NAMES, DOMAIN
from .coordinator import OsnabrueckCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create a map pin for every selected Thing that has coordinates."""
    coordinator: OsnabrueckCoordinator = hass.data[DOMAIN][entry.entry_id]
    thing_names: dict[str, str] = entry.data.get(CONF_THING_NAMES, {})

    entities = [
        OsnabrueckLocationTracker(
            coordinator, thing_id, thing_names.get(str(thing_id), f"Thing {thing_id}")
        )
        for thing_id, location in coordinator.locations.items()
        if location is not None
    ]
    async_add_entities(entities)


class OsnabrueckLocationTracker(
    CoordinatorEntity[OsnabrueckCoordinator], TrackerEntity
):
    """Static GPS position of a Smart City station."""

    _attr_has_entity_name = True
    _attr_translation_key = "station_location"
    _attr_icon = "mdi:map-marker-radius"

    def __init__(
        self, coordinator: OsnabrueckCoordinator, thing_id: int, thing_name: str
    ) -> None:
        super().__init__(coordinator)
        self._thing_id = thing_id
        self._attr_unique_id = f"{DOMAIN}_{thing_id}_location"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(thing_id))},
            name=thing_name,
            manufacturer="Stadt Osnabrück",
            model="SensorThings Thing",
        )

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        loc = self.coordinator.locations.get(self._thing_id)
        return loc[0] if loc else None

    @property
    def longitude(self) -> float | None:
        loc = self.coordinator.locations.get(self._thing_id)
        return loc[1] if loc else None
