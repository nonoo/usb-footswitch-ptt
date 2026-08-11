import tempfile
import unittest
from pathlib import Path
from usb_footswitch_ptt.config import Config


class TestConfig(unittest.TestCase):
    def test_default_config_loading(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = Path(tmpdir) / "config.yaml"
            self.assertFalse(config_file.exists())

            config = Config.load(config_file)
            self.assertTrue(config_file.exists())
            self.assertEqual(config.rigctl_host, "localhost")
            self.assertEqual(config.rigctl_port, 4532)
            self.assertEqual(config.shortcut_keys, "ctrl+shift+alt+space")
            self.assertEqual(config.ptt_on_command, "T 1\n")
            self.assertEqual(config.ptt_off_command, "T 0\n")

    def test_custom_config_parsing(self):
        yaml_content = """
rigctld:
  host: "192.168.1.50"
  port: 4533
  timeout: 5.0
  ptt_on_command: "\\\\set_ptt 1\\n"
  ptt_off_command: "\\\\set_ptt 0\\n"

shortcut:
  keys: "ctrl+alt+space"

device:
  device_path: "/dev/input/event5"
  grab: true

logging:
  level: "DEBUG"
"""
        with tempfile.NamedTemporaryFile("w+", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config_path = Path(f.name)

        try:
            config = Config.load(config_path)
            self.assertEqual(config.rigctl_host, "192.168.1.50")
            self.assertEqual(config.rigctl_port, 4533)
            self.assertEqual(config.shortcut_keys, "ctrl+alt+space")
            self.assertEqual(config.device_path, "/dev/input/event5")
            self.assertTrue(config.device_grab)
            self.assertEqual(config.log_level, "DEBUG")
        finally:
            config_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
