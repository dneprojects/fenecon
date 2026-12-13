"""Constants of the FENECON integration."""

DOMAIN = "fenecon"
MANUFACTURER = "FENECON"

CONF_MODBUS_PORT = "modbus_port"
CONF_SCAN_FAST = "scan_fast"
CONF_SCAN_SLOW = "scan_slow"
CONF_DIAGNOSTICS = "diagnostic_channels"
CONF_SETPOINT_TIMEOUT = "setpoint_timeout"

DEFAULT_PORT = 80
DEFAULT_MODBUS_PORT = 502
DEFAULT_SCAN_FAST = 5
DEFAULT_SCAN_SLOW = 30
# Minutes a set-point without a duration lives unless it is sent again.
DEFAULT_SETPOINT_TIMEOUT = 20
