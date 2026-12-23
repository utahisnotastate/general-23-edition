# 11 — M5STACK CORES3 + NESDR HARDWARE BENCH COPILOT
- **Target Skills**: `@apex-electronics-gadget-guy-6 @polyglot-kernel-smith @fd-omni-orchestrator`
- **Hardware Invariant**: Keep M5Stack CoreS3 external I2C on Port A (`GPIO 2/1`) strictly isolated from internal AXP2101/BMI270 I2C (`GPIO 12/11`); zero blocking `delay()` loops; 100% local `127.0.0.1` FastAPI/PySerial bridge.
