/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * Goodix GT9271 single-pointer input. Keep the panel's factory configuration.
 */

#define DT_DRV_COMPAT goodix_gt9271

#include <string.h>
#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/input/input_touch.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/sys/byteorder.h>

LOG_MODULE_REGISTER(gt9271, CONFIG_INPUT_LOG_LEVEL);

#define GT_CONFIG     0x8047
#define GT_ID         0x8140
#define GT_STATUS     0x814e
#define GT_POINT      0x814f
#define GT_READY      BIT(7)
#define GT_COUNT      GENMASK(3, 0)
#define GT_MAX_POINTS 10
#define GT_POINT_SIZE 8

struct gt9271_config {
	struct input_touchscreen_common_config common;
	struct i2c_dt_spec bus;
	struct gpio_dt_spec reset;
	struct gpio_dt_spec irq;
};

INPUT_TOUCH_STRUCT_CHECK(struct gt9271_config);

struct gt9271_data {
	const struct device *dev;
	struct k_work_delayable poll;
	uint16_t width;
	uint16_t height;
	uint8_t track;
	bool pressed;
	uint8_t errors;
};

static int gt_read(const struct gt9271_config *cfg, uint16_t reg, uint8_t *buf, size_t size)
{
	uint8_t addr[2];

	sys_put_be16(reg, addr);
	return i2c_write_read_dt(&cfg->bus, addr, sizeof(addr), buf, size);
}

static int gt_reset(const struct gt9271_config *cfg)
{
	int ret = gpio_pin_configure_dt(&cfg->reset, GPIO_OUTPUT_ACTIVE);

	if (ret < 0) {
		return ret;
	}
	k_msleep(20);
	/* INT is a physical address strap while reset is asserted. */
	ret = gpio_pin_configure_dt(&cfg->irq, cfg->bus.addr == 0x14 ?
				    GPIO_OUTPUT_HIGH : GPIO_OUTPUT_LOW);
	if (ret < 0) {
		return ret;
	}
	k_msleep(2);
	ret = gpio_pin_set_dt(&cfg->reset, 0);
	if (ret < 0) {
		return ret;
	}
	k_msleep(8);
	ret = gpio_pin_set_raw(cfg->irq.port, cfg->irq.pin, 0);
	if (ret < 0) {
		return ret;
	}
	k_msleep(50);
	ret = gpio_pin_configure_dt(&cfg->irq, GPIO_INPUT);
	if (ret == 0) {
		k_msleep(60);
	}
	return ret;
}

static void gt_release(struct gt9271_data *data)
{
	if (data->pressed) {
		input_report_key(data->dev, INPUT_BTN_TOUCH, 0, true, K_FOREVER);
		data->pressed = false;
	}
}

static int gt_sample(struct gt9271_data *data)
{
	const struct gt9271_config *cfg = data->dev->config;
	uint8_t points[GT_MAX_POINTS * GT_POINT_SIZE];
	const uint8_t ack[] = {GT_STATUS >> 8, GT_STATUS & 0xff, 0};
	uint8_t status;
	int ret = gt_read(cfg, GT_STATUS, &status, 1);

	if (ret < 0 || !(status & GT_READY)) {
		return ret;
	}
	uint8_t count = status & GT_COUNT;

	if (count > 0 && count <= GT_MAX_POINTS) {
		ret = gt_read(cfg, GT_POINT, points, count * GT_POINT_SIZE);
		if (ret < 0) {
			return ret;
		}
	}
	/* Only acknowledge a completed report. No configuration writes. */
	ret = i2c_write_dt(&cfg->bus, ack, sizeof(ack));
	if (ret < 0) {
		return ret;
	}
	if (count > GT_MAX_POINTS) {
		return -EBADMSG;
	}

	/* Stay with one contact until it lifts, even if the report order changes. */
	for (int i = 0; i < count; i++) {
		const uint8_t *p = &points[i * GT_POINT_SIZE];
		uint8_t id = p[0] & 0x0f;
		uint32_t x = sys_get_le16(p + 1);
		uint32_t y = sys_get_le16(p + 3);

		if (data->pressed && id != data->track) {
			continue;
		}
		if (x > data->width || y > data->height) {
			return -ERANGE;
		}
		if (!data->pressed) {
			LOG_DBG("Press raw %u,%u", x, y);
		}
		x = MIN(x, data->width - 1U) * cfg->common.screen_width / data->width;
		y = MIN(y, data->height - 1U) * cfg->common.screen_height / data->height;
		/* Zephyr 4.2's common helper inverts as size - coordinate. */
		input_touchscreen_report_pos(data->dev, x + cfg->common.inverted_x,
					     y + cfg->common.inverted_y, K_FOREVER);
		input_report_key(data->dev, INPUT_BTN_TOUCH, 1, true, K_FOREVER);
		data->track = id;
		data->pressed = true;
		return 0;
	}
	gt_release(data);
	return 0;
}

static void gt_poll(struct k_work *work)
{
	struct gt9271_data *data = CONTAINER_OF(k_work_delayable_from_work(work),
					       struct gt9271_data, poll);
	int ret = gt_sample(data);

	if (ret < 0) {
		if (data->errors == 0) {
			LOG_WRN("Touch read failed (%d)", ret);
		}
		data->errors = MIN(data->errors + 1, 3);
		if (data->errors >= 3) {
			gt_release(data);
		}
	} else {
		data->errors = 0;
	}
	k_work_reschedule(&data->poll, K_MSEC(data->errors ? 100 : 12));
}

static int gt_init(const struct device *dev)
{
	const struct gt9271_config *cfg = dev->config;
	struct gt9271_data *data = dev->data;
	uint8_t info[6];
	uint8_t config[7];
	int ret;

	if (!i2c_is_ready_dt(&cfg->bus) || !gpio_is_ready_dt(&cfg->reset) ||
	    !gpio_is_ready_dt(&cfg->irq)) {
		return -ENODEV;
	}
	ret = gt_reset(cfg);
	if (ret < 0) {
		return ret;
	}
	ret = gt_read(cfg, GT_ID, info, sizeof(info));
	if (ret < 0) {
		LOG_ERR("No response at 0x%02x (%d)", cfg->bus.addr, ret);
		return ret;
	}
	if (memcmp(info, "9271", 4) != 0) {
		LOG_ERR("Unexpected product ID: %02x %02x %02x %02x",
			info[0], info[1], info[2], info[3]);
		return -ENODEV;
	}
	ret = gt_read(cfg, GT_CONFIG, config, sizeof(config));
	if (ret < 0) {
		return ret;
	}
	data->width = sys_get_le16(config + 1);
	data->height = sys_get_le16(config + 3);
	LOG_INF("GT9271 at 0x%02x, FW 0x%04x, native %ux%u, %u contacts",
		cfg->bus.addr, sys_get_le16(info + 4), data->width, data->height,
		config[5] & 0x0f);
	if (!data->width || !data->height || !cfg->common.screen_width ||
	    !cfg->common.screen_height) {
		return -EINVAL;
	}
	data->dev = dev;
	k_work_init_delayable(&data->poll, gt_poll);
	k_work_schedule(&data->poll, K_MSEC(100));
	return 0;
}

#define GT9271_DEFINE(n)                                                         \
	BUILD_ASSERT(DT_INST_REG_ADDR(n) == 0x5d || DT_INST_REG_ADDR(n) == 0x14); \
	static const struct gt9271_config cfg_##n = {                             \
		.common = INPUT_TOUCH_DT_INST_COMMON_CONFIG_INIT(n),              \
		.bus = I2C_DT_SPEC_INST_GET(n),                                    \
		.reset = GPIO_DT_SPEC_INST_GET(n, reset_gpios),                    \
		.irq = GPIO_DT_SPEC_INST_GET(n, irq_gpios),                        \
	};                                                                        \
	static struct gt9271_data data_##n;                                        \
	DEVICE_DT_INST_DEFINE(n, gt_init, NULL, &data_##n, &cfg_##n, POST_KERNEL, \
			      CONFIG_INPUT_INIT_PRIORITY, NULL);

DT_INST_FOREACH_STATUS_OKAY(GT9271_DEFINE)
