/-
Copyright 2026 CAP Authors
SPDX-License-Identifier: Apache-2.0

Mechanized unbounded-fleet safety proof of the RFC-0004 Authority Kernel in Lean 4.
Matches `formal/smt/authority_inductive.py` across arbitrary types `M` (machines),
`C` (workspace cells), and `I` (grant identifiers), with zero unproven placeholders and zero external dependencies.
-/

namespace CapAuthority

inductive SiteGuard where
  | openSite
  | closedSite
  deriving DecidableEq, Repr

/-- Full state of the RFC-0004 authority transition system over arbitrary machine, cell, and grant types. -/
structure State (M C I : Type) where
  occ      : M → C → Prop
  body     : M → C → Prop
  rest     : M → C → Prop
  usable   : M → C → I → Prop
  inflight : M → C → I → Prop
  valid    : M → C → I → Prop
  bound    : M → C → Prop
  att      : M → C → Prop
  wit      : M → C → Prop
  newer    : M → C → Prop
  inc      : M → M → C → Prop
  guard    : SiteGuard

/-- Grant `i` can still allow machine `m`'s stopping envelope to expand into cell `c`. -/
def State.may {M C I : Type} (s : State M C I) (m : M) (c : C) (i : I) : Prop :=
  s.valid m c i ∧ (s.usable m c i ∨ s.inflight m c i)

/-- Top-level physical safety property S1: no two incompatible machines ever touch the same cell simultaneously. -/
def SafeS1 {M C I : Type} (s : State M C I) : Prop :=
  ∀ a b c, s.inc a b c → ¬ (s.occ a c ∧ s.occ b c)

/-- The 12-conjunct inductive invariant of RFC-0004 (works for arbitrary, possibly empty or infinite types M, C, I). -/
structure Inv {M C I : Type} (s : State M C I) : Prop where
  i1     : ∀ m c i, s.usable m c i → s.valid m c i
  b1     : s.guard = SiteGuard.openSite → ∀ m c, s.occ m c → s.bound m c
  b2     : s.guard = SiteGuard.openSite → ∀ m c i, s.may m c i → s.bound m c
  s1     : SafeS1 s
  e1     : ∀ a b c i, s.inc a b c → s.may a c i → ¬ s.occ b c
  e2     : ∀ a b c i j, ¬ (s.inc a b c ∧ s.may a c i ∧ s.may b c j)
  at_inv : ∀ m c, s.att m c → ¬ s.occ m c ∧ ∀ i, ¬ s.usable m c i ∧ ¬ s.inflight m c i
  wt_inv : ∀ m c, s.wit m c → ¬ s.newer m c → ¬ s.occ m c ∧ ∀ i, ¬ s.may m c i
  bo     : ∀ m c, s.body m c → s.occ m c
  rs     : ∀ m c, s.rest m c → (∀ i, ¬ s.valid m c i) ∧ (s.occ m c → s.body m c)
  t1     : ∀ a c, ¬ s.inc a a c
  t2     : ∀ a b c, s.inc a b c → s.inc b a c

/-- Initial empty site state for any symmetric, irreflexive incompatibility table `inc0`. -/
def initState {M C I : Type} (inc0 : M → M → C → Prop) : State M C I where
  occ      := fun _ _ => False
  body     := fun _ _ => False
  rest     := fun _ _ => True
  usable   := fun _ _ _ => False
  inflight := fun _ _ _ => False
  valid    := fun _ _ _ => False
  bound    := fun _ _ => False
  att      := fun _ _ => False
  wit      := fun _ _ => False
  newer    := fun _ _ => False
  inc      := inc0
  guard    := SiteGuard.openSite

theorem init_inv {M C I : Type} (inc0 : M → M → C → Prop)
    (h_irrefl : ∀ a c, ¬ inc0 a a c)
    (h_symm : ∀ a b c, inc0 a b c → inc0 b a c) :
    Inv (initState (I := I) inc0) := by
  refine
    { i1 := by intro _ _ _ h; exact False.elim h
      b1 := by intro _ _ _ h; exact False.elim h
      b2 := by intro _ _ _ _ h; exact False.elim h.1
      s1 := by intro _ _ _ _ h; exact False.elim h.1
      e1 := by intro _ _ _ _ _ h; exact False.elim h.1
      e2 := by intro _ _ _ _ _ h; exact h.2.1.1
      at_inv := by intro _ _ h; exact False.elim h
      wt_inv := by intro _ _ h; exact False.elim h
      bo := by intro _ _ h; exact False.elim h
      rs := by
        intro _ _ _
        exact ⟨fun _ hv => hv, fun ho => False.elim ho⟩
      t1 := h_irrefl
      t2 := h_symm }

/-- All 21 transitions of the RFC-0004 Authority Kernel. -/
inductive Step {M C I : Type} : State M C I → State M C I → Prop where
  | grant (s : State M C I) (m0 : M) (c0 : C) (i0 : I)
      (h_open : s.guard = SiteGuard.openSite)
      (h_free : ∀ a, s.inc m0 a c0 → ¬ s.bound a c0) :
      Step s { s with
        bound    := fun x w => s.bound x w ∨ (x = m0 ∧ w = c0)
        newer    := fun x w => s.newer x w ∨ (x = m0 ∧ w = c0)
        rest     := fun x w => s.rest x w ∧ ¬ (x = m0 ∧ w = c0)
        valid    := fun x w y => s.valid x w y ∨ (x = m0 ∧ w = c0 ∧ y = i0 ∧ ¬ s.att m0 c0)
        inflight := fun x w y => s.inflight x w y ∨ (x = m0 ∧ w = c0 ∧ y = i0 ∧ ¬ s.att m0 c0) }
  | receive (s : State M C I) (m0 : M) (c0 : C) (i0 : I)
      (h_in : s.inflight m0 c0 i0) :
      Step s { s with
        usable := fun x w y => s.usable x w y ∨ (x = m0 ∧ w = c0 ∧ y = i0 ∧ s.valid m0 c0 i0) }
  | lose (s : State M C I) (m0 : M) (c0 : C) (i0 : I)
      (h_in : s.inflight m0 c0 i0) :
      Step s { s with
        inflight := fun x w y => s.inflight x w y ∧ ¬ (x = m0 ∧ w = c0 ∧ y = i0) }
  | forget (s : State M C I) (m0 : M) (c0 : C) (i0 : I)
      (h_us : s.usable m0 c0 i0) :
      Step s { s with
        usable := fun x w y => s.usable x w y ∧ ¬ (x = m0 ∧ w = c0 ∧ y = i0) }
  | expand (s : State M C I) (m0 : M) (c0 : C) (i0 : I)
      (h_us : s.usable m0 c0 i0) :
      Step s { s with
        occ := fun x w => s.occ x w ∨ (x = m0 ∧ w = c0) }
  | retreat (s : State M C I) (m0 : M) (c0 : C)
      (h_occ : s.occ m0 c0) :
      Step s { s with
        occ  := fun x w => s.occ x w ∧ ¬ (x = m0 ∧ w = c0)
        body := fun x w => s.body x w ∧ ¬ (x = m0 ∧ w = c0) }
  | move (s : State M C I) (m0 : M) (c0 : C)
      (h_occ : s.occ m0 c0) :
      Step s { s with
        body := fun x w => s.body x w ∨ (x = m0 ∧ w = c0) }
  | bodyLeave (s : State M C I) (m0 : M) (c0 : C)
      (h_body : s.body m0 c0)
      (h_nrest : ¬ s.rest m0 c0) :
      Step s { s with
        body := fun x w => s.body x w ∧ ¬ (x = m0 ∧ w = c0) }
  | settle (s : State M C I) (m0 : M) (c0 : C)
      (h_noval : ∀ j, ¬ s.valid m0 c0 j)
      (h_settled : s.occ m0 c0 → s.body m0 c0) :
      Step s { s with
        rest := fun x w => s.rest x w ∨ (x = m0 ∧ w = c0) }
  | realLapse (s : State M C I) (m0 : M) (c0 : C) (i0 : I)
      (h_val : s.valid m0 c0 i0)
      (h_nus : ¬ s.usable m0 c0 i0) :
      Step s { s with
        valid := fun x w y => s.valid x w y ∧ ¬ (x = m0 ∧ w = c0 ∧ y = i0) }
  | attest (s : State M C I) (m0 : M) (c0 : C)
      (h_nocc : ¬ s.occ m0 c0) :
      Step s { s with
        att      := fun x w => s.att x w ∨ (x = m0 ∧ w = c0)
        usable   := fun x w y => s.usable x w y ∧ ¬ (x = m0 ∧ w = c0)
        inflight := fun x w y => s.inflight x w y ∧ ¬ (x = m0 ∧ w = c0) }
  | arbRelease (s : State M C I) (m0 : M) (c0 : C)
      (h_att : s.att m0 c0) :
      Step s { s with
        bound := fun x w => s.bound x w ∧ ¬ (x = m0 ∧ w = c0) }
  | loseAtt (s : State M C I) (m0 : M) (c0 : C)
      (h_att : s.att m0 c0) :
      Step s { s with
        att := fun x w => s.att x w ∧ ¬ (x = m0 ∧ w = c0) }
  | makeWitness (s : State M C I) (m0 : M) (c0 : C)
      (h_nbody : ¬ s.body m0 c0)
      (h_rest : s.rest m0 c0) :
      Step s { s with
        wit   := fun x w => s.wit x w ∨ (x = m0 ∧ w = c0)
        newer := fun x w => s.newer x w ∧ ¬ (x = m0 ∧ w = c0) }
  | unbindOnWitness (s : State M C I) (m0 : M) (c0 : C)
      (h_wit : s.wit m0 c0)
      (h_nnew : ¬ s.newer m0 c0) :
      Step s { s with
        bound := fun x w => s.bound x w ∧ ¬ (x = m0 ∧ w = c0) }
  | loseWit (s : State M C I) (m0 : M) (c0 : C)
      (h_wit : s.wit m0 c0) :
      Step s { s with
        wit := fun x w => s.wit x w ∧ ¬ (x = m0 ∧ w = c0) }
  | join (s : State M C I) (m0 m1 : M) (c0 : C) :
      Step s { s with
        inc := fun x x1 w => s.inc x x1 w ∧ ¬ (w = c0 ∧ ((x = m0 ∧ x1 = m1) ∨ (x = m1 ∧ x1 = m0))) }
  | part (s : State M C I) (m0 m1 : M) (c0 : C)
      (h_neq : m0 ≠ m1)
      (h_open : s.guard = SiteGuard.openSite)
      (h_nboth : ¬ (s.bound m0 c0 ∧ s.bound m1 c0)) :
      Step s { s with
        inc := fun x x1 w => s.inc x x1 w ∨ (w = c0 ∧ ((x = m0 ∧ x1 = m1) ∨ (x = m1 ∧ x1 = m0))) }
  | restart (s : State M C I) :
      Step s { s with
        bound := fun _ _ => False
        newer := fun _ _ => True
        guard := SiteGuard.closedSite }
  | bind (s : State M C I) (m0 : M) (c0 : C) :
      Step s { s with
        bound := fun x w => s.bound x w ∨ (x = m0 ∧ w = c0) }
  | reopen (s : State M C I)
      (h_closed : s.guard = SiteGuard.closedSite)
      (h_noval : ∀ m c i, ¬ s.valid m c i)
      (h_occ_bound : ∀ m c, s.occ m c → s.bound m c) :
      Step s { s with
        guard := SiteGuard.openSite }

private theorem may_of_grant {M C I : Type} {s : State M C I} {m0 m : M} {c0 c : C} {i0 i : I}
    (hm : ({ s with
        bound    := fun x w => s.bound x w ∨ (x = m0 ∧ w = c0)
        newer    := fun x w => s.newer x w ∨ (x = m0 ∧ w = c0)
        rest     := fun x w => s.rest x w ∧ ¬ (x = m0 ∧ w = c0)
        valid    := fun x w y => s.valid x w y ∨ (x = m0 ∧ w = c0 ∧ y = i0 ∧ ¬ s.att m0 c0)
        inflight := fun x w y => s.inflight x w y ∨ (x = m0 ∧ w = c0 ∧ y = i0 ∧ ¬ s.att m0 c0) } : State M C I).may m c i) :
    s.may m c i ∨ (m = m0 ∧ c = c0 ∧ i = i0 ∧ ¬ s.att m0 c0) := by
  rcases hm with ⟨hval, hus | hin⟩
  · rcases hval with hv | ⟨rfl, rfl, rfl, hnatt⟩
    · exact Or.inl ⟨hv, Or.inl hus⟩
    · exact Or.inr ⟨rfl, rfl, rfl, hnatt⟩
  · rcases hin with hi | ⟨rfl, rfl, rfl, hnatt⟩
    · rcases hval with hv | ⟨rfl, rfl, rfl, hnatt'⟩
      · exact Or.inl ⟨hv, Or.inr hi⟩
      · exact Or.inr ⟨rfl, rfl, rfl, hnatt'⟩
    · exact Or.inr ⟨rfl, rfl, rfl, hnatt⟩

/-- Main inductive preservation theorem: every transition of the 21-action kernel preserves all 12 invariant clauses. -/
theorem step_preserves_inv {M C I : Type} {s s' : State M C I}
    (hinv : Inv s) (hstep : Step s s') : Inv s' := by
  cases hstep with
  | grant m0 c0 i0 h_open h_free =>
    refine
      { i1 := fun m c i hu => Or.inl (hinv.i1 m c i hu)
        b1 := fun _ m c ho => Or.inl (hinv.b1 h_open m c ho)
        b2 := by
          intro _ m c i hm
          rcases may_of_grant hm with h_old | ⟨rfl, rfl, _, _⟩
          · exact Or.inl (hinv.b2 h_open m c i h_old)
          · exact Or.inr ⟨rfl, rfl⟩
        s1 := hinv.s1
        e1 := by
          intro a b c i hinc hm hocc
          rcases may_of_grant hm with h_old | ⟨ha, hc, _, _⟩
          · exact hinv.e1 a b c i hinc h_old hocc
          · subst ha hc
            exact h_free b hinc (hinv.b1 h_open b c hocc)
        e2 := by
          intro a b c i j ⟨hinc, hma, hmb⟩
          rcases may_of_grant hma with ha_old | ⟨ha, hc, _, _⟩
          · rcases may_of_grant hmb with hb_old | ⟨hb, hcc, _, _⟩
            · exact hinv.e2 a b c i j ⟨hinc, ha_old, hb_old⟩
            · subst hb hcc
              exact h_free a (hinv.t2 a b c hinc) (hinv.b2 h_open a c i ha_old)
          · subst ha hc
            rcases may_of_grant hmb with hb_old | ⟨hb, _, _, _⟩
            · exact h_free b hinc (hinv.b2 h_open b c j hb_old)
            · subst hb
              exact hinv.t1 b c hinc
        at_inv := by
          intro m c hatt
          have ⟨hno, hall⟩ := hinv.at_inv m c hatt
          refine ⟨hno, fun i => ?_⟩
          have ⟨hnu, hni⟩ := hall i
          refine ⟨hnu, ?_⟩
          rintro (hi | ⟨rfl, rfl, _, hnatt⟩)
          · exact hni hi
          · exact hnatt hatt
        wt_inv := by
          intro m c hwit hnnew
          have hnnew_s : ¬ s.newer m c := fun hn => hnnew (Or.inl hn)
          have hneq : ¬ (m = m0 ∧ c = c0) := fun hmc => hnnew (Or.inr hmc)
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew_s
          refine ⟨hno, fun i hm => ?_⟩
          rcases may_of_grant hm with h_old | ⟨rfl, rfl, _, _⟩
          · exact hnm i h_old
          · exact hneq ⟨rfl, rfl⟩
        bo := hinv.bo
        rs := by
          intro m c ⟨hr, hneq⟩
          have ⟨hnv, hob⟩ := hinv.rs m c hr
          refine ⟨?_, hob⟩
          intro i hval
          rcases hval with hv | ⟨rfl, rfl, _, _⟩
          · exact hnv i hv
          · exact hneq ⟨rfl, rfl⟩
        t1 := hinv.t1
        t2 := hinv.t2 }
  | receive m0 c0 i0 h_in =>
    have may_eq : ∀ m c i,
        ({ s with usable := fun x w y => s.usable x w y ∨ (x = m0 ∧ w = c0 ∧ y = i0 ∧ s.valid m0 c0 i0) } : State M C I).may m c i
        → s.may m c i := by
      rintro m c i ⟨hv, hu | hi⟩
      · rcases hu with hus | ⟨rfl, rfl, rfl, hval0⟩
        · exact ⟨hv, Or.inl hus⟩
        · exact ⟨hval0, Or.inr h_in⟩
      · exact ⟨hv, Or.inr hi⟩
    refine
      { i1 := by
          intro m c i hu
          rcases hu with hus | ⟨rfl, rfl, rfl, hval0⟩
          · exact hinv.i1 m c i hus
          · exact hval0
        b1 := hinv.b1
        b2 := fun ho m c i hm => hinv.b2 ho m c i (may_eq m c i hm)
        s1 := hinv.s1
        e1 := fun a b c i hinc hm => hinv.e1 a b c i hinc (may_eq a c i hm)
        e2 := fun a b c i j ⟨hinc, ha, hb⟩ => hinv.e2 a b c i j ⟨hinc, may_eq a c i ha, may_eq b c j hb⟩
        at_inv := by
          intro m c hatt
          have ⟨hno, hall⟩ := hinv.at_inv m c hatt
          refine ⟨hno, fun i => ?_⟩
          have ⟨hnu, hni⟩ := hall i
          refine ⟨?_, hni⟩
          rintro (hus | ⟨rfl, rfl, rfl, _⟩)
          · exact hnu hus
          · exact (hall i).2 h_in
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          exact ⟨hno, fun i hm => hnm i (may_eq m c i hm)⟩
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | lose m0 c0 i0 _ =>
    have may_sub : ∀ m c i,
        ({ s with inflight := fun x w y => s.inflight x w y ∧ ¬ (x = m0 ∧ w = c0 ∧ y = i0) } : State M C I).may m c i
        → s.may m c i := by
      rintro m c i ⟨hv, hu | ⟨hi, _⟩⟩
      · exact ⟨hv, Or.inl hu⟩
      · exact ⟨hv, Or.inr hi⟩
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := fun ho m c i hm => hinv.b2 ho m c i (may_sub m c i hm)
        s1 := hinv.s1
        e1 := fun a b c i hinc hm => hinv.e1 a b c i hinc (may_sub a c i hm)
        e2 := fun a b c i j ⟨hinc, ha, hb⟩ => hinv.e2 a b c i j ⟨hinc, may_sub a c i ha, may_sub b c j hb⟩
        at_inv := by
          intro m c hatt
          have ⟨hno, hall⟩ := hinv.at_inv m c hatt
          exact ⟨hno, fun i => ⟨(hall i).1, fun h => (hall i).2 h.1⟩⟩
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          exact ⟨hno, fun i hm => hnm i (may_sub m c i hm)⟩
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | forget m0 c0 i0 _ =>
    have may_sub : ∀ m c i,
        ({ s with usable := fun x w y => s.usable x w y ∧ ¬ (x = m0 ∧ w = c0 ∧ y = i0) } : State M C I).may m c i
        → s.may m c i := by
      rintro m c i ⟨hv, ⟨hu, _⟩ | hi⟩
      · exact ⟨hv, Or.inl hu⟩
      · exact ⟨hv, Or.inr hi⟩
    refine
      { i1 := fun m c i h => hinv.i1 m c i h.1
        b1 := hinv.b1
        b2 := fun ho m c i hm => hinv.b2 ho m c i (may_sub m c i hm)
        s1 := hinv.s1
        e1 := fun a b c i hinc hm => hinv.e1 a b c i hinc (may_sub a c i hm)
        e2 := fun a b c i j ⟨hinc, ha, hb⟩ => hinv.e2 a b c i j ⟨hinc, may_sub a c i ha, may_sub b c j hb⟩
        at_inv := by
          intro m c hatt
          have ⟨hno, hall⟩ := hinv.at_inv m c hatt
          exact ⟨hno, fun i => ⟨fun h => (hall i).1 h.1, (hall i).2⟩⟩
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          exact ⟨hno, fun i hm => hnm i (may_sub m c i hm)⟩
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | expand m0 c0 i0 h_us =>
    have h_may0 : s.may m0 c0 i0 := ⟨hinv.i1 m0 c0 i0 h_us, Or.inl h_us⟩
    refine
      { i1 := hinv.i1
        b1 := by
          intro ho m c hocc
          rcases hocc with h_old | ⟨hm, hc⟩
          · exact hinv.b1 ho m c h_old
          · subst hm hc
            exact hinv.b2 ho m c i0 h_may0
        b2 := hinv.b2
        s1 := by
          intro a b c hinc ⟨hoa, hob⟩
          rcases hoa with ha_old | ⟨ha, hc⟩
          · rcases hob with hb_old | ⟨hb, hcc⟩
            · exact hinv.s1 a b c hinc ⟨ha_old, hb_old⟩
            · subst hb hcc
              exact hinv.e1 b a c i0 (hinv.t2 a b c hinc) h_may0 ha_old
          · subst ha hc
            rcases hob with hb_old | ⟨hb, _⟩
            · exact hinv.e1 a b c i0 hinc h_may0 hb_old
            · subst hb
              exact hinv.t1 b c hinc
        e1 := by
          intro a b c i hinc hm hocc
          rcases hocc with hb_old | ⟨hb, hc⟩
          · exact hinv.e1 a b c i hinc hm hb_old
          · subst hb hc
            exact hinv.e2 a b c i i0 ⟨hinc, hm, h_may0⟩
        e2 := hinv.e2
        at_inv := by
          intro m c hatt
          have ⟨hno, hall⟩ := hinv.at_inv m c hatt
          refine ⟨?_, hall⟩
          rintro (ho | ⟨rfl, rfl⟩)
          · exact hno ho
          · exact (hall i0).1 h_us
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          refine ⟨?_, hnm⟩
          rintro (ho | ⟨rfl, rfl⟩)
          · exact hno ho
          · exact hnm i0 h_may0
        bo := fun m c hb => Or.inl (hinv.bo m c hb)
        rs := by
          intro m c hr
          have ⟨hnv, hob⟩ := hinv.rs m c hr
          refine ⟨hnv, ?_⟩
          rintro (ho | ⟨rfl, rfl⟩)
          · exact hob ho
          · exact False.elim (hnv i0 h_may0.1)
        t1 := hinv.t1
        t2 := hinv.t2 }
  | retreat m0 c0 _ =>
    refine
      { i1 := hinv.i1
        b1 := fun ho m c h => hinv.b1 ho m c h.1
        b2 := hinv.b2
        s1 := fun a b c hinc ⟨ha, hb⟩ => hinv.s1 a b c hinc ⟨ha.1, hb.1⟩
        e1 := fun a b c i hinc hm h => hinv.e1 a b c i hinc hm h.1
        e2 := hinv.e2
        at_inv := by
          intro m c hatt
          have ⟨hno, hall⟩ := hinv.at_inv m c hatt
          exact ⟨fun h => hno h.1, hall⟩
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          exact ⟨fun h => hno h.1, hnm⟩
        bo := fun m c h => ⟨hinv.bo m c h.1, h.2⟩
        rs := by
          intro m c hr
          have ⟨hnv, hob⟩ := hinv.rs m c hr
          exact ⟨hnv, fun h => ⟨hob h.1, h.2⟩⟩
        t1 := hinv.t1
        t2 := hinv.t2 }
  | move m0 c0 h_occ =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := by
          intro m c hb
          rcases hb with h_old | ⟨rfl, rfl⟩
          · exact hinv.bo m c h_old
          · exact h_occ
        rs := by
          intro m c hr
          have ⟨hnv, hob⟩ := hinv.rs m c hr
          exact ⟨hnv, fun ho => Or.inl (hob ho)⟩
        t1 := hinv.t1
        t2 := hinv.t2 }
  | bodyLeave m0 c0 _ h_nrest =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := fun m c h => hinv.bo m c h.1
        rs := by
          intro m c hr
          have ⟨hnv, hob⟩ := hinv.rs m c hr
          refine ⟨hnv, fun ho => ⟨hob ho, ?_⟩⟩
          rintro ⟨rfl, rfl⟩
          exact h_nrest hr
        t1 := hinv.t1
        t2 := hinv.t2 }
  | settle m0 c0 h_noval h_settled =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := by
          intro m c hr
          rcases hr with h_old | ⟨rfl, rfl⟩
          · exact hinv.rs m c h_old
          · exact ⟨h_noval, h_settled⟩
        t1 := hinv.t1
        t2 := hinv.t2 }
  | realLapse m0 c0 i0 _ h_nus =>
    have may_sub : ∀ m c i,
        ({ s with valid := fun x w y => s.valid x w y ∧ ¬ (x = m0 ∧ w = c0 ∧ y = i0) } : State M C I).may m c i
        → s.may m c i := by
      intro m c i ⟨⟨hv, _⟩, hor⟩
      exact ⟨hv, hor⟩
    refine
      { i1 := by
          intro m c i hu
          refine ⟨hinv.i1 m c i hu, ?_⟩
          rintro ⟨rfl, rfl, rfl⟩
          exact h_nus hu
        b1 := hinv.b1
        b2 := fun ho m c i hm => hinv.b2 ho m c i (may_sub m c i hm)
        s1 := hinv.s1
        e1 := fun a b c i hinc hm => hinv.e1 a b c i hinc (may_sub a c i hm)
        e2 := fun a b c i j ⟨hinc, ha, hb⟩ => hinv.e2 a b c i j ⟨hinc, may_sub a c i ha, may_sub b c j hb⟩
        at_inv := hinv.at_inv
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          exact ⟨hno, fun i hm => hnm i (may_sub m c i hm)⟩
        bo := hinv.bo
        rs := by
          intro m c hr
          have ⟨hnv, hob⟩ := hinv.rs m c hr
          exact ⟨fun i hv => hnv i hv.1, hob⟩
        t1 := hinv.t1
        t2 := hinv.t2 }
  | attest m0 c0 h_nocc =>
    have may_sub : ∀ m c i,
        ({ s with
          att      := fun x w => s.att x w ∨ (x = m0 ∧ w = c0)
          usable   := fun x w y => s.usable x w y ∧ ¬ (x = m0 ∧ w = c0)
          inflight := fun x w y => s.inflight x w y ∧ ¬ (x = m0 ∧ w = c0) } : State M C I).may m c i
        → s.may m c i := by
      rintro m c i ⟨hv, ⟨hu, _⟩ | ⟨hi, _⟩⟩
      · exact ⟨hv, Or.inl hu⟩
      · exact ⟨hv, Or.inr hi⟩
    refine
      { i1 := fun m c i h => hinv.i1 m c i h.1
        b1 := hinv.b1
        b2 := fun ho m c i hm => hinv.b2 ho m c i (may_sub m c i hm)
        s1 := hinv.s1
        e1 := fun a b c i hinc hm => hinv.e1 a b c i hinc (may_sub a c i hm)
        e2 := fun a b c i j ⟨hinc, ha, hb⟩ => hinv.e2 a b c i j ⟨hinc, may_sub a c i ha, may_sub b c j hb⟩
        at_inv := by
          intro m c hatt
          rcases hatt with h_old | ⟨rfl, rfl⟩
          · have ⟨hno, hall⟩ := hinv.at_inv m c h_old
            exact ⟨hno, fun i => ⟨fun h => (hall i).1 h.1, fun h => (hall i).2 h.1⟩⟩
          · exact ⟨h_nocc, fun _ => ⟨fun h => h.2 ⟨rfl, rfl⟩, fun h => h.2 ⟨rfl, rfl⟩⟩⟩
        wt_inv := by
          intro m c hwit hnnew
          have ⟨hno, hnm⟩ := hinv.wt_inv m c hwit hnnew
          exact ⟨hno, fun i hm => hnm i (may_sub m c i hm)⟩
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | arbRelease m0 c0 h_att =>
    refine
      { i1 := hinv.i1
        b1 := by
          intro ho m c hocc
          refine ⟨hinv.b1 ho m c hocc, ?_⟩
          rintro ⟨rfl, rfl⟩
          exact (hinv.at_inv m c h_att).1 hocc
        b2 := by
          intro ho m c i hm
          refine ⟨hinv.b2 ho m c i hm, ?_⟩
          rintro ⟨rfl, rfl⟩
          have ⟨hnu, hni⟩ := (hinv.at_inv m c h_att).2 i
          rcases hm.2 with hu | hi
          · exact hnu hu
          · exact hni hi
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | loseAtt m0 c0 _ =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := fun m c h => hinv.at_inv m c h.1
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | makeWitness m0 c0 h_nbody h_rest =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := by
          intro m c hwit hnnew
          rcases hwit with h_old | ⟨rfl, rfl⟩
          · by_cases hmc : m = m0 ∧ c = c0
            · rcases hmc with ⟨rfl, rfl⟩
              have ⟨hnv, hob⟩ := hinv.rs m c h_rest
              exact ⟨fun ho => h_nbody (hob ho), fun i hm => hnv i hm.1⟩
            · have hnnew_s : ¬ s.newer m c := fun hn => hnnew ⟨hn, hmc⟩
              exact hinv.wt_inv m c h_old hnnew_s
          · have ⟨hnv, hob⟩ := hinv.rs m c h_rest
            exact ⟨fun ho => h_nbody (hob ho), fun i hm => hnv i hm.1⟩
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | unbindOnWitness m0 c0 h_wit h_nnew =>
    refine
      { i1 := hinv.i1
        b1 := by
          intro ho m c hocc
          refine ⟨hinv.b1 ho m c hocc, ?_⟩
          rintro ⟨rfl, rfl⟩
          exact (hinv.wt_inv m c h_wit h_nnew).1 hocc
        b2 := by
          intro ho m c i hm
          refine ⟨hinv.b2 ho m c i hm, ?_⟩
          rintro ⟨rfl, rfl⟩
          exact (hinv.wt_inv m c h_wit h_nnew).2 i hm
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | loseWit m0 c0 _ =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := fun m c h => hinv.wt_inv m c h.1
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | join m0 m1 c0 =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := fun a b c hinc => hinv.s1 a b c hinc.1
        e1 := fun a b c i hinc => hinv.e1 a b c i hinc.1
        e2 := fun a b c i j ⟨hinc, ha, hb⟩ => hinv.e2 a b c i j ⟨hinc.1, ha, hb⟩
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := fun a c hinc => hinv.t1 a c hinc.1
        t2 := by
          intro a b c ⟨hinc, hnp⟩
          refine ⟨hinv.t2 a b c hinc, ?_⟩
          rintro ⟨rfl, h1 | h2⟩
          · exact hnp ⟨rfl, Or.inr ⟨h1.2, h1.1⟩⟩
          · exact hnp ⟨rfl, Or.inl ⟨h2.2, h2.1⟩⟩ }
  | part m0 m1 c0 h_neq h_open h_nboth =>
    refine
      { i1 := hinv.i1
        b1 := hinv.b1
        b2 := hinv.b2
        s1 := by
          intro a b c hinc ⟨hoa, hob⟩
          rcases hinc with h_old | ⟨rfl, ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩⟩
          · exact hinv.s1 a b c h_old ⟨hoa, hob⟩
          · exact h_nboth ⟨hinv.b1 h_open a c hoa, hinv.b1 h_open b c hob⟩
          · exact h_nboth ⟨hinv.b1 h_open b c hob, hinv.b1 h_open a c hoa⟩
        e1 := by
          intro a b c i hinc hm hocc
          rcases hinc with h_old | ⟨rfl, ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩⟩
          · exact hinv.e1 a b c i h_old hm hocc
          · exact h_nboth ⟨hinv.b2 h_open a c i hm, hinv.b1 h_open b c hocc⟩
          · exact h_nboth ⟨hinv.b1 h_open b c hocc, hinv.b2 h_open a c i hm⟩
        e2 := by
          intro a b c i j ⟨hinc, hma, hmb⟩
          rcases hinc with h_old | ⟨rfl, ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩⟩
          · exact hinv.e2 a b c i j ⟨h_old, hma, hmb⟩
          · exact h_nboth ⟨hinv.b2 h_open a c i hma, hinv.b2 h_open b c j hmb⟩
          · exact h_nboth ⟨hinv.b2 h_open b c j hmb, hinv.b2 h_open a c i hma⟩
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := by
          intro a c hinc
          rcases hinc with h_old | ⟨rfl, ⟨rfl, hsame⟩ | ⟨rfl, hsame⟩⟩
          · exact hinv.t1 a c h_old
          · exact h_neq hsame
          · exact h_neq hsame.symm
        t2 := by
          intro a b c hinc
          rcases hinc with h_old | ⟨rfl, h1 | h2⟩
          · exact Or.inl (hinv.t2 a b c h_old)
          · exact Or.inr ⟨rfl, Or.inr ⟨h1.2, h1.1⟩⟩
          · exact Or.inr ⟨rfl, Or.inl ⟨h2.2, h2.1⟩⟩ }
  | restart =>
    refine
      { i1 := hinv.i1
        b1 := fun h => False.elim (by cases h)
        b2 := fun h => False.elim (by cases h)
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := fun _ _ _ hnnew => False.elim (hnnew True.intro)
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | bind m0 c0 =>
    refine
      { i1 := hinv.i1
        b1 := fun ho m c hocc => Or.inl (hinv.b1 ho m c hocc)
        b2 := fun ho m c i hm => Or.inl (hinv.b2 ho m c i hm)
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }
  | reopen _ h_noval h_occ_bound =>
    refine
      { i1 := hinv.i1
        b1 := fun _ m c hocc => h_occ_bound m c hocc
        b2 := fun _ m c i hm => False.elim (h_noval m c i hm.1)
        s1 := hinv.s1
        e1 := hinv.e1
        e2 := hinv.e2
        at_inv := hinv.at_inv
        wt_inv := hinv.wt_inv
        bo := hinv.bo
        rs := hinv.rs
        t1 := hinv.t1
        t2 := hinv.t2 }

/-- Reflexive-transitive closure of kernel transitions starting from `initState inc0`. -/
inductive Reachable {M C I : Type} (inc0 : M → M → C → Prop) : State M C I → Prop where
  | init : Reachable inc0 (initState inc0)
  | step {s s' : State M C I} : Reachable inc0 s → Step s s' → Reachable inc0 s'

theorem reachable_inv {M C I : Type} (inc0 : M → M → C → Prop)
    (h_irrefl : ∀ a c, ¬ inc0 a a c)
    (h_symm : ∀ a b c, inc0 a b c → inc0 b a c)
    {s : State M C I} (hr : Reachable inc0 s) : Inv s := by
  induction hr with
  | init => exact init_inv inc0 h_irrefl h_symm
  | step _ hstep ih => exact step_preserves_inv ih hstep

/-- Main Unbounded Fleet Safety Theorem (S1): in every reachable state across arbitrary numbers of machines,
    cells, grants, crashes, message losses, duplications, and silent peers, no two incompatible stopping envelopes
    ever touch the same cell simultaneously. -/
theorem reachable_safe {M C I : Type} (inc0 : M → M → C → Prop)
    (h_irrefl : ∀ a c, ¬ inc0 a a c)
    (h_symm : ∀ a b c, inc0 a b c → inc0 b a c)
    {s : State M C I} (hr : Reachable inc0 s) : SafeS1 s :=
  (reachable_inv inc0 h_irrefl h_symm hr).s1

/-- Impossibility Theorem (T2): if a silent machine `a` halts inside cell `c` (`s.occ a c`), and any observer-free
    timeout rule unbinds `(a, c)` without physical absence evidence (`s1 = { s with bound := ... }`), then granting
    and expanding an incompatible peer `b` into `c` immediately violates `SafeS1`. -/
theorem impossibility_timeout_unbind_without_witness {M C I : Type}
    (s : State M C I) (a b : M) (c : C) (i : I)
    (h_open : s.guard = SiteGuard.openSite)
    (h_inc : s.inc b a c)
    (h_halted : s.occ a c)
    (h_natt_b : ¬ s.att b c)
    (h_others_free : ∀ x, s.inc b x c → x ≠ a → ¬ s.bound x c) :
    let s_unbound : State M C I := { s with bound := fun x w => s.bound x w ∧ ¬ (x = a ∧ w = c) }
    ∃ s1 s2 s3 : State M C I,
      Step s_unbound s1 ∧ Step s1 s2 ∧ Step s2 s3 ∧ ¬ SafeS1 s3 := by
  intro s_unbound
  have h_free_b : ∀ x, s_unbound.inc b x c → ¬ s_unbound.bound x c := by
    intro x hx hbx
    by_cases hxa : x = a
    · subst hxa
      exact hbx.2 ⟨rfl, rfl⟩
    · exact h_others_free x hx hxa hbx.1
  have h1 : Step s_unbound _ := Step.grant s_unbound b c i h_open h_free_b
  let s1 : State M C I :=
    { s_unbound with
      bound    := fun x w => s_unbound.bound x w ∨ (x = b ∧ w = c)
      newer    := fun x w => s_unbound.newer x w ∨ (x = b ∧ w = c)
      rest     := fun x w => s_unbound.rest x w ∧ ¬ (x = b ∧ w = c)
      valid    := fun x w y => s_unbound.valid x w y ∨ (x = b ∧ w = c ∧ y = i ∧ ¬ s_unbound.att b c)
      inflight := fun x w y => s_unbound.inflight x w y ∨ (x = b ∧ w = c ∧ y = i ∧ ¬ s_unbound.att b c) }
  have h_in1 : s1.inflight b c i := Or.inr ⟨rfl, rfl, rfl, h_natt_b⟩
  have h_val1 : s1.valid b c i := Or.inr ⟨rfl, rfl, rfl, h_natt_b⟩
  have h2 : Step s1 _ := Step.receive s1 b c i h_in1
  let s2 : State M C I :=
    { s1 with usable := fun x w y => s1.usable x w y ∨ (x = b ∧ w = c ∧ y = i ∧ s1.valid b c i) }
  have h_us2 : s2.usable b c i := Or.inr ⟨rfl, rfl, rfl, h_val1⟩
  have h3 : Step s2 _ := Step.expand s2 b c i h_us2
  let s3 : State M C I := { s2 with occ := fun x w => s2.occ x w ∨ (x = b ∧ w = c) }
  refine ⟨s1, s2, s3, h1, h2, h3, ?_⟩
  intro hsafe
  exact hsafe b a c h_inc ⟨Or.inr ⟨rfl, rfl⟩, Or.inl h_halted⟩

end CapAuthority
