"""Verificare independentă prin programare dinamică pe submulțimi."""
from functools import lru_cache
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
with (ROOT / 'termic.csv').open() as file:
    buildings = list(csv.DictReader(file))
cost = [round(float(b['cost_istoric']) * 1.5) for b in buildings]
heat = [float(b['economie_kWh']) for b in buildings]
weights = [{'Sud': 1, 'Vest': 0.25, 'CET': 0}[b['zona']] for b in buildings]
mean = sum(q*w for q, w in zip(heat, weights)) / sum(heat)
full = (1 << len(cost)) - 1


def sums(items):
    totals = [0] * (full + 1)
    for mask in range(1, full + 1):
        bit = mask & -mask
        totals[mask] = totals[mask ^ bit] + items[bit.bit_length()-1]
    return totals


capital = sums(cost)


def check(gap):
    income = sums([q*1.6*(1 + gap*(w-mean)) for q, w in zip(heat, weights)])

    @lru_cache(None)
    def value(year, remaining):
        if year == 4:
            return income[full] * sum(1.05**(-i) for i in range(5, 16))
        best = float('-inf')
        subset = remaining
        while True:
            left = remaining ^ subset
            if capital[subset] <= 9e6 and capital[left] <= (3-year)*9e6:
                current = income[full ^ left] / 1.05**(year+1) - capital[subset] / 1.05**year
                best = max(best, current + value(year+1, left))
            if not subset:
                return best
            subset = (subset-1) & remaining

    return value(0, full)


with (ROOT / 'ordine.csv').open() as file:
    for row in csv.DictReader(file):
        gap = float(row['ecart_pct'])
        if gap in (-20, 0, 4, 5, 20, 40) and row['strategie'] == 'VAN zonală':
            calculated = check(gap/100)
            assert abs(calculated - float(row['VAN_lei'])) < 0.01
            print(f'{gap:+.0f}% verificat, VAN {calculated:.2f} lei')
