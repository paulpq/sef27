"""Reconstruiește extrasul meteo din descărcarea CSV GHCN-Daily a stației."""
import csv
import sys
from pathlib import Path

with open(sys.argv[1], encoding="utf-8-sig") as source:
    observations = []
    for row in csv.DictReader(source):
        day = row['DATE']
        if not '2000-10-01' <= day <= '2025-04-30' or '05' <= day[5:7] <= '09':
            continue
        assert row['STATION'] == 'MD000033815'
        if not row['TAVG'].strip() or row['TAVG_ATTRIBUTES'].split(',')[1].strip():
            continue
        t = int(row['TAVG'])
        if t != -9999:
            observations.append([day,t,row['TAVG_ATTRIBUTES']])

with Path(__file__).with_name('temperaturi.csv').open('w', newline='') as out:
    writer = csv.writer(out)
    writer.writerow(['data','zecimi_C','atribute_NOAA'])
    writer.writerows(observations)
