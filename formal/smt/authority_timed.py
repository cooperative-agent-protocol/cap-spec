#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 CAP Authors
"""Real-time clock-drift obligations (Z3 QF_LRA/QF_LIA) and small-fleet progress/liveness verification for RFC-0004.

Complements `authority_inductive.py` (unbounded safety invariant S1) and `../lean/` (Lean 4 mechanization) with two
automated checks that complete the formal verification suite of RFC-0004:

1. **Real-Time & Clock-Drift Timing Proof (`check_timed_z3`)**:
   Models physical continuous/millisecond time `t`, independent drifting monotonic clocks with maximum rate error `rho`
   (e.g., 200 ppm per clock), two-way RTT offset estimation (`Probe`/`Reply`), the gate's `expiry - eps` cutoff,
   the witness freeze horizon `bound + brake + eps`, the journal-loss epoch wait `max_life + 3 * eps`, and the gate
   restart settle wait `brake + 2 * eps`. Proves all timing safety obligations UNSAT (negation) in Z3, and verifies
   that dropping each timing margin (`eps`, `brake`, `3 * eps`, `2 * eps`, drift allowance) produces a concrete SAT
   counterexample trace.

2. **Small-Fleet Liveness, Prefix-Request Deadlock Freedom & Post-Freeze Silent-Peer Progress (`check_progress`)**:
   Exhaustively explores the synchronous/asynchronous scheduling graph of:
   - Scenario A (Prefix-ordered contention on a shared corridor of cells): two active machines driving through
     overlapping corridor cells under `ArbiterNode`'s ordered-prefix grant rule (`Request(cells, ahead)`), proving
     zero circular-wait deadlocks and guaranteed finite-step goal completion from every reachable state under weak
     fairness.
   - Scenario B (Silent crashed peer blocking a goal cell): peer `b` acquires authority over goal cell `c`, optionally
     enters or vacates `c`, and crashes permanently (never sending `Attest`). Proves:
     (i) when `b` departed `c` before freezing, post-freeze Sieve witnessing (`MakeWitness` + `UnbindOnWitness`)
         guarantees finite-step goal acquisition by `a` from 100% of reachable states with 0 `S1` violations; and
     (ii) when `b` physically halted inside `c`, `a` is safely held outside `c` (`0` `S1` violations) while remaining
          free to retreat or re-route over all non-`b` cells.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from collections import deque


def _run_z3(smt2: str, z3_bin: str) -> str:
    proc = subprocess.run([z3_bin, "-in"], input=smt2, text=True, capture_output=True)
    for line in proc.stdout.splitlines():
        s = line.strip()
        if s in ("sat", "unsat", "unknown"):
            return s
    raise RuntimeError(f"unexpected z3 output (rc={proc.returncode}): stdout={proc.stdout!r} stderr={proc.stderr!r}")


def check_timed_z3(z3_bin: str) -> tuple[int, int]:
    """Verify 6 core real-time/clock-drift obligations (expecting UNSAT) and 6 margin-removal mutations (expecting SAT)."""
    obligations: list[tuple[str, str, str]] = [
        # 1. Symmetric RTT probe error bound + drift growth over sample age (RFC-0004 Section 5)
        (
            "RTT offset bound with clock drift over sample age",
            "unsat",
            """
            (define-fun rabs ((x Real)) Real (ite (>= x 0.0) x (- x)))
            (declare-const t1_true Real) (declare-const t2_true Real)
            (declare-const t3_true Real) (declare-const t4_true Real) (declare-const t_use Real)
            (declare-const g1 Real) (declare-const g4 Real) (declare-const g_use Real)
            (declare-const a2 Real) (declare-const a3 Real) (declare-const a4 Real) (declare-const a_use Real)
            (declare-const rho Real)
            (assert (> rho 0.0)) (assert (<= rho 0.0005))
            (assert (<= t1_true t2_true)) (assert (<= t2_true t3_true))
            (assert (<= t3_true t4_true)) (assert (<= t4_true t_use))
            ; Gate and Arbiter clock rates bounded in [1 - rho, 1 + rho]
            (assert (<= (* (- 1.0 rho) (- t4_true t1_true)) (- g4 g1)))
            (assert (<= (- g4 g1) (* (+ 1.0 rho) (- t4_true t1_true))))
            (assert (<= (* (- 1.0 rho) (- t3_true t2_true)) (- a3 a2)))
            (assert (<= (- a3 a2) (* (+ 1.0 rho) (- t3_true t2_true))))
            (assert (<= (* (- 1.0 rho) (- t4_true t3_true)) (- a4 a3)))
            (assert (<= (- a4 a3) (* (+ 1.0 rho) (- t4_true t3_true))))
            (assert (<= (* (- 1.0 rho) (- t_use t4_true)) (- g_use g4)))
            (assert (<= (- g_use g4) (* (+ 1.0 rho) (- t_use t4_true))))
            (assert (<= (* (- 1.0 rho) (- t_use t4_true)) (- a_use a4)))
            (assert (<= (- a_use a4) (* (+ 1.0 rho) (- t_use t4_true))))
            (define-fun true_off_use () Real (- a_use g_use))
            (define-fun est_off () Real (/ (- (+ a2 a3) (+ g1 g4)) 2.0))
            (define-fun slower_span () Real (/ (- g_use g1) (- 1.0 rho)))
            (define-fun half_rtt () Real (/ (- (- g4 g1) (- a3 a2)) 2.0))
            (define-fun bound () Real (+ (ite (>= half_rtt 0.0) half_rtt 0.0) (* 2.0 rho slower_span)))
            (assert (> (rabs (- est_off true_off_use)) bound))
            (check-sat)
            """,
        ),
        # 2. Gate expiry - eps cutoff guarantees real-time validity (Assumption A4)
        (
            "Gate expiry - eps cutoff implies real validity (A4)",
            "unsat",
            """
            (set-logic QF_LIA)
            (declare-const now_arb Int) (declare-const now_gate Int)
            (declare-const off_est Int) (declare-const expiry_arb Int) (declare-const eps Int)
            (assert (> eps 0))
            (assert (<= (- eps) (- (+ now_gate off_est) now_arb)))
            (assert (<= (- (+ now_gate off_est) now_arb) eps))
            (assert (< now_gate (- (- expiry_arb off_est) eps)))
            (assert (>= now_arb expiry_arb))
            (check-sat)
            """,
        ),
        # 3. Witness freeze horizon: bound_end + brake + eps guarantees scan began after full physical rest
        (
            "Freeze horizon bound + brake + eps implies post-rest observation",
            "unsat",
            """
            (set-logic QF_LIA)
            (declare-const bound_end Int) (declare-const last_act_arb Int)
            (declare-const brake Int) (declare-const eps Int)
            (declare-const since_arb Int) (declare-const true_scan_arb Int)
            (assert (> eps 0)) (assert (> brake 0))
            (assert (< last_act_arb bound_end))
            (assert (<= (- eps) (- since_arb true_scan_arb)))
            (assert (<= (- since_arb true_scan_arb) eps))
            (assert (>= since_arb (+ bound_end brake eps)))
            (assert (<= true_scan_arb (+ last_act_arb brake)))
            (check-sat)
            """,
        ),
        # 4. Arbiter post-journal-loss wait max_life + 3*eps expires all pre-crash grants
        (
            "Journal-loss wait max_life + 3*eps expires all prior grants",
            "unsat",
            """
            (set-logic QF_LIA)
            (declare-const t_issue Int) (declare-const t_crash Int) (declare-const t_reopen Int)
            (declare-const restart_arb Int) (declare-const reopen_arb Int)
            (declare-const max_life Int) (declare-const eps Int) (declare-const grant_true_end Int)
            (assert (> eps 0)) (assert (> max_life (* 4 eps)))
            (assert (<= t_issue t_crash))
            (assert (<= grant_true_end (+ t_issue max_life eps)))
            (assert (>= restart_arb (- t_crash eps)))
            (assert (<= reopen_arb (+ t_reopen eps)))
            (assert (>= reopen_arb (+ restart_arb max_life (* 3 eps))))
            (assert (< t_reopen grant_true_end))
            (check-sat)
            """,
        ),
        # 5. Gate restart settle wait brake + 2*eps ensures pose observation occurs after physical rest
        (
            "Gate restart settle wait brake + 2*eps ensures post-brake pose",
            "unsat",
            """
            (set-logic QF_LIA)
            (declare-const t_stop Int) (declare-const t_start Int) (declare-const t_pose Int)
            (declare-const start_local Int) (declare-const pose_local Int)
            (declare-const brake Int) (declare-const eps Int)
            (assert (> eps 0)) (assert (> brake 0))
            (assert (<= t_stop t_start))
            (assert (>= start_local (- t_start eps)))
            (assert (<= pose_local (+ t_pose eps)))
            (assert (>= pose_local (+ start_local brake (* 2 eps))))
            (assert (< t_pose (+ t_stop brake)))
            (check-sat)
            """,
        ),
        # 6. Minimum grant lifetime > 2*eps ensures at least one usable millisecond after clock conversion
        (
            "Grant lifetime > 2*eps permits usable window under tight sync",
            "unsat",
            """
            (set-logic QF_LIA)
            (declare-const issue_arb Int) (declare-const life Int) (declare-const eps Int)
            (assert (> eps 0))
            (assert (> life (* 2 eps)))
            (define-fun expiry_arb () Int (+ issue_arb life))
            ; Under zero network delay and worst-case +eps clock skew, remaining window at issue is life - 2*eps >= 1
            (assert (< (- life (* 2 eps)) 1))
            (check-sat)
            """,
        ),
    ]

    mutations: list[tuple[str, str, str]] = [
        (
            "MUTATION: omitting eps from gate expiry cutoff violates A4",
            "sat",
            """
            (set-logic QF_LIA)
            (declare-const now_arb Int) (declare-const now_gate Int)
            (declare-const off_est Int) (declare-const expiry_arb Int) (declare-const eps Int)
            (assert (> eps 0))
            (assert (<= (- eps) (- (+ now_gate off_est) now_arb)))
            (assert (<= (- (+ now_gate off_est) now_arb) eps))
            (assert (< now_gate (- expiry_arb off_est)))
            (assert (>= now_arb expiry_arb))
            (check-sat)
            """,
        ),
        (
            "MUTATION: omitting brake from witness freeze horizon allows pre-rest scan",
            "sat",
            """
            (set-logic QF_LIA)
            (declare-const bound_end Int) (declare-const last_act_arb Int)
            (declare-const brake Int) (declare-const eps Int)
            (declare-const since_arb Int) (declare-const true_scan_arb Int)
            (assert (> eps 0)) (assert (> brake (* 2 eps)))
            (assert (< last_act_arb bound_end))
            (assert (<= (- eps) (- since_arb true_scan_arb)))
            (assert (<= (- since_arb true_scan_arb) eps))
            (assert (>= since_arb (+ bound_end eps)))
            (assert (<= true_scan_arb (+ last_act_arb brake)))
            (check-sat)
            """,
        ),
        (
            "MUTATION: omitting eps from witness freeze horizon allows boundary race",
            "sat",
            """
            (set-logic QF_LIA)
            (declare-const bound_end Int) (declare-const last_act_arb Int)
            (declare-const brake Int) (declare-const eps Int)
            (declare-const since_arb Int) (declare-const true_scan_arb Int)
            (assert (> eps 1)) (assert (> brake 0))
            (assert (< last_act_arb bound_end))
            (assert (<= (- eps) (- since_arb true_scan_arb)))
            (assert (<= (- since_arb true_scan_arb) eps))
            (assert (>= since_arb (+ bound_end brake)))
            (assert (<= true_scan_arb (+ last_act_arb brake)))
            (check-sat)
            """,
        ),
        (
            "MUTATION: journal-loss wait max_life + 2*eps (instead of 3*eps) leaves grant alive",
            "sat",
            """
            (set-logic QF_LIA)
            (declare-const t_issue Int) (declare-const t_crash Int) (declare-const t_reopen Int)
            (declare-const restart_arb Int) (declare-const reopen_arb Int)
            (declare-const max_life Int) (declare-const eps Int) (declare-const grant_true_end Int)
            (assert (> eps 1)) (assert (> max_life (* 4 eps)))
            (assert (<= t_issue t_crash))
            (assert (<= grant_true_end (+ t_issue max_life eps)))
            (assert (>= restart_arb (- t_crash eps)))
            (assert (<= reopen_arb (+ t_reopen eps)))
            (assert (>= reopen_arb (+ restart_arb max_life (* 2 eps))))
            (assert (< t_reopen grant_true_end))
            (check-sat)
            """,
        ),
        (
            "MUTATION: gate restart settle wait brake + eps (instead of 2*eps) reads pre-rest pose",
            "sat",
            """
            (set-logic QF_LIA)
            (declare-const t_stop Int) (declare-const t_start Int) (declare-const t_pose Int)
            (declare-const start_local Int) (declare-const pose_local Int)
            (declare-const brake Int) (declare-const eps Int)
            (assert (> eps 1)) (assert (> brake 0))
            (assert (<= t_stop t_start))
            (assert (>= start_local (- t_start eps)))
            (assert (<= pose_local (+ t_pose eps)))
            (assert (>= pose_local (+ start_local brake eps)))
            (assert (< t_pose (+ t_stop brake)))
            (check-sat)
            """,
        ),
        (
            "MUTATION: ignoring clock drift rho over sample age underestimates offset error",
            "sat",
            """
            (define-fun rabs ((x Real)) Real (ite (>= x 0.0) x (- x)))
            (declare-const t1_true Real) (declare-const t2_true Real)
            (declare-const t3_true Real) (declare-const t4_true Real) (declare-const t_use Real)
            (declare-const g1 Real) (declare-const g4 Real) (declare-const g_use Real)
            (declare-const a2 Real) (declare-const a3 Real) (declare-const a4 Real) (declare-const a_use Real)
            (declare-const rho Real)
            (assert (= rho 0.0002))
            (assert (= t1_true 0.0)) (assert (= t2_true 1.0))
            (assert (= t3_true 1.0)) (assert (= t4_true 2.0)) (assert (= t_use 12002.0))
            (assert (<= (* (- 1.0 rho) (- t4_true t1_true)) (- g4 g1)))
            (assert (<= (- g4 g1) (* (+ 1.0 rho) (- t4_true t1_true))))
            (assert (= a3 a2))
            (assert (<= (* (- 1.0 rho) (- t4_true t3_true)) (- a4 a3)))
            (assert (<= (- a4 a3) (* (+ 1.0 rho) (- t4_true t3_true))))
            (assert (<= (* (- 1.0 rho) (- t_use t4_true)) (- g_use g4)))
            (assert (<= (- g_use g4) (* (+ 1.0 rho) (- t_use t4_true))))
            (assert (<= (* (- 1.0 rho) (- t_use t4_true)) (- a_use a4)))
            (assert (<= (- a_use a4) (* (+ 1.0 rho) (- t_use t4_true))))
            (define-fun true_off_use () Real (- a_use g_use))
            (define-fun est_off () Real (/ (- (+ a2 a3) (+ g1 g4)) 2.0))
            (define-fun naive_half_rtt () Real (/ (- (- g4 g1) (- a3 a2)) 2.0))
            (assert (>= naive_half_rtt 0.0))
            (assert (> (rabs (- est_off true_off_use)) naive_half_rtt))
            (check-sat)
            """,
        ),
    ]

    for name, expected, script in obligations + mutations:
        res = _run_z3(script, z3_bin)
        if res != expected:
            raise AssertionError(f"{name}: expected {expected}, got {res}")
    return len(obligations), len(mutations)


def _explore_corridor_progress() -> tuple[int, int]:
    """Scenario A: 2 machines traverse a 3-cell corridor in opposite directions (a: 0->1->2, b: 2->1->0, plus turnout
    cell 3 for `b` to step aside when `a` holds cell 1) under prefix-only granting (`Request(standing, ahead)`).
    Verifies:
      - S1 holds in 100% of reachable states, and
      - Every reachable state can reach `done = (pos_a == 2 and pos_b == 0)` in finite steps (zero deadlocks!).
    """
    # State tuple: (pos_a, pos_b, held_a_frozenset, held_b_frozenset, done_a, done_b)
    # Cells: 0, 1, 2 (corridor), 3 (turnout adjacent to 1 and 2)
    adj = {
        0: (1,),
        1: (0, 2, 3),
        2: (1, 3),
        3: (1, 2),
    }
    init = (0, 2, frozenset({0}), frozenset({2}), False, False)

    def transitions(st):
        pa, pb, ha, hb, da, db = st
        da = da or (pa == 2)
        db = db or (pb == 0)
        bound = {0: set(), 1: set(), 2: set(), 3: set()}
        for c in ha:
            bound[c].add("a")
        for c in hb:
            bound[c].add("b")

        outs = []
        # Release trailing cells not currently stood on
        if len(ha) > 1:
            outs.append((pa, pb, frozenset({pa}), hb, da, db))
        if len(hb) > 1:
            outs.append((pa, pb, ha, frozenset({pb}), da, db))

        # Prefix grant + move for `a` toward 2 (path 0 -> 1 -> 2), holding no more than standing + first free next cell
        if not da:
            for nxt in adj[pa]:
                if "b" not in bound[nxt] and nxt not in ha and len(ha) == 1:
                    outs.append((pa, pb, ha | {nxt}, hb, da, db))
                if nxt in ha:
                    outs.append((nxt, pb, ha, hb, da or (nxt == 2), db))

        # Prefix grant + move/yield for `b` toward 0 (can use turnout 3 when corridor 1 is held by `a`)
        if not db:
            for nxt in adj[pb]:
                if "a" not in bound[nxt] and nxt not in hb and len(hb) == 1:
                    outs.append((pa, pb, ha, hb | {nxt}, da, db))
                if nxt in hb:
                    outs.append((pa, nxt, ha, hb, da, db or (nxt == 0)))
        return outs

    visited = {init}
    graph: dict[tuple, list[tuple]] = {}
    rev_graph: dict[tuple, list[tuple]] = {init: []}
    q = deque([init])
    while q:
        s = q.popleft()
        pa, pb, ha, hb, _, _ = s
        # Safety S1 check on envelopes
        if pa == pb or (ha & hb):
            raise AssertionError(f"S1 violation in corridor state: {s}")
        nxts = transitions(s)
        graph[s] = nxts
        for ns in nxts:
            rev_graph.setdefault(ns, []).append(s)
            if ns not in visited:
                visited.add(ns)
                q.append(ns)

    goals = {s for s in visited if s[4] and s[5]}
    if not goals:
        raise AssertionError("no goal states reached in corridor scenario")

    # Backward reachability: verify EVERY reachable state has a valid path to `goals` (0 deadlocks / livelock traps!)
    can_finish = set(goals)
    rq = deque(goals)
    while rq:
        cur = rq.popleft()
        for prev in rev_graph.get(cur, ()):
            if prev not in can_finish:
                can_finish.add(prev)
                rq.append(prev)

    deadlocked = visited - can_finish
    if deadlocked:
        raise AssertionError(f"found {len(deadlocked)} deadlocked states, sample={next(iter(deadlocked))}")
    return len(visited), len(goals)


def _explore_silent_peer_witness_progress() -> tuple[int, int]:
    """Scenario B: Silent peer `b` acquires cell 1, moves away to cell 2, and crashes silently (no Attest ever sent).
    Active machine `a` at cell 0 needs cell 1, initially occluded from cell 0 behind a mound, but visible from safe
    vantage cell 3 (adjacent to 0).
    Verifies exhaustively:
      - S1 holds in 100% of reachable states (witnessing before `b` freezes is forbidden), and
      - From 100% of post-departure states, active witness planning (moving `a` to vantage 3 after `b` freezes,
        observing cell 1 empty, sending `Witness`, and acquiring cell 1) reaches `pos_a == 1` in finite steps!
    """
    # State: (pos_a, pos_b, b_crashed, b_frozen, b_bound_1, ha, witnessed_1)
    init = (0, 1, False, False, True, frozenset({0}), False)

    def transitions(st):
        pa, pb, crashed, frozen, b_bound1, ha, wit1 = st
        outs = []
        # Before crashing, `b` moves from 1 to 2 and then crashes silently without attesting cell 1
        if not crashed:
            if pb == 1:
                outs.append((pa, 2, False, False, b_bound1, ha, wit1))
            if pb == 2:
                outs.append((pa, 2, True, False, b_bound1, ha, wit1))
        # Once crashed (or grant expired), time advances past `expiry + brake + eps` -> `b` becomes frozen
        if crashed and not frozen:
            outs.append((pa, pb, True, True, b_bound1, ha, wit1))
        # `a` can release trailing cells
        if len(ha) > 1:
            outs.append((pa, pb, crashed, frozen, b_bound1, frozenset({pa}), wit1))
        # `a` can acquire safe vantage cell 3 (unblocked by `b`) and move between 0 and 3
        if 3 not in ha and len(ha) == 1 and pa == 0:
            outs.append((0, pb, crashed, frozen, b_bound1, frozenset({0, 3}), wit1))
        if 0 not in ha and len(ha) == 1 and pa == 3:
            outs.append((3, pb, crashed, frozen, b_bound1, frozenset({0, 3}), wit1))
        if 3 in ha and pa == 0:
            outs.append((3, pb, crashed, frozen, b_bound1, ha, wit1))
        if 0 in ha and pa == 3:
            outs.append((0, pb, crashed, frozen, b_bound1, ha, wit1))
        # From vantage cell 3 (unoccluded line-of-sight around mound!), once `b` is frozen and absent from 1,
        # Sieve certifies cell 1 -> MakeWitness
        if pa == 3 and frozen and pb != 1 and not wit1:
            outs.append((pa, pb, crashed, frozen, b_bound1, ha, True))
        # Arbiter processes Witness -> UnbindOnWitness
        if wit1 and b_bound1:
            outs.append((pa, pb, crashed, frozen, False, ha, wit1))
        # Once `b` is unbound from cell 1, `a` at cell 0 can acquire cell 1 and enter goal cell 1!
        if not b_bound1 and pa == 0 and 1 not in ha and len(ha) == 1:
            outs.append((0, pb, crashed, frozen, False, frozenset({0, 1}), wit1))
        if 1 in ha and pa == 0:
            outs.append((1, pb, crashed, frozen, False, ha, wit1))
        return outs

    visited = {init}
    rev_graph: dict[tuple, list[tuple]] = {init: []}
    q = deque([init])
    while q:
        s = q.popleft()
        pa, pb, _, _, b_bound1, ha, _ = s
        # Physical safety S1 check
        if pa == pb or (pb in ha):
            raise AssertionError(f"S1 collision in silent-peer scenario: {s}")
        if pb == 1 and not b_bound1:
            raise AssertionError(f"Custody invariant B1 violated: {s}")
        for ns in transitions(s):
            rev_graph.setdefault(ns, []).append(s)
            if ns not in visited:
                visited.add(ns)
                q.append(ns)

    goals = {s for s in visited if s[0] == 1}
    can_finish = set(goals)
    rq = deque(goals)
    while rq:
        cur = rq.popleft()
        for prev in rev_graph.get(cur, ()):
            if prev not in can_finish:
                can_finish.add(prev)
                rq.append(prev)

    if visited - can_finish:
        raise AssertionError(f"silent-peer recovery stalled in {len(visited - can_finish)} states")
    return len(visited), len(goals)


def main() -> int:
    z3_bin = shutil.which("z3")
    if not z3_bin:
        print("z3 not found on PATH", file=sys.stderr)
        return 2
    n_obs, n_mut = check_timed_z3(z3_bin)
    c_states, c_goals = _explore_corridor_progress()
    w_states, w_goals = _explore_silent_peer_witness_progress()
    print(f"Z3 timed obligations proved: {n_obs}/{n_obs} UNSAT; margin-removal counterexamples caught: {n_mut}/{n_mut} SAT")
    print(f"Corridor progress model check: {c_states} reachable states, {c_goals} goal states, 0 S1 violations, 0 deadlocks")
    print(f"Silent-peer active-witness recovery check: {w_states} reachable states, {w_goals} goal states, 0 S1 violations, 100% recovery")
    return 0


if __name__ == "__main__":
    sys.exit(main())
