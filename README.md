# asp-logistics-explainer

Explainable shipment planning with Answer Set Programming (ASP).

The planner assigns shipments to trucks with the solver
[clingo](https://potassco.org/clingo/), finds the cheapest valid plan, and
answers the questions a human planner actually asks:

- **Why is there no plan?** It finds a *minimal* set of rules that clash, so
  every line of the answer matters.
- **Why is shipment s3 on t1 and not on t2?** It reports either the rules a
  move would break, or how much more the move would cost.
- **What if I fix s3 to t2?** The interactive mode re-plans after each
  decision, and the user's own decisions show up in explanations.

The problem is small on purpose: routes, due days, truck capacities and
hazardous goods. The point of the project is the explanation layer on top
of the optimisation, not a full logistics model.

## Example

```
$ logex instances/demo.lp --plan --why s3
Plan: total cost 1200
  truck route                 arrives  load     shipments
  t1    hamburg->toulouse     day 2    19/20 t  s1 s2 s3
  t3    bremen->toulouse      day 2    13/15 t  s4 s6
  t4    hamburg->seville      day 4    10/18 t  s5
  not used: t2
s3 is on t1. The other trucks:
  - s3 could go on t2, but the plan would cost 250 more
  - s3 cannot go on t3: s3 goes from hamburg to toulouse, but t3 drives bremen->toulouse
  - s3 cannot go on t4: s3 goes from hamburg to toulouse, but t4 drives hamburg->seville
```

An instance without a plan:

```
$ logex instances/infeasible.lp --conflict
These rules cannot all hold at the same time:
  - s7 is due on day 2
  - s2 is hazardous and needs a certified truck
  - s2 goes from hamburg to toulouse
  - s7 goes from hamburg to toulouse
  - t1 carries at most 20 t
  - s2 has to be shipped
  - s7 has to be shipped
Relaxing any one of them makes a plan possible again.
```

Interactive mode (`logex instances/demo.lp`):

```
logex> pin s3 t2
Plan: total cost 1450
  ...
logex> why s1
s1 is on t1. The other trucks:
  - s1 cannot go on t2: you fixed s3 to t2; t2 carries at most 12 t
  ...
logex> forbid s5 t4
No plan satisfies all rules. Type 'conflict' to see why.
logex> conflict
These rules cannot all hold at the same time:
  - you ruled out t4 for s5
  - s5 goes from hamburg to seville
  - s5 has to be shipped
logex> undo
```

Commands: `plan`, `why S`, `whynot S T`, `pin S T`, `forbid S T`, `undo`,
`reset`, `conflict`, `decisions`, `help`, `quit`.

## Setup

Python 3.10 or newer.

```bash
git clone https://github.com/NESH100/asp-logistics-explainer.git
cd asp-logistics-explainer
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

logex instances/demo.lp            # interactive
python -m pytest                   # tests
python scripts/evaluate.py         # evaluation on random instances
```

## How it works (short version)

1. The whole problem is about 40 lines of ASP in
   [`src/logex/encodings/plan.lp`](src/logex/encodings/plan.lp): a choice rule
   that puts each shipment on a truck, constraints for route, deadline,
   hazardous goods and capacity, and a `#minimize` statement for cost.
2. Every constraint instance has a name (`capacity(t1)`, `deadline(s3)`, ...)
   and is switched on through an external atom `enforce(name)`. Python
   passes the rules that should hold as *assumptions*, so the program is
   grounded only once and every question is a fast re-solve.
3. When there is no plan, clingo returns an *unsatisfiable core*. That core
   is shrunk by deletion until it is minimal: dropping any rule makes the
   problem solvable.
4. A why-not question adds a temporary what-if rule and either explains the
   resulting conflict or reports the cost difference.

Details: [docs/how-it-works.md](docs/how-it-works.md). New to ASP? Start with
[docs/asp-primer.md](docs/asp-primer.md).

## Evaluation

80 random instances (`scripts/evaluate.py`, generator in
`src/logex/generator.py`): four sizes, two capacity levels (1.0x and 1.6x of
the demand on each route), ten seeds each. Times are averages on a laptop.

| shipments x trucks | instances | with plan | plan time (s) | why-not time (s) | no-plan cases | raw core size | minimal conflict size | conflict time (s) |
|---|---|---|---|---|---|---|---|---|
| 10 x 4 | 20 | 13 | 0.000 | 0.002 | 7 | 22.1 | 11.9 | 0.001 |
| 20 x 6 | 20 | 8 | 0.001 | 0.006 | 12 | 54.5 | 17.2 | 0.007 |
| 40 x 10 | 20 | 6 | 0.002 | 0.027 | 14 | 130.9 | 15.9 | 0.034 |
| 60 x 15 | 20 | 4 | 0.232 | 0.094 | 16 | 182.6 | 15.9 | 0.090 |

What this shows:

- Shrinking matters. On the largest instances the minimal conflict is about
  9 % of clingo's raw core (16 rules instead of 183), at a cost of under
  0.1 s.
- Why-not questions stay interactive (under 0.1 s) because the program is
  grounded only once.
- Minimal is not yet *short*: around 16 rules is still a lot to read. See
  the limitations below.

## Limitations

- Only one minimal conflict is reported, although several can exist.
- Conflicts on larger instances are correct but long; grouping related rules
  would make them easier to read.
- Deletion-based shrinking needs one solver call per rule in the core;
  divide-and-conquer methods such as QuickXplain need fewer.
- The logistics model is minimal (single-leg routes, one day per truck).
- The explanations have not been tested with real planners.

## Project layout

```
src/logex/
  encodings/plan.lp      the ASP model
  encodings/all_rules_on.lp  helper for running clingo by hand
  instance.py            reads instance facts into Python objects
  solver.py              grounding once, solving with assumptions
  explain.py             minimal conflicts, why / why-not
  session.py             user decisions (pin, forbid, undo)
  cli.py                 command line and interactive shell
  generator.py           random instances for the evaluation
instances/               demo.lp (has a plan), infeasible.lp (has none)
scripts/evaluate.py      evaluation on random instances
results/                 evaluation output (CSV + summary)
tests/                   pytest tests
docs/                    ASP primer and design notes
```

## License

MIT
