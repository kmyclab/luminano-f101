# KMYC Lab · LumiNano F101

Zephyr and LVGL on the LumiNano F101 V2.6 with a 10.1-inch MIPI DSI display and GT9271 touch.

在全志 F101S3 上运行 LVGL Widgets，体验 800 × 1280 竖屏上的触摸、滑动和切页。
本仓库由 [KMYC Lab](https://github.com/kmyclab) 维护，使用
[YuzukiHD 的 Zephyr F101 移植](https://github.com/YuzukiHD/zephyr/tree/42bf766fab8ed26927ef0965989dfe680af66157)。
板级支持和屏幕驱动作为外部模块构建，尚未合入 Zephyr 主线。

| 硬件 | 已验证的组合 |
| --- | --- |
| 开发板 | LumiNano F101 V2.6，F101S3-CXX，16 MiB PSRAM，16 MiB SPI NOR |
| 显示 | KMYC-D101-DSI4L-800X1280-A1，CC10128007-31C，ILI9881C，四通道 RGB888 |
| 触摸 | T101，GT9271，I²C，单指输入，独立 6 针排线 |

## 快速体验

在 Windows 上准备 Git、Python 3.11 和 RV32 交叉编译器。
[工具链与示例说明](firmware/README.md) 列出了已验证版本和串口引脚。
使用 PowerShell 运行以下命令。

```powershell
git clone --branch bringup/luminano-f101 https://github.com/kmyclab/luminano-f101.git
Set-Location luminano-f101
.\firmware\setup.ps1
.\firmware\build.ps1 -Sample widgets
```

1. 断电后把显示排线接到 FPC1。触摸排线接到与引脚顺序匹配的 J3 或 U2，二选一。
2. 按住 SW1，给 J1 插入 USB 数据线，松开 SW1 进入 FEL。只连接一块待测板。
3. 执行 `.\firmware\build.ps1 -Sample widgets -Run`。看到 Profile、Analytics、Shop 后，切换标签页并滚动列表。

| 目标 | 操作 |
| --- | --- |
| 只验证主板 | `.\firmware\build.ps1 -Sample heartbeat -Run`，观察 LED2 |
| 只验证屏幕 | `.\firmware\build.ps1 -Sample colorbars -Run`，观察白框、色条和移动标记 |
| 比较 UI 性能 | `.\firmware\build.ps1 -Sample benchmark -Run` |
| 上电后自动运行 Widgets | 按[独立启动程序说明](bootloader/README.md)构建并校验 SPI NOR 镜像 |

每次使用 `-Run` 前重新进入 FEL。该选项只写 PSRAM，断电后会恢复板上先前的启动状态。

## 验证与使用范围

在两块 V2.6 上测试时，取消 CPU 内存带宽限制后，切页出现闪动、横条或抖动。
将上限设为 350 MB/s 后，现场观察恢复正常。D101 A1 的板级配置保留此值。
这是针对目前显示组合的实测结果，尚未确定根因。其他面板或负载需单独验证。

- [固件、设备树和测试命令](firmware/README.md)
- [Board guide in English](firmware/boards/kmyc/luminano_f101/doc/index.rst)
- [提交和验证要求](CONTRIBUTING.md)
- [许可与第三方来源](LICENSES.md)
