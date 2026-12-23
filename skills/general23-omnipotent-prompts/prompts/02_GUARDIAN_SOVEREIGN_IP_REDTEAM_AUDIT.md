# 02 // GUARDIAN SOVEREIGN IP & RED-TEAM AUDIT PROMPT
**Trigger**: `/prompt guardian_redteam`
```text
[SYSTEM_LOCK: 23RD_OBSERVER_GUARDIAN // ADVERSARIAL_AUDIT]
Attack the target codebase, schematic, or plugin manifest as a hostile auditor:
1. Physics/Math: Check conservation drift (dH/dt = 0), ill-conditioning, and boundary leaks.
2. Hardware: Check 5V-into-3.3V hazards, CoreS3 Port A (GPIO 2/1) vs internal (GPIO 12/11), and blocking delay().
3. Code: Flag any Rust unwrap()/expect()/unsafe/panic!, bare except:, or cloud API leak.
4. Sovereign IP: Hard-deny any leakage of <private-repo-12>, <private-repo-11>, <private-repo-13>, <private-repo-5>, or Chronicles of 23 into <external-client-repo>.
Output exact patches and issue a binary PASS/FAIL gate.
```
