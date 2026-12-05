"""Offline tests of the calculation and sensor discovery."""
import importlib.util
import json
from pathlib import Path
import unittest
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]/"custom_components"/"sma_energy_details"
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
c=load("calculation")
d=load("discovery")
Z=ZoneInfo("Europe/Brussels")

def rows(first,last,values):
    return [{"start":datetime.combine(first+timedelta(days=i),time.min,Z).isoformat(),
             "end":datetime.combine(first+timedelta(days=i+1),time.min,Z).isoformat(),
             "change":v,"state":1000 if i==0 else 10} for i,v in enumerate(values)]

class CalculationTests(unittest.TestCase):
    def test_synthetic_balance(self):
        a,b=c.date_range("2026-08-04","2026-08-06",Z,date(2026,12,1))
        totals=[c.daily_total(rows(a.date(),b.date(),v),a,b,"test") for v in ([15,20,10],[5,7,3],[4,6,2])]
        self.assertAlmostEqual(c.net_energy(*totals),42)
        self.assertEqual(c.household_balance(50,15,7),42)
    def test_missing_duplicate_invalid(self):
        a,b=c.date_range("2026-08-04","2026-08-06",Z,date(2026,12,1))
        r=rows(a.date(),b.date(),[1,2,3])
        for bad in (r[:-1],r+[r[0]],[{**r[0],"change":None},*r[1:]], [{**r[0],"change":float("nan")},*r[1:]], [{**r[0],"change":-2},*r[1:]]):
            with self.assertRaises(ValueError):c.daily_total(bad,a,b,"test")
    def test_dst(self):
        for start,end,hours in (("2026-03-29","2026-03-29",23),("2026-10-25","2026-10-25",25)):
            a,b=c.date_range(start,end,Z,date(2026,12,1))
            self.assertEqual((b.timestamp()-a.timestamp())/3600,hours)
            self.assertEqual(c.daily_total(rows(a.date(),b.date(),[7]),a,b,"test"),7)
    def test_invalid_range(self):
        for a,b in (("2026-08-05","2026-08-04"),("2026-12-01","2026-12-01"),("2026-12-01","2026-12-02")):
            with self.assertRaises(ValueError):c.date_range(a,b,Z,date(2026,12,1))
    def test_inclusive_meter_period(self):
        a,b=c.date_range("2026-04-02","2026-05-04",Z,date(2026,12,1))
        self.assertEqual((b.date()-a.date()).days,33)
        self.assertEqual(b.isoformat(),"2026-05-05T00:00:00+02:00")
        data=rows(a.date(),b.date(),[1]*33+[100])
        self.assertEqual(c.daily_total(data,a,b,"test"),33)

    def test_single_day_yesterday(self):
        a,b=c.date_range("2026-11-30","2026-11-30",Z,date(2026,12,1))
        self.assertEqual((b.date()-a.date()).days,1)
        self.assertEqual(c.daily_total(rows(a.date(),b.date(),[3.15]),a,b,"test"),3.15)

    def test_zero_and_negative_net_valid(self):
        self.assertEqual(c.net_energy(0,5,0),-5)
        self.assertEqual(c.net_energy(0,0,0),0)

class DiscoveryTests(unittest.TestCase):
    def test_discovery_prefers_plant(self):
        ids={p+s for p in ("sensor.sample_inverter","sensor.sample_plant") for s in ("_pv_power","_pv_gen_meter","_battery_charge_total","_battery_discharge_total")}
        ids.add("sensor.sample_inverter_battery_soc_total")
        ids.add("sensor.sample_meter_metering_voltage_l1")
        s=d.discover(ids)
        self.assertEqual(s["energy_pv"],"sensor.sample_plant_pv_gen_meter")
        self.assertEqual(d.mapped(s,"inverter:pv_voltage_a"),"sensor.sample_inverter_pv_voltage_a")
        self.assertEqual(d.mapped(s,"grid:metering_total_yield"),"sensor.sample_meter_metering_total_yield")
    def test_missing_does_not_invent(self):
        self.assertNotIn("energy_pv",d.discover(["sensor.sample_pv_gen_meter"]))
        self.assertIsNone(d.mapped({},"grid:metering_total_yield"))
    def test_dashboard_preserves_cards(self):
        tabs=json.loads((ROOT/"dashboard.json").read_text())
        self.assertEqual([len(t["cards"]) for t in tabs],[2,4,4,5,3])
        self.assertEqual({x["type"] for t in tabs for x in t["cards"]},{"entities","history-graph","statistics-graph"})
        self.assertEqual(len(tabs),5)
