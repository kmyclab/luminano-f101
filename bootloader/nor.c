/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Reuse xfel's F101 SPI0 transport. No erase or program commands in the SPL. */
#include "sys-spi.c"

void nor_init(void)
{
    sys_spi_init();
    sys_spi_deselect();
}

void nor_read(uint32_t offset, void *dest, uint32_t count)
{
    uint8_t command[4] = { 0x03, offset >> 16, offset >> 8, offset };
    sys_spi_select();
    sys_spi_transfer(command, NULL, sizeof(command));
    sys_spi_transfer(NULL, dest, count);
    sys_spi_deselect();
}
