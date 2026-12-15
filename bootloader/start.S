/* SPDX-License-Identifier: GPL-2.0-or-later */
/* The eGON header jumps to the first 64-byte boundary in SRAM. */
.section .text.entry, "ax", @progbits
.balign 64
.globl _start
_start:
    csrci mstatus, 8
    csrw mie, zero
    la sp, __stack_srv_end
    la t0, .Lstop
    csrw mtvec, t0
    li t0, 0x638000
    csrs 0x7c0, t0
    li t0, 0x70013
    csrw 0x7c2, t0
    li t0, 0x11bd
    csrw 0x7c1, t0 /* I-cache on, D-cache off during PSRAM setup and copy */
    fence.i
    la t0, _sbss
    la t1, _ebss
1:  bgeu t0, t1, 2f
    sw zero, 0(t0)
    addi t0, t0, 4
    j 1b
2:  call main
    .balign 4
.Lstop:
    wfi
    j .Lstop
