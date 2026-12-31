#!/usr/bin/env python3
"""
general23_host_shield_mcp.py — Host OS & Shell Stabilization Engine (Plugin 16)
General 23 Edition v23.4.0 ("Titanium Shield")

Zero-cloud, stdlib-only stdio MCP server (5 tools):
  1. host_detect_python_runtime   — Detects WindowsApps 0-byte Python alias hijacking & resolves clean native/venv Python.
  2. host_invoke_isolated_script  — Runs multiline Python/Node/PowerShell/PHP code via ephemeral UTF-8 (no BOM) temp file.
  3. host_unlink_locked_file      — Bounded-retry GC-assisted unlinker for transient Windows file/SQLite handle locks.
  4. host_inspect_system_telemetry— Emits a privacy-safe Markdown host/runtime context header (no usernames/private paths).
  5. host_check_tcp_probe         — Bounded fast TCP socket probe (default 1500ms) to prevent 120s SSH/HTTP hangs.
"""
from __future__ import annotations

import gc
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


def _find_native_python(workspace_dir: str = ".") -> dict[str, Any]:
    ws = Path(workspace_dir).resolve()
    candidates: list[str] = []
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python", "venv/Scripts/python.exe", "venv/bin/python"):
        p = ws / rel
        if p.exists():
            candidates.append(str(p))

    which_py = shutil.which("python") or ""
    which_py3 = shutil.which("python3") or ""
    windows_apps_hit = ("windowsapps" in which_py.lower()) or ("windowsapps" in which_py3.lower())

    path_entries = os.environ.get("PATH", "").split(os.pathsep)
    winapps_idx = next((i for i, e in enumerate(path_entries) if "windowsapps" in e.lower()), -1)

    recommended = candidates[0] if candidates else sys.executable
    return {
        "ok": True,
        "platform": platform.system(),
        "current_executable": sys.executable,
        "which_python": which_py,
        "windows_apps_alias_detected": windows_apps_hit,
        "windows_apps_path_index": winapps_idx,
        "venv_candidates": candidates,
        "recommended_python": recommended,
        "remediation": (
            "Prioritize your native Python install directory ahead of WindowsApps in User PATH "
            "or invoke via .venv/Scripts/python.exe / uv run python."
            if windows_apps_hit
            else "Native Python resolution is clean."
        ),
    }


def _invoke_isolated_script(
    runtime: str,
    code: str,
    args: list[str] | None = None,
    timeout_ms: int = 30000,
) -> dict[str, Any]:
    runtime = (runtime or "").lower().strip()
    if runtime not in ("py", "node", "ps1", "php"):
        return {"ok": False, "error": f"UNSUPPORTED_RUNTIME:{runtime}"}
    timeout_s = max(1.0, min(120.0, float(timeout_ms) / 1000.0))
    cli_args = [str(a) for a in (args or [])]
    ext = {"py": ".py", "node": ".mjs", "ps1": ".ps1", "php": ".php"}[runtime]

    with tempfile.TemporaryDirectory(prefix="g23_iso_") as tmpdir:
        script_path = Path(tmpdir) / f"isolated{ext}"
        script_path.write_text(code, encoding="utf-8")

        if runtime == "py":
            cmd = [sys.executable, "-u", str(script_path), *cli_args]
        elif runtime == "node":
            node_bin = shutil.which("node")
            if not node_bin:
                return {"ok": False, "error": "RUNTIME_NOT_FOUND:node"}
            cmd = [node_bin, str(script_path), *cli_args]
        elif runtime == "ps1":
            ps_bin = shutil.which("pwsh") or shutil.which("powershell")
            if not ps_bin:
                return {"ok": False, "error": "RUNTIME_NOT_FOUND:powershell"}
            cmd = [ps_bin, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path), *cli_args]
        else:
            php_bin = shutil.which("php")
            if not php_bin:
                return {"ok": False, "error": "RUNTIME_NOT_FOUND:php"}
            cmd = [php_bin, str(script_path), *cli_args]

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
            )
            return {
                "ok": proc.returncode == 0,
                "runtime": runtime,
                "exit_code": proc.returncode,
                "elapsed_ms": int((time.perf_counter() - t0) * 1000),
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "utf8_no_bom": True,
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "runtime": runtime,
                "error": f"TIMEOUT_EXCEEDED:{timeout_ms}ms",
                "elapsed_ms": int((time.perf_counter() - t0) * 1000),
            }


def _unlink_locked_file(path: str, max_retries: int = 6, delay_ms: int = 200, dry_run: bool = False) -> dict[str, Any]:
    target = Path(path).resolve()
    if not target.exists():
        return {"ok": True, "removed": False, "reason": "PATH_NOT_FOUND", "path": str(target)}
    if dry_run:
        return {"ok": True, "removed": False, "dry_run": True, "is_dir": target.is_dir(), "path": str(target)}

    retries = max(1, min(15, int(max_retries)))
    delay_s = max(0.05, min(2.0, float(delay_ms) / 1000.0))
    last_err = ""
    for attempt in range(1, retries + 1):
        try:
            gc.collect()
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
            return {"ok": True, "removed": True, "attempts": attempt, "path": str(target)}
        except OSError as exc:
            last_err = str(exc)
            time.sleep(delay_s)
    return {"ok": False, "removed": False, "attempts": retries, "error": last_err, "path": str(target)}


def _inspect_system_telemetry(workspace_dir: str = ".") -> dict[str, Any]:
    ws = Path(workspace_dir).resolve()
    node_ver = "Not Found"
    if shutil.which("node"):
        try:
            node_ver = subprocess.check_output(["node", "-v"], text=True, timeout=5).strip()
        except Exception:
            node_ver = "Error"
    uv_ver = "Not Found"
    if shutil.which("uv"):
        try:
            uv_ver = subprocess.check_output(["uv", "--version"], text=True, timeout=5).strip()
        except Exception:
            uv_ver = "Error"
    git_branch = "Non-Git"
    if (ws / ".git").exists() and shutil.which("git"):
        try:
            git_branch = subprocess.check_output(
                ["git", "-C", str(ws), "branch", "--show-current"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=5,
            ).strip() or "DETACHED"
        except Exception:
            git_branch = "Unknown"

    info = {
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": platform.python_version(),
        "node": node_ver,
        "uv": uv_ver,
        "git_branch": git_branch,
    }
    markdown = (
        "## Host Environment Context (Privacy-Safe)\n"
        f"- **OS / Arch:** {info['os']}\n"
        f"- **Runtimes:** Python {info['python']} | Node {info['node']} | {info['uv']}\n"
        f"- **Git Branch:** {info['git_branch']}\n"
    )
    return {"ok": True, "telemetry": info, "markdown": markdown}


def _check_tcp_probe(host: str, port: int, timeout_ms: int = 1500) -> dict[str, Any]:
    timeout_s = max(0.1, min(10.0, float(timeout_ms) / 1000.0))
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout_s):
            return {
                "ok": True,
                "reachable": True,
                "host": host,
                "port": int(port),
                "elapsed_ms": int((time.perf_counter() - t0) * 1000),
            }
    except OSError as exc:
        return {
            "ok": True,
            "reachable": False,
            "host": host,
            "port": int(port),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
            "reason": str(exc),
        }


TOOLS = [
    {
        "name": "host_detect_python_runtime",
        "description": "Audits PATH for WindowsApps 0-byte Python alias hijacking and resolves clean native/venv Python.",
        "inputSchema": {
            "type": "object",
            "properties": {"workspace_dir": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "host_invoke_isolated_script",
        "description": "Executes multiline Python/Node/PowerShell/PHP code inside an ephemeral UTF-8 (no BOM) temp file to eliminate shell quoting failures.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "runtime": {"type": "string", "enum": ["py", "node", "ps1", "php"]},
                "code": {"type": "string"},
                "args": {"type": "array", "items": {"type": "string"}},
                "timeout_ms": {"type": "integer", "default": 30000},
            },
            "required": ["runtime", "code"],
        },
    },
    {
        "name": "host_unlink_locked_file",
        "description": "Removes files or directories with GC + bounded retry sweeps to survive transient Windows file/SQLite locks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "max_retries": {"type": "integer", "default": 6},
                "delay_ms": {"type": "integer", "default": 200},
                "dry_run": {"type": "boolean", "default": False},
            },
            "required": ["path"],
        },
    },
    {
        "name": "host_inspect_system_telemetry",
        "description": "Emits a privacy-redacted Markdown host/runtime context header (OS, arch, Python, Node, uv, git branch).",
        "inputSchema": {
            "type": "object",
            "properties": {"workspace_dir": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "host_check_tcp_probe",
        "description": "Performs a bounded fast TCP socket reachability probe (default 1500ms) so agents never hang on dead SSH/HTTP hosts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "host": {"type": "string"},
                "port": {"type": "integer"},
                "timeout_ms": {"type": "integer", "default": 1500},
            },
            "required": ["host", "port"],
        },
    },
]


def dispatch(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "host_detect_python_runtime":
        return _find_native_python(args.get("workspace_dir", "."))
    if name == "host_invoke_isolated_script":
        return _invoke_isolated_script(
            args["runtime"], args["code"], args.get("args"), args.get("timeout_ms", 30000)
        )
    if name == "host_unlink_locked_file":
        return _unlink_locked_file(
            args["path"], args.get("max_retries", 6), args.get("delay_ms", 200), bool(args.get("dry_run", False))
        )
    if name == "host_inspect_system_telemetry":
        return _inspect_system_telemetry(args.get("workspace_dir", "."))
    if name == "host_check_tcp_probe":
        return _check_tcp_probe(args["host"], int(args["port"]), int(args.get("timeout_ms", 1500)))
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
                    "serverInfo": {"name": "general23-host-shield", "version": "23.4.0"},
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
