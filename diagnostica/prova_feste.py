# -*- coding: utf-8 -*-
"""17.4.23 - La cartella delle feste: Babbo Natale solo a Natale.

La richiesta
------------
*«Voglio creare una sottocartella nei media che si chiama "Santa". In questa
cartella voglio caricare le gif natalizie. Voglio che ci sia un flag per
poter decidere se visualizzare tutte le gif o immagini presenti, solo quelle
di natale o entrambe mandandone una di un tipo e una di un altro. Vorrei
anche poter stabilire in che periodo farle vedere.»*

Quattro cose, e una quinta che non e' stata chiesta ma e' il punto
-----------------------------------------------------------------
La sottocartella, il flag con i suoi tre modi, il periodo. E poi quella che
non c'e' nella richiesta ma e' il motivo per cui la richiesta esiste:
**fuori dal periodo quella cartella non si apre affatto**. Senza questa
regola, una libreria con dentro Santa mostrerebbe pupazzi di neve a luglio --
e a quel punto tanto valeva tenere tutto in un mucchio solo.

Il periodo scavalca l'anno
--------------------------
Dal primo dicembre al sei gennaio e' un intervallo che passa per capodanno:
un confronto ingenuo -- *inizio <= oggi <= fine* -- risponde che non contiene
nessun giorno dell'anno. E' il difetto piu' probabile di questa funzione, ed
e' il motivo per cui le date si confrontano come coppie (mese, giorno) con
il caso dello scavalco scritto a parte.

Niente anno, perche' il Natale torna.
"""

import datetime
import os
import sys
import tempfile

os.environ.setdefault("DMD_DATA", tempfile.mkdtemp())
os.environ.setdefault("DMD_CONFIG", os.path.join(tempfile.mkdtemp(), "config.json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dmdconf                                              # noqa: E402

import sources.media as media                               # noqa: E402
from sources.media import MediaPlayerSource                 # noqa: E402

esiti = []


def esigi(condizione, messaggio):
    esiti.append((bool(condizione), messaggio))
    print("%s %s" % ("OK  " if condizione else "FALLITO", messaggio))


def sep(titolo):
    print()
    print("=" * 74)
    print(titolo)
    print("=" * 74)


def libreria(quante_feste=3, quante_altre=4, sotto=""):
    """Una libreria finta: tante foto fuori, tante gif dentro la cartella."""
    radice = tempfile.mkdtemp()
    dentro = os.path.join(radice, "Santa", sotto) if sotto \
        else os.path.join(radice, "Santa")
    os.makedirs(dentro)
    for n in range(quante_altre):
        with open(os.path.join(radice, "foto%d.png" % n), "wb") as f:
            f.write(b"x")
    for n in range(quante_feste):
        with open(os.path.join(dentro, "babbo%d.gif" % n), "wb") as f:
            f.write(b"x")
    media.invalidate_scan()
    return radice


class Calendario:
    """Un oggi finto, per non aspettare dicembre."""

    def __init__(self, giorno):
        self.giorno = giorno
        self._vero = media.datetime.date

    def __enter__(self):
        giorno = self.giorno
        vero = self._vero

        class Finta(vero):
            @classmethod
            def today(cls):
                return giorno

        media.datetime.date = Finta
        return self

    def __exit__(self, *_):
        media.datetime.date = self._vero


sep("1. Il periodo, e lo scavalco di capodanno")

NATALE = (datetime.date(2026, 12, 1), datetime.date(2026, 12, 25),
          datetime.date(2027, 1, 1), datetime.date(2027, 1, 6))
FUORI = (datetime.date(2026, 11, 30), datetime.date(2027, 1, 7),
         datetime.date(2026, 7, 15), datetime.date(2026, 2, 29 - 1))

for giorno in NATALE:
    esigi(media.nel_periodo(giorno) is True,
          "%s e' dentro il periodo di serie (01-12 -> 06-01)" % giorno)
for giorno in FUORI:
    esigi(media.nel_periodo(giorno) is False,
          "%s e' fuori" % giorno)

esigi(media.nel_periodo(datetime.date(2026, 7, 15), "01-06", "31-08") is True,
      "un periodo che **non** scavalca l'anno funziona lo stesso (l'estate)")
esigi(media.nel_periodo(datetime.date(2026, 9, 1), "01-06", "31-08") is False,
      "e il primo settembre l'estate e' finita")
esigi(media.nel_periodo(datetime.date(2026, 12, 25), "25-12", "25-12") is True,
      "un periodo lungo un giorno e' un periodo")

for storto in ("", "pippo", "32-13", "12", None):
    esigi(media.nel_periodo(datetime.date(2026, 12, 25), storto, storto) is True,
          "una data storta (%r) non rompe niente: vale quella di serie"
          % storto)
esigi(media.nel_periodo(datetime.date(2026, 12, 25), "1/12", "6.1") is True,
      "e la data si scrive come viene: 1/12, 6.1, 01-12")


sep("2. La divisione: cosa sta nella cartella e cosa no")

radice = libreria()
feste, resto = media.natalizi_e_altri(radice, "Santa")
esigi(len(feste) == 3 and len(resto) == 4,
      "tre contenuti nella cartella delle feste, quattro fuori (%d e %d)"
      % (len(feste), len(resto)))
esigi(all(os.sep + "Santa" + os.sep in p for p in feste),
      "e dentro ci sono solo quelli della cartella")

annidata = libreria(sotto="gif2026")
feste, resto = media.natalizi_e_altri(annidata, "Santa")
esigi(len(feste) == 3,
      "anche quello che sta in una sottocartella di Santa e' delle feste")

senza = libreria(quante_feste=0)
feste, resto = media.natalizi_e_altri(senza, "Santa")
esigi(not feste and len(resto) == 4,
      "una cartella vuota non toglie niente al resto")
esigi(media.natalizi_e_altri(radice, "")[0] == [],
      "e senza nome di cartella non c'e' nessuna festa")


sep("3. I tre modi, dentro e fuori dal periodo")


def conta(radice, modo, giorno, giri=240):
    cfg = dmdconf.load()
    cfg["mediaplayer"]["media_dir"] = radice
    cfg["mediaplayer"]["natale"] = {"enabled": True, "cartella": "Santa",
                                    "modo": modo, "da": "01-12", "a": "06-01"}
    sorgente = MediaPlayerSource(cfg, 256, 64)
    dentro = fuori = 0
    with Calendario(giorno):
        for _ in range(giri):
            scelto = sorgente._prossimo(cfg["mediaplayer"])
            if scelto is None:
                continue
            if os.sep + "Santa" + os.sep in scelto:
                dentro += 1
            else:
                fuori += 1
    return dentro, fuori


radice = libreria()
NATALE_OGGI = datetime.date(2026, 12, 25)
LUGLIO = datetime.date(2026, 7, 15)

dentro, fuori = conta(radice, "solo", NATALE_OGGI)
esigi(dentro > 0 and fuori == 0,
      "«solo»: a Natale passa soltanto la cartella delle feste (%d e %d)"
      % (dentro, fuori))

dentro, fuori = conta(radice, "alterna", NATALE_OGGI)
esigi(abs(dentro - fuori) <= 1,
      "«alterna»: una per tipo, a turno (%d e %d)" % (dentro, fuori))

dentro, fuori = conta(radice, "tutto", NATALE_OGGI)
esigi(dentro > 0 and fuori > 0,
      "«tutto»: passano tutte e due le cose, mescolate (%d e %d)"
      % (dentro, fuori))

for modo in ("solo", "alterna", "tutto"):
    dentro, fuori = conta(radice, modo, LUGLIO)
    esigi(dentro == 0 and fuori > 0,
          "a luglio «%s» non apre la cartella delle feste: nessun pupazzo di"
          " neve (%d e %d)" % (modo, dentro, fuori))


sep("4. Quello che non deve succedere a chi non la usa")

cfg = dmdconf.load()
vuota = libreria(quante_feste=0)
cfg["mediaplayer"]["media_dir"] = vuota
sorgente = MediaPlayerSource(cfg, 256, 64)
with Calendario(NATALE_OGGI):
    scelte = [sorgente._prossimo(cfg["mediaplayer"]) for _ in range(40)]
esigi(all(s is not None for s in scelte),
      "senza niente nella cartella il Media Player pesca come sempre")

cfg = dmdconf.load()
cfg["mediaplayer"]["media_dir"] = radice
cfg["mediaplayer"]["natale"] = {"enabled": False, "cartella": "Santa",
                                "modo": "solo", "da": "01-12", "a": "06-01"}
sorgente = MediaPlayerSource(cfg, 256, 64)
with Calendario(LUGLIO):
    scelte = [sorgente._prossimo(cfg["mediaplayer"]) for _ in range(240)]
esigi(any(os.sep + "Santa" + os.sep in s for s in scelte),
      "e spegnendo la manopola la cartella torna una cartella qualunque,"
      " come prima della 17.4.23")

solo_feste = libreria(quante_altre=0)
dentro, fuori = conta(solo_feste, "alterna", NATALE_OGGI)
esigi(dentro > 0,
      "con **solo** contenuti di festa, «alterna» non salta il turno (%d)"
      % dentro)


print()
print("=" * 74)
falliti = [m for ok, m in esiti if not ok]
if falliti:
    print("FALLITI %d su %d" % (len(falliti), len(esiti)))
    for m in falliti:
        print("  - %s" % m)
    sys.exit(1)
print("TUTTO BENE: %d prove" % len(esiti))
