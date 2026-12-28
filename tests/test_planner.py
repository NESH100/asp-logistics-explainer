"""Tests on the two hand-made instances, where the right answers are known.

demo.lp: the cheapest plan puts s1, s2, s3 on t1, s4 and s6 on t3 and
s5 on t4, total cost 400 + 300 + 500 = 1200 (t2 stays empty).

infeasible.lp: s7 (15 t, due day 2) and the hazardous s2 (6 t, due day 2)
both need t1, which only carries 20 t.
"""

from pathlib import Path

import pytest

from logex import Instance, Session, Solver, constraint, minimal_conflict

INSTANCES = Path(__file__).resolve().parent.parent / "instances"


@pytest.fixture
def demo():
    return Session(Instance.from_file(INSTANCES / "demo.lp"))


@pytest.fixture
def infeasible():
    return Session(Instance.from_file(INSTANCES / "infeasible.lp"))


def test_reads_instance(demo):
    inst = demo.instance
    assert len(inst.shipments) == 6 and len(inst.trucks) == 4
    assert inst.shipments["s2"].hazardous
    assert inst.trucks["t1"].routes == {("hamburg", "toulouse")}


def test_best_plan(demo):
    plan = demo.plan()
    assert plan.optimal
    assert plan.cost == 1200
    assert plan.assignment == {"s1": "t1", "s2": "t1", "s3": "t1",
                               "s4": "t3", "s6": "t3", "s5": "t4"}


def test_pin_changes_plan(demo):
    demo.pin("s3", "t2")
    plan = demo.plan()
    assert plan.assignment["s3"] == "t2"
    assert plan.cost == 1450          # t2 (250) is now used as well


def test_undo(demo):
    demo.pin("s3", "t2")
    demo.undo()
    assert demo.plan().cost == 1200


def test_why_not_possible_move(demo):
    answer = demo.why_not("s3", "t2")
    assert answer.possible
    assert answer.extra_cost == 250


def test_why_not_hazmat(demo):
    answer = demo.why_not("s2", "t2")
    assert not answer.possible
    # Two reasons exist (not certified, arrives too late); one of them is
    # enough, and the explanation should name exactly one rule about s2.
    assert len(answer.rules) == 1
    assert answer.rules[0].name in {"hazmat", "deadline"}


def test_why_not_wrong_route(demo):
    answer = demo.why_not("s4", "t1")
    assert not answer.possible
    assert [str(r) for r in answer.rules] == ["route(s4)"]


def test_no_plan(infeasible):
    assert infeasible.plan() is None


def test_conflict_is_the_expected_one(infeasible):
    conflict = infeasible.why_no_plan()
    names = {str(r) for r in conflict.rules}
    assert "capacity(t1)" in names
    assert {"delivered(s2)", "delivered(s7)", "deadline(s7)"} <= names


def test_conflict_is_minimal(infeasible):
    """Every rule in the conflict is needed: drop any one and a plan exists."""
    solver = infeasible.solver
    conflict = minimal_conflict(solver, solver.base)
    ok, _ = solver.check(conflict)
    assert not ok
    for rule in conflict:
        ok, _ = solver.check([c for c in conflict if c != rule])
        assert ok, f"{rule} is not needed in the conflict"


def test_user_decision_shows_up_in_conflict(demo):
    demo.forbid("s5", "t4")          # t4 is the only truck to Seville
    assert demo.plan() is None
    names = {str(r) for r in demo.why_no_plan().rules}
    assert "forbid(s5,t4)" in names


def test_unknown_names(demo):
    with pytest.raises(ValueError):
        demo.pin("s99", "t1")
    with pytest.raises(ValueError):
        demo.why_not("s1", "t99")


def test_constraint_helper():
    assert str(constraint("whatif", "s1", "t2")) == "whatif(s1,t2)"


def test_solver_unknown_constraint(demo):
    with pytest.raises(KeyError):
        demo.solver.check([constraint("capacity", "t99")])
