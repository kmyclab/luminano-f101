# KMYC Lab · LumiNano F101

在 LumiNano F101 V2.6 上运行 Zephyr 和 LVGL，用 10.1 英寸 D101 A1 触摸屏体验 Widgets。
开发板采用全志 F101S3-CXX，带有 16 MiB PSRAM 和 16 MiB SPI NOR。

本仓库放使用说明。`zephyr/` 是 Git 子模块，指向 [kmyclab/zephyr 的 luminano-f101 分支](https://github.com/kmyclab/zephyr/tree/luminano-f101)上的一个固定提交。
板级支持、屏幕、触摸和示例配置都在这个 Fork 里。硬件细节见 [LumiNano F101 板级说明](https://github.com/kmyclab/zephyr/blob/luminano-f101/boards/kmyc/luminano_f101/doc/index.rst)。

## 工程目录

| 目录 | 用途 |
| --- | --- |
| [docs/board/](docs/board/README.md) | 两套 SDK 共用的板卡、屏幕与接口资料 |
| `zephyr/` 和 [docs/zephyr/](docs/zephyr/README.md) | Zephyr Fork、示例及验证方法 |
| `freertos/` 和 `docs/freertos/` | 预留给原厂 FreeRTOS SDK 和对应文档，当前未接入 |
| `hardware/` | 嘉立创工程及硬件设计文件 |
| `bootloader/` | 本地 SPI NOR 自启动打包工具与已验证镜像 |
| `docs/taobao/` | 商品规格书 `specs/`、落地页 `landing-page/`、共用图片等素材 `assets/` |

硬件源文件、原厂 SDK、打包工具、原始测试日志和淘宝工作文件保留在本地。公开仓库提供 Zephyr 子模块和已整理的说明。

## 连接硬件

接排线前先断电。只跑 Blinky 时，接 J1 的 USB 数据线即可。

| 功能 | 接口与信号 |
| --- | --- |
| 用户灯 | LED2（USR），PD6，高电平点亮。LED1 是电源指示灯 |
| D101 A1 | FPC1，31 针 CC10128007-31C，ILI9881C，800 × 1280，四通道 MIPI DSI |
| GT9271 触摸 | 独立 6 针排线，按线序选择 J3 或 U2 其中一个。I²C1 使用 PD0、PD1，中断 PD2，复位 PD3 |
| 串口日志 | 3.3 V USB 转串口，TP1 接 GND，TP2 接 RX，TP3 接 TX，115200 8N1 |

## 获取工程

已配置好的本地工程可以直接[载入本机环境](docs/zephyr/README.md#本机已有环境)，跳过克隆与初始化。

准备 Git、Python 3.11、CMake、Ninja 和支持 `xtheadcmo` 的 RV32 GCC。以下命令使用 PowerShell，交叉编译器以已加入 PATH 的 `riscv32-esp-elf-gcc` 15.2.0 为例。

```powershell
git clone --recurse-submodules https://github.com/kmyclab/luminano-f101.git LumiNanoF101
cd LumiNanoF101
python -m venv .deps/env
.\.deps\env\Scripts\Activate.ps1
python -m pip install west==1.5.0 -r zephyr/scripts/requirements-base.txt
west init -l zephyr
west update lvgl
```

在当前窗口设置工具链。以后新开 PowerShell 时，先在仓库根目录运行 `.\.deps\env\Scripts\Activate.ps1`，再执行下面两行。

```powershell
$env:ZEPHYR_TOOLCHAIN_VARIANT = 'cross-compile'
$env:CROSS_COMPILE = (Get-Command riscv32-esp-elf-gcc.exe).Source.Replace('\','/') -replace 'gcc.exe$',''
```

## 编译示例

在本仓库根目录任选一条运行。三个示例直接使用 Zephyr 源码树里的应用。

```powershell
# LED2 每秒切换一次
west build -b luminano_f101 -d build/blinky zephyr/samples/basic/blinky

# D101 A1 彩条、灰阶和白色边框
west build -b luminano_f101 --shield kmyc_d101_a1 -d build/display zephyr/samples/drivers/display

# LVGL Widgets 和 GT9271 触摸
west build -b luminano_f101 --shield kmyc_d101_a1 --shield kmyc_t101_gt9271 -d build/widgets zephyr/samples/modules/lvgl/demos
```

## 从 USB 运行

使用 [xfel 1.4.0](https://github.com/xboot/xfel/releases/tag/v1.4.0)。按住 SW1 接入 J1，松开 SW1。运行 `xfel version`，确认显示 `ID=0x00193700(F101)` 后再继续。

```powershell
xfel ddr f101-s3
xfel write 0x40000000 build/widgets/zephyr/zephyr.bin
xfel exec 0x40000000
```

换示例时重新进入 FEL，将路径中的 `widgets` 换成 `blinky` 或 `display`。
程序在 PSRAM 中运行，断电即失效。重新上电时，板子仍按原有 SPI NOR 内容启动。
[早期 SPI NOR 启动程序和实测记录](https://github.com/kmyclab/luminano-f101/tree/c229be9a87ffbd8ba764f33d8ecaf11e86458d1c)保留供复查。

在 Widgets 中切换 Profile、Analytics、Shop 并滑动列表。Widgets 启用双缓冲换帧。
D101 A1 的板级配置将显示引擎优先级设为 3，并将 CPU 内存带宽设为 350 MB/s。早期两块样板在取消限制后均出现过抖动，恢复限制后画面正常。

## 参与开发

日常改动在 [Zephyr Fork](https://github.com/kmyclab/zephyr/tree/luminano-f101) 提交。
首次递归克隆后运行 `git -C zephyr switch luminano-f101` 切到开发分支。
在 `zephyr/` 内提交并推送，阶段验证通过后，从该分支向 [YuzukiHD/zephyr 的 zephyr-v4.2.2-f101 分支](https://github.com/YuzukiHD/zephyr/tree/zephyr-v4.2.2-f101) 发起 PR。

发布新的资料版本时，在本仓库执行 `git add zephyr`，提交并推送子模块指针。其他用户运行 `git pull` 和 `git submodule update --init` 即可取得对应版本。

屏幕初始化寄存器数据来自 CC10128007-31C 的 ILI9881C 四通道配置表。原表未标注单独许可，向上游提交前需确认其授权。
