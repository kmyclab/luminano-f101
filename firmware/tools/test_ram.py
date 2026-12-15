# SPDX-License-Identifier: Apache-2.0
"""Offline tests of the FEL command sequence. No USB device is opened."""

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ram


BUILD = Path(__file__).resolve().parents[1] / "build/heartbeat/zephyr"
COLORBARS = BUILD.parents[1] / "colorbars/zephyr"
WIDGETS = BUILD.parents[1] / "widgets/zephyr"
BENCHMARK = BUILD.parents[1] / "benchmark/zephyr"


@unittest.skipUnless((WIDGETS / "zephyr.elf").is_file(), "Build widgets for LVGL checks")
class TestLvgl(unittest.TestCase):
    def test_widgets_with_gt9271(self):
        ram.check_board(WIDGETS, "kmyc_d101_a1", "widgets")
        self.assertEqual(ram.check_image(WIDGETS), (WIDGETS / "zephyr.bin").read_bytes())

    def test_touch_requires_explicit_selection(self):
        with self.assertRaisesRegex(ValueError, "I2C1"):
            ram.check_board(WIDGETS, "kmyc_d101_a1")

    def test_cannot_swap_demos(self):
        with self.assertRaisesRegex(ValueError, "DEMO_BENCHMARK"):
            ram.check_board(WIDGETS, "kmyc_d101_a1", "benchmark")

    def test_incomplete_frame_buffer(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            shutil.copyfile(WIDGETS / "zephyr.dts", folder / "zephyr.dts")
            config = (WIDGETS / ".config").read_text(encoding="utf-8")
            (folder / ".config").write_text(
                config.replace("CONFIG_LV_Z_VDB_SIZE=100", "CONFIG_LV_Z_VDB_SIZE=10"),
                encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "full-screen"):
                ram.check_board(folder, "kmyc_d101_a1", "widgets")

    @unittest.skipUnless((BENCHMARK / "zephyr.elf").is_file(), "Build benchmark first")
    def test_benchmark(self):
        ram.check_board(BENCHMARK, "kmyc_d101_a1", "benchmark")
        self.assertEqual(ram.check_image(BENCHMARK), (BENCHMARK / "zephyr.bin").read_bytes())


@unittest.skipUnless((COLORBARS / "zephyr.dts").is_file(), "Build colorbars for shield checks")
class TestDisplay(unittest.TestCase):
    def test_panel(self):
        ram.check_board(COLORBARS, "kmyc_d101_a1")

    def test_display_requires_explicit_selection(self):
        with self.assertRaisesRegex(ValueError, "Unexpected status"):
            ram.check_board(COLORBARS)

    def test_unlimited_cpu_bandwidth(self):
        dts = (COLORBARS / "zephyr.dts").read_text(encoding="utf-8")
        limit = "bandwidth-limit-mbps = < 0x15e >;"
        self.assertIn(limit, dts)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "zephyr.dts").write_text(
                dts.replace(limit, "bandwidth-limit-mbps = < 0 >;"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "memory bus arbitration"):
                ram.check_board(folder, "kmyc_d101_a1")

    def test_wrong_init_table(self):
        dts = (COLORBARS / "zephyr.dts").read_text(encoding="utf-8")
        before, separator, commands = dts.partition("init-sequence = <")
        self.assertIn("0x98", commands)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "zephyr.dts").write_text(
                before + separator + commands.replace("0x98", "0x99", 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "initialization table"):
                ram.check_board(folder, "kmyc_d101_a1")


@unittest.skipUnless((BUILD / "zephyr.elf").is_file(), "Build heartbeat for image checks")
class TestImage(unittest.TestCase):
    def test_image(self):
        ram.check_board(BUILD)
        self.assertEqual(ram.check_image(BUILD), (BUILD / "zephyr.bin").read_bytes())

    def test_modified_binary(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            shutil.copyfile(BUILD / "zephyr.elf", folder / "zephyr.elf")
            data = bytearray((BUILD / "zephyr.bin").read_bytes())
            data[0] ^= 1
            (folder / "zephyr.bin").write_bytes(data)
            with self.assertRaisesRegex(ValueError, "ELF and binary disagree"):
                ram.check_image(folder)


class TestRam(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.calls = []
        self.version = "AWUSBFEX ID=0x00193700(F101)"
        self.payload = b"test data"
        self.readback = self.payload
        mock = patch.object(ram, "command", side_effect=self.fake_xfel)
        mock.start()
        self.addCleanup(mock.stop)

    def fake_xfel(self, exe, op, *args):
        self.assertEqual(exe, "xfel")
        self.calls.append((op, *args))
        if op == "version":
            return self.version
        if op == "write":
            self.assertEqual(args[1].read_bytes(), self.payload)
        if op == "read":
            Path(args[2]).write_bytes(self.readback)
        return ""

    def test_no_flash_access(self):
        ram.run_image(self.payload, "xfel")
        self.assertEqual([call[0] for call in self.calls],
                         ["version", "ddr", "write", "read", "exec"])
        self.assertEqual(self.calls[1], ("ddr", "f101-s3"))
        self.assertEqual(self.calls[2][1], "0x40000000")
        self.assertEqual(self.calls[3][1:3], ("0x40000000", str(len(self.payload))))
        self.assertEqual(self.calls[4], ("exec", "0x40000000"))

    def test_wrong_chip(self):
        self.version = "AWUSBFEX ID=0x00000000(unknown)"
        with self.assertRaisesRegex(ValueError, "Expected F101"):
            ram.run_image(self.payload, "xfel")
        self.assertEqual(self.calls, [("version",)])

    def test_bad_readback(self):
        self.readback = b"bad bytes"
        with self.assertRaisesRegex(ValueError, "readback"):
            ram.run_image(self.payload, "xfel")
        self.assertNotIn("exec", [call[0] for call in self.calls])


class TestCommand(unittest.TestCase):
    @patch("ram.subprocess.run")
    def test_xfel_zero_exit_with_error(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "ERROR: No FEL device found!")
        with self.assertRaisesRegex(RuntimeError, "No FEL device"):
            ram.command("xfel", "version")


if __name__ == "__main__":
    unittest.main()
