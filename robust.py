"""Compară ordini de renovare la costuri zonale incerte. Date în lei și kWh."""
import csv
from itertools import combinations, product

import numpy as np
from studiu import ROOT, YEARS, HORIZON, ZONES, envelope, optimize, save_table

UNIT_COST = 997
CAP = 4_500_000
REFERENCE = 104.1
PRICE = 1.6
RATE = 0.05
INTERVAL = (-0.10, 0.30)


def load_cases():
    with (ROOT / 'cladiri.csv').open(encoding='utf-8') as file:
        data = [envelope(row) for row in csv.DictReader(file)]
    areas = np.array([b['initial_kWh'] / b['intensitate'] for b in data])
    intensity = np.array([b['intensitate'] for b in data])
    scale = REFERENCE / np.average(intensity, weights=areas)
    for b in data:
        b['raport'] = scale
        b['cost_lei'] = round(b['perete_m2'] * UNIT_COST)
        for key in ('initial_kWh', 'final_kWh', 'economie_kWh'):
            b[key + '_ajustat'] = b[key] * scale
    return data


def enumerate_orders(cost, cap):
    """Partiții în patru loturi anuale. O singură intrare pentru fiecare calendar."""
    masks = np.arange(1 << len(cost))
    bits = 1 << np.arange(len(cost))
    included = (masks[:, None] & bits) != 0
    sums = included @ cost
    batches = masks[sums <= cap]
    solutions = []

    def extend(remaining, year, chosen):
        if year == YEARS - 1:
            if sums[remaining] <= cap:
                solutions.append(chosen + [remaining])
            return
        possible = batches[(batches & remaining) == batches]
        left = remaining ^ possible
        for subset in possible[sums[left] <= (YEARS - year - 1) * cap]:
            extend(remaining ^ subset, year + 1, chosen + [subset])

    extend(masks[-1], 0, [])
    if not solutions:
        raise ValueError('Buget insuficient pentru portofoliul obligatoriu')
    orders = included[np.array(solutions)].argmax(axis=1)
    assert len(np.unique(orders, axis=0)) == len(orders)
    for year in range(YEARS):
        assert ((orders == year) @ cost <= cap).all()
    return orders


def values(cost, heat, zones, west=0.25, rate=RATE, price=PRICE):
    # VAN(i,y,d) = constant(i,y) + d * slope(i,y)
    weights = np.array([0., west, 1.])[zones]
    exposure = weights - np.average(weights, weights=heat)
    factors = (1 + rate) ** -np.arange(HORIZON + 1, dtype=float)
    annuity = np.array([factors[y+1:].sum() for y in range(YEARS)])
    benefits = price * heat[:, None] * annuity
    return benefits - cost[:, None] * factors[:YEARS], benefits * exposure[:, None]


def totals(matrix, orders):
    return matrix[np.arange(orders.shape[1]), orders].sum(axis=1)


def decision(base, slope, interval=INTERVAL):
    """Pragul pozitiv exact și decizia minimax pentru o familie de funcții afine."""
    common = base.argmax()
    better = slope - slope[common] > 1e-7
    threshold = None
    if better.any():
        threshold = np.min((base[common]-base[better]) / (slope[better]-slope[common]))
    low, high = [base + d*slope for d in interval]
    losses = np.maximum(low.max()-low, high.max()-high)
    robust = losses.argmin()
    informed = (base + .20*slope).argmax()
    return common, informed, robust, losses, threshold


def priority_feasible(orders, scores):
    # Pentru fiecare prioritate păstrăm anul cel mai timpuriu încă fezabil.
    choices = np.arange(len(orders))
    for i in np.argsort(-np.round(scores, 10), kind='stable'):
        years = orders[choices, i]
        choices = choices[years == years.min()]
    return choices[0]


def describe(orders, names, index):
    return {f'an_{y+1}': ' '.join(names[orders[index] == y]) for y in range(YEARS)}


def main():
    data = load_cases()
    save_table('date_ajustate.csv', data)
    names = np.array([b['id'] for b in data])
    zone = np.array([ZONES.index(b['zona']) for b in data])
    cost = np.array([b['cost_lei'] for b in data])
    heat = np.array([b['economie_kWh_ajustat'] for b in data])
    walls = np.array([b['perete_m2'] for b in data])
    intensity = np.array([b['intensitate'] for b in data])
    orders = enumerate_orders(cost, CAP)
    intercept, gradient = values(cost, heat, zone)
    base, slope = totals(intercept, orders), totals(gradient, orders)
    common, informed, robust, losses, threshold = decision(base, slope)
    print('Calendare, prag, factor', len(orders), threshold, data[0]['raport'])
    # Verificare cu optimizatorul MILP al primei versiuni.
    for gap in (-.10, 0, threshold, .20, .30):
        v = intercept + gap*gradient
        plan = optimize(v, cost, CAP, mandatory=True)
        assert abs((v*plan).sum() - (base + gap*slope).max()) < .01
    for gap in (threshold - 1e-5, threshold + 1e-5):
        score = base + gap*slope
        assert bool(score.max()-score[common] > 1e-6) == bool(gap > threshold)

    strategies = {
        'Consum specific': priority_feasible(orders, intensity),
        'kWh/lei': priority_feasible(orders, heat/walls),
        'Uniform': common, 'Zonal +20%': informed, 'Minimax': robust
    }
    # Grila este folosită pentru alegerea acestei strategii. Testul CHP rămâne separat.
    stress = []
    worst = np.zeros(len(orders))
    all_losses = []
    for price, rate, performance, west, gap in product(
            [1.2, 1.6, 2.], [.03,.05,.08], [.8,1.,1.2], [0,.25,.5], [-.10,0,.10,.20,.30]):
        a, b = values(cost, heat*performance, zone, west, rate, price)
        net = totals(a + gap*b, orders)
        regrets = net.max()-net
        all_losses.append(regrets)
        worst = np.maximum(worst, regrets)
        stress.append(dict(pret=price, rata=rate, performanta=performance, vest=west, ecart=gap,
                           **{key: regrets[i] for key,i in strategies.items()}))
    strategies['Minimax 405'] = worst.argmin()
    for row, regrets in zip(stress, all_losses):
        row['Minimax 405'] = regrets[strategies['Minimax 405']]
    save_table('stres.csv', stress)
    records = []
    save_table('diagnostic.csv', [dict(calendare=len(orders), prag_pct=threshold*100,
                                        factor=data[0]['raport'], buget=CAP)])
    for title, index in strategies.items():
        years = orders[index]
        record = dict(strategie=title, cost=int(cost.sum()), MWh=round(heat @ (HORIZON-years)/1000, 2),
                      VAN20=round(base[index]+.20*slope[index], 2),
                      avantaj20=round(base[index]-base[common]+.20*(slope[index]-slope[common]), 2),
                      regret_max=round(losses[index], 2), **describe(orders, names, index))
        for year in range(YEARS):
            record[f'cost_{year+1}'] = cost[years == year].sum()

        records.append(record)
    save_table('strategii.csv', records)

    frontier = []
    for pct in range(-30, 41):
        scenario = base + pct/100*slope
        best = scenario.argmax()
        frontier.append(dict(ecart_pct=pct, VAN_max=scenario[best], **describe(orders,names,best),
                             **{title: scenario[best]-scenario[i] for title,i in strategies.items()}))
    save_table('regrete.csv', frontier)

    # Toate atribuirile 9 CET / 2 Vest / 1 Sud, fără a atribui probabilități.
    assignments = []
    for south in range(len(data)):
        others = [i for i in range(len(data)) if i != south]
        for west in combinations(others, 2):
            zones = np.zeros(len(data), dtype=int)
            zones[list(west)] = 1
            zones[south] = 2
            grad = totals(values(cost, heat, zones)[1], orders)
            uniform, local, safe, regret, limit = decision(base, grad)
            net = base + .20*grad
            assignments.append(dict(Sud=names[south], Vest=' '.join(names[list(west)]),
                prag_pct=None if limit is None else 100*limit,
                avantaj20=net[local]-net[uniform], regret_uniform=regret[uniform],
                regret_zonal=regret[local], regret_minimax=regret[safe]))
    assert len(assignments) == 660
    save_table('amplasari.csv', assignments)

    # Scenarii suplimentare cu creditul energiei electrice pierdute.
    chp = []
    annual_values = np.array([sum(1.05**(-t) for t in range(y+1, HORIZON+1)) for y in range(YEARS)])
    boiler = 1 / .90
    for ratio, electricity, fraction, west in product([.25, .5], [1.5, 2., 2.5], [0., .5, 1.], [0., .5]):
        # Un singur control pentru cazul alimentat exclusiv de cazane.
        if fraction == 0 and chp:
            continue
        # Răspuns ipotetic proporțional la reducerea sarcinii.
        share = np.array([fraction, fraction*(1-west), 0.])[zone]
        fuel = (1-share)*boiler + share*(1+ratio)/.8
        lost = share * ratio
        prices = 1.4*(fuel - lost*electricity)
        mean = np.average(prices, weights=heat)
        a, _ = values(cost, heat, zone, price=mean)
        uniform_net = totals(a, orders)
        optimal_uniform = uniform_net.argmax()
        net = totals(a + (heat*(prices-mean))[:,None]*annual_values, orders)
        winner = net.argmax()
        energy = heat*(HORIZON-orders[winner])/1000
        if fraction == 0:
            assert abs(net.max()-net[optimal_uniform]) < .01
        chp.append(dict(raport_electric_termic=ratio, pret_relativ=electricity, fractie_CET=fraction,
                     vest=west, cost_CET=prices[0], cost_Vest=prices[1], cost_Sud=prices[2],
                     ecart_pct=100*(prices[2]-prices[0])/mean,
                     VAN_optim=net.max(), avantaj_vs_uniform_recalculat=net.max()-net[optimal_uniform],
                     gaz_evitat_MWh=energy@fuel, curent_pierdut_MWh=energy@lost,
                     **{name:net.max()-net[i] for name,i in strategies.items()}))
    save_table('cogenerare.csv', chp)

    # Efectul convenției privind valoarea terminală și al volumului de consum.
    durations = []
    for lifetime, fixed_end, factor in product([15,20,30], [True,False], [data[0]['raport'],1.]):
        years = np.arange(YEARS)
        factors = np.array([sum((1+RATE)**(-t) for t in range(y+1, (lifetime if fixed_end else lifetime+y)+1))
                            for y in years])
        energy = heat * factor / data[0]['raport']
        w = np.array([0.,.25,1.])[zone]
        benefits = PRICE * energy[:,None] * factors
        a = totals(benefits-cost[:,None]/(1+RATE)**years, orders)
        b = totals(benefits*(w-np.average(w,weights=energy))[:,None], orders)
        uniform, local, _, _, limit = decision(a,b)
        net = a+.20*b
        durations.append(dict(ani=lifetime, final_comun=int(fixed_end), factor=factor,
                            VAN20=net[local], avantaj20=net[local]-net[uniform],
                            prag_pct=None if limit is None else 100*limit))
    save_table('durata.csv', durations)

    # Cât de sensibil este pragul la rotunjirea unui buget aproape saturat?
    budget_tests = []
    for limit in (4_400_000, 4_450_000, CAP, 4_550_000, 4_600_000, 4_750_000, 5_000_000):
        schedules = orders if limit == CAP else enumerate_orders(cost, limit)
        a = totals(intercept, schedules)
        b = totals(gradient, schedules)
        uniform, local, _, _, boundary = decision(a,b)
        net = a + .20*b
        budget_tests.append(dict(buget=limit, calendare=len(schedules), prag_pct=100*boundary,
                                 avantaj20=net[local]-net[uniform]))
    save_table('bugete.csv', budget_tests)

    # Care modificare explică diferența față de prima versiune?
    bridge = []
    for unit, scale in product([1039*1.5, UNIT_COST], [1., data[0]['raport']]):
        new_cost = np.rint(walls*unit).astype(int)
        new_heat = np.array([b['economie_kWh'] for b in data])*scale
        a, b = values(new_cost, new_heat, zone)
        for cap in (4_500_000, 6_000_000, 9_000_000):
            for required in (True, False):
                if required and (new_cost.sum() > YEARS*cap):
                    continue
                plans = [optimize(a+gap*b, new_cost, cap, required) for gap in (0,.20)]
                first, second = [(p*(a+.20*b)).sum() for p in plans]
                bridge.append(dict(lei_m2=unit, factor=scale, buget=cap, obligatoriu=int(required),
                                   n_uniform=int(plans[0].sum()), n_zonal=int(plans[1].sum()),
                                   VAN_uniform=first, VAN_zonal=second, avantaj=second-first))
    save_table('comparatii.csv', bridge)


if __name__ == '__main__':
    main()
