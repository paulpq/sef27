"""Fișă de analiză pentru datele de referință. Rulare după robust.py."""
import csv
import hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FuncFormatter

root = Path(__file__).resolve().parent
ink, grey, green, orange, blue = '#152f42','#45596a','#067563','#b34221','#3056a4'
colors = [grey,orange,green,blue]
names = ['Uniform','Zonal +20%','Minimax','Minimax 405']


def table(name):
    with (root / (name+'.csv')).open(encoding='utf-8') as file:
        return list(csv.DictReader(file))


def series(rows,key):
    return np.array([float(row[key]) for row in rows])


def num(value,d=0):
    return f'{float(value):,.{d}f}'.replace(',', ' ').replace('.', ',')


def text(x,y,s,size=10,color=ink,bold=False,**kwargs):
    fig.text(x,y,s,fontsize=size,va='top',linespacing=1.4,color=color,
             fontweight='bold' if bold else 'normal',**kwargs)


def page(i,title,sub):
    global fig
    fig=plt.figure(figsize=(8.27,11.69))
    text(.075,.951,'CHIȘINĂU     /     RENOVARE TERMICĂ                                    ANALIZĂ DE SCENARII',9,green,True)
    text(.92,.951,f'{i} / 4',9,grey,ha='right')
    text(.075,.902,title,19,ink,True)
    text(.075,.856,sub,10,grey)
    text(.075,.05,'Model exploratoriu   •   12 clădiri sintetice   •   Analiză și cod realizate cu asistență AI',8,grey)


def axis(rect):
    ax=fig.add_axes(rect)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,labelsize=8,colors=grey)
    ax.grid(axis='y',color='#dbe3e6',lw=.6)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: num(x)))
    return ax


def row(y,cols,items,color=ink,bold=False):
    for x,item in zip(cols,items):
        text(x,y,item,9,color,bold)


def finish():
    pdf.savefig(fig)
    plt.close(fig)


strategies=table('strategii')
budget=table('bugete')
gaps=table('regrete')
places=table('amplasari')
stress=table('stres')
chp=table('cogenerare')
duration=table('durata')
ref=table('diagnostic')[0]
# Adnotările interpretative descriu configurația de referință.
tables = ['strategii', 'bugete', 'regrete', 'amplasari', 'stres', 'cogenerare', 'durata', 'diagnostic']
signature = hashlib.sha256(b''.join((root / (f+'.csv')).read_bytes() for f in tables)).hexdigest()
if signature != '5272ae0f8bc7e8d8c94998be237173120d6b0d2bd3e89c7ffa56bfd176b3dff8':
    raise ValueError('Revizuiește adnotările pentru configurația nouă.')

with PdfPages(root/'Analiza-Chisinau.pdf') as pdf:
    page(1,'Când se schimbă ordinea renovărilor?',
         'Același portofoliu, patru ani de investiții și cel mult 4,5 milioane lei pe an.\n'
         'Cele 12 clădiri sunt renovate obligatoriu. Fiecare calendar costă 17 295 397 lei.')
    for x,big,small in [(.075,'7 776','calendare fezabile'),(.36,'9,55%','primul prag pozitiv'),(.64,'47 299 lei','avantaj la +20%')]:
        text(x,.78,big,18,green,True)
        text(x,.741,small,9,grey)
    text(.075,.69,'Bugetul schimbă pragul de decizie',13,ink,True)
    text(.075,.659,'Diferența minimă Sud − CET, în procente din costul evitat mediu',9,grey)
    ax=axis([.124,.425,.796,.193])
    x=np.arange(len(budget))
    bars=ax.bar(x,series(budget,'prag_pct'),color=[green if j==2 else '#9bbbc1' for j in x],width=.68)
    ax.set_xticks(x,[num(v/1e6,2) for v in series(budget,'buget')])
    ax.set_xlabel('Plafon anual (milioane lei)',fontsize=9)
    ax.set_ylim(0,36)
    ax.bar_label(bars,[num(v,2)+'%' for v in series(budget,'prag_pct')],fontsize=8,padding=3)
    text(.075,.354,'Ce se schimbă la +20%?',12,green,True)
    cols=[.075,.32,.49,.66,.817]
    row(.315,cols,['Calendar','Anul 1','Anul 2','Anul 3','Anul 4'],grey,True)
    for j,plan in enumerate(strategies[2:4]):
        row(.286-.028*j,cols,[plan['strategie']]+[plan[f'an_{i}'] for i in range(1,5)])
    text(.075,.207,'La un cost evitat mediu de 1,60 lei/kWh, +20% înseamnă o diferență de 0,32 lei/kWh.\n'
         'B3 și C3 avansează în primul an. Valoarea actualizată netă (VAN) crește cu 0,27%\n'
         'din investiția totală. La un plafon de 5 milioane lei, aceeași diferență de cost\n'
         'lasă ordinea optimă neschimbată. Pragurile descriu scenarii simulate.')
    finish()

    page(2,'Cât contează amplasarea clădirilor?',
         'Portofoliul inițial alocă patru cazuri fiecărui circuit. Pentru testul alternativ,\n'
         'ponderile sarcinii de vârf din studiul Termoelectrica sugerează o împărțire 9 / 2 / 1.')
    text(.075,.78,'Avantajul zonal la +20% pentru 660 de repartizări',12,ink,True)
    gains=series(places,'avantaj20')/1000
    ax=axis([.147,.515,.76,.215])
    ax.hist(gains,bins=np.arange(0,60,5),color='#78b3aa',edgecolor='white')
    ax.axvline(np.median(gains),color=ink,lw=1.6,label='Mediană  •  4 878 lei')
    ax.axvline(47.299,color=orange,lw=1.8,label='Alocarea 4 / 4 / 4  •  47 299 lei')
    ax.set_xlabel('Creșterea VAN față de calendarul uniform (mii lei)',fontsize=9)
    ax.set_ylabel('Număr de repartizări',fontsize=9)
    ax.legend(fontsize=8,frameon=False)
    text(.075,.44,'217 repartizări dau același rezultat economic',12,green,True)
    text(.075,.40,'Am mutat pe rând fiecare dintre cele 12 clădiri în Sud și am ales două dintre cele\n'
         '11 rămase pentru Vest. Celelalte nouă au revenit circuitului CET. Pentru fiecare\n'
         'dintre cele 660 de repartizări am recalculat optimul la același buget. În 217 cazuri,\n'
         'avantajul a fost sub un ban. Mediana a reprezentat 0,028% din investiția totală.')
    text(.075,.281,'Cum se interpretează această distribuție',12,green,True)
    text(.075,.242,'Studiul de fezabilitate indică sarcini de vârf de 547,24 MW, 106,96 MW și 83,05 MW\n'
         'pentru CET, Vest și Sud. Rotunjirea ponderilor la 12 poziții este o ipoteză de test.\n'
         'Puterea termică și numărul clădirilor au unități diferite. Repartizările au ponderi\n'
         'egale în experiment, iar frecvențele descriu exclusiv portofoliul sintetic.')
    text(.075,.12,'Date de rețea  •  Studiul de fezabilitate pentru Termoelectrica, 2025, pp. 116–117.',8,grey)
    finish()

    page(3,'Cât costă o estimare greșită?',
         'Regretul este diferența dintre VAN maximă posibilă într-un scenariu și VAN calendarului\n'
         'ales în avans. O valoare mai mică înseamnă o pierdere de oportunitate mai mică.')
    ax=axis([.15,.54,.76,.225])
    for k,color in zip(names,colors):
        ax.plot(series(gaps,'ecart_pct'),series(gaps,k)/1000,label=k,lw=1.9,color=color)
    ax.axvspan(-10,30,color=green,alpha=.055)
    ax.legend(ncol=2,fontsize=8,frameon=False,loc='upper center')
    ax.set_ylim(0,300)
    ax.set_xlabel('Diferența Sud − CET (% din medie)',fontsize=9)
    ax.set_ylabel('Regret (mii lei)',fontsize=9)
    text(.075,.465,'Regret maxim pentru calendarele fixate în avans',12,ink,True)
    cols=[.075,.355,.55,.763]
    row(.422,cols,['Calendar','−10% … +30%','405 scenarii','25 teste CET'],grey,True)
    for j,k in enumerate(names):
        row(.39-j*.029,cols,[k,num(strategies[j+2]['regret_max']),num(max(series(stress,k))),
                              num(max(series(chp,k)))])
    text(.075,.257,'Valori în lei. Minimax limitează cea mai mare pierdere între −10% și +30%.\n'
         'Minimax 405 folosește simultan prețul, rata, performanța, contribuția Vestului și\n'
         'diferența zonală. Cele 25 de teste suplimentare includ electricitatea pierdută la CET.')
    text(.075,.164,'În cele 25 de teste, calendarul zonal are cel mai mic regret maxim dintre cele patru.\n'
         'Calendarul uniform are cel mai mic regret median, de 916 lei. Alegerea depinde\n'
         'de importanța acordată pierderii maxime în raport cu rezultatul tipic.',10,green)
    finish()

    page(4,'Când se recuperează investiția?',
         'Sensibilitate la consum și durata evaluării, cu renovare obligatorie, plafon anual\n'
         'de 4,5 milioane lei, diferență zonală de +20% și rată de actualizare de 5%.')
    text(.075,.781,'VAN a calendarului zonal, în milioane lei',12,ink,True)
    ax=axis([.125,.522,.78,.207])
    x=np.arange(3)
    for j,(label,color) in enumerate([('Model termic inițial',grey),('Consum ajustat',green)]):
        vals=[float(r['VAN20'])/1e6 for r in duration if int(r['final_comun']) and (float(r['factor'])<1)==bool(j)]
        bars=ax.bar(x+.32*(j-.5),vals,width=.31,color=color,label=label)
        ax.bar_label(bars,[num(v,2) for v in vals],padding=2,fontsize=8)
    ax.set_xticks(x,['15 ani','20 de ani','30 de ani'])
    ax.axhline(0,color=ink,lw=.6)
    ax.set_ylim(-4,17)
    ax.legend(fontsize=8,frameon=False,loc='upper left')
    text(.075,.459,'De la 145,7 la 104,1 kWh/m² pe an',12,green,True)
    text(.075,.42,'Raportul Ministerului Energiei indică 104,1 kWh/m² pe an pentru încălzirea\n'
         'apartamentelor din Chișinău. Am aplicat raportul 104,1 / 145,66 și economiilor\n'
         'calculate. Această ipoteză reduce economiile cu 28,5%. Pentru verificarea efectului\n'
         'izolației ar fi necesare măsurători comparabile înainte și după lucrări.')
    text(.075,.304,'Aceeași dată de final sau aceeași durată de exploatare?',12,green,True)
    text(.075,.264,'Cu final comun în anul 15, o clădire renovată în anul 4 produce 12 ani de economii.\n'
         'Dacă fiecare clădire primește 15 ani întregi, VAN ajustată trece de la −2,00 la\n'
         '−1,08 milioane lei. La 20 de ani cu final comun, VAN ajunge la +1,22 milioane lei.')
    text(.075,.158,'Cost de referință  •  997 lei/m² pentru vată minerală de 10 cm, prețuri din 2023.\n'
         'Valoarea căldurii și durata efectivă a economiilor rămân ipoteze. Modelul include\n'
         'investiția și căldura economisită. Rezultatele depind de ipotezele privind prețurile.',9,grey)
    finish()
