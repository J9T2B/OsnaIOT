"""Sensor platform for the Osnabrück Smart City integration."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_THING_NAMES, DOMAIN
from .coordinator import OsnabrueckCoordinator

UNIT_DEVICE_CLASSES = {
    "°C": SensorDeviceClass.TEMPERATURE,
    "%": SensorDeviceClass.HUMIDITY,
    "hPa": SensorDeviceClass.PRESSURE,
    "mbar": SensorDeviceClass.PRESSURE,
}

# Icon by keyword in the datastream name (first match wins).
ICON_KEYWORDS: list[tuple[str, str]] = [
    ("ladepunkt", "mdi:ev-station"),
    ("belegtstatus", "mdi:parking"),
    ("parkpl", "mdi:parking"),
    ("parpkl", "mdi:parking"),  # typo in the city's own data
    ("bodenfeuchte", "mdi:water-percent"),
    ("wasser", "mdi:waves"),
    ("pegel", "mdi:waves"),
    ("blitz", "mdi:flash"),
    ("pkw", "mdi:car"),
    ("lkw", "mdi:truck"),
    ("busse", "mdi:bus"),
    ("personen", "mdi:walk"),
    ("fahrrad", "mdi:bike"),
    ("verkehr", "mdi:counter"),
    ("druck", "mdi:gauge"),
]


# The city's datastream names repeat the station name ("Temperatur an dem
# Parkplatz Kamp 01"). The station is already the device name, so we cut the
# redundant location part to keep entity names short and readable in the UI.
_NAME_SEPARATORS = (
    " an Sonde der ",
    " an dem ",
    " an der ",
    " an den ",
    " im ",
    " in der ",
)
_DEPTH_RE = re.compile(r"Tiefe:\s*(\d+)\s*cm", re.IGNORECASE)


def _short_name(name: str) -> str:
    depth = _DEPTH_RE.search(name)
    base = name.split(";")[0].strip()
    for sep in _NAME_SEPARATORS:
        if (idx := base.find(sep)) > 0:
            base = base[:idx]
            break
    base = base.replace("Parpklätze", "Parkplätze").strip()
    if depth:
        base += f" {depth.group(1)} cm"
    return base if len(base) >= 3 else name


def _icon_for(name: str) -> str | None:
    lowered = name.lower()
    for keyword, icon in ICON_KEYWORDS:
        if keyword in lowered:
            return icon
    return None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create one sensor per datastream of every selected Thing."""
    coordinator: OsnabrueckCoordinator = hass.data[DOMAIN][entry.entry_id]
    thing_names: dict[str, str] = entry.data.get(CONF_THING_NAMES, {})

    entities: list[SensorEntity] = []
    for thing_id, datastreams in (coordinator.data or {}).items():
        thing_name = thing_names.get(str(thing_id), f"Thing {thing_id}")
        for ds in datastreams:
            entities.append(
                OsnabrueckSensor(coordinator, entry, thing_id, thing_name, ds)
            )

        # Extra metadata from the Thing itself (capacity, prices, opening
        # hours, ...). Disabled by default — enable per station as needed.
        details = coordinator.details.get(thing_id) or {}
        properties = details.get("properties") or {}
        if properties or details.get("description"):
            entities.append(
                OsnabrueckInfoSensor(coordinator, thing_id, thing_name, details)
            )
        capacity = properties.get("capacity")
        if isinstance(capacity, (int, float)) and not isinstance(capacity, bool):
            entities.append(
                OsnabrueckCapacitySensor(coordinator, thing_id, thing_name, capacity)
            )
    async_add_entities(entities)


def _station_device(thing_id: int, thing_name: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, str(thing_id))},
        name=thing_name,
        manufacturer="Stadt Osnabrück",
        model="SensorThings Thing",
        configuration_url=f"https://daten-api.osnabrueck.de/v1.1/Things({thing_id})",
    )


class OsnabrueckInfoSensor(CoordinatorEntity[OsnabrueckCoordinator], SensorEntity):
    """Static metadata of a station (opening hours, prices, services, ...).

    Disabled by default; enable it on the device page if needed.
    """

    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:information-outline"
    _attr_translation_key = "station_info"

    def __init__(
        self,
        coordinator: OsnabrueckCoordinator,
        thing_id: int,
        thing_name: str,
        details: dict[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{thing_id}_info"
        self._attr_device_info = _station_device(thing_id, thing_name)
        description = details.get("description") or ""
        self._attr_native_value = description[:255] or "Info"
        self._attr_extra_state_attributes = {
            key: value
            for key, value in (details.get("properties") or {}).items()
        }


class OsnabrueckCapacitySensor(
    CoordinatorEntity[OsnabrueckCoordinator], SensorEntity
):
    """Total capacity of a car park (static). Disabled by default."""

    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:car-multiple"
    _attr_translation_key = "capacity"

    def __init__(
        self,
        coordinator: OsnabrueckCoordinator,
        thing_id: int,
        thing_name: str,
        capacity: int | float,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{thing_id}_capacity"
        self._attr_device_info = _station_device(thing_id, thing_name)
        self._attr_native_value = capacity


class OsnabrueckSensor(CoordinatorEntity[OsnabrueckCoordinator], SensorEntity):
    """A single datastream of a Smart City Thing."""

    _attr_has_entity_name = True
    _attr_attribution = "Datenplattform Osnabrück (Smart City Osnabrück)"

    def __init__(
        self,
        coordinator: OsnabrueckCoordinator,
        entry: ConfigEntry,
        thing_id: int,
        thing_name: str,
        datastream: dict[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._thing_id = thing_id
        self._datastream_id = datastream["id"]
        self._attr_unique_id = f"{DOMAIN}_{self._datastream_id}"
        self._attr_name = _short_name(datastream["name"])
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(thing_id))},
            name=thing_name,
            manufacturer="Stadt Osnabrück",
            model="SensorThings Thing",
            configuration_url=(
                f"https://daten-api.osnabrueck.de/v1.1/Things({thing_id})"
            ),
        )
        self._apply(datastream)

    def _current(self) -> dict[str, Any] | None:
        for ds in (self.coordinator.data or {}).get(self._thing_id, []):
            if ds["id"] == self._datastream_id:
                return ds
        return None

    def _apply(self, ds: dict[str, Any]) -> None:
        value = ds.get("value")
        if isinstance(value, float):
            value = round(value, 2)
        self._attr_native_value = value
        self._attr_native_unit_of_measurement = ds.get("unit")
        self._attr_extra_state_attributes = {
            "measured_at": ds.get("time"),
            "datastream_id": self._datastream_id,
            "datastream_name": ds["name"],
        }
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_device_class = UNIT_DEVICE_CLASSES.get(ds.get("unit"))
        else:
            self._attr_state_class = None
            self._attr_device_class = None
            self._attr_native_unit_of_measurement = None
        if self._attr_device_class is None:
            self._attr_icon = _icon_for(ds["name"])

    @property
    def available(self) -> bool:
        return super().available and self._current() is not None

    def _handle_coordinator_update(self) -> None:
        if (ds := self._current()) is not None:
            self._apply(ds)
        super()._handle_coordinator_update()
