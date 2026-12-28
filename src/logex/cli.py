"""Command line interface.

Usage::

    logex instances/demo.lp                 # interactive mode
    logex instances/demo.lp --plan          # print the best plan and exit
    logex instances/demo.lp --why s3        # why is s3 on its truck?
    logex instances/demo.lp --why-not s3 t2
    logex instances/infeasible.lp --conflict
"""

from __future__ import annotations

import argparse
import cmd
import sys

from .instance import Instance
from .session import Session
from .solver import Plan


# ---- printing ------------------------------------------------------------

def format_plan(plan: Plan | None, session: Session) -> str:
    if plan is None:
        return "No plan satisfies all rules. Type 'conflict' to see why."
    inst = session.instance
    lines = [f"Plan: total cost {plan.cost}"
             + ("" if plan.optimal else " (not proven optimal)")]
    lines.append(f"  {'truck':<6}{'route':<22}{'arrives':<9}{'load':<9}shipments")
    for truck, shipments in plan.loads().items():
        t = inst.trucks[truck]
        load = sum(inst.shipments[s].weight for s in shipments)
        lines.append(f"  {truck:<6}{t.route_text():<22}{'day ' + str(t.arrives):<9}"
                     f"{f'{load}/{t.capacity} t':<9}{' '.join(shipments)}")
    unused = sorted(set(inst.trucks) - set(plan.loads()))
    if unused:
        lines.append(f"  not used: {' '.join(unused)}")
    return "\n".join(lines)


def format_conflict(session: Session) -> str:
    conflict = session.why_no_plan()
    if conflict is None:
        return "There is a plan, so there is no conflict to explain."
    lines = ["These rules cannot all hold at the same time:"]
    lines += [f"  - {s}" for s in conflict.sentences]
    lines.append("Relaxing any one of them makes a plan possible again.")
    return "\n".join(lines)


def format_why(session: Session, shipment: str) -> str:
    plan = session.plan()
    if plan is None:
        return "There is no plan right now. Type 'conflict' to see why."
    truck = plan.assignment[shipment]
    lines = [f"{shipment} is on {truck}. The other trucks:"]
    lines += [f"  - {answer.summary()}" for answer in session.why(shipment)]
    return "\n".join(lines)


# ---- interactive shell ---------------------------------------------------

class Shell(cmd.Cmd):
    intro = ("Interactive planner. Type 'help' for commands, 'quit' to leave.\n")
    prompt = "logex> "

    def __init__(self, session: Session):
        super().__init__()
        self.session = session

    def _run(self, func, *args):
        try:
            print(func(*args))
        except (ValueError, RuntimeError, KeyError) as err:
            print(f"error: {err}")

    def _args(self, line: str, count: int) -> list[str] | None:
        parts = line.split()
        if len(parts) != count:
            print(f"error: expected {count} argument(s)")
            return None
        return parts

    def do_plan(self, line):
        "plan                 show the best plan"
        self._run(lambda: format_plan(self.session.plan(), self.session))

    def do_why(self, line):
        "why S                why is shipment S on its truck and not on another one?"
        if (a := self._args(line, 1)):
            self._run(format_why, self.session, a[0])

    def do_whynot(self, line):
        "whynot S T           why is shipment S not on truck T?"
        if (a := self._args(line, 2)):
            self._run(lambda: self.session.why_not(a[0], a[1]).summary())

    def do_pin(self, line):
        "pin S T              force shipment S onto truck T, then re-plan"
        if (a := self._args(line, 2)):
            try:
                self.session.pin(a[0], a[1])
            except ValueError as err:
                print(f"error: {err}")
                return
            self.do_plan("")

    def do_forbid(self, line):
        "forbid S T           never put shipment S on truck T, then re-plan"
        if (a := self._args(line, 2)):
            try:
                self.session.forbid(a[0], a[1])
            except ValueError as err:
                print(f"error: {err}")
                return
            self.do_plan("")

    def do_undo(self, line):
        "undo                 take back the last pin/forbid"
        undone = self.session.undo()
        print(f"undone: {undone}" if undone else "nothing to undo")
        if undone:
            self.do_plan("")

    def do_reset(self, line):
        "reset                remove all pins and forbids"
        self.session.reset()
        self.do_plan("")

    def do_conflict(self, line):
        "conflict             explain why there is no plan"
        self._run(format_conflict, self.session)

    def do_decisions(self, line):
        "decisions            list your pins and forbids"
        s = self.session
        if not s.pins and not s.forbids:
            print("no decisions yet")
        for p in sorted(s.pins):
            print(f"  pin    {p[0]} {p[1]}")
        for f in sorted(s.forbids):
            print(f"  forbid {f[0]} {f[1]}")

    def do_quit(self, line):
        "quit                 leave"
        return True

    do_exit = do_quit
    do_EOF = do_quit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="logex",
        description="Shipment planner with explanations (ASP / clingo).")
    parser.add_argument("instance", help="instance file with ASP facts")
    parser.add_argument("--plan", action="store_true", help="print the best plan")
    parser.add_argument("--why", metavar="S", help="explain the truck of shipment S")
    parser.add_argument("--why-not", nargs=2, metavar=("S", "T"),
                        help="explain why S is not on truck T")
    parser.add_argument("--conflict", action="store_true",
                        help="explain why there is no plan")
    args = parser.parse_args(argv)

    session = Session(Instance.from_file(args.instance))

    if not (args.plan or args.why or args.why_not or args.conflict):
        Shell(session).cmdloop()
        return 0

    try:
        if args.plan:
            print(format_plan(session.plan(), session))
        if args.conflict:
            print(format_conflict(session))
        if args.why:
            print(format_why(session, args.why))
        if args.why_not:
            print(session.why_not(*args.why_not).summary())
    except (ValueError, RuntimeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0
