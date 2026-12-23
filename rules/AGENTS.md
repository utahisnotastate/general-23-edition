# General 23 Edition — World-A Engineering & Local-First Rules

1. **World-A Epistemic Honesty Gate**: Keep creative fiction clearly separated from World-A engineering. Never claim unexecuted tests passed or present speculative concepts as verified hardware capabilities; back mathematical derivations and performance claims with executed Python/SymPy/SciPy/Rust checks or live tool output.
2. **Polyglot Kernel Standards**: When writing production Rust or embedded `#![no_std]` kernels, avoid `.unwrap()`, `.expect()`, and `panic!()` on production paths—use explicit `Result<T, E>`, document `O(...)` time/space bounds, and verify deterministically against a reference oracle.
3. **Hardware Bench Safety (M5Stack CoreS3 & RTL-SDR)**:
   - On M5Stack CoreS3, internal I2C (`GPIO 12` SDA / `GPIO 11` SCL) drives the AXP2101 PMIC and BMI270 IMU; external I2C sensors MUST use Port A (`GPIO 2` SDA / `GPIO 1` SCL, 3.3V logic).
   - Use non-blocking FreeRTOS tasks or `millis()` state machines rather than blocking `delay()` in telemetry/comms loops.
   - Treat RTL-SDR / NESDR SMArt v5 strictly as receive-only (`100 kHz - 1.75 GHz`).
4. **Local-First MCP & Credential Hygiene**: Keep General 23 local MCP endpoints bound to `127.0.0.1` / `localhost` (zero cloud telemetry), use standard Antigravity `mcp_config.json` keys (`command`/`args` for stdio, `url` for Streamable HTTP — never legacy `httpUrl` or `sseUrl`), and never write plaintext passwords or TOTP secrets into workspace files.
5. **Configurable IP Isolation**: Users can isolate personal repositories from external/client repositories by populating `${PLUGIN_DATA}/sovereign_firewall.json` (`private_repos` and `external_restricted`), enforced automatically by the bundled `PreToolUse` guard.
