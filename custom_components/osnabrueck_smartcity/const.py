"""Constants for the Osnabrück Smart City integration."""

DOMAIN = "osnabrueck_smartcity"

BASE_URL = "https://daten-api.osnabrueck.de/v1.1"

CONF_CATEGORY = "category"
CONF_SEARCH = "search"
CONF_THING_IDS = "thing_ids"
CONF_THING_NAMES = "thing_names"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_SCAN_INTERVAL = 300  # seconds

CATEGORY_SEARCH = "search"

# Thing name filters per category (OGC SensorThings / FROST $filter expressions)
CATEGORY_FILTERS: dict[str, str | None] = {
    "parking": (
        "(startswith(name,'Parkplatz') or startswith(name,'Parkhaus')) "
        "and not substringof('Menschen',name)"
    ),
    "disabled_parking": "startswith(name,'Parkplatz für Menschen')",
    "ev_charging": "startswith(name,'E-Ladestation')",
    "traffic": "startswith(name,'Verkehrsz')",
    "groundwater": "startswith(name,'GWM')",
    "weather": "substringof('Wetterstation',name)",
    "soil": "startswith(name,'Bodensensor')",
    "water_level": "startswith(name,'Pegelmessung')",
    CATEGORY_SEARCH: None,
}
