"""UI setup and options; no manually created helpers or YAML."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector, entity_registry as er
from .const import DOMAIN
from .discovery import ENERGY_FIELDS, discover, settings

FIELDS = ("inverter_anchor", "plant_anchor", "grid_anchor", "house_power", "house_energy", *ENERGY_FIELDS)
ENERGY = {"house_energy", *ENERGY_FIELDS}

def defaults(hass):
    ids = {s.entity_id for s in hass.states.async_all("sensor")}
    ids.update(e.entity_id for e in er.async_get(hass).entities.values() if e.domain == "sensor" and not e.disabled_by)
    return discover(ids)

def schema(current):
    fields = {vol.Required("enable_greenmeter", default=current.get("enable_greenmeter", True)):selector.BooleanSelector()}
    for key in FIELDS:
        marker = vol.Optional(key, default=current[key]) if current.get(key) else vol.Optional(key)
        fields[marker] = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
    return vol.Schema(fields)

def errors(hass, values):
    result = {}
    for key, suffix in (("inverter_anchor","_pv_power"), ("plant_anchor","_pv_power"), ("grid_anchor","_metering_voltage_l1")):
        if values.get(key) and not values[key].endswith(suffix):
            result[key] = "invalid_anchor"
    if values.get("enable_greenmeter", True):
        for key in ENERGY_FIELDS:
            if not values.get(key):
                result[key] = "required_energy"
        if all(values.get(k) for k in ENERGY_FIELDS) and len({values[k] for k in ENERGY_FIELDS}) != 3:
            result["base"] = "distinct_sources"
    for key in ENERGY:
        state = hass.states.get(values.get(key, ""))
        if state and state.attributes.get("unit_of_measurement") not in ("Wh","kWh","MWh"):
            result[key] = "invalid_energy"
        elif state and state.attributes.get("state_class") not in ("total","total_increasing"):
            result[key] = "invalid_energy"
    return result

class SMAEnergyConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            err = errors(self.hass, user_input)
            if not err:
                return self.async_create_entry(title="SMA Energy Details", data=user_input)
            return self.async_show_form(step_id="user", data_schema=schema(user_input), errors=err)
        return self.async_show_form(step_id="user", data_schema=schema(defaults(self.hass)))

    @staticmethod
    def async_get_options_flow(config_entry):
        return SMAEnergyOptionsFlow()

class SMAEnergyOptionsFlow(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            err = errors(self.hass, user_input)
            if not err:
                return self.async_create_entry(title="", data=user_input)
            return self.async_show_form(step_id="init", data_schema=schema(user_input), errors=err)
        return self.async_show_form(step_id="init", data_schema=schema(settings(self.config_entry)))
