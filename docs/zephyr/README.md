# LumiNano F101 的 Zephyr 示例

新电脑按 [工程首页](../../README.md) 完成工具链配置。下列操作均从项目根目录执行。屏幕使用 D101 A1，触摸使用 T101 GT9271。

## 本机已有环境

适用于本机的 PowerShell 和 Espressif 工具安装路径。下列设置只对当前窗口生效。切换到原厂 SDK 时可另开窗口，分别使用两套工具链。

```powershell
.\.deps\env\Scripts\Activate.ps1
$env:Path = "$PWD\.deps\xfel-windows-v1.4.0;C:\Espressif\tools\cmake\4.0.3\bin;C:\Espressif\tools\ninja\1.12.1;$env:Path"
$env:ZEPHYR_TOOLCHAIN_VARIANT = 'cross-compile'
$env:CROSS_COMPILE = 'C:/Espressif/tools/riscv32-esp-elf/esp-15.2.0_20251204/riscv32-esp-elf/bin/riscv32-esp-elf-'
west topdir
```

`west topdir` 应显示当前的 `LumiNanoF101` 目录。当前工作区直接使用 `zephyr/west.yml`，LVGL 由 west 放在 `modules/lib/gui/lvgl/`。

## 示例

| 目标 | 输出目录 | 实板检查 |
| --- | --- | --- |
| Blinky | `build/blinky/` | LED2 每秒切换一次，LED1 持续点亮 |
| Display | `build/display/` | 观察彩条、灰阶和白色边框 |
| Widgets | `build/widgets/` | 点击 Profile、Analytics、Shop 并滑动列表，观察触摸落点、横条和抖动 |
| Benchmark | `build/benchmark/` | 从 UART1 记录性能数据，并注明显示配置和固件版本 |

首页列出了前三个目标的命令。运行下列命令可将同一个 LVGL 示例切换为 Benchmark，同时保留 Widgets 的构建目录。

```powershell
west build -b luminano_f101 --shield kmyc_d101_a1 --shield kmyc_t101_gt9271 -d build/benchmark zephyr/samples/modules/lvgl/demos -- -DCONFIG_LV_Z_DEMO_WIDGETS=n -DCONFIG_LV_Z_DEMO_BENCHMARK=y -DCONFIG_CPU_LOAD=y -DCONFIG_LV_LOG_LEVEL_WARN=n -DCONFIG_LV_LOG_LEVEL_INFO=y
```

## 显示与触摸复测

记录 `git -C zephyr rev-parse --short HEAD` 的输出。运行 Widgets，在串口 Shell 查看当前带宽、优先级和显示状态。

```text
mbus limit 39
mbus prio 16
display stats
```

D101 A1 配置将 CPU 带宽设为 350 MB/s，驱动整数量化后通常读回 349 MB/s。显示引擎优先级为 3。早期对照试验表明画面异常与带宽设置有关，现有数据不足以判定 PCB 布局是根因。原始串口日志和对照试验报告保存在本地 `docs/zephyr/validation/`。
