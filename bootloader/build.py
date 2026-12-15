# SPDX-License-Identifier: GPL-2.0-or-later
"""Build, check and package the LumiNano F101S3 SPI boot and FEL probe images."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SK = ROOT / ".deps/syterkit"
XF = ROOT / ".deps/xfel-src"
SPI = XF / "payloads/f101/spi"
OUT = ROOT / "firmware/build/nor-widgets"
ZEPHYR = ROOT / "firmware/build/widgets/zephyr"
APP = 0x200000
STAMP = 0x5F0A6C39
SOURCES = (
    (SK, "https://github.com/YuzukiHD/SyterKit.git",
     "57ceca30962ef992aa756bdbfab378920fa80b55",
     ["arch/riscv", "boards/yuzukineko", "drivers/clk", "drivers/psram",
      "dts/include", "include"]),
    (XF, "https://github.com/xboot/xfel.git",
     "96788a00167fe59d4fdfde97cbcd9a8af4e5dd3f", ["payloads/f101/spi"]),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compiler():
    if os.environ.get("CROSS_COMPILE"):
        return os.environ["CROSS_COMPILE"]
    exe = shutil.which("riscv32-esp-elf-gcc")
    if not exe:
        candidates = sorted(Path("C:/Espressif/tools/riscv32-esp-elf").glob(
            "*/riscv32-esp-elf/bin/riscv32-esp-elf-gcc.exe"))
        require(candidates, "Install the RV32 toolchain or set CROSS_COMPILE.")
        exe = str(candidates[-1])
    return exe.removesuffix(".exe").removesuffix("gcc")


def prepare_sources(fetch):
    for path, url, revision, paths in SOURCES:
        if fetch and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                checkout = Path(temp) / "src"
                subprocess.run(["git", "init", "-q", checkout], check=True)
                git = ["git", "-C", checkout, "-c", "core.longpaths=true"]
                subprocess.run(git + ["remote", "add", "origin", url], check=True)
                subprocess.run(git + ["sparse-checkout", "set", "--cone", *paths], check=True)
                subprocess.run(git + ["fetch", "--depth=1", "--filter=blob:none",
                                      "origin", revision], check=True)
                subprocess.run(git + ["checkout", "--detach", revision], check=True)
                checkout.rename(path)
        require((path / ".git").exists(), f"Missing {path.name}. Run build.py --fetch.")
        git = ["git", "-C", path]
        head = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True)
        require(head.strip() == revision, f"Wrong source revision at {path}")
        require(not subprocess.check_output(git + ["status", "--porcelain"]),
                f"Local changes in {path}. Review before packaging.")


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    cross = compiler()
    gcc = [cross + "gcc", "-march=rv32imac_zicsr_zifencei", "-mabi=ilp32", "-Os",
           "-mstrict-align", "-ffreestanding", "-fno-builtin", "-fno-common",
           "-fno-stack-protector", "-ffunction-sections", "-fdata-sections",
           "-nostdinc", "-nostdlib", "-msmall-data-limit=0", "-mno-relax"]
    flags = ["-I" + str(SK / d) for d in
             ("include", "arch/riscv/include", "arch/riscv/cpu", "dts/include")]
    flags.extend(["-DCONFIG_ARCH_RISCV32=1", "-DCONFIG_ARCH_CPU_C907=1",
                  "-DCONFIG_SOC_SUN252IW2=1", "-DCONFIG_DRIVER_PSRAM=1"])
    linker = OUT / "boot.ld"
    subprocess.run(gcc + ["-E", "-P", "-x", "c", "-DSPL_TEXT_BASE=0x20000",
                          "-DSPL_MAX_SIZE=0x6f00", SK / "arch/riscv/syterkit.lds.S",
                          "-o", linker], check=True)

    def obj(src, name, options=flags):
        dest = OUT / (name + ".o")
        lang = ["-std=gnu11"] if src.suffix == ".c" else []
        subprocess.run(gcc + lang + options + ["-c", src, "-o", dest], check=True)
        return dest

    common = [
        obj(SK / "drivers/clk/clk-sun252iw2.c", "clock"),
        obj(SK / "drivers/psram/psram-sun252iw2.c", "psram"),
        obj(SK / "arch/riscv/timer.c", "timer"),
        obj(HERE / "nor.c", "nor", ["-I" + str(SPI / d) for d in ("include", "source")])
    ]
    for probe, name in [(False, "boot"), (True, "probe")]:
        if probe:
            extra = [obj(SK / "arch/riscv/cpu/c907/efex.S", "efex")]
        else:
            extra = [obj(SK / "boards/yuzukineko/head.c", "header"),
                     obj(HERE / "start.S", "start")]
        extra.append(obj(HERE / "loader.c", name, flags + (["-DFEL_PROBE"] if probe else [])))
        elf = OUT / (name + ".elf")
        subprocess.run(gcc + ["-Wl,--gc-sections,--build-id=none", "-T", linker,
                              *common, *extra, "-o", elf], check=True)
        table = subprocess.check_output([cross + "nm", elf], text=True)
        addr = int(re.search(r"^([0-9a-f]+) T _start$", table, re.M)[1], 16)
        require(addr == (0x20000 if probe else 0x20040), "Incorrect entry point")
        subprocess.run([cross + "objcopy", "-O", "binary", elf, OUT / (name + ".bin")],
                       check=True)


def make_image(boot, data):
    require(len(boot) >= 64, "Truncated bootloader")
    blob = bytearray(boot)
    require(blob[:12] == b"\x6f\x00\x00\x04eGON.BT0", "Bad BootROM jump or magic")
    require(struct.unpack_from("<I", blob, 32)[0] == 0x20000, "Bad SRAM base")
    blob.extend(bytes(-len(blob) % 8192))
    require(len(blob) <= 0x6000, "SPL too large")
    struct.pack_into("<II", blob, 12, STAMP, len(blob))
    words = struct.unpack(f"<{len(blob)//4}I", blob)
    struct.pack_into("<I", blob, 12, sum(words) & 0xffffffff)
    require(0 < len(data) <= 0x9f0000, "Widgets must fit in the FARD app slot")
    gap = max(re.finditer(b"\xff{4096,}", data), key=lambda m: m.end()-m.start(), default=None)
    start, end = ((gap.start()+3) & ~3, gap.end() & ~3) if gap else (0, 0)
    crc = zlib.crc32(data)
    header = struct.pack("<10I", 0x44524146, 2, 0x40000000, len(data), crc,
                         0, 0, 0, start, end).ljust(4096, b"\xff")
    return bytes(blob), header + data


def verify(image):
    require(APP + 4096 < len(image) <= APP + 4096 + 0x9f0000, "Bad NOR size")
    require(image[:12] == b"\x6f\x00\x00\x04eGON.BT0", "Bad BootROM jump or magic")
    checksum, size = struct.unpack_from("<II", image, 12)
    require(0 < size <= 0x6000 and size % 8192 == 0, "Bad loader size")
    words = struct.unpack_from(f"<{size//4}I", image)
    require(words[8] == 0x20000 and (sum(words) - checksum + STAMP) & 0xffffffff == checksum,
            "Bad boot checksum or address")
    require(image[size:APP] == b"\xff" * (APP - size), "Unexpected data before application")
    magic, version, addr, length, crc, x, y, z, start, end = struct.unpack_from("<10I", image, APP)
    data = image[APP + 4096:]
    require((magic, version, addr, length, x, y, z) ==
            (0x44524146, 2, 0x40000000, len(data), 0, 0, 0), "Bad application header")
    require(start <= end <= length and (start | end) % 4 == 0 and
            data[start:end] == b"\xff" * (end - start), "Invalid erased span")
    require(zlib.crc32(data) == crc, "Bad application CRC32")
    return data


def pack():
    data = (ZEPHYR / "zephyr.bin").read_bytes()
    boot, app = make_image((OUT / "boot.bin").read_bytes(), data)
    image = boot.ljust(APP, b"\xff") + app
    require(verify(image) == data, "Packaged image mismatch")
    (OUT / "boot-spi.bin").write_bytes(boot)
    (OUT / "app.img").write_bytes(app)
    (OUT / "widgets-nor.img").write_bytes(image)
    for name in ("boot-spi.bin", "probe.bin", "app.img", "widgets-nor.img"):
        content = (OUT / name).read_bytes()
        print(name, len(content), hashlib.sha256(content).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Fetch missing pinned sources")
    args = parser.parse_args()
    subprocess.run([sys.executable, ROOT / "firmware/tools/ram.py", ZEPHYR,
                    "--shield", "kmyc_d101_a1", "--demo", "widgets"], check=True)
    prepare_sources(args.fetch)
    build()
    pack()
