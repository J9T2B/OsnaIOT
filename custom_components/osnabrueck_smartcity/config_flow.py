"""Config flow for the Osnabrück Smart City integration."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import OsnabrueckApi, OsnabrueckApiError
from .const import (
    CATEGORY_FILTERS,
    CATEGORY_SEARCH,
    CONF_CATEGORY,
    CONF_SCAN_INTERVAL,
    CONF_SEARCH,
    CONF_THING_IDS,
    CONF_THING_NAMES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)


class OsnabrueckConfigFlow(ConfigFlow, domain=DOMAIN):
    """Category -> Thing selection -> done."""

    VERSION = 1

    def __init__(self) -> None:
        self._category: str | None = None
        self._search: str | None = None
        self._things: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a data category."""
        if user_input is not None:
            self._category = user_input[CONF_CATEGORY]
            if self._category == CATEGORY_SEARCH:
                return await self.async_step_search()
            return await self.async_step_things()

        schema = vol.Schema(
            {
                vol.Required(CONF_CATEGORY): SelectSelector(
                    SelectSelectorConfig(
                        options=list(CATEGORY_FILTERS),
                        mode=SelectSelectorMode.LIST,
                        translation_key="category",
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_search(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Free-text search over Thing names."""
        if user_input is not None:
            self._search = user_input[CONF_SEARCH].replace("'", "''").strip()
            return await self.async_step_things()

        schema = vol.Schema({vol.Required(CONF_SEARCH): str})
        return self.async_show_form(step_id="search", data_schema=schema)

    async def async_step_things(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the Things (stations/sensors) to add."""
        errors: dict[str, str] = {}

        if user_input is not None:
            thing_ids = user_input[CONF_THING_IDS]
            names = {t["id"]: t["name"] for t in self._things}
            thing_names = {tid: names.get(int(tid), tid) for tid in thing_ids}
            title = ", ".join(list(thing_names.values())[:3])
            if len(thing_names) > 3:
                title += f" +{len(thing_names) - 3}"
            return self.async_create_entry(
                title=title or "Osnabrück Smart City",
                data={
                    CONF_CATEGORY: self._category,
                    CONF_SEARCH: self._search,
                    CONF_THING_IDS: thing_ids,
                    CONF_THING_NAMES: thing_names,
                },
            )

        if self._category == CATEGORY_SEARCH:
            # tolower(): the FROST server matches case-sensitively otherwise
            filter_expr = f"substringof('{self._search.lower()}',tolower(name))"
        else:
            filter_expr = CATEGORY_FILTERS[self._category]

        api = OsnabrueckApi(async_get_clientsession(self.hass))
        try:
            self._things = await api.async_get_things(filter_expr)
        except OsnabrueckApiError:
            return self.async_abort(reason="cannot_connect")

        if not self._things:
            if self._category == CATEGORY_SEARCH:
                return await self.async_step_search()
            return self.async_abort(reason="no_things_found")

        options = [
            SelectOptionDict(
                value=str(t["id"]), label=f"{t['name']} (#{t['id']})"
            )
            for t in self._things
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_THING_IDS): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="things", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OsnabrueckOptionsFlow:
        return OsnabrueckOptionsFlow()


class OsnabrueckOptionsFlow(OptionsFlow):
    """Adjust the station selection and the polling interval at any time."""

    def __init__(self) -> None:
        self._things: list[dict[str, Any]] = []

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.config_entry

        if user_input is not None:
            thing_ids = user_input[CONF_THING_IDS]
            old_names: dict[str, str] = entry.data.get(CONF_THING_NAMES, {})
            names = {t["id"]: t["name"] for t in self._things}
            thing_names = {
                tid: names.get(int(tid), old_names.get(tid, tid))
                for tid in thing_ids
            }
            title = ", ".join(list(thing_names.values())[:3])
            if len(thing_names) > 3:
                title += f" +{len(thing_names) - 3}"
            self.hass.config_entries.async_update_entry(
                entry,
                title=title or entry.title,
                data={
                    **entry.data,
                    CONF_THING_IDS: thing_ids,
                    CONF_THING_NAMES: thing_names,
                },
            )
            return self.async_create_entry(
                title="",
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])},
            )

        category = entry.data.get(CONF_CATEGORY)
        if category == CATEGORY_SEARCH:
            search = (entry.data.get(CONF_SEARCH) or "").replace("'", "''")
            filter_expr = f"substringof('{search.lower()}',tolower(name))"
        else:
            filter_expr = CATEGORY_FILTERS.get(category) or "id gt 0"

        api = OsnabrueckApi(async_get_clientsession(self.hass))
        try:
            self._things = await api.async_get_things(filter_expr)
        except OsnabrueckApiError:
            return self.async_abort(reason="cannot_connect")

        known = {str(t["id"]) for t in self._things}
        current_ids = [str(t) for t in entry.data.get(CONF_THING_IDS, [])]
        current_names: dict[str, str] = entry.data.get(CONF_THING_NAMES, {})
        options = [
            SelectOptionDict(value=str(t["id"]), label=f"{t['name']} (#{t['id']})")
            for t in self._things
        ]
        # Keep already selected Things even if the filter no longer matches them.
        options += [
            SelectOptionDict(value=tid, label=f"{current_names.get(tid, tid)} (#{tid})")
            for tid in current_ids
            if tid not in known
        ]

        current_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        schema = vol.Schema(
            {
                vol.Required(CONF_THING_IDS, default=current_ids): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_SCAN_INTERVAL, default=current_interval
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=60,
                        max=3600,
                        step=30,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
