---
name: general23-rv24-hardware-suite
description: Guide for using General 23 Edition's 5 local RV-24 / Akashic / SOTA MCP servers (30 tools), 4 subagents, 11 hydrated upgrade archives (236 files), #![no_std] Rust DSP kernels, M5Stack CoreS3 Port A firmware, NESDR SMArt v5 loopback bridge, and OpenSCAD dock.
---

# General 23 — RV-24 MCP, Rust Kernel & Hardware Suite

## Local Zero-Cloud MCP Servers (5 Servers, 30 Tools Active with this Plugin)

1. **`general23-akashic-prompt-baker`** (3 tools):
   - `compile_omnipotent_prompt` (Layer 23 Banach contraction prompt tightening)
   - `audit_prompt_coherence` (Layer 19 Cellular Sheaf U(1) Laplacian contradiction detector)
   - `route_gemini_skills_cascade` (Deterministic 3-layer Gemini Skill cascade router)
2. **`general23-rv24-spectral`** (6 tools):
   - `rv_sparse_trace_reconstructor` (Layer 1 Compressed Sensing ISTA + KL Negentropy)
   - `rv_causal_module_driver` (Layer 4 Discrete Lyapunov Balance + Transfer Entropy)
   - `rv_subrayleigh_jitter_koopman` (Layer 6 Root-MUSIC + Koopman EDMD)
   - `rv_hodge_deadlock_void_detector` (Layer 7 Combinatorial 1-Hodge Laplacian)
   - `rv_conformal_sla_certifier` (Layer 8 Split Conformal SLA Certifier)
   - `rv_berlekamp_prompt_vault` (Layer 22 Berlekamp-Welch F_257 Decoder)
3. **`general23-akashic-cascade`** (3 tools):
   - `compile_skill_cascade_dag` (3-stage Gemini Skill DAG router)
   - `bake_omnipotent_system_prompt_v2` (Akashic v2 prompt baker with Lagrange 40h weights)
   - `verify_prompt_conformal_budget` (Split Conformal token/latency bound)
4. **`general23-rv24-capstone`** (5 tools):
   - `rv_passive_noise_fdt_interferometer` (Layer 14 FDT Green's function retrieval)
   - `rv_bispectrum_closure_phase_debugger` (Layer 18 shift-invariant bispectrum)
   - `rv_lindblad_pqf_channel_auditor` (Layer 21 Lindblad-Choi CPTP auditor)
   - `rv_capon_mvdr_banach_observer` (Layer 23 Capon MVDR + Banach fixed-point observer)
   - `rv_cores3_nesdr_dag_bridge` (CoreS3 Port A GPIO 2/1 + NESDR local DAG handoff)
5. **`general23-sota-rv24-extended`** (13 tools):
   - `cusum_stream_monitor`, `d_optimal_next_probe`, `harmonic_graph_infer`, `symplectic_law_discover`
   - `maxent_szego_sdr_audit`, `standoff_dipole_localize`, `swarm_fisher_consensus`
   - `tsvf_causal_diamond_bvp`, `layer24_portfolio_optimizer`
   - `rv_codebase_rpca_log_sifter`, `rv_hidden_bug_causal_tracer`, `rv_schema_gromov_aligner`, `rv_code_intent_feynman_kac`
6. **`general23-akashic-auth-vault`** (Plugin 13, 9 tools):
   - `auth_register_user`, `auth_login_user`, `auth_verify_session`, `auth_rotate_refresh_token`, `auth_logout_session`
   - `auth_change_password`, `auth_verify_recovery_code`, `auth_audit_chain_verify`, `auth_vault_status`
   - Rust `#![no_std]` core: `${PLUGIN_ROOT}\akashic-horizon-auth-vault\rust_kernel\akashic_auth_consttime_kernel.rs`
   - CoreS3 MFA token firmware: `${PLUGIN_ROOT}\akashic-horizon-auth-vault\firmware\cores3_akashic_auth_token.ino` (Port A `GPIO 2/1`)
   - Offline Auth Cockpit UI: `${PLUGIN_ROOT}\akashic-horizon-auth-vault\ui\akashic_auth_cockpit.html`
7. **`general23-akashic-omnifill-oracle`** (Plugin 14, 7 tools):
   - `omnifill_ingest_context`, `omnifill_query_context`, `omnifill_live_snapshot`, `omnifill_synthesize_form`
   - `omnifill_upgrade_input`, `omnifill_record_feedback`, `omnifill_oracle_status`
   - Rust `#![no_std]` core: `${PLUGIN_ROOT}\akashic-horizon-omnifill-oracle\rust_kernel\omnifill_bm25_conformal_kernel.rs`
   - Offline OmniFill Cockpit UI: `${PLUGIN_ROOT}\akashic-horizon-omnifill-oracle\ui\akashic_omnifill_cockpit.html`

## Bundled Subagents (`agents/*.md`)
- `general23-apex-architect`
- `general23-guardian-auditor`
- `general23-rv24-verifier`
- `general23-hw-copilot`

## Hydrated Source Artifacts (`${PLUGIN_ROOT}\.antigravity_hydrated\antigravity_general23_modules\`)

- **Rust `#![no_std]` Kernels**: `zeo_hook_kernel.rs`, `zeo_rpca_huber_kernel.rs`, `zeo_koopman_sr_kernel.rs`, `zeo_mvdr_banach_kernel.rs`, `zeo_berlekamp_cusum_kernel.rs`, `banach_mvdr_capstone_kernel.rs`, `akashic_prompt_feynman_kernel.rs`, `berlekamp_hodge_conformal_kernel.rs`, `mvdr_banach_fdt_kernel.rs`.
- **M5Stack CoreS3 Firmware**: `11_akashic_prompt_baker_batch3_capstone.../zeo-rv24-hardware-dag-capstone/firmware/cores3_rv24_trng_bridge.ino` and `02_ide_core_batch2.../firmware/cores3_antigravity_probe/cores3_antigravity_probe.ino` (strictly Port A `GPIO 2` SDA / `GPIO 1` SCL; never internal `GPIO 12/11`).
- **3D Printable Dock**: `03_ide_core_batch3.../cad/cores3_rtlsdr_antigravity_dock.scad`.
- **Offline HTML Dashboards**: `${PLUGIN_ROOT}\ui\general23_theme_gallery.html`, `akashic_prompt_forge_v2.html`, and `rv24_omnipotent_cockpit.html`.
