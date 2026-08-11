import asyncio
import unittest
from usb_footswitch_ptt.rigctl_client import RigctlClient


class TestRigctlClient(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Start a dummy TCP server simulating rigctld
        self.received_commands = []

        async def handle_client(reader, writer):
            while True:
                line = await reader.readline()
                if not line:
                    break
                cmd = line.decode("utf-8")
                self.received_commands.append(cmd)
                if cmd.strip() in ("T 1", "T 0"):
                    writer.write(b"RPRT 0\n")
                    await writer.drain()

        self.server = await asyncio.start_server(handle_client, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    async def test_ptt_on_off(self):
        client = RigctlClient(host="127.0.0.1", port=self.port, timeout=1.0)
        try:
            res_on = await client.set_ptt(True)
            self.assertTrue(res_on)

            res_off = await client.set_ptt(False)
            self.assertTrue(res_off)

            self.assertEqual(self.received_commands, ["T 1\n", "T 0\n"])
        finally:
            client._close_socket()


if __name__ == "__main__":
    unittest.main()
