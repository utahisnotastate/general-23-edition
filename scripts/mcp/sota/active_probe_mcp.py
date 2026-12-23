#!/usr/bin/env python3
"""
ZEO Active Probe MCP + MCP Apps Server (Layer 5 World-A Operator)
Implements:
  1. d_optimal_next_probe  -> aux_pane + global MCP App (Rayleigh eigenprobe & telescoping negentropy)
  2. harmonic_graph_infer  -> inline MCP App card (Graph Laplacian Harmonic Extension L_II u_I = -L_IB g & Effective Resistance)
  3. zeo_trace_file_viewer -> dedicated custom file viewer entrypoint (.zeotrace, .zeograph)
Returns both plain-text content AND structuredContent so Antigravity CLI/IDE and App v2.34.0+ all work cleanly.
"""
import argparse
import json
import math
import sys
from typing import Any, Dict, List, Tuple
import numpy as np

SERVER_INFO = {"name": "zeo-active-probe", "version": "1.0.0"}

UI_PANEL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>ZEO Active Probe Board</title>
<style>
  :root { color-scheme: dark; --bg: #0b0e14; --panel: #121824; --accent: #38bdf8; --gold: #f59e0b; --text: #e2e8f0; --muted: #94a3b8; }
  body { margin: 0; padding: 16px; background: var(--bg); color: var(--text); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .card { background: var(--panel); border: 1px solid #1e293b; border-radius: 10px; padding: 14px; margin-bottom: 12px; }
  h1 { font-size: 15px; margin: 0 0 8px 0; color: var(--accent); letter-spacing: 0.04em; }
  .kpi { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .kpi div { background: #0f172a; padding: 10px; border-radius: 8px; border: 1px solid #1e293b; }
  .label { font-size: 11px; color: var(--muted); }
  .val { font-size: 16px; color: var(--gold); font-weight: 700; margin-top: 4px; }
  pre { background: #020617; padding: 10px; border-radius: 6px; overflow-x: auto; font-size: 12px; color: #7dd3fc; }
</style>
</head>
<body>
  <div class="card">
    <h1>ZEO LAYER 5 // D-OPTIMAL ACTIVE BAYESIAN PROBE BOARD</h1>
    <div class="kpi">
      <div><div class="label">OPERATOR</div><div class="val">Rayleigh Max</div></div>
      <div><div class="label">IDENTITY</div><div class="val">Telescoping</div></div>
      <div><div class="label">CSP MODE</div><div class="val">Default-Deny</div></div>
    </div>
  </div>
  <div class="card">
    <div class="label">LATEST STRUCTURED PROBE TELEMETRY</div>
    <pre id="telemetry">Awaiting tool result via io.modelcontextprotocol/ui bridge...</pre>
  </div>
<script>
  window.addEventListener("message", function (ev) {
    if (ev && ev.data && ev.data.params && ev.data.params.structuredContent) {
      document.getElementById("telemetry").textContent = JSON.stringify(ev.data.params.structuredContent, null, 2);
    }
  });
</script>
</body>
</html>
"""

UI_HARMONIC_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>ZEO Harmonic Extension Card</title>
<style>
  body { margin: 0; padding: 12px; background: #0b0e14; color: #e2e8f0; font-family: ui-monospace, monospace; font-size: 12px; }
  .hdr { color: #34d399; font-weight: 700; margin-bottom: 6px; }
  pre { background: #0f172a; padding: 8px; border-radius: 6px; overflow-x: auto; }
</style>
</head>
<body>
  <div class="hdr">ZEO LAYER 5 // GRAPH LAPLACIAN HARMONIC EXTENSION (L_II u_I = -L_IB g)</div>
  <pre id="out">Awaiting harmonic inference result...</pre>
<script>
  window.addEventListener("message", function (ev) {
    if (ev && ev.data && ev.data.params && ev.data.params.structuredContent) {
      document.getElementById("out").textContent = JSON.stringify(ev.data.params.structuredContent, null, 2);
    }
  });
</script>
</body>
</html>
"""

UI_FILE_VIEWER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>ZEO Trace & Graph Viewer</title>
<style>
  body { margin: 0; padding: 16px; background: #090d16; color: #e2e8f0; font-family: ui-monospace, monospace; }
  h2 { font-size: 14px; color: #a78bfa; margin: 0 0 10px 0; }
  pre { background: #111827; border: 1px solid #1f2937; padding: 12px; border-radius: 8px; font-size: 12px; }
</style>
</head>
<body>
  <h2>ZEO CUSTOM FILE VIEWER (.zeotrace / .zeograph)</h2>
  <pre id="content">Ready to read opaque antigravity-file:// URI via resources/read...</pre>
</body>
</html>
"""

UI_RESOURCES = {
    "ui://zeo-active-probe/panel.html": {
        "uri": "ui://zeo-active-probe/panel.html",
        "name": "ZEO Active Probe Board",
        "description": "Interactive side-panel and full-page D-Optimal sensing board.",
        "mimeType": "text/html;profile=mcp-app",
        "text": UI_PANEL_HTML,
    },
    "ui://zeo-active-probe/harmonic-card.html": {
        "uri": "ui://zeo-active-probe/harmonic-card.html",
        "name": "ZEO Harmonic Extension Inline Card",
        "description": "Inline chat card for Graph Laplacian harmonic state reconstruction.",
        "mimeType": "text/html;profile=mcp-app",
        "text": UI_HARMONIC_HTML,
    },
    "ui://zeo-active-probe/trace-viewer.html": {
        "uri": "ui://zeo-active-probe/trace-viewer.html",
        "name": "ZEO Trace File Viewer",
        "description": "Custom Antigravity file viewer for .zeotrace and .zeograph files.",
        "mimeType": "text/html;profile=mcp-app",
        "text": UI_FILE_VIEWER_HTML,
    },
}


def op_d_optimal_next_probe(args: Dict[str, Any]) -> Dict[str, Any]:
    cov_raw = args.get("covariance", [[4.0, 1.2, 0.3], [1.2, 2.0, 0.4], [0.3, 0.4, 0.6]])
    noise_std = float(args.get("noise_std", 0.5))
    num_steps = int(args.get("num_steps", 3))
    if noise_std <= 0:
        raise ValueError("noise_std must be strictly positive")

    sigma0 = np.array(cov_raw, dtype=float)
    sigma0 = 0.5 * (sigma0 + sigma0.T)
    n = sigma0.shape[0]
    sigma = sigma0.copy()
    probes: List[np.ndarray] = []
    step_gains: List[float] = []

    for _ in range(min(max(1, num_steps), n)):
        eigvals, eigvecs = np.linalg.eigh(sigma)
        idx = int(np.argmax(eigvals))
        a = eigvecs[:, idx]
        a = a / np.linalg.norm(a)
        var_a = float(a @ sigma @ a)
        gain = 0.5 * math.log(1.0 + var_a / (noise_std ** 2))
        probes.append(a)
        step_gains.append(gain)
        # Exact Kalman/Woodbury covariance update
        denom = var_a + noise_std ** 2
        sigma = sigma - np.outer(sigma @ a, a @ sigma) / denom
        sigma = 0.5 * (sigma + sigma.T)

    A = np.vstack(probes)
    batch_mat = np.eye(n) + (sigma0 @ (A.T @ A)) / (noise_std ** 2)
    sign, logdet = np.linalg.slogdet(batch_mat)
    batch_negentropy = float(0.5 * logdet) if sign > 0 else 0.0
    telescoping_sum = float(sum(step_gains))
    telescoping_error = abs(batch_negentropy - telescoping_sum)

    # Compare against isotropic/uniform probe baseline
    u = np.ones(n, dtype=float) / math.sqrt(n)
    baseline_step1 = 0.5 * math.log(1.0 + float(u @ sigma0 @ u) / (noise_std ** 2))

    return {
        "dimension": n,
        "noise_std": noise_std,
        "num_steps": len(probes),
        "optimal_probes": [[round(float(v), 8) for v in p] for p in probes],
        "step_negentropy_nats": [round(g, 10) for g in step_gains],
        "telescoping_sum_nats": round(telescoping_sum, 10),
        "batch_logdet_nats": round(batch_negentropy, 10),
        "telescoping_identity_error": telescoping_error,
        "step1_gain_over_uniform_ratio": round(step_gains[0] / max(baseline_step1, 1e-12), 6),
        "posterior_trace": float(np.trace(sigma)),
    }


def op_harmonic_graph_infer(args: Dict[str, Any]) -> Dict[str, Any]:
    adj = np.array(
        args.get(
            "adjacency",
            [
                [0, 1, 1, 0, 0],
                [1, 0, 1, 1, 0],
                [1, 1, 0, 1, 1],
                [0, 1, 1, 0, 1],
                [0, 0, 1, 1, 0],
            ],
        ),
        dtype=float,
    )
    boundary_indices = [int(i) for i in args.get("boundary_indices", [0, 4])]
    boundary_values = [float(v) for v in args.get("boundary_values", [1.0, 0.0])]
    n = adj.shape[0]
    if len(boundary_indices) != len(boundary_values):
        raise ValueError("boundary_indices and boundary_values must match in length")

    adj = 0.5 * (adj + adj.T)
    deg = np.diag(np.sum(adj, axis=1))
    L = deg - adj

    b_set = set(boundary_indices)
    interior_indices = [i for i in range(n) if i not in b_set]
    g = np.array(boundary_values, dtype=float)

    L_II = L[np.ix_(interior_indices, interior_indices)]
    L_IB = L[np.ix_(interior_indices, boundary_indices)]
    u_I = np.linalg.solve(L_II, -L_IB @ g)

    u_full = np.zeros(n, dtype=float)
    for idx, val in zip(boundary_indices, boundary_values):
        u_full[idx] = val
    for idx, val in zip(interior_indices, u_I):
        u_full[idx] = float(val)

    interior_residual = float(np.max(np.abs(L_II @ u_I + L_IB @ g)))
    dirichlet_energy = float(u_full @ L @ u_full)

    # Effective resistance between first two boundary nodes using Moore-Penrose pseudoinverse L^+
    L_pinv = np.linalg.pinv(L, rcond=1e-12)
    i0, i1 = boundary_indices[0], boundary_indices[-1]
    e_diff = np.zeros(n, dtype=float)
    e_diff[i0] = 1.0
    e_diff[i1] = -1.0
    r_eff = float(e_diff @ L_pinv @ e_diff)

    return {
        "num_nodes": n,
        "boundary_indices": boundary_indices,
        "interior_indices": interior_indices,
        "reconstructed_state": [round(float(x), 8) for x in u_full],
        "interior_laplacian_residual": interior_residual,
        "dirichlet_energy": round(dirichlet_energy, 8),
        "effective_resistance_pair": [i0, i1],
        "effective_resistance": round(r_eff, 8),
    }


TOOLS_SCHEMA = [
    {
        "name": "d_optimal_next_probe",
        "description": "Compute D-Optimal Rayleigh eigenprobes and verify the telescoping negentropy identity for active Bayesian sensing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "covariance": {"type": "array", "description": "Prior symmetric positive-definite covariance matrix"},
                "noise_std": {"type": "number", "default": 0.5},
                "num_steps": {"type": "integer", "default": 3}
            }
        },
        "_meta": {
            "ui": {
                "resourceUri": "ui://zeo-active-probe/panel.html"
            },
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "ZEO Active Probe Board"},
                    {"type": "global", "title": "ZEO Active Probe Board"}
                ]
            }
        }
    },
    {
        "name": "harmonic_graph_infer",
        "description": "Reconstruct interior node states via Graph Laplacian Harmonic Extension (L_II u_I = -L_IB g) and compute Effective Resistance.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "adjacency": {"type": "array", "description": "Symmetric graph adjacency matrix"},
                "boundary_indices": {"type": "array", "items": {"type": "integer"}},
                "boundary_values": {"type": "array", "items": {"type": "number"}}
            }
        },
        "_meta": {
            "ui": {
                "resourceUri": "ui://zeo-active-probe/harmonic-card.html"
            }
        }
    },
    {
        "name": "zeo_trace_file_viewer",
        "description": "Host-invoked custom file viewer for .zeotrace and .zeograph files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "resourceUri": {"type": "string"}
                    }
                }
            }
        },
        "_meta": {
            "ui": {
                "resourceUri": "ui://zeo-active-probe/trace-viewer.html"
            },
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {
                        "type": "file",
                        "title": "ZEO Trace & Graph Viewer",
                        "extensions": [".zeotrace", ".zeograph"]
                    }
                ]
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
                "capabilities": {
                    "tools": {},
                    "resources": {},
                    "extensions": {
                        "io.modelcontextprotocol/ui": {}
                    }
                }
            }
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SCHEMA}}
    if method == "resources/list":
        items = [
            {
                "uri": r["uri"],
                "name": r["name"],
                "description": r["description"],
                "mimeType": r["mimeType"],
            }
            for r in UI_RESOURCES.values()
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": items}}
    if method == "resources/read":
        uri = params.get("uri", "")
        if uri not in UI_RESOURCES:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"}}
        res = UI_RESOURCES[uri]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {
                        "uri": res["uri"],
                        "mimeType": res["mimeType"],
                        "text": res["text"],
                    }
                ]
            }
        }
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            if name == "d_optimal_next_probe":
                out = op_d_optimal_next_probe(arguments)
            elif name == "harmonic_graph_infer":
                out = op_harmonic_graph_infer(arguments)
            elif name == "zeo_trace_file_viewer":
                file_obj = arguments.get("file") or {}
                out = {"viewer": "zeo-trace-file-viewer", "file": file_obj, "status": "ready"}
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
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Error: {exc}"}]
                }
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mcp-stdio", action="store_true")
    args = parser.parse_args()
    if not args.mcp_stdio:
        print(json.dumps(op_d_optimal_next_probe({}), indent=2))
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
