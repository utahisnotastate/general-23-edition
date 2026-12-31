---
name: general23-embedded-clean-flash
description: ESP32 / M5Stack CoreS3 silent-boot and clean-serial firmware auditing skill (General 23 Edition v23.4.0) — prevents CoreS3 internal I2C pin collisions, floating speaker boot-pops, and blocking delay() loops.
---

# General 23 Embedded Clean-Flash Auditor

Use this skill before building or flashing ESP32 / M5Stack CoreS3 firmware:

1. **Static Firmware Audit**: Call `devex_esp32_silent_boot_audit` on the firmware directory to flag:
   - CoreS3 internal I2C bus collisions (GPIO 12/11 reserved for internal AXP2101/BMI270 — external sensors must use Port A GPIO 2 SDA / GPIO 1 SCL).
   - Blocking `delay(>=1000)` calls in telemetry/comms loops (replace with `millis()` or FreeRTOS `vTaskDelay`).
   - Missing silent-boot speaker mute guards (`M5.Speaker.setVolume(0)` / `SetSpkEnable(false)` in `setup()`).
2. **Clean Serial Prep**: Ensure no zombie serial monitors hold the COM port before invoking `esptool` or PlatformIO upload.
