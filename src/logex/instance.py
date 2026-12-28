"""Reading a logistics instance.

An instance is a plain ASP file made of facts, for example::

    shipment(s1). weight(s1,8). origin(s1,hamburg). destination(s1,toulouse).
    due(s1,3).
    truck(t1). capacity(t1,20). route(t1,hamburg,toulouse). arrives(t1,2).
    cost(t1,400). certified(t1).

The solver only needs the raw text. The explanation code, however, wants
the actual numbers (weights, due days, capacities, ...) to write sentences
like "t2 arrives on day 3", so we also read the facts into small Python
objects. We let clingo do the parsing instead of writing our own parser.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import clingo


@dataclass
class Shipment:
    name: str
    weight: int = 0
    origin: str = ""
    destination: str = ""
    due: int | None = None
    hazardous: bool = False


@dataclass
class Truck:
    name: str
    capacity: int = 0
    routes: set[tuple[str, str]] = field(default_factory=set)
    arrives: int = 0
    cost: int = 0
    certified: bool = False

    def route_text(self) -> str:
        return ", ".join(f"{a}->{b}" for a, b in sorted(self.routes)) or "-"


def _value(sym: clingo.Symbol):
    """Turn a clingo constant into a Python int or str."""
    if sym.type == clingo.SymbolType.Number:
        return sym.number
    return str(sym)


class Instance:
    """The facts of one problem, plus a readable view of them."""

    def __init__(self, facts: str, name: str = "instance"):
        self.facts = facts
        self.name = name
        self.shipments: dict[str, Shipment] = {}
        self.trucks: dict[str, Truck] = {}
        self._read_facts()

    @classmethod
    def from_file(cls, path: str | Path) -> "Instance":
        path = Path(path)
        return cls(path.read_text(encoding="utf-8"), name=path.stem)

    # -- helpers ------------------------------------------------------------

    def _shipment(self, name: str) -> Shipment:
        return self.shipments.setdefault(name, Shipment(name))

    def _truck(self, name: str) -> Truck:
        return self.trucks.setdefault(name, Truck(name))

    def _read_facts(self) -> None:
        ctl = clingo.Control(["--warn=none"])
        ctl.add("base", [], self.facts)
        ctl.ground([("base", [])])

        for atom in ctl.symbolic_atoms:
            name = atom.symbol.name
            args = [_value(a) for a in atom.symbol.arguments]

            if name == "shipment":
                self._shipment(args[0])
            elif name == "weight":
                self._shipment(args[0]).weight = args[1]
            elif name == "origin":
                self._shipment(args[0]).origin = args[1]
            elif name == "destination":
                self._shipment(args[0]).destination = args[1]
            elif name == "due":
                self._shipment(args[0]).due = args[1]
            elif name == "hazardous":
                self._shipment(args[0]).hazardous = True
            elif name == "truck":
                self._truck(args[0])
            elif name == "capacity":
                self._truck(args[0]).capacity = args[1]
            elif name == "route":
                self._truck(args[0]).routes.add((args[1], args[2]))
            elif name == "arrives":
                self._truck(args[0]).arrives = args[1]
            elif name == "cost":
                self._truck(args[0]).cost = args[1]
            elif name == "certified":
                self._truck(args[0]).certified = True

    def __repr__(self) -> str:
        return (f"Instance({self.name!r}, {len(self.shipments)} shipments, "
                f"{len(self.trucks)} trucks)")
