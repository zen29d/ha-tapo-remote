"""Temperature and humidity of Tapo T310/T315 sensors."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfTemperature

from .entity import TapoRemoteEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    entities = []
    for thing, info in coordinator.data.items():
        if "current_temp" in info["reported"]:
            entities.append(TapoTemperature(coordinator, thing))
        if "current_humidity" in info["reported"]:
            entities.append(TapoHumidity(coordinator, thing))
    async_add_entities(entities)


class TapoTemperature(TapoRemoteEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "temperature")

    @property
    def native_unit_of_measurement(self) -> str:
        unit = self.thing.get("reported", {}).get("temp_unit")
        return UnitOfTemperature.FAHRENHEIT if unit == "fahrenheit" else UnitOfTemperature.CELSIUS

    @property
    def native_value(self):
        return self.thing.get("reported", {}).get("current_temp")


class TapoHumidity(TapoRemoteEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator, thing) -> None:
        super().__init__(coordinator, thing, "humidity")

    @property
    def native_value(self):
        return self.thing.get("reported", {}).get("current_humidity")
