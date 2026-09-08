"""Maximum-welfare assignment, then maximin envy-free prices (Gal et al., 2017)."""
from __future__ import annotations

import math

import numpy as np
import scipy
from scipy.optimize import linear_sum_assignment, linprog

from .common import ArielError, number, require, validate_preferences, validate_spec

TOLERANCE = 1e-6  # Currency units, not a relative or silently growing tolerance.
REFERENCE = "https://procaccia.info/wp-content/uploads/2017/11/rent.pdf"


def verify(spec, values, assignment, prices, tolerance=TOLERANCE):
    """Recompute feasibility and all envy inequalities without using solver utilities."""
    validate_spec(spec)
    validate_preferences(spec, values)
    pids = [p["id"] for p in spec["participants"]]
    rids = [r["id"] for r in spec["rooms"]]
    require(set(assignment) == set(pids) and set(assignment.values()) == set(rids),
            "Assignment must be a bijection between participants and rooms.")
    require(set(prices) == set(rids), "Price vector must cover every room.")
    for value in prices.values():
        number(value)
    comparisons, utilities = [], {}
    for pid in pids:
        own = assignment[pid]
        utility = values[pid][own] - prices[own]
        utilities[pid] = utility
        for room in rids:
            alternative = values[pid][room] - prices[room]
            comparisons.append({"participant": pid, "own_room": own, "alternative_room": room,
                                "own_utility": utility, "alternative_utility": alternative,
                                "envy": max(0.0, alternative - utility)})
    budget_error = abs(sum(prices.values()) - spec["total_rent"])
    max_envy = max(row["envy"] for row in comparisons)
    nonnegative = min(prices.values()) >= -tolerance
    budget_balanced = budget_error <= tolerance
    envy_free = max_envy <= tolerance
    price_policy_met = spec.get("price_policy", "nonnegative") == "unrestricted" or nonnegative
    return {"passed": budget_balanced and envy_free and price_policy_met,
            "tolerance": tolerance, "budget_balanced": budget_balanced, "budget_error": budget_error,
            "envy_free": envy_free, "maximum_envy": max_envy, "nonnegative_prices": nonnegative,
            "price_policy_met": price_policy_met, "utilities": utilities,
            "minimum_utility": min(utilities.values()), "comparisons": comparisons,
            "scope": "Submitted valuations; quasi-linear utility. Feasibility and envy checked numerically; maximin optimality is solver-reported."}


def settle(prices, total_rent):
    """Largest-remainder rounding balances rent exactly in integer cents."""
    cents = {room: math.floor(price * 100) for room, price in prices.items()}
    remainder = round(total_rent * 100) - sum(cents.values())
    require(0 <= remainder <= len(cents), "Solver prices cannot be rounded to a balanced payment vector.")
    order = sorted(prices, key=lambda room: (-(prices[room] * 100 - cents[room]), room))
    for room in order[:remainder]:
        cents[room] += 1
    return {room: amount / 100 for room, amount in cents.items()}


def solve(spec, values):
    validate_spec(spec)
    validate_preferences(spec, values)
    # Sorting IDs makes input serialization order irrelevant. Record solver version for ties.
    pids = sorted(p["id"] for p in spec["participants"])
    rids = sorted(r["id"] for r in spec["rooms"])
    matrix = np.array([[values[p][r] for r in rids] for p in pids], dtype=float)
    n = len(pids)
    rows, columns = linear_sum_assignment(matrix, maximize=True)
    matching = dict(zip(rows.tolist(), columns.tolist()))
    constraints, bounds = [], []
    for i in range(n):
        own = matching[i]
        # p(own) + t <= v(i, own)
        row = np.zeros(n + 1)
        row[own], row[-1] = 1, 1
        constraints.append(row)
        bounds.append(matrix[i, own])
        for j in range(n):
            if j == own:
                continue
            row = np.zeros(n + 1)
            row[own], row[j] = 1, -1
            constraints.append(row)
            bounds.append(matrix[i, own] - matrix[i, j])
    objective = np.zeros(n + 1)
    objective[-1] = -1
    floor = 0 if spec.get("price_policy", "nonnegative") == "nonnegative" else None
    result = linprog(objective, A_ub=constraints, b_ub=bounds,
                     A_eq=[[1] * n + [0]], b_eq=[spec["total_rent"]],
                     bounds=[(floor, None)] * n + [(None, None)], method="highs")
    if not result.success:
        raise ArielError("infeasible" if result.status == 2 else "solver_failure",
                         "No certified optimal price vector was returned.",
                         {"solver_status": int(result.status), "message": result.message,
                          "price_policy": spec.get("price_policy", "nonnegative"),
                          "hint": "Nonnegative envy-free prices need not exist. An unrestricted-price study explicitly permits subsidies."})
    assignment = {pids[i]: rids[matching[i]] for i in range(n)}
    prices = {room: float(result.x[j]) for j, room in enumerate(rids)}
    checks = verify(spec, values, assignment, prices)
    require(checks["passed"], "Solver output failed independent verification.", "verification_failed", checks)
    rounded = settle(prices, spec["total_rent"])
    settlement_checks = verify(spec, values, assignment, rounded)
    return {"method": "rent-maximin-envy-free-v1", "reference": REFERENCE,
            "assignment": assignment, "prices": prices, "settlement_prices": rounded,
            "verification": checks, "settlement_verification": settlement_checks,
            "solver": {"name": "scipy-highs", "scipy_version": scipy.__version__,
                       "status": "optimal", "minimum_utility": float(result.x[-1]),
                       "assignment_welfare": float(matrix[rows, columns].sum()),
                       "tie_policy": "Sorted participant/room IDs; solver-selected optimum."},
            "assumptions": ["One participant per room", "Quasi-linear utility: room value minus price",
                            "Each participant's nonnegative room valuations sum to total rent",
                            "No budgets, exclusions, shared rooms, or other side constraints"],
            "warnings": ([] if settlement_checks["envy_free"] else
                         ["Cent rounding introduces envy; inspect settlement_verification before using rounded payments."]) +
                        ([] if checks["nonnegative_prices"] else ["Negative prices represent subsidies to a roommate."])}
