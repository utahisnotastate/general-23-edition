#!/usr/bin/env python3
"""
ZEO Swarm & Conformal Oracle — Live JSON-RPC 2.0 stdio MCP + MCP Apps Server.
Implements World-A operators from Future Disclosure "Remote Viewing via Software":
  - Layer 8 (Op 23): Split Conformal Prediction Observer (finite-sample coverage guarantee)
  - Layer 6 (Op 17): Exact Koopman Operator Nonlinear Closure (EDMD + backward inversion + Casimir invariant)
  - Layer 6 (Op 18): Decentralized Multi-Observer Fisher Consensus (Metropolis-Hastings gossip)
"""

import json
import math
import sys
from typing import Any, Dict, List
import numpy as np
from scipy.linalg import logm, pinv

BOARD_URI = "ui://zeo-swarm-conformal/board.html"

BOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>ZEO Swarm &amp; Conformal Oracle</title>
<style>
  body { margin:0; padding:16px; background:#0B0F17; color:#E2E8F0; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
  .hdr { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #1E293B; padding-bottom:10px; margin-bottom:14px; }
  .badge { background:#0F172A; border:1px solid #38BDF8; color:#38BDF8; padding:3px 8px; border-radius:4px; font-size:12px; }
  .grid { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
  .card { background:#111827; border:1px solid #1F2937; border-radius:8px; padding:12px; }
  .card h3 { margin:0 0 8px 0; font-size:13px; color:#F59E0B; text-transform:uppercase; }
  .metric { font-size:20px; font-weight:700; color:#38BDF8; }
  .sub { font-size:11px; color:#94A3B8; margin-top:4px; }
</style>
</head>
<body>
  <div class="hdr">
    <strong>ZEO SWARM &amp; CONFORMAL ORACLE // OP-23 + OP-17 + OP-18</strong>
    <span class="badge">WORLD-A // ZERO-LLM VERIFIED</span>
  </div>
  <div class="grid">
    <div class="card">
      <h3>Op 23: Split Conformal</h3>
      <div class="metric" id="qhat">1 - alpha &lt;= P(R &lt;= q_hat)</div>
      <div class="sub">Distribution-free finite-sample envelope</div>
    </div>
    <div class="card">
      <h3>Op 17: Koopman EDMD</h3>
      <div class="metric" id="koopman">dI/dt = 0</div>
      <div class="sub">Causal Diamond backward state inversion</div>
    </div>
    <div class="card">
      <h3>Op 18: Fisher Consensus</h3>
      <div class="metric" id="fisher">sum J_m = J_global</div>
      <div class="sub">Doubly-stochastic /swarm MAP fusion</div>
    </div>
  </div>
</body>
</html>
"""


def op_conformal_observer_certify(args: Dict[str, Any]) -> Dict[str, Any]:
    cal_residuals = np.asarray(args.get("calibration_residuals", []), dtype=float)
    test_residuals = np.asarray(args.get("test_residuals", []), dtype=float)
    alpha = float(args.get("alpha", 0.10))
    if cal_residuals.size == 0:
        raise ValueError("calibration_residuals must be non-empty")
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha must lie strictly in (0, 1)")

    n = int(cal_residuals.size)
    k = int(math.ceil((n + 1) * (1.0 - alpha)))
    sorted_cal = np.sort(np.abs(cal_residuals))
    q_hat = float(sorted_cal[min(k - 1, n - 1)])

    lower_bound = 1.0 - alpha
    upper_bound = min(1.0, 1.0 - alpha + 1.0 / (n + 1))

    result: Dict[str, Any] = {
        "operator": "Layer 8 // Operator 23 (Split Conformal Prediction Observer)",
        "n_calibration": n,
        "alpha": alpha,
        "order_statistic_k": k,
        "q_hat": q_hat,
        "theoretical_coverage_lower": lower_bound,
        "theoretical_coverage_upper": upper_bound,
    }
    if test_residuals.size > 0:
        covered = np.abs(test_residuals) <= q_hat
        emp_cov = float(np.mean(covered))
        result["n_test"] = int(test_residuals.size)
        result["empirical_coverage"] = emp_cov
        result["meets_lower_guarantee"] = bool(emp_cov >= lower_bound - 0.02)
    return result


def op_koopman_edmd_rollback(args: Dict[str, Any]) -> Dict[str, Any]:
    mu = float(args.get("mu", -0.15))
    lam = float(args.get("lam", -0.60))
    dt = float(args.get("dt", 0.05))
    n_steps = int(args.get("n_steps", 40))
    x0 = np.asarray(args.get("x0", [1.2, 2.0]), dtype=float)
    n_traj = int(args.get("n_trajectories", 24))
    seed = int(args.get("seed", 23))

    def exact_flow(state: np.ndarray, t: float) -> np.ndarray:
        x1_0, x2_0 = float(state[0]), float(state[1])
        x1_t = x1_0 * math.exp(mu * t)
        if abs(lam - 2.0 * mu) > 1e-12:
            c = (lam / (lam - 2.0 * mu)) * (x1_0 ** 2)
            x2_t = c * math.exp(2.0 * mu * t) + (x2_0 - c) * math.exp(lam * t)
        else:
            x2_t = (x2_0 - lam * (x1_0 ** 2) * t) * math.exp(lam * t)
        return np.array([x1_t, x2_t], dtype=float)

    def lift(state: np.ndarray) -> np.ndarray:
        return np.array([state[0], state[1], state[0] ** 2], dtype=float)

    rng = np.random.default_rng(seed)
    xs = rng.uniform(0.5, 2.0, size=(n_traj, 2))
    psi_x = np.column_stack([lift(s) for s in xs])
    psi_y = np.column_stack([lift(exact_flow(s, dt)) for s in xs])

    k_dt = psi_y @ pinv(psi_x)
    k_gen = np.real(logm(k_dt) / dt)

    x_T = exact_flow(x0, n_steps * dt)
    psi_T = lift(x_T)
    k_dt_inv = np.linalg.inv(k_dt)
    psi_0_rec = np.linalg.matrix_power(k_dt_inv, n_steps) @ psi_T
    x0_rec = psi_0_rec[:2]
    inv_err = float(np.linalg.norm(x0_rec - x0))

    # Exact Casimir invariant for this flow: I(x) = (x2 - (lam/(lam - 2*mu))*x1^2) * x1^(-lam/mu)
    coeff = lam / (lam - 2.0 * mu)
    def casimir(s: np.ndarray) -> float:
        return float((s[1] - coeff * (s[0] ** 2)) * (abs(s[0]) ** (-lam / mu)))

    i_0 = casimir(x0)
    i_T = casimir(x_T)
    casimir_drift = abs(i_T - i_0)

    return {
        "operator": "Layer 6 // Operator 17 (Exact Koopman EDMD Causal Diamond Rollback)",
        "mu": mu,
        "lam": lam,
        "dt": dt,
        "n_steps": n_steps,
        "x0_true": x0.tolist(),
        "xT_terminal": x_T.tolist(),
        "x0_reconstructed": x0_rec.tolist(),
        "backward_inversion_l2_error": inv_err,
        "casimir_I0": i_0,
        "casimir_IT": i_T,
        "casimir_abs_drift": casimir_drift,
        "generator_eigenvalues": np.sort(np.real(np.linalg.eigvals(k_gen))).tolist()
    }


def op_swarm_fisher_consensus(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Metropolis-Hastings doubly-stochastic gossip over N rank-1 /swarm observers.
    Each observer m holds local Fisher information J_m = a_m a_m^T / sigma^2
    and information vector h_m = a_m y_m / sigma^2.
    """
    n_agents = int(args.get("n_agents", 6))
    dim = int(args.get("dim", 3))
    n_rounds = int(args.get("n_rounds", 120))
    seed = int(args.get("seed", 23))
    theta_true = np.asarray(args.get("theta_true", [1.5, -2.0, 0.75]), dtype=float)
    if theta_true.size != dim:
        theta_true = np.linspace(1.0, float(dim), dim)

    rng = np.random.default_rng(seed)
    # Build connected ring + chord graph
    adj = np.zeros((n_agents, n_agents), dtype=float)
    for i in range(n_agents):
        adj[i, (i + 1) % n_agents] = 1.0
        adj[i, (i - 1) % n_agents] = 1.0
        if n_agents >= 4:
            adj[i, (i + 2) % n_agents] = 1.0
    deg = np.sum(adj, axis=1)

    # Metropolis-Hastings doubly-stochastic weights
    W = np.zeros((n_agents, n_agents), dtype=float)
    for i in range(n_agents):
        for j in range(n_agents):
            if adj[i, j] > 0:
                W[i, j] = 1.0 / (1.0 + max(deg[i], deg[j]))
        W[i, i] = 1.0 - np.sum(W[i, :])

    # Locally blind rank-1 measurements (zero noise option for exact MAP verification)
    A = rng.normal(0.0, 1.0, size=(n_agents, dim))
    y = A @ theta_true
    J_nodes = [np.outer(A[m], A[m]) for m in range(n_agents)]
    h_nodes = [A[m] * y[m] for m in range(n_agents)]

    J_global = sum(J_nodes)
    h_global = sum(h_nodes)
    theta_map_global = np.linalg.solve(J_global, h_global)

    J_curr = [J.copy() for J in J_nodes]
    h_curr = [h.copy() for h in h_nodes]
    for _ in range(n_rounds):
        J_next = [sum(W[i, j] * J_curr[j] for j in range(n_agents)) for i in range(n_agents)]
        h_next = [sum(W[i, j] * h_curr[j] for j in range(n_agents)) for i in range(n_agents)]
        J_curr, h_curr = J_next, h_next

    mass_err = float(np.linalg.norm(sum(J_curr) - J_global))
    agent_estimates = [np.linalg.solve(J_curr[m], h_curr[m]) for m in range(n_agents)]
    max_consensus_err = float(max(np.linalg.norm(est - theta_map_global) for est in agent_estimates))

    return {
        "operator": "Layer 6 // Operator 18 (Decentralized Multi-Observer Fisher Consensus)",
        "n_agents": n_agents,
        "dim": dim,
        "n_rounds": n_rounds,
        "theta_map_global": theta_map_global.tolist(),
        "agent_0_estimate": agent_estimates[0].tolist(),
        "max_agent_map_error": max_consensus_err,
        "fisher_mass_conservation_error": mass_err,
        "doubly_stochastic_row_err": float(np.max(np.abs(W.sum(axis=1) - 1.0))),
        "doubly_stochastic_col_err": float(np.max(np.abs(W.sum(axis=0) - 1.0)))
    }


TOOLS = [
    {
        "name": "conformal_observer_certify",
        "description": "Layer 8 Operator 23: Compute finite-sample distribution-free Split Conformal Prediction threshold q_hat and verify empirical coverage on heavy-tailed residuals.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "calibration_residuals": {"type": "array", "items": {"type": "number"}},
                "test_residuals": {"type": "array", "items": {"type": "number"}},
                "alpha": {"type": "number", "default": 0.10}
            },
            "required": ["calibration_residuals"]
        },
        "_meta": {
            "ui": {"resourceUri": BOARD_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"surface": "aux_pane", "title": "ZEO Swarm & Conformal Board"},
                    {"surface": "global", "title": "ZEO Conformal Oracle"}
                ]
            }
        }
    },
    {
        "name": "koopman_edmd_rollback",
        "description": "Layer 6 Operator 17: Fit Exact Koopman EDMD propagator, invert terminal state x(T) back to x(0) across the Causal Diamond, and verify Casimir invariant drift.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mu": {"type": "number", "default": -0.15},
                "lam": {"type": "number", "default": -0.60},
                "dt": {"type": "number", "default": 0.05},
                "n_steps": {"type": "integer", "default": 40},
                "x0": {"type": "array", "items": {"type": "number"}}
            }
        },
        "_meta": {"ui": {"resourceUri": BOARD_URI}}
    },
    {
        "name": "swarm_fisher_consensus",
        "description": "Layer 6 Operator 18: Fuse locally blind rank-1 /swarm observers via doubly-stochastic Metropolis-Hastings Fisher gossip to the exact global Cramer-Rao MAP optimum.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "n_agents": {"type": "integer", "default": 6},
                "dim": {"type": "integer", "default": 3},
                "n_rounds": {"type": "integer", "default": 120},
                "theta_true": {"type": "array", "items": {"type": "number"}}
            }
        },
        "_meta": {"ui": {"resourceUri": BOARD_URI}}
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
                "serverInfo": {"name": "zeo-swarm-conformal-oracle", "version": "1.0.0"}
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
                    "uri": BOARD_URI,
                    "name": "ZEO Swarm & Conformal Board",
                    "mimeType": "text/html;profile=mcp-app"
                }]
            }
        }
    if method == "resources/read":
        uri = params.get("uri")
        if uri == BOARD_URI:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [{
                        "uri": BOARD_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": BOARD_HTML
                    }]
                }
            }
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource: {uri}"}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "conformal_observer_certify":
                res = op_conformal_observer_certify(args)
            elif name == "koopman_edmd_rollback":
                res = op_koopman_edmd_rollback(args)
            elif name == "swarm_fisher_consensus":
                res = op_swarm_fisher_consensus(args)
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
