# FENECON for Home Assistant

Local integration for FENECON energy storage systems (FEMS) over the documented
REST/JSON and Modbus/TCP interfaces. No cloud, no extra FEMS app needed for reading.

## What you get

- **Set-up:** enter the address of the FEMS. Components are detected automatically.
- **Devices:** the FEMS itself plus one device per storage system, battery,
  inverter, PV string, meter and charging station.
- **Sensors:** power, energy (ready for the Energy dashboard), charge, state.
  Sum values update every 5 s over Modbus/TCP, the rest every 30 s over REST.
- **Options:** polling intervals; create every channel as a disabled diagnostic sensor.

This version only reads. Control (set-points, controller settings) follows and
needs a paid FEMS write app.

## Installation

HACS → Custom repositories → add this repository as *Integration* → install
"FENECON" → restart → Settings → Devices & services → Add integration → FENECON.

## Unknown components

Download the diagnostics of the integration entry: it lists every component,
its channels and the Modbus register blocks. Attach it to an issue.
