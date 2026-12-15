/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * LVGL direct rendering for the F101 Sunxi display port. This is opt-in:
 * applications using display_write() retain the standard Zephyr path.
 */

#include <lvgl.h>
#include <zephyr/cache.h>
#include <zephyr/drivers/display.h>
#include <zephyr/drivers/display/display_sunxi.h>
#include <zephyr/init.h>
#include <zephyr/logging/log.h>

LOG_MODULE_REGISTER(luminano_flip, CONFIG_DISPLAY_LOG_LEVEL);

#define SCREEN DT_CHOSEN(zephyr_display)
#define WIDTH DT_PROP(SCREEN, width)
#define HEIGHT DT_PROP(SCREEN, height)
#define STRIDE (WIDTH * sizeof(uint16_t))
#define FRAME_BYTES (HEIGHT * STRIDE)

BUILD_ASSERT(CONFIG_LV_Z_VDB_SIZE == 100 && CONFIG_LV_Z_BITS_PER_PIXEL == 16);
BUILD_ASSERT(CONFIG_LV_Z_INIT_PRIORITY < 99);
BUILD_ASSERT(CONFIG_DISPLAY_SUNXI_FB_DIV == 1);

static const struct device *const screen = DEVICE_DT_GET(SCREEN);
static uint8_t *front;
static uint8_t *back;
static unsigned int frames;

static void present(lv_display_t *display, const lv_area_t *area, uint8_t *pixels)
{
	ARG_UNUSED(area);

	/* LVGL may flush several dirty rectangles before a single frame is complete. */
	if (!lv_display_flush_is_last(display)) {
		lv_display_flush_ready(display);
		return;
	}

	if (pixels != back) {
		LOG_ERR("Unexpected LVGL scanout buffer");
		lv_display_flush_ready(display);
		return;
	}

	const struct display_sunxi_rgb image = {
		.data = pixels,
		.width = WIDTH,
		.height = HEIGHT,
		.stride = STRIDE,
		.nonblock = false,
	};
	/* DIRECT also copies last frame's changed regions into the new drawing
	 * buffer. Clean those as well as the rectangles rendered this time.
	 */
	int ret = sys_cache_data_flush_range(pixels, FRAME_BYTES);

	if (ret == 0) {
		/* Blocking submit waits for the DE to latch the address at vblank. */
		ret = display_sunxi_show_rgb(screen, &image);
	}
	if (ret == 0) {
		back = front;
		front = pixels;
		frames++;
		if (frames <= 2 || frames == 100) {
			LOG_INF("Frame %u latched, scanout %p", frames, (void *)front);
		}
	} else {
		LOG_ERR("Display commit failed: %d", ret);
	}
	lv_display_flush_ready(display);
}

static int init_page_flip(void)
{
	lv_display_t *display = lv_display_get_default();
	uint32_t stride;

	if (!device_is_ready(screen) || !display ||
	    lv_display_get_color_format(display) != LV_COLOR_FORMAT_RGB565 ||
	    lv_display_get_horizontal_resolution(display) != WIDTH ||
	    lv_display_get_vertical_resolution(display) != HEIGHT) {
		LOG_ERR("Missing full-size RGB565 display");
		return -ENODEV;
	}

	lv_draw_buf_t *draw = lv_display_get_buf_active(display);

	front = display_sunxi_framebuffer(screen, &stride);
	if (!draw || !draw->data || draw->data_size < FRAME_BYTES || !front ||
	    draw->data == front || stride != STRIDE || draw->header.stride != STRIDE) {
		LOG_ERR("Invalid RGB565 buffer layout");
		return -EINVAL;
	}

	/* The initial scanout must be the second buffer, never the first target. */
	back = draw->data;
	lv_display_set_buffers(display, back, front, FRAME_BYTES, LV_DISPLAY_RENDER_MODE_DIRECT);
	lv_display_set_flush_cb(display, present);
	LOG_INF("RGB565 direct, two %u-byte buffers at %p and %p",
		(unsigned int)FRAME_BYTES, (void *)back, (void *)front);
	return 0;
}

SYS_INIT(init_page_flip, APPLICATION, 99);
