# A short introduction to ASP, using this project's model

Answer Set Programming (ASP) is a way of solving search problems by
*describing* what a solution looks like instead of writing the search
yourself. You write facts and rules; a solver (here: clingo) finds all
sets of atoms that are consistent with them. Each such set is an
*answer set*, and in our case one answer set is one valid plan.

This page walks through the ideas you need to read
[`src/logex/encodings/plan.lp`](../src/logex/encodings/plan.lp).

## 1. Facts

A fact is a statement that is simply true:

```prolog
shipment(s1). weight(s1,8). due(s1,3).
truck(t1). capacity(t1,20). arrives(t1,2).
```

Names starting with a lower-case letter (`s1`, `hamburg`) are constants.
The instance files in `instances/` contain nothing but facts.

## 2. Rules

A rule derives new atoms. Read `:-` as "if":

```prolog
shipped(S) :- assign(S,_).
```

"S is shipped if S is assigned to some truck." Upper-case names (`S`, `T`)
are variables; `_` means "any value, I don't care which".

## 3. Choice rules: where the search happens

```prolog
{ assign(S,T) : truck(T) } 1 :- shipment(S).
```

For every shipment `S`, the solver may pick some `assign(S,T)` atoms, one for
each truck `T`, but at most `1` of them (the number after the braces is an upper
bound). This is the only place where the solver makes decisions. Everything
else just checks or derives.

Many ASP models write `1 { ... } 1` ("exactly one"). We split it into "at
most one" here and a separate rule `delivered(S)` for "at least one", so
that "S has to be shipped" can appear in an explanation on its own.

## 4. Integrity constraints: rules without a head

```prolog
:- assign(S,T), due(S,D), arrives(T,Day), Day > D.
```

A rule with nothing left of `:-` says "this must never happen". The line
above forbids putting a shipment on a truck that arrives after the due day.
Any candidate plan that matches the body is thrown away.

## 5. Aggregates

```prolog
:- truck(T), capacity(T,C), #sum { W,S : assign(S,T), weight(S,W) } > C.
```

`#sum` adds up the weights `W` of all shipments `S` on truck `T`. The pair
`W,S` matters: if two shipments have the same weight, writing only `W` would
count that weight once, because the set `{8, 8}` is just `{8}`.

## 6. Optimisation

```prolog
used(T) :- assign(_,T).
#minimize { C,T : used(T), cost(T,C) }.
```

Out of all valid plans, prefer the ones where the total cost of the trucks
that are used is as low as possible. clingo first finds some plan, then keeps
looking for cheaper ones until it can prove that none exists.

## 7. Externals and assumptions: the part that makes explanations possible

Normally every rule is always on. For explanations we want to switch rules
on and off from Python. That is what this does:

```prolog
constraint(capacity(T)) :- truck(T).
#external enforce(C) : constraint(C).

:- enforce(capacity(T)), truck(T), capacity(T,C), #sum { ... } > C.
```

- `constraint(capacity(t1))` gives the rule instance a name.
- `#external enforce(...)` declares atoms whose truth value is decided from
  outside the program.
- The capacity check only fires when `enforce(capacity(t1))` is true.

In Python we then solve with *assumptions*: "solve, assuming that
`enforce(capacity(t1))`, `enforce(deadline(s3))`, ... are true". If no plan
exists, clingo can report which of these assumptions it needed to show that.
This report is called an **unsatisfiable core**. It is the starting point for
every explanation in this project. See [how-it-works.md](how-it-works.md).

## 8. Running clingo by hand

You can try the model without any Python code of your own (the pip package
of clingo comes with the command line tool, callable as `python -m clingo`):

```bash
python -m clingo src/logex/encodings/plan.lp instances/demo.lp
```

This prints an empty plan, because all `enforce` atoms are false when nobody
switches them on, so no rule is active and shipping nothing is the cheapest
"plan". The small file `all_rules_on.lp` derives every `enforce` atom of the
problem itself (not the user decisions):

```bash
python -m clingo src/logex/encodings/plan.lp src/logex/encodings/all_rules_on.lp instances/demo.lp
```

You should see `assign(s1,t1) assign(s2,t1) ...`, `Optimization: 1200` and
`OPTIMUM FOUND`. With `instances/infeasible.lp` instead, clingo answers
`UNSATISFIABLE`, but without saying why. Saying why is what the Python part
of this project adds.

## Further reading

- Potassco (the team behind clingo): https://potassco.org
- Gebser, Kaminski, Kaufmann, Schaub: *Answer Set Solving in Practice*,
  Morgan & Claypool, 2012. The standard textbook.
- clingo Python API: https://potassco.org/clingo/python-api/current/
