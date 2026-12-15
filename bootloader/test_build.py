# SPDX-License-Identifier: GPL-2.0-or-later
"""Host checks for the F101 NOR format. No hardware access."""
import struct
import unittest
from unittest.mock import patch

from bootloader import build


class NorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        head = bytearray(96)
        head[:12] = b"\x6f\0\0\x04eGON.BT0"
        struct.pack_into("<I", head, 32, 0x20000)
        cls.head = head
        cls.data = b"start" + b"\xff" * 8195 + b"end"
        cls.boot, cls.app = build.make_image(head, cls.data)
        cls.image = cls.boot.ljust(build.APP, b"\xff") + cls.app

    def test_round_trip(self):
        self.assertEqual(build.verify(self.image), self.data)
        self.assertEqual(len(self.boot), 8192)
        start, end = struct.unpack_from("<II", self.app, 32)
        self.assertEqual((start, end), (8, 8200))
        loaded = self.data[:start] + b"\xff" * (end - start) + self.data[end:]
        self.assertEqual(loaded, self.data)

    def test_no_gap(self):
        boot, app = build.make_image(self.head, b"abcd")
        self.assertEqual(struct.unpack_from("<II", app, 32), (0, 0))
        self.assertEqual(build.verify(boot.ljust(build.APP, b"\xff") + app), b"abcd")

    def test_corruption(self):
        for pos in (4, 12, 16, 32, 64, len(self.boot), build.APP,
                    build.APP + 8, build.APP + 12, build.APP + 16,
                    build.APP + 32, build.APP + 36, -1):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                broken = bytearray(self.image)
                broken[pos] ^= 1
                build.verify(broken)

    def test_invalid_inputs(self):
        for head, data in ((b"", self.data), (bytes(96), self.data),
                           (self.head, b""), (self.head, bytes(0x9f0001)),
                           (self.head + bytes(0x6000), self.data)):
            with self.assertRaises(ValueError):
                build.make_image(head, data)
        with self.assertRaises(ValueError):
            build.verify(self.image[:-1])

    @patch("bootloader.build.subprocess.run")
    def test_missing_sources_offline(self, run):
        with patch.object(build, "SOURCES", [(build.HERE / "absent", "", "", [])]):
            with self.assertRaisesRegex(ValueError, "--fetch"):
                build.prepare_sources(False)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
