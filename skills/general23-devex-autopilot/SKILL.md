---
name: general23-devex-autopilot
description: Autonomous DevEx stabilization skill (General 23 Edition v23.4.0) — detects WindowsApps 0-byte Python aliases, executes multiline code in UTF-8 isolated harnesses, fixes pytest-asyncio loop scopes, strips UTF-8 BOM from JSON configs, and runs atomic git rebase/sync.
---

# General 23 DevEx Autopilot (Titanium Shield)

Use this skill whenever an environment, shell, Python runtime, JSON config, pytest suite, or git push hits friction:

1. **Runtime & Alias Check**: Call `host_detect_python_runtime` from `general23-host-shield` to verify `python` resolves to a native or `.venv` binary (never `WindowsApps`).
2. **Eliminate Shell Quoting Failures**: Never pass multiline or nested-quote scripts via inline `python -c` or `node -e`. Use `host_invoke_isolated_script` (ephemeral UTF-8 no-BOM execution with bounded timeout).
3. **JSON & UTF-8 BOM Repair**: Call `devex_validate_json_bom` with `fix_bom=true` when config files fail to parse on Windows.
4. **Pytest Asyncio Compliance**: Call `devex_repair_pytest_asyncio_scope` on Python repos hitting `asyncio_default_fixture_loop_scope` warnings/errors.
5. **Fast Network Pre-Flight**: Call `host_check_tcp_probe` (1500ms bound) before SSH or HTTP operations so dead hosts fail fast instead of hanging 120s.
6. **Atomic Git & PR Hygiene**: Use `devex_atomic_git_sync` and `devex_preflight_pr_lint` instead of blind `git push` commands.
