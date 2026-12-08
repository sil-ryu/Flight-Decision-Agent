"""Week 6 - Logical agents: propositional logic.

* Syntax: symbols, ~ (not), & (and), | (or), ==> (implies), <=> (iff).
* Semantics: a model assigns true/false to every symbol; KB |= alpha iff alpha is true
  in EVERY model where KB is true (entailment).  TT-ENTAILS checks this by enumeration.
* Inference by proof: convert to CNF (eliminate <=>, ==>; push ~ inward; distribute |
  over &), then resolution refutation: add ~alpha and derive the empty clause.
* Horn / definite clauses: forward chaining (data-driven, fires rules whose premises are
  all known) and backward chaining (goal-driven) are linear-time and complete for Horn KBs.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple


# --------------------------------------------------------------------------- syntax
@dataclass(frozen=True)
class Expr:
    op: str                       # 'SYM', '~', '&', '|', '==>', '<=>'
    args: Tuple = ()
    name: str = ""

    def __str__(self):
        if self.op == "SYM":
            return self.name
        if self.op == "~":
            return "~" + _paren(self.args[0])
        return f" {self.op} ".join(_paren(a) for a in self.args)

    def __and__(self, o):
        return Expr("&", (self, o))

    def __or__(self, o):
        return Expr("|", (self, o))

    def __invert__(self):
        return Expr("~", (self,))

    def __rshift__(self, o):
        return Expr("==>", (self, o))


def _paren(e: Expr) -> str:
    return str(e) if e.op in ("SYM", "~") else f"({e})"


def Sym(name: str) -> Expr:
    return Expr("SYM", (), name)


_TOKEN = re.compile(r"\s*(<=>|==>|[~&|()]|[A-Za-z_][A-Za-z0-9_]*)")


def expr(text: str) -> Expr:
    """Parse e.g. 'B11 <=> (P12 | P21)'.  Precedence: ~ > & > | > ==> > <=>."""
    tokens = [t for t in _TOKEN.findall(text) if t.strip()]
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take(t=None):
        nonlocal pos
        tok = tokens[pos]
        if t and tok != t:
            raise SyntaxError(f"expected {t}, got {tok}")
        pos += 1
        return tok

    def parse_iff():
        left = parse_implies()
        while peek() == "<=>":
            take()
            left = Expr("<=>", (left, parse_implies()))
        return left

    def parse_implies():
        left = parse_or()
        if peek() == "==>":
            take()
            return Expr("==>", (left, parse_implies()))      # right associative
        return left

    def parse_or():
        left = parse_and()
        while peek() == "|":
            take()
            left = Expr("|", (left, parse_and()))
        return left

    def parse_and():
        left = parse_not()
        while peek() == "&":
            take()
            left = Expr("&", (left, parse_not()))
        return left

    def parse_not():
        if peek() == "~":
            take()
            return Expr("~", (parse_not(),))
        if peek() == "(":
            take("(")
            e = parse_iff()
            take(")")
            return e
        return Sym(take())

    e = parse_iff()
    if pos != len(tokens):
        raise SyntaxError(f"unexpected token {tokens[pos]}")
    return e


def symbols(e: Expr) -> Set[str]:
    if e.op == "SYM":
        return {e.name}
    out: Set[str] = set()
    for a in e.args:
        out |= symbols(a)
    return out


def pl_true(e: Expr, model: Dict[str, bool]) -> Optional[bool]:
    if e.op == "SYM":
        return model.get(e.name)
    if e.op == "~":
        v = pl_true(e.args[0], model)
        return None if v is None else not v
    a, b = pl_true(e.args[0], model), pl_true(e.args[1], model)
    if e.op == "&":
        return False if (a is False or b is False) else (None if None in (a, b) else True)
    if e.op == "|":
        return True if (a is True or b is True) else (None if None in (a, b) else False)
    if None in (a, b):
        return None
    if e.op == "==>":
        return (not a) or b
    if e.op == "<=>":
        return a == b
    raise ValueError(e.op)


def conjoin(sentences: Iterable[Expr]) -> Expr:
    sentences = list(sentences)
    out = sentences[0]
    for s in sentences[1:]:
        out = Expr("&", (out, s))
    return out


# --------------------------------------------------------------------------- model checking
def tt_entails(kb: Expr, alpha: Expr, prune: bool = True,
               order: Optional[List[str]] = None) -> Tuple[bool, int, int]:
    """Truth-table entailment (TT-CHECK-ALL).  Returns (entailed, nodes visited, models of KB).

    prune=True evaluates KB on *partial* models (three-valued pl_true) and abandons a branch
    as soon as KB is already false - the answer is identical, the enumeration much smaller.
    `order` lets the caller put symbols with known values (percepts) first."""
    syms = sorted(symbols(kb) | symbols(alpha))
    if order:
        syms = [s for s in order if s in syms] + [s for s in syms if s not in order]
    stats = {"visited": 0, "kb_models": 0}

    def check_all(i: int, model: Dict[str, bool]) -> bool:
        stats["visited"] += 1
        if prune and pl_true(kb, model) is False:
            return True                               # KB false here: alpha need not hold
        if i == len(syms):
            if pl_true(kb, model):
                stats["kb_models"] += 1
                return bool(pl_true(alpha, model))
            return True
        s = syms[i]
        return check_all(i + 1, {**model, s: True}) and check_all(i + 1, {**model, s: False})

    ok = check_all(0, {})
    return ok, stats["visited"], stats["kb_models"]


def kb_models(kb: Expr) -> List[Dict[str, bool]]:
    syms = sorted(symbols(kb))
    return [dict(zip(syms, v)) for v in itertools.product((True, False), repeat=len(syms))
            if pl_true(kb, dict(zip(syms, v)))]


def ask_three_valued(kb: Expr, alpha: Expr) -> str:
    """'yes' if KB |= alpha, 'no' if KB |= ~alpha, otherwise 'unknown'."""
    if tt_entails(kb, alpha)[0]:
        return "yes"
    if tt_entails(kb, Expr("~", (alpha,)))[0]:
        return "no"
    return "unknown"


# --------------------------------------------------------------------------- CNF
def eliminate_implications(e: Expr) -> Expr:
    if e.op == "SYM":
        return e
    args = tuple(eliminate_implications(a) for a in e.args)
    if e.op == "==>":
        return Expr("|", (Expr("~", (args[0],)), args[1]))
    if e.op == "<=>":
        a, b = args
        return Expr("&", (Expr("|", (Expr("~", (a,)), b)), Expr("|", (Expr("~", (b,)), a))))
    return Expr(e.op, args)


def move_not_inwards(e: Expr) -> Expr:
    if e.op == "~":
        a = e.args[0]
        if a.op == "~":
            return move_not_inwards(a.args[0])
        if a.op == "&":
            return Expr("|", tuple(move_not_inwards(Expr("~", (x,))) for x in a.args))
        if a.op == "|":
            return Expr("&", tuple(move_not_inwards(Expr("~", (x,))) for x in a.args))
        return e
    if e.op == "SYM":
        return e
    return Expr(e.op, tuple(move_not_inwards(a) for a in e.args))


def distribute_and_over_or(e: Expr) -> Expr:
    if e.op == "|":
        a, b = (distribute_and_over_or(x) for x in e.args)
        if a.op == "&":
            return Expr("&", (distribute_and_over_or(Expr("|", (a.args[0], b))),
                              distribute_and_over_or(Expr("|", (a.args[1], b)))))
        if b.op == "&":
            return Expr("&", (distribute_and_over_or(Expr("|", (a, b.args[0]))),
                              distribute_and_over_or(Expr("|", (a, b.args[1])))))
        return Expr("|", (a, b))
    if e.op == "&":
        return Expr("&", tuple(distribute_and_over_or(a) for a in e.args))
    return e


def to_cnf(e: Expr) -> Expr:
    return distribute_and_over_or(move_not_inwards(eliminate_implications(e)))


Clause = FrozenSet[str]          # literals: "P" or "~P"


def clauses_of(e: Expr) -> List[Clause]:
    cnf = to_cnf(e)

    def conjuncts(x):
        return [y for a in x.args for y in conjuncts(a)] if x.op == "&" else [x]

    def disjuncts(x):
        return [y for a in x.args for y in disjuncts(a)] if x.op == "|" else [x]

    out = []
    for c in conjuncts(cnf):
        lits = frozenset(str(l) for l in disjuncts(c))
        if not any(_neg(l) in lits for l in lits):          # drop tautologies
            out.append(lits)
    return out


def _neg(lit: str) -> str:
    return lit[1:] if lit.startswith("~") else "~" + lit


def pl_resolve(ci: Clause, cj: Clause) -> List[Clause]:
    """All resolvents of two clauses; tautologies (containing P and ~P) are discarded,
    since they can never help derive the empty clause."""
    out = []
    for l in ci:
        if _neg(l) in cj:
            r = frozenset((ci - {l}) | (cj - {_neg(l)}))
            if not any(_neg(x) in r for x in r):
                out.append(r)
    return out


def pl_resolution(kb_clauses: List[Clause], alpha: Expr, max_rounds: int = 50,
                  set_of_support: bool = True, max_clauses: int = 2_000) -> Tuple[bool, List[str]]:
    """Refutation: KB & ~alpha unsatisfiable  <=>  KB |= alpha.  Returns (proved, proof trace).

    With set_of_support=True every resolution step uses at least one clause descended from
    ~alpha (a complete strategy when KB itself is satisfiable) - far fewer resolvents.
    For a non-theorem resolution only stops when no new clause appears (saturation), which can
    take exponentially many clauses; past `max_clauses` it gives up and reports "not proved"."""
    kb = set(kb_clauses)
    goal = set(clauses_of(Expr("~", (alpha,))))
    clauses = kb | goal
    support = set(goal) if set_of_support else set(clauses)
    parents: Dict[Clause, Tuple[Clause, Clause]] = {}
    for _ in range(max_rounds):
        new = set()
        for ci in list(support):
            for cj in list(clauses):
                if ci == cj:
                    continue
                for r in pl_resolve(ci, cj):
                    if r not in clauses and r not in new:
                        parents[r] = (ci, cj)
                        new.add(r)
                    if not r:
                        parents[r] = (ci, cj)
                        return True, _proof(parents, r)
        if not new:
            return False, []
        clauses |= new
        if len(clauses) > max_clauses:
            return False, [f"gave up: more than {max_clauses:,} clauses without the empty clause"]
        support = new if set_of_support else clauses
    return False, []


def _proof(parents, empty) -> List[str]:
    lines, seen = [], set()

    def fmt(c):
        return "{" + ", ".join(sorted(c)) + "}" if c else "{} (empty clause)"

    def walk(c):
        if c in parents and c not in seen:
            seen.add(c)
            a, b = parents[c]
            walk(a)
            walk(b)
            lines.append(f"{fmt(a)} + {fmt(b)}  =>  {fmt(c)}")

    walk(empty)
    return lines


# --------------------------------------------------------------------------- Horn clauses
@dataclass(frozen=True)
class Definite:
    premises: Tuple[str, ...]
    conclusion: str

    def __str__(self):
        return (" & ".join(self.premises) + " ==> " if self.premises else "") + self.conclusion


def pl_fc_entails(rules: List[Definite], facts: Iterable[str], q: str) -> Tuple[bool, List[str], Set[str]]:
    """Forward chaining with premise counters. Returns (entailed, firing trace, all derived)."""
    count = {i: len(r.premises) for i, r in enumerate(rules)}
    inferred: Set[str] = set()
    agenda = list(facts)
    known = set(agenda)
    trace = []
    while agenda:
        p = agenda.pop(0)
        if p in inferred:
            continue
        inferred.add(p)
        for i, r in enumerate(rules):
            if p in r.premises:
                count[i] -= 1
                if count[i] == 0 and r.conclusion not in known:
                    trace.append(f"{r}   (fires)")
                    known.add(r.conclusion)
                    agenda.append(r.conclusion)
    return q in inferred, trace, inferred


def pl_bc_entails(rules: List[Definite], facts: Iterable[str], q: str,
                  _stack: Optional[Set[str]] = None, depth: int = 0) -> Tuple[bool, List[str]]:
    """Backward chaining: prove q by finding a rule concluding q whose premises are provable."""
    facts = set(facts)
    stack = _stack or set()
    pad = "  " * depth
    if q in facts:
        return True, [f"{pad}{q}  (known fact)"]
    if q in stack:
        return False, []                                    # loop check
    for r in rules:
        if r.conclusion == q:
            proof = [f"{pad}{q}  <=  {' & '.join(r.premises)}"]
            ok = True
            for p in r.premises:
                sub_ok, sub = pl_bc_entails(rules, facts, p, stack | {q}, depth + 1)
                if not sub_ok:
                    ok = False
                    break
                proof += sub
            if ok:
                return True, proof
    return False, [f"{pad}{q}  (cannot be proved)"]
