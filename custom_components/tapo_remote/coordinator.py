"""Polls the Tapo cloud every few minutes."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthError, CloudError, MfaRequired, TapoCloud, b64
from .const import CONF_SCAN_MINUTES, CONF_SENSORS, DEFAULT_SCAN_MINUTES, DOMAIN

_LOGGER = logging.getLogger(__name__)


class TapoRemoteCoordinator(DataUpdateCoordinator[dict[str, dict]]):
    """data: {thingName: {name, model, type, online, reported}} for the chosen sensors."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(minutes=entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)))
        self.client = TapoCloud(entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD], entry.data.get("state"))
        self.selected = set(entry.options.get(CONF_SENSORS, entry.data.get(CONF_SENSORS, [])))
        self.scan_minutes = entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)

    def _fetch(self) -> dict[str, dict]:
        picked = [t for t in self.client.things() if t["thingName"] in self.selected]
        reported = self.client.shadows([t["thingName"] for t in picked])
        return {t["thingName"]: {"name": b64(t.get("nickname")), "model": t.get("model"), "type": t.get("category"),
                                 "fw": t.get("fwVer"), "online": t.get("status") == 1,
                                 "reported": reported.get(t["thingName"], {})} for t in picked}

    async def _async_update_data(self) -> dict[str, dict]:
        before = dict(self.client.state)
        try:
            data = await self.hass.async_add_executor_job(self._fetch)
        except (AuthError, MfaRequired) as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CloudError as err:
            raise UpdateFailed(f"Tapo cloud: {err}") from err
        if self.client.state != before:  # keep the session across restarts (no new login each time)
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, "state": dict(self.client.state)})
        return data
