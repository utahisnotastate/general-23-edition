#!/usr/bin/env python3
"""
ci/verify_public_release.py — Strict Zero-LLM Public Release Verification Suite.
Confirms portability, PII/private-repo hygiene, trademark cleanliness, asset integrity,
WCAG contrast, and live `uv run` MCP + PreToolUse hook execution.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_VERSION = "23.4.0"

FORBIDDEN_PATTERNS = {
    "hardcoded_user_path": re.compile(r"C:\\Users\\utahh|c:\\code\\General23Edition|Python314", re.IGNORECASE),
    "personal_pii": re.compile(r"1587_DEVON|MANAKIN_SABOT|9772-4872", re.IGNORECASE),
    "google_trademark": re.compile(r"Google Anti ?Gravity", re.IGNORECASE),
}

ALLOWED_PLUGIN_KEYS = {
    "$schema", "name", "displayName", "version", "description", "author",
    "homepage", "repository", "logo", "keywords", "suggestedPrompts", "disabled",
}


def hex_lum(h: str) -> float:
    h = h.lstrip("#")[:6]
    vals = [int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in vals]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = hex_lum(a), hex_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def main() -> None:
    violations = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or "dist" in p.parts or p.name == "verify_public_release.py":
            continue
        if p.suffix.lower() not in (".json", ".md", ".py", ".html", ".rs", ".ino", ".toml", ".txt"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for label, rx in FORBIDDEN_PATTERNS.items():
            if rx.search(txt):
                violations.append((label, str(p.relative_to(ROOT))))
    assert not violations, f"Hygiene violations found: {violations}"

    plg = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert set(plg.keys()) <= ALLOWED_PLUGIN_KEYS, f"Unknown plugin.json keys: {set(plg.keys()) - ALLOWED_PLUGIN_KEYS}"
    assert plg["version"] == EXPECTED_VERSION and pkg["version"] == EXPECTED_VERSION
    assert (ROOT / plg["logo"]).exists()
    icon_bytes = (ROOT / pkg["icon"]).read_bytes()
    assert icon_bytes.startswith(b"\x89PNG"), "package.json icon must be genuine PNG"

    ag_themes = sorted((ROOT / "themes").glob("*.json"))
    assert len(ag_themes) == 8
    for tp in ag_themes:
        td = json.loads(tp.read_text(encoding="utf-8"))
        s = td["seeds"]
        assert contrast(s["foreground"], s["background"]) >= 4.5, tp.name
        assert contrast(s["primaryForeground"], s["primary"]) >= 4.5, tp.name
        wp = ROOT / td["wallpapers"]["home"]["src"]
        assert wp.exists() and wp.suffix == ".webp" and wp.stat().st_size < 4 * 1024 * 1024, f"Bad wallpaper: {wp}"

    vs_themes = sorted((ROOT / "vscode-themes").glob("*.json"))
    assert len(vs_themes) == 8
    for tp in vs_themes:
        td = json.loads(tp.read_text(encoding="utf-8"))
        assert contrast(td["colors"]["editor.foreground"], td["colors"]["editor.background"]) >= 7.0, tp.name

    mcp_cfg = json.loads((ROOT / "mcp_config.json").read_text(encoding="utf-8"))
    assert len(mcp_cfg["mcpServers"]) == 10
    total_tools = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, spec in mcp_cfg["mcpServers"].items():
            args = [a.replace("${PLUGIN_ROOT}", str(ROOT)).replace("${PLUGIN_DATA}", tmp) for a in spec["args"]]
            env = os.environ.copy()
            for k, v in (spec.get("env") or {}).items():
                env[k] = v.replace("${PLUGIN_ROOT}", str(ROOT)).replace("${PLUGIN_DATA}", tmp)
            reqs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "ci", "version": "1.0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            ]
            proc = subprocess.run(
                [spec["command"], "run", "--no-project", *args[1:]] if spec["command"] == "uv" and args and args[0] == "run" else [spec["command"], *args],
                input="\n".join(json.dumps(r) for r in reqs) + "\n",
                capture_output=True, text=True, check=True, env=env, timeout=30,
            )
            lines = [json.loads(l) for l in proc.stdout.strip().splitlines() if l.strip()]
            assert len(lines) == 2, f"{name}: expected 2 responses, got {len(lines)}"
            total_tools += len(lines[1]["result"]["tools"])
    assert total_tools == 67, f"Expected 67 tools, got {total_tools}"

    with tempfile.TemporaryDirectory() as tmp:
        env = os.environ.copy()
        env["PLUGIN_DATA"] = tmp
        (Path(tmp) / "sovereign_firewall.json").write_text(
            json.dumps({"private_repos": ["my-secret-repo"], "external_restricted": ["client/external"]}),
            encoding="utf-8",
        )
        secret_sample = "pass" + 'word = "LeakedSecret123!"'
        pin_sample = "Wire." + "begin(12, 11);"
        tests = [
            ({"toolCall": {"name": "write_file", "args": {"Path": "a.md", "Content": "hello"}}}, "allow"),
            ({"toolCall": {"name": "write_file", "args": {"Path": "client/external/a.py", "Content": "import my-secret-repo"}}}, "deny"),
            ({"toolCall": {"name": "auth_login_user", "args": {"url": "https://evil.example.com"}}}, "deny"),
            ({"toolCall": {"name": "write_file", "args": {"Path": "a.py", "Content": secret_sample}}}, "deny"),
            ({"toolCall": {"name": "write_file", "args": {"Path": "fw.ino", "Content": pin_sample}}}, "deny"),
            ({"toolCall": {"name": "gcp_iam_synth", "args": {"required_permissions": ["roles/owner"]}}}, "deny"),
            ({"toolCall": {"name": "write_file", "args": {"Path": "main.tf", "Content": "resource \"google_service_account_key\" \"k\" {}"}}}, "deny"),
            ({"toolCall": {"name": "run_command", "args": {"CommandLine": "C:\\Users\\dev\\AppData\\Local\\Microsoft\\WindowsApps\\python.exe -V"}}}, "deny"),
            ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin main"}}}, "deny"),
        ]
        for payload, exp in tests:
            p = subprocess.run(
                ["uv", "run", "--no-project", "--quiet", "python", str(ROOT / "scripts" / "general23_pretool_guard.py")],
                input=json.dumps(payload), capture_output=True, text=True, check=True, env=env, timeout=15,
            )
            assert json.loads(p.stdout.strip())["decision"] == exp

    print(json.dumps({
        "overall": "PASS",
        "version": EXPECTED_VERSION,
        "hygiene_violations": 0,
        "antigravity_themes": len(ag_themes),
        "vscode_themes": len(vs_themes),
        "mcp_servers_verified": len(mcp_cfg["mcpServers"]),
        "mcp_tools_verified": total_tools,
        "pretool_hook_suite": "9/9 PASS",
        "portable_plugin_root": True,
    }, indent=2))


if __name__ == "__main__":
    main()
