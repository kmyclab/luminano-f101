/*
 * SPDX-License-Identifier: Apache-2.0
 */

#include <zephyr/drivers/display.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#define WIDTH 800
#define HEIGHT 1280
#define STRIPE 8
#define EDGE 4

static const struct device *const screen = DEVICE_DT_GET(DT_CHOSEN(zephyr_display));
static const struct gpio_dt_spec led = GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios);
static const uint16_t colors[] = {
	0xffff, 0xffe0, 0x07ff, 0x07e0, 0xf81f, 0xf800, 0x001f, 0x0000,
};
static uint16_t stripe[STRIPE][WIDTH] __aligned(64);
static const struct display_buffer_descriptor desc = {
	.buf_size = sizeof(stripe),
	.width = WIDTH,
	.height = STRIPE,
	.pitch = WIDTH,
};

static uint16_t pixel(unsigned int x, unsigned int y)
{
	if (x < EDGE || x >= WIDTH - EDGE || y < EDGE || y >= HEIGHT - EDGE) {
		return 0xffff;
	}
	if (y < 1024) {
		return colors[x / (WIDTH / ARRAY_SIZE(colors))];
	}
	if (y < 1216) {
		unsigned int v = (x / (WIDTH / 16)) * 17;

		return ((v >> 3) << 11) | ((v >> 2) << 5) | (v >> 3);
	}
	return 0;
}

static int paint(void)
{
	for (unsigned int y = 0; y < HEIGHT; y += STRIPE) {
		for (unsigned int row = 0; row < STRIPE; row++) {
			for (unsigned int x = 0; x < WIDTH; x++) {
				stripe[row][x] = pixel(x, y + row);
			}
		}
		int ret = display_write(screen, 0, y, &desc, stripe);

		if (ret < 0) {
			return ret;
		}
	}
	return display_blanking_off(screen);
}

int main(void)
{
	struct display_capabilities caps;
	int ret;

	if (!device_is_ready(screen)) {
		printk("Display initialization failed\n");
		return -ENODEV;
	}
	display_get_capabilities(screen, &caps);
	if (caps.current_pixel_format != PIXEL_FORMAT_RGB_565 ||
	    caps.x_resolution != WIDTH || caps.y_resolution != HEIGHT) {
		printk("Unexpected framebuffer: %ux%u, format %u\n",
		       caps.x_resolution, caps.y_resolution, caps.current_pixel_format);
		return -EINVAL;
	}
	ret = paint();
	if (ret < 0) {
		printk("Display write or unblank failed (%d)\n", ret);
		return ret;
	}
	printk("Color bars ready: 800x1280 RGB565\n");

	bool led_ok = gpio_is_ready_dt(&led) &&
		      gpio_pin_configure_dt(&led, GPIO_OUTPUT_INACTIVE) == 0;

	/* Animate only a narrow strip so a frozen display is easy to spot. */
	for (unsigned int tick = 0; ; tick++) {
		unsigned int left = 20 + (tick % 90) * 8;

		for (unsigned int row = 0; row < STRIPE; row++) {
			for (unsigned int x = 0; x < WIDTH; x++) {
				bool mark = x >= left && x < left + 48;

				stripe[row][x] = mark ? 0xffff : pixel(x, 1240 + row);
			}
		}
		ret = display_write(screen, 0, 1240, &desc, stripe);
		if (ret < 0) {
			printk("Marker update failed (%d)\n", ret);
			return ret;
		}
		if (led_ok && tick % 10 == 0) {
			led_ok = gpio_pin_toggle_dt(&led) == 0;
		}
		if (tick % 100 == 0) {
			printk("Marker update %u\n", tick);
		}
		k_msleep(50);
	}
}
