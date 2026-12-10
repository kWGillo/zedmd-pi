"""Air Radar.

Mostra le informazioni degli aerei che transitano entro un raggio dato da
una coordinata GPS. Si appoggia alle API pubbliche ADS-B della comunita',
gratuite e senza chiave di accesso:

  adsb.fi    https://opendata.adsb.fi/api/v3/lat/{lat}/lon/{lon}/dist/{nm}
  adsb.one   https://api.adsb.one/v2/point/{lat}/{lon}/{nm}
  adsb.lol   https://api.adsb.lol/v2/point/{lat}/{lon}/{nm}

Sono tutte compatibili con il formato ADSBexchange v2, quindi i campi
restituiti sono gli stessi e i servizi si possono usare uno come riserva
dell'altro. FlightRadar24 non ha un'API libera per questo scopo.

Il raggio si esprime in chilometri e viene convertito in miglia nautiche
per l'interrogazione; la distanza reale di ogni aereo viene poi ricalcolata
con la formula dell'emisenoverso, perche' il raggio dell'API e' grossolano.

Non essendoci un'antenna locale, la copertura dipende dai riceventi
volontari della rete: la maggior parte del traffico commerciale compare,
ma non e' garantito che ci sia proprio tutto.
"""

import csv
import json
import math
import os
import threading
import time
import urllib.error
import urllib.request

from PIL import Image, ImageDraw

import lookup

from .base import Source
from .clock import _load_font, parse_color

KM_PER_NM = 1.852

# Tela minuscola usata solo per misurare i testi: serve un contesto di
# disegno, non un'immagine vera, e crearne una nuova a ogni misura sarebbe
# sprecato visto quante volte si misura per impaginare.
_SCRATCH = Image.new("RGB", (1, 1))

# Che cosa fare quando la riga dei dettagli e' piu' larga del pannello.
OVERFLOW_MODES = ("crop", "pages", "scroll")

# Separatore fra origine e destinazione. Gli spazi ci sono di proposito: su un
# pannello a LED due nomi attaccati alla freccia si leggono come una parola
# sola, e un po' di respiro costa meno di un fraintendimento.
FRECCIA = " \u2192 "

# Margine dal bordo e distanza fra identificativo e codici della rotta.
MARGINE = 2
SPAZIO = 5

# ------------------------------------------------------------ unita' di misura
#
# I dati arrivano sempre in piedi e nodi, e la distanza la calcoliamo in
# chilometri: la conversione riguarda solo la lettura. Ogni voce porta fattore
# e simbolo, cosi' aggiungerne una non tocca il codice che disegna.
UNITS = {
    "altitude": {
        "ft": (1.0, "ft"),
        "m": (0.3048, "m"),
    },
    "speed": {
        "kt": (1.0, "kt"),
        "kmh": (1.852, "km/h"),
        "mph": (1.15078, "mph"),
    },
    "distance": {
        "km": (1.0, "km"),
        "mi": (1.0 / 1.609344, "mi"),
        "nm": (1.0 / KM_PER_NM, "nm"),
    },
}

UNIT_KEYS = {kind: tuple(scelte) for kind, scelte in UNITS.items()}


def convert(kind, valore, scelta):
    """(numero, simbolo) nell'unita' scelta, o (None, '') se il dato manca."""
    if valore is None:
        return None, ""
    tabella = UNITS[kind]
    fattore, simbolo = tabella.get(scelta) or tabella[next(iter(tabella))]
    return float(valore) * fattore, simbolo

USER_AGENT = "zedmd-pi AirRadar"

PROVIDERS = {
    "adsb.fi": "https://opendata.adsb.fi/api/v3/lat/%(lat).5f/lon/%(lon).5f/dist/%(nm).1f",
    "adsb.one": "https://api.adsb.one/v2/point/%(lat).5f/%(lon).5f/%(nm).1f",
    "adsb.lol": "https://api.adsb.lol/v2/point/%(lat).5f/%(lon).5f/%(nm).1f",
}

PROVIDER_LIST = [("adsb.fi", "adsb.fi"), ("adsb.one", "adsb.one / airplanes.live"),
                 ("adsb.lol", "adsb.lol")]

# Campi selezionabili per la riga di dettaglio, nell'ordine in cui compaiono.
FIELD_LIST = [
    ("route", "Rotta (origine → destinazione)"),
    ("airline", "Compagnia aerea"),
    ("type", "Modello di aeromobile"),
    ("reg", "Immatricolazione"),
    ("altitude", "Quota"),
    ("speed", "Velocità al suolo"),
    ("track", "Direzione"),
    ("squawk", "Codice transponder"),
    ("distance", "Distanza"),
    ("hex", "Codice Mode S"),
]

CSV_COLUMNS = ["timestamp", "hex", "callsign", "registration", "type",
               "altitude_ft", "speed_kt", "track_deg", "squawk",
               "distance_km", "latitude", "longitude", "route",
               # I codici grezzi restano dove sono: sono il dato certo, e
               # servono per rielaborare il registro. Accanto ci si mette il
               # nome leggibile, che e' quello che si vuole aprendo il CSV.
               "type_name", "route_name", "airline_name"]


def haversine_km(lat1, lon1, lat2, lon2):
    """Distanza in chilometri fra due coordinate."""
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


# Velocita' al suolo piu' alta che si mette in conto, in metri al secondo:
# 250 m/s sono 900 km/h, un liner in crociera con vento in coda. Serve a
# decidere quanto largo guardare perche' nessun aereo possa attraversare il
# raggio fra due interrogazioni senza farsi vedere ne' prima ne' dopo.
VELOCITA_MASSIMA_MS = 250.0

# Due posizioni dello stesso aereo si uniscono con un segmento solo se sono
# abbastanza vicine nel tempo: oltre, l'aereo puo' aver virato e la linea
# retta inventerebbe un passaggio che non c'e' stato.
TRATTO_MASSIMO_S = 150.0

# Quanto a lungo si ricorda l'ultima posizione di un aereo.
MEMORIA_TRACCE_S = 300.0

KT_TO_MS = 0.514444


def _piano_km(lat0, lon0, lat, lon):
    """Coordinate piane in km, con l'origine in (lat0, lon0).

    Su qualche decina di chilometri la Terra e' piatta quanto basta: l'errore
    e' di metri, e il raggio si misura in centinaia.
    """
    x = (lon - lon0) * 111.320 * math.cos(math.radians(lat0))
    y = (lat - lat0) * 110.574
    return x, y


def distanza_dal_segmento(ax, ay, bx, by):
    """Distanza minima dell'origine dal segmento A-B, in km."""
    dx, dy = bx - ax, by - ay
    lunghezza2 = dx * dx + dy * dy
    if lunghezza2 <= 1e-12:
        return math.hypot(ax, ay)
    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / lunghezza2))
    return math.hypot(ax + t * dx, ay + t * dy)


def raggio_di_ascolto(radius_km, margine_km, intervallo_s):
    """Quanto lontano chiedere al provider, in km.

    **Il raggio mostrato non basta come raggio di interrogazione.** Fra due
    giri un aereo veloce percorre `VELOCITA_MASSIMA_MS * intervallo`: a 40 s
    sono 10 km, piu' del triplo del diametro di un raggio da 1,5 km. Chiedere
    solo il raggio voleva dire vedere l'aereo soltanto se l'interrogazione
    cadeva proprio negli undici secondi in cui ci stava dentro -- e un aereo
    passato esattamente sopra casa poteva sfuggire del tutto. Si guarda
    abbastanza lontano da vederlo almeno una volta prima e una dopo, e il
    passaggio si decide sulla traiettoria.

    **Ma non piu' largo di quanto si sappia poi unire.** L'intervallo si
    regola fino a un'ora dalla pagina Radar: a 3600 secondi la corsa sarebbe
    di 900 km, cioe' cinquecento miglia nautiche chieste a ogni giro a un
    servizio pubblico e gratuito -- il modo piu' rapido per farsi bloccare, e
    per niente, perche' due posizioni lontane nel tempo piu' di
    `TRATTO_MASSIMO_S` non si uniscono comunque con un segmento. Oltre quel
    limite restano la posizione attuale e la previsione, che guardano quello
    che c'e' adesso: chiedere piu' lontano non aggiungerebbe un passaggio,
    aggiungerebbe solo traffico.
    """
    corsa = VELOCITA_MASSIMA_MS * min(intervallo_s, TRATTO_MASSIMO_S) / 1000.0
    return max(radius_km + margine_km, radius_km + corsa)


def avvicinamento_minimo(casa, pos, t_pos, precedente, intervallo_s):
    """Distanza minima dalla casa lungo la traiettoria, in km, e come e' stata trovata.

    Tre candidati, vince il piu' vicino:
      * la posizione attuale;
      * il tratto percorso dall'interrogazione precedente a questa, se lo
        stesso aereo era gia' stato visto da poco -- e' il passaggio certo;
      * il tratto che percorrera' fino alla prossima interrogazione, stimato
        con rotta e velocita' -- serve a mostrarlo *mentre* passa, invece di
        un giro dopo, e a non perderlo se al giro dopo non c'e' piu'.

    `casa` e' (lat, lon), `pos` e' un dict con lat, lon, gs (nodi), track
    (gradi), `precedente` e' (lat, lon, istante) oppure None.
    """
    lat0, lon0 = casa
    px, py = _piano_km(lat0, lon0, pos["lat"], pos["lon"])
    migliore = math.hypot(px, py)
    come = "attuale"

    if precedente is not None:
        plat, plon, pt = precedente
        dt = t_pos - pt
        if 0 < dt <= TRATTO_MASSIMO_S:
            ax, ay = _piano_km(lat0, lon0, plat, plon)
            # Un salto impossibile e' un dato sbagliato, non un aereo.
            if math.hypot(px - ax, py - ay) * 1000.0 / dt <= VELOCITA_MASSIMA_MS * 1.5:
                d = distanza_dal_segmento(ax, ay, px, py)
                if d < migliore:
                    migliore, come = d, "tratto"

    try:
        gs = float(pos.get("gs"))
        track = float(pos.get("track"))
    except (TypeError, ValueError):
        gs = track = None
    if gs and track is not None and gs > 30:
        # Da quando e' stata presa la posizione fino alla prossima
        # interrogazione, piu' qualche secondo di tolleranza.
        orizzonte = max(0.0, time.time() - t_pos) + intervallo_s + 5.0
        km = gs * KT_TO_MS * orizzonte / 1000.0
        rad = math.radians(track)
        bx, by = px + km * math.sin(rad), py + km * math.cos(rad)
        d = distanza_dal_segmento(px, py, bx, by)
        if d < migliore:
            migliore, come = d, "previsto"

    return migliore, come


def fetch_json(url, timeout=12):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def post_json(url, payload, timeout=12):
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


ROUTESET_URL = "https://api.adsb.lol/api/0/routeset"

# Standing data VRS di adsb.lol: un file JSON per nominativo, con codici
# ICAO, codici IATA e gli aeroporti interi. La directory e' data dalle
# prime due lettere del nominativo: SKW3830 sta in routes/SK/.
VRS_URL = "https://vrs-standing-data.adsb.lol/routes/%s/%s.json"

# Una rotta hexdb piu' vecchia di un anno non si mostra. Il database
# tiene voci del 2019 — SKW3830 dava ancora Minneapolis-Fargo nel 2026
# — e l'updatetime che hexdb stesso pubblica serve proprio a scartarle.
HEXDB_MAX_AGE_S = 365 * 24 * 3600


# Sotto questo non si scende, qualunque cosa dica la configurazione: e' un
# servizio pubblico e gratuito, e interrogarlo dieci volte al secondo sarebbe
# un modo rapido per farsi bloccare.
INTERVALLO_MINIMO = 15

# Pausa minima fra due interrogazioni anche quando la sfilata ha gia' consumato
# tutto l'intervallo. Serve solo a non trasformare un ritardo in un ciclo che
# gira a vuoto: in quel caso il radar e' gia' occupato a mostrare aerei, e le
# richieste restano comunque una per sfilata.
PAUSA_MINIMA = 1.0


class AirRadarSource(Source):
    name = "air_radar"
    label = "Air Radar"
    priority = 60  # sopra il Media Player, sotto ZeDMD: il passaggio e' un evento

    def __init__(self, cfg, width, height):
        super().__init__(cfg, width, height)
        self._running = False
        self._thread = None
        self._wake = threading.Event()
        # Quanti secondi sono passati davvero fra le ultime due interrogazioni.
        self._cadenza = 0.0
        self._inizio_precedente = 0.0
        # Battito del ciclo: si aggiorna a ogni giro, riuscito o fallito. Serve
        # al cane da guardia, che sta fuori di qui -- un ciclo fermo non puo'
        # accorgersi da solo di essere fermo.
        self._battito = 0.0
        self._rianimazioni = 0
        self._ultima_rianimazione = 0.0

        self._lock = threading.Lock()
        self._image = None
        self._dirty = False

        self._showing = False
        # Quanti ne ha mostrati l'ultimo giro e quanti ne ha lasciati fuori
        # perche' l'intervallo era finito: la sfilata ha un tetto, e un tetto
        # che non si vede sembra un guasto. Vedi `_show_all`.
        self._mostrati = 0
        self._saltati = 0
        self._recent = {}       # hex -> istante dell'ultima visualizzazione
        self._status = ("status.radar.waiting", {})
        self._last_poll = 0.0
        self._seen = 0

        self._logged = {}       # hex -> istante dell'ultima riga scritta
        # hex -> (lat, lon, istante) dell'ultima posizione vista: serve a unire
        # due interrogazioni con un tratto e accorgersi di chi e' passato in mezzo.
        self._tracce = {}
        self._font_big = _load_font(max(14, int(height * 0.40)))
        self._font_small = _load_font(max(8, int(height * 0.20)))
        self._route_cache = {}
        self._routes_found = 0
        # Gli aerei passati appena fuori dal raggio, solo in memoria.
        self._vicini = []
        # Quanti ne ha registrati oggi, e l'ultimo. Si tengono qui e non si
        # rileggono dal CSV: il ponte MQTT pubblica ogni due secondi, e
        # contare millesettecento righe di file a ogni giro per ottenere un
        # numero che cambia due volte all'ora sarebbe uno spreco.
        self._giorno = ""
        self._oggi = 0
        self._ultimo_volo = {}
        self._routes_missing = 0
        # Il totale storico si conta **una volta sola**, leggendo il registro,
        # e poi si tiene a mente incrementandolo. `None` vuol dire "non ancora
        # contato": succede all'avvio e dopo che il registro e' stato azzerato
        # o messo da parte, e il conto riparte dal file vero.
        self._totale = None

    # ------------------------------------------------------------------ ciclo di vita

    def start(self):
        if self._running:
            return
        self._running = True
        self._wake.clear()
        self._ricostruisci_ignoti()
        self._thread = threading.Thread(target=self._loop, name="airradar", daemon=True)
        self._thread.start()

    def _ricostruisci_ignoti(self):
        """Rimette in piedi l'elenco delle sigle sconosciute leggendo il registro.

        L'elenco vive in memoria, quindi a ogni riavvio del servizio tornava
        vuoto: la pagina diceva «niente da aggiungere» mentre nel registro
        c'erano centinaia di passaggi mai tradotti. Era la lista della spesa,
        e si cancellava da sola a ogni riavvio.

        Se il registro non c'e' o non si legge non succede niente: questa e'
        una comodita', non un requisito per far volare il radar.
        """
        try:
            quanti = lookup.ricostruisci(self.log_path())
        except Exception as exc:                     # pragma: no cover
            print("[airradar] sigle ignote non ricostruite: %s" % exc)
            return
        if quanti:
            print("[airradar] registro riletto: %d voli, %d sigle da tradurre"
                  % (quanti, len(lookup.unknown() or [])))

    def stop(self):
        self._running = False
        self._showing = False
        self._wake.set()

    def poll_now(self):
        self._wake.set()

    # ------------------------------------------------------------------ arbitro

    def active(self):
        return self._running and self._showing

    def frame(self):
        with self._lock:
            if not self._dirty or self._image is None:
                return None
            self._dirty = False
            return self._image

    def status(self, lang=None):
        if not self._running:
            return self.t("status.disabled", lang)
        key, values = self._status
        text = self.t(key, lang, **values)
        if self._rianimazioni:
            # Si dice solo se e' successo. Un contatore a zero non merita di
            # occupare la riga, ma uno diverso da zero e' la prova che il
            # blocco esiste, ed e' la cosa piu' importante che questa riga
            # possa dire.
            text += " | " + self.t("status.radar.revived", lang,
                                   count=self._rianimazioni,
                                   when=time.strftime(
                                       "%d/%m %H:%M",
                                       time.localtime(self._ultima_rianimazione)))
        if self._saltati:
            # Un tetto che non si vede sembra un guasto: se degli aerei sono
            # rimasti fuori dalla sfilata, lo si dice qui invece di lasciar
            # credere che il radar ne abbia persi per strada.
            text += " | " + self.t("status.radar.sfilata", lang,
                                   shown=self._mostrati, skipped=self._saltati)
        if self._routes_found or self._routes_missing:
            text += " | " + self.t("status.radar.routes", lang,
                                   found=self._routes_found,
                                   missing=self._routes_missing)
        return text

    # ------------------------------------------------------------------ ciclo principale

    def _loop(self):
        while self._running:
            cfg = self.cfg["air_radar"]
            # L'intervallo si conta da **qui**, non dalla fine della sfilata.
            # Prima era l'opposto, e non era un dettaglio: `_show_all` tiene
            # ogni aereo a schermo per i suoi secondi, quindi sei aerei da
            # dieci secondi aggiungevano un minuto intero fra un'interrogazione
            # e la successiva. Chi leggeva "ogni 30 secondi" nella pagina ne
            # otteneva novanta, e un aereo che attraversa il raggio in meno di
            # quel tempo non veniva visto mai.
            inizio = time.monotonic()
            self._battito = inizio
            if self._inizio_precedente:
                # La cadenza **misurata**, non quella configurata. Il difetto
                # e' rimasto nascosto per versioni intere perche' nessuno
                # poteva accorgersene: la pagina diceva "ogni 30 secondi" e
                # nessuno mostrava i novanta veri. Adesso si legge.
                self._cadenza = inizio - self._inizio_precedente
            self._inizio_precedente = inizio
            try:
                interval = max(INTERVALLO_MINIMO,
                               float(cfg["poll_interval"]))
            except (TypeError, ValueError):
                # Un valore non numerico in configurazione non deve uccidere il
                # thread: prima questa riga stava fuori dal `try` e un errore
                # qui spegneva il radar per sempre, in silenzio.
                interval = INTERVALLO_MINIMO
            try:
                aircraft = self._poll(cfg)
                # **La sfilata finisce quando finisce l'intervallo.** Vedi
                # `_show_all`: senza questa scadenza, con molti aerei nel
                # raggio il giro durava quanto la sfilata e i dati andavano
                # a male mentre erano in coda.
                self._show_all(aircraft, cfg, scadenza=time.time()
                               + max(0.0, interval - (time.monotonic() - inizio)))
            except Exception as exc:
                self._status = ("status.radar.error", {"error": str(exc)})
                print("[airradar] %s" % exc)

            attesa = interval - (time.monotonic() - inizio)
            # Se la sfilata ha gia' consumato tutto l'intervallo non si aspetta
            # quasi niente: si e' in ritardo, e la cosa giusta e' ripartire.
            self._wake.wait(max(PAUSA_MINIMA, attesa))
            self._wake.clear()

    def fermo_da(self):
        """Da quanti secondi il ciclo non fa un giro. Zero se non e' partito."""
        if not self._running or not self._battito:
            return 0.0
        return max(0.0, time.monotonic() - self._battito)

    def soglia_blocco(self, cfg):
        """Oltre quanti secondi di silenzio il ciclo si considera bloccato.

        Generosa apposta: la sfilata degli aerei puo' durare a lungo, e fra un
        giro e l'altro ci sta anche un provider lento. Quattro intervalli, e
        mai meno di due minuti: se scatta, e' successo qualcosa di vero.
        """
        try:
            intervallo = max(INTERVALLO_MINIMO, float(cfg["poll_interval"]))
        except (TypeError, ValueError):
            intervallo = INTERVALLO_MINIMO
        return max(120.0, intervallo * 4 + 60.0)

    def rianima(self):
        """Rimette in piedi il ciclo quando si e' fermato.

        Non e' una cura: e' una rete. Il difetto vero, se c'e', resta da
        trovare -- e proprio per questo ogni rianimazione si conta e si
        scrive nel registro. Se questo numero resta a zero per settimane,
        vuol dire che il blocco non esisteva; se cresce, abbiamo finalmente
        una traccia con un orario sopra.
        """
        print("[airradar] ciclo fermo da %.0f s: lo riavvio" % self.fermo_da())
        self._rianimazioni += 1
        self._ultima_rianimazione = time.time()
        vecchio = self._thread
        self._running = False
        self._wake.set()
        if vecchio is not None and vecchio.is_alive():
            vecchio.join(timeout=2.0)
        self._showing = False
        self._thread = None
        self.start()

    def _poll(self, cfg):
        """Interroga il provider scelto, con gli altri come riserva."""
        # La posizione arriva dalla voce del progetto, non da quella del radar:
        # dalla 7.0 la usano in tre -- radar, satelliti e meteo -- e tenerla
        # dentro `air_radar` la faceva sembrare una preferenza di questa
        # pagina. `cfg` qui e' gia' la sezione `air_radar`, quindi si risale
        # alla configurazione intera.
        import dmdconf
        dove = dmdconf.posizione(self.cfg)
        # Coordinate non impostate: nessuna interrogazione, nessun dato inviato.
        if dove is None:
            self._status = ("status.radar.nocoords", {})
            return []
        lat, lon = dove
        radius_km = max(0.5, float(cfg["radius_km"]))
        # **Il raggio chiesto al provider si arrotonda per eccesso a miglia
        # intere.** Non e' un vezzo: i provider ADS-B tagliano la distanza
        # all'intero, e con 3 km si chiedeva 1,6 NM ottenendo un cerchio da
        # 1 NM -- 1,85 km invece di 3. Trovato nei dati e non nel codice: su
        # 267 voli registrati, 266 stavano entro 1,85 km, con un taglio netto
        # esattamente su un miglio nautico, e le posizioni formavano un disco
        # pieno (assi 0,96 e 0,66 km) e non un corridoio di traffico.
        # In area: due terzi di cielo in meno di quello scritto nella pagina.
        # Si chiede piu' del necessario e si taglia qui sotto con la distanza
        # vera: chiedere di piu' non costa niente, chiedere di meno fa perdere
        # aerei in silenzio.
        # Il margine di cortesia: si guarda un po' piu' in la' di quanto si
        # mostra. Serve a una domanda che e' tornata tre volte -- *«e' passato
        # vicino e non l'ha visto: era fuori dal raggio?»* -- e a cui finora
        # si poteva rispondere solo misurando i pixel di una schermata di
        # FlightRadar, che e' un modo pessimo di rispondere: la prima volta
        # che ci ho provato ho sbagliato di due chilometri. Gli aerei appena
        # fuori non vanno sul pannello e non vanno nel registro: restano in
        # memoria, e la pagina Radar li elenca. Cosi' la domanda ha una
        # risposta invece di un'opinione.
        margine = max(0.0, float(cfg.get("margine_km", 2.0) or 0.0))
        try:
            intervallo = max(INTERVALLO_MINIMO, float(cfg["poll_interval"]))
        except (TypeError, ValueError):
            intervallo = INTERVALLO_MINIMO
        # Si interroga largo e si decide stretto: vedi `raggio_di_ascolto`.
        ascolto = raggio_di_ascolto(radius_km, margine, intervallo)
        nm = math.ceil(max(1.0, ascolto / KM_PER_NM))
        params = {"lat": lat, "lon": lon, "nm": float(nm)}

        order = [cfg["provider"]] + [p for p in PROVIDERS if p != cfg["provider"]]
        payload = None
        used = None
        last_error = None
        for name in order:
            try:
                payload = fetch_json(PROVIDERS[name] % params)
                used = name
                break
            except (urllib.error.URLError, ValueError, OSError) as exc:
                last_error = exc
        if payload is None:
            raise RuntimeError("nessun provider raggiungibile (%s)" % last_error)

        self._last_poll = time.time()
        rows = payload.get("ac") or payload.get("aircraft") or []

        adesso = time.time()
        self._tracce = {k: v for k, v in self._tracce.items()
                        if adesso - v[2] < MEMORIA_TRACCE_S}

        found = []
        for row in rows:
            try:
                plane_lat = float(row.get("lat"))
                plane_lon = float(row.get("lon"))
            except (TypeError, ValueError):
                continue
            chiave = (row.get("hex") or "").strip().upper()
            # L'istante vero della posizione: il provider dice da quanti
            # secondi non la aggiorna, e a 200 m/s anche dieci secondi sono
            # due chilometri.
            try:
                t_pos = adesso - max(0.0, float(row.get("seen_pos") or 0.0))
            except (TypeError, ValueError):
                t_pos = adesso
            precedente = self._tracce.get(chiave) if chiave else None
            if chiave:
                self._tracce[chiave] = (plane_lat, plane_lon, t_pos)
            distance, come = avvicinamento_minimo(
                (lat, lon),
                {"lat": plane_lat, "lon": plane_lon,
                 "gs": row.get("gs"), "track": row.get("track")},
                t_pos, precedente, intervallo)
            if distance > radius_km:
                if distance <= radius_km + margine:
                    self._ricorda_vicino(row, distance)
                continue

            altitude = row.get("alt_baro")
            if altitude == "ground":
                altitude = 0
            try:
                altitude = int(altitude)
            except (TypeError, ValueError):
                altitude = None

            ceiling = int(cfg.get("max_altitude_ft", 0) or 0)
            if ceiling and altitude is not None and altitude > ceiling:
                continue

            found.append({
                "hex": (row.get("hex") or "").strip().upper(),
                "flight": (row.get("flight") or "").strip(),
                "type": (row.get("t") or "").strip(),
                "reg": (row.get("r") or "").strip(),
                "altitude": altitude,
                "speed": row.get("gs"),
                "track": row.get("track"),
                "squawk": (row.get("squawk") or "").strip(),
                # La distanza minima di passaggio, non quella del momento:
                # e' il numero che risponde a «quanto vicino e' passato».
                "distance": distance,
                "passaggio": come,
                "lat": plane_lat,
                "lon": plane_lon,
            })

        found.sort(key=lambda a: a["distance"])
        self._seen = len(found)

        # Le rotte servono se il campo e' a schermo oppure se le vuole il registro.
        if found and ("route" in (cfg.get("fields") or []) or cfg.get("log_route", True)):
            self.resolve_routes(found)
            for plane in found:
                _rotta = self._route_cache.get(plane["flight"], "")
                plane["route"] = (_rotta if self._rotta_plausibile(
                    _rotta, plane, (lat, lon), radius_km) else "")

        self._log_flights(found, cfg)
        # Lo stato si conserva come chiave e valori, non come frase gia'
        # composta: la lingua la decide chi lo legge, non chi lo scrive.
        self._status = ("status.radar.found",
                        {"provider": used, "count": len(found),
                         "radius": radius_km,
                         "cadence": int(round(self._cadenza))})
        return found

    # ------------------------------------------------------------------ registro CSV

    def log_path(self):
        return self.cfg["air_radar"].get("log_path", "/var/lib/dmd/flights.csv")

    def log_info(self):
        """Numero di voli registrati e dimensione del file."""
        path = self.log_path()
        if not os.path.exists(path):
            return {"exists": False, "rows": 0, "size": "0 kB", "path": path}
        try:
            size = os.path.getsize(path)
            with open(path, newline="") as handle:
                rows = max(0, sum(1 for _ in handle) - 1)
        except OSError:
            return {"exists": False, "rows": 0, "size": "0 kB", "path": path}
        return {
            "exists": True,
            "rows": rows,
            "size": "%.1f MB" % (size / 1048576) if size >= 1048576 else "%d kB" % max(1, size // 1024),
            "path": path,
        }

    def clear_log(self):
        try:
            os.remove(self.log_path())
            self._totale = None
            return True
        except OSError:
            return False

    def totale(self):
        """Quanti voli ci sono nel registro, in tutto.

        Si legge il file una volta sola e poi si tiene il numero a mente. Il
        ponte MQTT pubblica ogni due secondi: contare a ogni giro le righe di
        un file che ne ha migliaia, per un numero che cambia due volte
        all'ora, sarebbe uno spreco silenzioso -- lo stesso ragionamento gia'
        fatto per il conteggio di oggi.

        E' il totale del registro **corrente**. Quando le colonne cambiano, il
        registro precedente viene messo da parte con la data nel nome e questo
        riparte da zero: i dati non si perdono, ma non sono piu' in questo
        conto. E' la stessa cosa che dice la pagina Radar, quindi i due numeri
        non si contraddicono mai.
        """
        if self._totale is None:
            self._totale = int(self.log_info().get("rows") or 0)
        return self._totale

    def _conta(self, plane):
        """Tiene il conto di oggi e del totale, e ricorda l'ultimo passato."""
        oggi = time.strftime("%Y-%m-%d")
        if oggi != self._giorno:
            self._giorno = oggi
            self._oggi = 0
        self._oggi += 1
        if self._totale is not None:
            self._totale += 1
        self._ultimo_volo = {
            "volo": plane.get("flight") or plane.get("hex") or "",
            "tipo": plane.get("type") or "",
            "distanza_km": round(float(plane.get("distance") or 0.0), 2),
            "quota_ft": plane.get("altitude"),
            "rotta": plane.get("route") or "",
            "quando": time.time(),
        }

    def riepilogo(self):
        """I numeri che vanno in Home Assistant.

        Non e' la riga di stato: quella e' una frase per gli occhi, questi
        sono valori per le automazioni. Il conteggio di oggi si azzera da
        solo a mezzanotte, senza bisogno che nessuno lo dica.
        """
        if time.strftime("%Y-%m-%d") != self._giorno:
            return {"oggi": 0, "nel_raggio": self._seen,
                    "ultimo": self._ultimo_volo, "totale": self.totale()}
        return {"oggi": self._oggi, "nel_raggio": self._seen,
                "ultimo": self._ultimo_volo, "totale": self.totale()}

    def _ricorda_vicino(self, row, distance):
        """Un aereo appena fuori dal raggio: si tiene, non si mostra.

        Solo in memoria e solo gli ultimi: non e' un registro, e' una risposta
        pronta alla domanda "quanto era lontano davvero".
        """
        nome = ((row.get("flight") or "").strip()
                or (row.get("hex") or "").strip().upper())
        if not nome:
            return
        adesso = time.time()
        self._vicini = [v for v in self._vicini
                        if v["nome"] != nome and adesso - v["quando"] < 3600]
        self._vicini.append({"nome": nome, "distanza": distance,
                             "quando": adesso,
                             "quota": row.get("alt_baro")})
        self._vicini = self._vicini[-12:]

    def vicini(self):
        """Gli aerei visti appena fuori dal raggio, dal piu' recente."""
        return sorted(self._vicini, key=lambda v: -v["quando"])

    def _log_flights(self, aircraft, cfg):
        """Scrive una riga per ogni volo, una sola volta per passaggio.

        **Nel registro va quello che e' successo, non quello che sta per
        succedere.** Dalla 16.4 un aereo compare sul pannello anche sulla
        previsione -- rotta e velocita' dicono che fra mezzo minuto passa
        sopra casa, ed e' giusto mostrarlo *mentre* arriva invece che un giro
        dopo. Ma una previsione non e' un passaggio: se vira, quel passaggio
        non c'e' stato, e la distanza minima scritta nel CSV sarebbe un numero
        che non e' mai accaduto. Il registro aspetta il giro successivo, dove
        le due posizioni fanno un segmento e la distanza e' misurata.

        Chi non si conferma non entra, ed e' il comportamento giusto: e'
        esattamente il caso in cui non sappiamo se sia passato.
        """
        if not cfg.get("log_enabled", True) or not aircraft:
            return

        window = max(30, int(cfg["cooldown"]))
        now = time.time()
        self._logged = {k: t for k, t in self._logged.items() if now - t < window}

        fresh = [p for p in aircraft
                 if (p["hex"] or p["flight"])
                 and (p["hex"] or p["flight"]) not in self._logged
                 and p.get("passaggio") != "previsto"]
        if not fresh:
            return

        path = self.log_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            is_new = not os.path.exists(path) or os.path.getsize(path) == 0
            if not is_new and self._header_changed(path):
                # Aggiungere colonne a un file che ne ha meno produrrebbe
                # righe disallineate, illeggibili in un foglio di calcolo.
                # Il registro precedente si mette da parte con la data nel
                # nome: i dati restano, e il nuovo parte pulito.
                storico = "%s.%s.csv" % (path[:-4] if path.endswith(".csv") else path,
                                         time.strftime("%Y%m%d-%H%M%S"))
                try:
                    os.rename(path, storico)
                    print("[airradar] registro precedente conservato in %s" % storico)
                except OSError:
                    pass
                is_new = True
                # Il registro riparte da zero: il totale a mente non vale piu'
                # e si ricontera' dal file nuovo alla prima richiesta.
                self._totale = None
            with open(path, "a", newline="") as handle:
                writer = csv.writer(handle)
                if is_new:
                    writer.writerow(CSV_COLUMNS)
                for plane in fresh:
                    key = plane["hex"] or plane["flight"]
                    self._logged[key] = now
                    self._conta(plane)
                    route = plane.get("route") or ""
                    if not route and cfg.get("log_route", True) and plane["flight"]:
                        route = self._lookup_route(plane["flight"])
                        plane["route"] = route
                    writer.writerow([
                        time.strftime("%Y-%m-%dT%H:%M:%S"),
                        plane["hex"], plane["flight"], plane["reg"], plane["type"],
                        plane["altitude"] if plane["altitude"] is not None else "",
                        plane.get("speed") or "", plane.get("track") or "",
                        plane.get("squawk") or "",
                        "%.2f" % plane["distance"],
                        "%.5f" % plane.get("lat", 0.0), "%.5f" % plane.get("lon", 0.0),
                        route,
                        lookup.full("aircraft", plane["type"]) if plane["type"] else "",
                        lookup.route(route, 1),
                        lookup.airline(plane["flight"], 1),
                    ])
        except OSError as exc:
            print("[airradar] registro non scrivibile: %s" % exc)

    @staticmethod
    def _header_changed(path):
        """True se il registro esistente ha un'intestazione diversa."""
        try:
            with open(path, newline="") as handle:
                first = next(csv.reader(handle), [])
        except (OSError, StopIteration):
            return False
        return bool(first) and first != CSV_COLUMNS

    def _show_all(self, aircraft, cfg, scadenza=None):
        """La sfilata degli aerei trovati, **dentro l'intervallo**.

        Fino alla 17.4.13 qui si sfilavano tutti: con un raggio piccolo sono
        due o tre e non si notava, con un raggio ampio diventano trenta, e
        trenta aerei da dieci secondi fanno **cinque minuti** di sfilata.
        Il guaio non e' la lunghezza: e' che i dati invecchiano in coda.
        Quello che si vede e' la fotografia scattata all'inizio del giro --
        posizione, quota, e soprattutto la distanza minima di passaggio -- e
        al quinto minuto quell'aereo e' a cento chilometri da qui. *«Quando
        amplio il raggio e ho molti voli, i dati sono sbagliati.»*

        E non finisce li': una cadenza vera di cinque minuti sfonda
        `TRATTO_MASSIMO_S`, quindi due posizioni consecutive non si uniscono
        piu' con un segmento e il radar perde il suo stimatore migliore --
        proprio quando c'e' piu' traffico da seguire.

        Adesso la sfilata dura al massimo quanto l'intervallo. Chi non ci
        sta non e' perduto: resta nel registro e nella pagina Radar, e al
        giro dopo e' di nuovo in lista -- in testa, perche' l'elenco e'
        ordinato per distanza e chi e' stato mostrato va in riposo per il
        `cooldown`. Il primo aereo si mostra sempre, anche quando
        l'intervallo e' piu' corto della durata: meglio un aereo che nessuno.
        """
        # Come in _poll: dmdconf si importa qui (patch locale,
        # ottobre 2026): senza questa riga il controllo di
        # applicabilita' qui sotto solleva NameError.
        import dmdconf

        cooldown = max(30, int(cfg["cooldown"]))
        duration = max(2, int(cfg["display_seconds"]))
        now = time.time()
        mostrati = saltati = 0

        # Non ripresentare lo stesso aereo finche' non e' passato il tempo di riposo.
        self._recent = {k: t for k, t in self._recent.items() if now - t < cooldown}

        # Raggio del pannello: serve al filtro di rotta per giudicare anche
        # un aereo che ci arrivera' (distanza di passaggio), non solo uno
        # che ci e' gia' (distanza attuale). Vedi _rotta_plausibile.
        try:
            _raggio = float(cfg.get("radius_km") or 0.0) or None
        except (TypeError, ValueError):
            _raggio = None

        for plane in aircraft:
            if not self._running:
                return
            key = plane["hex"] or plane["flight"]
            if not key or key in self._recent:
                continue
            if (scadenza is not None and mostrati
                    and time.time() + duration > scadenza):
                # Non ci sta **per intero** prima della prossima
                # interrogazione: si lascia stare. Non si segna fra i
                # mostrati, quindi al giro dopo ha la precedenza di diritto.
                saltati += 1
                continue
            self._recent[key] = time.time()

            if "route" in (cfg.get("fields") or []) and plane["flight"]:
                _rotta = self._lookup_route(plane["flight"])
                plane["route"] = (_rotta if self._rotta_plausibile(
                    _rotta, plane, dmdconf.posizione(self.cfg), _raggio) else "")

            self._showing = True
            self._mostra(plane, cfg, duration)
            mostrati += 1

        self._showing = False
        self._mostrati, self._saltati = mostrati, saltati

    def _pubblica(self, image):
        with self._lock:
            self._image = image
            self._dirty = True

    def _mostra(self, plane, cfg, duration):
        """Tiene un aereo sul pannello per il tempo previsto.

        Con pochi campi selezionati non succede niente di speciale: si disegna
        una volta e si aspetta. Il resto di questo metodo esiste per il caso
        in cui i campi scelti sono piu' di quanti ne stiano su una riga, e
        serve decidere che cosa sacrificare: un'informazione, un po' di
        attesa, o l'immobilita' del pannello.
        """
        layout = self._layout(plane, cfg)
        deadline = time.time() + duration
        intera = "  ".join(layout["details"])

        if (not layout["details"]
                or self._text_width(intera, self._font_small) <= self.width - 4):
            # Ci sta tutto: nessuna modalita' ha motivo di comportarsi
            # diversamente, e il pannello resta fermo.
            self._pubblica(self._render_details(layout, intera))
            self._attendi(deadline)
            return

        mode = cfg.get("overflow", "pages")
        if mode not in OVERFLOW_MODES:
            mode = "pages"

        if mode == "crop":
            self._pubblica(self._render_details(layout, self._troncata(layout["details"])))
            self._attendi(deadline)
        elif mode == "scroll":
            self._scorri(layout, intera, cfg, deadline)
        else:
            self._impagina(layout, cfg, deadline)

    def _attendi(self, deadline):
        while self._running and time.time() < deadline:
            time.sleep(0.1)

    def _impagina(self, layout, cfg, deadline):
        """Alterna gruppi di campi, ognuno dei quali ci sta per intero.

        Le prime due fasce non si toccano: cambia solo il fondo, quindi
        l'aereo non "salta" mentre lo stai leggendo. Se il tempo dell'aereo
        non basta per tutte le pagine, quelle che restano si vedranno al
        passaggio successivo: meglio che non vederle mai.
        """
        pages = self._pagine(layout["details"])
        durata = max(1, int(cfg.get("page_seconds", 3)))
        index = 0
        while self._running and time.time() < deadline:
            self._pubblica(self._render_details(layout, "  ".join(pages[index])))
            # Una pagina cominciata si vede per intero: il tempo dell'aereo e'
            # un minimo, non una ghigliottina. Tagliarla a meta' del suo turno
            # e' esattamente cio' che si e' voluto evitare impaginando.
            self._attendi(time.time() + durata)
            index = (index + 1) % len(pages)

    def _scorri(self, layout, line, cfg, deadline):
        """Fa scorrere la sola fascia dei dettagli, da destra a sinistra.

        Il testo che scorre si legge senza aspettare, ma e' anche l'unica
        parte del pannello in movimento continuo: su una matrice a 29 Hz
        lascia una scia leggera. E' il motivo per cui non e' la modalita'
        predefinita.

        **Una passata cominciata si porta a termine.** Il tempo dell'aereo qui
        e' un minimo, non una scadenza: interromperlo a meta' significherebbe
        far sparire una riga che si sta ancora leggendo, che e' il difetto per
        cui lo scorrimento esisteva. Si cambia aereo solo quando l'ultimo
        carattere e' uscito da sinistra e il tempo previsto e' passato.
        """
        strip = self._striscia(layout, line)
        fondo = self._base(layout)
        fps = max(10, min(60, int(cfg.get("scroll_fps", 30))))
        # La velocita' e' in pixel al secondo **sulla tela del
        # pannello**: su una tela piu' fine (17.4.20) gli stessi pixel
        # sono una frazione della riga, e il testo scorrerebbe tante
        # volte piu' lento quanto e' fine la tela. Vedi
        # `sources.base.fattore_tela`.
        speed = max(10, int(cfg.get("scroll_speed", 40))) * self.fattore
        step = speed / float(fps)
        end = -float(strip.width)

        while self._running:
            position = float(self.width)
            while self._running and position > end:
                canvas = fondo.copy()
                canvas.paste(strip, (int(round(position)), layout["bottom"]))
                self._pubblica(canvas)
                position -= step
                time.sleep(1.0 / fps)
            # Fuori campo a sinistra: qui, e solo qui, si guarda l'orologio.
            if time.time() >= deadline:
                return

    # ------------------------------------------------------------------ rotta

    # ------------------------------------------------------------------
    # Filtro di applicabilita' della rotta (patch locale per Micky).
    # Le banche dati gratuite delle rotte sono storiche: per un numero di
    # volo riciclato possono restituire la rotta di un altro giorno (es.
    # SKW3830 dato come Minneapolis-Fargo mentre atterrava a Seattle).
    # Un aereo basso e vicino a casa sta per forza partendo o arrivando a
    # un aeroporto della zona: se nessuno dei due capi della rotta e' un
    # aeroporto di Seattle, la rotta non e' la sua e si nasconde -- restano
    # numero di volo, tipo, quota, velocita' e distanza, che sono dati
    # veri e in diretta. In quota (sorvoli) la rotta si tiene sempre:
    # li' non c'e' contraddizione possibile.
    # Dal 25 ottobre 2026 "vicino" conta in due sensi: dove l'aereo e'
    # adesso e dove la sua rotta lo portera'. Il pannello mostra un aereo
    # anche quando e' ancora lontano, se passera' entro il raggio -- e
    # SKW4070 ha mostrato cosi' una rotta stale Detroit-Buffalo mentre
    # scendeva su Seattle, perche' al momento dell'interrogazione era
    # ancora oltre gli 80 km. La distanza di passaggio e' gia' calcolata
    # per il pannello e sta in plane["distance"].
    _AEROPORTI_ZONA = {"SEA", "KSEA", "BFI", "KBFI",
                       "RNT", "KRNT", "PAE", "KPAE"}

    def _rotta_plausibile(self, route, plane, casa, raggio=None):
        if not route or casa is None:
            return True
        alt = plane.get("altitude")
        if alt is None or alt >= 12000:
            return True
        try:
            dist = haversine_km(casa[0], casa[1],
                                float(plane["lat"]), float(plane["lon"]))
        except (TypeError, ValueError, KeyError):
            dist = None
        if dist is not None and dist <= 80.0:
            vicino = True
        else:
            # Non e' vicino adesso, ma il pannello lo mostra perche' la
            # sua rotta lo portera' entro il raggio: vale come vicino.
            try:
                passaggio = float(plane.get("distance"))
            except (TypeError, ValueError):
                passaggio = None
            limite = raggio if raggio is not None else 80.0
            vicino = passaggio is not None and passaggio <= limite
        if not vicino:
            return True
        codici = [c.strip().upper() for c in route.split(FRECCIA) if c.strip()]
        if not codici:
            return True
        capi = {codici[0], codici[-1]}
        return bool(capi & self._AEROPORTI_ZONA)

    def resolve_routes(self, planes):
        """Chiede in un colpo solo le rotte di tutti i voli non ancora noti.

        Usa il servizio routeset di adsb.lol, che accetta fino a 100 voli per
        richiesta e restituisce sia i codici ICAO sia quelli IATA, piu' un
        indicatore di attendibilita'. Molto meglio di una richiesta per volo.
        """
        pending = [p for p in planes
                   if p.get("flight") and p["flight"] not in self._route_cache]
        if not pending:
            return

        payload = {"planes": [{"callsign": p["flight"],
                               "lat": float(p.get("lat") or 0.0),
                               "lng": float(p.get("lon") or 0.0)}
                              for p in pending[:100]]}
        try:
            rows = post_json(ROUTESET_URL, payload, timeout=12)
        except Exception as exc:
            print("[airradar] servizio rotte non raggiungibile: %s" % exc)
            return

        if not isinstance(rows, list):
            return

        for row in rows:
            if not isinstance(row, dict):
                continue
            callsign = (row.get("callsign") or "").strip()
            if not callsign:
                continue
            # I codici IATA sono piu' corti e leggibili su un pannello
            # stretto, ma spesso il servizio non li ha e resta solo la grafia
            # ICAO: la tabella di conversione conosce entrambe, quindi
            # ripiegare qui non costa piu' la traduzione.
            codes = row.get("_airport_codes_iata") or ""
            if not codes or codes == "unknown":
                codes = row.get("airport_codes") or ""
            if not codes or codes == "unknown" or "-" not in codes:
                self._route_cache[callsign] = ""
                self._routes_missing += 1
                continue
            route = FRECCIA.join(part.strip() for part in codes.split("-") if part.strip())
            self._route_cache[callsign] = route
            self._routes_found += 1

    # ------------------------------------------------------------ le rotte
    #
    # Patch locale per Micky, ottobre 2026: due fonti incrociate invece
    # di una, e un controllo di eta' su hexdb.
    #
    # Il problema era un nominativo riciclato: hexdb serve per SKW3830
    # ancora la rotta del maggio 2019 (Minneapolis-Fargo), mentre quel
    # volo oggi fa Seattle-Spokane. Le banche dati per nominativo vanno
    # a male cosi', in silenzio, e l'unica difesa che si aveva era il
    # filtro di applicabilita' piu' sotto, che nasconde la rotta invece
    # di correggerla. Ora la ricerca prova prima lo standing data VRS
    # di adsb.lol — che per SKW3830 da' la rotta giusta — e poi hexdb,
    # ma solo se la sua voce non e' piu' vecchia di un anno. Se due
    # fonti sono d'accordo, vince l'accordo; se no, vince l'ordine.
    #
    # L'endpoint hexdb in testo semplice e' stato tolto: porta gli
    # stessi dati dell'API JSON ma senza updatetime, e tenerlo avrebbe
    # fatto rientrare dalla finestra le voci vecchie appena scartate.

    @staticmethod
    def _codici_rotta(testo):
        """I codici di una rotta, normalizzati per confrontarla.

        "KSEA-KGEG-KSEA" e "SEA-GEG-SEA" sono la stessa rotta: i codici
        ICAO statunitensi perdono la K iniziale (quattro lettere che
        cominciano per K sono Stati Uniti per definizione). Il resto
        resta com'e': un codice di tre lettere non si tocca.
        """
        codici = []
        for parte in (testo or "").replace(FRECCIA, "-").split("-"):
            codice = parte.strip().upper()
            if not codice:
                continue
            if len(codice) == 4 and codice.startswith("K"):
                codice = codice[1:]
            codici.append(codice)
        return tuple(codici)

    @staticmethod
    def _stessa_rotta(prima, seconda):
        codici_a = AirRadarSource._codici_rotta(prima)
        codici_b = AirRadarSource._codici_rotta(seconda)
        return bool(codici_a) and codici_a == codici_b

    @staticmethod
    def _hexdb_fresco(updatetime, adesso):
        """Vero se la voce hexdb si puo' ancora mostrare.

        Senza updatetime non si puo' giudicare, e si tiene: togliere
        dati perche' manca un campo sarebbe peggio che mostrarli. Con
        un updatetime piu' vecchio di un anno, invece, la voce e' storia
        e non informazione.
        """
        if updatetime is None:
            return True
        try:
            eta = adesso - float(updatetime)
        except (TypeError, ValueError):
            return True
        return eta <= HEXDB_MAX_AGE_S

    @staticmethod
    def _rotta_da_codici(codici):
        """"SEA-GEG-SEA" in "SEA → GEG → SEA", o "" se non e' una rotta."""
        codici = str(codici or "").strip()
        if ("-" not in codici or len(codici) > 40
                or "unknown" in codici.lower()):
            return ""
        parti = [p.strip() for p in codici.split("-") if p.strip()]
        return FRECCIA.join(parti) if len(parti) >= 2 else ""

    def _rotta_vrs(self, callsign):
        """La rotta dallo standing data VRS di adsb.lol, o "".

        Un 404 vuol dire solo che quel nominativo non c'e' nel file:
        non e' un errore, e' una risposta, e non si stampa niente.
        """
        if len(callsign) < 2:
            return ""
        try:
            data = fetch_json(VRS_URL % (callsign[:2], callsign), timeout=6)
        except Exception:
            return ""
        if not isinstance(data, dict):
            return ""
        # IATA prima: piu' corti e leggibili, stessa regola del routeset.
        return (self._rotta_da_codici(data.get("_airport_codes_iata"))
                or self._rotta_da_codici(data.get("airport_codes")))

    def _rotta_hexdb(self, callsign):
        """La rotta da hexdb.io, solo se la voce non e' vecchia, o ""."""
        try:
            data = fetch_json("https://hexdb.io/api/v1/route/icao/%s" % callsign,
                              timeout=6)
        except Exception:
            return ""
        if not isinstance(data, dict):
            return ""
        if not self._hexdb_fresco(data.get("updatetime"), time.time()):
            return ""
        return self._rotta_da_codici(data.get("route", ""))

    def _lookup_route(self, callsign):
        """Origine e destinazione, da piu' fonti incrociate.

        VRS prima, hexdb (solo se fresca) dopo; se due fonti sono
        d'accordo vince l'accordo, altrimenti vince l'ordine. L'esito
        viene messo in cache anche quando e' negativo, per non
        tempestare i servizi con lo stesso volo sconosciuto.
        """
        callsign = callsign.strip().upper()
        if not callsign:
            return ""
        if callsign in self._route_cache:
            return self._route_cache[callsign]

        candidati = []
        for rotta in (self._rotta_vrs(callsign),
                      self._rotta_hexdb(callsign)):
            if rotta:
                candidati.append(rotta)

        route = ""
        for indice, prima in enumerate(candidati):
            for seconda in candidati[indice + 1:]:
                if self._stessa_rotta(prima, seconda):
                    route = prima
                    break
            if route:
                break
        if not route and candidati:
            route = candidati[0]

        self._route_cache[callsign] = route
        if not route:
            self._routes_missing += 1
        else:
            self._routes_found += 1
        return route

    # ------------------------------------------------------------------ disegno

    @staticmethod
    def _format_field(key, plane, cfg=None):
        """Il valore di un campo, gia' formattato per il pannello.

        `cfg` porta le unita' di misura scelte. E' facoltativo perche' questa
        funzione la chiamano anche il registro e le prove, dove le unita'
        predefinite vanno benissimo.
        """
        scelte = cfg or {}
        try:
            if key == "route":
                # Il codice grezzo resta nel dato; qui si converte solo cio'
                # che finisce sul pannello, dove ci stanno pochi caratteri.
                return lookup.route(plane.get("route") or "")
            if key == "type":
                return lookup.short("aircraft", plane.get("type") or "")
            if key == "airline":
                # Non e' un campo che arriva dal servizio: sta nelle prime
                # tre lettere del nominativo.
                return lookup.airline(plane.get("flight") or "")
            if key == "reg":
                return plane.get("reg") or ""
            if key == "hex":
                return plane.get("hex") or ""
            if key == "squawk":
                return plane.get("squawk") or ""
            if key == "altitude":
                if plane.get("altitude") is None:
                    return ""
                valore, simbolo = convert("altitude", plane["altitude"],
                                          scelte.get("unit_altitude", "ft"))
                return "%d%s" % (round(valore), simbolo)
            if key == "speed":
                valore, simbolo = convert("speed", plane["speed"],
                                          scelte.get("unit_speed", "kt"))
                return "%d%s" % (round(valore), simbolo)
            if key == "track":
                return "%d°" % int(plane["track"])
            if key == "distance":
                valore, simbolo = convert("distance", plane["distance"],
                                          scelte.get("unit_distance", "km"))
                return "%.1f%s" % (valore, simbolo)
        except (TypeError, ValueError, KeyError):
            return ""
        return ""

    # -------------------------------------------------------------- disegno

    def _text_width(self, text, font):
        return ImageDraw.Draw(_SCRATCH).textbbox((0, 0), text, font=font)[2]

    def _layout(self, plane, cfg):
        """Quello che va disegnato, prima di decidere *come* disegnarlo.

        Separare il calcolo dal disegno serve perche' la fascia dei dettagli
        ha tre comportamenti possibili quando non ci sta — troncata, a pagine,
        scorrevole — e tutti e tre partono dagli stessi campi, dagli stessi
        colori e dalle stesse tre fasce.
        """
        wanted = cfg.get("fields") or ["route", "type", "altitude", "speed", "distance"]

        # La rotta prende la fascia centrale e lascia il fondo agli altri campi.
        route_line = ""
        if "route" in wanted:
            grezza = plane.get("route") or ""
            if grezza:
                route_line = lookup.route(grezza)
                if self._text_width(route_line, self._font_small) > self.width - 4:
                    # I nomi non ci stanno: meglio i codici, che ci stanno
                    # sempre, che un testo tagliato a meta'.
                    route_line = grezza

        details = []
        for key, _label in FIELD_LIST:
            if key not in wanted or (key == "route" and route_line):
                continue
            value = self._format_field(key, plane, cfg)
            if value:
                details.append(value)
        if not details and not route_line:
            details.append("%.1fkm" % plane["distance"])

        info_color = parse_color(cfg.get("info_color", "#ff8c1a"), (255, 140, 26))

        # Le tre fasce si ricavano dall'altezza, non da numeri fissi: il
        # pannello potrebbe non essere alto 64 pixel.
        bottom = self.height - max(14, int(self.height * 0.31))
        middle = 2 + max(14, int(self.height * 0.40)) + 1
        # Se le due righe si toccherebbero, la rotta sale di quel poco.
        middle = min(middle, bottom - max(9, int(self.height * 0.20)) - 1)

        return {
            "title": plane["flight"] or plane["reg"] or plane["hex"] or "SCONOSCIUTO",
            # I codici della rotta accanto all'identificativo: corti, sempre
            # della stessa lunghezza, dicono in un colpo d'occhio da dove a
            # dove. Si mostrano nella forma **IATA** anche quando il servizio
            # ha risposto in ICAO: tre lettere invece di quattro, e sono
            # quelle stampate sul biglietto.
            "codes": lookup.route((plane.get("route") or "").strip(), index=2),
            "title_color": parse_color(cfg.get("callsign_color", "#00d0ff"),
                                       (0, 208, 255)),
            "route": route_line,
            # Vuoto = segue il colore dei dettagli, cosi' chi non tocca nulla
            # non vede cambiare niente.
            "route_color": parse_color(cfg.get("route_color") or "", info_color),
            "details": details,
            "info_color": info_color,
            "middle": middle,
            "bottom": bottom,
        }

    def _base(self, layout):
        """Le due fasce che non cambiano mai: identificativo e rotta.

        L'identificativo sta a **sinistra**, non al centro, e i codici della
        rotta all'estremita' opposta, in caratteri piccoli e centrati
        verticalmente rispetto a lui. Il numero di volo ha lunghezza
        variabile: centrarlo lo faceva ballare da un aereo all'altro, mentre
        ancorato al bordo resta fermo e lo sguardo lo trova sempre nello
        stesso punto.
        """
        image = Image.new("RGB", (self.width, self.height), (0, 0, 0))
        draw = ImageDraw.Draw(image)

        def misura(text, font):
            box = draw.textbbox((0, 0), text, font=font)
            return box[2] - box[0], box[3] - box[1], box[0], box[1]

        def centrato(text, font, y, color):
            w, _h, off_x, _off_y = misura(text, font)
            draw.text(((self.width - w) // 2 - off_x, y), text, font=font, fill=color)

        titolo = layout["title"]
        w_titolo, h_titolo, off_x, off_y = misura(titolo, self._font_big)
        draw.text((MARGINE - off_x, 2), titolo, font=self._font_big,
                  fill=layout["title_color"])

        codici = layout.get("codes") or ""
        if codici:
            w_cod, h_cod, off_cx, off_cy = misura(codici, self._font_small)
            x_codici = self.width - MARGINE - w_cod - off_cx
            if x_codici >= MARGINE + w_titolo + SPAZIO:
                # Centrati sull'altezza dell'identificativo: due corpi diversi
                # sulla stessa riga si leggono come una cosa sola quando
                # condividono l'asse, non la base.
                centro = 2 + off_y + h_titolo / 2.0
                y_codici = int(round(centro - h_cod / 2.0)) - off_cy
                draw.text((x_codici, max(0, y_codici)), codici,
                          font=self._font_small, fill=layout["route_color"])

        if layout["route"]:
            centrato(layout["route"], self._font_small,
                     layout["middle"], layout["route_color"])
        return image

    def _troncata(self, details):
        """La riga piu' lunga che ci sta, buttando via campi dal fondo.

        E' il comportamento storico: semplice, ma qualche informazione si
        perde senza dirlo. Resta disponibile per chi preferisce un pannello
        immobile.
        """
        details = list(details)
        line = "  ".join(details)
        while (self._text_width(line, self._font_small) > self.width - 4
               and len(details) > 1):
            details.pop(-2 if len(details) > 2 else -1)
            line = "  ".join(details)
        return line

    def _pagine(self, details):
        """Divide i dettagli in gruppi che ci stanno per intero.

        Nessun campo viene perso: quelli che non entrano nella prima pagina
        vanno nella seconda. Un campo cosi' lungo da non starci da solo resta
        comunque una pagina sua, tagliata dal bordo: e' il caso limite, e
        toglierlo del tutto sarebbe peggio.
        """
        pages = []
        current = []
        for value in details:
            prova = current + [value]
            if current and self._text_width("  ".join(prova),
                                            self._font_small) > self.width - 4:
                pages.append(current)
                current = [value]
            else:
                current = prova
        if current:
            pages.append(current)
        return pages or [[]]

    def _render_details(self, layout, line):
        image = self._base(layout)
        if not line:
            return image
        draw = ImageDraw.Draw(image)
        box = draw.textbbox((0, 0), line, font=self._font_small)
        draw.text(((self.width - (box[2] - box[0])) // 2 - box[0],
                   layout["bottom"]), line,
                  font=self._font_small, fill=layout["info_color"])
        return image

    def _striscia(self, layout, line):
        """La riga dei dettagli su tela propria, per farla scorrere.

        Alta quanto la sola fascia bassa, non quanto il pannello: cosi'
        scorrendo passa sotto identificativo e rotta senza cancellarli.
        """
        larghezza = max(1, self._text_width(line, self._font_small))
        altezza = max(1, self.height - layout["bottom"])
        strip = Image.new("RGB", (larghezza, altezza), (0, 0, 0))
        draw = ImageDraw.Draw(strip)
        box = draw.textbbox((0, 0), line, font=self._font_small)
        draw.text((-box[0], 0), line,
                  font=self._font_small, fill=layout["info_color"])
        return strip

    def _render(self, plane, cfg):
        """Tre fasce: identificativo, rotta, dettagli.

        Fra il numero di volo in alto e la riga dei dettagli in basso restava
        una banda vuota di una ventina di pixel. Metterci la rotta non serve
        solo a riempirla: le toglie di dosso la concorrenza per la larghezza.
        Su una riga sola, "Orio al Serio->Stansted" mangiava lo spazio di
        modello e quota, che venivano scartati per far stare tutto.

        Questa e' l'immagine singola: la usano l'anteprima della web UI e i
        casi in cui i dettagli ci stanno tutti. Quando non ci stanno, la
        scelta fra troncare, impaginare e far scorrere la prende `_mostra`.
        """
        layout = self._layout(plane, cfg)
        return self._render_details(layout, self._troncata(layout["details"]))
