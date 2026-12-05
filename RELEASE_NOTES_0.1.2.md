# SMA Energy Details v0.1.2 — inclusive GreenMeter dates

- GreenMeter now includes both selected calendar dates, matching the native HA Energy dashboard's date convention. Physical readings on April 2 and May 5 correspond to April 2–May 4, inclusive.
- Single-day ranges supported. Default last day is yesterday; only complete days are eligible for a meter reference.
- Clear inclusive labels, calculation interval and day count; JSON export preserves the selected dates and explicit exclusive timestamp boundary.
- The PV/battery calculation, cross-check, diagnostic tabs and export date range are otherwise unchanged. No new sensors or Energy dashboard duplication.
- Tests cover inclusive historical periods, missing data, single-day selection, DST and invalid ranges.

Migration: to reproduce a v0.1.1 GreenMeter calculation, select its previous end date minus one day. Live HA verification required.
