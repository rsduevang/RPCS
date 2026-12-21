import unittest
from unittest.mock import patch

import beatbuddy


class FakeMidi:
    def __init__(self, *_):
        self.sent = []
        self.active = True

    def connected(self):
        return self.active

    def send(self, message):
        if not self.active:
            raise OSError("Disconnected")
        self.sent.append(message)

    def close(self):
        self.active = False


class BeatBuddyTest(unittest.TestCase):
    def test_mapped_commands_and_ble_encoding(self):
        self.assertEqual(beatbuddy.song_mapping("{meta: rpcs_beatbuddy 129/4}"), (129, 4))
        self.assertIsNone(beatbuddy.song_mapping("{meta: rpcs_beatbuddy 0/1}"))
        self.assertEqual(beatbuddy.commands("select", 3, (129, 4)), [[0xB2, 0, 1], [0xB2, 32, 0], [0xC2, 3]])
        self.assertEqual(beatbuddy.commands("start", 1), [[0xB0, 114, 1]])
        self.assertEqual(beatbuddy.commands("stop", 1), [[0xB0, 115, 1]])
        self.assertEqual(beatbuddy.commands("fill", 1), [[0xB0, 112, 1]])
        self.assertEqual(beatbuddy.commands("transition", 1, part=2), [[0xB0, 113, 2], [0xB0, 113, 0]])
        packet = beatbuddy.ble_packet([0xB0, 102, 3], 257)
        self.assertEqual(packet, bytes([0x82, 0x81, 0xB0, 102, 3]))
        self.assertEqual(list(beatbuddy.ble_messages(packet)), [[0xB0, 102, 3]])
        self.assertEqual(list(beatbuddy.ble_messages(bytes([0x82, 0x81, 0xFA, 0x82, 0xFC]))), [[0xFA], [0xFC]])

    def test_auto_selection_feedback_and_explicit_retry(self):
        for kind in ("wired", "bluetooth"):
            with self.subTest(kind=kind), patch.object(beatbuddy, "Wired", FakeMidi), patch.object(beatbuddy, "Bluetooth", FakeMidi):
                controller = beatbuddy.Controller()
                config = {"kind": kind, "output": "Test MIDI", "channel": 1, "auto": True}
                controller.connect(config, "initial")
                controller.sync("initial", (1, 1))
                self.assertEqual(controller.transport.sent, [])
                controller.sync("next", (3, 5))
                self.assertEqual(controller.transport.sent, beatbuddy.commands("select", 1, (3, 5)))
                self.assertFalse(controller.status()["last"]["confirmed"])
                for message in controller.transport.sent:
                    controller.receive(message)
                self.assertTrue(controller.status()["last"]["confirmed"])
                controller.send("start")
                controller.receive([0xFA])
                self.assertTrue(controller.status()["last"]["confirmed"])
                controller.sync("third", (1, 1))
                self.assertEqual(controller.transport.sent[-1], [0xB0, 114, 1])
                controller.send("stop")
                controller.receive([0xFC])
                controller.transport.active = False
                with self.assertRaises(ValueError):
                    controller.send("fill")
                controller.connect(config, "third")
                self.assertEqual(controller.transport.sent, [])
                controller.send("retry")
                self.assertEqual(controller.transport.sent, [[0xB0, 112, 1]])
                controller.disconnect()
