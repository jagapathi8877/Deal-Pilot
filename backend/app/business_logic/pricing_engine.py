from decimal import ROUND_CEILING, Decimal
from itertools import product
from math import prod

from ortools.sat.python import cp_model


def minimum_price(cost, margin_bp):
    if cost < 0 or not 0 <= margin_bp < 10000:
        raise ValueError("Invalid cost or margin")
    return (cost * 10000 + 9999 - margin_bp) // (10000 - margin_bp)


def automatic_floor(cost, quoted, margin_bp, discount_bp):
    if quoted <= 0 or not 0 <= discount_bp <= 10000:
        raise ValueError("Invalid price or discount")
    return max(minimum_price(cost, margin_bp), (quoted * (10000 - discount_bp) + 9999) // 10000)


def margin_pct(cost, selling):
    return (Decimal(100) * (selling - cost) / selling).quantize(Decimal(".01"))


def whole_rupee_floor(paise):
    return int((Decimal(paise) / 100).to_integral_value(rounding=ROUND_CEILING))


def inr(paise):
    whole, fraction = divmod(paise, 100)
    head = str(whole)[:-3]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    groups.append(str(whole)[-3:])
    return "₹" + ",".join(groups) + (f".{fraction:02d}" if fraction else "")


def optimize(groups, venue_cost, guests):
    """Exactly one approved current rate per required service, fixed venue and sale price."""
    if not groups or any(not group for group in groups):
        return None

    def cost(item):
        return item["cost_paise"] * (guests if item["per_guest"] else 1)

    if prod(map(len, groups)) <= 960:
        choice = min(product(*groups), key=lambda items: sum(map(cost, items)))
    else:
        model = cp_model.CpModel()
        variables = [[model.new_bool_var(f"choice_{i}_{j}") for j in range(len(g))] for i, g in enumerate(groups)]
        for row in variables:
            model.add_exactly_one(row)
        model.minimize(sum(v * cost(item) for row, g in zip(variables, groups) for v, item in zip(row, g)))
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 2
        if solver.solve(model) != cp_model.OPTIMAL:
            return None
        choice = [next(item for v, item in zip(row, g) if solver.value(v)) for row, g in zip(variables, groups)]
    return venue_cost + sum(map(cost, choice)), list(choice)
