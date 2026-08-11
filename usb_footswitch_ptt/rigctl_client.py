"""TCP socket client for Hamlib rigctld PTT control."""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger("usb-footswitch-ptt.rigctl")


class RigctlClient:
    """Asynchronous client for sending PTT commands to hamlib rigctld."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 4532,
        timeout: float = 2.0,
        ptt_on_cmd: str = "T 1\n",
        ptt_off_cmd: str = "T 0\n",
    ):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.ptt_on_cmd = ptt_on_cmd
        self.ptt_off_cmd = ptt_off_cmd

        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self._lock = asyncio.Lock()

    async def connect(self) -> bool:
        """Establish TCP connection to rigctld."""
        if self.writer is not None:
            return True

        try:
            logger.debug(f"Connecting to rigctld at {self.host}:{self.port}...")
            self.reader, self.writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.timeout,
            )
            logger.info(f"Connected to rigctld at {self.host}:{self.port}")
            return True
        except Exception as e:
            logger.warning(f"Failed to connect to rigctld at {self.host}:{self.port}: {e}")
            self._close_socket()
            return False

    def _close_socket(self) -> None:
        """Cleanly close active socket connection."""
        if self.writer is not None:
            try:
                self.writer.close()
            except Exception:
                pass
            self.writer = None
            self.reader = None

    async def send_command(self, cmd: str) -> Optional[str]:
        """Send command string to rigctld and return response."""
        async with self._lock:
            if not await self.connect():
                return None

            try:
                assert self.writer is not None
                assert self.reader is not None

                cmd_bytes = cmd.encode("utf-8")
                logger.debug(f"Sending to rigctld: {repr(cmd)}")
                self.writer.write(cmd_bytes)
                await asyncio.wait_for(self.writer.drain(), timeout=self.timeout)

                response_bytes = await asyncio.wait_for(
                    self.reader.readline(),
                    timeout=self.timeout,
                )
                response = response_bytes.decode("utf-8", errors="replace").strip()
                logger.debug(f"Received from rigctld: {repr(response)}")
                return response

            except Exception as e:
                logger.warning(f"Error communicating with rigctld ({cmd.strip()}): {e}")
                self._close_socket()
                return None

    async def set_ptt(self, enable: bool) -> bool:
        """Set PTT state (True = ON, False = OFF)."""
        cmd = self.ptt_on_cmd if enable else self.ptt_off_cmd
        state_str = "ON" if enable else "OFF"

        logger.info(f"Setting rigctld PTT -> {state_str}")
        response = await self.send_command(cmd)

        if response is None:
            logger.error(f"Failed to set PTT {state_str}: No response or connection error")
            return False

        if response.startswith("RPRT 0") or response == "0":
            logger.info(f"rigctld PTT {state_str} successful (Response: {response})")
            return True
        else:
            logger.warning(f"rigctld PTT {state_str} reported response: {response}")
            return True
