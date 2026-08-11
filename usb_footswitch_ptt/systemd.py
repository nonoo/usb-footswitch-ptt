"""Systemd user unit management for usb-footswitch-ptt daemon."""

import os
from pathlib import Path
import subprocess
import sys

SYSTEMD_USER_DIR = Path.home() / ".config" / "systemd" / "user"
SERVICE_FILE_NAME = "usb-footswitch-ptt.service"
SERVICE_FILE_PATH = SYSTEMD_USER_DIR / SERVICE_FILE_NAME

SYSTEMD_UNIT_TEMPLATE = """[Unit]
Description=USB Footswitch PTT Daemon for rigctld
After=network.target

[Service]
Type=simple
ExecStart={exec_path}
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
"""


def get_executable_path() -> str:
    """Find the path to the usb-footswitch-ptt binary or python module."""
    # Check if installed in PATH
    local_bin = Path.home() / ".local" / "bin" / "usb-footswitch-ptt"
    if local_bin.exists():
        return str(local_bin)

    # Fallback to current python module invocation
    return f"{sys.executable} -m usb_footswitch_ptt.cli"


def install_service() -> bool:
    """Generate, install, and enable the systemd user service."""
    SYSTEMD_USER_DIR.mkdir(parents=True, exist_ok=True)

    exec_path = get_executable_path()
    unit_content = SYSTEMD_UNIT_TEMPLATE.format(exec_path=exec_path)

    SERVICE_FILE_PATH.write_text(unit_content, encoding="utf-8")
    print(f"Created systemd user unit file at: {SERVICE_FILE_PATH}")

    # Reload systemd user daemon
    try:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", SERVICE_FILE_NAME],
            check=True,
        )
        print("Successfully enabled and started usb-footswitch-ptt.service!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error enabling systemd user service: {e}", file=sys.stderr)
        return False


def uninstall_service() -> bool:
    """Disable and remove the systemd user service."""
    if not SERVICE_FILE_PATH.exists():
        print(f"Service file {SERVICE_FILE_PATH} does not exist.")
        return True

    try:
        subprocess.run(["systemctl", "--user", "stop", SERVICE_FILE_NAME], check=False)
        subprocess.run(["systemctl", "--user", "disable", SERVICE_FILE_NAME], check=False)
        SERVICE_FILE_PATH.unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        print("Successfully uninstalled usb-footswitch-ptt.service")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error uninstalling systemd user service: {e}", file=sys.stderr)
        return False


def status_service() -> None:
    """Display status of systemd user service."""
    try:
        subprocess.run(["systemctl", "--user", "status", SERVICE_FILE_NAME])
    except Exception as e:
        print(f"Could not check systemd status: {e}", file=sys.stderr)
