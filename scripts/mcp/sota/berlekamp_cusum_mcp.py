#!/usr/bin/env python3
"""
ZEO Berlekamp-Welch F_257 Algebraic Decoder & Page's CUSUM Martingale MCP Server (stdio JSON-RPC 2.0).
Implements:
  - Layer 22: 22-Node Holographic Press Berlekamp-Welch decoder over F_257 (n=22, k=10, e_max=6 Byzantine errors)
  - Layer 10: Zero-Energy Martingale Page's CUSUM change-point detector for CoreS3 Port A & build telemetry
100% local deterministic execution.
"""
import argparse
import json
import math
import sys
from typing import Any, Dict, List, Tuple

P = 257  # Prime field F_257


def gf_inv(a: int) -> int:
    a %= P
    if a == 0:
        raise ZeroDivisionError("Zero has no multiplicative inverse in F_257")
    return pow(a, P - 2, P)


def poly_eval_gf(coeffs: List[int], x: int) -> int:
    acc = 0
    for c in reversed(coeffs):
        acc = (acc * x + c) % P
    return acc


def poly_div_gf(num: List[int], den: List[int]) -> Tuple[List[int], List[int]]:
    # Trim trailing zeros
    num = [c % P for c in num]
    while len(num) > 1 and num[-1] == 0:
        num.pop()
    den = [c % P for c in den]
    while len(den) > 1 and den[-1] == 0:
        den.pop()
    if len(den) == 1 and den[0] == 0:
        raise ZeroDivisionError("Polynomial division by zero in F_257")
    if len(num) < len(den):
        return [0], num
    rem = list(num)
    deg_d = len(den) - 1
    inv_lead = gf_inv(den[-1])
    quot = [0] * (len(num) - deg_d)
    for i in range(len(quot) - 1, -1, -1):
        coeff = (rem[i + deg_d] * inv_lead) % P
        quot[i] = coeff
        if coeff != 0:
            for j in range(deg_d + 1):
                rem[i + j] = (rem[i + j] - coeff * den[j]) % P
    while len(rem) > 1 and rem[-1] == 0:
        rem.pop()
    while len(quot) > 1 and quot[-1] == 0:
        quot.pop()
    return quot, rem


def solve_linear_gf(A: List[List[int]], b: List[int]) -> List[int]:
    n_rows = len(A)
    n_cols = len(A[0])
    M = [[A[r][c] % P for c in range(n_cols)] + [b[r] % P] for r in range(n_rows)]
    row = 0
    pivots = []
    for col in range(n_cols):
        piv = None
        for r in range(row, n_rows):
            if M[r][col] != 0:
                piv = r
                break
        if piv is None:
            continue
        M[row], M[piv] = M[piv], M[row]
        inv_p = gf_inv(M[row][col])
        M[row] = [(v * inv_p) % P for v in M[row]]
        for r in range(n_rows):
            if r != row and M[r][col] != 0:
                factor = M[r][col]
                M[r] = [(M[r][c] - factor * M[row][c]) % P for c in range(n_cols + 1)]
        pivots.append((row, col))
        row += 1
        if row == n_rows:
            break
    x = [0] * n_cols
    for r, c in pivots:
        x[c] = M[r][n_cols]
    return x


def berlekamp_welch_decode(
    xs: List[int], ys: List[int], k: int = 10, max_errors: int = 6
) -> Dict[str, Any]:
    """
    Solve Q(x_i) = y_i * E(x_i) mod 257 where deg(E) = e (monic) and deg(Q) <= k - 1 + e.
    Total unknowns: (k + e) + e = k + 2e <= n.
    For n=22, k=10 => e_max = 6 => k + 2e = 22.
    """
    n = len(xs)
    if len(ys) != n or n < k + 2 * max_errors:
        raise ValueError(f"Need n >= k + 2*max_errors (got n={n}, k={k}, e={max_errors})")

    # Try e from max_errors down to 0? Actually Berlekamp-Welch works directly at e=max_errors
    # because any lower error count multiplies both Q and E by a common factor that cancels in Q/E.
    e = max_errors
    q_terms = k + e  # Q_0 .. Q_{k+e-1}
    e_terms = e      # E_0 .. E_{e-1}, with E_e = 1 (monic)
    A = []
    b = []
    for x, y in zip(xs, ys):
        x_m = x % P
        y_m = y % P
        row = []
        # Q(x) terms: + x^j
        xp = 1
        for _ in range(q_terms):
            row.append(xp)
            xp = (xp * x_m) % P
        # -y * E(x) terms for j=0..e-1
        xp = 1
        for _ in range(e_terms):
            row.append((-y_m * xp) % P)
            xp = (xp * x_m) % P
        # RHS: +y * x^e (since E_e = 1)
        rhs = (y_m * xp) % P
        A.append(row)
        b.append(rhs)

    sol = solve_linear_gf(A, b)
    Q = sol[:q_terms]
    E = sol[q_terms:] + [1]
    P_rec, rem = poly_div_gf(Q, E)
    if len(P_rec) < k:
        P_rec = P_rec + [0] * (k - len(P_rec))

    corrupted_indices = []
    for i, (x, y) in enumerate(zip(xs, ys)):
        if poly_eval_gf(P_rec, x % P) != (y % P):
            corrupted_indices.append(i)

    return {
        "field_prime": P,
        "n_nodes": n,
        "k_message_len": k,
        "e_max_budget": max_errors,
        "remainder_zero": all(c == 0 for c in rem),
        "recovered_coefficients": P_rec[:k],
        "corrupted_node_indices": corrupted_indices,
        "corrupted_count": len(corrupted_indices),
        "recovery_verified": bool(all(c == 0 for c in rem) and len(corrupted_indices) <= max_errors),
    }


def cusum_stream_monitor(
    samples: List[float],
    mu0: float = 0.0,
    mu1: float = 1.5,
    sigma: float = 1.0,
    threshold_h: float = 5.0,
) -> Dict[str, Any]:
    """
    Layer 10 Zero-Energy Martingale Page's CUSUM detector for Gaussian shift N(mu0, sigma^2) -> N(mu1, sigma^2).
    """
    s = 0.0
    max_s = 0.0
    alarm_index = None
    trajectory = []
    inv_var = 1.0 / (sigma * sigma)
    delta = mu1 - mu0
    mid = 0.5 * (mu0 + mu1)

    for idx, x in enumerate(samples):
        llr = delta * (x - mid) * inv_var
        s = max(0.0, s + llr)
        if s > max_s:
            max_s = s
        if alarm_index is None and s >= threshold_h:
            alarm_index = idx
        trajectory.append(round(s, 6))

    return {
        "sample_count": len(samples),
        "mu0": mu0,
        "mu1": mu1,
        "sigma": sigma,
        "threshold_h": threshold_h,
        "false_alarm_prob_upper_bound": round(math.exp(-threshold_h), 8),
        "max_cusum_stat": round(max_s, 6),
        "alarm_triggered": alarm_index is not None,
        "first_alarm_index": alarm_index,
        "final_cusum_stat": trajectory[-1] if trajectory else 0.0,
    }


TOOLS = [
    {
        "name": "berlekamp_verify_artifact",
        "description": "Layer 22 Berlekamp-Welch algebraic decoding over F_257 (n=22, k=10, e_max=6 Byzantine tamper recovery).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "xs": {"type": "array", "items": {"type": "integer"}},
                "ys": {"type": "array", "items": {"type": "integer"}},
                "k": {"type": "integer", "default": 10},
                "max_errors": {"type": "integer", "default": 6},
            },
            "required": ["xs", "ys"],
        },
    },
    {
        "name": "cusum_stream_monitor",
        "description": "Layer 10 Zero-Energy Martingale Page's CUSUM change-point detector for CoreS3 Port A or build telemetry.",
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
    },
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
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "zeo-press-guardian", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "berlekamp_verify_artifact":
            out = berlekamp_welch_decode(
                xs=args["xs"],
                ys=args["ys"],
                k=args.get("k", 10),
                max_errors=args.get("max_errors", 6),
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(out)}]},
            }
        if name == "cusum_stream_monitor":
            out = cusum_stream_monitor(
                samples=args["samples"],
                mu0=args.get("mu0", 0.0),
                mu1=args.get("mu1", 1.5),
                sigma=args.get("sigma", 1.0),
                threshold_h=args.get("threshold_h", 5.0),
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(out)}]},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Unknown tool: {name}"},
        }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Unknown method: {method}"},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=".")
    parser.parse_args()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if "id" not in req:
                continue
            resp = handle_request(req)
        except Exception as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32603, "message": str(exc)},
            }
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
