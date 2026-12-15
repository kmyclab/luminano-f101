# LumiNano F101 V2.6 · Zephyr、DSI 显示与 LVGL 触摸

目标板名为 `luminano_f101`。板级定义在 [boards/kmyc/luminano_f101](boards/kmyc/luminano_f101/)，
应用通过 `led0` 使用板载红灯。首次测试只需开发板和一条支持数据传输的 USB-C 线，无需接屏。

## 实板验证

2026-12-15 在 V2.6 实板上通过 USB FEL 下载并运行了 `heartbeat`（Zephyr `42bf766fab8e`）。
PSRAM 读回校验通过，UART1 采样的平均翻转间隔为 500 ms，现场确认 LED2（USR）正常闪烁。
另在第二块板上验证了 [Widgets 从 SPI NOR 上电启动](../bootloader/README.md)，断电后重新供电可进入界面并操作触摸。

同日通过 FEL 运行了 D101 A1 的 `colorbars`。PSRAM 读回一致，UART1 记录到四通道 DSI、
800×1280、驱动报告的 59.373 Hz 显示模式和 `Marker update 2300`。
现场确认彩条画面正常。该频率来自显示驱动日志，应用渲染帧率需要单独测量。

## 运行 LVGL 官方示例

在断电状态下接好 D101 A1 显示屏和 T101 GT9271 触摸排线。J3 和 U2 共享一组触摸信号，
请使用与排线定义匹配的一个接口。按住 SW1，接入 J1 的 USB 数据线，松开 SW1。
在仓库根目录运行下列命令。首次配置或从旧工程升级时先运行
`.\firmware\setup.ps1` 获取固定版本的 LVGL。

```powershell
.\firmware\build.ps1 -Sample widgets -Run
```

画面应显示 Profile、Analytics、Shop 三个标签页。来回切换标签页、点击输入框、
拖动滑块并滚动列表，检查落点、抬手释放和大面积刷新时的稳定性。
如需切换到性能测试，请重新进入 FEL 后运行以下命令。

```powershell
.\firmware\build.ps1 -Sample benchmark -Run
```

两个目标都从 [Zephyr 的 LVGL demos](https://docs.zephyrproject.org/latest/samples/modules/lvgl/demos/README.html)
构建，使用 [固定版本的示例源码](https://github.com/YuzukiHD/zephyr/tree/42bf766fab8ed26927ef0965989dfe680af66157/samples/modules/lvgl/demos)
和 LVGL 9.3.0。本地配置在 [config](config/)，示例本身无需改动。
性能测试应保留 UART1 输出、测试场景、分辨率、渲染模式和固件版本，避免把屏幕刷新率当作 UI 帧率。

### 触摸与画面稳定性

- [触摸 Shield](boards/shields/kmyc_t101_gt9271/) 为 T101 选择 I2C1，INT 拉低选取 7 位地址
  `0x5d`。[GT9271 驱动](drivers/input/input_gt9271.c) 校验产品 ID，读取已有配置，以约 12 ms
  间隔轮询并确认已读报告。实板固件版本为 `0x1020`，原生范围 1280×800，控制器配置为五点。
  当前向 LVGL 提供单指指针，映射为 `x = 799 - raw_y`、`y = raw_x`。不改写触摸参数表。
- [换帧实现](drivers/display/lvgl_page_flip.c) 将 LVGL 画布和显示驱动初始帧缓冲组成两块
  2,048,000 字节的 RGB565 缓冲区。LVGL 完成最后一块更新后，清理缓存并阻塞提交下一帧。
- 实板快速点击时，仅开启双缓冲仍有闪动和横条。保持显示时序及背光不变，在串口执行
  `mbus limit 39 350` 后现场复测正常。D101 A1 的 LumiNano 配置已加入这项启动设置。
  该限制只作用于 CPU 的内存访问，显示引擎优先级为 3。其他负载应重新测试性能。
- 在 115200 8N1 串口 Shell 中用 `mbus limit 39` 查询 CPU 限制，设置 350 MB/s 时实测读回
  349 MB/s（驱动整数换算）。`mbus prio 16` 查询显示引擎优先级，`display stats` 检查换帧
  超时和 FIFO 欠载，`mbus stats 300` 采样总线吞吐量。计数为零仍需目视确认。

## 运行 D101 A1 屏幕测试

适用屏幕为 KMYC-D101-DSI4L-800X1280-A1（CC10128007-31C、ILI9881C）。
请在断电时接好 FPC1，保持排线连接，按住 SW1 通过 J1 接入 USB，随后松开 SW1。
在仓库根目录使用以下命令。首次搭建环境请先看下方的配置说明。

```powershell
.\firmware\build.ps1 -Sample colorbars -Run
```

[彩条应用](apps/colorbars/src/main.c) 使用 Zephyr Display API。
[屏幕 Shield](boards/shields/kmyc_d101_a1/kmyc_d101_a1.overlay) 描述四通道 RGB888 视频模式、
71 MHz 目标像素时钟和 194 条初始化指令。
[LumiNano 连接配置](boards/shields/kmyc_d101_a1/boards/luminano_f101.overlay)
绑定 PD12–PD21、PD9 复位和 PD22 背光。背光 PWM 设为 25 kHz，初始亮度档位为 128/255。
帧缓冲使用 RGB565，占 2,048,000 字节。彩条测试无需触摸控制器。

验收时检查以下三项。

- 四周白框完整，竖条从左至右为白、黄、青、绿、品红、红、蓝、黑。
- 下方 16 级灰阶从黑过渡到白，底部白色短线从左向右循环移动。
- UART1 输出 `Color bars ready: 800x1280 RGB565` 和递增的 `Marker update` 计数。
  串口可以确认软件在更新帧缓冲，颜色、裁切和刷新效果需要观察实物。

## 运行板载点灯测试

在含有 `firmware` 和 `bootloader` 的仓库根目录打开 PowerShell。
如果当前工作区已有依赖，可直接执行以下步骤。

1. 让板子断电，按住 **SW1（FEL）**，通过 **J1** 接入电脑，接好后松开 SW1。只接一块待测 F101S3。
2. 运行以下命令。脚本默认编译并运行 [heartbeat](apps/heartbeat/src/main.c)。

```powershell
.\firmware\build.ps1 -Run
```

3. 观察 **LED2（USR）**。预期亮 500 ms、灭 500 ms，每秒一轮。**LED1（PWR）** 是常亮电源指示灯。
   如已接串口，预期每半秒交替输出 `USR ON` 和 `USR OFF`。

脚本检查生成的设备树、ELF 和 BIN，再通过 xfel 检查 F101 芯片 ID，
用 `ddr f101-s3` 初始化 16 MiB PSRAM，把固件写入 `0x40000000`，逐字节读回对比后跳转。
**不写 SPI NOR**。掉电或复位后，如要再次运行临时程序，请重新进入 FEL 下载。
读回通过只证明数据一致，仍需观察 USR 确认运行。

如果提示 `No FEL device found`，先检查线缆、供电顺序和 Windows 设备管理器中的 FEL 设备及其 USB 驱动。
可以用下列命令单独检查连接。期望输出含 `ID=0x00193700(F101)`。

```powershell
.\.deps\xfel-windows-v1.4.0\xfel.exe version
```

## 首次配置与复现

请保留仓库内的 `firmware` 目录结构。该目录同时提供 west manifest 和 Zephyr 模块。
相邻的 `.west`、`.deps` 是本机工作区数据。编译产物位于 `firmware/build/<示例名>/zephyr/`。

- 本机使用 Python 3.11、Git、CMake 4.0.3、Ninja 1.12.1 和支持 `xtheadcmo` 的 RV32 GCC。
  初始化脚本需要 Windows 自带的 `curl.exe` 和可解压 7z 的 `tar.exe`。
- 编译器需另行安装。本机用 Espressif 的 `riscv32-esp-elf-gcc` 15.2.0 交叉编译。
  脚本从 PATH 和 `C:/Espressif/tools` 查找。其他兼容安装可将环境变量 `CROSS_COMPILE`
  设为工具链的完整路径前缀，保留 `riscv32-esp-elf-` 末尾的连字符。
- 初始化脚本创建 `.deps/env`，获取 [west.yml](west.yml) 锁定的 Zephyr 版本，
  校验 xfel 1.4.0 下载包的 SHA-256，并按需补充 CMake 和 Ninja。它不安装 USB 驱动。

```powershell
.\firmware\setup.ps1
.\firmware\build.ps1 -Sample all
```

| 命令参数 | 行为 |
| --- | --- |
| 无参数 | 构建并检查 heartbeat，保持 USB 设备不变 |
| `-Sample hello -Run` | 运行 Zephyr 原版 hello_world，检查串口 |
| `-Sample blinky -Run` | 运行 Zephyr 原版 blinky，USR 每 1000 ms 翻转一次 |
| `-Sample colorbars -Run` | 使用 `kmyc_d101_a1` Shield 运行屏幕测试 |
| `-Sample widgets -Run` | 启动 LVGL Widgets 与 GT9271 单指触摸 |
| `-Sample benchmark -Run` | 启动 LVGL Benchmark，使用相同的显示和触摸配置 |
| `-Sample all` | 分别构建并检查六个镜像，不访问 USB |
| `-Pristine` | 清理选定示例的构建目录后重新配置 |
| `-Twister` | 独立构建四个示例，生成 `firmware/build/check/twister.json`，无需接板 |

每次切换程序前要重新进入 FEL。首次调试使用默认的 xfel S3 初始化。
只有已验证、适用于 **F101S3** 且会返回 FEL 的 SyterKit eFEX 初始化程序才适合通过
`-Run -PsramHelper <文件路径>` 指定。该选项会在片内 SRAM 中执行提供的程序。

带屏目标配置时，固定版本的 Zephyr 可能提示 `No SOURCES given to Zephyr library: drivers__display`。
该提示指向空的父级库。此移植把实际显示驱动编译为 `drivers__display__sunxi` 子库。
如果没有生成对应的库或画面，请检查 Shield 选择和设备树中的 `display`、`dsi0` 节点。

构建后可运行离线测试，覆盖镜像一致性及下载命令顺序、错误芯片、读回失败等分支。

```powershell
.\.deps\env\Scripts\python.exe -m unittest discover -s firmware/tools -v
.\firmware\build.ps1 -Twister
```

## 硬件核对

依据 V2.6 原理图与 PCB，主控 U1 为 F101S3-CXX，外接 U7 为 16 MiB SPI NOR。

| 功能 | 连接 | 说明 |
| --- | --- | --- |
| USR | U1 第 8 脚 PD6 → R32（1 kΩ）→ LED2 → GND | 高电平亮，UART4 TX 与其复用，当前禁用 UART4 |
| PWR | 3.3 V → R31 → LED1 | 独立电源指示 |
| UART1 | TP1 GND、TP2 PB0 TX、TP3 PB1 RX | 3.3 V TTL，115200 8N1。只看日志时接地并将 TP2 接转换器 RX，无需接 VCC |
| 屏幕 | PD22 背光、PD9 复位 | 仅选择 D101 A1 Shield 时启用四通道 DSI 和背光 PWM |
| 触摸 | PD0 SCL、PD1 SDA、PD2 INT、PD3 RESET | T101 GT9271 Shield 使用 I2C1，400 kHz |

## 依赖与兼容性

当前使用 [YuzukiHD 的 Zephyr 4.2.2 F101 移植](https://github.com/YuzukiHD/zephyr/tree/42bf766fab8ed26927ef0965989dfe680af66157)
提供 `sun252i_f101`、时钟、引脚、GPIO 和显示驱动。
本仓库保留 KMYC Lab 的 `kmyc` 设备树前缀和 `luminano_f101` 板名。

主板默认无需接屏。D101 A1 Shield 使用当前移植分支的 Sunxi 显示绑定和命令格式。
更换 Zephyr 版本前请核对显示绑定及触摸坐标变换。组件来源见[许可说明](../LICENSES.md)。

- [本板英文说明](boards/kmyc/luminano_f101/doc/index.rst)
- [Zephyr 板卡移植指南](https://docs.zephyrproject.org/latest/hardware/porting/board_porting.html)
- [Zephyr 贡献指南](https://docs.zephyrproject.org/latest/contribute/guidelines.html)
- [xfel F101 初始化实现](https://github.com/xboot/xfel/blob/v1.4.0/chips/f101.c)
