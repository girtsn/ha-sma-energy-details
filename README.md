# SMA Energy Details

[![Validate](https://github.com/girtsn/ha-sma-energy-details/actions/workflows/validate.yaml/badge.svg)](https://github.com/girtsn/ha-sma-energy-details/actions/workflows/validate.yaml)

A small, read-only HACS companion for SMA Local. It complements, rather than replaces or duplicates, Home Assistant's Energy dashboard. No separate energy-flow, consumption, cost, tariff or production dashboard; no device control, additional polling, continuous sensors or manually maintained YAML packages.

## Install

1. Add `https://github.com/girtsn/ha-sma-energy-details` to HACS / Marketplace as a custom **Integration** repository.
2. Install a published numbered release (starting with **v0.1.0**), not a branch. Restart Home Assistant.
3. In Settings → Devices & services → Add integration, choose **SMA Energy Details**.
4. Review the proposed SMA source mappings. The inverter, plant and Home Manager anchor sensors must end in the indicated suffixes. For GreenMeter, prefer the existing plant PV generation, battery charge and battery discharge lifetime counters if they have the longest continuous historical coverage. Select optional household power/energy sources if available. You can disable GreenMeter if your system has no compatible battery counters.
5. Open **SMA Energy Details** in the sidebar. No changes to configuration.yaml, no helpers, scripts, custom cards, or dashboard YAML to copy. If the native dashboard card helpers have not loaded after a fresh browser session, open a normal HA dashboard once and return to the panel.
6. Existing SMA Local, native Energy and manually created dashboards remain untouched. Remove the old diagnostics dashboard only after reviewing the new one.

## Diagnostic tabs

- **Overview:** live inverter codes, relay and battery state, temperatures, seven-day operating-state history.
- **Battery:** 90-day SOC and voltage, electrical values, 48-hour charge/discharge.
- **PV Inputs:** input A/B power, voltage, current, lifetime energy, 48-hour power and 90-day peaks.
- **Grid:** voltage/frequency, phase currents and active power, 14-day voltage extremes and 90-day trends.
- **Performance:** 365-day electrical peak power diagnostics and additional inverter status.
- **GreenMeter (optional):** two dates and a net energy estimate. No physical meter storage or certificate/cost management.

The first five tabs preserve 18 native diagnostic cards using entity-role mappings instead of household entity IDs. Missing or unsupported sensors are identified; the integration cannot create missing SMA data. Single installation mapping in v0.1.0; multiple inverters and nonstandard entity naming may require manual source selection and are not automatically aggregated.

## GreenMeter calculation

Since v0.1.2, both selected dates are **inclusive**, matching the Home Assistant Energy dashboard's calendar date range. Select the previous physical reading date through the day before the current physical reading date. For example, physical readings on 2 April and 5 May correspond to 2 April–4 May (33 days). Single-day ranges are supported. Recorder internally receives midnight at the start of the first day and midnight after the last day, in the HA time zone, including DST. Completed days only: yesterday is the latest selectable date; today's incomplete statistics are not presented as a full-day meter reference. Earlier releases used an exclusive end date; subtract one day from their old end selections to reproduce the same results. The result is:

**PV generation + battery discharge − battery charge (kWh)**

The integration queries `recorder.get_statistics` on demand, using normalized daily changes and requesting energy in kWh. It refuses to present a result if a requested daily bucket is missing, invalid, duplicated or negative. Daily buckets are not proof that every underlying hourly measurement exists; long-term statistics can still contain gaps or erroneous source data. It never silently fills missing days with zero or substitutes a different source. Optional independent-looking cross-check: household energy − grid import + grid export; these sources may share underlying SMA measurements, so agreement is not a calibration.

Compare with (end EXP − end IMP) − (start EXP − start IMP) for the same physical meter. The estimate is appropriate for long-period verification of a hybrid installation; PV and battery energy measurement boundaries, losses, changes in stored energy and unknown physical reading times can cause differences. Do not use the calculation as a certified production meter or a replacement for required regulatory readings. Ranges must contain completed days only and cannot exceed 3660 days. Unavailable statistics, source-unit or state-class errors require source review in the HA integration options.

## Privacy and scope

Administrator-only sidebar and WebSocket API, read-only access to existing sensors/Recorder. No external service, transmission, stored meter history or household-specific identifiers in public source. No changes to SMA Local, Recorder settings, native Energy configuration, automations or inverter settings.

## Release hygiene

The release version is in the manifest. Each version must have matching RELEASE_NOTES_X.Y.Z.md. Validate checks Python, JavaScript, metadata, HACS and hassfest. A successful current-main push validation triggers the publication of a real GitHub Release vX.Y.Z with the validated SHA. HACS hides the default branch. The version is also in the panel asset URL and custom element name to prevent stale frontend assets.

Minimum Home Assistant: 2026.11.0 (conservative initial compatibility target). The first release is initial software: CI checks and isolated tests do not establish end-to-end live HA compatibility. Please validate the sidebar/card loading and GreenMeter output on your installation.
