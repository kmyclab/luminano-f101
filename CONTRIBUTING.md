# 参与 LumiNano F101 开发

提交问题时请提供板卡版本、屏幕和触摸型号、构建目标、源码提交、启动方式、操作步骤，以及实际和预期表现。
请移除串口日志里的本机路径、芯片标识、凭据和客户信息。无需上传整片 Flash 或内部资料。

## 组织改动

- 在独立分支开发。每个提交聚焦一项改动，标题包含作用范围，例如 `display: check the RGB565 stride`。
- 主板引脚和 SoC 配置放入 `firmware/boards/kmyc/`。显示与触摸按 Shield 独立选择，示例通过 Zephyr API 使用硬件。
- 更改 BootROM 头、应用头、装载地址或校验方式时，同步检查打包脚本与板上加载器。
- 保留原文件的许可和来源声明。不要提交编译产物、设备备份或未公开的设计资料。

## 在仓库根目录验证

先按[快速体验](README.md)准备工具链。在 PowerShell 中运行以下命令。整个流程不访问开发板。

```powershell
.\firmware\build.ps1 -Sample all
.\.deps\env\Scripts\python.exe -m unittest discover -s firmware/tools -v
.\.deps\env\Scripts\python.exe -m unittest bootloader.test_build -v
.\.deps\env\Scripts\python.exe bootloader/build.py --fetch
git diff --check
git diff --cached --check
```

固件测试依赖编译产物。缺文件时部分测试会跳过，请核对输出的跳过计数。
`-Sample all` 覆盖 heartbeat、hello、blinky、colorbars、widgets 和 benchmark。
可选的 `.\firmware\build.ps1 -Twister` 使用 build-only 模式，覆盖四个基础示例。

## 实板验证

提交说明中分别列出已完成的构建、离线测试和实板测试。未测试的项目请注明。

- LED 示例检查 USR 翻转和 UART1 输出。
- 显示与触摸检查四周白框、颜色、触摸落点、切页、快速滑动和松手释放。注明 CPU 带宽上限和显示刷新率。
- 自启动修改需检查镜像读回、完全断电后的启动和再次进入 FEL 的能力。
