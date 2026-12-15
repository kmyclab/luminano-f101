.. _luminano_f101:

LumiNano F101
#############

Overview
********

LumiNano F101 V2.6 is a display development board based on the Allwinner
F101S3-CXX with a XuanTie C907 core, 16 MiB of in-package PSRAM and a
16 MiB SPI NOR device. The board runs RV32 firmware from PSRAM. It uses
the sun252i_f101 SoC port in the YuzukiHD Zephyr fork.

Hardware
********

.. list-table::
   :header-rows: 1

   * - Function
     - Connection
     - Notes
   * - User LED
     - PD6, U1 pin 8
     - LED2 (USR), active high through R32. The alias is ``led0``.
   * - Power LED
     - 3.3 V
     - LED1 (PWR) indicates power independently of software.
   * - Console
     - TP1 GND, TP2 PB0 TX, TP3 PB1 RX
     - UART1, 115200 baud, 8 data bits, no parity, 1 stop bit.
   * - USB download
     - J1 and SW1
     - USB-C data cable and the FEL button.

UART4 TX shares PD6 with the user LED. Leave UART4 disabled. The base
configuration leaves the panel, touch controller and backlight disabled.
No screen or external LED is required for the first test.

Programming and debugging
*************************

Use a west workspace containing this module and its pinned Zephyr revision.
With a C907-compatible cross compiler configured, build the unmodified
Zephyr Blinky sample from the workspace root.

.. code-block:: console

   west build -b luminano_f101 -d firmware/build/blinky .deps/zephyr/samples/basic/blinky

Hold SW1 while connecting J1 to a USB host, then release SW1. With xfel
v1.4.0 on PATH, use the RAM loader included with this module.

.. code-block:: console

   python firmware/tools/ram.py firmware/build/blinky/zephyr --run

The loader checks the F101 device ID, initializes the S3 PSRAM, writes the
image at 0x40000000 and verifies it before execution. A reset or power
cycle requires another download. This procedure leaves SPI NOR unchanged.

Expect USR to change state once per second with Blinky. For serial output,
connect TP1 and TP2 to ground and RX on a 3.3 V USB-to-UART adapter.
The application console is separate from the USB FEL connection.

Optional D101 A1 display
************************

With power disconnected, connect the 31-pin KMYC D101 A1 panel to FPC1.
The shield selects a four-lane RGB888 DSI link, PD9 for reset and PWM
channel 2 on PD22 for the backlight. It leaves touch disabled.
Build the RGB565 test pattern, then enter FEL as described above.

.. code-block:: console

   west build -b luminano_f101 --shield kmyc_d101_a1 -d firmware/build/colorbars firmware/apps/colorbars
   python firmware/tools/ram.py firmware/build/colorbars/zephyr --shield kmyc_d101_a1 --run

Check for eight vertical bars, a 16-step grayscale ramp, an unbroken
white border and a moving white marker along the bottom edge.

LVGL with the GT9271 touch panel
********************************

The KMYC T101 GT9271 touch assembly has a separate six-pin connection.
Connect it with the board unpowered. J3 and U2 share I2C1 (PD0 SCL,
PD1 SDA), PD2 INT and PD3 RESET. Use the connector matching the assembly's
pin order. Select both shields to run the unmodified Zephyr LVGL demos.

.. code-block:: powershell

   .\firmware\build.ps1 -Sample widgets -Run

The driver reads the controller identity and geometry without replacing
its factory settings. The LVGL pointer follows one contact. Check the
Profile, Analytics and Shop tabs and scroll through a list. Return to FEL
before using the separate benchmark target.

.. code-block:: powershell

   .\firmware\build.ps1 -Sample benchmark -Run

These two configurations use LVGL direct mode with two RGB565 buffers.
The F101 presentation code submits the completed frame to the display
engine at vertical blank. The D101 A1 board overlay gives the display
engine priority 3 and limits CPU memory traffic to 350 MB/s. On the tested
board, switching pages with unrestricted CPU traffic caused horizontal
artifacts even when the reported FIFO underflow count was zero.

Use the serial shell to check the effective bus settings and display
counters. The driver's integer conversion reports 349 MB/s for the
350 MB/s setting.

.. code-block:: console

   mbus limit 39
   mbus prio 16
   display stats

References
**********

* `F101 Zephyr port <https://github.com/YuzukiHD/zephyr/tree/42bf766fab8ed26927ef0965989dfe680af66157>`_
* `F101 PSRAM initialization <https://yuzukihd.github.io/YuzukiNeko/boot/psram-init/>`_
* `xfel F101 support <https://github.com/xboot/xfel/blob/v1.4.0/chips/f101.c>`_
