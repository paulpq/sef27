"""Generează fișa tehnică a rulării de referință din tabelele CSV."""
import csv
from hashlib import sha256
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

root = Path(__file__).resolve().parent
navy, teal, rust, grey = '#163249', '#00796B', '#ac4323', '#45586a'


def read(name):
    with (root / name).open() as file:
        return list(csv.DictReader(file))


def number(value, places=0):
    return f'{float(value):,.{places}f}'.replace(',', ' ').replace('.', ',')


def label(x, y, value, size=10, color=navy, bold=False, **options):
    fig.text(x, y, value, fontsize=size, color=color, va='top', linespacing=1.4,
             weight='bold' if bold else 'normal', **options)


def page(i, title, detail):
    global fig
    fig = plt.figure(figsize=(8.27, 11.69))
    label(.075, .946, 'CHIȘINĂU    /    MODEL DE SCENARII', 9, teal, True)
    label(.925, .946, f'{i}  /  2', 9, grey, ha='right')
    label(.075, .90, title, 20, navy, True)
    label(.075, .855, detail, 10, grey)
    label(.075, .052, 'Simulare exploratorie • Clădiri sintetice • Calcule și grafice realizate cu asistență AI', 8, grey)


def series(rows, key):
    return [float(row[key]) for row in rows]


def graph(rows, position):
    ax = fig.add_axes(position)
    zone = [row for row in rows if row['strategie'] == 'VAN zonală']
    for key, color, title in [('delta_VAN_lei', teal, 'Reoptimizare la fiecare ecart'),
                              ('avantaj_plan_fix_20_lei', rust, 'Program ales la +20% și păstrat')]:
        ax.plot(series(zone, 'ecart_pct'), [v/1000 for v in series(zone, key)],
                lw=2.2, color=color, label=title)
    ax.axhline(0, color=navy, linewidth=.7)
    ax.grid(axis='y', color='#dce5e9')
    ax.spines[:].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc='upper left')
    ax.tick_params(labelsize=8, length=0)
    ax.set_ylabel('Diferență de VAN (mii lei)', fontsize=9)
    ax.set_xlabel('Ecart Sud − CET, ca procent din valoarea medie', fontsize=9)


# Interpretarea scrisă se referă exclusiv la rularea de referință.
tables = ['rezultate.csv', 'sensibilitate.csv', 'ordine.csv']
digest = sha256(b''.join((root / name).read_bytes() for name in tables)).hexdigest()
if digest != 'dee366eb066fbfbcbf3c3434fd010e588b50097b8aa5a7621a37859e00f2f4b6':
    raise ValueError("Tabelele diferă de referință. Revizuiește interpretarea înainte de export.")


with PdfPages(root / 'Rezultate.pdf') as pdf:
    order = read('ordine.csv')
    case = [r for r in order if float(r['ecart_pct']) == 20]
    page(1, 'Ce câștigăm schimbând ordinea?',
         'Aceleași 12 clădiri renovate în patru ani, cu cel mult 9 milioane lei pe an.\n'
         'Investiție totală de 27,04 milioane lei. Evaluare pe 15 ani la o rată reală de 5%.')
    label(.075, .79, 'Comparație la un ecart ipotetic de +20%', 12, teal, True)
    for x, title in zip([.075, .36, .59, .79], ['Strategie', 'Căldură (MWh)', 'VAN (lei)', 'Δ VAN (lei)']):
        label(x, .753, title, 9, grey, True)
    for i, r in enumerate(case):
        for x, item in zip([.075, .36, .59, .79], [r['strategie'], number(r['caldura_MWh']),
                              number(r['VAN_lei']), number(r['delta_VAN_lei'])]):
            label(x, .724-i*.029, item, 10, teal if i==3 else navy, i==3)
    label(.075, .594, 'Diferența se calculează față de programul optimizat cu valoare uniformă.\n'
          'Căldura reprezintă economia cumulată, fără actualizare.', 9, grey)
    graph(order, [.16, .298, .746, .222])
    label(.075, .221, 'Cât contează o estimare greșită?', 12, teal, True)
    label(.075, .184, 'La +20%, programul zonal aduce un avantaj de 62 882 lei. Ambele valori nete\n'
          'rămân negative. Dacă ecartul real este zero, același program pierde 21 805 lei\n'
          'față de programul uniform. Prima schimbare de ordine pe grila pozitivă apare\n'
          'la +5%, când D3 trece înaintea clădirii D1. Pragul depinde de ipotezele alese.')
    pdf.savefig(fig)
    plt.close(fig)

    page(2, 'Ce se întâmplă dacă putem amâna?',
         'Selecție opțională, cu cel mult 6 milioane lei pe an. O clădire poate rămâne\n'
         'nerenovată pe întregul orizont. Bugetele neutilizate expiră la finalul fiecărui an.')
    free = [r for r in read('rezultate.csv') if int(r['buget']) == 6000000]
    graph(free, [.16, .55, .746, .23])
    label(.075, .472, 'Selecția clădirilor la +20%', 12, teal, True)
    label(.075, .436, 'Modelul uniform amână toate renovările. Cel zonal alege A3 și B3 în primul an,\n'
          'cu o investiție de 4 898 521 lei și o VAN de 16 067 lei. Dacă ecartul real este zero,\n'
          'același program are o VAN de −506 020 lei. Ambele rezultate depind de costuri.')
    label(.075, .348, 'Ipotezele care schimbă rezultatul', 12, teal, True)
    label(.075, .31, 'La o rată de actualizare de 8% sau la economii de căldură cu 20% mai mici,\n'
          'avantajul zonal dispare în testele individuale. Simularea folosește costuri unitare\n'
          'istorice înmulțite cu 1,5 și o valoare medie ipotetică de 1,60 lei/kWh.')
    label(.075, .223, 'Limite de interpretare', 12, teal, True)
    label(.075, .185, 'Ecartul măsoară diferența de cost evitat între Sud și CET. La +20% diferența\n'
          'este de 0,32 lei/kWh. Vest se află la un sfert din distanța dintre cele două valori.\n'
          'Datele publice descriu conectarea circuitelor. Diferențele de cost sunt simulate,\n'
          'iar clădirile reprezintă cazuri ipotetice, fără adrese atribuite.')
    pdf.savefig(fig)
    plt.close(fig)
