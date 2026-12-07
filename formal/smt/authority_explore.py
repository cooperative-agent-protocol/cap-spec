#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 CAP Authors
"""Run the proved model on small instances: the same action table, executed instead of proved.

``authority_inductive.py`` proves, for any number of machines, cells and grants, that the invariant is inductive.
An inductive invariant says nothing about which states can actually be reached, and "the invariant is no longer
inductive" (its check of each rule) does not say that two machines can actually meet. This script reads the very
same guards and updates (the SMT-LIB text; nothing is written twice), compiles them to Python over a finite instance
and explores it breadth-first:

  1. the model as proved: the number of reachable states, the actions that fire, and every conjunct of the invariant
     evaluated on every reachable state (a check of the proof's encoding against an execution);
  2. with one rule removed at a time: the shortest run that ends with two incompatible stopping envelopes in one cell
     (S1 broken), if the instance has one within the search limit.

  python3 authority_explore.py                          # 2 machines, 1 cell, 2 grant identifiers
  python3 authority_explore.py --machines 3 --ids 2 --limit 400000
"""
from __future__ import annotations

import argparse
import itertools
import re
import sys
import time
from collections import deque

import authority_inductive as model

REL = model.REL
GUARDS = ["open", "closed"]
PARAM_NAMES = {"M": ["m0", "m1"], "C": ["c0"], "I": ["i0"]}


def parse(text: str):
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    pos = 0

    def rd():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if tok != "(":
            return tok
        out = []
        while tokens[pos] != ")":
            out.append(rd())
        pos += 1
        return out

    tree = rd()
    assert pos == len(tokens), text
    return tree


class Instance:
    def __init__(self, n_m: int, n_c: int, n_i: int):
        self.n = {"M": n_m, "C": n_c, "I": n_i}
        self.size = {r: 1 for r in REL}
        for r, sorts in REL.items():
            for s in sorts:
                self.size[r] *= self.n[s]
        self.off, at = {}, 0
        for r in REL:
            self.off[r] = at
            at += self.size[r]
        self.guard_off = at
        self.env = {"NM": n_m, "NC": n_c, "NI": n_i}

    # ---- SMT-LIB term -> Python expression over the packed state S and the guard G ---------------------------
    def idx(self, sorts: str, args: list[str]) -> str:
        e = args[0]
        for s, a in zip(sorts[1:], args[1:]):
            e = f"({e}*{self.n[s]}+{a})"
        return e

    def tr(self, t) -> str:
        if isinstance(t, str):
            if t in ("true", "false"):
                return t.capitalize()
            if t == "guard":
                return "G"
            if t in GUARDS:
                return str(GUARDS.index(t))
            return "v_" + t
        head = t[0]
        if head == "and":
            return "(" + " and ".join(self.tr(x) for x in t[1:]) + ")" if len(t) > 1 else "True"
        if head == "or":
            return "(" + " or ".join(self.tr(x) for x in t[1:]) + ")" if len(t) > 1 else "False"
        if head == "not":
            return f"(not {self.tr(t[1])})"
        if head == "=>":
            return f"((not {self.tr(t[1])}) or {self.tr(t[2])})"
        if head == "=":
            return f"({self.tr(t[1])} == {self.tr(t[2])})"
        if head == "forall":
            gens = " ".join(f"for v_{v} in range({self.n[s]})" for v, s in t[1])
            return f"all({self.tr(t[2])} {gens})"
        if head in REL:
            args = [self.tr(x) for x in t[1:]]
            return f"((S >> ({self.off[head]}+{self.idx(REL[head], args)})) & 1)"
        raise ValueError(head)

    def fn(self, text: str, params: list[str]):
        src = f"lambda S, G{''.join(', v_' + p for p in params)}: {self.tr(parse(text))}"
        return eval(src, dict(self.env))  # noqa: S307 - the text is this repository's own action table

    # ---- actions ---------------------------------------------------------------------------------------------
    def compile_actions(self, mut: str = ""):
        out = []
        for name, act in model.actions(mut).items():
            seen = {"M": 0, "C": 0, "I": 0}
            params, doms = [], []
            for s in act["params"]:
                params.append(PARAM_NAMES[s][seen[s]])
                doms.append(range(self.n[s]))
                seen[s] += 1
            guard = self.fn("(and " + " ".join(act["guard"]) + ")", params)
            upd = []
            for r, body in act.get("upd", {}).items():
                sorts = REL[r]
                vars_ = model.bound_vars(sorts)[1].split()
                f = self.fn(body, params + vars_)
                tuples = list(itertools.product(*(range(self.n[s]) for s in sorts)))
                mask = ((1 << self.size[r]) - 1) << self.off[r]
                upd.append((f, tuples, self.off[r], mask))
            g2 = GUARDS.index(act["guard2"]) if "guard2" in act else None
            out.append((name.split(":")[0], guard, upd, g2, list(itertools.product(*doms))))
        return out

    def successors(self, state: int, acts):
        S, G = state & ((1 << self.guard_off) - 1), state >> self.guard_off
        for k, (name, guard, upd, g2, insts) in enumerate(acts):
            for p in insts:
                if not guard(S, G, *p):
                    continue
                S2 = S
                for f, tuples, off, mask in upd:
                    bits = 0
                    for j, t in enumerate(tuples):
                        if f(S, G, *p, *t):
                            bits |= 1 << j
                    S2 = (S2 & ~mask) | (bits << off)
                yield k, p, S2 | ((G if g2 is None else g2) << self.guard_off)

    def initial(self):
        """The site's table: every two different machines are incompatible in every cell (Join and Part change it
        from there). occ: any set with S1; body: any subset of occ; bound: any superset of occ; everything else
        empty; open."""
        n_mc = self.size["occ"]
        table = 0
        for a, b, c in itertools.product(range(self.n["M"]), range(self.n["M"]), range(self.n["C"])):
            if a != b:
                table |= 1 << ((a * self.n["M"] + b) * self.n["C"] + c)
        table <<= self.off["inc"]
        for occ in range(1 << n_mc):
            cells = {}
            for j in range(n_mc):
                if occ >> j & 1:
                    cells.setdefault(j % self.n["C"], []).append(j // self.n["C"])
            if any(len(v) > 1 for v in cells.values()):
                continue
            for bound in range(1 << n_mc):
                if bound & occ != occ:
                    continue
                for body in range(1 << n_mc):
                    if body & occ == body:
                        yield ((occ << self.off["occ"]) | (bound << self.off["bound"])
                               | (body << self.off["body"]) | table)

    def describe(self, state: int) -> str:
        S, G = state & ((1 << self.guard_off) - 1), state >> self.guard_off
        parts = []
        for r, sorts in REL.items():
            tuples = list(itertools.product(*(range(self.n[s]) for s in sorts)))
            on = [t for j, t in enumerate(tuples) if S >> (self.off[r] + j) & 1]
            if on:
                parts.append(r + "{" + " ".join("".join(f"{s.lower()}{v}" for s, v in zip(sorts, t)) for t in on) + "}")
        return f"[{GUARDS[G]}] " + " ".join(parts)


def explore(inst: Instance, mut: str, limit: int, want_s1_break: bool):
    acts = inst.compile_actions(mut)
    invs = {name: inst.fn(f, []) for name, f in model.inv("").items()}
    s1 = next(f for name, f in invs.items() if name.startswith("S1"))
    parent: dict[int, tuple[int, int, tuple] | None] = {}
    queue = deque()
    for s in inst.initial():
        parent[s] = None
        queue.append(s)
    fired, broken = set(), {}
    mask = (1 << inst.guard_off) - 1
    while queue:
        s = queue.popleft()
        S, G = s & mask, s >> inst.guard_off
        if want_s1_break:
            if not s1(S, G):
                return dict(states=len(parent), trace=trace(inst, parent, s, acts), exhausted=False)
        else:
            for name, f in invs.items():
                if not f(S, G) and name not in broken:
                    broken[name] = trace(inst, parent, s, acts)
        if len(parent) >= limit:
            continue
        for k, p, s2 in inst.successors(s, acts):
            fired.add(acts[k][0])
            if s2 not in parent:
                parent[s2] = (s, k, p)
                queue.append(s2)
    return dict(states=len(parent), fired=fired, broken=broken, exhausted=len(parent) < limit,
                all_actions=[a[0] for a in acts], trace=None)


def trace(inst: Instance, parent, s: int, acts) -> list[str]:
    steps = []
    while parent[s] is not None:
        prev, k, p = parent[s]
        name = acts[k][0].split("(")[0]
        steps.append(f"{name}({', '.join(map(str, p))})  ->  {inst.describe(s)}")
        s = prev
    steps.append("start  " + inst.describe(s))
    return steps[::-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--machines", type=int, default=2)
    ap.add_argument("--cells", type=int, default=1)
    ap.add_argument("--ids", type=int, default=2)
    ap.add_argument("--limit", type=int, default=600000, help="stop opening new states after this many")
    ap.add_argument("--no-mutations", action="store_true")
    ap.add_argument("--traces", action="store_true", help="print the shortest run to each collision")
    args = ap.parse_args()
    inst = Instance(args.machines, args.cells, args.ids)
    print(f"instance: {args.machines} machines (every two incompatible at the start), {args.cells} cell(s), "
          f"{args.ids} grant ids")

    t0 = time.time()
    res = explore(inst, "", args.limit, want_s1_break=False)
    never = [a for a in res["all_actions"] if a not in res["fired"]]
    print(f"model as proved: {res['states']} reachable states"
          f"{'' if res['exhausted'] else ' (search limit reached: not all of them)'}, "
          f"{len(res['fired'])} of {len(res['all_actions'])} actions fire"
          f"{'' if not never else ' (never: ' + ', '.join(never) + ')'}, "
          f"invariant conjuncts broken on a reachable state: {len(res['broken'])}  ({time.time() - t0:.0f} s)", flush=True)
    for name, tr in res["broken"].items():
        print("   BROKEN:", name)
        for line in tr:
            print("      ", line)
    ok = not res["broken"]

    if not args.no_mutations:
        print("with one rule removed, the shortest run to two incompatible envelopes in one cell:")
        for mut in model.MUTATIONS:
            t1 = time.time()
            r = explore(inst, mut, args.limit, want_s1_break=True)
            if r["trace"]:
                print(f"   {mut:<62} collision in {len(r['trace']) - 1} steps  ({time.time() - t1:.0f} s)", flush=True)
                if args.traces:
                    for line in r["trace"]:
                        print("         ", line)
            else:
                how = "none in this instance" if r["exhausted"] else f"none within {r['states']} states"
                print(f"   {mut:<62} no collision: {how}  ({time.time() - t1:.0f} s)", flush=True)
    print(f"({time.time() - t0:.0f} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
