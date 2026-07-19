"""Minimal async client for the FROST server (OGC SensorThings API) of the
Datenplattform Osnabrück."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import BASE_URL

MAX_PAGES = 10
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


class OsnabrueckApiError(Exception):
    """Raised on API communication problems."""


class OsnabrueckApi:
    """Thin wrapper around the SensorThings REST API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get(self, url: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        try:
            async with self._session.get(
                url, params=params, timeout=REQUEST_TIMEOUT
            ) as resp:
                resp.raise_for_status()
                return await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise OsnabrueckApiError(f"Error fetching {url}: {err}") from err

    async def async_get_things(self, filter_expr: str) -> list[dict[str, Any]]:
        """Return [{'id': .., 'name': ..}, ...] for Things matching the filter."""
        things: list[dict[str, Any]] = []
        url: str | None = f"{BASE_URL}/Things"
        params: dict[str, str] | None = {
            "$filter": filter_expr,
            "$select": "name,@iot.id",
            "$orderby": "name asc",
            "$top": "200",
        }
        for _ in range(MAX_PAGES):
            if url is None:
                break
            data = await self._get(url, params)
            params = None  # nextLink already contains the query
            for thing in data.get("value", []):
                things.append({"id": thing["@iot.id"], "name": thing["name"].strip()})
            url = data.get("@iot.nextLink")
        return things

    async def async_get_thing_details(self, thing_id: int) -> dict[str, Any]:
        """Return description and properties (metadata) of a Thing."""
        url = f"{BASE_URL}/Things({thing_id})"
        params = {"$select": "description,properties"}
        data = await self._get(url, params)
        description = " ".join((data.get("description") or "").split())
        return {
            "description": description,
            "properties": data.get("properties") or {},
        }

    async def async_get_thing_location(
        self, thing_id: int
    ) -> tuple[float, float] | None:
        """Return (latitude, longitude) of a Thing, if it has a location."""
        url = f"{BASE_URL}/Things({thing_id})/Locations"
        params = {"$select": "location", "$top": "1"}
        data = await self._get(url, params)
        for loc in data.get("value", []):
            geo = loc.get("location") or {}
            if geo.get("type") == "Feature":
                geo = geo.get("geometry") or {}
            if geo.get("type") == "Point":
                coords = geo.get("coordinates") or []
                if len(coords) >= 2:
                    # GeoJSON is [longitude, latitude]
                    return (coords[1], coords[0])
        return None

    async def async_get_thing_datastreams(self, thing_id: int) -> list[dict[str, Any]]:
        """Return the datastreams of a Thing incl. their latest observation."""
        url = f"{BASE_URL}/Things({thing_id})/Datastreams"
        params = {
            "$select": "name,@iot.id,unitOfMeasurement",
            "$expand": "Observations($top=1;$orderby=phenomenonTime desc;"
            "$select=phenomenonTime,result)",
            "$top": "100",
        }
        data = await self._get(url, params)
        result = []
        for ds in data.get("value", []):
            observations = ds.get("Observations") or []
            latest = observations[0] if observations else None
            unit = (ds.get("unitOfMeasurement") or {}).get("symbol")
            if unit in (None, "", "null"):
                unit = None
            result.append(
                {
                    "id": ds["@iot.id"],
                    "name": ds["name"].strip(),
                    "unit": unit,
                    "value": latest.get("result") if latest else None,
                    "time": latest.get("phenomenonTime") if latest else None,
                }
            )
        return result
