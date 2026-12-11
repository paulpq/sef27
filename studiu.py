"""Experiment de scenarii. Date sintetice, cu repere termice CNED."""
import csv
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

ROOT = Path(__file__).resolve().parent
YEARS = 4
HORIZON = 15
ZONES = ['CET', 'Vest', 'Sud']
BUDGETS = [4_000_000, 6_000_000, 9_000_000]


def save_table(name, records):
    with (ROOT / name).open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


def envelope(row):
    length = float(row['lungime_m'])
    width = float(row['latime_m'])
    floors = int(row['niveluri'])
    glazing = float(row['fractia_geamuri'])
    u_wall = float(row['U_perete'])
    footprint = length * width
    facade = 2 * (length + width) * floors * 3
    opaque = facade * (1 - glazing)
    # Acoperiș, planșeu spre sol, ferestre și ventilare la 0,5 schimburi/h.
    other = (1.8 + 0.45) * footprint + 2.56 * facade * glazing
    other += (1.2 * 1000 / 3600) * 0.5 * footprint * floors * 3
    u_new = 1 / (1 / u_wall + 0.10 / 0.04)
    factor = 3220 * 24 / 1000
    before = (other + opaque * u_wall) * factor
    after = (other + opaque * u_new) * factor
    return dict(id=row['id'], zona=row['zona'], perete_m2=opaque,
                cost_istoric=opaque * 1039, initial_kWh=before, final_kWh=after,
                economie_kWh=before - after, reducere_pct=100 * (1 - after / before),
                intensitate=before / (footprint * floors))


def optimize(values, costs, budget, mandatory=False):
    # O variabilă binară pentru fiecare pereche clădire-an.
    n = len(costs)
    once = np.kron(np.eye(n), np.ones((1, YEARS)))
    annual = np.kron(costs.reshape(1, -1) / budget, np.eye(YEARS))
    minimum = np.zeros(n + YEARS)
    if mandatory:
        minimum[:n] = 1
    limits = LinearConstraint(np.vstack([once, annual]), minimum, 1)
    result = milp(-values.ravel() / 1e6, integrality=1, bounds=Bounds(0, 1),
                  constraints=limits, options={'mip_rel_gap': 0.0})
    if not result.success:
        raise RuntimeError(result.message)
    schedule = result.x.round().reshape(n, YEARS).astype(int)
    assert (schedule.sum(axis=1) <= 1).all()
    assert (costs @ schedule <= budget + 0.01).all()
    return schedule


def priority(scores, costs, budget):
    schedule = np.zeros((len(costs), YEARS), dtype=int)
    remaining = np.full(YEARS, float(budget))
    for i in np.argsort(-np.round(np.asarray(scores), 10), kind='stable'):
        for year in range(YEARS):
            if costs[i] <= remaining[year]:
                schedule[i, year] = 1
                remaining[year] -= costs[i]
                break
    return schedule


def simulate(buildings, budget, gaps, price=1.6, inflation=1.5, performance=1,
             rate=0.05, discount=0, rotation=0, west=0.25, mandatory=False):
    names = [b['id'] for b in buildings]
    costs = np.array([round(b['cost_istoric'] * inflation * (1-discount)) for b in buildings])
    savings = np.array([b['economie_kWh'] for b in buildings]) * performance
    zones = [(ZONES.index(b['zona']) + rotation) % 3 for b in buildings]
    exposure = np.array([0, west, 1])[zones]
    # Centrare ponderată pentru aceeași valoare medie a economiilor disponibile.
    exposure = exposure - np.average(exposure, weights=savings)
    starts = np.arange(YEARS)
    capital = costs[:, None] / (1 + rate) ** starts
    annuity = np.array([sum((1 + rate)**(-t) for t in range(y+1, HORIZON+1))
                        for y in starts])
    heat = savings[:, None] * (HORIZON - starts)

    def values(gap):
        return (savings * price * (1 + gap * exposure))[:, None] * annuity - capital

    common = optimize(values(0), costs, budget, mandatory)
    fixed = optimize(values(0.2), costs, budget, mandatory)
    schedules = {
        'Consum specific': priority([b['intensitate'] for b in buildings], costs, budget),
        'kWh per leu': priority(savings / costs, costs, budget),
        'VAN uniformă': common,
    }
    rows = []
    for gap in gaps:
        actual = values(gap)
        schedules['VAN zonală'] = optimize(actual, costs, budget, mandatory)
        baseline = (common * actual).sum()
        fixed_gain = (fixed * actual).sum() - baseline
        best_gain = (schedules['VAN zonală'] * actual).sum() - baseline
        assert best_gain >= -0.01 and fixed_gain <= best_gain + 0.01
        if gap == 0:
            assert abs(best_gain) < 0.01
        for strategy, plan in schedules.items():
            if mandatory:
                assert (plan.sum(axis=1) == 1).all()
            spent = costs @ plan
            assert max(spent) <= budget + 0.01
            total = (plan * heat).sum() / 1000
            net = (plan * actual).sum()
            record = dict(buget=budget, ecart_pct=round(gap*100, 4), strategie=strategy,
                          investitie_lei=int(spent.sum()), VAN_lei=round(net, 2),
                          delta_VAN_lei=round(net - baseline, 2), caldura_MWh=round(total, 2),
                          gaz_echiv_MWh=round(total/0.9, 2),
                          CO2_echiv_t=round(total/0.9*0.277, 2),
                          avantaj_plan_fix_20_lei=round(fixed_gain, 2))
            for year in starts:
                record[f'an_{year+1}'] = ' '.join(names[i] for i in np.flatnonzero(plan[:, year]))
                record[f'cost_{year+1}'] = int(spent[year])
            rows.append(record)
    return rows


def main():
    with (ROOT / 'cladiri.csv').open() as file:
        buildings = [envelope(row) for row in csv.DictReader(file)]
    save_table('termic.csv', buildings)
    rows = []
    for budget in BUDGETS:
        rows.extend(simulate(buildings, budget, np.arange(-30, 41, 1)/100))
    save_table('rezultate.csv', rows)
    order = simulate(buildings, BUDGETS[-1], np.arange(-30, 41)/100, mandatory=True)
    save_table('ordine.csv', order)
    stress = []
    for key, levels in dict(price=[1.2, 2], inflation=[1, 2], performance=[0.8, 1.1],
                            rate=[0.03, 0.08], discount=[0.05, 0.10, 0.15],
                            rotation=[1, 2], west=[0, 0.5]).items():
        for level in levels:
            for row in simulate(buildings, BUDGETS[1], [0.2], **{key: level}):
                stress.append(dict(parametru=key, valoare=level, **row))
    save_table('sensibilitate.csv', stress)
    for row in rows:
        if row['ecart_pct'] == 20 and row['buget'] == BUDGETS[1]:
            print(row)


if __name__ == '__main__':
    main()
