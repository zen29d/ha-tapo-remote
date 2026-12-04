"""Online, low battery and motion for Tapo hub sensors."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import TapoRemoteEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    entities = []
    for thing, info in coordinator.data.items():
        entities.append(TapoOnline(coordinator, thing))
        if "at_low_battery" in info["reported"]:
            entities.append(TapoBattery(coordinator, thing))
        if "detected" in info["reported"]:
            entities.append(TapoMotion(coordinator, thing))
        if "is_open" in info["reported"]:
            entities.append(TapoContact(coordinator, thing))
        if "water_leak_status" in info["reported"] or (info.get("model") or "").startswith("T300"):
            entities.append(TapoLeak(coordinator, thing))
    async_add_entities(entities)


class TapoOnline(TapoRemoteEntity, BinarySensorEntity):
    """Cloud connectivity: stays available so it can show 'disconnected'."""
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "online")

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and bool(self.thing)

    @property
    def is_on(self) -> bool:
        return bool(self.thing.get("online"))


class TapoBattery(TapoRemoteEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.BATTERY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "battery_low")

    @property
    def is_on(self):
        return self.thing.get("reported", {}).get("at_low_battery")


class TapoMotion(TapoRemoteEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.MOTION

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "motion")

    @property
    def is_on(self):
        return self.thing.get("reported", {}).get("detected")


class TapoContact(TapoRemoteEntity, BinarySensorEntity):
    """T110 door/window sensor."""
    _attr_device_class = BinarySensorDeviceClass.DOOR

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "contact")

    @property
    def is_on(self):
        return self.thing.get("reported", {}).get("is_open")


class TapoLeak(TapoRemoteEntity, BinarySensorEntity):
    """T300 water leak sensor."""
    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "water_leak")

    @property
    def is_on(self):
        rep = self.thing.get("reported", {})
        if "water_leak_status" in rep:
            return rep["water_leak_status"] not in ("normal", None)
        return rep.get("in_alarm")
