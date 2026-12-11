"""Exemplu de verificare. Toate datele sunt ilustrative."""
from itertools import product

BUILDINGS = (
    ("A", 120_000, 100),
    ("B", 120_000, 80),
)
BUDGETS = (120_000, 120_000)
HORIZON = 10
DISCOUNT = 0.05


def npv(schedule, heat_values):
    """Investiție la începutul anului, economii la sfârșitul anului."""
    total = 0.0
    for year, (_, cost, savings), value in zip(schedule, BUILDINGS, heat_values):
        if year is None:
            continue
        total -= cost / (1 + DISCOUNT) ** year
        for period in range(year + 1, HORIZON + 1):
            total += savings * value / (1 + DISCOUNT) ** period
    return total


def optimize(heat_values):
    options = (None, *range(len(BUDGETS)))
    feasible = (
        schedule for schedule in product(options, repeat=len(BUILDINGS))
        if all(
            sum(cost for start, (_, cost, _) in zip(schedule, BUILDINGS)
                if start == year) <= budget
            for year, budget in enumerate(BUDGETS)
        )
    )
    return max(feasible, key=lambda schedule: npv(schedule, heat_values))


def describe(schedule):
    return ", ".join(
        f"{name}: anul {year + 1}" if year is not None else f"{name}: omisă"
        for year, (name, _, _) in zip(schedule, BUILDINGS)
    )


def main():
    uniform = optimize((500, 500))
    assert uniform == (0, 1)
    assert optimize((500, 624)) == uniform
    assert optimize((500, 626)) == (1, 0)
    assert abs(npv((0, 1), (500, 625)) - npv((1, 0), (500, 625))) < 1e-7

    print("Date ilustrative. Avantaj VAN față de programul fixat la cost uniform.")
    for value in (500, 600, 625, 650, 700):
        costs = (500, value)
        schedule = optimize(costs)
        advantage = npv(schedule, costs) - npv(uniform, costs)
        print(f"B = {value} lei/Gcal | {describe(schedule)} | avantaj: {advantage:.2f} lei")


if __name__ == "__main__":
    main()
