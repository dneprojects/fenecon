# FENECON for Home Assistant

> **Beta, unofficial.** Not affiliated with FENECON GmbH; FENECON and its logo are
> trademarks of FENECON GmbH. Built from the public interface documentation and
> tested against a simulated system only. Reports from real systems are welcome.

Local integration for FENECON energy storage systems (FEMS) over the documented
REST/JSON and Modbus/TCP interfaces. No cloud, no extra FEMS app needed for reading.

## What you get

- **Set-up:** enter the address of the FEMS. Components are detected automatically.
- **Devices:** the FEMS itself plus one device per storage system, battery,
  inverter, PV string, meter and charging station.
- **Sensors:** power, energy (ready for the Energy dashboard), charge, state.
  Sum values update every 5 s over Modbus/TCP, the rest every 30 s over REST.
- **Options:** polling intervals; create every channel as a disabled diagnostic sensor.

## Control (needs a paid FEMS write app)

Shown only when the system grants write access.

- **Control** (on the FEMS device): *FEMS* leaves the storage system to FEMS;
  *External* accepts set-points.
- **Action `fenecon.set_ess_power`:** kind (exactly / at most / at least), power
  in W (positive discharges, negative charges), optional duration. The value is
  resent every 30 s; FEMS drops it 60 s after the last one.
- **Number *Set-point*** per storage system: shows the held value; writing it
  sets "exactly".
- **Safety:** a set-point without a duration ends unless it is sent again
  within the time of the number *Set-point expiry* (20 minutes by default).
  An energy manager that stops working therefore
  hands the storage system back to FEMS.
- **Action `fenecon.release`** or the button *Release set-point* ends it.

- **Settings** of the FEMS controllers appear on the storage system or the
  charging station: emergency reserve, grid-optimised charging, time-of-use
  tariff, charge mode and limits. They need the REST/JSON write app. Each
  change is stored in the FEMS flash memory, so do not automate them in short cycles.

The integration does not optimise anything itself; that is the job of an
energy manager calling these actions.

## Installation

HACS → Custom repositories → add this repository as *Integration* → install
"FENECON" → restart → Settings → Devices & services → Add integration → FENECON.

## Unknown components

Download the diagnostics of the integration entry: it lists every component,
its channels and the Modbus register blocks. Attach it to an issue.
