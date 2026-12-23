---
name: general23-conversation-scraper
description: Run Workflow B of General 23 Edition — deterministically scrape exported Gemini/chat transcripts (.md, .txt, .json, .html) for fenced code blocks and <FD_STATE_PACKET> checkpoints, hydrate bundled module archives, diff new code against modules, and verify integrity via zero-LLM CI.
---

# General 23 — Conversation Transcript Scraper & Self-Upgrade Workflow

Use this skill when the user wants to ingest an exported conversation transcript (`conversation_export.md` or `.html`/`.txt`/`.json`) into `${PLUGIN_ROOT}` or re-verify the General 23 Edition bundle.

## Commands (Windows PowerShell)

Use the verified local Python 3.14 runtime (`uv run python`):

1. **Scrape transcript & hydrate modules**:
   ```powershell
   & "uv run python" `
     "${PLUGIN_ROOT}\scripts\scrape_and_hydrate_general23.py" `
     --transcript "${PLUGIN_ROOT}\conversation_export.md" `
     --modules "${PLUGIN_ROOT}\modules" `
     --out "${PLUGIN_ROOT}\.antigravity_hydrated"
   ```
   - Extracts every fenced code block into `.antigravity_hydrated/scraped_blocks/`
   - Extracts every `<FD_STATE_PACKET>` checkpoint
   - Writes `.antigravity_hydrated/scrape_manifest.json` with SHA-256 hashes

2. **Review and integrate new blocks**:
   - Read `${PLUGIN_ROOT}\.antigravity_hydrated\scrape_manifest.json`
   - Diff new blocks against `${PLUGIN_ROOT}\.antigravity_hydrated\antigravity_general23_modules\`
   - Integrate any new MCP tools, hooks, prompts, or themes into both `${PLUGIN_ROOT}` and `${PLUGIN_ROOT}\`

3. **Run zero-LLM verification CI**:
   ```powershell
   & "uv run python" `
     "${PLUGIN_ROOT}\ci\verify_general23_edition.py"
   ```
   Confirm `"overall": "PASS"` before committing or repackaging the `.vsix`.

4. **Repackage `.vsix` (Workflow C)**:
   ```powershell
   Set-Location "${PLUGIN_ROOT}"
   npx --yes @vscode/vsce package --allow-missing-repository
   ```
