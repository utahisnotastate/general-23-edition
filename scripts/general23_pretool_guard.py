#!/usr/bin/env python3
"""
General 23 Edition — Portable Native Antigravity PreToolUse Guard.
Follows Antigravity's strict camelCase protojson hook contract (exit 0 + JSON decision).

Enforces:
  1. Configurable Sovereign IP Isolation: reads `${PLUGIN_DATA}/sovereign_firewall.json`
     so each user can isolate their own private repositories from client/external repos.
  2. M5Stack CoreS3 external I2C Port A (GPIO 2/1) lock — protects internal GPIO 12/11.
  3. MCP config hygiene — blocks deprecated `httpUrl`/`sseUrl` keys in `mcp_config.json`.
  4. Auth Vault protections — blocks plaintext credential leaks (`PLAINTEXT_SECRET_DENY`)
     and blocks external non-loopback endpoints on `auth_*` tools (`ZERO_CLOUD_DENY`).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

EXT_AUTH_URL_RE = re.compile(r"https?://(?!127\.0\.0\.1|localhost)", re.IGNORECASE)
SECRET_LEAK_RE = re.compile(
    r'(password|totp_secret|pwd_hash_hex)\s*[:=]\s*\\?["\'][^"\'\\]{6,}',
    re.IGNORECASE,
)
BAD_WIRE_PIN_RE = re.compile(r"Wire\.begin\(\s*12\s*,\s*11\s*\)", re.IGNORECASE)
SENSITIVE_AUTOFILL_RE = re.compile(
    r'"(ssn|credit_card|cvv|password|private_key)"\s*:\s*"[^"]+"',
    re.IGNORECASE,
)
GCP_FORBIDDEN_IAM_RE = re.compile(
    r'(google_service_account_key|iam\.serviceAccountKeys\.create|roles/owner|roles/editor)',
    re.IGNORECASE,
)
WINAPPS_PYTHON_RE = re.compile(
    r"Microsoft[\\/]WindowsApps[\\/]python3?\.exe",
    re.IGNORECASE,
)
FORCE_PUSH_PROTECTED_RE = re.compile(
    r"\bgit\s+push\b[^\n]*(?:--force(?:-with-lease)?|\s-f\b)[^\n]*\b(main|master)\b|\bgit\s+push\b[^\n]*\b(main|master)\b[^\n]*(?:--force(?:-with-lease)?|\s-f\b)",
    re.IGNORECASE,
)


def load_firewall_rules() -> tuple[list[str], list[str]]:
    data_dir = os.environ.get("PLUGIN_DATA")
    if not data_dir:
        return [], []
    cfg_path = Path(data_dir) / "sovereign_firewall.json"
    if not cfg_path.exists():
        try:
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            template = {
                "_comment": "Add lowercase substrings of your private repos and external/client repos to block cross-contamination.",
                "private_repos": [],
                "external_restricted": [],
            }
            cfg_path.write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        return [], []
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        priv = [str(x).lower() for x in data.get("private_repos", []) if str(x).strip()]
        ext = [str(x).lower() for x in data.get("external_restricted", []) if str(x).strip()]
        return priv, ext
    except Exception:
        return [], []


def evaluate(payload: dict[str, Any]) -> dict[str, str]:
    tool_call = payload.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "")
    tool_args = tool_call.get("args") or {}
    workspaces = payload.get("workspacePaths") or []
    cwd = str(payload.get("cwd") or "")

    args_blob = json.dumps(tool_args, ensure_ascii=False).lower()
    ws_blob = " ".join(str(w) for w in workspaces).lower() + " " + cwd.lower()

    private_repos, external_restricted = load_firewall_rules()
    if private_repos and external_restricted:
        in_external = any(marker in ws_blob or marker in args_blob for marker in external_restricted)
        if in_external:
            for repo in private_repos:
                if repo in args_blob:
                    return {
                        "decision": "deny",
                        "reason": (
                            f"SOVEREIGN_IP_ISOLATION_DENY: Blocked tool '{tool_name}' referencing "
                            f"private repo '{repo}' inside a restricted external workspace."
                        ),
                    }

    if isinstance(tool_args, dict):
        sda = tool_args.get("i2c_sda")
        scl = tool_args.get("i2c_scl")
        if sda in (11, 12, "11", "12") or scl in (11, 12, "11", "12"):
            return {
                "decision": "deny",
                "reason": (
                    "HARDWARE_PIN_DENY: CoreS3 GPIO 12/11 is reserved for internal AXP2101/BMI270 I2C bus. "
                    "Use external Port A (GPIO 2 SDA / GPIO 1 SCL)."
                ),
            }

    if tool_name in ("write_file", "edit_file") and isinstance(tool_args, dict):
        path = str(tool_args.get("Path") or tool_args.get("path") or "").lower()
        content = str(tool_args.get("Content") or tool_args.get("Replacement") or "")
        if path.endswith("mcp_config.json"):
            if '"httpUrl"' in content or '"sseUrl"' in content:
                return {
                    "decision": "deny",
                    "reason": (
                        "MCP_SCHEMA_DENY: Deprecated 'httpUrl'/'sseUrl' key detected in mcp_config.json. "
                        "Use 'url' for Streamable HTTP or 'command'/'args' for stdio."
                    ),
                }
        if SECRET_LEAK_RE.search(content):
            return {
                "decision": "deny",
                "reason": "PLAINTEXT_SECRET_DENY: Refusing to persist plaintext credentials in workspace files.",
            }
        if BAD_WIRE_PIN_RE.search(content):
            return {
                "decision": "deny",
                "reason": (
                    "HARDWARE_PIN_DENY: CoreS3 internal I2C bus (GPIO 12/11) is protected; "
                    "use external Port A (GPIO 2 SDA / GPIO 1 SCL)."
                ),
            }

    if tool_name.startswith(("auth_", "omnifill_", "gcp_")) or any(
        k in tool_name for k in ("akashic-auth-vault", "akashic-omnifill", "gcp-finops")
    ):
        if EXT_AUTH_URL_RE.search(args_blob):
            return {
                "decision": "deny",
                "reason": "ZERO_CLOUD_DENY: External non-loopback endpoint blocked. Use 127.0.0.1 / local SQLite.",
            }
    if tool_name.startswith("gcp_") or "gcp-finops" in tool_name:
        if GCP_FORBIDDEN_IAM_RE.search(args_blob):
            return {
                "decision": "deny",
                "reason": "GCP_LEAST_PRIV_DENY: Blocked primitive role (roles/owner, roles/editor) or downloadable SA JSON key; use keyless WIF OIDC.",
            }
    if tool_name in ("write_file", "edit_file") and isinstance(tool_args, dict):
        path_tf = str(tool_args.get("Path") or tool_args.get("path") or "").lower()
        content_tf = str(tool_args.get("Content") or tool_args.get("Replacement") or "")
        if path_tf.endswith(".tf") and GCP_FORBIDDEN_IAM_RE.search(content_tf):
            return {
                "decision": "deny",
                "reason": "GCP_LEAST_PRIV_DENY: Refusing to emit OpenTofu/Terraform HCL with primitive roles or google_service_account_key; use keyless WIF OIDC.",
            }
    if tool_name.startswith("omnifill_") or "akashic-omnifill" in tool_name:
        if SENSITIVE_AUTOFILL_RE.search(json.dumps(tool_args, ensure_ascii=False)):
            return {
                "decision": "deny",
                "reason": "SENSITIVE_AUTOFILL_DENY: Human approval required before auto-submitting credential/PII fields.",
            }

    if tool_name in ("run_command", "execute_command", "run_terminal_command") and isinstance(tool_args, dict):
        cmd_str = str(tool_args.get("CommandLine") or tool_args.get("command") or "")
        if WINAPPS_PYTHON_RE.search(cmd_str):
            return {
                "decision": "deny",
                "reason": "WINAPPS_ALIAS_DENY: Blocked 0-byte WindowsApps python alias; use .venv/Scripts/python.exe or uv run python.",
            }
        if FORCE_PUSH_PROTECTED_RE.search(cmd_str):
            return {
                "decision": "deny",
                "reason": "FORCE_PUSH_DENY: Destructive git force-push to main/master blocked; use devex_atomic_git_sync.",
            }

    return {"decision": "allow"}


def main() -> int:
    try:
        raw = sys.stdin.read().strip()
        payload = json.loads(raw) if raw else {}
        result = evaluate(payload)
    except Exception:
        result = {"decision": "allow"}
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
