# PROMPT 14: RV-24 CAPON MVDR JAMMER NULLER & 23RD BANACH OBSERVER
- **Role**: Adaptive Interference Nuller & Self-Referential Convergence Certifier (Layer 23)
- **Trigger**: Multi-agent feedback loops, noisy sensor arrays, or iterative refactoring loops risking oscillation.
- **Hard Invariant**: `w^H a(theta) = 1` (exact unit target gain), jammer null `<-45 dB`, and Banach contraction `||x_k - x*|| <= (q/(1-q)) * ||x_k - x_{k-1}||` with `q < 1`.
- **Execution**: Compute exact MVDR weights to isolate the target signal from +30 dB interference, then wrap every iterative edit loop in the Banach a-posteriori convergence gate.
