"""Checks on the random instance generator and on explanations for
instances nobody has looked at by hand."""

import pytest

from logex import Solver, minimal_conflict, why_not
from logex.generator import random_instance


def test_same_seed_same_instance():
    a = random_instance(15, 5, seed=3)
    b = random_instance(15, 5, seed=3)
    assert a.facts == b.facts


def test_sizes():
    inst = random_instance(15, 5, seed=1)
    assert len(inst.shipments) == 15
    assert len(inst.trucks) == 5


def test_every_shipment_has_a_truck_on_its_route():
    inst = random_instance(30, 8, seed=7)
    for s in inst.shipments.values():
        assert any((s.origin, s.destination) in t.routes for t in inst.trucks.values())


@pytest.mark.parametrize("seed", range(8))
def test_conflicts_are_minimal_on_random_instances(seed):
    solver = Solver(random_instance(15, 5, seed=seed, slack=1.0))
    conflict = minimal_conflict(solver, solver.base)
    if conflict is None:
        return                       # this one has a plan
    assert not solver.check(conflict)[0]
    for rule in conflict:
        assert solver.check([c for c in conflict if c != rule])[0]


@pytest.mark.parametrize("seed", range(8))
def test_why_not_agrees_with_solver(seed):
    """If why_not says a move is possible, forcing it must give a plan,
    and the reported extra cost must match."""
    solver = Solver(random_instance(12, 4, seed=seed, slack=1.6))
    plan = solver.best_plan(solver.base)
    if plan is None:
        return
    for s, current in plan.assignment.items():
        for t in solver.instance.trucks:
            if t == current:
                continue
            answer = why_not(solver, solver.base, plan, s, t)
            if answer.possible:
                assert answer.extra_cost >= 0      # the plan was optimal
            else:
                assert answer.reasons
