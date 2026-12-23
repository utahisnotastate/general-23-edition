#!/usr/bin/env python3
"""
General 23 Edition — Unified SOTA & RV-24 Extended MCP Server (JSON-RPC 2.0 over stdio).
Consolidates all unique tools from General 23 Modules 05–09 into one lean local process:
  1. cusum_stream_monitor
  2. d_optimal_next_probe
  3. harmonic_graph_infer
  4. symplectic_law_discover
  5. maxent_szego_sdr_audit
  6. standoff_dipole_localize
  7. swarm_fisher_consensus
  8. tsvf_causal_diamond_bvp
  9. layer24_portfolio_optimizer
  10. rv_codebase_rpca_log_sifter
  11. rv_hidden_bug_causal_tracer
  12. rv_schema_gromov_aligner
  13. rv_code_intent_feynman_kac
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict

SERVER_INFO = {"name": "general23-sota-rv24-extended", "version": "23.0.0"}
SOTA_DIR = Path(__file__).resolve().parent / "sota"


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, str(SOTA_DIR / filename))
    mod = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


_berlekamp = _load("berlekamp_cusum_mcp.py", "g23_berlekamp")
_active_probe = _load("active_probe_mcp.py", "g23_active_probe")
_fdt_symp = _load("fdt_symplectic_mcp.py", "g23_fdt_symp")
_cores3_sdr = _load("cores3_sdr_mcp.py", "g23_cores3_sdr")
_swarm_conf = _load("swarm_conformal_mcp.py", "g23_swarm_conf")
_chrono = _load("chrono_banach_mcp.py", "g23_chrono")
_rv24_ext = _load("rv24_ide_extender_mcp.py", "g23_rv24_ext")

TOOLS: Dict[str, Dict[str, Any]] = {
    "cusum_stream_monitor": {
        "description": "Sequential Page CUSUM drift and anomaly change-point detector over streaming metrics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "samples": {"type": "array", "items": {"type": "number"}},
                "mu0": {"type": "number", "default": 0.0},
                "mu1": {"type": "number", "default": 1.5},
                "sigma": {"type": "number", "default": 1.0},
                "threshold_h": {"type": "number", "default": 5.0},
            },
            "required": ["samples"],
        },
        "fn": lambda a: _berlekamp.cusum_stream_monitor(
            samples=[float(x) for x in a.get("samples", [0.0, 0.1, 2.0, 2.5, 3.0])],
            mu0=float(a.get("mu0", 0.0)),
            mu1=float(a.get("mu1", 1.5)),
            sigma=float(a.get("sigma", 1.0)),
            threshold_h=float(a.get("threshold_h", 5.0)),
        ),
    },
    "d_optimal_next_probe": {
        "description": "Select the D-optimal next active diagnostic probe maximizing Fisher information determinant.",
        "inputSchema": {"type": "object", "properties": {"n_candidates": {"type": "integer", "default": 8}, "dim": {"type": "integer", "default": 4}}},
        "fn": lambda a: _active_probe.op_d_optimal_next_probe(a),
    },
    "harmonic_graph_infer": {
        "description": "Infer latent interior node potentials on a dependency graph via harmonic Dirichlet extension.",
        "inputSchema": {"type": "object", "properties": {"n_nodes": {"type": "integer", "default": 8}}},
        "fn": lambda a: _active_probe.op_harmonic_graph_infer(a),
    },
    "symplectic_law_discover": {
        "description": "Discover and verify symplectic Hamiltonian energy conservation laws from phase-space trajectories.",
        "inputSchema": {"type": "object", "properties": {"dt": {"type": "number", "default": 0.05}, "n_steps": {"type": "integer", "default": 200}}},
        "fn": lambda a: _fdt_symp.op_symplectic_law_discover(a),
    },
    "maxent_szego_sdr_audit": {
        "description": "Maximum-entropy Levinson-Durbin / Szego spectral super-resolution audit for NESDR SMArt v5 captures.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "autocorr_lags": {"type": "array", "items": {"type": "number"}},
                "f1": {"type": "number", "default": 0.2},
                "f2": {"type": "number", "default": 0.215},
                "order_p": {"type": "integer", "default": 12},
            },
        },
        "fn": lambda a: _cores3_sdr.op_maxent_szego_sdr_audit(a),
    },
    "standoff_dipole_localize": {
        "description": "Localize an interior source dipole from boundary perimeter potentials on a CoreS3 sensor ring.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "radius": {"type": "number", "default": 1.0},
                "n_sensors": {"type": "integer", "default": 64},
                "true_x0": {"type": "number", "default": 0.32},
                "true_y0": {"type": "number", "default": -0.21},
            },
        },
        "fn": lambda a: _cores3_sdr.op_standoff_dipole_localize(a),
    },
    "swarm_fisher_consensus": {
        "description": "Fuse distributed multi-agent estimates via exact Fisher information precision weighting.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "n_agents": {"type": "integer", "default": 6},
                "dim": {"type": "integer", "default": 3},
                "n_rounds": {"type": "integer", "default": 120},
            },
        },
        "fn": lambda a: _swarm_conf.op_swarm_fisher_consensus(a),
    },
    "tsvf_causal_diamond_bvp": {
        "description": "Solve Layer 1 Two-State Vector Formalism (TSVF) causal-diamond boundary value problem with Hamiltonian check.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "u0": {"type": "number", "default": 0.0},
                "uT": {"type": "number", "default": 2.35},
                "gamma": {"type": "number", "default": 1.5},
                "T": {"type": "number", "default": 1.0},
            },
        },
        "fn": lambda a: _chrono.op_tsvf_causal_diamond_bvp(a),
    },
    "layer24_portfolio_optimizer": {
        "description": "Compute Layer 24 optimal zero-cloud SKU price p* = c + 1/beta and Lagrange sprint hour allocation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "total_hours": {"type": "number", "default": 40.0},
                "price_sensitivity_beta": {"type": "number", "default": 0.035},
            },
        },
        "fn": lambda a: _chrono.op_layer24_portfolio_optimizer(a),
    },
    "rv_codebase_rpca_log_sifter": {
        "description": "Decompose codebase/telemetry matrices into low-rank background + sparse anomaly bursts via RPCA.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "n": {"type": "integer", "default": 24},
                "rank": {"type": "integer", "default": 2},
                "sparse_frac": {"type": "number", "default": 0.05},
                "seed": {"type": "integer", "default": 23},
            },
        },
        "fn": lambda a: _rv24_ext.rv_codebase_rpca_log_sifter(
            n=int(a.get("n", 24)),
            rank=int(a.get("rank", 2)),
            sparse_frac=float(a.get("sparse_frac", 0.05)),
            seed=int(a.get("seed", 23)),
        ),
    },
    "rv_hidden_bug_causal_tracer": {
        "description": "Locate hidden regression onset in time-series execution traces via causal spectral change detection.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "T_len": {"type": "integer", "default": 120},
                "onset": {"type": "integer", "default": 60},
                "seed": {"type": "integer", "default": 23},
            },
        },
        "fn": lambda a: _rv24_ext.rv_hidden_bug_causal_tracer(
            T_len=int(a.get("T_len", 120)),
            onset=int(a.get("onset", 60)),
            seed=int(a.get("seed", 23)),
        ),
    },
    "rv_schema_gromov_aligner": {
        "description": "Align two repository or schema graphs via Gromov-Wasserstein structural transport.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "n": {"type": "integer", "default": 10},
                "seed": {"type": "integer", "default": 23},
            },
        },
        "fn": lambda a: _rv24_ext.rv_schema_gromov_aligner(
            n=int(a.get("n", 10)),
            seed=int(a.get("seed", 23)),
        ),
    },
    "rv_code_intent_feynman_kac": {
        "description": "Evaluate Feynman-Kac stochastic path integral for code-intent convergence verification.",
        "inputSchema": {"type": "object", "properties": {}},
        "fn": lambda a: _rv24_ext.rv_code_intent_feynman_kac(),
    },
}


def handle(req: Dict[str, Any]) -> Dict[str, Any]:
    rid = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": SERVER_INFO,
                "capabilities": {"tools": {}},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {"name": k, "description": v["description"], "inputSchema": v["inputSchema"]}
                    for k, v in TOOLS.items()
                ]
            },
        }
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name not in TOOLS:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        try:
            out = TOOLS[name]["fn"](args)
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(out, default=str)}]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(exc)}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unsupported method: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        if "id" not in req:
            continue
        sys.stdout.write(json.dumps(handle(req)) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
