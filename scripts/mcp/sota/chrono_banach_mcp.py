#!/usr/bin/env python3
"""
ZEO 23rd-Aspect Chrono-Banach Capstone — Live JSON-RPC 2.0 stdio MCP + MCP Apps Server.
Implements World-A capstone operators from Future Disclosure "Remote Viewing via Software":
  - Layer 23: Self-Referential Banach Fixed-Point Observer (contraction + a-posteriori cert)
  - Layer 23: Capon MVDR Adaptive Beamformer (+30 dB jammer nulling + unit-gain lock)
  - Layer 1:  TSVF / Pontryagin Causal Diamond Two-Point BVP (dH*/dt = 0 vs solve_bvp)
  - Layer 24: Zero-Marginal-Cost Pricing & Exact Lagrange Portfolio Sprint Optimizer
"""

import json
import math
import sys
from typing import Any, Dict, List
import numpy as np
from scipy.integrate import solve_bvp

COCKPIT_URI = "ui://zeo-chrono-banach-capstone/cockpit.html"

COCKPIT_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>ZEO 7-Plugin Capstone Cockpit</title>
<style>
  body { margin:0; padding:16px; background:#070B14; color:#E2E8F0; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
  .hdr { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #1E293B; padding-bottom:10px; margin-bottom:14px; }
  .badge { background:#0F172A; border:1px solid #A855F7; color:#C084FC; padding:3px 8px; border-radius:4px; font-size:12px; }
  .grid { display:grid; grid-template-columns:repeat(2,1fr); gap:12px; }
  .card { background:#0F172A; border:1px solid #1E293B; border-radius:8px; padding:12px; }
  .card h3 { margin:0 0 6px 0; font-size:12px; color:#F59E0B; text-transform:uppercase; }
  .val { font-size:16px; font-weight:700; color:#38BDF8; }
  .sub { font-size:11px; color:#94A3B8; margin-top:4px; }
</style>
</head>
<body>
  <div class="hdr">
    <strong>ZEO 23RD-ASPECT CAPSTONE COCKPIT // ALL 7 ANTIGRAVITY SOTA PLUGINS</strong>
    <span class="badge">BATCH 4/4 // WORLD-A LOCKED</span>
  </div>
  <div class="grid">
    <div class="card">
      <h3>Layer 23: Banach Observer</h3>
      <div class="val">||x_k - x*|| &lt;= (q/(1-q))||x_k - x_{k-1}||</div>
      <div class="sub">Self-verifying contractive fixed-point certificate</div>
    </div>
    <div class="card">
      <h3>Layer 23: Capon MVDR Nuller</h3>
      <div class="val">w^H a(theta) = 1 | Null &lt; -45 dB</div>
      <div class="sub">Adaptive jammer suppression via Sherman-Morrison</div>
    </div>
    <div class="card">
      <h3>Layer 1: TSVF Causal Diamond</h3>
      <div class="val">u'' - gamma^2 u = 0 | dH*/dt = 0</div>
      <div class="sub">Exact Pontryagin forward-backward boundary lock</div>
    </div>
    <div class="card">
      <h3>Layer 24: Local Portfolio</h3>
      <div class="val">p* = c + 1/beta | t_k* ~ r_k^2</div>
      <div class="sub">Zero-cloud 100% gross-margin sprint optimizer</div>
    </div>
  </div>
</body>
</html>
"""


def op_banach_observer_fixedpoint(args: Dict[str, Any]) -> Dict[str, Any]:
    d = int(args.get("dim", 8))
    q_bound = float(args.get("lipschitz_q", 0.65))
    n_iter = int(args.get("n_iter", 120))
    seed = int(args.get("seed", 23))
    if not (0.0 < q_bound < 1.0):
        raise ValueError("lipschitz_q must lie strictly in (0, 1)")

    rng = np.random.default_rng(seed)
    m_raw = rng.normal(size=(d, d))
    W = q_bound * m_raw / float(np.linalg.norm(m_raw, ord=2))
    b = rng.normal(size=d)

    def T_op(x: np.ndarray) -> np.ndarray:
        return b + W @ np.tanh(x)

    x_a = np.zeros(d, dtype=float)
    x_b = rng.normal(0.0, 5.0, size=d)
    traj = [x_a.copy()]
    for _ in range(n_iter):
        x_a = T_op(x_a)
        x_b = T_op(x_b)
        traj.append(x_a.copy())

    x_star = x_a
    fp_res = float(np.linalg.norm(T_op(x_star) - x_star))
    uniq_err = float(np.linalg.norm(x_a - x_b))

    max_cert_ratio = 0.0
    for k in range(1, min(30, len(traj))):
        true_err = float(np.linalg.norm(traj[k] - x_star))
        step_norm = float(np.linalg.norm(traj[k] - traj[k - 1]))
        cert_bound = (q_bound / (1.0 - q_bound)) * step_norm
        if cert_bound > 1e-12:
            max_cert_ratio = max(max_cert_ratio, true_err / cert_bound)

    return {
        "operator": "Layer 23 // 23rd Aspect Self-Referential Banach Fixed-Point Observer",
        "dim": d,
        "lipschitz_q": q_bound,
        "fixed_point_residual": fp_res,
        "uniqueness_gap_two_starts": uniq_err,
        "max_aposteriori_cert_ratio": max_cert_ratio,
        "certificate_valid": bool(max_cert_ratio <= 1.0 + 1e-12)
    }


def op_capon_mvdr_jammer_null(args: Dict[str, Any]) -> Dict[str, Any]:
    L = int(args.get("array_elements", 16))
    w_target = float(args.get("w_target", 0.45))
    w_jammer = float(args.get("w_jammer", 0.72))
    p_target = float(args.get("p_target", 1.0))
    p_jammer = float(args.get("p_jammer", 1000.0))
    sig2_n = float(args.get("noise_var", 0.05))

    idx = np.arange(L, dtype=float)
    a_target = np.exp(1j * idx * w_target)
    a_jammer = np.exp(1j * idx * w_jammer)

    R = (
        p_target * np.outer(a_target, a_target.conj())
        + p_jammer * np.outer(a_jammer, a_jammer.conj())
        + sig2_n * np.eye(L)
    )
    R_inv = np.linalg.inv(R)
    w_mvdr = (R_inv @ a_target) / float(np.real(a_target.conj() @ R_inv @ a_target))

    unit_gain_err = float(abs(complex(w_mvdr.conj() @ a_target) - 1.0))
    jammer_null_db = float(20.0 * math.log10(max(abs(complex(w_mvdr.conj() @ a_jammer)), 1e-18)))

    w_grid = np.linspace(0.1, 1.0, 901)
    A_grid = np.exp(1j * np.outer(idx, w_grid))
    P_mvdr = 1.0 / np.real(np.sum(A_grid.conj() * (R_inv @ A_grid), axis=0))
    mask_t = w_grid <= (0.5 * (w_target + w_jammer))
    w_est = float(w_grid[mask_t][int(np.argmax(P_mvdr[mask_t]))])
    target_err = abs(w_est - w_target)

    return {
        "operator": "Layer 23 // Capon MVDR Adaptive Jammer Nuller",
        "array_elements": L,
        "w_target_true": w_target,
        "w_target_est": w_est,
        "target_loc_abs_error": target_err,
        "unit_gain_error": unit_gain_err,
        "jammer_null_depth_db": jammer_null_db
    }


def op_tsvf_causal_diamond_bvp(args: Dict[str, Any]) -> Dict[str, Any]:
    u0 = float(args.get("u0", 0.0))
    uT = float(args.get("uT", 2.35))
    gamma = float(args.get("gamma", 1.5))
    T = float(args.get("T", 1.0))

    def fun(t_arr: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.vstack((-gamma * y[0] - y[1], gamma * y[1]))

    def bc(ya: np.ndarray, yb: np.ndarray) -> np.ndarray:
        return np.array([ya[0] - u0, yb[0] - uT])

    t_grid = np.linspace(0.0, T, 100)
    sol = solve_bvp(fun, bc, t_grid, np.zeros((2, t_grid.size)))
    if not sol.success:
        raise RuntimeError("TSVF Causal Diamond solve_bvp did not converge")

    u_exact = (
        u0 * np.sinh(gamma * (T - t_grid)) / np.sinh(gamma * T)
        + uT * np.sinh(gamma * t_grid) / np.sinh(gamma * T)
    )
    max_bvp_err = float(np.max(np.abs(sol.y[0] - u_exact)))

    # Hamiltonian H*(t) = -0.5 * lam^2 - gamma * lam * u must be constant across [0, T]
    u_num, lam_num = sol.y[0], sol.y[1]
    H_vals = -0.5 * (lam_num ** 2) - gamma * lam_num * u_num
    hamiltonian_drift = float(np.max(np.abs(H_vals - H_vals[0])))

    return {
        "operator": "Layer 1 // TSVF Pontryagin Causal Diamond Two-Point BVP",
        "u0": u0,
        "uT": uT,
        "gamma": gamma,
        "T": T,
        "max_bvp_abs_error": max_bvp_err,
        "hamiltonian_H0": float(H_vals[0]),
        "hamiltonian_max_drift": hamiltonian_drift
    }


def op_layer24_portfolio_optimizer(args: Dict[str, Any]) -> Dict[str, Any]:
    T_tot = float(args.get("total_hours", 40.0))
    beta = float(args.get("price_sensitivity_beta", 0.035))
    Q0 = float(args.get("demand_Q0", 500.0))
    F_cost = float(args.get("fixed_cost_F", 200.0))
    cloud_c = float(args.get("cloud_unit_cost", 8.0))
    apps = args.get("apps") or [
        {"name": "Antigravity 7-Plugin Apex SDK Pack", "rate": 680.0},
        {"name": "ZEO Regime-Switch & Conformal Scanner", "rate": 540.0},
        {"name": "CoreS3 + NESDR Hardware Bridge Pro", "rate": 420.0},
        {"name": "Berlekamp-Welch 22-Node Tamper-Proof Sharder", "rate": 320.0}
    ]

    r_vec = np.array([float(a["rate"]) for a in apps], dtype=float)
    t_opt = T_tot * (r_vec ** 2) / float(np.sum(r_vec ** 2))
    rev_opt = float(np.sum(r_vec * np.sqrt(t_opt)))
    rev_equal = float(np.sum(r_vec * np.sqrt(T_tot / len(apps))))

    p_local = 1.0 / beta
    pi_local = p_local * Q0 * math.exp(-beta * p_local) - F_cost
    p_cloud = cloud_c + 1.0 / beta
    pi_cloud = (p_cloud - cloud_c) * Q0 * math.exp(-beta * p_cloud) - F_cost

    return {
        "operator": "Layer 24 // Zero-Cloud Pricing & Exact Lagrange Portfolio Optimizer",
        "total_hours": T_tot,
        "optimal_local_price_usd": round(p_local, 2),
        "breakeven_sales_local": round(F_cost / p_local, 2),
        "local_profit_usd": round(pi_local, 2),
        "cloud_api_profit_usd": round(pi_cloud, 2),
        "optimal_sprint_mrr_usd": round(rev_opt, 2),
        "equal_split_mrr_usd": round(rev_equal, 2),
        "lagrange_lift_usd": round(rev_opt - rev_equal, 2),
        "allocations": [
            {"name": a["name"], "hours": round(float(h), 2)}
            for a, h in zip(apps, t_opt)
        ]
    }


TOOLS = [
    {
        "name": "banach_observer_fixedpoint",
        "description": "Layer 23: Verify self-referential observer convergence x* = T(x*) and exact a-posteriori Banach error certificate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dim": {"type": "integer", "default": 8},
                "lipschitz_q": {"type": "number", "default": 0.65},
                "n_iter": {"type": "integer", "default": 120}
            }
        },
        "_meta": {
            "ui": {"resourceUri": COCKPIT_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"surface": "aux_pane", "title": "ZEO 7-Plugin Capstone Cockpit"},
                    {"surface": "global", "title": "ZEO Capstone Oracle"}
                ]
            }
        }
    },
    {
        "name": "capon_mvdr_jammer_null",
        "description": "Layer 23: Compute Capon MVDR adaptive beamformer weights enforcing unit gain on target while nulling +30 dB jammer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "array_elements": {"type": "integer", "default": 16},
                "w_target": {"type": "number", "default": 0.45},
                "w_jammer": {"type": "number", "default": 0.72}
            }
        },
        "_meta": {"ui": {"resourceUri": COCKPIT_URI}}
    },
    {
        "name": "tsvf_causal_diamond_bvp",
        "description": "Layer 1: Solve exact Pontryagin/TSVF Causal Diamond two-point BVP and verify zero-energy Hamiltonian conservation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "u0": {"type": "number", "default": 0.0},
                "uT": {"type": "number", "default": 2.35},
                "gamma": {"type": "number", "default": 1.5},
                "T": {"type": "number", "default": 1.0}
            }
        },
        "_meta": {"ui": {"resourceUri": COCKPIT_URI}}
    },
    {
        "name": "layer24_portfolio_optimizer",
        "description": "Layer 24: Compute exact zero-marginal-cost optimal price p* = 1/beta and Lagrange sprint hours across a local plugin/app portfolio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "total_hours": {"type": "number", "default": 40.0},
                "price_sensitivity_beta": {"type": "number", "default": 0.035}
            }
        },
        "_meta": {"ui": {"resourceUri": COCKPIT_URI}}
    }
]


def handle_request(req: Dict[str, Any]) -> Dict[str, Any] | None:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "zeo-chrono-banach-capstone", "version": "1.0.0"}
            }
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [{
                    "uri": COCKPIT_URI,
                    "name": "ZEO 7-Plugin Capstone Cockpit",
                    "mimeType": "text/html;profile=mcp-app"
                }]
            }
        }
    if method == "resources/read":
        uri = params.get("uri")
        if uri == COCKPIT_URI:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [{
                        "uri": COCKPIT_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": COCKPIT_HTML
                    }]
                }
            }
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource: {uri}"}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "banach_observer_fixedpoint":
                res = op_banach_observer_fixedpoint(args)
            elif name == "capon_mvdr_jammer_null":
                res = op_capon_mvdr_jammer_null(args)
            elif name == "tsvf_causal_diamond_bvp":
                res = op_tsvf_causal_diamond_bvp(args)
            elif name == "layer24_portfolio_optimizer":
                res = op_layer24_portfolio_optimizer(args)
            else:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                    "structuredContent": res
                }
            }
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(exc)}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unsupported method: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
