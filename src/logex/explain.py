"""Explanations: why is there no plan, and why is a shipment on this truck?

Two kinds of questions are supported.

1. "Why is there no plan?"
   We look for a *minimal conflict*: a set of rules that cannot all hold at
   the same time, and where dropping any single rule makes the problem
   solvable again. In the literature this is called a minimal unsatisfiable
   subset (MUS). A minimal conflict is useful because every rule in it
   matters: the planner can relax any one of them to get a plan.

2. "Why is s3 on t1 and not on t2?" (contrastive question)
   We add the what-if rule whatif(s3,t2) and solve again.
   - If there is no plan any more, the minimal conflict that contains the
     what-if rule is the answer ("t2 arrives on day 3, s3 is due on day 2").
   - If there still is a plan, moving s3 is possible, and the answer is the
     difference in cost compared to the current best plan.

How the minimal conflict is found (deletion-based shrinking):
   clingo gives us a core: some rules that together have no solution.
   That core is usually much bigger than needed. We then try to drop the
   rules one by one. If the rest is still unsolvable, the rule was not
   needed and stays out (and we can use the new, smaller core straight
   away). If the rest becomes solvable, the rule is essential and we put it
   back. At the end every remaining rule is essential, so the set is minimal.
   This needs one solve call per rule in the first core, which is fine for
   instances of this size.

   Note that a problem can have several different minimal conflicts. We
   return the first one we find; it is one valid explanation, not the only one.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import clingo

from .instance import Instance
from .solver import Plan, Solver, constraint


def minimal_conflict(solver: Solver, active: list[clingo.Symbol],
                     keep: set[clingo.Symbol] = frozenset()
                     ) -> list[clingo.Symbol] | None:
    """Return a minimal set of active rules that has no solution.

    Returns None if the active rules do have a solution. Rules in ``keep``
    are never removed (used for the what-if rule in contrastive questions).
    """
    ok, core = solver.check(active)
    if ok:
        return None

    conflict = list(dict.fromkeys(core))   # remove duplicates, keep order
    for rule in list(conflict):
        if rule in keep or rule not in conflict:
            continue
        trial = [c for c in conflict if c != rule]
        ok, smaller = solver.check(trial)
        if not ok:
            # Still no solution without this rule, so it is not needed.
            # The new core may be even smaller than the trial set.
            smaller = set(smaller)
            conflict = [c for c in trial if c in smaller or c in keep]
    return conflict


# ---- turning rule names into sentences -----------------------------------

def describe(rule: clingo.Symbol, inst: Instance,
             focus_truck: str | None = None) -> str:
    """Explain one rule in plain words.

    ``focus_truck`` is the truck of a what-if question; when it is given,
    the deadline and hazmat sentences mention that truck directly.
    """
    kind = rule.name
    args = [str(a) for a in rule.arguments]

    if kind == "delivered":
        return f"{args[0]} has to be shipped"
    if kind == "route":
        s = inst.shipments[args[0]]
        text = f"{s.name} goes from {s.origin} to {s.destination}"
        if focus_truck:
            text += f", but {focus_truck} drives {inst.trucks[focus_truck].route_text()}"
        return text
    if kind == "deadline":
        s = inst.shipments[args[0]]
        text = f"{s.name} is due on day {s.due}"
        if focus_truck:
            text += f", but {focus_truck} only arrives on day {inst.trucks[focus_truck].arrives}"
        return text
    if kind == "hazmat":
        text = f"{args[0]} is hazardous and needs a certified truck"
        if focus_truck and not inst.trucks[focus_truck].certified:
            text += f" ({focus_truck} is not certified)"
        return text
    if kind == "capacity":
        t = inst.trucks[args[0]]
        return f"{t.name} carries at most {t.capacity} t"
    if kind == "pin":
        return f"you fixed {args[0]} to {args[1]}"
    if kind == "forbid":
        return f"you ruled out {args[1]} for {args[0]}"
    if kind == "whatif":
        return f"{args[0]} goes on {args[1]}"
    return str(rule)


def _sorted_reasons(rules: list[clingo.Symbol]) -> list[clingo.Symbol]:
    """Put the most telling rules first: user decisions, then hard facts,
    and the generic "has to be shipped" rules last."""
    order = {"whatif": 0, "pin": 1, "forbid": 1, "deadline": 2, "hazmat": 2,
             "route": 3, "capacity": 4, "delivered": 5}
    return sorted(rules, key=lambda r: (order.get(r.name, 9), str(r)))


# ---- the two questions -----------------------------------------------------

@dataclass
class Conflict:
    rules: list[clingo.Symbol]
    sentences: list[str] = field(default_factory=list)


def why_no_plan(solver: Solver, active: list[clingo.Symbol]) -> Conflict | None:
    """Explain why there is no plan. None means there is a plan."""
    rules = minimal_conflict(solver, active)
    if rules is None:
        return None
    rules = _sorted_reasons(rules)
    return Conflict(rules, [describe(r, solver.instance) for r in rules])


@dataclass
class WhyNot:
    shipment: str
    truck: str
    possible: bool
    reasons: list[str] = field(default_factory=list)   # if not possible
    extra_cost: int | None = None                      # if possible
    rules: list[clingo.Symbol] = field(default_factory=list)

    def summary(self) -> str:
        if self.possible:
            if self.extra_cost == 0:
                return (f"{self.shipment} could go on {self.truck} "
                        f"at the same total cost")
            return (f"{self.shipment} could go on {self.truck}, "
                    f"but the plan would cost {self.extra_cost} more")
        return (f"{self.shipment} cannot go on {self.truck}: "
                + "; ".join(self.reasons))


def why_not(solver: Solver, active: list[clingo.Symbol], current: Plan,
            shipment: str, truck: str) -> WhyNot:
    """Answer "why is <shipment> not on <truck>?"."""
    whatif = constraint("whatif", shipment, truck)
    trial = list(active) + [whatif]

    rules = minimal_conflict(solver, trial, keep={whatif})
    if rules is None:
        alternative = solver.best_plan(trial)
        return WhyNot(shipment, truck, possible=True,
                      extra_cost=alternative.cost - current.cost)

    rules = [r for r in _sorted_reasons(rules) if r != whatif]
    reasons = [describe(r, solver.instance, focus_truck=truck) for r in rules]
    return WhyNot(shipment, truck, possible=False, reasons=reasons, rules=rules)


def why(solver: Solver, active: list[clingo.Symbol], current: Plan,
        shipment: str) -> list[WhyNot]:
    """Answer "why is <shipment> on its truck?" by comparing with every
    other truck."""
    chosen = current.assignment.get(shipment)
    return [why_not(solver, active, current, shipment, t)
            for t in sorted(solver.instance.trucks) if t != chosen]
