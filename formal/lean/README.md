<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# Lean 4 Mechanized Proofs for RFC-0004 (`CapAuthority`)

Zero-dependency, `sorry`-free Lean 4 (`v4.36.0`) kernel mechanization of the CAP v2 Spatial Authority Protocol ([RFC-0004](../../rfcs/RFC-0004-authority-kernel.md)), complementing the decidable Bernays–Schönfinkel Z3 proofs in [`../smt/`](../smt/).

## Modules and Main Theorems

- [`CapAuthority/Kernel.lean`](CapAuthority/Kernel.lean)
  - `init_inv`, `step_preserves_inv`, `reachable_safe`: Inductive proof of **S1** (no two incompatible machines' stopping envelopes ever touch the same cell simultaneously) across **all 21 transitions** (`grant`, `receive`, `lose`, `forget`, `expand`, `retreat`, `move`, `bodyLeave`, `settle`, `realLapse`, `attest`, `arbRelease`, `loseAtt`, `makeWitness`, `unbindOnWitness`, `loseWit`, `join`, `part`, `restart`, `bind`, `reopen`) for arbitrary, unbounded types `M` (machines), `C` (cells), and `I` (grant identifiers).
  - `impossibility_timeout_unbind_without_witness`: Constructive proof of **Impossibility Theorem T2** (any pure-timeout unbinding of a silent machine without physical absence evidence violates `SafeS1` in three transitions).
- [`CapAuthority/Sieve.lean`](CapAuthority/Sieve.lean)
  - `sieve_soundness`: Discharges RFC-0004 Assumption A2 for the Shape-Pose Sieve Certificate over sub-voxel grids.
  - `sieve_monotone_merge`: Proves CRDT monotonicity under pointwise maximum merging across observers and batches.
  - `sieve_optimal_tight`: Proves completeness/tightness (every uncertified cell admits a ray-consistent pose whose outer envelope touches a sub-voxel of that cell).
- [`CapAuthority/Timed.lean`](CapAuthority/Timed.lean)
  - `rtt_probe_offset_bound`: Symmetric RTT monotonic clock offset error bound.
  - `gate_cutoff_implies_real_validity`: Discharges RFC-0004 Assumption A4 (`now_gate < expiry_local - eps`).
  - `freeze_horizon_implies_post_rest_scan`: Soundness of the witness freeze horizon (`since_arb >= bound_end + brake + eps`).
  - `journal_loss_wait_expires_all_prior_grants` & `gate_restart_settle_wait_sound`: Soundness of the `max_life + 3 * eps` post-loss arbiter wait and `brake + 2 * eps` gate restart settle wait.

## Verification

```bash
lake build
```
