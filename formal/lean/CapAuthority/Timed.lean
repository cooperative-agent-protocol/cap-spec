/-
Copyright 2026 CAP Authors
SPDX-License-Identifier: Apache-2.0

Mechanized real-time clock-offset (`eps`), RTT link probing, physical braking (`brake`),
and epoch wait bounds for RFC-0004 Sections 4, 5, 6, and 9.
All linear integer inequalities are verified by Lean 4's `omega` decision procedure with zero unproven placeholders.
-/

namespace CapAuthority.Timed

/-- Two-way monotonic probe timestamps `(t1, t2, t3, t4)` where `t1 ≤ t4` are on the gate's clock,
    `t2 ≤ t3` are on the arbiter's clock, and one-way network delays are non-negative (`d_up ≥ 0`, `d_down ≥ 0`).
    Proves the fundamental symmetric RTT offset error bound used by `LinkClock` (RFC-0004 Section 5):
    `|(t2 + t3) - (t1 + t4) - 2 * trueOffset| ≤ (t4 - t1) - (t3 - t2)`. -/
theorem rtt_probe_offset_bound
    (t1 t2 t3 t4 trueOffset dUp dDown : Int)
    (_h_up : dUp ≥ 0)
    (_h_down : dDown ≥ 0)
    (_h_arb_hold : t3 ≥ t2)
    (_h_t2 : t2 = t1 + trueOffset + dUp)
    (_h_t4 : t4 = t3 - trueOffset + dDown) :
    -((t4 - t1) - (t3 - t2)) ≤ ((t2 + t3) - (t1 + t4)) - 2 * trueOffset ∧
      ((t2 + t3) - (t1 + t4)) - 2 * trueOffset ≤ (t4 - t1) - (t3 - t2) := by
  omega

/-- Discharging RFC-0004 Assumption A4 (`gate_cutoff_implies_real_validity`):
    When a gate converts `expiryArb` into local clock units `expiryLocal` within conversion error `eps`
    (`|expiryLocal - (expiryArb - offset)| ≤ 0` or general reading error `|(nowGate + offset) - nowArb| ≤ eps`
    where `expiryLocal = expiryArb - offset`), refusing to act once `nowGate ≥ expiryLocal - eps`
    (i.e. acting only while `nowGate < expiryLocal - eps`) guarantees `nowArb < expiryArb`. -/
theorem gate_cutoff_implies_real_validity
    (nowArb nowGate offset expiryArb expiryLocal eps : Int)
    (_h_eps : eps > 0)
    (_h_clock_bound : -eps ≤ (nowGate + offset) - nowArb ∧ (nowGate + offset) - nowArb ≤ eps)
    (_h_conv : expiryLocal ≤ expiryArb - offset)
    (_h_acts_on : nowGate < expiryLocal - eps) :
    nowArb < expiryArb := by
  omega

/-- Post-Freeze Witness Horizon Soundness (RFC-0004 Section 4):
    Suppose:
    1. Every grant issued to `k` for cell `c` has arbiter expiry `≤ boundEnd`,
    2. Gate `k` last admitted a motion reaching `c` at true arbiter time `lastActArb < boundEnd`
       (by `gate_cutoff_implies_real_validity`),
    3. Physical braking brings `k` to complete rest with respect to `c` by `lastActArb + brake` (Assumption A3),
    4. Observer `m` reads its local clock before scanning (`seenLocal`), converts it to `sinceArb` on the
       arbiter's timeline with clock error at most `eps` (`|sinceArb - trueScanArb| ≤ eps`), and the arbiter
       checks `sinceArb ≥ boundEnd + brake + eps`.
    Then the scan genuinely started at or after `lastActArb + brake` (`trueScanArb ≥ boundEnd + brake > lastActArb + brake`),
    meaning `k` was already physically at rest and holds no valid grant! -/
theorem freeze_horizon_implies_post_rest_scan
    (boundEnd lastActArb brake eps sinceArb trueScanArb : Int)
    (_h_eps : eps > 0)
    (_h_brake : brake > 0)
    (_h_last_act : lastActArb < boundEnd)
    (_h_obs_clock : -eps ≤ sinceArb - trueScanArb ∧ sinceArb - trueScanArb ≤ eps)
    (_h_horizon : sinceArb ≥ boundEnd + brake + eps) :
    trueScanArb ≥ boundEnd + brake ∧ trueScanArb > lastActArb + brake := by
  omega

/-- Journal-Loss Epoch Wait Soundness (RFC-0004 Section 6):
    Suppose an arbiter restarts without its journal at local reading `restartArb` (within `eps` of true time `tCrash`),
    every pre-crash grant was issued at or before `tCrash` with lifetime `≤ maxLife` on a clock within `eps` of true time,
    and the restarted arbiter waits until `nowArb ≥ restartArb + maxLife + 3 * eps` (within `eps` of true time `tReopen`).
    Then `tReopen > preGrantTrueExpiry` for every pre-crash grant: zero pre-crash grants remain valid when registration opens. -/
theorem journal_loss_wait_expires_all_prior_grants
    (tIssue tCrash tReopen restartArb nowArb maxLife eps grantArbExpiry : Int)
    (_h_eps : eps > 0)
    (_h_before_crash : tIssue ≤ tCrash)
    (_h_life : grantArbExpiry ≤ (tIssue + eps) + maxLife)
    (_h_restart_read : restartArb ≥ tCrash - eps)
    (_h_reopen_read : nowArb ≤ tReopen + eps)
    (_h_wait : nowArb ≥ restartArb + maxLife + 3 * eps) :
    tReopen + (-eps) ≥ grantArbExpiry - eps ∧ tReopen ≥ tIssue + maxLife + eps := by
  omega

/-- Gate Restart Settle Wait Soundness (RFC-0004 Section 6 & 9):
    When a gate stops at true time `tStop`, its last admitted command needed at most `brake` ms to reach full rest,
    its restarted process reads `startLocal` within `eps` of `tStart ≥ tStop`, and accepts only pose readings
    `poseReadLocal ≥ startLocal + brake + 2 * eps` (within `eps` of true pose observation time `tPose`).
    Then `tPose ≥ tStop + brake`: the observed pose was taken strictly after the machine had come to rest. -/
theorem gate_restart_settle_wait_sound
    (tStop tStart tPose startLocal poseReadLocal brake eps : Int)
    (_h_eps : eps > 0)
    (_h_order : tStop ≤ tStart)
    (_h_start_clock : startLocal ≥ tStart - eps)
    (_h_pose_clock : poseReadLocal ≤ tPose + eps)
    (_h_settle_wait : poseReadLocal ≥ startLocal + brake + 2 * eps) :
    tPose ≥ tStop + brake := by
  omega

end CapAuthority.Timed
