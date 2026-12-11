# Mold SEF 2027 · Renovarea termică a clădirilor

**Optimizarea multianuală a renovării termice a clădirilor racordate la termoficare pe baza costului marginal evitat al furnizării căldurii (studiu de caz în Chișinău)**

Științe aplicate · Energetică și termotehnică

## Versiunea curentă

- [Diagnostic V3, grafice și tabelul celor 12 variante de bloc](v3/Diagnostic-v3.pdf)
- [Metoda, ipotezele și proveniența datelor](v3/Date-si-metoda.txt)
- [Catalogul seriilor 135, 1-464 MC, 111-143 și 102](v3/catalog.csv) și [estimările termice](v3/tipuri.csv)
- [Temperaturi NOAA](v3/temperaturi.csv), [observații din proiectul-pilot](v3/pilot.csv) și [control extern](v3/control_extern.csv)
- [Calendare](v3/calendare.csv), [repartizări](v3/amplasari_v3.csv), [prețuri](v3/preturi.csv), [profiluri](v3/profiluri.csv) și [rentabilitate](v3/rentabilitate.csv)
- [Evidența asistenței AI și extras din solicitări](v3/Jurnal-AI.txt)
- [Dosar de înscriere și formulare](inscriere/README.md)

Programul compară calendare de renovare în condiții simulate. Geometria fațadelor, circuitele clădirilor și răspunsul marginal al centralelor sunt ipoteze. Controlul extern privește consumul inițial. În simularea ajustată, intensitatea termică a variantelor de nouă niveluri se află cu aproximativ 33% sub media celor patru secțiuni observate.

## Reproducere pe macOS sau Linux

Comenzile se execută din rădăcina proiectului. Mediul verificat folosește Python 3.14 și versiunile din requirements.txt.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python v3/experiment.py
.venv/bin/python v3/figuri.py
```

Programul rescrie tabelele de rezultate din v3 și generează [PDF-ul](v3/Diagnostic-v3.pdf). Pe macOS îl poți deschide cu `open v3/Diagnostic-v3.pdf`. Toate intrările pentru rularea offline sunt incluse. [Experimentul](v3/experiment.py) importă funcții din [studiu.py](studiu.py) și [robust.py](robust.py).

## Iterații anterioare

[Prototipul V1](Citeste.txt) și [analiza V2](Metoda-v2.txt) folosesc geometrii sintetice și ipoteze diferite. Identificatorii clădirilor se interpretează în interiorul fiecărei versiuni. Fișierele lor de intrare și ieșire se află în rădăcina proiectului.
