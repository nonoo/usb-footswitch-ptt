import unittest
from evdev import ecodes
from usb_footswitch_ptt.key_listener import ShortcutSpec, list_input_devices


class TestShortcutSpec(unittest.TestCase):
    def test_default_shortcut_parsing(self):
        spec = ShortcutSpec("ctrl+shift+alt+space")
        self.assertEqual(len(spec.modifier_groups), 3)
        self.assertIn(ecodes.KEY_SPACE, spec.trigger_keys)

        # Pressed: Left Ctrl, Left Shift, Left Alt, Space
        pressed = {
            ecodes.KEY_LEFTCTRL,
            ecodes.KEY_LEFTSHIFT,
            ecodes.KEY_LEFTALT,
            ecodes.KEY_SPACE,
        }
        self.assertTrue(spec.is_active(pressed))

        # Right Ctrl, Right Shift, Right Alt, Space should also be active
        pressed_right = {
            ecodes.KEY_RIGHTCTRL,
            ecodes.KEY_RIGHTSHIFT,
            ecodes.KEY_RIGHTALT,
            ecodes.KEY_SPACE,
        }
        self.assertTrue(spec.is_active(pressed_right))

    def test_missing_modifier(self):
        spec = ShortcutSpec("ctrl+shift+alt+space")
        # Missing Shift
        pressed = {
            ecodes.KEY_LEFTCTRL,
            ecodes.KEY_LEFTALT,
            ecodes.KEY_SPACE,
        }
        self.assertFalse(spec.is_active(pressed))

    def test_single_key_shortcut(self):
        spec = ShortcutSpec("f12")
        self.assertEqual(len(spec.modifier_groups), 0)
        self.assertIn(ecodes.KEY_F12, spec.trigger_keys)
        self.assertTrue(spec.is_active({ecodes.KEY_F12}))
        self.assertFalse(spec.is_active({ecodes.KEY_F11}))

    def test_list_input_devices(self):
        devices = list_input_devices()
        self.assertIsInstance(devices, list)
        for dev in devices:
            self.assertEqual(len(dev), 3)
            self.assertTrue(dev[0].startswith("/dev/input/event"))
            self.assertIsInstance(dev[1], str)
            self.assertIsInstance(dev[2], bool)


if __name__ == "__main__":
    unittest.main()
