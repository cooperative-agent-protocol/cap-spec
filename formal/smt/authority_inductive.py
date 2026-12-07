#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 CAP Authors
"""Leased, custodial authority over cells of space: an inductive invariant for ANY number of machines, cells and grants.

The authority kernel of RFC-0004 (../../rfcs/RFC-0004-authority-kernel.md). Its executable form is the arbiter and the
gate of the reference SDK (cap-reference: python/cap_sdk/authority/kernel.py), whose steps are checked to be steps of
this model (python/tests/authority/check_refinement.py there).

What is modelled
----------------
The workspace is a set of cells C (any partition: grid squares, polygons, the atoms of overlapping zones). For a
machine m and a cell c,

  occ(m, c)   m's *stopping envelope* touches c: the cells that m's body touches now or will touch before it
              stands still if it brakes now (its actuation delay included). This is a fact about the machine,
              not the machine's estimate of it: the gate, which knows its own position only up to an error,
              keeps the envelope inside what it is authorised for by allowing for that error. Braking never
              enlarges the envelope.
  body(m, c)  m's *body* touches c. This is all a sensor can see: the part of the envelope a braking machine has
              not swept yet is invisible. body is inside occ. A sensor's "no body of m in c" has to be true of
              the body itself, with the sensor's own error allowed for.
  rest(m, c)  the brake time has passed since m last held valid authority for c. By then the gate has brought
              every motion that reaches into c to a stop, so in c the envelope is no more than the body.

Physical safety, on envelopes and not on reference points:

  S1  two machines that are incompatible in a cell never have their stopping envelopes in that cell together.

Which machines are incompatible in which cell is the site's table, `inc` (symmetric, irreflexive). Machines that work
on one another - a loader and the carrier it loads, in the cells of the loading place - are made compatible there for
the time of that work (Join) and incompatible again afterwards (Part). Join may happen at any time: it asks less of
the kernel. Part happens only while the site is open and at most one of the two is bound in the cell, so that nothing
the kernel has already allowed becomes a violation. What two compatible machines do in a joint cell is not the
kernel's to keep safe: that is the work's own hand-shake.

Each machine has a trusted gate between its planner (a language model: untrusted) and its drives. The gate lets the
envelope grow into a cell only under a usable grant for that cell (Expand); it may leave a cell at any time
(Retreat); and it keeps what it stands on when its grants lapse - the space under a stopped machine cannot be
revoked. The arbiter keeps ONE relation,

  bound(m, c)   m may occupy c, or may still be authorised for it,

and follows one rule, tighten before loosen: (m, c) enters `bound` before any authority for it leaves the arbiter,
and only while no machine incompatible with m is bound in c; (m, c) leaves `bound` only on evidence that m neither
occupies c nor can still be authorised for it. The evidence is one of

  Attest     m's gate signs that its envelope is outside c and that it has dropped every grant for c (and will
             discard those issued before this statement). No sensing is involved.
  Witness    a sensor - any gate's, the site's own, a person's eyes - sees m's body outside c after m's authority
             for c has lapsed and the brake time has passed. From then on m's gate cannot move it into c, and
             nothing m still has to sweep reaches into c, so the statement stays true until the arbiter authorises
             (m, c) again: witnesses are monotone. One look, by anyone, at any time after the brake time is enough;
             it may arrive late, twice or out of order, and may be merged from several observers. The arbiter only
             has to refuse a witness that is older than a grant it has issued since. A silent machine's cells are
             thus cleared by whoever sees them, with no sensor at the Site and no person required. Seeing free
             space in front of a machine that is still braking is NOT enough: the proof needs the brake time (the
             rules "... before the machine has come to rest").

An arbiter that has lost its journal knows nothing of what it issued. It closes the site (Restart: nothing is
granted) and binds every machine again to the cells it may be in (Bind: what its gate says it stands on, or every
cell for a machine that does not answer). The site opens again (Reopen) once no earlier grant is valid any more and
every occupied cell is bound; nobody has to leave anything. What was bound for a machine that stays silent is cleared
by witnesses: sight alone brings the site back.

That is the whole kernel: one relation at the arbiter, one kind of grant, two kinds of evidence. Who gets which cell
first, who gives way to whom and what machines promise one another are policy above it: they decide which requests
are made and in which order they are answered, and can make nothing unsafe.

What is proved
--------------
A transition system over uninterpreted sorts (machines M, cells C, grant identifiers I) and relations; an invariant
of universally quantified conjuncts (S1 among them) is shown inductive with Z3: Init => Inv, and Inv /\\ A => Inv'
for every action A. Each obligation is in the Bernays-Schoenfinkel class (decidable). Nothing is bounded. The
actions do not look at who asked for anything: any request or release made by any planner, lost,
duplicated, delayed or reordered messages, a silent machine, a restarted arbiter are all behaviours of the system.

The model allows more than an implementation needs, on purpose: it does not say who receives what, how much time
passes, or which machines are on the roster (a grant identifier may be used again, a machine may be presumed while
the site is open, the brake time may be over as soon as the envelope is no more than the body). The invariant holds
for all of that, so it holds for any implementation whose steps are among these. That an implementation's steps
ARE among these - with clocks, a roster and messages - is what the reference SDK's check_refinement.py checks.

Then one rule at a time is removed and the invariant is reported as no longer inductive (a check of the encoding).

  python3 authority_inductive.py            # needs z3 on the PATH
  python3 authority_inductive.py --dump DIR # also write the SMT-LIB files
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# relation -> sorts of its arguments
REL = {
    "occ": "MC",        # the stopping envelope of m touches c                       (the world)
    "body": "MC",       # the body of m touches c: what a sensor can see              (the world)
    "rest": "MC",       # the brake time has passed since m's last valid authority for c (the world, time)
    "usable": "MCI",    # m's gate holds grant i for c and would act on it           (gate)
    "inflight": "MCI",  # grant i for (m, c) is on its way and would be accepted     (network)
    "valid": "MCI",     # grant i is within its validity in real time                (the world)
    "bound": "MC",      # the arbiter's upper bound on where m may be or may go      (arbiter)
    "att": "MC",        # an attestation of m's gate about c is on its way           (network)
    "wit": "MC",        # a witness "m is not in c", made after m had come to rest for c, exists (network)
    "newer": "MC",      # the arbiter has authorised (m, c) since any witness it could still receive (arbiter)
    "inc": "MMC",       # the two machines are incompatible in c: the site's table           (arbiter)
}
VARS = {"M": "x", "C": "w", "I": "y"}


def decls() -> str:
    out = ["(set-logic UF)", "(declare-sort M 0)", "(declare-sort C 0)", "(declare-sort I 0)",
           "(declare-datatypes ((G 0)) (((open) (closed))))"]
    for s in ("", "2"):
        for r, sorts in REL.items():
            out.append(f"(declare-fun {r}{s} ({' '.join(sorts)}) Bool)")
        out.append(f"(declare-const guard{s} G)")
    return "\n".join(out)


def inv(s: str) -> dict[str, str]:
    """The invariant's conjuncts over the state with suffix ``s`` ("" before the step, "2" after)."""
    g = f"guard{s}"

    def may(m: str, i: str) -> str:  # grant i can still let m's envelope into c
        return f"(and (valid{s} {m} c {i}) (or (usable{s} {m} c {i}) (inflight{s} {m} c {i})))"

    return {
        "I1 a usable grant is valid":
            f"(forall ((m M) (c C) (i I)) (=> (usable{s} m c i) (valid{s} m c i)))",
        "B1 an occupied cell is bound":
            f"(=> (= {g} open) (forall ((m M) (c C)) (=> (occ{s} m c) (bound{s} m c))))",
        "B2 a cell that can still be entered is bound":
            f"(=> (= {g} open) (forall ((m M) (c C) (i I)) (=> {may('m', 'i')} (bound{s} m c))))",
        "S1 no two incompatible envelopes in a cell":
            f"(forall ((a M) (b M) (c C)) (=> (inc{s} a b c) (not (and (occ{s} a c) (occ{s} b c)))))",
        "E1 may enter => the incompatible ones are out":
            f"(forall ((a M) (b M) (c C) (i I)) (=> (and (inc{s} a b c) {may('a', 'i')}) (not (occ{s} b c))))",
        "E2 exclusive authority":
            f"(forall ((a M) (b M) (c C) (i I) (j I)) (not (and (inc{s} a b c) {may('a', 'i')} {may('b', 'j')})))",
        "AT an attestation in flight is true":
            f"(forall ((m M) (c C) (i I)) (=> (att{s} m c) (and (not (occ{s} m c)) (not (usable{s} m c i)) "
            f"(not (inflight{s} m c i)))))",
        "WT a witness the arbiter would accept is still true":
            f"(forall ((m M) (c C) (i I)) (=> (and (wit{s} m c) (not (newer{s} m c))) "
            f"(and (not (occ{s} m c)) (not {may('m', 'i')}))))",
        "BO the body is inside the envelope":
            f"(forall ((m M) (c C)) (=> (body{s} m c) (occ{s} m c)))",
        "RS at rest: no valid grant, and the envelope is no more than the body":
            f"(forall ((m M) (c C) (i I)) (=> (rest{s} m c) (and (not (valid{s} m c i)) "
            f"(=> (occ{s} m c) (body{s} m c)))))",
        "T1 no machine is incompatible with itself":
            f"(forall ((a M) (c C)) (not (inc{s} a a c)))",
        "T2 incompatibility is mutual":
            f"(forall ((a M) (b M) (c C)) (=> (inc{s} a b c) (inc{s} b a c)))",
    }


AT = "(and (= x m0) (= w c0))"                    # the machine and the cell of the step
THE = "(and (= x m0) (= w c0) (= y i0))"          # ... and the grant
NO_INC_BOUND = "(forall ((a M)) (=> (inc m0 a c0) (not (bound a c0))))"
# the two machines of the step, in its cell (a relation over two machines: x and x1)
PAIR = "(and (= w c0) (or (and (= x m0) (= x1 m1)) (and (= x m1) (= x1 m0))))"


def void_own(rel: str) -> str:                    # the gate of m0 drops everything it has for c0
    return f"(and ({rel} x w y) (not {AT}))"


def actions(mut: str = "") -> dict[str, dict]:
    """name -> params (constants), guard (conjuncts), upd (relation -> definition over x, w[, y]), guard2.
    ``mut`` removes one rule (see MUTATIONS)."""
    a: dict[str, dict] = {}
    doa = mut != "a grant issued while an attestation is in flight is accepted"

    # ---- arbiter: grant -------------------------------------------------------------------------------------
    a["Grant(m, c, i): bind, then send authority"] = dict(
        params="MCI", guard=["(= guard open)"]
        + ([] if mut == "grant while an incompatible machine is bound" else [NO_INC_BOUND]),
        upd={"bound": f"(or (bound x w) {AT})", "newer": f"(or (newer x w) {AT})",
             "rest": f"(and (rest x w) (not {AT}))",
             "valid": f"(or (valid x w y) (and {THE} {'(not (att m0 c0))' if doa else 'true'}))",
             "inflight": f"(or (inflight x w y) (and {THE} {'(not (att m0 c0))' if doa else 'true'}))"})
    # ---- network and gate -----------------------------------------------------------------------------------
    # A delivery does not take the grant out of the network: a copy may arrive again (duplication), until Lose.
    a["Receive(m, c, i): a grant arrives"] = dict(
        params="MCI", guard=["(inflight m0 c0 i0)"],
        upd={"usable": f"(or (usable x w y) (and {THE} (valid m0 c0 i0)))"})
    a["Lose(m, c, i): a grant in flight is lost"] = dict(
        params="MCI", guard=["(inflight m0 c0 i0)"], upd={"inflight": f"(and (inflight x w y) (not {THE}))"})
    a["Forget(m, c, i): the gate drops a grant"] = dict(
        params="MCI", guard=["(usable m0 c0 i0)"], upd={"usable": f"(and (usable x w y) (not {THE}))"})
    # ---- the world ------------------------------------------------------------------------------------------
    a["Expand(m, c, i): the envelope grows into a cell, under a grant"] = dict(
        params="MCI", guard=[] if mut == "the envelope grows without a grant (A1)" else ["(usable m0 c0 i0)"],
        upd={"occ": f"(or (occ x w) {AT})"})
    a["Retreat(m, c): the envelope leaves a cell, and the body with it"] = dict(
        params="MC", guard=["(occ m0 c0)"],
        upd={"occ": f"(and (occ x w) (not {AT}))", "body": f"(and (body x w) (not {AT}))"})
    a["Move(m, c): the body moves into a cell of its envelope"] = dict(
        params="MC", guard=["(occ m0 c0)"], upd={"body": f"(or (body x w) {AT})"})
    a["BodyLeave(m, c): the body leaves a cell that the envelope still reaches"] = dict(
        params="MC", guard=["(body m0 c0)", "(not (rest m0 c0))"], upd={"body": f"(and (body x w) (not {AT}))"})
    # A3 (time): once the brake time has passed since m's last valid authority for c, whatever of m's envelope is
    # still in c is its body. The flag can only be raised in such a state, and a new grant lowers it.
    a["Settle(m, c): the brake time has passed since the last valid authority"] = dict(
        params="MC", guard=["(forall ((j I)) (not (valid m0 c0 j)))", "(=> (occ m0 c0) (body m0 c0))"],
        upd={"rest": f"(or (rest x w) {AT})"})
    a["RealLapse(m, c, i): a grant's validity ends"] = dict(
        params="MCI", guard=["(valid m0 c0 i0)"]
        + ([] if mut == "the gate's view outlasts the validity (A4)" else ["(not (usable m0 c0 i0))"]),
        upd={"valid": f"(and (valid x w y) (not {THE}))"})
    # ---- evidence 1: the gate's own statement ------------------------------------------------------------------
    keep = mut == "attest without dropping one's own authority"
    a["Attest(m, c): the gate signs that it is out and holds nothing"] = dict(
        params="MC", guard=[] if mut == "attest while the envelope is in the cell" else ["(not (occ m0 c0))"],
        upd={"att": f"(or (att x w) {AT})"} | ({} if keep else {
            "usable": void_own("usable"), "inflight": void_own("inflight")}))
    # Acting on an attestation does not take it out of the network: a copy may arrive again, until LoseAtt.
    a["ArbRelease(m, c): the arbiter acts on an attestation"] = dict(
        params="MC", guard=["(att m0 c0)"], upd={"bound": f"(and (bound x w) (not {AT}))"})
    a["LoseAtt(m, c): an attestation is lost"] = dict(
        params="MC", guard=["(att m0 c0)"], upd={"att": f"(and (att x w) (not {AT}))"})
    # ---- evidence 2: one look by anyone, after the machine has come to rest -----------------------------------
    # Once m's authority for c has lapsed and the brake time has passed, its gate cannot move it into c and nothing
    # it still has to sweep reaches into c, so "m is not in c" stays true until the arbiter authorises (m, c) again.
    # Witnesses are therefore monotone: they may be delayed, duplicated, reordered and merged from several
    # observers; the arbiter only has to reject those older than its own newer grant. This is the only place where
    # a position is read, and the reader may be any sensor (assumption A2: what it reports of the body is true).
    seen = [] if mut == "a witness that is wrong (A2)" else ["(not (body m0 c0))"]
    if mut == "a witness taken before the machine has come to rest":
        seen.append("(forall ((j I)) (not (valid m0 c0 j)))")    # lapsed, but it may still be braking into the cell
    elif mut == "a witness taken while the machine's authority can still be valid":
        seen.append("(=> (occ m0 c0) (body m0 c0))")             # it stands still, but may be let in again
    else:
        seen.append("(rest m0 c0)")
    a["MakeWitness(m, c): a sensor sees no body of m in c, after m has come to rest for c"] = dict(
        params="MC", guard=seen,
        upd={"wit": f"(or (wit x w) {AT})", "newer": f"(and (newer x w) (not {AT}))"})
    a["UnbindOnWitness(m, c): the arbiter acts on a witness"] = dict(
        params="MC", guard=["(wit m0 c0)"]
        + ([] if mut == "a witness older than a later grant is accepted" else ["(not (newer m0 c0))"]),
        upd={"bound": f"(and (bound x w) (not {AT}))"})
    a["LoseWit(m, c): a witness is lost"] = dict(
        params="MC", guard=["(wit m0 c0)"], upd={"wit": f"(and (wit x w) (not {AT}))"})
    # ---- the site's table of who may share a cell -------------------------------------------------------------
    # Two machines that work on one another in a cell are made compatible there (the invariant asks less: always
    # allowed), and incompatible again only when nothing the kernel has allowed could then be a violation: the site
    # is open (so every envelope and every authority that can still be used is inside `bound`) and at most one of the
    # two is bound in the cell.
    a["Join(m, n, c): two machines are made compatible in a cell"] = dict(
        params="MMC", guard=[], upd={"inc": f"(and (inc x x1 w) (not {PAIR}))"})
    a["Part(m, n, c): two machines are made incompatible in a cell"] = dict(
        params="MMC", guard=["(not (= m0 m1))"]
        + ([] if mut == "two machines are made incompatible while the site is closed" else ["(= guard open)"])
        + ([] if mut == "two machines are made incompatible in a cell both are bound in"
           else ["(not (and (bound m0 c0) (bound m1 c0)))"]),
        upd={"inc": f"(or (inc x x1 w) {PAIR})"})
    # ---- the arbiter loses its journal -------------------------------------------------------------------------
    a["Restart: the arbiter restarts without its journal"] = dict(
        params="", guard=[], upd={"bound": "false",
                                  "newer": "false" if mut == "after losing the journal, earlier witnesses are accepted"
                                  else "true"},
        guard2="closed")
    # `bound` is an upper bound, so adding to it is safe at any time: what a gate says its machine stands on, or
    # every cell for a machine that the arbiter cannot hear. Such a binding is cleared like any other, by an
    # attestation or, for a machine that stays silent, by a witness.
    a["Bind(m, c): the arbiter binds a machine to a cell it may be in"] = dict(
        params="MC", guard=[], upd={"bound": f"(or (bound x w) {AT})"})
    a["Reopen: no earlier grant is valid, and every occupied cell is bound"] = dict(
        params="", guard=["(= guard closed)"]
        + ([] if mut == "reopen while an earlier grant is still valid"
           else ["(forall ((m M) (c C) (i I)) (not (valid m c i)))"])
        + ([] if mut == "reopen before every occupied cell is bound"
           else ["(forall ((m M) (c C)) (=> (occ m c) (bound m c)))"]),
        guard2="open")
    return a


# rules without which the invariant is not inductive
MUTATIONS = [
    "grant while an incompatible machine is bound",
    "the envelope grows without a grant (A1)",
    "the gate's view outlasts the validity (A4)",
    "attest while the envelope is in the cell",
    "attest without dropping one's own authority",
    "a grant issued while an attestation is in flight is accepted",
    "a witness that is wrong (A2)",
    "a witness taken before the machine has come to rest",
    "a witness taken while the machine's authority can still be valid",
    "a witness older than a later grant is accepted",
    "after losing the journal, earlier witnesses are accepted",
    "reopen while an earlier grant is still valid",
    "reopen before every occupied cell is bound",
    "two machines are made incompatible in a cell both are bound in",
    "two machines are made incompatible while the site is closed",
]


def bound_vars(sorts: str) -> tuple[str, str]:
    """The quantified variables of a relation's definition: x, w, y by sort - and x1 for a second machine."""
    names, seen = [], {}
    for srt in sorts:
        seen[srt] = seen.get(srt, 0) + 1
        names.append(VARS[srt] if seen[srt] == 1 else f"{VARS[srt]}{seen[srt] - 1}")
    return (" ".join(f"({n} {srt})" for n, srt in zip(names, sorts)), " ".join(names))


def step(act: dict) -> str:
    out = []
    names = {"M": ["m0", "m1"], "C": ["c0"], "I": ["i0"]}
    seen = {"M": 0, "C": 0, "I": 0}
    for sort in act["params"]:
        out.append(f"(declare-const {names[sort][seen[sort]]} {sort})")
        seen[sort] += 1
    out += [f"(assert {g})" for g in act["guard"]]
    for r, sorts in REL.items():
        bound, args = bound_vars(sorts)
        body = act.get("upd", {}).get(r, f"({r} {args})")
        out.append(f"(assert (forall ({bound}) (= ({r}2 {args}) {body})))")
    out.append(f"(assert (= guard2 {act.get('guard2', 'guard')}))")
    return "\n".join(out)


def solve(text: str, z3: str, dump: Path | None = None, name: str = "") -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".smt2", delete=False) as fh:
        fh.write(text)
        path = Path(fh.name)
    if dump is not None:
        shutil.copyfile(path, dump / (name + ".smt2"))
    res = subprocess.run([z3, "-smt2", "-T:300", str(path)], capture_output=True, text=True).stdout.strip()
    path.unlink()
    return res.splitlines()[0] if res else "no answer"


def check(mut: str, z3: str, dump: Path | None, pool: ThreadPoolExecutor) -> tuple[int, list[str]]:
    """The proof obligations with rule ``mut`` removed ("" for none). Returns (#obligations, the ones not proved)."""
    pre = "\n".join(f"(assert {f})" for f in inv("").values())
    post = inv("2")
    jobs = []
    for aname, act in actions(mut).items():
        for cname, f in post.items():
            text = "\n".join([decls(), pre, step(act), f"(assert (not {f}))", "(check-sat)"])
            tag = f"{aname.split(':')[0]}__{cname.split()[0]}"
            for ch in "(), ":
                tag = tag.replace(ch, "_")
            jobs.append((aname.split(":")[0], cname, pool.submit(solve, text, z3, dump if not mut else None, tag)))
    open_ = [f"{an}  breaks  {cn}  ({fut.result()})" for an, cn, fut in jobs if fut.result() != "unsat"]
    return len(jobs), open_


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--z3", default=shutil.which("z3") or "z3")
    ap.add_argument("--dump")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--no-mutations", action="store_true")
    args = ap.parse_args()
    dump = Path(args.dump) if args.dump else None
    if dump is not None:
        dump.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # Init: every machine stands somewhere; what it stands on is bound; no two incompatible envelopes share a cell
    # (the site's table: any symmetric, irreflexive one); the body is inside the envelope; no grant, attestation or
    # witness exists; the guard is open.
    init = [decls(), "(assert (= guard open))",
            "(assert (forall ((m M) (c C)) (=> (occ m c) (bound m c))))",
            "(assert (forall ((m M) (c C)) (=> (body m c) (occ m c))))",
            "(assert (forall ((a M) (b M) (c C)) (=> (inc a b c) (not (and (occ a c) (occ b c))))))",
            "(assert (forall ((a M) (c C)) (not (inc a a c))))",
            "(assert (forall ((a M) (b M) (c C)) (=> (inc a b c) (inc b a c))))"]
    for r, sorts in REL.items():
        if r in ("occ", "bound", "body", "inc"):
            continue
        bound, argl = bound_vars(sorts)
        init.append(f"(assert (forall ({bound}) (not ({r} {argl}))))")
    bad = [c for c, f in inv("").items()
           if solve("\n".join(init + [f"(assert (not {f}))", "(check-sat)"]), args.z3) != "unsat"]
    print(f"Init => Inv: {'proved' if not bad else 'NOT proved: ' + ', '.join(bad)}", flush=True)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        # the invariant is not empty of states, and every action can happen in a state that satisfies it
        pre = "\n".join(f"(assert {f})" for f in inv("").values())
        futs = {a: pool.submit(solve, "\n".join([decls(), pre, step(act), "(check-sat)"]), args.z3)
                for a, act in actions().items()}
        dead = [a for a, fut in futs.items() if fut.result() != "sat"]
        print(f"every action is enabled in some state of Inv: {'yes' if not dead else 'NO: ' + ', '.join(dead)}",
              flush=True)

        n, open_ = check("", args.z3, dump, pool)
        print(f"Inv /\\ A => Inv': {n - len(open_)} of {n} obligations proved ({len(actions())} actions x "
              f"{len(inv(''))} conjuncts)", flush=True)
        for o in open_:
            print("   NOT PROVED:", o)
        ok = not bad and not dead and not open_

        if not args.no_mutations:
            print("with one rule removed, the invariant is no longer inductive:")
            for mut in MUTATIONS:
                _, o = check(mut, args.z3, None, pool)
                print(f"   {mut:<62} {'-> ' + o[0] if o else 'STILL INDUCTIVE (the encoding does not see this rule)'}",
                      flush=True)
                ok = ok and bool(o)
    print(f"({time.time() - t0:.0f} s)")
    print("RESULT:", "S1 holds for any number of machines, cells and grants" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
