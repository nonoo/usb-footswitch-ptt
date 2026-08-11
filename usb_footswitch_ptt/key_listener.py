"""Evdev key shortcut listener and device monitor with pyudev hotplug support."""

import asyncio
import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple
import evdev
from evdev import ecodes, InputDevice
import pyudev

logger = logging.getLogger("usb-footswitch-ptt.key_listener")


def list_input_devices() -> List[Tuple[str, str, bool]]:
    """Enumerate available input devices returning (path, name, is_keyboard)."""
    devices = []
    for path in sorted(evdev.list_devices()):
        try:
            dev = InputDevice(path)
            capabilities = dev.capabilities()
            is_kbd = ecodes.EV_KEY in capabilities and len(capabilities[ecodes.EV_KEY]) > 0
            devices.append((dev.path, dev.name, is_kbd))
            dev.close()
        except Exception as e:
            logger.debug(f"Could not open device {path}: {e}")
    return devices

# Map friendly modifier names to candidate evdev keycodes
MODIFIER_MAP: Dict[str, Set[int]] = {
    "ctrl": {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL},
    "control": {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL},
    "shift": {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT},
    "alt": {ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT},
    "altgr": {ecodes.KEY_RIGHTALT},
    "meta": {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
    "super": {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
    "win": {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
}

# Alias map for common key names
KEY_ALIAS_MAP: Dict[str, str] = {
    "space": "KEY_SPACE",
    "enter": "KEY_ENTER",
    "return": "KEY_ENTER",
    "tab": "KEY_TAB",
    "esc": "KEY_ESC",
    "escape": "KEY_ESC",
    "backspace": "KEY_BACKSPACE",
    "delete": "KEY_DELETE",
    "up": "KEY_UP",
    "down": "KEY_DOWN",
    "left": "KEY_LEFT",
    "right": "KEY_RIGHT",
    "pause": "KEY_PAUSE",
}


class ShortcutSpec:
    """Parsed shortcut specification containing required modifier groups and trigger keycodes."""

    def __init__(self, spec_str: str):
        self.raw_spec = spec_str
        self.modifier_groups: List[Set[int]] = []
        self.trigger_keys: Set[int] = set()

        self._parse(spec_str)

    def _parse(self, spec_str: str) -> None:
        parts = [p.strip().lower() for p in spec_str.split("+") if p.strip()]
        if not parts:
            raise ValueError(f"Invalid empty shortcut string: {spec_str}")

        # The last part is considered the trigger key, previous parts are modifiers or additional keys
        trigger_part = parts[-1]
        modifier_parts = parts[:-1]

        for mod in modifier_parts:
            if mod in MODIFIER_MAP:
                self.modifier_groups.append(MODIFIER_MAP[mod])
            else:
                # Try parsing as explicit key name
                key_code = self._lookup_keycode(mod)
                if key_code is not None:
                    self.modifier_groups.append({key_code})
                else:
                    raise ValueError(f"Unknown modifier or key in shortcut: '{mod}'")

        # Parse trigger part
        if trigger_part in MODIFIER_MAP:
            # If the entire shortcut was just a modifier like "ctrl"
            self.trigger_keys = MODIFIER_MAP[trigger_part]
        else:
            key_code = self._lookup_keycode(trigger_part)
            if key_code is not None:
                self.trigger_keys = {key_code}
            else:
                raise ValueError(f"Unknown trigger key in shortcut: '{trigger_part}'")

    @staticmethod
    def _lookup_keycode(key_name: str) -> Optional[int]:
        key_name_upper = key_name.upper()

        # Check aliases
        if key_name.lower() in KEY_ALIAS_MAP:
            key_name_upper = KEY_ALIAS_MAP[key_name.lower()]

        if not key_name_upper.startswith("KEY_"):
            key_name_upper = f"KEY_{key_name_upper}"

        if hasattr(ecodes, key_name_upper):
            return getattr(ecodes, key_name_upper)
        return None

    def is_active(self, pressed_keys: Set[int]) -> bool:
        """Check if all required modifier groups and trigger key are currently pressed."""
        if not (self.trigger_keys & pressed_keys):
            return False

        for mod_group in self.modifier_groups:
            if not (mod_group & pressed_keys):
                return False

        return True


class KeyListener:
    """Monitors evdev keyboard input devices and triggers callbacks when shortcut is pressed or released."""

    def __init__(
        self,
        shortcut_str: str,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
        device_path: Optional[str] = None,
        device_name: Optional[str] = None,
        grab: bool = False,
    ):
        self.shortcut = ShortcutSpec(shortcut_str)
        self.on_press = on_press
        self.on_release = on_release
        self.device_path = device_path
        self.device_name = device_name
        self.grab = grab

        self.pressed_keys: Set[int] = set()
        self.is_active: bool = False
        self.monitored_devices: Dict[str, InputDevice] = {}
        self.device_tasks: Dict[str, asyncio.Task] = {}
        self.udev_task: Optional[asyncio.Task] = None
        self.running: bool = False

    def is_keyboard_device(self, dev: InputDevice) -> bool:
        """Check if an evdev device is a keyboard/footswitch capable of sending keys."""
        if self.device_path and dev.path != self.device_path:
            return False

        if self.device_name and self.device_name.lower() not in dev.name.lower():
            return False

        capabilities = dev.capabilities()
        if ecodes.EV_KEY not in capabilities:
            return False

        keys = capabilities[ecodes.EV_KEY]
        # Must support at least KEY_SPACE or KEY_A or similar keys
        return len(keys) > 0

    async def start(self) -> None:
        """Start monitoring existing input devices and setup udev hotplug monitoring."""
        self.running = True
        logger.info(f"Starting KeyListener for shortcut '{self.shortcut.raw_spec}'")

        # Scan existing devices
        self.scan_and_attach_devices()

        # Start udev hotplug monitoring task
        loop = asyncio.get_running_loop()
        self.udev_task = loop.create_task(self._udev_monitor_loop())

    def scan_and_attach_devices(self) -> None:
        """Scan /dev/input/event* and attach listeners to matching devices."""
        for path in evdev.list_devices():
            if path in self.monitored_devices:
                continue

            try:
                dev = InputDevice(path)
                if self.is_keyboard_device(dev):
                    self._attach_device(dev)
                else:
                    dev.close()
            except Exception as e:
                logger.debug(f"Could not open device {path}: {e}")

    def _attach_device(self, dev: InputDevice) -> None:
        logger.info(f"Attaching input device: {dev.name} ({dev.path})")
        if self.grab:
            try:
                dev.grab()
                logger.info(f"Grabbed device exclusively: {dev.path}")
            except Exception as e:
                logger.warning(f"Failed to grab device {dev.path}: {e}")

        self.monitored_devices[dev.path] = dev
        loop = asyncio.get_running_loop()
        task = loop.create_task(self._read_device_events(dev))
        self.device_tasks[dev.path] = task

    def _detach_device(self, path: str) -> None:
        if path in self.monitored_devices:
            dev = self.monitored_devices.pop(path)
            logger.info(f"Detaching input device: {dev.name} ({dev.path})")
            if self.grab:
                try:
                    dev.ungrab()
                except Exception:
                    pass
            dev.close()

        if path in self.device_tasks:
            task = self.device_tasks.pop(path)
            task.cancel()

    async def _read_device_events(self, dev: InputDevice) -> None:
        """Async reader loop for a single input device."""
        try:
            async for event in dev.async_read_loop():
                if not self.running:
                    break

                if event.type == ecodes.EV_KEY:
                    self._handle_key_event(event.code, event.value)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.warning(f"Error reading from device {dev.path}: {e}")
        finally:
            self._detach_device(dev.path)

    def _handle_key_event(self, code: int, value: int) -> None:
        """Process key press (1), repeat (2), release (0)."""
        if value == 1:  # Key press
            self.pressed_keys.add(code)
        elif value == 0:  # Key release
            self.pressed_keys.discard(code)
        elif value == 2:  # Key repeat
            pass

        currently_active = self.shortcut.is_active(self.pressed_keys)

        if currently_active and not self.is_active:
            self.is_active = True
            logger.debug(f"Shortcut '{self.shortcut.raw_spec}' ACTIVATED")
            try:
                self.on_press()
            except Exception as e:
                logger.error(f"Error in on_press callback: {e}")

        elif not currently_active and self.is_active:
            self.is_active = False
            logger.debug(f"Shortcut '{self.shortcut.raw_spec}' DEACTIVATED")
            try:
                self.on_release()
            except Exception as e:
                logger.error(f"Error in on_release callback: {e}")

    def _setup_udev_monitor(self) -> None:
        """Setup udev netlink monitor for USB input device hotplugging."""
        try:
            self.udev_context = pyudev.Context()
            self.udev_monitor = pyudev.Monitor.from_netlink(self.udev_context)
            self.udev_monitor.filter_by(subsystem="input")
            self.udev_monitor.start()

            loop = asyncio.get_running_loop()
            loop.add_reader(self.udev_monitor.fileno(), self._on_udev_event)
            logger.info("pyudev hotplug monitor started successfully")
        except Exception as e:
            logger.error(f"Failed to setup udev monitor: {e}")

    def _on_udev_event(self) -> None:
        """Callback executed when udev netlink socket has event data."""
        if not self.udev_monitor:
            return
        device = self.udev_monitor.poll(0)
        if device is None:
            return

        dev_node = device.device_node
        if not dev_node or not dev_node.startswith("/dev/input/event"):
            return

        if device.action == "add":
            logger.info(f"Udev event: USB input device added ({dev_node})")
            loop = asyncio.get_running_loop()
            loop.call_later(0.3, self._try_attach_devnode, dev_node)

        elif device.action == "remove":
            if dev_node in self.monitored_devices:
                logger.info(f"Udev event: USB input device removed ({dev_node})")
                self._detach_device(dev_node)

    def _try_attach_devnode(self, dev_node: str) -> None:
        if dev_node in self.monitored_devices or not self.running:
            return
        try:
            dev = InputDevice(dev_node)
            if self.is_keyboard_device(dev):
                self._attach_device(dev)
            else:
                dev.close()
        except Exception as e:
            logger.debug(f"Could not attach device {dev_node}: {e}")

    async def start(self) -> None:
        """Start monitoring existing input devices and setup udev hotplug monitoring."""
        self.running = True
        logger.info(f"Starting KeyListener for shortcut '{self.shortcut.raw_spec}'")

        # Scan existing devices
        self.scan_and_attach_devices()

        # Start udev hotplug monitoring
        self._setup_udev_monitor()

    def stop(self) -> None:
        """Stop monitoring all devices and cancel background tasks."""
        self.running = False
        if hasattr(self, "udev_monitor") and self.udev_monitor:
            try:
                loop = asyncio.get_running_loop()
                loop.remove_reader(self.udev_monitor.fileno())
            except Exception:
                pass

        for path in list(self.monitored_devices.keys()):
            self._detach_device(path)
