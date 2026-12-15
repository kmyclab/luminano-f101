# LumiNano F101S3 的 SPI NOR 启动程序

适用于 LumiNano F101 V2.6、16 MiB PSRAM、16 MiB SPI NOR 与 D101 A1 + T101 组合。
开机后 BootROM 从 NOR 读取 eGON 启动程序，启动程序初始化时钟和 PSRAM，再读取、校验并运行 Widgets。
主板和屏幕连接方法见[快速体验](../README.md)。

## 构建

在 Windows 上按照[工具链说明](../firmware/README.md)安装 RV32 GCC。
从仓库根目录运行以下 PowerShell 命令，编译时无需接板。

```powershell
.\firmware\setup.ps1
.\firmware\build.ps1 -Sample widgets
.\.deps\env\Scripts\python.exe bootloader/build.py --fetch
```

`--fetch` 在 `.deps` 中获取缺少的 SyterKit 和 xfel 源码。两份源码都固定到提交号。
已有依赖时可以省略该选项。脚本会验证设备树、ELF、应用内容、启动头和校验值。
若发现已有源码版本不符或带本地修改，先检查相关目录再决定如何处理。

输出目录为 `firmware/build/nor-widgets/`。

| 文件 | 用途 |
| --- | --- |
| `widgets-nor.img` | **完整启动镜像**，烧录到 NOR 偏移 0 |
| `boot-spi.bin` | 单份 eGON.BT0 启动程序 |
| `app.img` | 应用头和 Widgets 程序，从 NOR 偏移 0x200000 开始 |
| `probe.bin` | 供开发调试的 SRAM 读取测试，执行结束后返回 FEL |

## 烧录和验证

以下步骤会覆盖 NOR 起始区域。若只想临时体验，请使用
`.\firmware\build.ps1 -Sample widgets -Run`。该命令只写 PSRAM。

先断电接好屏幕和触摸。只连接目标板，按住 SW1 接入 J1，松开后检查设备。

```powershell
$xfel = '.\.deps\xfel-windows-v1.4.0\xfel.exe'
$image = Get-Item -LiteralPath '.\firmware\build\nor-widgets\widgets-nor.img'
& $xfel version
& $xfel spinor
```

本板应显示 `ID=0x00193700(F101)` 和 `16777216 bytes`。芯片 ID 只说明系列，还需核对实装为 F101S3。
备份原片时请为每块板单独保存文件，并留意 xfel 报错。

```powershell
$dir = New-Item -ItemType Directory -Path ("flash-backups/" + [guid]::NewGuid())
$backup = Join-Path $dir.FullName 'original.bin'
$readback = Join-Path $dir.FullName 'readback.bin'
& $xfel spinor read 0 16777216 $backup
if ($LASTEXITCODE -or (Get-Item -LiteralPath $backup -ErrorAction Stop).Length -ne 16777216) {
    throw 'Check the SPI NOR backup.'
}
Get-FileHash -LiteralPath $backup -Algorithm SHA256
```

确认备份完整、镜像范围内的数据可以替换后，保持供电，在同一 PowerShell 会话中执行写入与读回。
从开始写入到校验完成，请勿拔掉 USB。

```powershell
& $xfel spinor write 0 $image.FullName
if ($LASTEXITCODE) { throw 'SPI NOR programming failed.' }
& $xfel spinor read 0 $image.Length $readback
if ($LASTEXITCODE) { throw 'SPI NOR readback failed.' }
if ((Get-FileHash -LiteralPath $image.FullName -ErrorAction Stop).Hash -ne
    (Get-FileHash -LiteralPath $readback -ErrorAction Stop).Hash) {
    throw 'Readback mismatch. Keep the board in FEL.'
}
& $xfel reset
```

拔掉电源，等待电源灯熄灭，**不按 SW1** 重新供电。确认能进入 Widgets、切换标签并滑动列表。
如需再次下载，断电后按住 SW1 接入 USB 即可回到 FEL。使用其他板子的备份可能覆盖板上独有的数据。

## 镜像格式

| NOR 偏移 | 内容 |
| --- | --- |
| 0x000000 | eGON.BT0，由 BootROM 装入 SRAM 0x20000 |
| 0x200000 | 4 KiB 应用头，沿用 FARD v2 的前八个字段 |
| 0x201000 | 完整的 zephyr.bin，加载地址与入口均为 0x40000000 |

本项目把应用 CRC32 存入 ID 字段，另用两个 32 位字记录一段 0xFF 填充区的起止偏移。
启动时在 PSRAM 重建此区间，再对完整应用计算 CRC32。只有校验成功才跳转。
更新时使用本目录的打包脚本生成镜像。普通 UF2 和裸 zephyr.bin 缺少本程序的校验字段。

开发验证时分别写入了应用区和启动区。板载读取测试检测到 16 MiB、252 MHz 的 PSRAM，
从 NOR 加载后的 6,204,144 字节与当次编译的 Widgets 一致。整片读回校验通过，
实板断电重启后能直接进入 Widgets，触摸正常。本页给出整包写入方式。
固件大小随构建版本变化。

参考 [F101S3 的 PSRAM 参数](https://yuzukihd.github.io/YuzukiNeko/zh/boot/psram-init/)
和[启动程序的依赖与许可](../LICENSES.md)。
