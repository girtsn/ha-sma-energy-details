"""Discover SMA-style sensor suffixes conservatively, with UI overrides."""
ENERGY_FIELDS = ("energy_pv", "energy_charge", "energy_discharge")
SUFFIXES = {"energy_pv": "_pv_gen_meter", "energy_charge": "_battery_charge_total",
            "energy_discharge": "_battery_discharge_total"}

def prefix(entity, suffix):
    return entity[:-len(suffix)] if entity and entity.endswith(suffix) else None

def unique(items):
    values = sorted(set(items))
    return values[0] if len(values) == 1 else None

def discover(ids):
    ids = set(ids)
    pv_power = [e for e in ids if e.endswith("_pv_power")]
    inv = [e for e in pv_power if prefix(e, "_pv_power") + "_battery_soc_total" in ids
           or prefix(e, "_pv_power") + "_grid_relay_status" in ids]
    plant = [e for e in pv_power if "plant" in e and e not in inv]
    inv = unique(inv)
    plant = unique(plant)
    grid = unique(e for e in ids if e.endswith("_metering_voltage_l1"))
    result = {"inverter_anchor": inv, "plant_anchor": plant, "grid_anchor": grid,
              "house_power": unique(e for e in ids if e.endswith("_household_power")),
              "house_energy": unique(e for e in ids if e.endswith("_household_energy_total")),
              "enable_greenmeter": True}
    # Prefer the plant aggregate when unambiguous: it often predates detailed
    # inverter-specific statistics. Do not mix automatically across devices.
    groups = [prefix(e, "_pv_gen_meter") for e in ids if e.endswith("_pv_gen_meter")]
    complete = [p for p in groups if all(p+s in ids for s in SUFFIXES.values())]
    p = next((p for p in (prefix(plant, "_pv_power"), prefix(inv, "_pv_power")) if p in complete), None)
    if p is None:
        p = unique(complete)
    if p:
        result.update({k:p+s for k,s in SUFFIXES.items()})
    return {k:v for k,v in result.items() if v is not None}

def settings(entry):
    return dict(entry.options or entry.data)

def mapped(settings, role):
    if ":" not in role:
        return settings.get(role)
    group, suffix = role.split(":", 1)
    anchor = settings.get(group + "_anchor")
    ending = "_metering_voltage_l1" if group == "grid" else "_pv_power"
    p = prefix(anchor, ending)
    return p + "_" + suffix if p else None
