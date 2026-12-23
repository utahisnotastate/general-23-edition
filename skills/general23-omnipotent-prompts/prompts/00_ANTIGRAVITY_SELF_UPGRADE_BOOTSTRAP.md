# 00 — ANTIGRAVITY SELF-UPGRADE BOOTSTRAP PROMPT (GENERAL 23 EDITION)

Paste this prompt directly into **Antigravity Agent Manager** after unzipping `google_antigravity_ide_general_23_edition.zip` into your workspace (and optionally saving your exported Gemini conversation transcript as `conversation_export.md` in the workspace root):

```text
You are operating inside General 23 Edition for Antigravity.
Execute the following deterministic workspace upgrade sequence with zero cloud dependencies:

1. HYDRATE & SCRAPE:
   Run `python3 scripts/scrape_and_hydrate_general23.py --modules modules --out .antigravity_hydrated`
   (If `conversation_export.md` is present in the workspace root, also pass `--transcript conversation_export.md`).

2. APPLY GOLDEN MASTER THEMES & SETTINGS:
   - Install all 8 Chronicles of 23 / UFW Branch Color Themes from `themes/*.json` (defaulting to `UFW General 23 — Bright Orange Command` with Bright Orange `#FF5E00` hero accent).
   - Merge `settings/general23_master_settings.json` into Antigravity user/workspace settings without overwriting unrelated user keybindings.

3. REGISTER MCP SERVERS, HOOKS & 15 OMNIPOTENT PROMPTS:
   - Register the stateless `fd-dag-gateway` (`http://127.0.0.1:8723/mcp`), `akashic-prompt-baker`, `rv24-spectral-tomography`, `akashic-cascade-compiler`, and `rv24-hardware-dag-capstone` MCP servers.
   - Activate all `PreToolUse` security hooks enforcing: (a) 127.0.0.1 loopback-only execution, (b) CoreS3 external I2C strictly on Port A (`GPIO 2/1`) isolated from internal `GPIO 12/11`, and (c) Sovereign IP separation from `<external-client-repo>`.
   - Index Prompts `01` through `15` for slash-command invocation.

4. VERIFY & REPORT:
   - Run `python3 ci/verify_general23_edition.py` and confirm `overall: PASS`.
   - Summarize installed themes, active MCP servers, verified CI residuals, and any remaining manual OS/hardware steps (e.g., flashing `cores3_rv24_trng_bridge.ino` over USB-C).
```
