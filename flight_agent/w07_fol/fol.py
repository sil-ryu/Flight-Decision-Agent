"""Week 7 - First-order logic: representation and inference.

* Terms name objects (constants, variables, function terms); predicates make claims.
  Convention (as in AIMA): variables start with a lowercase letter, constants with an
  uppercase letter or a digit.
* Unification finds the most general substitution making two atoms identical
  (with occurs check).
* Definite-clause inference:
    forward chaining  - fire every rule whose premises unify with known facts until no
                        new facts appear (data-driven),
    backward chaining - start at the query and recursively prove premises (goal-driven,
                        a generator of substitutions, as in Prolog).
* Resolution refutation for general clauses: add the negated query, resolve with
  unification until the empty clause appears.  A failed search is not a proof of falsity.
* Procedural attachment: built-in predicates GreaterEq / LessEq / NotEqual are evaluated
  on ground numbers/constants (how real systems connect logic to data).
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Sequence, Tuple, Union

# --------------------------------------------------------------------------- terms
Term = Union["Var", "Compound", str, int, float]


@dataclass(frozen=True)
class Var:
    name: str

    def __str__(self):
        return self.name


@dataclass(frozen=True)
class Compound:
    op: str
    args: Tuple[Term, ...]

    def __str__(self):
        return f"{self.op}({', '.join(str(a) for a in self.args)})"


Subst = Dict[Var, Term]

_TOK = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|-?\d+(?:\.\d+)?|[(),])")


def parse_term(text: str) -> Term:
    tokens = [t for t in _TOK.findall(text) if t.strip()]
    pos = 0

    def term():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if re.fullmatch(r"-?\d+(\.\d+)?", tok):
            return float(tok) if "." in tok else int(tok)
        if pos < len(tokens) and tokens[pos] == "(":
            pos += 1
            args = []
            while tokens[pos] != ")":
                args.append(term())
                if tokens[pos] == ",":
                    pos += 1
            pos += 1
            return Compound(tok, tuple(args))
        return Var(tok) if tok[0].islower() else tok

    return term()


def is_var(x) -> bool:
    return isinstance(x, Var)


# --------------------------------------------------------------------------- unification
def unify(x: Term, y: Term, theta: Optional[Subst] = None) -> Optional[Subst]:
    if theta is None:
        theta = {}
    if x == y:
        return theta
    if is_var(x):
        return unify_var(x, y, theta)
    if is_var(y):
        return unify_var(y, x, theta)
    if isinstance(x, Compound) and isinstance(y, Compound):
        if x.op != y.op or len(x.args) != len(y.args):
            return None
        for a, b in zip(x.args, y.args):
            theta = unify(a, b, theta)
            if theta is None:
                return None
        return theta
    return None


def unify_var(v: Var, x: Term, theta: Subst) -> Optional[Subst]:
    if v in theta:
        return unify(theta[v], x, theta)
    if is_var(x) and x in theta:
        return unify(v, theta[x], theta)
    if occurs(v, x, theta):
        return None
    return {**theta, v: x}


def occurs(v: Var, x: Term, theta: Subst) -> bool:
    if v == x:
        return True
    if is_var(x) and x in theta:
        return occurs(v, theta[x], theta)
    if isinstance(x, Compound):
        return any(occurs(v, a, theta) for a in x.args)
    return False


def subst(theta: Subst, x: Term) -> Term:
    if is_var(x):
        return subst(theta, theta[x]) if x in theta else x
    if isinstance(x, Compound):
        return Compound(x.op, tuple(subst(theta, a) for a in x.args))
    return x


def variables(x: Term) -> set:
    if is_var(x):
        return {x}
    if isinstance(x, Compound):
        return set().union(*[variables(a) for a in x.args]) if x.args else set()
    return set()


_counter = itertools.count()


def standardize_apart(rule: "Rule") -> "Rule":
    vs = set().union(variables(rule.conclusion), *[variables(p) for p in rule.premises])
    n = next(_counter)
    m = {v: Var(f"{v.name}_{n}") for v in vs}
    return Rule(tuple(subst(m, p) for p in rule.premises), subst(m, rule.conclusion))


# --------------------------------------------------------------------------- built-ins
def _num(x):
    return isinstance(x, (int, float))


BUILTINS = {
    "GreaterEq": lambda a, b: _num(a) and _num(b) and a >= b,
    "LessEq": lambda a, b: _num(a) and _num(b) and a <= b,
    "Greater": lambda a, b: _num(a) and _num(b) and a > b,
    "Less": lambda a, b: _num(a) and _num(b) and a < b,
    "NotEqual": lambda a, b: a != b,
}


def eval_builtin(atom: Compound) -> Optional[bool]:
    if atom.op not in BUILTINS:
        return None
    if any(variables(a) for a in atom.args):
        return None                                    # not ground yet
    return bool(BUILTINS[atom.op](*atom.args))


# --------------------------------------------------------------------------- knowledge base
@dataclass(frozen=True)
class Rule:
    premises: Tuple[Compound, ...]
    conclusion: Compound

    def __str__(self):
        if not self.premises:
            return str(self.conclusion)
        return " & ".join(map(str, self.premises)) + " => " + str(self.conclusion)


def rule(text: str) -> Rule:
    if "=>" in text:
        lhs, rhs = text.split("=>")
        prem = tuple(parse_term(p) for p in _split_conj(lhs))
        return Rule(prem, parse_term(rhs))
    return Rule((), parse_term(text))


def _split_conj(s: str) -> List[str]:
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "&" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


class FolKB:
    def __init__(self, clauses: Sequence[Union[str, Rule]] = ()):
        self.facts: List[Compound] = []
        self.rules: List[Rule] = []
        for c in clauses:
            self.tell(c)

    def tell(self, c: Union[str, Rule, Compound]) -> None:
        if isinstance(c, str):
            c = rule(c)
        if isinstance(c, Compound):
            c = Rule((), c)
        if c.premises:
            self.rules.append(c)
        elif c.conclusion not in self.facts:
            self.facts.append(c.conclusion)

    def fetch(self, goal: Compound) -> Iterator[Rule]:
        for f in self.facts:
            if f.op == goal.op:
                yield Rule((), f)
        for r in self.rules:
            if r.conclusion.op == goal.op:
                yield r


# --------------------------------------------------------------------------- forward chaining
def fol_fc_ask(kb: FolKB, query: Compound, max_iterations: int = 50) -> Tuple[List[Subst], List[str]]:
    """Returns (answers, derivation trace).  Saturates the KB (works with built-ins)."""
    facts = list(kb.facts)
    known = set(facts)
    trace = []
    for _ in range(max_iterations):
        new = []
        for r in kb.rules:
            r = standardize_apart(r)
            for theta in _match_premises(r.premises, facts, {}):
                q = subst(theta, r.conclusion)
                if q not in known and q not in new:
                    new.append(q)
                    trace.append(f"{q}   from  {r}")
        if not new:
            break
        facts += new
        known |= set(new)
    answers = []
    for f in facts:
        th = unify(query, f, {})
        if th is not None:
            answers.append({v: subst(th, v) for v in variables(query)})
    return answers, trace


def _match_premises(premises, facts, theta) -> Iterator[Subst]:
    if not premises:
        yield theta
        return
    first, rest = subst(theta, premises[0]), premises[1:]
    b = eval_builtin(first)
    if b is not None:
        if b:
            yield from _match_premises(rest, facts, theta)
        return
    if first.op in BUILTINS:                          # non-ground built-in: postpone
        if rest:
            for th in _match_premises(rest, facts, theta):
                if eval_builtin(subst(th, first)):
                    yield th
        return
    for f in facts:
        th = unify(first, f, theta)
        if th is not None:
            yield from _match_premises(rest, facts, th)


# --------------------------------------------------------------------------- backward chaining
def fol_bc_ask(kb: FolKB, query: Compound, depth_limit: int = 25) -> Iterator[Subst]:
    for theta in fol_bc_or(kb, query, {}, 0, depth_limit):
        yield {v: subst(theta, v) for v in variables(query)}


def fol_bc_or(kb, goal, theta, depth, limit) -> Iterator[Subst]:
    if depth > limit:
        return
    g = subst(theta, goal)
    b = eval_builtin(g)
    if b is not None:
        if b:
            yield theta
        return
    for r in kb.fetch(g):
        r = standardize_apart(r)
        th = unify(r.conclusion, g, theta)
        if th is not None:
            yield from fol_bc_and(kb, r.premises, th, depth + 1, limit)


def fol_bc_and(kb, goals, theta, depth, limit) -> Iterator[Subst]:
    if theta is None:
        return
    if not goals:
        yield theta
        return
    first, rest = goals[0], goals[1:]
    for th in fol_bc_or(kb, first, theta, depth, limit):
        yield from fol_bc_and(kb, rest, th, depth, limit)


def prove_tree(kb: FolKB, goal: Compound, depth: int = 0, limit: int = 25) -> Optional[List[str]]:
    """Backward-chaining proof of a GROUND goal, rendered as an indented tree."""
    pad = "  " * depth
    b = eval_builtin(goal)
    if b is not None:
        return [f"{pad}{goal}  [built-in: {'true' if b else 'false'}]"] if b else None
    if depth > limit:
        return None
    for r in kb.fetch(goal):
        r = standardize_apart(r)
        th = unify(r.conclusion, goal, {})
        if th is None:
            continue
        if not r.premises:
            return [f"{pad}{goal}  [fact]"]
        for theta in fol_bc_and(kb, r.premises, th, depth + 1, limit):
            lines = [f"{pad}{goal}  [rule: {r}]"]
            ok = True
            for p in r.premises:
                sub = prove_tree(kb, subst(theta, p), depth + 1, limit)
                if sub is None:
                    ok = False
                    break
                lines += sub
            if ok:
                return lines
    return None


# --------------------------------------------------------------------------- resolution
Literal = Tuple[bool, Compound]          # (positive?, atom)
FClause = Tuple[Literal, ...]


def rule_to_clause(r: Rule) -> FClause:
    return tuple([(False, p) for p in r.premises] + [(True, r.conclusion)])


def _rename(clause: FClause) -> FClause:
    vs = set().union(*[variables(a) for _, a in clause]) if clause else set()
    n = next(_counter)
    m = {v: Var(f"{v.name}_r{n}") for v in vs}
    return tuple((s, subst(m, a)) for s, a in clause)


def fol_resolution(kb: FolKB, query: Compound, max_steps: int = 2000) -> Tuple[bool, List[str]]:
    """Refutation with set-of-support (resolve only against clauses derived from ~query)."""
    base = [rule_to_clause(Rule((), f)) for f in kb.facts] + [rule_to_clause(r) for r in kb.rules]
    sos: List[FClause] = [((False, query),)]
    seen = set(sos)
    trace = []
    steps = 0
    while sos and steps < max_steps:
        c = sos.pop(0)
        for other in base + list(seen):
            o = _rename(other)
            for i, (s1, a1) in enumerate(c):
                for j, (s2, a2) in enumerate(o):
                    if s1 == s2 or a1.op != a2.op:
                        continue
                    th = unify(a1, a2, {})
                    if th is None:
                        continue
                    steps += 1
                    res = tuple((s, subst(th, a)) for k, (s, a) in enumerate(c) if k != i) + \
                        tuple((s, subst(th, a)) for k, (s, a) in enumerate(o) if k != j)
                    res = tuple(dict.fromkeys(res))
                    trace.append(f"{_fmt(c)}  +  {_fmt(o)}  =>  {_fmt(res)}")
                    if not res:
                        return True, trace
                    if res not in seen:
                        seen.add(res)
                        sos.append(res)
    return False, trace


def _fmt(c: FClause) -> str:
    if not c:
        return "[] (empty)"
    return " | ".join(("" if s else "~") + str(a) for s, a in c)
