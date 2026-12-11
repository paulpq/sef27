"""Fișe de diagnostic generate din tabelele versiunii 3."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FuncFormatter
import numpy as np
from experiment import HERE, read, METHODS

ink,grey,green,red,blue = '#142f43','#40596a','#006b61','#a43a23','#2862a1'
labels = ['Consum specific','kWh / leu','Uniform','Zonal anual','Sezonier','Minimax']


def num(x, digits=0):
    return f'{float(x):,.{digits}f}'.replace(',',' ').replace('.',',')


def col(rows,key):
    return np.array([float(r[key]) for r in rows])


def write(x,y,s,size=10,color=ink,bold=False,**kwargs):
    fig.text(x,y,s,fontsize=size,color=color,weight='bold' if bold else 'normal',
             va='top',linespacing=1.45,**kwargs)


def page(n,title,description):
    global fig
    fig=plt.figure(figsize=(8.27,11.69))
    write(.07,.95,'CHIȘINĂU    /    TERMOfICARE'.upper()+'                                     DIAGNOSTIC   •   V3',9,green,True)
    write(.93,.95,f'{n} / 4',9,grey,ha='right')
    write(.07,.90,title,19,ink,True)
    write(.07,.852,description,10,grey)
    write(.07,.053,'Fișă de lucru  •  Cod și grafice generate cu OpenAI Codex în Python / Matplotlib  •  12 dec. 2026',8,grey)


def line(y,xs,values,bold=False,color=ink):
    for x,v in zip(xs,values):
        write(x,y,v,9,color,bold)


def chart(bounds):
    ax=fig.add_axes(bounds)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,labelsize=8,colors=grey)
    ax.grid(axis='y',color='#d9e2e7',lw=.6)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y,_: num(y)))
    return ax


def finish():
    pdf.savefig(fig)
    plt.close(fig)


blocks=read('tipuri.csv')
seasons=read('sezoane.csv')
pilot=read('control_extern.csv')
cases=read('amplasari_v3.csv')
prices=read('preturi.csv')
profiles=read('profiluri.csv')
meta=read('parametri.csv')[0]
with PdfPages(HERE/'Diagnostic-v3.pdf') as pdf:
    page(1,'Blocuri de locuințe din Chișinău',
         'Patru serii constructive din catalogul reprodus de UTM, câte trei variante pe serie.\n'
         'Intervenția simulată este izolarea pereților exteriori cu 10 cm de vată minerală.')
    write(.07,.782,'Caracteristici de catalog și rezultate modelate',12,green,True)
    xs=[.07,.14,.30,.405,.51,.66,.815]
    line(.744,xs,['ID','Serie','Niveluri','Apt.','Total m²','Mii lei','MWh/an'],True,grey)
    for i,b in enumerate(blocks):
        y=.707-.032*i-.014*(i//3)
        line(y,xs,[b['id'],b['serie'],b['niveluri'],b['apartamente'],num(b['total_m2'],1),
                   num(float(b['cost_lei'])/1000),num(float(b['q_test'])/1000,1)],False,ink if i//3%2==0 else green)
    write(.07,.274,'Cum se citesc variantele',12,green,True)
    write(.07,.234,'P, M și T sunt modelate cu panouri prefabricate, iar C cu zidărie de calcar.\n'
          'Catalogul furnizează seria, nivelurile, apartamentele și spațiul total. Geometria\n'
          'fațadelor, materialele exacte și repartizarea pe circuite sunt ipoteze. Ultimele\n'
          'două coloane arată investiția estimată și economia medie în sezoanele de test.')
    write(.07,.126,'UTM, tabelul 3, p. 56  •  CNED, prețuri T2 2023  •  Datele complete se găsesc în tipuri.csv.',8.5,grey)
    finish()

    page(2,'Verificarea consumului de încălzire',
         'Temperaturi zilnice NOAA, stația MD000033815. Fereastra de calcul este octombrie–aprilie.\n'
         'Modelul folosește 15 sezoane de referință și 10 sezoane distincte pentru testare.')
    write(.07,.78,'Economie simulată pentru toate cele 12 variante (MWh/an)',11,green,True)
    ax=chart([.15,.55,.77,.193])
    years=col(seasons,'final')
    ax.bar(years,col(seasons,'economii_MWh'),color=[grey]*15+[green]*10)
    ax.set_xticks([2001,2005,2010,2015,2020,2025])
    ax.set_xlabel('Anul încheierii sezonului',fontsize=9)
    for i,j,c in [(0,15,grey),(15,25,green)]:
        avg=col(seasons,'economii_MWh')[i:j].mean()
        write(.07 if not i else .52,.48,f'{int(years[i])}–{int(years[j-1])}     {num(avg,1)} MWh/an',11,c,True)
    write(.07,.413,'Control extern pentru blocurile cu 9 niveluri',12,green,True)
    write(.07,.377,'Consum specific în kcal/(m²·K·zi), sezonul 2015/16',9,grey)
    for i,(field,label,color) in enumerate([('referinta','N. Costin • 4 secțiuni',ink),('brut','Model brut • 6 variante',blue),
                                           ('ajustat','Model ajustat • 6 variante',green)]):
        value=col(pilot,field).mean()
        write(.07,.337-.043*i,label,10,color)
        fig.add_artist(plt.Rectangle((.43,.32-.043*i),value/100,.017,transform=fig.transFigure,color=color))
        write(.85,.337-.043*i,num(value,2),10,color,True)
    write(.07,.19,'Ajustarea la media de 104,1 kWh/m²/an folosește date pentru întregul oraș.\n'
         'Cele patru secțiuni măsurate aparțin celor două imobile de pe str. N. Costin,\n'
         'nr. 59 și 63/1. Controlul privește consumul anterior echilibrării hidraulice.\n'
         'Efectul izolării pereților rămâne o estimare de model.',9.5)
    finish()

    page(3,'Valoarea economică a amplasării',
         'Toate clădirile se renovează în patru ani, cu maximum 6 milioane lei pe an.\n'
         'Pentru fiecare amplasare, calendarele sunt alese pe referință și evaluate pe test.')
    for x,val,title in [(.07,num(meta['calendare']),'calendare fezabile'),(.38,num(len(cases)),'amplasări 9 / 2 / 1'),
                        (.66,num(float(meta['cost'])/1e6,2)+' mil.','lei investiți')]:
        write(x,.777,val,17,green,True)
        write(x,.741,title,9,grey)
    write(.07,.68,'VAN sezonieră minus VAN uniformă (mii lei)',12,ink,True)
    ax=chart([.148,.417,.762,.222])
    ratios=np.unique(col(prices,'raport'))
    arrays=[col(prices,'avantaj_total')[col(prices,'raport')==v]/1000 for v in ratios]
    ax.fill_between(ratios,[np.percentile(v,10) for v in arrays],[np.percentile(v,90) for v in arrays],
                    color='#d7ebe8',label='Percentilele 10–90')
    ax.plot(ratios,[np.mean(v) for v in arrays],color=green,lw=2,marker='o',label='Media')
    ax.axhline(0,color=ink,lw=.6)
    ax.axvline(float(meta['prag_pret']),color=red,ls='--',lw=1.2)
    ax.set_xticks(ratios,[num(v,2) for v in ratios])
    ax.set_xlabel('Preț electricitate / preț gaz, ambele în lei/kWh',fontsize=9)
    ax.legend(frameon=False,fontsize=8,loc='upper left')
    diff=col(cases,'avantaj_total')
    write(.07,.338,'Raport de prețuri la egalitatea mediilor   '+num(meta['prag_pret'],3),12,red,True)
    write(.07,.30,'Linia punctată marchează pragul calculat pentru calendarele fixate la un raport de 2.\n'
         'Ponderea cogenerării și electricitatea pierdută sunt parametri de scenariu.')
    write(.07,.221,'Raport 2,00    /    Diferența dintre cele două calendare',11,green,True)
    write(.07,.182,f'Medie {num(diff.mean())} lei     •     Mediană {num(np.median(diff))} lei     •     Minim {num(diff.min())} lei\n'
          f'{sum(diff>.01)} valori pozitive, {sum(abs(diff)<=.01)} egalități la un ban și {sum(diff<-.01)} valori negative.\n'
          f'Cele șapte sezoane complete dau o mediană de {num(np.median(col(cases,"avantaj_complet")))} lei.',9.5)
    finish()

    page(4,'Ce adaugă regimul de funcționare?',
         'Costul zonal anual se compară cu trei benzi de temperatură pe circuit. Ambele\n'
         'metode au același buget, același portofoliu și aceeași evaluare a economiilor.')
    write(.07,.78,'Schimbări ale calendarului față de costul anual pe zonă',11,green,True)
    xs=[.07,.496,.725]
    line(.735,xs,['Reglare simulată','Schimbări / 660','Δ VAN medie'],True,grey)
    for i,(key,label) in enumerate([('standard','Oprire comună la 14°C'),('oprire_A','Praguri 10 / 12 / 14 / 12°C'),
                                   ('oprire_B','Praguri 14 / 12 / 10 / 12°C')]):
        group=[r for r in profiles if r['model']==key]
        line(.695-.036*i,xs,[label,num(col(group,'schimbare_regim').sum()),num(col(group,'aport_regim').mean(),2)+' lei'])
    write(.07,.573,'Ordinea pragurilor este P / M / T / C. Când pierderile evitate sunt proporționale\n'
          'cu gradele-zile, toate clădirile au aceeași distribuție a economiilor pe benzi.\n'
          'În acest caz, media ponderată pe zonă reproduce beneficiile din cele trei benzi.',9.5)
    write(.07,.47,'Pierderea față de calendarul ideal pentru fiecare scenariu',11,green,True)
    line(.427,xs,['Decizie în avans','Mediană (lei)','Maxim (lei)'],True,grey)
    for i,method in enumerate(METHODS):
        regret=np.maximum(0,col(prices,'optim')-col(prices,method))
        line(.386-.032*i,xs,[labels[i],num(np.median(regret)),num(regret.max())])
    write(.07,.16,'Cele 3 300 de comparații combină cinci rapoarte de prețuri cu 660 de amplasări.\n'
          'VAN se calculează pe 15 ani, la 5% pe an. În scenariul ajustat, la raportul 2,\n'
          'VAN sezonieră medie este de '+num(col(cases,'sezonier').mean()/1e6,2)+' milioane lei pentru renovarea tuturor blocurilor.',9.5)
    finish()
