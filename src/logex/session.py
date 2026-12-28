"""An interactive planning session.

The session remembers the decisions a planner makes along the way
("s3 must go on t2", "never put s5 on t4") and turns them into extra
rules for the solver. The instance is grounded only once; every change
just alters which rules are switched on.
"""

from __future__ import annotations

from .explain import Conflict, WhyNot, why, why_no_plan, why_not
from .instance import Instance
from .solver import Plan, Solver, constraint


class Session:
    def __init__(self, instance: Instance):
        self.instance = instance
        self.solver = Solver(instance)
        self.pins: set[tuple[str, str]] = set()
        self.forbids: set[tuple[str, str]] = set()
        self._history: list[tuple[str, tuple[str, str]]] = []

    # -- the rules that hold right now -------------------------------------------

    @property
    def active(self):
        rules = list(self.solver.base)
        rules += [constraint("pin", s, t) for s, t in sorted(self.pins)]
        rules += [constraint("forbid", s, t) for s, t in sorted(self.forbids)]
        return rules

    # -- input checks ----------------------------------------------------------

    def _check_names(self, shipment: str, truck: str | None = None) -> None:
        if shipment not in self.instance.shipments:
            raise ValueError(f"unknown shipment '{shipment}'")
        if truck is not None and truck not in self.instance.trucks:
            raise ValueError(f"unknown truck '{truck}'")

    # -- user decisions --------------------------------------------------------

    def pin(self, shipment: str, truck: str) -> None:
        self._check_names(shipment, truck)
        self.pins.add((shipment, truck))
        self._history.append(("pin", (shipment, truck)))

    def forbid(self, shipment: str, truck: str) -> None:
        self._check_names(shipment, truck)
        self.forbids.add((shipment, truck))
        self._history.append(("forbid", (shipment, truck)))

    def undo(self) -> str | None:
        """Take back the last decision. Returns a short description."""
        if not self._history:
            return None
        kind, pair = self._history.pop()
        (self.pins if kind == "pin" else self.forbids).discard(pair)
        return f"{kind} {pair[0]} {pair[1]}"

    def reset(self) -> None:
        self.pins.clear()
        self.forbids.clear()
        self._history.clear()

    # -- questions -------------------------------------------------------------

    def plan(self) -> Plan | None:
        return self.solver.best_plan(self.active)

    def why_no_plan(self) -> Conflict | None:
        return why_no_plan(self.solver, self.active)

    def why(self, shipment: str) -> list[WhyNot]:
        self._check_names(shipment)
        current = self._require_plan()
        return why(self.solver, self.active, current, shipment)

    def why_not(self, shipment: str, truck: str) -> WhyNot:
        self._check_names(shipment, truck)
        current = self._require_plan()
        return why_not(self.solver, self.active, current, shipment, truck)

    def _require_plan(self) -> Plan:
        current = self.plan()
        if current is None:
            raise RuntimeError("there is no plan right now; "
                               "ask 'conflict' to see why")
        return current
