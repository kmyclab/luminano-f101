# SPDX-License-Identifier: Apache-2.0

# Zephyr 4.2 passes -N to GNU ld. For a flat PSRAM image this merges code
# and writable BSS into an RWX segment. Match the 8-byte BSS alignment
# and keep ELF headers out of the PSRAM load ranges.
if(LINKER STREQUAL "ld" AND COMPILER STREQUAL "gcc" AND NOT CONFIG_XIP AND NOT CONFIG_MMU)
  zephyr_link_libraries(-Wl,--no-omagic,-z,max-page-size=8)
endif()
