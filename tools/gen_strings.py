"""Write strings.json and the translations from one table (run after catalog changes)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pure_loader  # noqa: E402

catalog = pure_loader.pure("catalog")
settings = pure_loader.pure("settings")
PKG = ROOT / "custom_components" / "fenecon"

# translation key -> (English, German)
SENSORS: dict[str, tuple[str, str]] = {
    "ess_soc": ("Battery charge", "Ladestand"),
    "ess_active_power": ("Storage power", "Speicherleistung"),
    "grid_active_power": ("Grid power", "Netzleistung"),
    "production_active_power": ("Production", "Erzeugung"),
    "production_ac_active_power": ("AC production", "Erzeugung AC"),
    "production_dc_actual_power": ("DC production", "Erzeugung DC"),
    "consumption_active_power": ("Consumption", "Verbrauch"),
    "ess_discharge_power": ("Storage discharge power", "Speicher-Entladeleistung"),
    "grid_buy_active_energy": ("Grid import", "Netzbezug"),
    "grid_sell_active_energy": ("Grid export", "Einspeisung"),
    "production_active_energy": ("Production energy", "Erzeugte Energie"),
    "production_ac_active_energy": ("AC production energy", "Erzeugte Energie AC"),
    "production_dc_active_energy": ("DC production energy", "Erzeugte Energie DC"),
    "consumption_active_energy": ("Consumption energy", "Verbrauchte Energie"),
    "ess_active_charge_energy": ("Storage charged", "Speicher geladen"),
    "ess_active_discharge_energy": ("Storage discharged", "Speicher entladen"),
    "ess_dc_charge_energy": ("Storage charged DC", "Speicher geladen DC"),
    "ess_dc_discharge_energy": ("Storage discharged DC", "Speicher entladen DC"),
    "grid_mode": ("Grid mode", "Netzbetrieb"),
    "state": ("State", "Zustand"),
    "soc": ("Charge", "Ladestand"),
    "soh": ("Health", "Gesundheit"),
    "active_power": ("Power", "Leistung"),
    "active_power_l1": ("Power L1", "Leistung L1"),
    "active_power_l2": ("Power L2", "Leistung L2"),
    "active_power_l3": ("Power L3", "Leistung L3"),
    "reactive_power": ("Reactive power", "Blindleistung"),
    "dc_discharge_power": ("DC discharge power", "Entladeleistung DC"),
    "allowed_charge_power": ("Allowed charge power", "Erlaubte Ladeleistung"),
    "allowed_discharge_power": ("Allowed discharge power", "Erlaubte Entladeleistung"),
    "capacity": ("Capacity", "Kapazität"),
    "active_charge_energy": ("Charged", "Geladen"),
    "active_discharge_energy": ("Discharged", "Entladen"),
    "voltage": ("Voltage", "Spannung"),
    "current": ("Current", "Strom"),
    "min_cell_voltage": ("Lowest cell voltage", "Niedrigste Zellspannung"),
    "max_cell_voltage": ("Highest cell voltage", "Höchste Zellspannung"),
    "min_cell_temperature": ("Lowest cell temperature", "Niedrigste Zelltemperatur"),
    "max_cell_temperature": ("Highest cell temperature", "Höchste Zelltemperatur"),
    "actual_power": ("Power", "Leistung"),
    "actual_energy": ("Energy", "Energie"),
    "active_production_energy": ("Energy produced", "Energie erzeugt"),
    "active_consumption_energy": ("Energy consumed", "Energie bezogen"),
    "voltage_l1": ("Voltage L1", "Spannung L1"),
    "voltage_l2": ("Voltage L2", "Spannung L2"),
    "voltage_l3": ("Voltage L3", "Spannung L3"),
    "current_l1": ("Current L1", "Strom L1"),
    "current_l2": ("Current L2", "Strom L2"),
    "current_l3": ("Current L3", "Strom L3"),
    "frequency": ("Frequency", "Frequenz"),
    "active_power_limit": ("Power limit", "Leistungsgrenze"),
    "charge_power": ("Charging power", "Ladeleistung"),
    "status": ("Status", "Status"),
    "energy_session": ("Session energy", "Energie Ladevorgang"),
    "phases": ("Phases", "Phasen"),
}
SETTINGS: dict[str, tuple[str, str]] = {
    "reserve_is_reserve_soc_enabled": ("Emergency reserve", "Notstromreserve"),
    "reserve_reserve_soc": ("Emergency reserve charge", "Notstromreserve Ladestand"),
    "grid_charge_mode": ("Grid-optimised charging", "Netzdienliche Beladung"),
    "grid_charge_manual_target_time": (
        "Grid-optimised charging target time",
        "Netzdienliche Beladung Zielzeit",
    ),
    "grid_charge_delay_charge_risk_level": (
        "Grid-optimised charging risk",
        "Netzdienliche Beladung Risiko",
    ),
    "tariff_mode": ("Time-of-use tariff", "Zeitvariabler Tarif"),
    "tariff_control_mode": ("Time-of-use tariff behaviour", "Zeitvariabler Tarif Verhalten"),
    "evcs_enabled_charging": ("Charging enabled", "Laden freigegeben"),
    "evcs_charge_mode": ("Charge mode", "Lademodus"),
    "evcs_priority": ("Priority", "Vorrang"),
    "evcs_force_charge_min_power": (
        "Charging power per phase (immediate)",
        "Ladeleistung je Phase (Sofortladen)",
    ),
    "evcs_default_charge_min_power": (
        "Minimum charging power (surplus)",
        "Mindestladeleistung (Überschuss)",
    ),
    "evcs_energy_session_limit": ("Energy limit per session", "Energiegrenze je Ladevorgang"),
}
STATES: dict[str, tuple[str, str]] = {
    "off": ("Off", "Aus"),
    "automatic": ("Automatic", "Automatik"),
    "manual": ("Manual", "Manuell"),
    "low": ("Low", "Niedrig"),
    "medium": ("Medium", "Mittel"),
    "high": ("High", "Hoch"),
    "charge_consumption": ("Charge from grid", "Laden aus dem Netz"),
    "delay_discharge": ("Delay discharging", "Entladen verzögern"),
    "force_charge": ("Immediate", "Sofortladen"),
    "excess_power": ("Surplus", "Überschussladen"),
    "car": ("Car", "Auto"),
    "storage": ("Storage", "Speicher"),
    "ok": ("OK", "In Ordnung"),
    "info": ("Info", "Hinweis"),
    "warning": ("Warning", "Warnung"),
    "fault": ("Fault", "Störung"),
    "on_grid": ("On grid", "Netzbetrieb"),
    "off_grid": ("Off grid", "Inselbetrieb"),
    "starting": ("Starting", "Startet"),
    "not_ready": ("Not ready", "Nicht bereit"),
    "ready": ("Ready", "Bereit"),
    "charging": ("Charging", "Lädt"),
    "error": ("Error", "Fehler"),
    "rejected": ("Charging rejected", "Laden abgelehnt"),
    "energy_limit_reached": ("Energy limit reached", "Energiegrenze erreicht"),
    "finished": ("Finished", "Beendet"),
}
DEVICES: dict[str, tuple[str, str]] = {
    "ess": ("Storage system {id}", "Speichersystem {id}"),
    "battery": ("Battery {id}", "Batterie {id}"),
    "battery_inverter": ("Inverter {id}", "Wechselrichter {id}"),
    "charger": ("PV string {id}", "PV-Strang {id}"),
    "meter": ("Meter {id}", "Zähler {id}"),
    "pv_inverter": ("PV inverter {id}", "PV-Wechselrichter {id}"),
    "evcs": ("Charging station {id}", "Wallbox {id}"),
    "io": ("Relay board {id}", "Relaisbaugruppe {id}"),
    "other": ("Component {id}", "Komponente {id}"),
}
TEXT: dict[str, tuple[str, str]] = {
    "user_title": ("FENECON energy storage", "FENECON-Stromspeicher"),
    "user_desc": (
        "Address of the FEMS in your network. Components are detected automatically.",
        "Adresse des FEMS im Netzwerk. Die Komponenten werden automatisch erkannt.",
    ),
    "host": ("Host or IP address", "Hostname oder IP-Adresse"),
    "port": ("REST port", "REST-Port"),
    "modbus_port": ("Modbus/TCP port (0 = off)", "Modbus/TCP-Port (0 = aus)"),
    "cannot_connect": ("No connection to this address.", "Keine Verbindung zu dieser Adresse."),
    "invalid_auth": (
        "The system rejected the read password.",
        "Das System lehnt das Lese-Passwort ab.",
    ),
    "not_fems": ("No FEMS answers at this address.", "Unter dieser Adresse antwortet kein FEMS."),
    "already": ("This system is already set up.", "Dieses System ist bereits eingerichtet."),
    "scan_fast": ("Modbus interval (s)", "Modbus-Abfrage (s)"),
    "scan_slow": ("REST interval (s)", "REST-Abfrage (s)"),
    "setpoint": ("Set-point", "Sollwert"),
    "control_mode": ("Control", "Führung"),
    "lead_fems": ("FEMS", "FEMS"),
    "lead_external": ("External", "Extern"),
    "release_setpoint": ("Release set-point", "Sollwert freigeben"),
    "mode_equals": ("Exactly", "Genau"),
    "mode_at_most": ("At most (limits discharging)", "Höchstens (begrenzt Entladen)"),
    "mode_at_least": ("At least (limits charging)", "Mindestens (begrenzt Laden)"),
    "s_set": ("Set storage power", "Speicherleistung vorgeben"),
    "s_set_desc": (
        "Holds a power set-point on the storage system until it is released or its time is over.",
        "Hält einen Leistungs-Sollwert am Speicher, bis er freigegeben wird oder die Dauer endet.",
    ),
    "s_release": ("Release set-point", "Sollwert freigeben"),
    "s_release_desc": (
        "Ends the set-point. FEMS takes over again after its timeout.",
        "Beendet den Sollwert. FEMS übernimmt nach seiner Wartezeit wieder.",
    ),
    "f_device": ("Storage system", "Speichersystem"),
    "f_device_desc": (
        "Only needed with several storage systems.",
        "Nur bei mehreren Speichersystemen nötig.",
    ),
    "f_mode": ("Kind", "Art"),
    "f_mode_desc": ("How the value limits the power.", "Wie der Wert die Leistung begrenzt."),
    "f_power": ("Power", "Leistung"),
    "f_power_desc": (
        "Positive discharges, negative charges.",
        "Positiv entlädt, negativ lädt.",
    ),
    "f_duration": ("Duration", "Dauer"),
    "f_duration_desc": (
        "Empty: ends unless sent again within the set-point expiry.",
        "Leer: endet, wenn er nicht innerhalb des Sollwert-Ablaufs erneut gesendet wird.",
    ),
    "x_fems_leads": (
        "FEMS leads the storage system. Set Control to External first.",
        "FEMS führt den Speicher. Zuerst Führung auf Extern stellen.",
    ),
    "x_no_write_access": (
        "The system grants no write access (FEMS write app missing).",
        "Das System erlaubt keinen Schreibzugriff (FEMS-Schreib-App fehlt).",
    ),
    "x_write_failed": ("Writing failed: {error}", "Schreiben fehlgeschlagen: {error}"),
    "x_device_required": ("Select the storage system.", "Speichersystem auswählen."),
    "x_unknown_device": (
        "This device is not a controllable storage system.",
        "Dieses Gerät ist kein steuerbares Speichersystem.",
    ),
    "x_setting_too_often": (
        "This setting was changed a moment ago. Wait a few seconds.",
        "Diese Einstellung wurde gerade geändert. Einige Sekunden warten.",
    ),
    "issue_title": (
        "FEMS controllers may contradict external set-points",
        "FEMS-Regler können externen Sollwerten widersprechen",
    ),
    "issue_desc": (
        "Still active in FEMS: {controllers}. Switch them off while the storage system is controlled externally.",
        "In FEMS noch aktiv: {controllers}. Ausschalten, solange der Speicher extern geführt wird.",
    ),
    "setpoint_timeout": (
        "Set-point expiry",
        "Sollwert-Ablauf",
    ),
    "diagnostic_channels": (
        "Create all channels as disabled diagnostic sensors",
        "Alle Kanäle als deaktivierte Diagnose-Sensoren anlegen",
    ),
}


def build(lang: int) -> dict[str, object]:
    def t(key: str) -> str:
        return TEXT[key][lang]

    sensors: dict[str, object] = {}
    enums = catalog.enum_states()
    for key in sorted(catalog.translation_keys()):
        item: dict[str, object] = {"name": SENSORS[key][lang]}
        if key in enums:
            item["state"] = {state: STATES[state][lang] for state in sorted(enums[key])}
        sensors[key] = item

    def named(platform: str) -> dict[str, dict[str, object]]:
        return {
            key: {"name": SETTINGS[key][lang]}
            for key in sorted(settings.translation_keys(platform))
        }

    selects = named("select")
    for key, states in settings.select_states().items():
        selects[key]["state"] = {s: STATES[s][lang] for s in sorted(states)}
    selects["control_mode"] = {
        "name": t("control_mode"),
        "state": {"fems": t("lead_fems"), "external": t("lead_external")},
    }
    modes = {k: t(f"mode_{k}") for k in ("equals", "at_most", "at_least")}
    device_field = {"name": t("f_device"), "description": t("f_device_desc")}
    return {
        "config": {
            "step": {
                "user": {
                    "title": t("user_title"),
                    "description": t("user_desc"),
                    "data": {
                        "host": t("host"),
                        "port": t("port"),
                        "modbus_port": t("modbus_port"),
                    },
                }
            },
            "error": {k: t(k) for k in ("cannot_connect", "invalid_auth", "not_fems")},
            "abort": {"already_configured": t("already")},
        },
        "options": {
            "step": {
                "init": {
                    "data": {
                        k: t(k)
                        for k in (
                            "scan_fast",
                            "scan_slow",
                            "diagnostic_channels",
                        )
                    }
                }
            }
        },
        "device": {key: {"name": names[lang]} for key, names in DEVICES.items()},
        "entity": {
            "sensor": sensors,
            "select": selects,
            "number": {
                **named("number"),
                "setpoint": {"name": t("setpoint")},
                "setpoint_timeout": {"name": t("setpoint_timeout")},
            },
            "switch": named("switch"),
            "time": named("time"),
            "button": {"release_setpoint": {"name": t("release_setpoint")}},
        },
        "selector": {"setpoint_mode": {"options": modes}},
        "services": {
            "set_ess_power": {
                "name": t("s_set"),
                "description": t("s_set_desc"),
                "fields": {
                    "device_id": device_field,
                    "mode": {"name": t("f_mode"), "description": t("f_mode_desc")},
                    "power": {"name": t("f_power"), "description": t("f_power_desc")},
                    "duration": {"name": t("f_duration"), "description": t("f_duration_desc")},
                },
            },
            "release": {
                "name": t("s_release"),
                "description": t("s_release_desc"),
                "fields": {"device_id": device_field},
            },
        },
        "exceptions": {
            k: {"message": t(f"x_{k}")}
            for k in (
                "fems_leads",
                "no_write_access",
                "write_failed",
                "device_required",
                "unknown_device",
                "setting_too_often",
            )
        },
        "issues": {
            "competing_controllers": {
                "title": t("issue_title"),
                "description": t("issue_desc"),
            }
        },
    }


def main() -> None:
    for name, lang in (
        ("strings.json", 0),
        ("translations/en.json", 0),
        ("translations/de.json", 1),
    ):
        text = json.dumps(build(lang), indent=2, ensure_ascii=False) + "\n"
        (PKG / name).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
