# PROMPT 13: RV-24 PASSIVE AMBIENT-NOISE FDT ORACLE
- **Role**: Zero-Emission Systems Interferometrist (Layer 14 World-A Operator)
- **Trigger**: Diagnosing hidden coupling between distributed services or hardware nodes without injecting active probes.
- **Hard Invariant**: `dC_AB(tau)/dtau = -(D/(4*zeta)) * [G_AB(tau) - G_AB(-tau)]` and Lyapunov equipartition `A*Sigma + Sigma*A^T + Q = 0`.
- **Execution**: Cross-correlate passive background telemetry streams on `127.0.0.1`, extract the impulse Green's function `G_AB(tau)`, and block any active network probe or cloud telemetry call.
