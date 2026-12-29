"""Tests for the diagnostics disclosure boundary without requiring Home Assistant."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types
import unittest


def _load_diagnostics_module():
    homeassistant = types.ModuleType("homeassistant")
    components = types.ModuleType("homeassistant.components")
    diagnostics = types.ModuleType("homeassistant.components.diagnostics")
    config_entries = types.ModuleType("homeassistant.config_entries")
    constants = types.ModuleType("homeassistant.const")
    core = types.ModuleType("homeassistant.core")

    diagnostics.async_redact_data = lambda data, _redact: data
    config_entries.ConfigEntry = object
    constants.CONF_PASSWORD = "password"
    constants.CONF_USERNAME = "username"
    core.HomeAssistant = object
    modules = {
        "homeassistant": homeassistant,
        "homeassistant.components": components,
        "homeassistant.components.diagnostics": diagnostics,
        "homeassistant.config_entries": config_entries,
        "homeassistant.const": constants,
        "homeassistant.core": core,
    }
    previous = {name: sys.modules.get(name) for name in modules}
    sys.modules.update(modules)
    try:
        path = Path(__file__).parents[1] / "custom_components" / "tapo_remote" / "diagnostics.py"
        spec = importlib.util.spec_from_file_location("tapo_remote_diagnostics_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, old_module in previous.items():
            if old_module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old_module


class DiagnosticsTests(unittest.TestCase):
    def test_only_consumed_state_fields_are_shared(self):
        module = _load_diagnostics_module()
        reported = {
            "current_temp": 21.5,
            "current_humidity": 48,
            "at_low_battery": False,
            "device_id": "must-not-leak",
            "nickname": "must-not-leak",
            "future_cloud_field": {"unknown": "must-not-leak"},
        }
        self.assertEqual(module._safe_reported(reported), {
            "at_low_battery": False,
            "current_humidity": 48,
            "current_temp": 21.5,
        })


if __name__ == "__main__":
    unittest.main()
