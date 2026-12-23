#!/usr/bin/env python3
"""
ZEO CoreS3 + NESDR Hardware Bridge — Live JSON-RPC 2.0 stdio MCP Server.
Implements Layer 17 World-A operators:
  - maxent_szego_sdr_audit: Levinson-Durbin AR(p) recursion, Schur-Cohn root stability,
    Szego determinant entropy-rate identity, and sub-Rayleigh MaxEnt peak resolution.
  - standoff_dipole_localize: Exterior Laplace circular-harmonic dipole moment mu_c = C_1
    and exact standoff source coordinate z_0 = C_2 / C_1.
"""

import json
import math
import sys
from typing import Any, Dict, List
import numpy as np
from scipy.linalg import toeplitz


def levinson_durbin(r: np.ndarray) -> Dict[str, Any]:
    p = len(r) - 1
    if p < 1 or r[0] <= 0:
        raise ValueError("Autocorrelation vector must have length >= 2 and r[0] > 0")

    a = np.zeros(p + 1, dtype=float)
    a[0] = 1.0
    sigma2 = float(r[0])
    kappas: List[float] = []

    for m in range(1, p + 1):
        acc = float(r[m])
        for j in range(1, m):
            acc += a[j] * float(r[m - j])
        kappa = -acc / sigma2
        kappas.append(kappa)
        a_new = a.copy()
        for j in range(1, m):
            a_new[j] = a[j] + kappa * a[m - j]
        a_new[m] = kappa
        a = a_new
        sigma2 *= (1.0 - kappa * kappa)
        if sigma2 <= 0.0:
            raise ValueError(f"Non-positive prediction variance at order {m}")

    # Schur-Cohn stability: all roots of A(z) = 1 + a_1 z^-1 + ... + a_p z^-p inside unit circle
    roots = np.roots(a)
    max_pole_radius = float(np.max(np.abs(roots))) if roots.size > 0 else 0.0

    # Szego identity: ln(sigma_p^2) == ln(det(T_{p+1}) / det(T_p))
    t_p1 = toeplitz(r[: p + 1])
    t_p = toeplitz(r[:p])
    sign1, logdet1 = np.linalg.slogdet(t_p1)
    sign0, logdet0 = np.linalg.slogdet(t_p)
    szego_rhs = float(logdet1 - logdet0)
    szego_lhs = math.log(sigma2)
    szego_err = abs(szego_lhs - szego_rhs)

    # MaxEnt PSD peak search on normalized frequency [0, 0.5]
    freqs = np.linspace(0.0, 0.5, 4096)
    exps = np.exp(-2j * np.pi * np.outer(freqs, np.arange(p + 1)))
    denom = np.abs(exps @ a) ** 2
    psd = sigma2 / np.maximum(denom, 1e-18)

    # Local maxima detection
    peaks_idx = [i for i in range(1, len(psd) - 1) if psd[i] > psd[i - 1] and psd[i] > psd[i + 1]]
    peaks_sorted = sorted(peaks_idx, key=lambda idx: psd[idx], reverse=True)[:2]
    peak_freqs = sorted([float(freqs[i]) for i in peaks_sorted])

    return {
        "operator": "Layer 17 // MaxEnt-Szego Levinson-Durbin Spectral Super-Resolution",
        "order_p": p,
        "prediction_variance_sigma2": sigma2,
        "reflection_coefficients": kappas,
        "max_abs_kappa": float(max(abs(k) for k in kappas)),
        "schur_cohn_max_pole_radius": max_pole_radius,
        "is_schur_stable": bool(max_pole_radius < 1.0 and max(abs(k) for k in kappas) < 1.0),
        "szego_lhs_ln_sigma2": szego_lhs,
        "szego_rhs_logdet_ratio": szego_rhs,
        "szego_identity_abs_error": szego_err,
        "resolved_peak_freqs": peak_freqs
    }


def op_maxent_szego_sdr_audit(args: Dict[str, Any]) -> Dict[str, Any]:
    if "autocorr_lags" in args and args["autocorr_lags"]:
        r = np.asarray(args["autocorr_lags"], dtype=float)
        return levinson_durbin(r)

    # Default deterministic dual-tone sub-Rayleigh NESDR benchmark
    f1 = float(args.get("f1", 0.200))
    f2 = float(args.get("f2", 0.215))
    order_p = int(args.get("order_p", 12))
    noise_var = float(args.get("noise_var", 1e-4))
    lags = np.arange(order_p + 1, dtype=float)
    r = 0.5 * np.cos(2.0 * np.pi * f1 * lags) + 0.5 * np.cos(2.0 * np.pi * f2 * lags)
    r[0] += noise_var
    out = levinson_durbin(r)
    out["benchmark_true_freqs"] = [f1, f2]
    return out


def op_standoff_dipole_localize(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Exterior Laplace 2D complex-plane dipole potential on circle |z| = R:
      Phi(z) = Re( mu_c / (z - z_0) ) = sum_{k>=1} Re( C_k * z^{-k} )
      where C_1 = mu_c, C_2 = mu_c * z_0  =>  z_0 = C_2 / C_1.
    """
    radius = float(args.get("radius", 1.0))
    n_sensors = int(args.get("n_sensors", 64))

    if "perimeter_potentials" in args and args["perimeter_potentials"]:
        phi = np.asarray(args["perimeter_potentials"], dtype=float)
        n_sensors = int(phi.size)
        thetas = np.linspace(0.0, 2.0 * np.pi, n_sensors, endpoint=False)
    else:
        x0 = float(args.get("true_x0", 0.32))
        y0 = float(args.get("true_y0", -0.21))
        mx = float(args.get("true_mx", 1.4))
        my = float(args.get("true_my", 0.8))
        z0_true = complex(x0, y0)
        mu_true = complex(mx, my)
        thetas = np.linspace(0.0, 2.0 * np.pi, n_sensors, endpoint=False)
        zs = radius * np.exp(1j * thetas)
        phi = np.real(mu_true / (zs - z0_true))

    # Extract complex Fourier-Laplace moments:
    # Phi(R e^{i theta}) = Re( sum_{k>=1} C_k R^{-k} e^{-i k theta} )
    # => (2/N) sum_n Phi_n e^{+i k theta_n} = C_k R^{-k}
    c1 = (2.0 / n_sensors) * np.sum(phi * np.exp(1j * thetas)) * radius
    c2 = (2.0 / n_sensors) * np.sum(phi * np.exp(2j * thetas)) * (radius ** 2)

    if abs(c1) < 1e-12:
        raise ValueError("Dipole moment C_1 is near zero; cannot invert z_0 = C_2 / C_1")

    z0_est = c2 / c1
    res: Dict[str, Any] = {
        "operator": "Layer 17 // Standoff Exterior Laplace Dipole Inversion",
        "perimeter_radius": radius,
        "n_sensors": n_sensors,
        "dipole_moment_mu": [float(np.real(c1)), float(np.imag(c1))],
        "estimated_z0": [float(np.real(z0_est)), float(np.imag(z0_est))],
        "inside_perimeter": bool(abs(z0_est) < radius)
    }
    if "perimeter_potentials" not in args:
        z0_true = complex(float(args.get("true_x0", 0.32)), float(args.get("true_y0", -0.21)))
        res["true_z0"] = [float(np.real(z0_true)), float(np.imag(z0_true))]
        res["localization_abs_error"] = float(abs(z0_est - z0_true))
    return res


TOOLS = [
    {
        "name": "maxent_szego_sdr_audit",
        "description": "Layer 17: Run Levinson-Durbin AR(p) recursion, Schur-Cohn stability check, Szego determinant identity, and sub-Rayleigh peak resolution on NESDR SMArt v5 lag moments.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "autocorr_lags": {"type": "array", "items": {"type": "number"}},
                "f1": {"type": "number", "default": 0.200},
                "f2": {"type": "number", "default": 0.215},
                "order_p": {"type": "integer", "default": 12}
            }
        }
    },
    {
        "name": "standoff_dipole_localize",
        "description": "Layer 17: Invert exterior Laplace circular-harmonic moments (mu_c = C_1, z_0 = C_2/C_1) from M5Stack CoreS3 Port A magnetometer/electrometer perimeter sweeps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "radius": {"type": "number", "default": 1.0},
                "n_sensors": {"type": "integer", "default": 64},
                "perimeter_potentials": {"type": "array", "items": {"type": "number"}},
                "true_x0": {"type": "number", "default": 0.32},
                "true_y0": {"type": "number", "default": -0.21}
            }
        }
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
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "zeo-cores3-sdr-bridge", "version": "1.1.0"}
            }
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "maxent_szego_sdr_audit":
                res = op_maxent_szego_sdr_audit(args)
            elif name == "standoff_dipole_localize":
                res = op_standoff_dipole_localize(args)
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
