/*
 * SPDX-License-Identifier: Apache-2.0
 */

#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

static const struct gpio_dt_spec led = GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios);

int main(void)
{
	int ret;

	if (!gpio_is_ready_dt(&led)) {
		printk("USR GPIO unavailable\n");
		return -ENODEV;
	}

	ret = gpio_pin_configure_dt(&led, GPIO_OUTPUT_INACTIVE);
	if (ret < 0) {
		printk("USR configuration failed (%d)\n", ret);
		return ret;
	}

	for (bool on = true; ; on = !on) {
		ret = gpio_pin_set_dt(&led, on);
		if (ret < 0) {
			printk("USR write failed (%d)\n", ret);
			return ret;
		}

		printk("USR %s\n", on ? "ON" : "OFF");
		k_msleep(500);
	}
}
