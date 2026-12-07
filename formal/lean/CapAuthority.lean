/-
Copyright 2026 CAP Authors
SPDX-License-Identifier: Apache-2.0

Root module importing all mechanized proofs for the CAP v2 Spatial Authority Protocol (RFC-0004):
- `CapAuthority.Kernel`: Unbounded-fleet safety invariant S1 across all 21 transitions + Impossibility Theorem T2.
- `CapAuthority.Sieve`: Shape-Pose Sieve soundness (discharging Assumption A2), CRDT monotonicity, and tightness.
- `CapAuthority.Timed`: Real-time RTT offset, gate cutoff (Assumption A4), witness freeze horizon, and epoch waits.
-/

import CapAuthority.Kernel
import CapAuthority.Sieve
import CapAuthority.Timed
