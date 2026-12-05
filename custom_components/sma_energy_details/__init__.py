"""SMA Energy Details: read-only companion to existing energy sensors."""
import json
from pathlib import Path
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers import config_validation as cv
from .const import DOMAIN, PANEL_PATH, ASSET_PATH
from .discovery import settings
from .api import ws_dashboard, ws_calculate, ws_export

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
VERSION = json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]

async def async_setup(hass, config):
    root = Path(__file__).parent / "www"
    await hass.http.async_register_static_paths([
        StaticPathConfig(f"{ASSET_PATH}/{VERSION}/panel.js",str(root/"panel.js"),cache_headers=False)
    ])
    websocket_api.async_register_command(hass,ws_dashboard)
    websocket_api.async_register_command(hass,ws_calculate)
    websocket_api.async_register_command(hass,ws_export)
    return True

async def async_setup_entry(hass, entry):
    hass.data.setdefault(DOMAIN,{})[entry.entry_id] = settings(entry)
    if not frontend.async_panel_exists(hass,PANEL_PATH):
        await panel_custom.async_register_panel(hass,frontend_url_path=PANEL_PATH,
            webcomponent_name="sma-energy-details-v"+VERSION.replace(".","-"),
            sidebar_title="SMA Energy Details",sidebar_icon="mdi:solar-power",
            module_url=f"{ASSET_PATH}/{VERSION}/panel.js",
            config={"integration_version":VERSION},require_admin=True)
    return True

async def async_unload_entry(hass, entry):
    hass.data.get(DOMAIN,{}).pop(entry.entry_id,None)
    if frontend.async_panel_exists(hass,PANEL_PATH):
        frontend.async_remove_panel(hass,PANEL_PATH)
    return True
