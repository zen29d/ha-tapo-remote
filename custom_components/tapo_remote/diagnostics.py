"""Diagnostics download (Settings → Devices & services → Tapo Remote → ⋮ → Download diagnostics)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

REDACT = {CONF_USERNAME, CONF_PASSWORD, "state", "sensors"}
SAFE_REPORTED_FIELDS = {
    "at_low_battery", "current_humidity", "current_temp", "detected",
    "in_alarm", "is_open", "temp_unit", "water_leak_status",
}


def _safe_reported(data: dict[str, Any]) -> dict[str, Any]:
    """Return only state fields consumed by this integration."""
    return {key: data[key] for key in SAFE_REPORTED_FIELDS if key in data}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    devices = [{"name": "<redacted>", "model": d.get("model"), "type": d.get("type"), "fw": d.get("fw"),
                "online": d.get("online"), "reported": _safe_reported(d.get("reported") or {})}
               for d in (coordinator.data or {}).values()]
    return {"entry": async_redact_data(dict(entry.data), REDACT),
            "options": {"scan_minutes": entry.options.get("scan_minutes"), "sensor_count": len(coordinator.selected)},
            "last_update_success": coordinator.last_update_success, "devices": devices}
