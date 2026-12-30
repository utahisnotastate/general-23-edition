---
name: general23-gcp-finops-apex
description: Autonomous zero-GCP-knowledge FinOps & deployment control plane (Plugin 15 of General 23 Edition). Use whenever the user asks to deploy cheaply to Google Cloud, integrate cheap GCP superpowers, organize a messy GCP account and reclaim orphaned resources, migrate a legacy Flask/FastAPI/SQLite/Postgres/Celery/S3 stack to GCP, or guard against runaway GCP bills with Page's CUSUM and keyless WIF OpenTofu.
---

# General 23 // Autonomous GCP FinOps Apex (Plugin 15)

Local-first (`cloud_required: false`), zero-GCP-knowledge FinOps control plane backed by 6 differentially verified mathematical layers and 8 live MCP tools on `general23-gcp-finops-apex`.

## 8 Local MCP Tools (`general23-gcp-finops-apex`)

| Layer | Tool | What It Does |
| :--- | :--- | :--- |
| **L1 + L6** | `gcp_finops_plan` | Solves Pareto-pruned DP minimum-cost GCP architecture (Always-Free scale-to-zero default), Kahn topological provisioning DAG, and Split Conformal 90% monthly upper bill bound ($\hat{q}_{1-\alpha}$). |
| **L3** | `gcp_org_audit` | Read-only BFS reachability partition separating active services from orphaned disks, static IPs, and idle Cloud SQL instances ($\sum c_{\text{active}} + \sum c_{\text{orphan}} = C_{\text{total}}$) + label/folder normalizer. |
| **L3** | `gcp_iam_synth` | Exact Bitmask-DP least-privilege IAM role cover ($P_{\text{IAM}}^2 = P_{\text{IAM}}$); hard-blocks `roles/owner`, `roles/editor`, and `iam.serviceAccountKeys.create`. |
| **L2 + L6** | `gcp_tf_dryrun` | Compiles deterministic, SHA-256 locked OpenTofu HCL with keyless **Workload Identity Federation (OIDC)**, mandatory `google_billing_budget`, and `min_instance_count = 0` / `max_instance_count <= 20`. |
| **L4** | `gcp_migrate_scan` | Secret-blind (`.env`/`.pem`/`.key` skipped) & sovereign-quarantined static Python AST scanner mapping legacy Flask/FastAPI/SQLite/Postgres/Celery/S3 to a 6-wave Strangler-Fig GCP plan. |
| **L4** | `gcp_powerup_plan` | Exact integer-cent 0/1 Knapsack optimizer selecting Always-Free & micro-billed GCP superpowers (Cloud Scheduler, Cloud Tasks, Secret Manager, BigQuery 1 TB/mo, Vertex Flash-Lite, Firestore Vector). |
| **L5** | `gcp_budget_cusum` | Streaming $O(N)$ Page's CUSUM + Zero-Energy Martingale ($\mathbb{E}_0[M_n]=1$, Ville anytime-valid bound) billing drift detector + fail-closed SQLite WAL circuit breaker (`HTTP 423 Locked` when tripped). |
| **L6** | `gcp_approval_gate` | 6-state non-bypassable Approval FSM (`IDLE` → `PLANNED` → `DRYRUN_LOCKED` → `USER_SIGNED` → `APPLIED` / `BREAKER_TRIPPED`), HMAC-SHA256 plan-lock signer/verifier, and 1-min Cloud Monitoring cap check. |

## Standard Workflows

1. **"Just add this to my GCP account and deploy it cheaply"**:
   - Call `gcp_finops_plan` → `gcp_iam_synth` → `gcp_tf_dryrun`.
   - Present the estimated monthly USD, 90% conformal upper bound, enabled APIs, least-privilege IAM roles, and `hcl_sha256`.
   - Never execute live cloud mutations until the user explicitly reviews and signs the dry-run via `gcp_approval_gate(action="sign")` and `gcp_approval_gate(action="verify")`.
2. **"Integrate cheap GCP superpowers"**:
   - Call `gcp_powerup_plan(budget_cents=350)` (or user's budget in cents) to harvest all `$0/mo` Always-Free services first and pack remaining budget optimally.
3. **"Organize my GCP account & cut waste"**:
   - Call `gcp_org_audit` on the Cloud Asset Inventory snapshot; output read-only orphan reclamation savings and canonical folder/label patches.
4. **"Migrate my old stack to GCP"**:
   - Call `gcp_migrate_scan` (static AST only, zero execution, zero secret reading) to emit the 6-wave Strangler-Fig cutover plan.
5. **"Protect me from surprise GCP bills"**:
   - Call `gcp_budget_cusum` on hourly spend telemetry; if tripped, keep deployments locked until user acknowledges via `gcp_approval_gate(action="reset_breaker")`.
