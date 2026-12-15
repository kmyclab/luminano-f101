"""Validate a LumiNano F101 build and optionally run it in PSRAM via USB FEL."""
# SPDX-License-Identifier: Apache-2.0

import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

from elftools.elf.elffile import ELFFile
from elftools.elf.constants import SH_FLAGS


BASE = 0x40000000
SIZE = 16 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pinmux(node):
    group = node.props["pinctrl-0"].to_node()
    return [cell for child in group.nodes.values() for cell in child.props["pinmux"].to_nums()]


def check_d101(tree):
    nodes = tree.label2node
    display = nodes["display"]
    panel = nodes["d101_panel"]
    backlight = nodes["d101_backlight"]
    endpoint = nodes["dsi0"].nodes["ports"].nodes["port@1"].nodes["endpoint@0"]
    require(tree.get_node("/chosen").props["zephyr,display"].to_path() is display and
            endpoint.props["remote-endpoint"].to_node() is panel, "Wrong DSI route")
    mbus = nodes["mbus"]
    cpu = mbus.nodes["cpu@27"].props
    de = mbus.nodes["display-engine@10"].props
    require(mbus.props["status"].to_string() == "okay" and cpu["reg"].to_num() == 39
            and cpu["bandwidth-limit-mbps"].to_num() == 350 and de["reg"].to_num() == 16
            and de["priority"].to_num() == 3, "Unexpected D101 A1 memory bus arbitration")
    for node in (display, panel):
        require([node.props[k].to_num() for k in ("width", "height")] == [800, 1280],
                "Expected 800x1280")
    require(panel.props["data-lanes"].to_nums() == [0, 1, 2, 3] and
            panel.props["mipi-dsi-format"].to_string() == "rgb888" and
            panel.props["mode-flags"].to_num() == 13, "Unexpected DSI mode")
    timing = panel.nodes["display-timings"].props
    keys = ("clock-frequency", "hsync-len", "hback-porch", "hfront-porch",
            "vsync-len", "vback-porch", "vfront-porch")
    require([timing[k].to_num() for k in keys] == [71000000, 8, 48, 52, 6, 16, 15],
            "Unexpected 31C display timing")
    # PD12..21, PD22: port D starts at 3 * 32. Function 4 selects DSI and PWM.
    require(pinmux(nodes["dsi0"]) == [(pin << 4) | 4 for pin in range(108, 118)] and
            pinmux(nodes["pwm"]) == [0x764], "Unexpected DSI or PWM pinmux")
    pwm_id, channel, period, flags = struct.unpack(">IIII", backlight.props["pwms"].value)
    require(panel.props["backlight"].to_node() is backlight and
            tree.phandle2node[pwm_id] is nodes["pwm"] and (channel, period, flags) == (2, 40000, 0)
            and backlight.props["default-level"].to_num() == 128
            and backlight.props["max-level"].to_num() == 255, "Unexpected backlight settings")
    require(panel.props["power-on-sequence"].to_nums() ==
            [2, 0, 105, 1, 0, 20, 2, 1, 105, 1, 0, 150], "Unexpected PD9 reset sequence")
    # Digest of 194 four-lane DCS commands, including the sleep-out/display-on waits.
    digest = hashlib.sha256(panel.props["init-sequence"].value).hexdigest()
    require(digest == "250d9fd0c20500ddd081183e3e768c298d6fda14ee2675ef2a8cb5123213d9f9",
            "Unexpected ILI9881C four-lane initialization table")


def check_touch(tree):
    nodes = tree.label2node
    controller = nodes["t101_touch"]
    bus = nodes["i2c1"]
    require(controller.parent is bus and controller.props["reg"].to_num() == 0x5d
            and controller.props["compatible"].to_string() == "goodix,gt9271",
            "Expected GT9271 on I2C1 at 0x5d")
    require(tree.get_node("/chosen").props["zephyr,touch"].to_path() is controller and
            nodes["t101_pointer"].props["input"].to_node() is controller,
            "Unexpected LVGL input route")
    require(pinmux(bus) == [0x604, 0x614] and bus.props["clock-frequency"].to_num() == 400000,
            "Expected I2C1 on PD0 and PD1 at 400 kHz")
    for prop, expected in (("irq-gpios", 2), ("reset-gpios", 3)):
        port, pin, flags = struct.unpack(">III", controller.props[prop].value)
        require(tree.phandle2node[port] is nodes["gpiod"] and (pin, flags) == (expected, 1),
                f"Unexpected GT9271 {prop}")
    props = controller.props
    require([props[k].to_num() for k in ("screen-width", "screen-height")] == [1280, 800]
            and "swapped-x-y" in props and "inverted-y" in props and "inverted-x" not in props,
            "Unexpected touch orientation")


def check_board(folder, shield=None, demo=None):
    zephyr = Path(os.environ.get("ZEPHYR_BASE") or Path(__file__).resolve().parents[2] / ".deps/zephyr")
    sys.path.insert(0, str(zephyr / "scripts/dts/python-devicetree/src"))
    from devicetree import dtlib

    tree = dtlib.DT(str(folder / "zephyr.dts"))
    nodes = tree.label2node
    require("kmyc,luminano-f101" in tree.root.props["compatible"].to_strings(), "Wrong board")
    gpio, pin, flags = struct.unpack(">III", tree.get_node("led0").props["gpios"].value)
    require(tree.phandle2node[gpio] is nodes["gpiod"] and (pin, flags) == (6, 0),
            "Expected led0 on active-high PD6")
    chosen = tree.get_node("/chosen").props
    uart = chosen["zephyr,console"].to_path()
    require(uart is nodes["uart1"] and uart.props["current-speed"].to_num() == 115200,
            "Expected UART1 at 115200")
    # ALLWINNER_PINMUX(bank B, pin 0/1, function 4).
    require(pinmux(uart) == [0x204, 0x214], "Unexpected console pinmux")
    for name in ("uart1", "gpiod"):
        require(nodes[name].props["status"].to_string() == "okay", f"{name} is off")
    require(nodes["uart4"].props["status"].to_string() == "disabled", "Unexpected active UART4")
    require(shield in (None, "kmyc_d101_a1"), "Unknown shield")
    expected = "okay" if shield else "disabled"
    for name in ("display", "dsi0", "dphy0", "tcon_top0", "tcon_lcd0", "de0", "pwm"):
        require(nodes[name].props["status"].to_string() == expected, f"Unexpected status of {name}")
    if shield:
        check_d101(tree)
    require(demo in (None, "widgets", "benchmark"), "Unknown LVGL demo")
    require(nodes["i2c1"].props["status"].to_string() == ("okay" if demo else "disabled"),
            "Unexpected I2C1 status")
    if demo:
        require(shield == "kmyc_d101_a1", "LVGL demo requires the D101 A1 shield")
        check_touch(tree)
        config = set((folder / ".config").read_text(encoding="utf-8").splitlines())
        for key in ("INPUT_GT9271", "LV_Z_POINTER_INPUT", "LV_COLOR_DEPTH_16",
                    "LUMINANO_LVGL_PAGE_FLIP", "LV_Z_DEMO_" + demo.upper()):
            require(f"CONFIG_{key}=y" in config, f"Missing CONFIG_{key}")
        require({"CONFIG_LV_Z_VDB_SIZE=100", "CONFIG_LV_Z_BITS_PER_PIXEL=16",
                 "CONFIG_LV_Z_VDB_ALIGN=64"} <= config, "Expected full-screen RGB565 buffer")
    ram = chosen["zephyr,sram"].to_path()
    require(ram.props["reg"].to_nums() == [BASE, SIZE], "Expected 16 MiB F101S3 PSRAM")


def check_image(folder):
    data = (folder / "zephyr.bin").read_bytes()
    require(0 < len(data) <= SIZE, "Invalid binary size")
    with (folder / "zephyr.elf").open("rb") as stream:
        elf = ELFFile(stream)
        require(elf.elfclass == 32 and elf.little_endian and elf["e_machine"] == "EM_RISCV",
                "Expected a little-endian RV32 ELF")
        require(elf["e_entry"] == BASE, "Expected a RAM image starting at 0x40000000")
        # Zephyr runs objcopy --gap-fill 0xFF. ELF program segments can contain
        # zero padding between sections, so compare the actual loadable sections.
        expected = bytearray(b"\xff" * len(data))
        end = 0
        for segment in elf.iter_segments(type="PT_LOAD"):
            offset = segment["p_paddr"] - BASE
            require(segment["p_flags"] & 3 != 3, "Writable executable segment")
            require(0 <= offset and offset + segment["p_memsz"] <= SIZE, "Segment outside PSRAM")
            require(segment["p_vaddr"] == segment["p_paddr"], "Expected identity-mapped PSRAM")
        for section in elf.iter_sections():
            if section["sh_type"] == "SHT_NOBITS" or not section["sh_flags"] & SH_FLAGS.SHF_ALLOC:
                continue
            offset = section["sh_addr"] - BASE
            limit = offset + section["sh_size"]
            require(0 <= offset <= limit <= len(data), f"Bad section range: {section.name}")
            expected[offset:limit] = section.data()
            end = max(end, limit)
        require(end == len(data) and expected == data, "ELF and binary disagree")
    return data


def command(exe, *args):
    result = subprocess.run([exe, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace", timeout=60)
    out = result.stdout.strip()
    if result.returncode or re.search(r"error|failed|usage:|unsupported|not found", out, re.I):
        raise RuntimeError(f"xfel {args[0]} failed: {out or result.returncode}")
    return out


def run_image(data, xfel, helper=None):
    def fel(*args):
        return command(xfel, *args)

    version = fel("version")
    require(re.search(r"ID=0x00193700\(F101\)", version, re.I), f"Expected F101: {version}")
    print(version)
    if helper:
        require(0 < helper.stat().st_size <= 0x8000, "Unexpected SRAM helper size")
        fel("write", "0x20000", helper)
        fel("exec", "0x20000")
    else:
        # xfel v1.4.0 has a dedicated 16 MiB F101-S3 initialization payload.
        fel("ddr", "f101-s3")
    address = hex(BASE)
    with tempfile.TemporaryDirectory() as temp:
        image = Path(temp) / "image.bin"
        image.write_bytes(data)
        readback = Path(temp) / "readback.bin"
        fel("write", address, image)
        fel("read", address, str(len(data)), readback)
        require(readback.read_bytes() == data, "PSRAM readback failed. Execution cancelled.")
    print("PSRAM readback verified. Starting firmware.")
    fel("exec", address)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Zephyr output directory containing zephyr.elf")
    parser.add_argument("--run", action="store_true", help="Load and execute on a connected F101S3")
    parser.add_argument("--shield", choices=["kmyc_d101_a1"], help="Expected display shield")
    parser.add_argument("--demo", choices=["widgets", "benchmark"], help="LVGL demo with GT9271")
    parser.add_argument("--xfel", default="xfel")
    parser.add_argument("--helper", type=Path, help="Optional trusted S3 SyterKit eFEX helper")
    args = parser.parse_args()
    check_board(args.folder, args.shield, args.demo)
    if args.demo:
        print(f"LVGL {args.demo}, GT9271 on I2C1, INT PD2, reset PD3")
    if args.shield:
        print("D101 A1: 800x1280, 4-lane RGB888, reset PD9, backlight PD22")
    data = check_image(args.folder)
    print(f"PD6 active high, UART1 PB0/PB1, RV32 @ {BASE:#x}, {len(data)} bytes")
    print(f"SHA256 {hashlib.sha256(data).hexdigest()}")
    if args.run:
        run_image(data, args.xfel, args.helper)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        sys.exit(str(exc))
