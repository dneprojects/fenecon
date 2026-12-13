# Changelog

## 0.4.0-beta.1

First public beta.

- A set-point without a duration ends unless it is sent again within the time of the number "Set-point expiry" (20 minutes by default).
- Brand icon and logo.
- The set-point of a storage system is a number entity that can be written; it replaces the set-point sensor.

## 0.3.0

- Controller settings as entities: emergency reserve, grid-optimised charging, time-of-use tariff, charging station.
- A setting is written only when it changes, and not more often than every 10 s.

## 0.2.0

- Storage set-points: actions `fenecon.set_ess_power` and `fenecon.release`; the value is resent until released.
- Select "Control" (FEMS / External), set-point sensor and release button per storage system.
- Hint when FEMS controllers may contradict external set-points.

## 0.1.0

- Set-up by address; components are detected automatically.
- One device per component, sensors for the storage system, battery, PV strings, meters and charging stations.
- Sum values over Modbus/TCP, everything else over REST.
