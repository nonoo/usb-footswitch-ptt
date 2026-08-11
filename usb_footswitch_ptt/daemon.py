"""Main daemon runner orchestrating configuration, key listening, and rigctld PTT control."""

import asyncio
import logging
import signal
import sys
from typing import Optional
from .config import Config
from .key_listener import KeyListener
from .rigctl_client import RigctlClient

logger = logging.getLogger("usb-footswitch-ptt.daemon")


class PttDaemon:
    """System daemon managing key shortcut listener and rigctld PTT state."""

    def __init__(self, config: Config, test_mode: bool = False):
        self.config = config
        self.test_mode = test_mode

        self.rigctl = RigctlClient(
            host=config.rigctl_host,
            port=config.rigctl_port,
            timeout=config.rigctl_timeout,
            ptt_on_cmd=config.ptt_on_command,
            ptt_off_cmd=config.ptt_off_command,
        )

        self.key_listener = KeyListener(
            shortcut_str=config.shortcut_keys,
            on_press=self._handle_press,
            on_release=self._handle_release,
            device_path=config.device_path,
            device_name=config.device_name,
            grab=config.device_grab,
        )

        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self._ptt_state: bool = False
        self._stop_event = asyncio.Event()

    def _handle_press(self) -> None:
        """Callback invoked when shortcut combination is pressed."""
        self._ptt_state = True
        print("[PTT ACTIVE - KEY PRESSED]", flush=True)
        logger.info(f"Shortcut '{self.config.shortcut_keys}' PRESSED -> Triggering PTT ON")

        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.rigctl.set_ptt(True), self.loop)

    def _handle_release(self) -> None:
        """Callback invoked when shortcut combination is released."""
        self._ptt_state = False
        print("[PTT INACTIVE - KEY RELEASED]", flush=True)
        logger.info(f"Shortcut '{self.config.shortcut_keys}' RELEASED -> Triggering PTT OFF")

        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.rigctl.set_ptt(False), self.loop)

    async def run(self) -> None:
        """Run the daemon event loop."""
        self.loop = asyncio.get_running_loop()

        # Register signal handlers for clean exit
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                self.loop.add_signal_handler(sig, self.stop)
            except NotImplementedError:
                pass

        logger.info("=" * 60)
        logger.info("usb-footswitch-ptt daemon starting up")
        logger.info(f"Configured shortcut: '{self.config.shortcut_keys}'")
        logger.info(f"Target rigctld: {self.config.rigctl_host}:{self.config.rigctl_port}")
        logger.info("=" * 60)

        # Initial connection check to rigctld
        connected = await self.rigctl.connect()
        if not connected:
            logger.warning("Could not connect to rigctld initially; will reconnect on PTT trigger")

        # Start key listener
        await self.key_listener.start()

        print(
            f"Daemon running. Listening for '{self.config.shortcut_keys}'... (Press Ctrl+C to stop)",
            flush=True,
        )

        try:
            await self._stop_event.wait()
        finally:
            await self._cleanup()

    def stop(self) -> None:
        """Signal the daemon to stop."""
        logger.info("Stop signal received, shutting down daemon...")
        self._stop_event.set()

    async def _cleanup(self) -> None:
        """Ensure PTT OFF is sent and resources closed on exit."""
        logger.info("Cleaning up daemon resources...")
        self.key_listener.stop()

        # If transmitter was left ON, send emergency PTT OFF
        if self._ptt_state:
            logger.warning("Daemon stopping while PTT was ON -> sending PTT OFF command")
            await self.rigctl.set_ptt(False)

        self.rigctl._close_socket()
        logger.info("usb-footswitch-ptt daemon stopped cleanly")
