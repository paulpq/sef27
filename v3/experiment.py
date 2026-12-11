"""Reproducere offline. Rulează python3 v3/experiment.py din directorul proiectului."""
import csv
import sys
from datetime import date, timedelta
from itertools import combinations, product
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from robust import UNIT_COST, RATE, REFERENCE, enumerate_orders, priority_feasible
from studiu import HORIZON, YEARS, optimize

BUDGET = 6_000_000
REGIMES = ['rece', 'mediu', 'bland']
METHODS = ['specific', 'energie', 'uniform', 'zonal', 'sezonier', 'minimax']
# Pondere ipotetică a cogenerării la margine. Linii CET, Vest, Sud.
MIX = np.array([[.25, .75, 1.], [0., .50, 1.], [0., 0., .25]])
GAS = 1.40


def totals(matrix, orders):
    """Adunare pe coloane pentru a limita memoria temporară la un vector."""
    net = np.zeros(len(orders))
    for column, values in enumerate(matrix):
        net += values[orders[:,column]]
    return net


def read(name):
    with (HERE / name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (HERE / name).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def seasons():
    rows = read('temperaturi.csv')
    obs = {date.fromisoformat(r['data']): int(r['zecimi_C'])/10 for r in rows}
    assert len(obs) == len(rows)
    data = {}
    records = []
    for year in range(2001, 2026):
        start = date(year-1, 10, 1)
        days = (date(year, 5, 1) - start).days
        t = np.array([obs.get(start + timedelta(days=k), np.nan) for k in range(days)])
        valid = np.isfinite(t)
        missing = int((~valid).sum())
        if missing:
            assert year > 2015 and missing <= 7
            indices = np.arange(days)
            t = np.interp(indices, indices[valid], t[valid])
        active = t[t < 14]
        hdd = (20-active).sum()
        data[year] = active
        records.append(dict(final=year, zile=days, lipsa=missing, zile_active=len(active),
                            HDD20=hdd, set='referinta' if year <= 2015 else 'test'))
    save('sezoane.csv', records)
    return data, records


def geometry(rows):
    area = np.array([float(row['total_m2']) for row in rows])
    levels = np.array([int(row['niveluri']) for row in rows])
    footprint = area / .85 / levels
    width = 12
    facade = 2 * (width + footprint/width) * levels * 2.9
    opaque = .78 * facade
    cost = np.rint(opaque * UNIT_COST).astype(int)
    return area, levels, footprint, facade, opaque, cost


def model(rows, weather, panel=1.4, stone=1.2, air=.5, gains=3., conductivity=.04, cutoff=14.):
    area, levels, footprint, facade, opaque, cost = geometry(rows)
    wall = np.array([{'panouri':panel, 'calcar':stone}[r['perete_model']] for r in rows])
    other = (1.8+.45)*footprint + .22*facade*2.56 + air*1.2*1000/3600*area*2.9
    coef = np.stack([other + opaque*wall, other + opaque/(1/wall+.1/conductivity)])
    # Puteri medii zilnice în W, apoi kWh pe sezon și clasă termică.
    raw = []
    for temp in weather.values():
        loads = np.maximum(0, (20-temp[:,None,None])*coef - gains*area) * 24/1000
        loads *= (temp[:, None, None] < np.asarray(cutoff))
        bins = np.digitize(temp, [-5.,5.])
        raw.append(np.stack([loads[bins == b].sum(axis=0) for b in range(3)], axis=-1))
    raw = np.array(raw)
    before = raw[:,0].sum(axis=-1)
    factor = REFERENCE * area.sum() / before[:15].sum(axis=1).mean()
    saved = raw[:,0]-raw[:,1]
    assert saved.min() >= -1.e-7
    return before, saved, factor


def supply(ratio=2., power=.4, mix=MIX):
    gas = (1-mix)/.9 + mix*(1+power)/.8
    lost = mix*power
    return GAS*(gas-ratio*lost), gas, lost


def schedule_values(income, cost, horizon=HORIZON):
    # Pentru un an de start amânarea elimină exact primele fluxuri de economii.
    discount = (1.+RATE)**(-np.arange(horizon+1))
    annuity = np.array([discount[y+1:].sum() for y in range(YEARS)])
    return income[:,None]*annuity - cost[:,None]*discount[:YEARS]


def group_income(heat, prices, zones):
    return np.sum(heat*prices[zones], axis=1)


def plan_text(order, keys):
    return ' / '.join(' '.join(keys[order==y]) for y in range(YEARS))


def design(train, cost, zones, orders, simple):
    prices = supply()[0]
    income = group_income(train, prices, zones)
    amount = train.sum(axis=1)
    common = amount * income.sum()/amount.sum()
    annual = np.array([income[zones==z].sum()/amount[zones==z].sum() for z in range(3)])
    options = [*simple]
    for predicted in [common, amount*annual[zones], income]:
        options.append(totals(schedule_values(predicted,cost), orders).argmax())
    # Maxim al regretului pe colțurile dreptunghiului preț relativ × raport electric.
    worst = np.zeros(len(orders))
    for ratio, power in product([1.5,2.5],[.25,.50]):
        benefit = group_income(train, supply(ratio,power)[0], zones)
        value = totals(schedule_values(benefit,cost), orders)
        worst = np.maximum(worst, value.max()-value)
    options.append(worst.argmin())
    return np.array(options)


def evaluate(heat, prices, cost, zones, orders, options, horizon=HORIZON):
    value = schedule_values(group_income(heat,prices,zones),cost,horizon)
    net = totals(value,orders)
    actual = net[options]
    return dict(**{m:round(v,4) for m,v in zip(METHODS, actual)}, optim=net.max(),
                avantaj_zonal=actual[3]-actual[2], aport_regim=actual[4]-actual[3],
                avantaj_total=actual[4]-actual[2], avantaj_robust=actual[5]-actual[2])


def zone_cases():
    for south in range(12):
        for west in combinations([i for i in range(12) if i!=south], 2):
            zones = np.zeros(12,dtype=int)
            zones[south] = 2
            zones[list(west)] = 1
            yield zones


def main():
    rows = read('catalog.csv')
    ids = np.array([r['id'] for r in rows])
    area, levels, footprint, facade, opaque, cost = geometry(rows)
    weather, years = seasons()
    hdd = np.array([r['HDD20'] for r in years])
    complete = np.array([r['lipsa']==0 for r in years])
    before, saved, scale = model(rows, weather)
    train = scale*saved[:15].mean(axis=0)
    test = scale*saved[15:].mean(axis=0)
    clean = scale*saved[15:][complete[15:]].mean(axis=0)
    baseline = before[:15].mean(axis=0)*scale
    assert abs(baseline.sum()/area.sum()-REFERENCE)<1e-8
    details = []
    for i,row in enumerate(rows):
        details.append(dict(**row, arie_opaca=opaque[i], cost_lei=cost[i],
                            initial_ref=baseline[i], initial_test=before[15:,i].mean()*scale,
                            q_ref=train[i].sum(), q_test=test[i].sum(),
                            reducere_pct=100*train[i].sum()/baseline[i],
                            pret_prag=cost[i]/(train[i].sum()*sum(1.05**(-k) for k in range(1,16)))))
    save('tipuri.csv', details)
    for i,year in enumerate(years):
        year['initial_kWh_m2'] = before[i].sum()*scale/area.sum()
        year['economii_MWh'] = saved[i].sum()*scale/1000
        for j,key in enumerate(REGIMES):
            year[key] = saved[i,:,j].sum()*scale/1000
    save('sezoane.csv', years)

    # Comparație descriptivă pe secțiuni cu 9 niveluri, înainte de echilibrare.
    pilot = read('pilot.csv')
    qspec = before[15] / area / hdd[15] / .001163
    site = np.array([float(r['kcal_m2_Kzi']) for r in pilot])
    checks = []
    for i in np.where(levels==9)[0]:
        checks.append(dict(id=ids[i], referinta=site.mean(), brut=qspec[i], ajustat=qspec[i]*scale,
                           abatere_pct=100*(scale*qspec[i]/site.mean()-1)))
    save('control_extern.csv',checks)

    orders = enumerate_orders(cost, BUDGET)
    simple = [priority_feasible(orders, baseline/area), priority_feasible(orders, train.sum(axis=1)/cost)]
    prices, gas, lost = supply()
    print('Factor, cost, calendare', scale, cost.sum(), len(orders))
    print('Pilot, model brut, ajustat',site.mean(),qspec[levels==9].mean(),qspec[levels==9].mean()*scale)
    layouts, mix_tests, plans, frozen = [], [], [], []
    for zones in zone_cases():
        key = dict(Sud=ids[zones==2][0],Vest=' '.join(ids[zones==1]))
        options = design(train,cost,zones,orders,simple)
        frozen.append((zones,options))
        result = evaluate(test,prices,cost,zones,orders,options)
        trimmed = evaluate(clean,prices,cost,zones,orders,options)
        reference = evaluate(train,prices,cost,zones,orders,options)
        layouts.append(dict(**key,**result,avantaj_ref=reference['avantaj_total'],
                            avantaj_complet=trimmed['avantaj_total'],
                            schimbare=int(options[2]!=options[4]),
                            schimbare_regim=int(options[3]!=options[4])))
        for label,idx in zip(METHODS,options):
            energy = test*(HORIZON-orders[idx])[:,None]
            plans.append(dict(**key, strategie=label, calendar=plan_text(orders[idx],ids),
                              MWh=energy.sum()/1000, gaz_MWh=(energy*gas[zones]).sum()/1000,
                              electric_MWh=(energy*lost[zones]).sum()/1000, VAN=result[label]))
        for ratio in [1.5,1.75,2.,2.25,2.5]:
            varied = evaluate(test,supply(ratio)[0],cost,zones,orders,options)
            mix_tests.append(dict(**key,raport=ratio,**varied))
    assert len(layouts)==660
    save('amplasari_v3.csv',layouts)
    save('preturi.csv',mix_tests)
    # Prag de indiferență pentru diferența medie și calendarele deja fixate.
    differences = np.array([r['avantaj_total'] for r in mix_tests]).reshape(-1,5)
    step = np.diff(differences,axis=1)
    assert np.abs(step-step[:,0:1]).max() < .01
    mean = differences.mean(axis=0)
    break_even = 1.5 - mean[0]/(mean[-1]-mean[0])
    print('Prag raport prețuri',break_even)
    save('calendare.csv',plans)
    # Verificare independentă prin contabilizarea fluxurilor fizice și financiare.
    for row in plans:
        order = {key:y for y,group in enumerate(row['calendar'].split(' / ')) for key in group.split()}
        start = np.array([order[k] for k in ids])
        zone = np.array([2 if k==row['Sud'] else int(k in row['Vest'].split()) for k in ids])
        flow = test*(HORIZON-start[:,None])
        assert abs(flow.sum()/1000-row['MWh']) < 1.e-6
        npv = 0.
        for y in range(HORIZON):
            yearly = test * (start<=y)[:,None]
            net = GAS*((yearly*gas[zone]).sum()-2*(yearly*lost[zone]).sum())
            npv += (net/(1+RATE)-cost[start==y].sum())/(1+RATE)**y
        assert abs(npv-row['VAN']) < .01

    # Control de identitate și verificare MILP, pentru fiecare poziție posibilă în Sud.
    for zones, options in frozen[::55]:
        for ratio in [1.5,2.,2.5]:
            v = schedule_values(group_income(test,supply(ratio)[0],zones),cost)
            milp_plan = optimize(v,cost,BUDGET,mandatory=True)
            assert abs((milp_plan*v).sum()-totals(v,orders).max()) < .01
    control = schedule_values(train.sum(axis=1)*1.4/.9,cost)
    for zones,options in frozen:
        uniform = group_income(train,supply(mix=np.zeros_like(MIX))[0],zones)
        np.testing.assert_allclose(schedule_values(uniform,cost),control)

    # Fiecare combinație fizică este evaluată pe aceleași calendare deja alese.
    physical = []
    for panel, stone, air, gains, conductivity in product([1.12,1.68],[.96,1.44],
                                                         [.3,.7],[1.5,4.5],[.035,.045]):
        _, alternative, adjustment = model(rows,weather,panel,stone,air,gains,conductivity)
        actual = alternative[15:].mean(axis=0)*adjustment
        deltas = []
        for zones, options in frozen:
            v = schedule_values(group_income(actual,prices,zones),cost)
            selected = totals(v, orders[options])
            deltas.append(selected[4]-selected[2])
        physical.append(dict(U_panou=panel,U_calcar=stone,aer=air,aport=gains,lambda_W_mK=conductivity,
                             mediana=np.median(deltas),medie=np.mean(deltas),
                             pozitiv=sum(np.array(deltas)>.01),negativ=sum(np.array(deltas)<-.01)))
    save('fizica.csv',physical)

    # Descompunere independentă a mecanismului. Dacă toate zilele sunt active
    # la ambele stări, aporturile dispar din diferența de consum.
    variants = []
    for title, gain, adjust in [('standard',3.,True), ('brut',3.,False),
                                 ('ridicat',8.,True), ('eterogen',np.repeat([2.,8.,6.,4.],3),True),
                                 ('oprire_A',3.,True), ('oprire_B',3.,True)]:
        thresholds = {'oprire_A':[10,12,14,12], 'oprire_B':[14,12,10,12]}
        cutoff = np.repeat(thresholds.get(title,[14]*4),3)
        _, profiles, factor = model(rows,weather,gains=gain,cutoff=cutoff)
        if not adjust:
            factor = 1.
        training = profiles[:15].mean(axis=0)*factor
        testing = profiles[15:].mean(axis=0)*factor
        weights = training / training.sum(axis=1,keepdims=True)
        if title == 'standard':
            assert np.max(np.ptp(weights,axis=0)) < 1e-10
        for key, (zones, options) in enumerate(frozen):
            income = group_income(training,prices,zones)
            annual = training.sum(axis=1)
            mean = np.bincount(zones,weights=income) / np.bincount(zones,weights=annual)
            calendars = []
            for estimate in (annual*income.sum()/annual.sum(),annual*mean[zones],income):
                calendars.append(totals(schedule_values(estimate,cost),orders).argmax())
            if title=='standard':
                assert np.array_equal(calendars,options[2:5])
            net = totals(schedule_values(group_income(testing,prices,zones),cost),orders[calendars])
            variants.append(dict(model=title,Sud=layouts[key]['Sud'],Vest=layouts[key]['Vest'],
                                 factor=factor, amplitudine_max_pp=100*np.ptp(weights,axis=0).max(),
                                 schimbare_regim=int(calendars[1]!=calendars[2]),
                                 aport_regim=net[2]-net[1],avantaj_total=net[2]-net[0],
                                 VAN_sezonier=net[2]))
    save('profiluri.csv',variants)

    # Rentabilitate individuală: verificarea rentabilității cu aceeași durată pentru toate cazurile.
    viability = []
    for horizon in (15,20,30):
        for i,row in enumerate(rows):
            for z,label in enumerate(['CET','Vest','Sud']):
                income = test[i] @ prices[z]
                net = income*sum(1.05**(-y) for y in range(1,horizon+1))-cost[i]
                viability.append(dict(id=row['id'],zona=label,ani=horizon,VAN=net))
    save('rentabilitate.csv',viability)
    save('parametri.csv',[dict(prag_pret=break_even,factor=scale,calendare=len(orders),buget=BUDGET,
                                cost=cost.sum(),sezoane_complete=sum(complete),observatii=len(read('temperaturi.csv')))])


if __name__ == '__main__':
    main()
