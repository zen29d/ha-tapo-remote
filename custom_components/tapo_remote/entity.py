"""Base entity: one HA device per Tapo sensor."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TapoRemoteCoordinator


class TapoRemoteEntity(CoordinatorEntity[TapoRemoteCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TapoRemoteCoordinator, thing: str, key: str) -> None:
        super().__init__(coordinator)
        self._thing = thing
        info = coordinator.data[thing]
        self._attr_unique_id = f"{thing}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, thing)}, name=info["name"], manufacturer="TP-Link",
                                            model=info["model"], sw_version=info.get("fw"))

    @property
    def thing(self) -> dict:
        return (self.coordinator.data or {}).get(self._thing, {})

    @property
    def available(self) -> bool:
        return super().available and bool(self.thing.get("online"))
