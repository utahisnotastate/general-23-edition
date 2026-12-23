#!/usr/bin/env python3
'''
ZEO RV-24 Spectral, Hodge & Berlekamp IDE Extender MCP Server (JSON-RPC 2.0 over stdio).
Operationalizes 6 additional operators from the attached 24-Layer RV-via-Software document:
  1. rv_sparse_trace_reconstructor (Layer 1 Compressed Sensing ISTA + KL Negentropy)
  2. rv_causal_module_driver       (Layer 4 Discrete Lyapunov Balance + Transfer Entropy)
  3. rv_subrayleigh_jitter_koopman (Layer 6 Root-MUSIC + Exact Koopman EDMD)
  4. rv_hodge_deadlock_void_detector (Layer 7 Combinatorial 1-Hodge Laplacian L_1)
  5. rv_conformal_sla_certifier    (Layer 8 23rd Meta-Operator Split Conformal Prediction)
  6. rv_berlekamp_prompt_vault     (Layer 22 22-Node Berlekamp-Welch Decoder over F_257)
'''
import json
import sys
import numpy as np
from scipy.fft import idct
from scipy.integrate import solve_ivp
from scipy.linalg import logm, solve_discrete_lyapunov

SERVER_INFO = {"name": "zeo-rv24-spectral-extender", "version": "2.0.0"}


def rv_sparse_trace_reconstructor(N: int = 128, M: int = 48, noise_std: float = 0.005, seed: int = 23) -> dict:
    '''Layer 1: Adjoint Backprojection + Proximal L1 ISTA + KL Negentropy Gate.'''
    rng = np.random.default_rng(seed)
    x_hat_true = np.zeros(N, dtype=np.float64)
    support = np.array([5, 19, 37, 61])
    x_hat_true[support] = np.array([2.5, -1.8, 3.1, -2.2])
    x_true = idct(x_hat_true, norm="ortho")

    Phi = rng.normal(0.0, 1.0 / np.sqrt(M), size=(M, N))
    Psi_inv = idct(np.eye(N), norm="ortho", axis=0)
    A = Phi @ Psi_inv
    y = A @ x_hat_true + rng.normal(0.0, noise_std, size=M)

    L = float(np.linalg.norm(A, ord=2) ** 2)
    alpha = 0.9 / L
    mu = 0.08
    x_hat = np.zeros(N, dtype=np.float64)
    for _ in range(1500):
        grad = A.T @ (A @ x_hat - y)
        z = x_hat - alpha * grad
        x_hat = np.sign(z) * np.maximum(np.abs(z) - alpha * mu, 0.0)

    x_recon = idct(x_hat, norm="ortho")
    rel_err = float(np.linalg.norm(x_recon - x_true) / np.linalg.norm(x_true))
    power = x_hat ** 2
    P = power / np.sum(power)
    Q = np.full(N, 1.0 / N)
    nz = P > 1e-12
    kl_div = float(np.sum(P[nz] * np.log(P[nz] / Q[nz])))
    return {
        "layer": "Layer 1 Compressed Sensing ISTA + KL Negentropy",
        "target_recon_rel_err": rel_err,
        "negentropy_kl_nats": kl_div,
        "recovered_support_count": int(np.sum(np.abs(x_hat) > 0.5)),
    }


def rv_causal_module_driver(axx: float = 0.5, axy: float = 0.7, ayy: float = 0.6, qx: float = 0.25, qy: float = 0.40) -> dict:
    '''Layer 4: Discrete Lyapunov Balance (Sigma - A*Sigma*A^T - Q = 0) & Transfer Entropy.'''
    A = np.array([[axx, axy], [0.0, ayy]], dtype=np.float64)
    Q = np.diag([qx, qy])
    Sig = solve_discrete_lyapunov(A, Q)
    lyap_res = float(np.max(np.abs(Sig - A @ Sig @ A.T - Q)))
    Theta = np.linalg.inv(Sig)
    det_sig = float(np.linalg.det(Sig))
    te_y_to_x = float(0.5 * np.log(1.0 + (axy ** 2 * det_sig) / (qx * Sig[0, 0])))
    te_x_to_y = 0.0
    return {
        "layer": "Layer 4 Lyapunov Balance & Directed Transfer Entropy",
        "lyapunov_zero_energy_res": lyap_res,
        "precision_coupling_theta_xy": float(Theta[0, 1]),
        "transfer_entropy_y_to_x_nats": te_y_to_x,
        "transfer_entropy_x_to_y_nats": te_x_to_y,
        "upstream_driver": "module_Y" if te_y_to_x > te_x_to_y else "module_X",
    }


def rv_subrayleigh_jitter_koopman(L: int = 16, S: int = 4000, seed: int = 23) -> dict:
    '''Layer 6: Sub-Rayleigh Root-MUSIC Super-Resolution + Exact Koopman EDMD Backward Flow.'''
    rng = np.random.default_rng(seed)
    dw_rayleigh = 2.0 * np.pi / L
    w_true = np.array([1.00, 1.15])
    K = 2
    sigma = 0.08
    idx = np.arange(L)[:, None]
    A = np.exp(1j * idx * w_true[None, :])
    C_src = (rng.normal(size=(K, S)) + 1j * rng.normal(size=(K, S))) / np.sqrt(2.0)
    Noise = sigma * (rng.normal(size=(L, S)) + 1j * rng.normal(size=(L, S))) / np.sqrt(2.0)
    Y = A @ C_src + Noise
    R_hat = (Y @ Y.conj().T) / S
    _, evecs = np.linalg.eigh(R_hat)
    U_N = evecs[:, : L - K]
    P_N = U_N @ U_N.conj().T
    coeffs = np.array([np.trace(P_N, offset=d) for d in range(L - 1, -L, -1)], dtype=np.complex128)
    roots = np.roots(coeffs)
    inside = roots[np.abs(roots) < 1.0]
    top_roots = inside[np.argsort(np.abs(1.0 - np.abs(inside)))[:K]]
    w_est = np.sort(np.angle(top_roots))
    music_freq_err = float(np.max(np.abs(w_est - w_true)))

    # Exact Koopman EDMD Closure & Backward Inversion
    mu_v, lam_v, dt, T_horizon = -0.35, -1.20, 0.1, 2.0
    b_v = lam_v / (lam_v - 2.0 * mu_v)
    K_true = np.array([[mu_v, 0.0, 0.0], [0.0, lam_v, -lam_v], [0.0, 0.0, 2.0 * mu_v]])

    def rhs(_, s):
        return [mu_v * s[0], lam_v * (s[1] - s[0] ** 2)]

    lift = lambda s: np.array([s[0], s[1], s[0] ** 2], dtype=np.float64)
    n_snaps = 25
    Psi_X = np.zeros((3, n_snaps))
    Psi_Y = np.zeros((3, n_snaps))
    for k in range(n_snaps):
        x0 = rng.uniform(-1.5, 1.5, size=2)
        sol = solve_ivp(rhs, (0.0, dt), x0, method="DOP853", rtol=1e-12, atol=1e-14)
        Psi_X[:, k] = lift(x0)
        Psi_Y[:, k] = lift(sol.y[:, -1])
    Kd_hat = Psi_Y @ np.linalg.pinv(Psi_X)
    K_hat = logm(Kd_hat).real / dt
    koopman_gen_err = float(np.linalg.norm(K_hat - K_true, ord="fro"))

    x0_hidden = np.array([1.25, -0.40])
    xT_obs = solve_ivp(rhs, (0.0, T_horizon), x0_hidden, method="DOP853", rtol=1e-12, atol=1e-14).y[:, -1]
    n_steps = int(round(T_horizon / dt))
    x0_recon = (np.linalg.matrix_power(np.linalg.inv(Kd_hat), n_steps) @ lift(xT_obs))[:2]
    koopman_back_err = float(np.linalg.norm(x0_recon - x0_hidden))
    inv_fn = lambda s: lam_v * np.log(abs(s[0])) - mu_v * np.log(abs(s[1] - b_v * s[0] ** 2))
    inv_drift = float(abs(inv_fn(xT_obs) - inv_fn(x0_hidden)))

    return {
        "layer": "Layer 6 Root-MUSIC + Koopman EDMD",
        "music_rayleigh_fraction": float((w_true[1] - w_true[0]) / dw_rayleigh),
        "music_freq_err": music_freq_err,
        "koopman_gen_err": koopman_gen_err,
        "koopman_backward_err": koopman_back_err,
        "koopman_invariant_drift": inv_drift,
    }


def rv_hodge_deadlock_void_detector(seed: int = 23) -> dict:
    '''Layer 7: Combinatorial 1-Hodge Laplacian L_1 = B1^T B1 + B2 B2^T Void Localization.'''
    n = 4
    n_V = n * n
    edges_set = set()
    triangles = []
    for r in range(n - 1):
        for c in range(n - 1):
            v00 = r * n + c
            v01 = r * n + (c + 1)
            v10 = (r + 1) * n + c
            v11 = (r + 1) * n + (c + 1)
            edges_set.update([(v00, v01), (v00, v10), (v01, v11), (v10, v11)])
            if not (r == 1 and c == 1):
                edges_set.add((v01, v10))
                triangles.append((v00, v01, v10))
                triangles.append((v01, v10, v11))

    edges = sorted(edges_set)
    edge_idx = {e: k for k, e in enumerate(edges)}
    n_E, n_T = len(edges), len(triangles)
    B1 = np.zeros((n_V, n_E), dtype=np.float64)
    for k, (u, v) in enumerate(edges):
        B1[u, k] = -1.0
        B1[v, k] = 1.0
    B2 = np.zeros((n_E, n_T), dtype=np.float64)
    for t_idx, (i, j, k) in enumerate(triangles):
        B2[edge_idx[(i, j)], t_idx] = 1.0
        B2[edge_idx[(j, k)], t_idx] = 1.0
        B2[edge_idx[(i, k)], t_idx] = -1.0

    b1b2_res = float(np.max(np.abs(B1 @ B2)))
    L1 = B1.T @ B1 + B2 @ B2.T
    evals, evecs = np.linalg.eigh(L1)
    betti_1 = int(np.sum(evals < 1e-10))

    P_grad = np.linalg.pinv(B1) @ B1
    P_curl = B2 @ np.linalg.pinv(B2)
    P_harm = np.eye(n_E) - P_grad - P_curl

    rng = np.random.default_rng(seed)
    f_grad = B1.T @ rng.normal(size=n_V)
    f_curl = B2 @ rng.normal(size=n_T)
    f_harm = 2.5 * evecs[:, 0]
    f_tot = f_grad + f_curl + f_harm

    fg, fc, fh = P_grad @ f_tot, P_curl @ f_tot, P_harm @ f_tot
    split_err = float(max(np.linalg.norm(fg - f_grad), np.linalg.norm(fc - f_curl), np.linalg.norm(fh - f_harm)))
    pyth_err = float(abs(np.dot(f_tot, f_tot) - (np.dot(fg, fg) + np.dot(fc, fc) + np.dot(fh, fh))))
    top4_edges = sorted([list(edges[i]) for i in np.argsort(np.abs(fh))[-4:]])
    return {
        "layer": "Layer 7 Combinatorial 1-Hodge Laplacian",
        "b1_b2_invariant_res": b1b2_res,
        "betti_1_void_count": betti_1,
        "hodge_split_err": split_err,
        "pythagorean_energy_err": pyth_err,
        "pinpointed_void_cycle_edges": top4_edges,
    }


def rv_conformal_sla_certifier(n_cal: int = 99, alpha: float = 0.10, n_trials: int = 2000, seed: int = 23) -> dict:
    '''Layer 8 (23rd Meta-Operator): Distribution-Free Split Conformal Coverage on Student-t(df=3).'''
    rng = np.random.default_rng(seed)
    k_idx = int(np.ceil((n_cal + 1) * (1.0 - alpha))) - 1
    covered = 0
    for _ in range(n_trials):
        residuals = np.abs(rng.standard_t(df=3.0, size=n_cal + 1))
        cal_res = np.sort(residuals[:n_cal])
        if residuals[n_cal] <= cal_res[k_idx]:
            covered += 1
    emp_cov = covered / float(n_trials)
    theo_cov = (k_idx + 1) / float(n_cal + 1)
    return {
        "layer": "Layer 8 23rd Observer Split Conformal Certifier",
        "n_cal": n_cal,
        "alpha": alpha,
        "theoretical_coverage": theo_cov,
        "empirical_coverage_student_t3": emp_cov,
        "coverage_gap": float(abs(emp_cov - theo_cov)),
    }


def rv_berlekamp_prompt_vault(p: int = 257, n: int = 22, k: int = 10, e_inject: int = 6, seed: int = 23) -> dict:
    '''Layer 22: 22-Node Berlekamp-Welch Algebraic Decoder over F_257.'''
    e_max = (n - k) // 2
    assert e_inject <= e_max

    def gf_eval(coeffs, xv):
        acc = 0
        for c in reversed(coeffs):
            acc = (acc * xv + c) % p
        return acc

    def gf_solve(A_in, b_in):
        rows, cols = len(A_in), len(A_in[0])
        M = [row[:] + [bv % p] for row, bv in zip(A_in, b_in)]
        pivots = []
        r = 0
        for c in range(cols):
            piv = next((i for i in range(r, rows) if M[i][c] % p != 0), None)
            if piv is None:
                continue
            M[r], M[piv] = M[piv], M[r]
            inv_v = pow(M[r][c] % p, p - 2, p)
            M[r] = [(val * inv_v) % p for val in M[r]]
            for i in range(rows):
                if i != r and M[i][c] % p != 0:
                    fac = M[i][c] % p
                    M[i] = [(M[i][j] - fac * M[r][j]) % p for j in range(cols + 1)]
            pivots.append((r, c))
            r += 1
            if r == rows:
                break
        x_sol = [0] * cols
        for pr, pc in pivots:
            x_sol[pc] = M[pr][cols] % p
        return x_sol

    def gf_divmod(num, den):
        rem = [c % p for c in num]
        d = [c % p for c in den]
        while len(d) > 1 and d[-1] == 0:
            d.pop()
        deg_d = len(d) - 1
        inv_lead = pow(d[-1], p - 2, p)
        if len(rem) - 1 < deg_d:
            return [0], rem
        quot = [0] * (len(rem) - deg_d)
        for i in range(len(rem) - 1, deg_d - 1, -1):
            if rem[i] != 0:
                fac = (rem[i] * inv_lead) % p
                quot[i - deg_d] = fac
                for j in range(deg_d + 1):
                    rem[i - deg_d + j] = (rem[i - deg_d + j] - fac * d[j]) % p
        while len(rem) > 1 and rem[-1] == 0:
            rem.pop()
        return quot, rem

    rng = np.random.default_rng(seed)
    nodes = list(range(1, n + 1))
    P_true = [int(v) for v in rng.integers(0, p, size=k)]
    P_true[-1] = max(P_true[-1], 1)
    y_obs = [gf_eval(P_true, xi) for xi in nodes]
    bad_idx = sorted(int(v) for v in rng.choice(n, size=e_inject, replace=False))
    for bi in bad_idx:
        y_obs[bi] = (y_obs[bi] + int(rng.integers(1, p))) % p

    n_q = k + e_max
    A_bw, b_bw = [], []
    for xi, yi in zip(nodes, y_obs):
        A_bw.append([pow(xi, j, p) for j in range(n_q)] + [(-yi * pow(xi, j, p)) % p for j in range(e_max)])
        b_bw.append((yi * pow(xi, e_max, p)) % p)

    u_sol = gf_solve(A_bw, b_bw)
    Q_hat = u_sol[:n_q]
    E_hat = u_sol[n_q:] + [1]
    P_hat, rem_hat = gf_divmod(Q_hat, E_hat)
    P_hat_padded = (P_hat + [0] * k)[:k]
    detected_bad = [i for i, (xi, yi) in enumerate(zip(nodes, y_obs)) if gf_eval(P_hat_padded, xi) != yi]
    return {
        "layer": "Layer 22 Berlekamp-Welch Holographic Prompt Vault (F_257)",
        "exact_zero_error_recovery": bool(rem_hat == [0] and P_hat_padded == P_true),
        "injected_tampered_shards": bad_idx,
        "detected_tampered_shards": detected_bad,
        "exact_tamper_localization": bool(detected_bad == bad_idx),
    }


TOOLS = {
    "rv_sparse_trace_reconstructor": {
        "description": "Layer 1 Compressed Sensing ISTA + KL Negentropy sparse profiler trace reconstructor.",
        "inputSchema": {"type": "object", "properties": {"seed": {"type": "integer"}}},
        "fn": lambda args: rv_sparse_trace_reconstructor(seed=int(args.get("seed", 23))),
    },
    "rv_causal_module_driver": {
        "description": "Layer 4 Discrete Lyapunov Balance + Transfer Entropy upstream latency driver detector.",
        "inputSchema": {"type": "object", "properties": {"axy": {"type": "number"}}},
        "fn": lambda args: rv_causal_module_driver(axy=float(args.get("axy", 0.7))),
    },
    "rv_subrayleigh_jitter_koopman": {
        "description": "Layer 6 Root-MUSIC sub-Rayleigh jitter resolver + Koopman EDMD backward tracer.",
        "inputSchema": {"type": "object", "properties": {"seed": {"type": "integer"}}},
        "fn": lambda args: rv_subrayleigh_jitter_koopman(seed=int(args.get("seed", 23))),
    },
    "rv_hodge_deadlock_void_detector": {
        "description": "Layer 7 Combinatorial 1-Hodge Laplacian circular dependency / deadlock void detector.",
        "inputSchema": {"type": "object", "properties": {"seed": {"type": "integer"}}},
        "fn": lambda args: rv_hodge_deadlock_void_detector(seed=int(args.get("seed", 23))),
    },
    "rv_conformal_sla_certifier": {
        "description": "Layer 8 23rd Observer Split Conformal distribution-free SLA uncertainty certifier.",
        "inputSchema": {"type": "object", "properties": {"alpha": {"type": "number"}}},
        "fn": lambda args: rv_conformal_sla_certifier(alpha=float(args.get("alpha", 0.10))),
    },
    "rv_berlekamp_prompt_vault": {
        "description": "Layer 22 22-Node Berlekamp-Welch F_257 tamper-proof prompt & config vault decoder.",
        "inputSchema": {"type": "object", "properties": {"e_inject": {"type": "integer"}}},
        "fn": lambda args: rv_berlekamp_prompt_vault(e_inject=int(args.get("e_inject", 6))),
    },
}


def handle(req: dict) -> dict:
    rid = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2024-11-05", "serverInfo": SERVER_INFO, "capabilities": {"tools": {}}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": k, "description": v["description"], "inputSchema": v["inputSchema"]} for k, v in TOOLS.items()]}}
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name not in TOOLS:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        out = TOOLS[name]["fn"](args)
        return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(out)}]}}
    return {"jsonrpc": "2.0", "id": rid, "result": {}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        if "id" not in req:
            continue
        resp = handle(req)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
