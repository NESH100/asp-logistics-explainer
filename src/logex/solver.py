"""Thin wrapper around clingo.

The model (encodings/plan.lp) is grounded once per instance. After that,
every question - "what is the best plan?", "is it still solvable if s3 goes
on t2?", "which rules clash?" - is a new solve call on the same grounded
program with a different set of assumptions. That keeps the interactive
mode fast, because grounding is usually the expensive part.

Terminology used throughout the code:

* A *constraint* is the name of one rule instance, e.g. ``capacity(t1)``.
  It is a clingo Symbol.
* An *active set* is the list of constraints we want to hold right now.
  Each of them becomes an assumption ``enforce(C) = true``. Everything not
  in the active set is left open, which in practice means switched off.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import clingo

from .instance import Instance

ENCODING = Path(__file__).parent / "encodings" / "plan.lp"

# Constraint kinds that come from the user and are therefore off unless
# someone asks for them.
USER_KINDS = {"pin", "forbid", "whatif"}


def constraint(kind: str, *args: str) -> clingo.Symbol:
    """Build a constraint name, e.g. constraint("capacity", "t1")."""
    return clingo.Function(kind, [clingo.Function(a) for a in args])


@dataclass
class Plan:
    assignment: dict[str, str]   # shipment -> truck
    cost: int
    optimal: bool

    def loads(self) -> dict[str, list[str]]:
        """truck -> shipments on it (only trucks that are used)."""
        out: dict[str, list[str]] = {}
        for s, t in sorted(self.assignment.items()):
            out.setdefault(t, []).append(s)
        return out


class Solver:
    def __init__(self, instance: Instance):
        self.instance = instance
        self._ctl = clingo.Control(["--warn=none"])
        self._ctl.load(str(ENCODING))
        self._ctl.add("base", [], instance.facts)
        self._ctl.ground([("base", [])])

        # constraint symbol -> solver literal of enforce(constraint)
        self._literal: dict[clingo.Symbol, int] = {}
        for atom in self._ctl.symbolic_atoms.by_signature("enforce", 1):
            self._literal[atom.symbol.arguments[0]] = atom.literal
            # Externals start out as fixed to false. An assumption "true" would
            # then contradict that fixed value, so we release them: now only
            # the assumptions decide. A released rule that is not assumed is
            # effectively off, because switching it on can only remove plans.
            self._ctl.assign_external(atom.symbol, None)
        self._by_literal = {lit: c for c, lit in self._literal.items()}

        # The rules of the problem itself (everything except user decisions).
        self.base = [c for c in self._literal if c.name not in USER_KINDS]

    # -- assumptions -----------------------------------------------------------

    def _assumptions(self, active: Iterable[clingo.Symbol]) -> list[int]:
        lits = []
        for c in active:
            if c not in self._literal:
                raise KeyError(f"unknown constraint {c}")
            lits.append(self._literal[c])
        return lits

    # -- questions -------------------------------------------------------------

    def best_plan(self, active: Iterable[clingo.Symbol]) -> Plan | None:
        """Cheapest plan under the active constraints, or None if there is none."""
        self._ctl.configuration.solve.opt_mode = "opt"
        last: dict = {}

        def on_model(model: clingo.Model) -> None:
            # clingo reports better and better models; we keep the last one.
            last["atoms"] = model.symbols(shown=True)
            last["cost"] = model.cost[0] if model.cost else 0

        result = self._ctl.solve(assumptions=self._assumptions(active),
                                 on_model=on_model)
        if result.unsatisfiable or "atoms" not in last:
            return None

        assignment = {}
        for atom in last["atoms"]:
            if atom.name == "assign":
                s, t = (str(a) for a in atom.arguments)
                assignment[s] = t
        # "exhausted" means the solver searched everything, so the last
        # model really is optimal.
        return Plan(assignment, last["cost"], optimal=result.exhausted)

    def check(self, active: Iterable[clingo.Symbol]) -> tuple[bool, list[clingo.Symbol]]:
        """Is there any plan at all under the active constraints?

        Returns (True, []) if yes. If not, returns (False, core) where core is
        a subset of the active constraints that is already unsolvable on its
        own. The core is not necessarily minimal; see explain.minimal_conflict.
        """
        self._ctl.configuration.solve.opt_mode = "ignore"   # any plan will do
        core: list[int] = []
        result = self._ctl.solve(assumptions=self._assumptions(active),
                                 on_core=core.extend)
        if result.satisfiable:
            return True, []
        return False, [self._by_literal[l] for l in core if l in self._by_literal]
