---
name: general23-wordpress-ephemeral-stage
description: Containerless WordPress plugin syntax & hook auditing skill (General 23 Edition v23.4.0) — validates PHP syntax and inventories actions, filters, and shortcodes without Docker/LAMP overhead.
---

# General 23 WordPress Ephemeral Stage & Auditor

Use this skill when authoring or releasing WordPress plugins without spinning up heavy Docker/LAMP stacks:

1. **Zero-Container Syntax & Hook Audit**: Call `devex_wp_syntax_audit` on the plugin directory to run `php -l` (when PHP CLI is installed) and extract every `add_action`, `add_filter`, and `add_shortcode` registration.
2. **BOM & Manifest Check**: Call `devex_validate_json_bom` on `block.json`, `composer.json`, or `package.json` manifests to prevent Windows UTF-8 BOM breakage.
