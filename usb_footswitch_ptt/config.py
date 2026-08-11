"""Configuration management for usb-footswitch-ptt."""

import os
from pathlib import Path
from typing import Any, Dict, Optional
import yaml

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "usb-footswitch-ptt"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.yaml"

DEFAULT_CONFIG_YAML = """# Configuration file for usb-footswitch-ptt

rigctld:
  # Hostname or IP address of the hamlib rigctld server
  host: "localhost"
  # Port number for rigctld
  port: 4532
  # Socket timeout in seconds
  timeout: 2.0
  # PTT ON command sent over TCP (standard hamlib is "T 1\\n" or "\\set_ptt 1\\n")
  ptt_on_command: "T 1\\n"
  # PTT OFF command sent over TCP (standard hamlib is "T 0\\n" or "\\set_ptt 0\\n")
  ptt_off_command: "T 0\\n"

shortcut:
  # Global key shortcut to trigger PTT
  # Combination example: "ctrl+shift+alt+space", "ctrl+alt+space", "f12"
  keys: "ctrl+shift+alt+space"

device:
  # Specific evdev device node path (e.g., "/dev/input/event3"). If null, monitors all input keyboards.
  device_path: null
  # Substring filter for device name (e.g., "Footswitch"). If null, monitors all input keyboards.
  device_name: null
  # If true, exclusively grab the input device so keypresses are not passed to other applications.
  grab: false

logging:
  # Log level: DEBUG, INFO, WARNING, ERROR
  level: "INFO"
"""


class Config:
    def __init__(self, data: Optional[Dict[str, Any]] = None):
        data = data or {}

        rigctl_data = data.get("rigctld", {})
        self.rigctl_host: str = rigctl_data.get("host", "localhost")
        self.rigctl_port: int = int(rigctl_data.get("port", 4532))
        self.rigctl_timeout: float = float(rigctl_data.get("timeout", 2.0))
        self.ptt_on_command: str = self._unescape(rigctl_data.get("ptt_on_command", "T 1\n"))
        self.ptt_off_command: str = self._unescape(rigctl_data.get("ptt_off_command", "T 0\n"))

        shortcut_data = data.get("shortcut", {})
        self.shortcut_keys: str = shortcut_data.get("keys", "ctrl+shift+alt+space")

        device_data = data.get("device", {})
        self.device_path: Optional[str] = device_data.get("device_path")
        self.device_name: Optional[str] = device_data.get("device_name")
        self.device_grab: bool = bool(device_data.get("grab", False))

        logging_data = data.get("logging", {})
        self.log_level: str = logging_data.get("level", "INFO").upper()

    @staticmethod
    def _unescape(s: str) -> str:
        """Ensure newline characters in config string are properly formatted."""
        if isinstance(s, str):
            return s.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
        return s

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "Config":
        path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH

        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(DEFAULT_CONFIG_YAML, encoding="utf-8")

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        return cls(data)
