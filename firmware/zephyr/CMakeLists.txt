# SPDX-License-Identifier: Apache-2.0
if(CONFIG_INPUT_GT9271 OR CONFIG_LUMINANO_LVGL_PAGE_FLIP)
  zephyr_library()
  zephyr_library_sources_ifdef(CONFIG_INPUT_GT9271 ../drivers/input/input_gt9271.c)
  zephyr_library_sources_ifdef(CONFIG_LUMINANO_LVGL_PAGE_FLIP ../drivers/display/lvgl_page_flip.c)
endif()
