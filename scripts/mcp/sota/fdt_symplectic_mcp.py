#!/usr/bin/env python3
"""
ZEO FDT Passive Interferometry, Symplectic Discovery & Discrete Lyapunov Transfer Entropy MCP Server
Implements World-A Layers 14 & 4 using deterministic NumPy/SciPy solvers.
"""
import argparse
import json
import math
import sys
from typing import Any, Dict, List
import numpy as np
from scipy.linalg import solve_continuous_lyapunov, solve_discrete_lyapunov, expm

SERVER_INFO = {"name": "zeo-fdt-symplectic", "version": "1.0.0"}


def op_fdt_passive_greens_audit(args: Dict[str, Any]) -> Dict[str, Any]:
    omega0 = float(args.get("omega0", 2.0 * math.pi * 7.83))  # 7.83 Hz Schumann benchmark
    zeta = float(args.get("zeta", 0.08))
    D = float(args.get("noise_power_D", 1.0))
    tau = float(args.get("lag_tau", 0.02))
    if omega0 <= 0 or zeta <= 0 or zeta >= 1.0 or D <= 0:
        raise ValueError("Require omega0 > 0, 0 < zeta < 1, D > 0")

    A = np.array([[0.0, 1.0], [-(omega0 ** 2), -2.0 * zeta * omega0]], dtype=float)
    Q = np.array([[0.0, 0.0], [0.0, D]], dtype=float)

    # Continuous Lyapunov equipartition: A Sigma_0 + Sigma_0 A^T + Q = 0
    sigma0 = solve_continuous_lyapunov(A, -Q)
    lyap_residual = float(np.max(np.abs(A @ sigma0 + sigma0 @ A.T + Q)))

    # Analytical equipartition values for damped oscillator
    var_x_exact = D / (4.0 * zeta * (omega0 ** 3))
    var_v_exact = D / (4.0 * zeta * omega0)
    equipartition_err = float(max(abs(sigma0[0, 0] - var_x_exact), abs(sigma0[1, 1] - var_v_exact)))

    # FDT relation: dC_xx(tau)/dtau = -(D / (4*zeta*omega0)) * G_impulse(tau) for tau > 0
    omega_d = omega0 * math.sqrt(1.0 - zeta ** 2)
    G_tau = math.exp(-zeta * omega0 * tau) * math.sin(omega_d * tau) / omega_d
    # Matrix exponential cross-correlation C(tau) = expm(A*tau) @ sigma0
    # dC(tau)/dtau = A @ expm(A*tau) @ sigma0
    dC_mat = A @ expm(A * tau) @ sigma0
    dC_xx_dtau = float(dC_mat[0, 0])
    fdt_rhs = -(D / (4.0 * zeta * omega0)) * G_tau
    fdt_identity_error = abs(dC_xx_dtau - fdt_rhs)

    return {
        "omega0_rad_s": round(omega0, 6),
        "damped_freq_hz": round(omega_d / (2.0 * math.pi), 6),
        "zeta": zeta,
        "lyapunov_residual": lyap_residual,
        "equipartition_error": equipartition_err,
        "fdt_dC_xx_dtau": dC_xx_dtau,
        "fdt_greens_rhs": fdt_rhs,
        "fdt_identity_error": fdt_identity_error,
        "stationary_variance_x": float(sigma0[0, 0]),
        "stationary_variance_v": float(sigma0[1, 1]),
    }


def op_symplectic_law_discover(args: Dict[str, Any]) -> Dict[str, Any]:
    k = float(args.get("stiffness_k", 1.5))
    alpha = float(args.get("anharmonic_alpha", 0.25))
    dt = float(args.get("dt", 0.02))
    steps = int(args.get("steps", 1000))
    q0 = float(args.get("q0", 1.0))
    p0 = float(args.get("p0", 0.0))

    def energy(q: float, p: float) -> float:
        return 0.5 * p * p + 0.5 * k * q * q + 0.25 * alpha * (q ** 4)

    def force(q: float) -> float:
        return -k * q - alpha * (q ** 3)

    def dforce_dq(q: float) -> float:
        return -k - 3.0 * alpha * (q ** 2)

    q, p = q0, p0
    e0 = energy(q, p)
    max_e_drift = 0.0
    max_symp_err = 0.0
    J = np.array([[0.0, 1.0], [-1.0, 0.0]], dtype=float)

    qs = np.zeros(steps, dtype=float)
    ps = np.zeros(steps, dtype=float)
    f_vals = np.zeros(steps, dtype=float)

    for i in range(steps):
        qs[i] = q
        ps[i] = p
        f_vals[i] = force(q)

        # Störmer-Verlet step + exact Jacobian D Phi_h
        p_half = p + 0.5 * dt * force(q)
        q_next = q + dt * p_half
        p_next = p_half + 0.5 * dt * force(q_next)

        # Jacobian of the 3 composition shears
        M1 = np.array([[1.0, 0.0], [0.5 * dt * dforce_dq(q), 1.0]])
        M2 = np.array([[1.0, dt], [0.0, 1.0]])
        M3 = np.array([[1.0, 0.0], [0.5 * dt * dforce_dq(q_next), 1.0]])
        Dphi = M3 @ M2 @ M1
        symp_err = float(np.max(np.abs(Dphi.T @ J @ Dphi - J)))
        if symp_err > max_symp_err:
            max_symp_err = symp_err

        q, p = q_next, p_next
        drift = abs(energy(q, p) - e0)
        if drift > max_e_drift:
            max_e_drift = drift

    # Sparse regression of force basis [-q, -q^3, -q^5] to recover (k, alpha, 0)
    Phi = np.column_stack([-qs, -(qs ** 3), -(qs ** 5)])
    coeffs, _, _, _ = np.linalg.lstsq(Phi, f_vals, rcond=None)
    coeffs_sparse = [0.0 if abs(c) < 1e-6 else float(c) for c in coeffs]

    return {
        "steps": steps,
        "dt": dt,
        "initial_energy": round(e0, 8),
        "max_energy_drift": max_e_drift,
        "max_symplecticity_error": max_symp_err,
        "true_params": {"k": k, "alpha": alpha, "beta_q5": 0.0},
        "discovered_params": {
            "k": round(coeffs_sparse[0], 8),
            "alpha": round(coeffs_sparse[1], 8),
            "beta_q5": round(coeffs_sparse[2], 8),
        },
        "param_recovery_error": float(max(abs(coeffs_sparse[0] - k), abs(coeffs_sparse[1] - alpha), abs(coeffs_sparse[2]))),
    }


def op_lyapunov_transfer_entropy(args: Dict[str, Any]) -> Dict[str, Any]:
    # Default unidirectional causal coupling Y -> X (a_xy = 0.45, a_yx = 0.0)
    A = np.array(args.get("A", [[0.6, 0.45], [0.0, 0.7]]), dtype=float)
    Q = np.array(args.get("Q", [[0.25, 0.0], [0.0, 0.25]]), dtype=float)

    sigma = solve_discrete_lyapunov(A, Q)
    lyap_residual = float(np.max(np.abs(sigma - A @ sigma @ A.T - Q)))

    # Lag-1 cross-covariance Gamma_1 = A @ sigma
    gamma1 = A @ sigma

    # Marginal AR(1) innovation variance for X alone: var(X_t | X_{t-1}) = sigma_xx - gamma1_xx^2 / sigma_xx
    var_x_given_x = float(sigma[0, 0] - (gamma1[0, 0] ** 2) / sigma[0, 0])
    # Full bivariate conditional variance var(X_t | X_{t-1}, Y_{t-1}) = Q[0, 0]
    var_x_given_xy = float(Q[0, 0])
    te_y_to_x = float(0.5 * math.log(max(var_x_given_x, 1e-15) / max(var_x_given_xy, 1e-15)))

    var_y_given_y = float(sigma[1, 1] - (gamma1[1, 1] ** 2) / sigma[1, 1])
    var_y_given_xy = float(Q[1, 1])
    te_x_to_y = float(0.5 * math.log(max(var_y_given_y, 1e-15) / max(var_y_given_xy, 1e-15)))

    return {
        "discrete_lyapunov_residual": lyap_residual,
        "transfer_entropy_Y_to_X_nats": round(te_y_to_x, 10),
        "transfer_entropy_X_to_Y_nats": round(te_x_to_y, 10),
        "net_causal_flow_Y_to_X": round(te_y_to_x - te_x_to_y, 10),
        "dominant_driver": "Y->X" if te_y_to_x > te_x_to_y + 1e-9 else ("X->Y" if te_x_to_y > te_y_to_x + 1e-9 else "SYMMETRIC_OR_INDEPENDENT"),
    }


TOOLS_SCHEMA = [
    {
        "name": "fdt_passive_greens_audit",
        "description": "Layer 14 Passive Ambient-Noise FDT Interferometry: solve continuous Lyapunov equipartition and verify dC/dtau = -(D/4zeta*omega0)*G(tau).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "omega0": {"type": "number"},
                "zeta": {"type": "number"},
                "noise_power_D": {"type": "number"},
                "lag_tau": {"type": "number"}
            }
        }
    },
    {
        "name": "symplectic_law_discover",
        "description": "Layer 14 Sparse Symplectic Hamiltonian Discovery: verify Störmer-Verlet symplecticity (D Phi)^T J (D Phi) = J and recover sparse Hamiltonian parameters.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "stiffness_k": {"type": "number"},
                "anharmonic_alpha": {"type": "number"},
                "dt": {"type": "number"},
                "steps": {"type": "integer"}
            }
        }
    },
    {
        "name": "lyapunov_transfer_entropy",
        "description": "Layer 4 Discrete Lyapunov Transfer Entropy: solve Sigma - A Sigma A^T - Q = 0 and compute directional T_{Y->X} vs T_{X->Y}.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "A": {"type": "array"},
                "Q": {"type": "array"}
            }
        }
    }
]


def handle_request(req: Dict[str, Any]) -> Dict[str, Any]:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": SERVER_INFO,
                "capabilities": {"tools": {}}
            }
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SCHEMA}}
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            if name == "fdt_passive_greens_audit":
                out = op_fdt_passive_greens_audit(arguments)
            elif name == "symplectic_law_discover":
                out = op_symplectic_law_discover(arguments)
            elif name == "lyapunov_transfer_entropy":
                out = op_lyapunov_transfer_entropy(arguments)
            else:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(out, indent=2)}],
                    "structuredContent": out,
                }
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]}
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mcp-stdio", action="store_true")
    args = parser.parse_args()
    if not args.mcp_stdio:
        print(json.dumps(op_fdt_passive_greens_audit({}), indent=2))
        return 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        if "id" not in req:
            continue
        resp = handle_request(req)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
