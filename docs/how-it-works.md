# How it works

This page explains the design: how the pieces fit together, the two
explanation algorithms, and the decisions behind them. If ASP itself is new,
read [asp-primer.md](asp-primer.md) first.

## Suggested reading order

1. `instances/demo.lp`: the data. Six shipments, four trucks.
2. `src/logex/encodings/plan.lp`: the whole problem in about 40 lines of ASP.
3. `src/logex/solver.py`: grounding once, solving many times with assumptions.
4. `src/logex/explain.py`: minimal conflicts and why-not answers.
5. `src/logex/session.py`: keeps track of the user's pins and forbids.
6. `src/logex/cli.py`: printing and the interactive shell.
7. `tests/test_planner.py`: the expected answers on the demo instances.

## Overview

```
instance file (facts)
        |
        v
  Instance  -- readable view of the data (weights, due days, ...)
        |
        v
  Solver    -- grounds plan.lp + facts once
        |      best_plan(active)  -> cheapest plan or None
        |      check(active)      -> solvable? if not: an unsat core
        v
  explain   -- minimal_conflict, why_no_plan, why_not, why
        |
        v
  Session   -- user decisions (pin / forbid / undo) -> active rule set
        |
        v
  cli       -- table output and the interactive shell
```

## The central idea: named, switchable rules

Every rule we might want to talk about has a name, for example
`capacity(t1)` ("t1 must not be overloaded") or `deadline(s3)`
("s3 must arrive in time"). Each rule only fires if `enforce(<name>)` is
true, and `enforce` is an *external* atom, so Python decides its value.

The **active set** is the list of rule names that should hold right now:
all rules of the problem, plus the pins and forbids the user added. Each
solve call passes the active set as assumptions.

Because the rules are switched through assumptions, the program is
**grounded once** per instance. Grounding (replacing variables by all their
possible values) is usually the expensive step in ASP. Every later question
is just another solve call on the same grounded program, which is why the
interactive mode answers in milliseconds.

One detail that cost some debugging: clingo fixes externals to *false* when
the program is grounded. Assuming such an atom to be true then contradicts
its fixed value and every solve call fails. The solver therefore releases
all `enforce` externals right after grounding (`assign_external(atom, None)`).
A released rule that is not assumed is effectively off, because switching a
rule on can only remove plans, never add them.

## Explanation 1: why is there no plan?

When the active set has no solution, clingo returns an **unsatisfiable
core**: a subset of the assumptions that already has no solution on its own.
The raw core is correct but often far too big to be useful. In the evaluation
it is around 180 rules on the largest instances.

`minimal_conflict` shrinks it to a **minimal conflict** (a minimal
unsatisfiable subset, MUS) by deletion:

```
conflict = core
for each rule r in conflict:
    if conflict without r is still unsolvable:
        drop r   (and continue with the new, possibly smaller core)
    else:
        keep r   (r is essential)
```

At the end, removing any single rule makes the problem solvable. That is
what makes the result readable: every line in the explanation matters, and
relaxing any one of them (a bigger truck, a later due day, ...) fixes the
plan.

Cost: one solve call per rule in the first core. Using the smaller core
returned by each failed check ("core trimming") cuts this down a lot in
practice.

Limitation: a problem can have many different minimal conflicts. We return
the first one found. For `s2` on `t2` in the demo, "t2 is not certified" and
"t2 arrives too late" are both complete reasons on their own, but only one
of them is reported.

## Explanation 2: why is s3 on t1 and not on t2?

This is a contrastive question. `why_not(s3, t2)` adds the rule
`whatif(s3,t2)` ("s3 goes on t2") to the active set and checks again:

- **No plan any more:** compute a minimal conflict, but never drop the
  what-if rule (the `keep` argument). The other rules in that conflict are the
  reasons, e.g. "s3 is due on day 2, but t2 only arrives on day 3". Rules
  about other shipments can show up too, e.g. "you fixed s3 to t2; t2 carries
  at most 12 t" when the move would overload the truck.
- **Still a plan:** the move is allowed. We compute the best plan under the
  what-if and report the cost difference ("would cost 250 more"). Since the
  current plan is optimal, the difference is never negative.

`why(s3)` simply asks `why_not` for every other truck.

## Interactive search

The session stores two kinds of user decisions:

- `pin s3 t2`: s3 must go on t2 (`pin(s3,t2)` is added to the active set)
- `forbid s5 t4`: s5 must not go on t4

After each decision the planner re-optimises. If a decision makes planning
impossible, `conflict` explains it, and the user's own decision appears in
the explanation ("you ruled out t4 for s5"). `undo` takes back the last
decision.

## Evaluation

`scripts/evaluate.py` generates random instances (see
`src/logex/generator.py`) at four sizes, with two capacity levels and ten
seeds each, and measures planning time, why-not time and the size of raw
cores versus minimal conflicts. Results are in `results/summary.md` and the
README.

## Known limitations and ideas for further work

- **Only one minimal conflict.** Enumerating several (or all) MUSes would show
  alternative ways to repair a plan. A simple start: after finding one
  conflict, block it and search again.
- **Explanations get long on bigger instances.** Minimal conflicts of 15+
  rules are correct but hard to read. Grouping them ("all Hamburg->Toulouse
  shipments together weigh 61 t, the trucks on that route carry 48 t") would
  help a human planner more.
- **The model is deliberately small.** Real logistics planning has time
  windows, multi-leg routes, loading order, driver hours and more.
- **Deletion-based shrinking does not scale to huge cores.** QuickXplain or
  similar divide-and-conquer methods need fewer solver calls.
- **No user study.** Whether these explanations actually help planners decide
  faster is an empirical question this project does not answer.
