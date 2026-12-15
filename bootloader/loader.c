/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Standalone LumiNano F101S3 boot stage. Zephyr owns the console and display. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <drivers/clk/clk.h>
#include <drivers/psram/psram.h>

#define RAM_BASE 0x40000000u
#define APP_OFFSET 0x200000u
#define PAYLOAD (APP_OFFSET + 4096u)
#define MAX_SIZE 0x9f0000u

void nor_init(void);
void nor_read(uint32_t offset, void *dest, uint32_t count);

static sunxi_psram_t ram = {
    .parameters = { [0] = 252, [1] = 3, [2] = 0x007bfbfb, [4] = 16 },
    .parameter_count = 32,
    .memory_base = RAM_BASE,
    .memory_size = 16u << 20,
};

/* SyterKit FARD v2 header. The application ID holds its CRC32. Two
 * additional words describe a run of erased bytes in the raw binary. */
struct image {
    uint32_t magic, version, load, size, crc, extra_load, extra_max, extra_offset;
    uint32_t gap_start, gap_end;
};

/* Minimal hooks required by the PSRAM code when built without a console. */
int printf_dram(const char *fmt, ...) { (void)fmt; return 0; }
void dcache_disable(void) { __asm__ volatile("csrci 0x7c1, 2" ::: "memory"); }

void *memcpy(void *to, const void *from, int size)
{
    uint8_t *p = to;
    const uint8_t *q = from;
    while (size--) *p++ = *q++;
    return to;
}

void *memset(void *to, int value, int size)
{
    uint8_t *p = to;
    while (size--) *p++ = value;
    return to;
}

static uint32_t crc32(const uint8_t *p, uint32_t size)
{
    static uint32_t table[256];
    for (unsigned i = 0; i < 256; ++i) {
        uint32_t c = i;
        for (unsigned bit = 0; bit < 8; ++bit)
            c = (c >> 1) ^ ((c & 1) ? 0xedb88320u : 0);
        table[i] = c;
    }
    uint32_t c = ~0u;
    while (size--) c = table[(c ^ *p++) & 255] ^ (c >> 8);
    return ~c;
}

#ifdef FEL_PROBE
/* The returning eFEX entry stores status in scratch SRAM for host checks. */
void efex_param_finish(int code)
{
    volatile uint32_t *result = (volatile uint32_t *)0x26f00u;
    result[0] = 0x54455354;
    result[1] = code;
    result[2] = ram.size;
    result[3] = ram.parameters[1];
    result[4] = ram.parameters[0];
}
void syterkit_efex_arch_sync(void) { __asm__ volatile("fence rw,rw" ::: "memory"); }
#endif

int main(void)
{
    struct image h;
    uint8_t *const dst = (uint8_t *)RAM_BASE;

    sunxi_clk_init();
    if (sunxi_psram_init(&ram) != 16) return 1;
    nor_init();
    nor_read(APP_OFFSET, &h, sizeof(h));
    if (h.magic != 0x44524146 || h.version != 2 || h.load != RAM_BASE ||
        !h.size || h.size > MAX_SIZE || h.extra_load ||
        h.gap_start > h.gap_end || h.gap_end > h.size ||
        ((h.gap_start | h.gap_end) & 3)) return 2;
    nor_read(PAYLOAD, dst, h.gap_start);
    for (uint32_t i = h.gap_start; i < h.gap_end; i += 4)
        *(uint32_t *)(dst + i) = 0xffffffffu;
    if (h.gap_end < h.size)
        nor_read(PAYLOAD + h.gap_end, dst + h.gap_end, h.size - h.gap_end);
    __asm__ volatile("fence rw,rw" ::: "memory");
    if (crc32(dst, h.size) != h.crc) return 3;
#ifndef FEL_PROBE
    __asm__ volatile("fence rw,rw; fence.i" ::: "memory");
    ((void (*)(void))RAM_BASE)();
#endif
    return 0;
}
