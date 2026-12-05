"""Read-only, admin-only dashboard and GreenMeter WebSocket commands."""
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import Context
from homeassistant.helpers import entity_registry as er
from .const import DOMAIN
from .discovery import mapped, ENERGY_FIELDS
from .calculation import date_range, daily_total, net_energy, household_balance, export_date_range

TABS = json.loads((Path(__file__).parent / "dashboard.json").read_text())
VERSION = json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]

def _settings(hass):
    return next(iter(hass.data.get(DOMAIN, {}).values()), None)

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/dashboard"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_dashboard(hass, connection, msg):
    config = _settings(hass)
    if config is None:
        connection.send_error(msg["id"], "not_ready", "Integration is not loaded")
        return
    ids = {s.entity_id for s in hass.states.async_all("sensor")}
    ids.update(e.entity_id for e in er.async_get(hass).entities.values() if e.domain == "sensor" and not e.disabled_by)
    tabs = []
    for tab in TABS:
        cards = []
        for card in tab["cards"]:
            entities, missing = [], []
            for item in card["entities"]:
                entity = mapped(config, item["entity"])
                if entity in ids:
                    entities.append({"entity":entity,"name":item["name"]})
                else:
                    missing.append(item["name"])
            cards.append({"config":{**card,"entities":entities}, "missing":missing})
        tabs.append({**tab,"cards":cards})
    connection.send_result(msg["id"], {"tabs":tabs, "greenmeter":config.get("enable_greenmeter",True),
                                       "timezone":hass.config.time_zone, "sources":{k:config.get(k) for k in ENERGY_FIELDS}})

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/calculate",
                                 vol.Required("start_date"):str,vol.Required("end_date"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_calculate(hass, connection, msg):
    config = _settings(hass)
    if not config or not config.get("enable_greenmeter", True):
        connection.send_error(msg["id"],"not_ready","GreenMeter is disabled or not configured.")
        return
    try:
        zone = ZoneInfo(hass.config.time_zone)
        first,last = date_range(msg["start_date"],msg["end_date"],zone,datetime.now(zone).date())
        sources = {k:config.get(k) for k in ENERGY_FIELDS}
        if not all(sources.values()) or len(set(sources.values())) != 3:
            raise ValueError("Configure three distinct PV and battery cumulative energy sensors.")
        cross = {"household":config.get("house_energy"),
                 "grid_import":mapped(config,"grid:metering_total_absorbed"),
                 "grid_export":mapped(config,"grid:metering_total_yield")}
        extra = all(cross.values()) and len(set(cross.values())) == 3
        ids = list(dict.fromkeys([*sources.values(), *(cross.values() if extra else [])]))
        result = await hass.services.async_call("recorder","get_statistics",{
            "statistic_ids":ids, "start_time":first.isoformat(), "end_time":last.isoformat(),
            "period":"day", "types":["change"], "units":{"energy":"kWh"},
        }, blocking=True, return_response=True, context=Context(user_id=connection.user.id))
        data = result["statistics"]
        v = {k:daily_total(data.get(e),first,last,e) for k,e in sources.items()}
        net = net_energy(v["energy_pv"],v["energy_charge"],v["energy_discharge"])
        output = {"net":net,"pv":v["energy_pv"],"charge":v["energy_charge"],"discharge":v["energy_discharge"],
                  "days":(last.date()-first.date()).days,"start":first.isoformat(),"end":last.isoformat(),
                  "start_date":msg["start_date"],"end_date_inclusive":msg["end_date"],"end_exclusive":last.isoformat(),
                  "sources":sources,"cross":None,"cross_warning":None}
        if extra:
            try:
                c = {k:daily_total(data.get(e),first,last,e) for k,e in cross.items()}
                output["cross"] = household_balance(c["household"],c["grid_import"],c["grid_export"])
                output["cross_sources"] = cross
            except ValueError as exc:
                output["cross_warning"] = str(exc)
        connection.send_result(msg["id"],output)
    except ValueError as exc:
        connection.send_error(msg["id"],"invalid_data",str(exc))
    except Exception as exc:
        connection.send_error(msg["id"],"recorder_error",f"Recorder statistics request failed: {str(exc)[:250]}")

@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/export",
    vol.Required("start_date"): str,
    vol.Required("end_date"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_export(hass, connection, msg):
    """Export mapped diagnostics only; never poll or control the SMA device."""
    config = _settings(hass)
    if config is None:
        connection.send_error(msg["id"], "not_ready", "Integration is not loaded")
        return
    try:
        zone = ZoneInfo(hass.config.time_zone)
        now = datetime.now(zone)
        start, end, observed = export_date_range(msg["start_date"], msg["end_date"], zone, now)
        days = (end.date()-start.date()).days
        period = "hour" if days <= 31 else "day" if days <= 180 else "week" if days <= 550 else "month"
        names = {}
        for tab in TABS:
            for card in tab["cards"]:
                for item in card["entities"]:
                    entity = mapped(config, item["entity"])
                    if entity:
                        names[entity] = item["name"]
        if config.get("enable_greenmeter", True):
            for key in ENERGY_FIELDS:
                if entity := config.get(key):
                    names.setdefault(entity, key)
        entities, current, measurements, totals, categorical = [], {}, [], [], []
        for entity, name in sorted(names.items()):
            state = hass.states.get(entity)
            if state is None:
                continue
            attrs = state.attributes
            state_class = attrs.get("state_class")
            entities.append({"entity_id": entity, "name": name, "unit": attrs.get("unit_of_measurement"), "state_class": state_class})
            current[entity] = {"state": state.state, "last_updated": state.last_updated.isoformat()}
            if state_class == "measurement":
                measurements.append(entity)
            elif state_class in ("total", "total_increasing"):
                totals.append(entity)
            else:
                categorical.append(entity)
        statistics, errors = {}, []
        for ids, types in ((measurements, ["mean", "min", "max"]), (totals, ["change"])):
            if not ids:
                continue
            try:
                result = await hass.services.async_call("recorder", "get_statistics", {
                    "statistic_ids": ids, "start_time": start.isoformat(),
                    "end_time": observed.isoformat(), "period": period, "types": types,
                }, blocking=True, return_response=True, context=Context(user_id=connection.user.id))
                statistics.update(result["statistics"])
            except Exception:
                errors.append("Recorder statistics unavailable for " + ", ".join(ids))
        connection.send_result(msg["id"], {
            "schema_version": 1, "integration": DOMAIN,
            "integration_version": VERSION,
            "exported_at": now.isoformat(), "timezone": hass.config.time_zone,
            "period": {"start": start.isoformat(), "end_exclusive": end.isoformat(), "observed_end_exclusive": observed.isoformat(), "resolution": period},
            "entities": entities, "statistics": statistics, "current_state": current,
            "categorical_ids": categorical if days <= 31 else [],
            "coverage": {"statistic_rows": {entity: len(statistics.get(entity) or []) for entity in measurements + totals}, "errors": errors},
            "limitations": ["Only mapped diagnostics and optional GreenMeter sources are included; not a native Energy dashboard export.",
                            "Categorical raw history is subject to Recorder retention and restricted to 31-day selections.",
                            "Current state is separate from historical statistics. Missing data is not filled."],
        })
    except ValueError as exc:
        connection.send_error(msg["id"], "invalid_dates", str(exc))
