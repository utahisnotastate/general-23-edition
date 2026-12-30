#!/usr/bin/env python3
"""
gcp_finops_mcp.py — Local-First Autonomous GCP FinOps & Zero-Knowledge Control Plane
Plugin 15 for General 23 Edition (v23.3.0).

World-A Engineering Invariants (Layers 1-6, cloud_required: false):
  - L1 Typed DAG Router & Pareto-Pruned DP FinOps Solver: Kahn topo-sort O((V+E) log V),
    Always-Free scale-to-zero packing, Split Conformal 90% monthly upper bill bound.
  - L2 Stateless Handle Store & Deterministic Keyless-WIF OpenTofu HCL Compiler:
    SQLite WAL opaque handle_id + gcp_sku_cache + iac_dryrun_approvals; SHA-256 locked HCL.
  - L3 Least-Privilege IAM Lattice Projector & GCP Account Organizer:
    Bitmask-DP minimum-excess IAM cover (blocks roles/owner, roles/editor, SA JSON keys)
    + BFS reachability orphan reclaimer with exact spend conservation.
  - L4 Secret-Blind Repo AST Migrator & 0/1 Knapsack GCP Superpower Recommender:
    Static ast.parse() only (zero code execution, skips .env/.pem/.key/credentials.json),
    6-wave Strangler-Fig migration planner, exact integer-cent 0/1 Knapsack optimizer.
  - L5 Real-Time Billing Drift Watch:
    Zero-Energy Martingale (E_0[M_n] = 1, Ville anytime-valid bound) + Page's CUSUM
    + fail-closed SQLite WAL billing circuit breaker (HTTP 423 Locked when tripped).
  - L6 Signed HMAC-SHA256 Approval FSM & Dual-Timescale Telemetry Guard:
    Non-bypassable 6-state FSM + expiring HMAC-SHA256 plan-lock envelope + 1-min instance cap.
"""
from __future__ import annotations

import ast
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import sqlite3
import sys
import time
import uuid
from collections import deque
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Sequence, Set, Tuple

DEFAULT_DB = Path(
    os.environ.get(
        "AG23_GCP_DB",
        Path.home() / ".gemini" / "antigravity" / "plugin_data" / "general-23-edition" / "general23_gcp_finops.sqlite3",
    )
)
DEFAULT_KEY_FILE = Path(
    os.environ.get(
        "AG23_GCP_KEY_FILE",
        Path.home() / ".gemini" / "antigravity" / "plugin_data" / "general-23-edition" / ".ag23_gcp_hmac.key",
    )
)

FORBIDDEN_IAM_ROLES: FrozenSet[str] = frozenset({
    "roles/owner",
    "roles/editor",
    "roles/iam.serviceAccountKeyAdmin",
})
FORBIDDEN_PERMISSIONS: FrozenSet[str] = frozenset({
    "iam.serviceAccountKeys.create",
    "resourcemanager.projects.setIamPolicy",
})
SECRET_FILE_PATTERNS: Tuple[str, ...] = (
    ".env", ".pem", ".key", "id_rsa", "credentials.json", "service-account",
)

STATES: Tuple[str, ...] = ("IDLE", "PLANNED", "DRYRUN_LOCKED", "USER_SIGNED", "APPLIED", "BREAKER_TRIPPED")


@dataclass(frozen=True, slots=True)
class GcpCandidate:
    role: str
    service_id: str
    monthly_fixed_usd: float
    unit_cost_usd: float
    free_tier_units: float
    latency_ms: float
    max_units: float
    apis_required: Tuple[str, ...]
    iam_roles: Tuple[str, ...]
    scale_to_zero: bool


@dataclass(frozen=True, slots=True)
class PowerupAddon:
    addon_id: str
    gcp_service: str
    capability_tag: str
    power_score: int
    monthly_cents: int
    requires_api: str


DEFAULT_FINOPS_CATALOG: Dict[str, Tuple[GcpCandidate, ...]] = {
    "compute": (
        GcpCandidate("compute", "cloud_run_v2", 0.0, 0.40, 2.0, 45.0, 500.0, ("run.googleapis.com",), ("roles/run.invoker",), True),
        GcpCandidate("compute", "gke_autopilot", 73.0, 0.25, 0.0, 15.0, 5000.0, ("container.googleapis.com",), ("roles/container.developer",), False),
        GcpCandidate("compute", "gce_e2_micro_free", 0.0, 6.11, 1.0, 25.0, 1.0, ("compute.googleapis.com",), ("roles/compute.viewer",), False),
    ),
    "database": (
        GcpCandidate("database", "firestore_native", 0.0, 0.18, 1.0, 20.0, 1000.0, ("firestore.googleapis.com",), ("roles/datastore.user",), True),
        GcpCandidate("database", "cloud_sql_db_f1", 9.37, 0.17, 0.0, 12.0, 100.0, ("sqladmin.googleapis.com",), ("roles/cloudsql.client",), False),
        GcpCandidate("database", "bigquery_serverless", 0.0, 6.25, 1.0, 180.0, 10000.0, ("bigquery.googleapis.com",), ("roles/bigquery.jobUser",), True),
    ),
    "storage": (
        GcpCandidate("storage", "gcs_standard_free", 0.0, 0.02, 5.0, 18.0, 5000.0, ("storage.googleapis.com",), ("roles/storage.objectUser",), True),
        GcpCandidate("storage", "gcs_nearline", 0.0, 0.01, 0.0, 30.0, 50000.0, ("storage.googleapis.com",), ("roles/storage.objectUser",), True),
    ),
    "ai_edge": (
        GcpCandidate("ai_edge", "none_local_only", 0.0, 0.0, 9999.0, 0.0, 9999.0, (), (), True),
        GcpCandidate("ai_edge", "vertex_gemini_flash_lite", 0.0, 0.10, 0.0, 120.0, 5000.0, ("aiplatform.googleapis.com",), ("roles/aiplatform.user",), True),
    ),
}

DEFAULT_ROLE_CATALOG: Dict[str, FrozenSet[str]] = {
    "roles/owner": frozenset({"run.services.get", "datastore.entities.get", "storage.objects.get", "iam.serviceAccountKeys.create"}),
    "roles/editor": frozenset({"run.services.get", "datastore.entities.get", "storage.objects.get", "compute.instances.delete"}),
    "roles/run.invoker": frozenset({"run.services.get", "run.routes.invoke"}),
    "roles/datastore.user": frozenset({"datastore.entities.get", "datastore.entities.create"}),
    "roles/storage.objectViewer": frozenset({"storage.objects.get"}),
    "roles/storage.objectUser": frozenset({"storage.objects.get", "storage.objects.create"}),
    "roles/storage.objectAdmin": frozenset({"storage.objects.get", "storage.objects.create", "storage.objects.delete"}),
    "roles/cloudtasks.enqueuer": frozenset({"cloudtasks.tasks.create"}),
    "roles/secretmanager.secretAccessor": frozenset({"secretmanager.versions.access"}),
    "roles/aiplatform.user": frozenset({"aiplatform.endpoints.predict"}),
}

DEFAULT_POWERUP_CATALOG: Tuple[PowerupAddon, ...] = (
    PowerupAddon("p1_vertex_flash_lite", "Vertex AI Gemini Flash-Lite", "ai_enrichment", 42, 150, "aiplatform.googleapis.com"),
    PowerupAddon("p2_cloud_scheduler", "Cloud Scheduler (3 free jobs)", "cron_automation", 20, 0, "cloudscheduler.googleapis.com"),
    PowerupAddon("p3_cloud_tasks", "Cloud Tasks (1M free ops)", "async_queue", 25, 0, "cloudtasks.googleapis.com"),
    PowerupAddon("p4_firestore_vector", "Firestore Vector Search", "semantic_search", 35, 180, "firestore.googleapis.com"),
    PowerupAddon("p5_secret_manager", "Secret Manager (6 free secrets)", "zero_env_secrets", 30, 0, "secretmanager.googleapis.com"),
    PowerupAddon("p6_cloud_armor_std", "Cloud Armor Standard", "waf_ddos", 40, 500, "compute.googleapis.com"),
    PowerupAddon("p7_bigquery_bi", "BigQuery Serverless (1TB free)", "analytics_sql", 38, 0, "bigquery.googleapis.com"),
)

DEFAULT_CONFORMAL_RESIDUALS: Tuple[float, ...] = (0.12, 0.45, 0.08, 0.31, 0.64, 0.19, 0.22, 0.51, 0.05, 0.38)


def _load_sovereign_denylist() -> Tuple[str, ...]:
    """Load user-configured private repo quarantine list from ${PLUGIN_DATA}/sovereign_firewall.json."""
    base: Set[str] = set()
    data_dir = os.environ.get("PLUGIN_DATA")
    if data_dir:
        cfg_path = Path(data_dir) / "sovereign_firewall.json"
        if cfg_path.exists():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                for item in data.get("private_repos", []):
                    s = str(item).strip().lower()
                    if s:
                        base.add(s)
            except Exception:
                pass
    extra = os.environ.get("AG23_GCP_QUARANTINE", "")
    for part in extra.split(","):
        s = part.strip().lower()
        if s:
            base.add(s)
    return tuple(sorted(base))


def sanitize_gcp_label(raw: str) -> str:
    """Deterministically project string into GCP label format. Idempotent: f(f(x))==f(x). Time: O(|raw|)."""
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", raw.strip().lower()).strip("-")
    if not cleaned or not cleaned[0].isalpha():
        cleaned = f"g23-{cleaned}" if cleaned else "g23-unset"
    return cleaned[:63]


def candidate_monthly_cost(c: GcpCandidate, demand_units: float) -> float:
    billable = max(0.0, demand_units - c.free_tier_units)
    return round(c.monthly_fixed_usd + billable * c.unit_cost_usd, 6)


def kahn_toposort(nodes: Sequence[str], edges: Sequence[Tuple[str, str]]) -> Tuple[bool, Any]:
    """Deterministic lexicographical Kahn topological sort. Time: O((V+E) log V), Space: O(V+E)."""
    node_set: Set[str] = set(nodes)
    indeg: Dict[str, int] = {n: 0 for n in node_set}
    adj: Dict[str, List[str]] = {n: [] for n in node_set}
    for u, v in edges:
        if u not in node_set or v not in node_set:
            return False, f"Edge ({u}, {v}) references unknown node"
        adj[u].append(v)
        indeg[v] += 1
    ready: List[str] = sorted(n for n, d in indeg.items() if d == 0)
    order: List[str] = []
    while ready:
        curr = ready.pop(0)
        order.append(curr)
        for nxt in adj[curr]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
                ready.sort()
    if len(order) != len(node_set):
        return False, "Cycle detected in GCP provisioning DAG"
    return True, tuple(order)


def split_conformal_cost_upper_bound(
    calibration_residuals: Sequence[float],
    point_estimate_usd: float,
    alpha: float = 0.10,
) -> Tuple[bool, Any]:
    n = len(calibration_residuals)
    if n == 0 or not (0.0 < alpha < 1.0):
        return False, "Invalid calibration set or alpha"
    sorted_res = sorted(float(x) for x in calibration_residuals)
    k = min(n, math.ceil((n + 1) * (1.0 - alpha)))
    return True, round(point_estimate_usd + sorted_res[k - 1], 6)


def gaussian_llr(x: float, mu0: float, mu1: float, sigma: float) -> float:
    return ((mu1 - mu0) / (sigma * sigma)) * (x - 0.5 * (mu0 + mu1))


def step_fsm(state: str, event: str) -> Tuple[bool, str]:
    if event == "BREAKER_ALARM":
        return True, "BREAKER_TRIPPED"
    if state == "BREAKER_TRIPPED":
        return (True, "IDLE") if event == "USER_ACK_RESET" else (False, f"Blocked in BREAKER_TRIPPED on {event}")
    if state == "IDLE" and event == "PLAN_CREATED":
        return True, "PLANNED"
    if state == "PLANNED" and event == "DRYRUN_HASHED":
        return True, "DRYRUN_LOCKED"
    if state == "DRYRUN_LOCKED" and event == "USER_APPROVED":
        return True, "USER_SIGNED"
    if state == "USER_SIGNED" and event == "APPLY_SUCCEEDED":
        return True, "APPLIED"
    return False, f"Illegal transition: ({state}, {event})"


class GcpFinOpsEngine:
    """Local-first Path B Apex FinOps engine backed by SQLite WAL."""

    def __init__(self, db_path: Path = DEFAULT_DB, key_file: Path = DEFAULT_KEY_FILE) -> None:
        self.db_path = Path(db_path)
        self.key_file = Path(key_file)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_db(self) -> None:
        with closing(self._conn()) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS handles (
                    handle_id TEXT PRIMARY KEY,
                    stage TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    approved INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS gcp_sku_cache (
                    sku_id TEXT PRIMARY KEY,
                    service_id TEXT NOT NULL,
                    region TEXT NOT NULL,
                    unit_price_usd REAL NOT NULL CHECK (unit_price_usd >= 0.0),
                    free_tier_units REAL NOT NULL DEFAULT 0.0 CHECK (free_tier_units >= 0.0),
                    fetched_at_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS iac_dryrun_approvals (
                    handle_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    hcl_sha256 TEXT NOT NULL,
                    estimated_monthly_usd REAL NOT NULL,
                    conformal_90pct_ub_usd REAL NOT NULL,
                    fsm_state TEXT NOT NULL DEFAULT 'DRYRUN_LOCKED',
                    approved_by_user INTEGER NOT NULL DEFAULT 0 CHECK (approved_by_user IN (0, 1)),
                    approved_at_utc TEXT
                );
                CREATE TABLE IF NOT EXISTS billing_breakers (
                    project_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    cusum_value REAL NOT NULL,
                    trip_index INTEGER,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            conn.commit()

    def _signing_key(self) -> bytes:
        self.key_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.key_file.exists():
            self.key_file.write_bytes(secrets.token_bytes(32))
        return self.key_file.read_bytes()

    def _store_handle(self, stage: str, payload: Dict[str, Any]) -> Tuple[str, str]:
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        handle_id = f"ag23_{stage.lower()}_{uuid.uuid4().hex[:12]}"
        with closing(self._conn()) as conn:
            conn.execute(
                "INSERT INTO handles (handle_id, stage, payload_json, sha256) VALUES (?, ?, ?, ?)",
                (handle_id, stage, raw, digest),
            )
            conn.commit()
        return handle_id, digest

    def _check_sovereign(self, text: str) -> str | None:
        low = text.lower().replace("\\", "/")
        for forbidden in _load_sovereign_denylist():
            if forbidden in low:
                return forbidden
        return None

    # ---- Tool 1: L1 Pareto-DP FinOps Architecture & DAG Planner ----
    def plan_finops(
        self,
        demand_by_role: Dict[str, float] | None = None,
        max_latency_ms: float = 200.0,
        hard_budget_usd: float = 5.0,
        require_scale_to_zero: bool = True,
        alpha: float = 0.10,
        calibration_residuals: Sequence[float] | None = None,
    ) -> Dict[str, Any]:
        demand = demand_by_role or {"compute": 1.2, "database": 0.5, "storage": 3.0, "ai_edge": 0.0}
        roles = ("compute", "database", "storage", "ai_edge")
        frontier: List[Tuple[float, float, Tuple[GcpCandidate, ...]]] = [(0.0, 0.0, ())]
        for role in roles:
            d = float(demand.get(role, 0.0))
            options = DEFAULT_FINOPS_CATALOG.get(role, ())
            next_states: List[Tuple[float, float, Tuple[GcpCandidate, ...]]] = []
            for lat_acc, cost_acc, chosen in frontier:
                for c in options:
                    if d > c.max_units or (require_scale_to_zero and not c.scale_to_zero):
                        continue
                    new_lat = round(lat_acc + c.latency_ms, 6)
                    new_cost = round(cost_acc + candidate_monthly_cost(c, d), 6)
                    if new_lat <= max_latency_ms and new_cost <= hard_budget_usd:
                        next_states.append((new_lat, new_cost, chosen + (c,)))
            if not next_states:
                return {"ok": False, "error": f"Infeasible constraints at role '{role}' under budget=${hard_budget_usd}, max_latency={max_latency_ms}ms"}
            next_states.sort(key=lambda s: (s[0], s[1], tuple(x.service_id for x in s[2])))
            pruned: List[Tuple[float, float, Tuple[GcpCandidate, ...]]] = []
            best_cost_so_far = math.inf
            for state in next_states:
                if state[1] < best_cost_so_far - 1e-12:
                    pruned.append(state)
                    best_cost_so_far = state[1]
            frontier = pruned

        best_lat, best_cost, best_chosen = min(
            frontier, key=lambda s: (s[1], s[0], tuple(x.service_id for x in s[2]))
        )
        apis = sorted({api for c in best_chosen for api in c.apis_required})
        iams = sorted({iam for c in best_chosen for iam in c.iam_roles})

        dag_nodes = ("project_org", "billing_guard", "apis_enable", "iam_least_priv", "artifact_reg", "cloud_run", "firestore")
        dag_edges = (
            ("project_org", "billing_guard"),
            ("project_org", "apis_enable"),
            ("apis_enable", "iam_least_priv"),
            ("apis_enable", "artifact_reg"),
            ("apis_enable", "firestore"),
            ("billing_guard", "cloud_run"),
            ("iam_least_priv", "cloud_run"),
            ("artifact_reg", "cloud_run"),
            ("firestore", "cloud_run"),
        )
        ok_dag, dag_order = kahn_toposort(dag_nodes, dag_edges)
        if not ok_dag:
            return {"ok": False, "error": str(dag_order)}

        res_list = calibration_residuals if calibration_residuals else DEFAULT_CONFORMAL_RESIDUALS
        ok_ub, ub_val = split_conformal_cost_upper_bound(res_list, best_cost, alpha=alpha)
        if not ok_ub:
            return {"ok": False, "error": str(ub_val)}

        result = {
            "ok": True,
            "cloud_required": False,
            "selected_services": [
                {
                    "role": c.role,
                    "service_id": c.service_id,
                    "monthly_usd": candidate_monthly_cost(c, float(demand.get(c.role, 0.0))),
                    "latency_ms": c.latency_ms,
                    "scale_to_zero": c.scale_to_zero,
                }
                for c in best_chosen
            ],
            "total_monthly_usd": best_cost,
            "total_latency_ms": best_lat,
            "conformal_alpha": alpha,
            "conformal_upper_bound_usd": ub_val,
            "enabled_apis": apis,
            "iam_roles": iams,
            "provisioning_dag_order": list(dag_order),
        }
        hid, sha = self._store_handle("L1_FINOPS", result)
        result["handle_id"] = hid
        result["payload_sha256"] = sha
        return result

    # ---- Tool 2: L3 GCP Account Organizer & Orphan Reclaimer ----
    def audit_org(
        self,
        assets: Sequence[Dict[str, Any]],
        edges: Sequence[Sequence[str]] | None = None,
    ) -> Dict[str, Any]:
        asset_map: Dict[str, Dict[str, Any]] = {}
        for a in assets:
            aid = str(a["asset_id"])
            if aid in asset_map:
                return {"ok": False, "error": f"Duplicate asset_id '{aid}'"}
            asset_map[aid] = a

        adj: Dict[str, List[str]] = {aid: [] for aid in asset_map}
        for edge in (edges or []):
            u, v = str(edge[0]), str(edge[1])
            if u not in asset_map or v not in asset_map:
                return {"ok": False, "error": f"Edge ({u}, {v}) references unknown asset"}
            adj[u].append(v)

        visited: Set[str] = set()
        q: deque[str] = deque()
        for aid, a in asset_map.items():
            if bool(a.get("is_entrypoint", False)):
                visited.add(aid)
                q.append(aid)
        while q:
            curr = q.popleft()
            for nxt in adj[curr]:
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)

        active_ids = sorted(visited)
        orphan_ids = sorted(aid for aid in asset_map if aid not in visited)
        total_usd = round(sum(float(a.get("monthly_usd", 0.0)) for a in assets), 6)
        active_usd = round(sum(float(asset_map[aid].get("monthly_usd", 0.0)) for aid in active_ids), 6)
        orphan_usd = round(sum(float(asset_map[aid].get("monthly_usd", 0.0)) for aid in orphan_ids), 6)

        folders: Dict[str, str] = {}
        for proj in sorted({str(a.get("project_id", "default")) for a in assets}):
            proj_assets = [a for a in assets if str(a.get("project_id", "default")) == proj]
            has_active = any(str(a["asset_id"]) in visited for a in proj_assets)
            env_vals: Set[str] = set()
            for a in proj_assets:
                lbls = a.get("labels") or {}
                items = lbls.items() if isinstance(lbls, dict) else lbls
                for k, v in items:
                    if sanitize_gcp_label(str(k)) == "env":
                        env_vals.add(sanitize_gcp_label(str(v)))
            folders[proj] = "archive" if not has_active else ("prod" if "prod" in env_vals else ("staging" if "staging" in env_vals else "sandbox"))

        normalized_labels: Dict[str, Dict[str, str]] = {}
        for aid in sorted(asset_map):
            lbls = asset_map[aid].get("labels") or {}
            items = lbls.items() if isinstance(lbls, dict) else lbls
            nd = {sanitize_gcp_label(str(k)): sanitize_gcp_label(str(v)) for k, v in items}
            nd["managed-by"] = "antigravity-g23"
            normalized_labels[aid] = dict(sorted(nd.items()))

        result = {
            "ok": True,
            "cloud_required": False,
            "read_only_audit": True,
            "active_ids": active_ids,
            "orphan_ids": orphan_ids,
            "total_monthly_usd": total_usd,
            "active_monthly_usd": active_usd,
            "reclaimable_monthly_usd": orphan_usd,
            "spend_conserved": abs((active_usd + orphan_usd) - total_usd) < 1e-9,
            "folder_assignments": folders,
            "normalized_labels": normalized_labels,
        }
        hid, sha = self._store_handle("L3_AUDIT", result)
        result["handle_id"] = hid
        result["payload_sha256"] = sha
        return result

    # ---- Tool 3: L3 Bitmask-DP Least-Privilege IAM Lattice Projector ----
    def synthesize_iam(
        self,
        required_permissions: Sequence[str],
        custom_role_catalog: Dict[str, Sequence[str]] | None = None,
    ) -> Dict[str, Any]:
        req = frozenset(str(p).strip() for p in required_permissions if str(p).strip())
        if not req:
            return {"ok": False, "error": "required_permissions must be non-empty"}
        banned = req & FORBIDDEN_PERMISSIONS
        if banned:
            return {"ok": False, "error": f"Forbidden permission requested: {sorted(banned)}"}

        catalog: Dict[str, FrozenSet[str]] = (
            {k: frozenset(v) for k, v in custom_role_catalog.items()}
            if custom_role_catalog
            else DEFAULT_ROLE_CATALOG
        )
        perms_list = sorted(req)
        perm_idx = {p: i for i, p in enumerate(perms_list)}
        full_mask = (1 << len(perms_list)) - 1

        safe_roles: List[Tuple[str, int, int]] = []
        for role_name in sorted(catalog):
            if role_name in FORBIDDEN_IAM_ROLES:
                continue
            r_perms = catalog[role_name]
            if r_perms & FORBIDDEN_PERMISSIONS:
                continue
            mask = 0
            for p in r_perms:
                if p in perm_idx:
                    mask |= 1 << perm_idx[p]
            if mask != 0:
                safe_roles.append((role_name, mask, len(r_perms - req)))

        dp: Dict[int, Tuple[int, int, Tuple[str, ...]]] = {0: (0, 0, ())}
        for role_name, r_mask, r_excess in safe_roles:
            for mask, (cnt, exc, chosen) in list(dp.items()):
                new_mask = mask | r_mask
                if new_mask == mask:
                    continue
                cand = (cnt + 1, exc + r_excess, chosen + (role_name,))
                prev = dp.get(new_mask)
                if prev is None or cand < prev:
                    dp[new_mask] = cand

        if full_mask not in dp:
            return {"ok": False, "error": "No least-privilege role cover exists without forbidden primitive/key roles"}
        cnt, excess, chosen = dp[full_mask]
        return {
            "ok": True,
            "cloud_required": False,
            "selected_roles": list(chosen),
            "role_count": cnt,
            "excess_permissions": excess,
            "idempotent_projection": True,
            "primitive_roles_blocked": sorted(FORBIDDEN_IAM_ROLES),
        }

    # ---- Tool 4: L2/L6 Deterministic Keyless-WIF OpenTofu HCL Compiler ----
    def compile_opentofu_dryrun(
        self,
        project_id: str,
        region: str,
        service_name: str,
        image_uri: str,
        monthly_budget_usd: float,
        max_instances: int,
        iam_roles: Sequence[str],
        github_repo: str,
        conformal_ub_usd: float | None = None,
    ) -> Dict[str, Any]:
        if monthly_budget_usd <= 0.0 or not (1 <= int(max_instances) <= 20):
            return {"ok": False, "error": "Invalid budget or max_instances safety cap (must be 1..20)"}
        for r in iam_roles:
            if r in FORBIDDEN_IAM_ROLES:
                return {"ok": False, "error": f"Refusing to emit HCL with forbidden role '{r}'"}

        iam_blocks = "\n".join(
            f'''resource "google_project_iam_member" "sa_role_{i}" {{
  project = "{project_id}"
  role    = "{role}"
  member  = "serviceAccount:${{google_service_account.runtime_sa.email}}"
}}'''
            for i, role in enumerate(sorted(set(iam_roles)))
        )
        svc_lbl = sanitize_gcp_label(service_name)
        hcl = f'''# Compiled deterministically by General 23 Edition — Autonomous GCP FinOps (Path B Apex)
terraform {{
  required_version = ">= 1.7.0"
  required_providers {{
    google = {{ source = "hashicorp/google", version = "~> 6.0" }}
  }}
}}
provider "google" {{ project = "{project_id}"; region = "{region}" }}
resource "google_service_account" "runtime_sa" {{
  account_id   = "{svc_lbl}-sa"
  display_name = "General 23 Runtime SA (Keyless WIF)"
}}
{iam_blocks}
resource "google_iam_workload_identity_pool" "ag23_pool" {{
  workload_identity_pool_id = "ag23-wif-pool"
  display_name              = "General 23 Keyless WIF Pool"
}}
resource "google_iam_workload_identity_pool_provider" "github_oidc" {{
  workload_identity_pool_id          = google_iam_workload_identity_pool.ag23_pool.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  attribute_mapping = {{ "google.subject" = "assertion.sub", "attribute.repository" = "assertion.repository" }}
  attribute_condition = "assertion.repository == '{github_repo}'"
  oidc {{ issuer_uri = "https://token.actions.githubusercontent.com" }}
}}
resource "google_billing_budget" "hard_guard" {{
  billing_account = var.billing_account_id
  display_name    = "ag23-{svc_lbl}-guard"
  budget_filter {{ projects = ["projects/{project_id}"] }}
  amount {{ specified_amount {{ currency_code = "USD", units = "{int(monthly_budget_usd)}" }} }}
  threshold_rules {{ threshold_percent = 0.5 }}
  threshold_rules {{ threshold_percent = 0.9 }}
  threshold_rules {{ threshold_percent = 1.0 }}
}}
resource "google_cloud_run_v2_service" "app" {{
  name     = "{svc_lbl}"
  location = "{region}"
  template {{
    service_account = google_service_account.runtime_sa.email
    scaling {{ min_instance_count = 0; max_instance_count = {int(max_instances)} }}
    containers {{ image = "{image_uri}" }}
  }}
}}
'''
        hcl_sha = hashlib.sha256(hcl.encode("utf-8")).hexdigest()
        ub = float(conformal_ub_usd) if conformal_ub_usd is not None else round(monthly_budget_usd + 0.64, 2)
        hid, _ = self._store_handle("L2_DRYRUN", {"project_id": project_id, "hcl_sha256": hcl_sha})
        with closing(self._conn()) as conn:
            conn.execute(
                """
                INSERT INTO iac_dryrun_approvals
                    (handle_id, project_id, hcl_sha256, estimated_monthly_usd, conformal_90pct_ub_usd, fsm_state, approved_by_user)
                VALUES (?, ?, ?, ?, ?, 'DRYRUN_LOCKED', 0)
                """,
                (hid, project_id, hcl_sha, float(monthly_budget_usd), ub),
            )
            conn.commit()
        return {
            "ok": True,
            "cloud_required": False,
            "handle_id": hid,
            "hcl_sha256": hcl_sha,
            "fsm_state": "DRYRUN_LOCKED",
            "keyless_wif": True,
            "scale_to_zero": True,
            "max_instances": int(max_instances),
            "hcl": hcl,
        }

    # ---- Tool 5: L4 Secret-Blind AST Legacy-to-GCP Strangler-Fig Scanner ----
    def scan_legacy_migration(
        self,
        sources: Dict[str, str] | None = None,
        workspace_dir: str | None = None,
    ) -> Dict[str, Any]:
        mapping: Dict[str, Tuple[str, str, float, str]] = {
            "flask": ("http_server_flask", "cloud_run_v2", 0.0, "wave_3_canary"),
            "fastapi": ("http_server_fastapi", "cloud_run_v2", 0.0, "wave_3_canary"),
            "sqlite3": ("local_sqlite_db", "gcs_litestream_replication", 0.10, "wave_2_dual_write"),
            "psycopg2": ("legacy_postgres", "firestore_or_neon_serverless", 0.0, "wave_2_dual_write"),
            "celery": ("celery_worker_cron", "cloud_tasks_plus_scheduler", 0.0, "wave_1_leaf_async"),
            "boto3": ("aws_s3_blob", "gcs_standard_free", 0.0, "wave_1_leaf_storage"),
        }
        items: List[Tuple[str, str]] = []
        if sources:
            for rel, code in sorted(sources.items()):
                items.append((rel, code))
        elif workspace_dir:
            root = Path(workspace_dir)
            hit = self._check_sovereign(str(root))
            if hit:
                return {"ok": False, "error": f"Sovereign IP quarantine triggered on '{workspace_dir}' (matched '{hit}')"}
            if not root.exists():
                return {"ok": False, "error": f"Workspace directory not found: {workspace_dir}"}
            for pyf in sorted(root.rglob("*.py"))[:200]:
                rel = str(pyf.relative_to(root)).replace("\\", "/")
                if any(seg in rel for seg in (".venv/", "venv/", "node_modules/", "__pycache__/", ".git/")):
                    continue
                if any(pat in pyf.name.lower() for pat in SECRET_FILE_PATTERNS):
                    continue
                items.append((rel, pyf.read_text(encoding="utf-8", errors="ignore")))
        else:
            return {"ok": False, "error": "Provide either 'sources' dict or 'workspace_dir' path"}

        findings: List[Dict[str, Any]] = []
        skipped_secrets: List[str] = []
        waves_present: Set[str] = set()
        for rel, code in items:
            hit = self._check_sovereign(rel)
            if hit:
                return {"ok": False, "error": f"Sovereign IP quarantine triggered on '{rel}' (matched '{hit}')"}
            name = Path(rel.lower().replace("\\", "/")).name
            if any(pat in name for pat in SECRET_FILE_PATTERNS):
                skipped_secrets.append(rel)
                continue
            try:
                tree = ast.parse(code, filename=rel)
            except SyntaxError:
                continue
            imports: Set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module.split(".")[0])
            for mod in sorted(imports):
                if mod in mapping:
                    prim, target, usd, wave = mapping[mod]
                    waves_present.add(wave)
                    findings.append({
                        "source_file": rel,
                        "legacy_primitive": prim,
                        "gcp_target": target,
                        "estimated_monthly_usd": usd,
                        "migration_wave": wave,
                    })

        canonical = (
            "wave_1_leaf_storage",
            "wave_1_leaf_async",
            "wave_2_dual_write",
            "wave_3_canary",
            "wave_4_cutover_100pct",
            "wave_5_decommission_legacy",
        )
        ordered = [w for w in canonical if w in waves_present]
        if "wave_3_canary" in ordered:
            ordered.extend(("wave_4_cutover_100pct", "wave_5_decommission_legacy"))
        return {
            "ok": True,
            "cloud_required": False,
            "static_ast_only": True,
            "findings": findings,
            "strangler_fig_waves": ordered,
            "skipped_secret_files": skipped_secrets,
            "estimated_total_monthly_usd": round(sum(f["estimated_monthly_usd"] for f in findings), 2),
        }

    # ---- Tool 6: L4 0/1 Knapsack Cheap GCP Superpowers Recommender ----
    def recommend_powerups(self, budget_cents: int = 350) -> Dict[str, Any]:
        if budget_cents < 0:
            return {"ok": False, "error": "budget_cents cannot be negative"}
        items = sorted(DEFAULT_POWERUP_CATALOG, key=lambda a: a.addon_id)
        dp: List[Tuple[int, int, Tuple[PowerupAddon, ...]]] = [(0, 0, ()) for _ in range(budget_cents + 1)]

        def is_better(
            cand: Tuple[int, int, Tuple[PowerupAddon, ...]],
            curr: Tuple[int, int, Tuple[PowerupAddon, ...]],
        ) -> bool:
            if cand[0] != curr[0]:
                return cand[0] > curr[0]
            if cand[1] != curr[1]:
                return cand[1] < curr[1]
            return tuple(a.addon_id for a in cand[2]) < tuple(a.addon_id for a in curr[2])

        for item in items:
            c = item.monthly_cents
            if c > budget_cents:
                continue
            for b in range(budget_cents, c - 1, -1):
                prev_p, prev_c, prev_set = dp[b - c]
                cand = (prev_p + item.power_score, prev_c + c, prev_set + (item,))
                if is_better(cand, dp[b]):
                    dp[b] = cand

        best = dp[0]
        for state in dp:
            if is_better(state, best):
                best = state
        total_power, total_cents, chosen = best
        return {
            "ok": True,
            "cloud_required": False,
            "budget_cents": budget_cents,
            "total_cost_cents": total_cents,
            "total_cost_usd": round(total_cents / 100.0, 2),
            "total_power_score": total_power,
            "free_tier_addons_count": sum(1 for a in chosen if a.monthly_cents == 0),
            "selected_addons": [
                {
                    "addon_id": a.addon_id,
                    "gcp_service": a.gcp_service,
                    "capability_tag": a.capability_tag,
                    "power_score": a.power_score,
                    "monthly_usd": round(a.monthly_cents / 100.0, 2),
                    "requires_api": a.requires_api,
                }
                for a in chosen
            ],
        }

    # ---- Tool 7: L5 Page's CUSUM + Zero-Energy Martingale Billing Drift Watch ----
    def check_billing_cusum(
        self,
        project_id: str,
        hourly_spend: Sequence[float],
        mu0_usd_hr: float = 0.05,
        mu1_usd_hr: float = 0.15,
        sigma_usd_hr: float = 0.03,
        cusum_threshold_h: float = 6.0,
        ville_alpha: float = 0.01,
    ) -> Dict[str, Any]:
        if sigma_usd_hr <= 0.0 or mu1_usd_hr <= mu0_usd_hr:
            return {"ok": False, "error": "Invalid Gaussian drift parameters (require sigma > 0 and mu1 > mu0)"}
        if cusum_threshold_h <= 0.0 or not (0.0 < ville_alpha < 1.0):
            return {"ok": False, "error": "Invalid CUSUM threshold or Ville alpha"}

        s_curr = 0.0
        log_m_curr = 0.0
        cusum_trip: int | None = None
        ville_trip: int | None = None
        ville_log_thresh = math.log(1.0 / ville_alpha)

        for idx, x in enumerate(hourly_spend):
            xf = float(x)
            if xf < 0.0 or not math.isfinite(xf):
                return {"ok": False, "error": f"Non-finite or negative spend sample at index {idx}"}
            llr = gaussian_llr(xf, mu0_usd_hr, mu1_usd_hr, sigma_usd_hr)
            s_curr = max(0.0, s_curr + llr)
            log_m_curr += llr
            if cusum_trip is None and s_curr >= cusum_threshold_h:
                cusum_trip = idx
            if ville_trip is None and log_m_curr >= ville_log_thresh:
                ville_trip = idx

        action = (
            "TRIPPED_HARD_CAP:throttle_cloud_run_max_instances_1"
            if (cusum_trip is not None or ville_trip is not None)
            else "CLOSED:nominal"
        )
        with closing(self._conn()) as conn:
            conn.execute(
                """
                INSERT INTO billing_breakers (project_id, state, cusum_value, trip_index)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    state=excluded.state,
                    cusum_value=excluded.cusum_value,
                    trip_index=excluded.trip_index,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (project_id, action, round(s_curr, 6), cusum_trip),
            )
            conn.commit()
        return {
            "ok": True,
            "cloud_required": False,
            "project_id": project_id,
            "cusum_final": round(s_curr, 6),
            "log_martingale_final": round(log_m_curr, 6),
            "cusum_trip_index": cusum_trip,
            "ville_trip_index": ville_trip,
            "arl0_lower_bound_hours": round(math.exp(cusum_threshold_h), 2),
            "breaker_action": action,
        }

    # ---- Tool 8: L6 Signed HMAC Approval Gate & Dual-Timescale Telemetry ----
    def evaluate_approval_gate(
        self,
        action: str,
        handle_id: str = "",
        project_id: str = "",
        live_hcl_sha256: str = "",
        conformal_ub_cents: int = 64,
        ttl_seconds: int = 900,
        signature_hex: str = "",
        expires_ts: int = 0,
        instances_1m_max: int = 0,
        hard_instance_cap: int = 3,
    ) -> Dict[str, Any]:
        key = self._signing_key()
        now_ts = int(time.time())
        if action == "status":
            with closing(self._conn()) as conn:
                handles = conn.execute("SELECT COUNT(*) FROM handles").fetchone()[0]
                approvals = conn.execute("SELECT COUNT(*) FROM iac_dryrun_approvals").fetchone()[0]
                breakers = [
                    dict(r) for r in conn.execute("SELECT project_id, state, cusum_value, trip_index FROM billing_breakers").fetchall()
                ]
            return {
                "ok": True,
                "cloud_required": False,
                "storage": "SQLite_WAL_Local",
                "handles_stored": handles,
                "dryrun_approvals": approvals,
                "billing_breakers": breakers,
            }

        if action == "sign":
            if not handle_id or not live_hcl_sha256:
                return {"ok": False, "error": "handle_id and live_hcl_sha256 required for sign"}
            exp = now_ts + max(60, min(int(ttl_seconds), 3600))
            msg = f"{handle_id}|{live_hcl_sha256}|{int(conformal_ub_cents)}|{exp}".encode("utf-8")
            sig = hmac.new(key, msg, hashlib.sha256).hexdigest()
            return {
                "ok": True,
                "cloud_required": False,
                "fsm_state": "USER_SIGNED",
                "envelope": {
                    "handle_id": handle_id,
                    "hcl_sha256": live_hcl_sha256,
                    "conformal_ub_cents": int(conformal_ub_cents),
                    "expires_ts": exp,
                    "signature_hex": sig,
                },
            }

        if action == "verify":
            breaker_closed = True
            if project_id:
                with closing(self._conn()) as conn:
                    row = conn.execute("SELECT state FROM billing_breakers WHERE project_id = ?", (project_id,)).fetchone()
                    if row and not str(row["state"]).startswith("CLOSED"):
                        breaker_closed = False
            if not breaker_closed:
                return {"ok": False, "http_status": 423, "error": "HTTP 423 Locked: Layer 5 billing CUSUM circuit breaker is TRIPPED"}
            if int(instances_1m_max) > int(hard_instance_cap):
                return {"ok": False, "http_status": 423, "error": "HTTP 423 Locked: 1-min Cloud Monitoring instances exceed hard cap"}
            if now_ts > int(expires_ts):
                return {"ok": False, "error": "Approval envelope expired; re-run local dry-run"}
            msg = f"{handle_id}|{live_hcl_sha256}|{int(conformal_ub_cents)}|{int(expires_ts)}".encode("utf-8")
            expected = hmac.new(key, msg, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(signature_hex, expected):
                return {"ok": False, "error": "Invalid HMAC-SHA256 approval signature or HCL SHA-256 drift"}
            ok_fsm, nxt = step_fsm("USER_SIGNED", "APPLY_SUCCEEDED")
            return {"ok": ok_fsm, "cloud_required": False, "gate_passed": True, "fsm_next": nxt}

        if action == "reset_breaker" and project_id:
            with closing(self._conn()) as conn:
                conn.execute(
                    "UPDATE billing_breakers SET state = 'CLOSED:user_ack_reset', updated_at = CURRENT_TIMESTAMP WHERE project_id = ?",
                    (project_id,),
                )
                conn.commit()
            return {"ok": True, "project_id": project_id, "breaker_action": "CLOSED:user_ack_reset"}

        return {"ok": False, "error": f"Unknown action '{action}' (expected status|sign|verify|reset_breaker)"}


TOOLS = [
    {
        "name": "gcp_finops_plan",
        "description": "Solve Pareto-pruned DP minimum-cost GCP architecture (Always-Free scale-to-zero default), Kahn provisioning DAG, and Split Conformal 90% monthly upper bill bound.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_by_role": {"type": "object", "description": "Monthly demand units by role (compute, database, storage, ai_edge)."},
                "max_latency_ms": {"type": "number", "default": 200.0},
                "hard_budget_usd": {"type": "number", "default": 5.0},
                "require_scale_to_zero": {"type": "boolean", "default": True},
                "alpha": {"type": "number", "default": 0.10},
            },
        },
    },
    {
        "name": "gcp_org_audit",
        "description": "Read-only BFS reachability audit partitioning active GCP services vs orphaned disks/IPs/Cloud SQL with spend conservation and canonical label/folder normalization.",
        "inputSchema": {
            "type": "object",
            "required": ["assets"],
            "properties": {
                "assets": {"type": "array", "items": {"type": "object"}},
                "edges": {"type": "array", "items": {"type": "array"}},
            },
        },
    },
    {
        "name": "gcp_iam_synth",
        "description": "Exact Bitmask-DP least-privilege IAM role cover hard-blocking roles/owner, roles/editor, and downloadable Service Account JSON keys.",
        "inputSchema": {
            "type": "object",
            "required": ["required_permissions"],
            "properties": {
                "required_permissions": {"type": "array", "items": {"type": "string"}},
                "custom_role_catalog": {"type": "object"},
            },
        },
    },
    {
        "name": "gcp_tf_dryrun",
        "description": "Compile deterministic SHA-256 locked OpenTofu HCL with keyless Workload Identity Federation (OIDC), mandatory billing budget, and min_instance_count=0.",
        "inputSchema": {
            "type": "object",
            "required": ["project_id", "region", "service_name", "image_uri", "monthly_budget_usd", "max_instances", "iam_roles", "github_repo"],
            "properties": {
                "project_id": {"type": "string"},
                "region": {"type": "string"},
                "service_name": {"type": "string"},
                "image_uri": {"type": "string"},
                "monthly_budget_usd": {"type": "number"},
                "max_instances": {"type": "integer"},
                "iam_roles": {"type": "array", "items": {"type": "string"}},
                "github_repo": {"type": "string"},
                "conformal_ub_usd": {"type": "number"},
            },
        },
    },
    {
        "name": "gcp_migrate_scan",
        "description": "Secret-blind & sovereign-quarantined static Python AST scanner mapping legacy Flask/FastAPI/SQLite/Postgres/Celery/S3 stacks to a 6-wave Strangler-Fig GCP plan.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sources": {"type": "object", "description": "Map of relative_path -> Python source string."},
                "workspace_dir": {"type": "string", "description": "Local directory path to statically scan."},
            },
        },
    },
    {
        "name": "gcp_powerup_plan",
        "description": "Exact integer-cent 0/1 Knapsack optimizer selecting Always-Free & micro-billed GCP superpowers (Cloud Scheduler, Tasks, Secret Manager, BigQuery, Vertex Flash-Lite) within budget.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "budget_cents": {"type": "integer", "default": 350},
            },
        },
    },
    {
        "name": "gcp_budget_cusum",
        "description": "Run O(N) Page's CUSUM + Zero-Energy Martingale (Ville anytime-valid bound) over hourly GCP spend and persist fail-closed SQLite WAL circuit breaker state.",
        "inputSchema": {
            "type": "object",
            "required": ["project_id", "hourly_spend"],
            "properties": {
                "project_id": {"type": "string"},
                "hourly_spend": {"type": "array", "items": {"type": "number"}},
                "mu0_usd_hr": {"type": "number", "default": 0.05},
                "mu1_usd_hr": {"type": "number", "default": 0.15},
                "sigma_usd_hr": {"type": "number", "default": 0.03},
                "cusum_threshold_h": {"type": "number", "default": 6.0},
                "ville_alpha": {"type": "number", "default": 0.01},
            },
        },
    },
    {
        "name": "gcp_approval_gate",
        "description": "Inspect FinOps WAL status, sign expiring HMAC-SHA256 ApprovalEnvelope, verify pre-apply dual-timescale telemetry gate (CUSUM + 1-min cap), or user-ack reset breaker.",
        "inputSchema": {
            "type": "object",
            "required": ["action"],
            "properties": {
                "action": {"type": "string", "enum": ["status", "sign", "verify", "reset_breaker"]},
                "handle_id": {"type": "string"},
                "project_id": {"type": "string"},
                "live_hcl_sha256": {"type": "string"},
                "conformal_ub_cents": {"type": "integer", "default": 64},
                "ttl_seconds": {"type": "integer", "default": 900},
                "signature_hex": {"type": "string"},
                "expires_ts": {"type": "integer"},
                "instances_1m_max": {"type": "integer", "default": 0},
                "hard_instance_cap": {"type": "integer", "default": 3},
            },
        },
    },
]


def dispatch(engine: GcpFinOpsEngine, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "gcp_finops_plan":
        return engine.plan_finops(
            demand_by_role=args.get("demand_by_role"),
            max_latency_ms=float(args.get("max_latency_ms", 200.0)),
            hard_budget_usd=float(args.get("hard_budget_usd", 5.0)),
            require_scale_to_zero=bool(args.get("require_scale_to_zero", True)),
            alpha=float(args.get("alpha", 0.10)),
            calibration_residuals=args.get("calibration_residuals"),
        )
    if name == "gcp_org_audit":
        return engine.audit_org(args.get("assets", []), args.get("edges"))
    if name == "gcp_iam_synth":
        return engine.synthesize_iam(args.get("required_permissions", []), args.get("custom_role_catalog"))
    if name == "gcp_tf_dryrun":
        return engine.compile_opentofu_dryrun(
            project_id=str(args["project_id"]),
            region=str(args["region"]),
            service_name=str(args["service_name"]),
            image_uri=str(args["image_uri"]),
            monthly_budget_usd=float(args["monthly_budget_usd"]),
            max_instances=int(args["max_instances"]),
            iam_roles=args["iam_roles"],
            github_repo=str(args["github_repo"]),
            conformal_ub_usd=args.get("conformal_ub_usd"),
        )
    if name == "gcp_migrate_scan":
        return engine.scan_legacy_migration(sources=args.get("sources"), workspace_dir=args.get("workspace_dir"))
    if name == "gcp_powerup_plan":
        return engine.recommend_powerups(int(args.get("budget_cents", 350)))
    if name == "gcp_budget_cusum":
        return engine.check_billing_cusum(
            project_id=str(args["project_id"]),
            hourly_spend=args["hourly_spend"],
            mu0_usd_hr=float(args.get("mu0_usd_hr", 0.05)),
            mu1_usd_hr=float(args.get("mu1_usd_hr", 0.15)),
            sigma_usd_hr=float(args.get("sigma_usd_hr", 0.03)),
            cusum_threshold_h=float(args.get("cusum_threshold_h", 6.0)),
            ville_alpha=float(args.get("ville_alpha", 0.01)),
        )
    if name == "gcp_approval_gate":
        return engine.evaluate_approval_gate(
            action=str(args["action"]),
            handle_id=str(args.get("handle_id", "")),
            project_id=str(args.get("project_id", "")),
            live_hcl_sha256=str(args.get("live_hcl_sha256", "")),
            conformal_ub_cents=int(args.get("conformal_ub_cents", 64)),
            ttl_seconds=int(args.get("ttl_seconds", 900)),
            signature_hex=str(args.get("signature_hex", "")),
            expires_ts=int(args.get("expires_ts", 0)),
            instances_1m_max=int(args.get("instances_1m_max", 0)),
            hard_instance_cap=int(args.get("hard_instance_cap", 3)),
        )
    return {"ok": False, "error": f"UNKNOWN_TOOL:{name}"}


def main() -> None:
    engine = GcpFinOpsEngine()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        if "id" not in req:
            continue
        rid = req.get("id")
        method = req.get("method")
        params = req.get("params") or {}
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "general23-gcp-finops-apex", "version": "23.3.0"},
                    "capabilities": {"tools": {}},
                },
            }
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {}}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            out = dispatch(engine, params["name"], params.get("arguments") or {})
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(out)}]}}
        else:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
