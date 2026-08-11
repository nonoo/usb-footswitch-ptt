# usb-footswitch-ptt

A Linux systemd user daemon that listens for a global keyboard shortcut (by default `ctrl+shift+alt+space`) and sends Push-To-Talk (PTT) `ON` / `OFF` commands to `rigctld` over TCP.

## Features

- **X11 and Wayland compatible**: Uses Linux kernel input events via `evdev`, working across all display servers, desktops, consoles, and screen locks.
- **USB Hotplug support**: Automatically detects newly plugged USB footswitches using `pyudev`.
- **YAML Configuration**: Clean human-readable YAML config stored in `~/.config/usb-footswitch-ptt/config.yaml`.
- **Systemd Integration**: Built-in management commands to install, enable, status, and uninstall the systemd user daemon.
- **Interactive Test Mode**: `--test` mode to inspect keypress events and PTT triggers in real-time.

## Prerequisites

Your user must be a member of the `input` group to read `/dev/input/event*` devices without root privileges:

```bash
sudo usermod -aG input $USER
```
*(Log out and log back in for group changes to take effect).*

## Installation

Install in editable or user mode:

```bash
pip install --user .
```

## Systemd Service & Autostart on Boot

### 1. Enable Service for Your User Session

To install the service and configure it to auto-start automatically whenever your user session starts:

```bash
usb-footswitch-ptt --install-service
```

*(This automatically creates the user service file and runs `systemctl --user enable --now usb-footswitch-ptt.service`).*

### 2. Auto Start on System Boot (Without Interactive Login)

By default, systemd user services start when your user logs in. If you want the daemon to start automatically at system boot time—even before or without logging into a desktop session—enable lingering for your user account:

```bash
sudo loginctl enable-linger $USER
```

### Service Management Commands

- **Check service status**:
  ```bash
  systemctl --user status usb-footswitch-ptt.service
  ```
  *(or `usb-footswitch-ptt --status`)*

- **View live service logs**:
  ```bash
  journalctl --user -u usb-footswitch-ptt -f
  ```

- **Restart service** (e.g. after editing configuration):
  ```bash
  systemctl --user restart usb-footswitch-ptt.service
  ```

- **Disable and remove service**:
  ```bash
  usb-footswitch-ptt --uninstall-service
  ```

## Configuration

The default configuration file is generated automatically at `~/.config/usb-footswitch-ptt/config.yaml`:

```yaml
rigctld:
  host: "localhost"
  port: 4532
  timeout: 2.0
  ptt_on_command: "T 1\n"
  ptt_off_command: "T 0\n"

shortcut:
  keys: "ctrl+shift+alt+space"

device:
  device_path: null
  device_name: null  # Substring filter for device name, e.g. "FootSwitch"
  grab: false

logging:
  level: "INFO"
```

### Listing Input Devices for `device_name` Filter

To view all available input device names on your system (for setting the `device_name` filter in `config.yaml`), run:

```bash
usb-footswitch-ptt --list-devices
```
or using the shorthand `-l`:
```bash
usb-footswitch-ptt -l
```

Example output:
```text
Available Input Devices:
------------------------
  /dev/input/event11   USB Keyboard [Keyboard/Footswitch]
  /dev/input/event24   PCsensor FootSwitch Keyboard [Keyboard/Footswitch]
  /dev/input/event25   PCsensor FootSwitch Mouse [Keyboard/Footswitch]
```

To limit shortcut listening strictly to your footswitch, set `device_name` in `config.yaml` to a matching substring:

```yaml
device:
  device_name: "FootSwitch"
```

### Programming USB Footswitches

Cheap USB footswitches (such as PCsensor / FootSwitch devices) emulate standard USB HID keyboards. On Linux, these devices can be programmed to send your desired key combination (e.g., `Ctrl+Shift+Alt+Space`) using the open-source [footswitch utility](https://github.com/rgerganov/footswitch).

### Applying Configuration Changes

After modifying `~/.config/usb-footswitch-ptt/config.yaml`, restart the systemd user daemon for the new settings to take effect:

```bash
systemctl --user restart usb-footswitch-ptt.service
```

If running interactively in foreground test mode (`usb-footswitch-ptt --test`), stop the process (`Ctrl+C`) and start it again.

## CLI Usage

| Flag | Description |
| --- | --- |
| `-l`, `--list-devices` | List available input device names and paths for setting `device_name` or `device_path` filter |
| `-c`, `--config <PATH>` | Path to custom YAML configuration file |
| `--test` | Run interactively in foreground printing key events and PTT triggers |
| `--install-service` | Install and enable `systemctl --user` daemon |
| `--uninstall-service` | Disable and remove `systemctl --user` daemon |
| `--status` | Display status of the `systemctl --user` service |
| `-v`, `--version` | Display version information |
