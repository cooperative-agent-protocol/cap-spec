/-
Copyright 2026 CAP Authors
SPDX-License-Identifier: Apache-2.0

Mechanized geometric soundness, CRDT monotonicity, sub-voxel conjunctive aggregation,
and completeness/tightness of the Shape-Pose Sieve Certificate (RFC-0004 Section 4.1).
Discharges Assumption A2 of `CapAuthority/Kernel.lean` from post-freeze free-ray counts.
-/

namespace CapAuthority.Sieve

/-- Conservative inner/outer discretized shape specification over pose bins `Pose` and sub-voxels `Voxel`. -/
structure ShapeSpec (Pose Voxel : Type) where
  inner : Pose → Voxel → Prop
  outer : Pose → Voxel → Prop

/-- State-based grow-only CRDT free-ray counter per voxel. -/
def RayEvidence (Voxel : Type) : Type := Voxel → Nat

/-- Pointwise CRDT join across observers or batches. -/
def merge {Voxel : Type} (e1 e2 : RayEvidence Voxel) : RayEvidence Voxel :=
  fun v => Nat.max (e1 v) (e2 v)

/-- Pose `q` is ruled out when at least one voxel inside its guaranteed inner solid has `≥ thr` free-ray traversals. -/
def poseEliminated {Pose Voxel : Type} (spec : ShapeSpec Pose Voxel)
    (thr : Nat) (ev : RayEvidence Voxel) (q : Pose) : Prop :=
  ∃ v, spec.inner q v ∧ thr ≤ ev v

/-- Sub-voxel `v` is certified free of the machine's physical envelope when every surviving feasible pose's
    outer envelope avoids `v`. -/
def voxelCertified {Pose Voxel : Type} (spec : ShapeSpec Pose Voxel)
    (feasible : Pose → Prop) (thr : Nat) (ev : RayEvidence Voxel) (v : Voxel) : Prop :=
  ∀ q, feasible q → ¬ poseEliminated spec thr ev q → ¬ spec.outer q v

/-- Authority cell `c` (covering one or more finer sieve sub-voxels via `subVoxel c v`) is certified released
    iff all of its constituent sub-voxels are certified. -/
def cellCertified {Pose Voxel Cell : Type} (spec : ShapeSpec Pose Voxel)
    (subVoxel : Cell → Voxel → Prop) (feasible : Pose → Prop)
    (thr : Nat) (ev : RayEvidence Voxel) (c : Cell) : Prop :=
  ∀ v, subVoxel c v → voxelCertified spec feasible thr ev v

/-- Discharging RFC-0004 Assumption A2 (Sieve Soundness Theorem):
    Suppose the silent machine rests in some true pose reflected by bin `qStar` (`feasible qStar`), where:
    1. `inner` conservatively under-approximates the true solid body (`spec.inner qStar v → trueBody v`),
    2. `outer` conservatively over-approximates the true physical body/envelope (`trueBody v → spec.outer qStar v`),
    3. Every voxel `v` reaching threshold `thr ≤ ev v` had at least one true free ray (`¬ trueBody v`).
    Then `qStar` is never eliminated, and every certified authority cell `c` has zero `trueBody` occupancy
    across all of its sub-voxels! -/
theorem sieve_soundness {Pose Voxel Cell : Type}
    (spec : ShapeSpec Pose Voxel)
    (subVoxel : Cell → Voxel → Prop)
    (feasible : Pose → Prop)
    (trueBody : Voxel → Prop)
    (qStar : Pose)
    (thr : Nat)
    (ev : RayEvidence Voxel)
    (h_feas : feasible qStar)
    (h_inner_sound : ∀ v, spec.inner qStar v → trueBody v)
    (h_outer_sound : ∀ v, trueBody v → spec.outer qStar v)
    (h_ray_sound : ∀ v, thr ≤ ev v → ¬ trueBody v) :
    ¬ poseEliminated spec thr ev qStar ∧
      ∀ c, cellCertified spec subVoxel feasible thr ev c →
        ∀ v, subVoxel c v → ¬ trueBody v := by
  have h_survives : ¬ poseEliminated spec thr ev qStar := by
    rintro ⟨v, hin, hthr⟩
    exact h_ray_sound v hthr (h_inner_sound v hin)
  refine ⟨h_survives, ?_⟩
  intro c hcert v hsub hbody
  exact hcert v hsub qStar h_feas h_survives (h_outer_sound v hbody)

/-- CRDT Monotonicity Theorem: merging additional post-freeze ray observations from any observer never revokes
    an already-certified authority cell. -/
theorem sieve_monotone_merge {Pose Voxel Cell : Type}
    (spec : ShapeSpec Pose Voxel)
    (subVoxel : Cell → Voxel → Prop)
    (feasible : Pose → Prop)
    (thr : Nat)
    (e1 e2 : RayEvidence Voxel)
    (c : Cell)
    (h1 : cellCertified spec subVoxel feasible thr e1 c) :
    cellCertified spec subVoxel feasible thr (merge e1 e2) c := by
  intro v hsub q hfeas hnot_merged
  apply h1 v hsub q hfeas
  rintro ⟨w, hin, hle⟩
  apply hnot_merged
  refine ⟨w, hin, ?_⟩
  unfold merge
  exact Nat.le_trans hle (Nat.le_max_left (e1 w) (e2 w))

/-- Tightness / Optimality Theorem (Classical Completeness):
    If an authority cell `c` is NOT certified by the sieve, then there exists a sub-voxel `v` of `c` and a
    feasible pose `q` consistent with all thresholded free-ray observations (`¬ poseEliminated`) whose outer
    envelope touches `v`; hence no geometry-only certificate over `(spec, feasible, thr, ev)` can soundly release `c`. -/
theorem sieve_optimal_tight {Pose Voxel Cell : Type}
    (spec : ShapeSpec Pose Voxel)
    (subVoxel : Cell → Voxel → Prop)
    (feasible : Pose → Prop)
    (thr : Nat)
    (ev : RayEvidence Voxel)
    (c : Cell)
    (h_not_cert : ¬ cellCertified spec subVoxel feasible thr ev c) :
    ∃ v q, subVoxel c v ∧ feasible q ∧ ¬ poseEliminated spec thr ev q ∧ spec.outer q v := by
  apply Classical.byContradiction
  intro h_none
  apply h_not_cert
  intro v hsub q hfeas hsurv houter
  exact h_none ⟨v, q, hsub, hfeas, hsurv, houter⟩

end CapAuthority.Sieve
