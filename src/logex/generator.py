"""Random instances for the evaluation.

How an instance is built:

1. Pick a handful of routes (origin -> destination).
2. Spread the trucks over the routes. Each truck gets an arrival day and
   is certified for hazardous goods with some probability.
3. Create the shipments. A shipment's due day is never earlier than the
   earliest truck on its route, and a shipment is only hazardous if its
   route has a certified truck that arrives in time. So every single
   shipment *could* be delivered on its own.
4. Give the trucks capacity. The ``slack`` parameter says how much
   capacity a route gets compared to the weight on it: 1.5 means 50 %
   spare capacity, 1.0 means just enough in total.

Even with enough capacity in total, an instance can still have no plan,
for example when many urgent shipments compete for the one early truck.
That is intended: it gives a realistic mix of solvable and unsolvable
cases, and the unsolvable ones are exactly where explanations matter.
"""

from __future__ import annotations

import math
import random

from .instance import Instance

SITES = ["hamburg", "bremen", "toulouse", "seville", "getafe",
         "filton", "stade", "nantes", "broughton", "saint_nazaire"]

HAZARDOUS_SHARE = 0.15
CERTIFIED_SHARE = 0.4
LAST_DAY = 6


def random_instance(n_shipments: int, n_trucks: int, seed: int = 0,
                    slack: float = 1.4) -> Instance:
    rng = random.Random(seed)

    # 1. routes
    n_routes = max(2, n_trucks // 3)
    routes: list[tuple[str, str]] = []
    while len(routes) < n_routes:
        a, b = rng.sample(SITES, 2)
        if (a, b) not in routes:
            routes.append((a, b))

    # 2. trucks (capacity comes later, once we know the demand)
    truck_routes = routes + [rng.choice(routes) for _ in range(n_trucks - n_routes)]
    trucks = []
    for j, r in enumerate(truck_routes, start=1):
        trucks.append({"name": f"t{j}", "route": r,
                       "arrives": rng.randint(1, 5),
                       "certified": rng.random() < CERTIFIED_SHARE})

    # 3. shipments
    shipments = []
    demand = {r: 0 for r in routes}
    for i in range(1, n_shipments + 1):
        r = rng.choice(routes)
        on_route = [t for t in trucks if t["route"] == r]
        earliest = min(t["arrives"] for t in on_route)
        due = rng.randint(earliest, LAST_DAY)
        can_be_hazardous = any(t["certified"] and t["arrives"] <= due for t in on_route)
        w = rng.randint(2, 12)
        demand[r] += w
        shipments.append({"name": f"s{i}", "route": r, "weight": w, "due": due,
                          "hazardous": can_be_hazardous and rng.random() < HAZARDOUS_SHARE})

    # 4. capacities, scaled to the demand on each route
    per_route = {r: truck_routes.count(r) for r in routes}
    for t in trucks:
        share = demand[t["route"]] * slack / per_route[t["route"]]
        t["capacity"] = max(12, math.ceil(share * rng.uniform(0.8, 1.2)))
        # bigger and faster trucks cost more
        t["cost"] = 100 + 10 * t["capacity"] + 30 * (6 - t["arrives"]) + rng.randint(0, 40)

    # write the facts
    lines = [f"% random instance: {n_shipments} shipments, {n_trucks} trucks, "
             f"seed {seed}, slack {slack}"]
    for s in shipments:
        n, (a, b) = s["name"], s["route"]
        lines.append(f"shipment({n}). weight({n},{s['weight']}). origin({n},{a}). "
                     f"destination({n},{b}). due({n},{s['due']}).")
        if s["hazardous"]:
            lines.append(f"hazardous({n}).")
    for t in trucks:
        n, (a, b) = t["name"], t["route"]
        lines.append(f"truck({n}). capacity({n},{t['capacity']}). route({n},{a},{b}). "
                     f"arrives({n},{t['arrives']}). cost({n},{t['cost']}).")
        if t["certified"]:
            lines.append(f"certified({n}).")

    return Instance("\n".join(lines) + "\n",
                    name=f"random_{n_shipments}x{n_trucks}_seed{seed}")
