# 许可和来源

仓库中各组件独立标注许可。请按对应文件的 SPDX 标记和许可正文使用。

| 范围 | 来源与许可 |
| --- | --- |
| `firmware/` 内标注 Apache-2.0 的板级支持、驱动、示例及工具 | KMYC Lab，[Apache License 2.0](firmware/LICENSE) |
| [D101 A1 初始化表](firmware/boards/shields/kmyc_d101_a1/ili9881c-4lane.dtsi) | CC10128007-31C 的 ILI9881C 四通道寄存器数据及延时。原始数据未标注单独许可，本仓库未对该数据另行授权。 |
| `bootloader/` 内本项目的加载器及构建、测试代码 | GPL-2.0-or-later，见文件头和 [GPL v2 正文](bootloader/LICENSE-SyterKit) |
| 启动程序所用的时钟、PSRAM、定时器、eGON 头、链接脚本和 eFEX 入口 | [SyterKit 固定版本](https://github.com/YuzukiHD/SyterKit/tree/57ceca30962ef992aa756bdbfab378920fa80b55)，[GPL v2](bootloader/LICENSE-SyterKit)，具体版本以各源文件为准 |
| 启动程序使用的 F101 SPI0 传输实现 | [xfel 的 sys-spi.c](https://github.com/xboot/xfel/blob/96788a00167fe59d4fdfde97cbcd9a8af4e5dd3f/payloads/f101/spi/source/sys-spi.c)，[MIT](bootloader/LICENSE-xfel) |

## 构建时获取的依赖

- [west 清单](firmware/west.yml) 固定了 [Zephyr F101 移植](https://github.com/YuzukiHD/zephyr/tree/42bf766fab8ed26927ef0965989dfe680af66157) 和 [LVGL](https://github.com/zephyrproject-rtos/lvgl/tree/b03edc8e6282a963cd312cd0b409eb5ce263ea75) 的提交。Widgets、Benchmark 直接使用这两份源码中的示例。
- [启动程序构建脚本](bootloader/build.py) 记录了源代码版本。主机通过 [xfel 1.4.0](https://github.com/xboot/xfel/releases/tag/v1.4.0) 与 FEL 通信。

仓库不附带编译器、第三方工程副本、预编译固件、设计文件、面板规格书或设备读回数据。
