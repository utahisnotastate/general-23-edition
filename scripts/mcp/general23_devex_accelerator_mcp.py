#!/usr/bin/env python3
"""
general23_devex_accelerator_mcp.py — Autonomous DevEx Automation Engine (Plugin 17)
General 23 Edition v23.4.0 ("Titanium Shield")

Zero-cloud, stdlib-only stdio MCP server (8 tools):
  1. devex_sync_mcp_workspace_configs — Discovers local MCP servers and synthesizes schema-compliant mcpServers JSON.
  2. devex_repair_pytest_asyncio_scope— Idempotently injects asyncio_mode & asyncio_default_fixture_loop_scope into pytest.ini.
  3. devex_atomic_git_sync            — Atomic git status/commit/pull-rebase-autostash check to prevent non-fast-forward errors.
  4. devex_preflight_pr_lint          — Pre-flight branch hygiene check + diffstat + structured Markdown PR summary generator.
  5. devex_wp_syntax_audit            — Containerless PHP syntax & WordPress hook/filter/shortcode auditor.
  6. devex_esp32_silent_boot_audit    — Audits ESP32/CoreS3 firmware for boot-pop speaker hazards & internal I2C pin collisions.
  7. devex_validate_json_bom          — Detects and optionally strips UTF-8 BOM & reports exact JSON parse errors.
  8. devex_generate_subagent_manifest — Synthesizes a valid Antigravity subagent Markdown manifest.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _sync_mcp_workspace_configs(workspace_root: str, max_depth: int = 2) -> dict[str, Any]:
    root = Path(workspace_root).resolve()
    if not root.exists():
        return {"ok": False, "error": f"WORKSPACE_NOT_FOUND:{root}"}
    servers: dict[str, Any] = {}
    for p in sorted(root.rglob("*mcp*.py")):
        try:
            rel_parts = p.relative_to(root).parts
        except ValueError:
            continue
        if len(rel_parts) > max_depth + 2:
            continue
        if any(skip in rel_parts for skip in (".venv", "venv", "node_modules", "__pycache__", ".git", "dist")):
            continue
        srv_name = p.stem.replace("_", "-")
        servers[srv_name] = {
            "command": "uv",
            "args": ["run", "--quiet", "python", str(p)],
            "env": {"PYTHONUNBUFFERED": "1"},
        }
    return {
        "ok": True,
        "workspace_root": str(root),
        "discovered_count": len(servers),
        "config": {"mcpServers": servers},
    }


def _repair_pytest_asyncio_scope(project_root: str, default_scope: str = "function", dry_run: bool = False) -> dict[str, Any]:
    root = Path(project_root).resolve()
    if not root.exists():
        return {"ok": False, "error": f"PROJECT_NOT_FOUND:{root}"}
    if default_scope not in ("function", "class", "module", "package", "session"):
        return {"ok": False, "error": f"INVALID_SCOPE:{default_scope}"}
    ini = root / "pytest.ini"
    if ini.exists():
        content = ini.read_text(encoding="utf-8", errors="replace")
        if "asyncio_default_fixture_loop_scope" in content:
            return {"ok": True, "action": "already_compliant", "path": str(ini)}
        updated = content.rstrip() + f"\nasyncio_mode = auto\nasyncio_default_fixture_loop_scope = {default_scope}\n"
        if not dry_run:
            ini.write_text(updated, encoding="utf-8")
        return {"ok": True, "action": "would_update" if dry_run else "updated", "path": str(ini)}
    created = f"[pytest]\nasyncio_mode = auto\nasyncio_default_fixture_loop_scope = {default_scope}\n"
    if not dry_run:
        ini.write_text(created, encoding="utf-8")
    return {"ok": True, "action": "would_create" if dry_run else "created", "path": str(ini)}


def _atomic_git_sync(repo_path: str, commit_message: str = "chore: autonomous checkpoint", auto_push: bool = False, dry_run: bool = True) -> dict[str, Any]:
    repo = Path(repo_path).resolve()
    if not (repo / ".git").exists():
        return {"ok": False, "error": f"NOT_A_GIT_REPO:{repo}"}
    status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True, timeout=15)
    branch = subprocess.run(["git", "-C", str(repo), "branch", "--show-current"], capture_output=True, text=True, timeout=15).stdout.strip()
    dirty = bool(status.stdout.strip())
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "branch": branch,
            "dirty_files": len([l for l in status.stdout.splitlines() if l.strip()]),
            "planned_steps": [
                "git add -A && git commit" if dirty else "working tree clean",
                "git pull --rebase --autostash" if auto_push else "local commit only",
                f"git push origin {branch}" if auto_push else "skip push",
            ],
        }
    if dirty:
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, timeout=30)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", commit_message], check=True, timeout=30)
    if auto_push:
        pull = subprocess.run(["git", "-C", str(repo), "pull", "--rebase", "--autostash", "origin", branch], capture_output=True, text=True, timeout=45)
        if pull.returncode != 0:
            subprocess.run(["git", "-C", str(repo), "rebase", "--abort"], capture_output=True, timeout=15)
            return {"ok": False, "error": "REBASE_CONFLICT", "stderr": pull.stderr}
        push = subprocess.run(["git", "-C", str(repo), "push", "origin", branch], capture_output=True, text=True, timeout=45)
        if push.returncode != 0:
            return {"ok": False, "error": "PUSH_FAILED", "stderr": push.stderr}
    return {"ok": True, "branch": branch, "committed": dirty, "pushed": auto_push}


def _preflight_pr_lint(repo_path: str, base_branch: str = "main") -> dict[str, Any]:
    repo = Path(repo_path).resolve()
    if not (repo / ".git").exists():
        return {"ok": False, "error": f"NOT_A_GIT_REPO:{repo}"}
    branch = subprocess.run(["git", "-C", str(repo), "branch", "--show-current"], capture_output=True, text=True, timeout=10).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True, timeout=10).stdout.strip()
    commits = subprocess.run(["git", "-C", str(repo), "log", f"{base_branch}..HEAD", "--oneline"], capture_output=True, text=True, timeout=10).stdout.strip()
    diffstat = subprocess.run(["git", "-C", str(repo), "diff", "--stat", f"{base_branch}..HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
    warnings: list[str] = []
    if branch in ("main", "master"):
        warnings.append(f"On protected base branch '{branch}'; create a feature branch before opening a PR.")
    if dirty:
        warnings.append("Uncommitted changes detected in working tree.")
    pr_body = (
        "## Pre-Flight Quality Summary\n\n"
        f"**Branch:** `{branch}` -> `{base_branch}`\n\n"
        f"### Commits\n```\n{commits or '(none ahead of base)'}\n```\n\n"
        f"### Diff Stat\n```\n{diffstat or '(no diff)'}\n```\n"
    )
    return {"ok": True, "ready": len(warnings) == 0, "branch": branch, "warnings": warnings, "pr_body_markdown": pr_body}


def _wp_syntax_audit(plugin_dir: str) -> dict[str, Any]:
    pdir = Path(plugin_dir).resolve()
    if not pdir.exists():
        return {"ok": False, "error": f"PLUGIN_DIR_NOT_FOUND:{pdir}"}
    php_files = sorted(pdir.rglob("*.php"))
    php_bin = shutil.which("php")
    hooks: list[str] = []
    filters: list[str] = []
    shortcodes: list[str] = []
    lint_errors: list[dict[str, str]] = []
    hook_rx = re.compile(r"add_action\(\s*['\"]([^'\"]+)['\"]")
    filter_rx = re.compile(r"add_filter\(\s*['\"]([^'\"]+)['\"]")
    sc_rx = re.compile(r"add_shortcode\(\s*['\"]([^'\"]+)['\"]")

    for pf in php_files:
        txt = pf.read_text(encoding="utf-8", errors="replace")
        hooks.extend(hook_rx.findall(txt))
        filters.extend(filter_rx.findall(txt))
        shortcodes.extend(sc_rx.findall(txt))
        if php_bin:
            res = subprocess.run([php_bin, "-l", str(pf)], capture_output=True, text=True, timeout=15)
            if res.returncode != 0:
                lint_errors.append({"file": str(pf.relative_to(pdir)), "error": (res.stdout + res.stderr).strip()})

    return {
        "ok": len(lint_errors) == 0,
        "php_files_scanned": len(php_files),
        "php_cli_available": bool(php_bin),
        "lint_errors": lint_errors,
        "actions": sorted(set(hooks)),
        "filters": sorted(set(filters)),
        "shortcodes": sorted(set(shortcodes)),
    }


def _esp32_silent_boot_audit(firmware_dir: str) -> dict[str, Any]:
    fdir = Path(firmware_dir).resolve()
    if not fdir.exists():
        return {"ok": False, "error": f"FIRMWARE_DIR_NOT_FOUND:{fdir}"}
    files = [p for p in sorted(fdir.rglob("*")) if p.suffix.lower() in (".ino", ".cpp", ".c", ".h")]
    findings: list[dict[str, str]] = []
    bad_i2c_rx = re.compile("Wire\\.begin\\(\\s*" + "12" + "\\s*,\\s*" + "11" + "\\s*\\)")
    delay_rx = re.compile(r"\bdelay\(\s*(\d{4,})\s*\)")
    spk_mute_rx = re.compile(r"SetSpkEnable\(\s*false\s*\)|Speaker\.end\(\)|M5\.Speaker\.setVolume\(\s*0\s*\)", re.I)

    has_speaker_mute = False
    for f in files:
        txt = f.read_text(encoding="utf-8", errors="replace")
        rel = str(f.relative_to(fdir))
        if bad_i2c_rx.search(txt):
            findings.append({"severity": "P0", "file": rel, "issue": "CoreS3 internal I2C collision on GPIO 12/11. Use external Port A GPIO 2 (SDA) / GPIO 1 (SCL)."})
        if delay_rx.search(txt):
            findings.append({"severity": "P1", "file": rel, "issue": "Blocking delay(>=1000ms) detected. Replace with millis() state machine or FreeRTOS vTaskDelay."})
        if spk_mute_rx.search(txt):
            has_speaker_mute = True

    if files and not has_speaker_mute:
        findings.append({
            "severity": "P2",
            "file": "(project)",
            "issue": "No explicit silent-boot speaker mute guard found (add M5.Speaker.setVolume(0) / SetSpkEnable(false) in setup()).",
        })
    return {"ok": True, "files_scanned": len(files), "findings": findings, "clean": len(findings) == 0}


def _validate_json_bom(file_path: str, fix_bom: bool = False) -> dict[str, Any]:
    p = Path(file_path).resolve()
    if not p.exists():
        return {"ok": False, "error": f"FILE_NOT_FOUND:{p}"}
    raw = p.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8", errors="replace") if has_bom else raw.decode("utf-8", errors="replace")
    try:
        json.loads(text)
        valid_json = True
        parse_error = ""
    except json.JSONDecodeError as exc:
        valid_json = False
        parse_error = f"line {exc.lineno} col {exc.colno}: {exc.msg}"

    fixed = False
    if has_bom and fix_bom:
        p.write_text(text, encoding="utf-8")
        fixed = True

    return {
        "ok": valid_json and (not has_bom or fixed),
        "path": str(p),
        "had_utf8_bom": has_bom,
        "bom_stripped": fixed,
        "valid_json": valid_json,
        "parse_error": parse_error,
    }


def _generate_subagent_manifest(agent_name: str, role_title: str, mission: str, allowed_tools: list[str] | None = None) -> dict[str, Any]:
    slug = re.sub(r"[^a-z0-9-]+", "-", agent_name.lower()).strip("-")
    tools_list = allowed_tools or []
    tools_md = "\n".join(f"- `{t}`" for t in tools_list) if tools_list else "- Standard workspace tools"
    md = (
        f"---\n"
        f"name: {slug}\n"
        f"description: {role_title}\n"
        f"---\n\n"
        f"# {role_title}\n\n"
        f"## Mission\n{mission}\n\n"
        f"## Preferred Tools\n{tools_md}\n\n"
        f"## World-A Invariants\n"
        f"- Local-first deterministic verification before claiming completion.\n"
        f"- Never persist plaintext credentials or bypass security guards.\n"
    )
    return {"ok": True, "slug": slug, "filename": f"{slug}.md", "markdown": md}


TOOLS = [
    {
        "name": "devex_sync_mcp_workspace_configs",
        "description": "Discovers local MCP servers under a workspace root and emits schema-compliant mcpServers JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace_root": {"type": "string"},
                "max_depth": {"type": "integer", "default": 2},
            },
            "required": ["workspace_root"],
        },
    },
    {
        "name": "devex_repair_pytest_asyncio_scope",
        "description": "Idempotently injects asyncio_mode=auto and asyncio_default_fixture_loop_scope into pytest.ini.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_root": {"type": "string"},
                "default_scope": {"type": "string", "enum": ["function", "class", "module", "package", "session"], "default": "function"},
                "dry_run": {"type": "boolean", "default": False},
            },
            "required": ["project_root"],
        },
    },
    {
        "name": "devex_atomic_git_sync",
        "description": "Atomic git status/commit/pull-rebase-autostash workflow to prevent non-fast-forward rejections.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "commit_message": {"type": "string", "default": "chore: autonomous checkpoint"},
                "auto_push": {"type": "boolean", "default": False},
                "dry_run": {"type": "boolean", "default": True},
            },
            "required": ["repo_path"],
        },
    },
    {
        "name": "devex_preflight_pr_lint",
        "description": "Pre-flight branch hygiene check + diffstat + structured Markdown PR summary generator.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "base_branch": {"type": "string", "default": "main"},
            },
            "required": ["repo_path"],
        },
    },
    {
        "name": "devex_wp_syntax_audit",
        "description": "Containerless PHP syntax linter and WordPress add_action/add_filter/add_shortcode auditor.",
        "inputSchema": {
            "type": "object",
            "properties": {"plugin_dir": {"type": "string"}},
            "required": ["plugin_dir"],
        },
    },
    {
        "name": "devex_esp32_silent_boot_audit",
        "description": "Audits ESP32/CoreS3 firmware for boot-pop speaker hazards, blocking delays, and internal I2C pin collisions.",
        "inputSchema": {
            "type": "object",
            "properties": {"firmware_dir": {"type": "string"}},
            "required": ["firmware_dir"],
        },
    },
    {
        "name": "devex_validate_json_bom",
        "description": "Detects and optionally strips UTF-8 BOM and reports exact JSON line/column parse errors.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string"},
                "fix_bom": {"type": "boolean", "default": False},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "devex_generate_subagent_manifest",
        "description": "Synthesizes a standardized Antigravity subagent Markdown definition.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_name": {"type": "string"},
                "role_title": {"type": "string"},
                "mission": {"type": "string"},
                "allowed_tools": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["agent_name", "role_title", "mission"],
        },
    },
]


def dispatch(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "devex_sync_mcp_workspace_configs":
        return _sync_mcp_workspace_configs(args["workspace_root"], int(args.get("max_depth", 2)))
    if name == "devex_repair_pytest_asyncio_scope":
        return _repair_pytest_asyncio_scope(args["project_root"], args.get("default_scope", "function"), bool(args.get("dry_run", False)))
    if name == "devex_atomic_git_sync":
        return _atomic_git_sync(args["repo_path"], args.get("commit_message", "chore: autonomous checkpoint"), bool(args.get("auto_push", False)), bool(args.get("dry_run", True)))
    if name == "devex_preflight_pr_lint":
        return _preflight_pr_lint(args["repo_path"], args.get("base_branch", "main"))
    if name == "devex_wp_syntax_audit":
        return _wp_syntax_audit(args["plugin_dir"])
    if name == "devex_esp32_silent_boot_audit":
        return _esp32_silent_boot_audit(args["firmware_dir"])
    if name == "devex_validate_json_bom":
        return _validate_json_bom(args["file_path"], bool(args.get("fix_bom", False)))
    if name == "devex_generate_subagent_manifest":
        return _generate_subagent_manifest(args["agent_name"], args["role_title"], args["mission"], args.get("allowed_tools"))
    return {"ok": False, "error": f"UNKNOWN_TOOL:{name}"}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        if "id" not in req:
            continue
        rid = req.get("id")
        method = req.get("method")
        params = req.get("params") or {}
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "general23-devex-accelerator", "version": "23.4.0"},
                    "capabilities": {"tools": {}},
                },
            }
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {}}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            out = dispatch(params["name"], params.get("arguments") or {})
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(out)}]}}
        else:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
