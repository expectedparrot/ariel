from copy import deepcopy
import random

import pytest

from ariel.common import ArielError
from ariel.example import specification, valuations
from ariel.rent import solve, verify


def test_worked_example():
    result = solve(specification(), valuations())
    assert result["assignment"] == {"alice": "garden", "bob": "large", "claire": "quiet"}
    assert result["verification"]["passed"]
    assert result["verification"]["minimum_utility"] == pytest.approx(1150 / 3)
    assert sum(round(p * 100) for p in result["settlement_prices"].values()) == 300000


def test_two_person_optimality_against_closed_form():
    rng = random.Random(82)
    for _ in range(50):
        spec = specification()
        spec["participants"] = spec["participants"][:2]
        spec["rooms"] = spec["rooms"][:2]
        spec["total_rent"] = 100
        a, b = rng.uniform(0, 100), rng.uniform(0, 100)
        values = {"alice": {"garden": a, "large": 100 - a}, "bob": {"garden": b, "large": 100 - b}}
        # Enumerate both assignments with independently derived interval constraints on garden rent.
        candidates = []
        for a_garden in (True, False):
            garden_value, street_value = (a, 100 - b) if a_garden else (b, 100 - a)
            lower = (100 - street_value)  # Street occupant must not prefer garden.
            upper = garden_value         # Garden occupant must not prefer street.
            if lower <= upper:
                price = min(upper, max(lower, (garden_value - street_value + 100) / 2))
                candidates.append(min(garden_value - price, street_value - (100 - price)))
        actual = solve(spec, values)
        assert actual["verification"]["minimum_utility"] == pytest.approx(max(candidates))
        assert actual["verification"]["passed"]


def test_rounding_is_not_misrepresented_as_exact_fairness():
    spec = specification()
    spec["total_rent"] = 10
    values = {p["id"]: {r["id"]: 10 / 3 for r in spec["rooms"]} for p in spec["participants"]}
    result = solve(spec, values)
    assert result["verification"]["envy_free"]
    assert not result["settlement_verification"]["envy_free"]
    assert result["settlement_verification"]["maximum_envy"] == pytest.approx(.01)
    assert result["settlement_verification"]["budget_balanced"]
    assert result["warnings"]


def test_verifier_detects_wrong_prices_and_assignment():
    spec, values = specification(), valuations()
    result = solve(spec, values)
    wrong = dict(result["prices"])
    wrong["garden"] += 1000
    wrong["large"] -= 1000
    assert not verify(spec, values, result["assignment"], wrong)["passed"]
    wrong_assignment = dict(result["assignment"], alice="quiet")
    with pytest.raises(ArielError):
        verify(spec, values, wrong_assignment, result["prices"])


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1, True, "1400"])
def test_invalid_values_rejected(bad):
    values = valuations()
    values["alice"]["garden"] = bad
    with pytest.raises(ArielError):
        solve(specification(), values)


def test_missing_values_and_unsupported_constraints():
    values = valuations()
    del values["alice"]["garden"]
    with pytest.raises(ArielError):
        solve(specification(), values)
    spec = specification()
    spec["budgets"] = {"alice": 900}
    with pytest.raises(ArielError, match="Unsupported"):
        solve(spec, valuations())


def test_input_order_does_not_change_tie_selection():
    spec = specification()
    result = solve(spec, valuations())
    reordered = deepcopy(spec)
    reordered["rooms"].reverse()
    reordered["participants"].reverse()
    again = solve(reordered, valuations())
    assert result["prices"] == again["prices"]
    assert result["assignment"] == again["assignment"]
