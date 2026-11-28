"""Media Player.

Ogni 20-30 secondi (intervallo casuale) nasconde l'orologio e mostra un
contenuto scelto a caso da una cartella: una foto per qualche secondo
oppure un video/animazione. Poi restituisce il display.

**Non si pesca a caso da tutto.** Prima si sorteggia il gruppo -- ferme o
animate, secondo la manopola `quota_animazioni` -- e poi il file dentro al
gruppo. La differenza non e' teorica: una libreria con novemila PNG e mille
GIF, pescando a caso da tutto, mostra una GIF ogni dieci contenuti, e non
c'e' impostazione che possa cambiarlo. Sorteggiando prima il gruppo, la
proporzione la decidi tu e non la cartella.

La cartella e' raggiungibile via SMB e via upload dalla web UI. I file
vengono adattati al pannello con ffmpeg, quindi si possono caricare i
principali formati senza preparazione manuale. Sono supportate anche le
raccolte scaricate da Pixelcade, tipicamente GIF animate a bassa
risoluzione: vengono usate anche quando Batocera non e' in funzione.
"""

import datetime
import os
import random
import re
import shutil
import subprocess
import threading
import time

from PIL import Image

import fasce

from .base import Source

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".ppm", ".tif", ".tiff"}
VIDEO_EXT = {".gif", ".mp4", ".m4v", ".avi", ".mkv", ".mov", ".webm", ".mpg",
             ".mpeg", ".wmv", ".flv"}
ALL_EXT = IMAGE_EXT | VIDEO_EXT

# Cartelle di servizio create da Samba o dai sistemi operativi.
SKIP_DIRS = {".AppleDouble", ".Trashes", "__MACOSX", ".git", "@eaDir"}

# Per quanto tempo l'elenco dei file resta valido senza rileggere il disco.
# Una libreria come quella di Pixelcade puo' contenere decine di migliaia di
# file: percorrerla a ogni cambio di contenuto e a ogni richiesta della web UI
# tiene occupati CPU e scheda SD, e sul pannello questo si vede come righe
# bianche. L'elenco cambia di rado, quindi si tiene in memoria.
SCAN_TTL = 300.0

_scan_lock = threading.Lock()
_scan_cache = {}          # root -> (istante, elenco)
_gruppi_cache = {}        # root -> (elenco, (fermi, animati))
_natale_cache = {}        # (root, cartella) -> (elenco, (feste, resto))


def is_supported(name):
    return os.path.splitext(name)[1].lower() in ALL_EXT


def walk_media(root):
    """Percorre il disco. Da usare solo attraverso `scan_media`."""
    found = []
    if not os.path.isdir(root):
        return found
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in files:
            if name.startswith("."):
                continue
            if is_supported(name):
                found.append(os.path.join(base, name))
    found.sort()
    return found


def scan_media(root, force=False):
    """Elenco dei file utilizzabili sotto `root`, con cache.

    Con `force` la cache viene ignorata: lo usano l'upload e la
    cancellazione, che sanno di aver cambiato il contenuto della cartella.
    """
    now = time.time()
    if not force:
        with _scan_lock:
            entry = _scan_cache.get(root)
        if entry and now - entry[0] < SCAN_TTL:
            return entry[1]

    found = walk_media(root)
    with _scan_lock:
        _scan_cache[root] = (time.time(), found)
    return found


def invalidate_scan(root=None):
    """Butta via la cache: la prossima richiesta rileggera' il disco."""
    with _scan_lock:
        if root is None:
            _scan_cache.clear()
            _gruppi_cache.clear()
            _natale_cache.clear()
        else:
            _scan_cache.pop(root, None)
            _gruppi_cache.pop(root, None)
            for chiave in [c for c in _natale_cache if c[0] == root]:
                _natale_cache.pop(chiave, None)


def cached_count(root):
    """Numero di file noti senza toccare il disco. -1 se non e' mai stato letto."""
    with _scan_lock:
        entry = _scan_cache.get(root)
    return len(entry[1]) if entry else -1


def divide(files):
    """Spacca l'elenco in (immagini ferme, animazioni e video).

    La regola e' l'estensione e nient'altro: aprire quarantamila file per
    contare i fotogrammi di ognuno vorrebbe dire tenere occupata la scheda SD
    per minuti a ogni scansione, e sul pannello quello si vede. Il prezzo e'
    che una GIF di un fotogramma solo passa per animazione: e' un caso raro e
    innocuo, e chi ne ha una la rinomina.
    """
    fermi, animati = [], []
    for path in files:
        (fermi if os.path.splitext(path)[1].lower() in IMAGE_EXT
         else animati).append(path)
    return fermi, animati


def gruppi(root):
    """(fermi, animati) per questa cartella, con la stessa cache della scansione."""
    files = scan_media(root)
    with _scan_lock:
        entry = _gruppi_cache.get(root)
        if entry and entry[0] is files:
            return entry[1]
    divisi = divide(files)
    with _scan_lock:
        _gruppi_cache[root] = (files, divisi)
    return divisi


# La cartella delle feste e il periodo in cui si guarda dentro. Vedi
# `natalizi_e_altri` e `nel_periodo`.
NATALE_PREDEFINITA = "Santa"
NATALE_DA = "01-12"
NATALE_A = "06-01"
# I tre modi, dentro il periodo. Fuori dal periodo la cartella delle feste
# non si apre affatto: e' tutto il senso di avercela messa.
NATALE_MODI = ("tutto", "solo", "alterna")


def _giorno_e_mese(testo, difetto):
    """«GG-MM», «GG/MM» o «GG.MM» -> (mese, giorno). Storto -> `difetto`."""
    pezzi = re.split(r"[-/. ]+", str(testo or "").strip())
    try:
        giorno, mese = int(pezzi[0]), int(pezzi[1])
    except (IndexError, ValueError):
        return difetto
    if not (1 <= mese <= 12 and 1 <= giorno <= 31):
        return difetto
    return (mese, giorno)


def nel_periodo(oggi, da=NATALE_DA, a=NATALE_A):
    """Vero se `oggi` cade nel periodo, estremi compresi.

    Il periodo si scrive giorno e mese, senza anno, perche' il Natale torna:
    e per la stessa ragione puo' **scavalcare l'anno** -- dal primo dicembre
    al sei gennaio e' un intervallo che passa per capodanno, e un confronto
    ingenuo direbbe che non contiene nessun giorno.
    """
    inizio = _giorno_e_mese(da, _giorno_e_mese(NATALE_DA, (12, 1)))
    fine = _giorno_e_mese(a, _giorno_e_mese(NATALE_A, (1, 6)))
    quando = (oggi.month, oggi.day)
    if inizio <= fine:
        return inizio <= quando <= fine
    return quando >= inizio or quando <= fine


def natalizi_e_altri(root, cartella=NATALE_PREDEFINITA):
    """(contenuti della cartella delle feste, tutto il resto).

    La divisione e' sul **percorso**, non sul nome del file: dentro quella
    cartella ci sta quello che ci si mette, sottocartelle comprese.
    """
    files = scan_media(root)
    nome = (cartella or "").strip().strip("/\\")
    if not nome:
        return [], list(files)
    with _scan_lock:
        entry = _natale_cache.get((root, nome))
        if entry and entry[0] is files:
            return entry[1]
    dentro = os.path.join(os.path.abspath(root), nome) + os.sep
    feste, resto = [], []
    for percorso in files:
        (feste if os.path.abspath(percorso).startswith(dentro)
         else resto).append(percorso)
    divisi = (feste, resto)
    with _scan_lock:
        _natale_cache[(root, nome)] = (files, divisi)
    return divisi


def scegli(root, quota, sorteggio=None):
    """Il prossimo contenuto da mostrare, o None se la cartella e' vuota.

    `quota` e' quanta parte dei contenuti deve essere animata, da 0 a 100.
    Prima si sorteggia **il gruppo**, poi il file dentro al gruppo: e' questo
    che rende il risultato indipendente da come e' fatta la libreria. Pescare
    a caso da tutto, come si faceva prima, vuol dire che una cartella con
    9.000 PNG e 1.000 GIF mostra una GIF ogni dieci contenuti, e non c'e'
    manopola che tenga.

    Se il gruppo sorteggiato e' vuoto si pesca dall'altro: meglio una foto in
    piu' che un turno saltato, e chi ha solo PNG non deve accorgersi che
    questa manopola esiste.
    """
    return scegli_fra(scan_media(root), quota, sorteggio,
                      divisi=gruppi(root))


def scegli_fra(files, quota, sorteggio=None, divisi=None):
    """Lo stesso sorteggio, ma su un elenco gia' scelto.

    Serve alla cartella delle feste: il gruppo da cui pescare lo decide il
    calendario, e qui si pesca e basta. Chi ha gia' la divisione fra fermi e
    animati la passa e si risparmia il giro.
    """
    fermi, animati = divisi if divisi is not None else divide(files)
    if not fermi and not animati:
        return None
    sorteggio = sorteggio or random.random
    voluto = animati if sorteggio() * 100 < max(0, min(100, quota)) else fermi
    return random.choice(voluto or fermi or animati)


def have_ffmpeg():
    return shutil.which("ffmpeg") is not None


class MediaPlayerSource(Source):
    name = "mediaplayer"
    label = "Media Player"
    priority = 50

    def __init__(self, cfg, width, height):
        super().__init__(cfg, width, height)
        self._running = False
        self._thread = None
        self._wake = threading.Event()

        self._lock = threading.Lock()
        self._image = None
        self._dirty = False

        self._showing = False
        self._current = None
        self._shown = 0
        # A chi tocca, quando le feste si alternano al resto. Si tiene qui e
        # non nella configurazione: e' il segnaposto di un giro, non una
        # preferenza da ricordare al riavvio.
        self._tocca_feste = True
        self._error = None

    # ------------------------------------------------------------------ ciclo di vita

    def start(self):
        if self._running:
            return
        self._running = True
        self._wake.clear()
        self._thread = threading.Thread(target=self._loop, name="mediaplayer", daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        self._showing = False
        self._wake.set()

    def trigger_now(self):
        """Salta l'attesa e mostra subito il contenuto successivo."""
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
            # Fermo per la fascia oraria non e' fermo perche' spento: senza
            # dirlo, l'unica spiegazione visibile e' un interruttore acceso
            # accanto a un servizio che non fa niente.
            if self.cfg["services"].get(self.name) \
                    and not fasce.media_consentito(self.cfg):
                inizio, fine = fasce.fascia_media(self.cfg)
                return self.t("status.media.offhours", lang,
                              start=inizio, end=fine)
            return self.t("status.disabled", lang)
        if self._error:
            return self.t("status.media.error", lang,
                          name=self._error[0], error=self._error[1])
        # Solo il numero gia' noto: lo stato viene chiesto spesso e non deve
        # mai far ripartire una scansione del disco.
        count = cached_count(self.cfg["mediaplayer"]["media_dir"])
        if self._showing and self._current:
            return self.t("status.media.playing", lang,
                          name=os.path.basename(self._current))
        if count < 0:
            return self.t("status.media.unread", lang)
        if count == 0:
            return self.t("status.media.empty", lang)
        return self.t("status.media.waiting", lang, count=count, shown=self._shown)

    # ------------------------------------------------------------------ ciclo principale

    def _loop(self):
        while self._running:
            cfg = self.cfg["mediaplayer"]
            low = max(3, int(cfg["min_interval"]))
            high = max(low, int(cfg["max_interval"]))
            delay = random.uniform(low, high)

            # Attesa interrompibile: stop() o trigger_now() la accorciano.
            self._wake.wait(delay)
            self._wake.clear()
            if not self._running:
                return

            path = self._prossimo(cfg)
            if path is None:
                self._error = None
                continue

            self._current = path
            try:
                if os.path.splitext(path)[1].lower() in IMAGE_EXT:
                    self._show_image(path, cfg)
                else:
                    self._show_video(path, cfg)
                self._error = None
                self._shown += 1
            except Exception as exc:  # un file rovinato non deve fermare il servizio
                # Nome ed errore restano separati: la frase viene composta
                # nella lingua dell'interfaccia solo al momento di mostrarla.
                self._error = (os.path.basename(path), str(exc))
                print("[media] errore su %s: %s" % self._error)
            finally:
                self._showing = False
                self._current = None
                # E il fotogramma appena mostrato **si butta**. Tenerlo era il
                # difetto: alla presa del pannello l'arbitro chiede alla
                # sorgente di ridisegnare, e la sorgente ridisegnava il
                # contenuto **di prima** -- che restava li' finche' il nuovo
                # non era pronto. Su una GIF non si vedeva, perche' venti
                # fotogrammi al secondo lo coprono in cinquanta millesimi; su
                # un'immagine ferma restava in faccia per un paio di secondi.
                self._dimentica()

    # ------------------------------------------------------------- la scelta

    def _prossimo(self, cfg):
        """Il prossimo contenuto, tenendo conto della cartella delle feste.

        *«Voglio una sottocartella che si chiama Santa con le gif natalizie,
        un flag per decidere se far vedere tutto, solo quelle di Natale o
        entrambe una per tipo, e poter stabilire in che periodo.»*

        Fuori dal periodo la cartella delle feste **non si apre**: e' tutto
        il senso di averla separata, e vale qualunque sia il modo -- un
        pupazzo di neve a luglio non lo vuole nessuno. Dentro il periodo
        decide il modo:

        * `tutto`    la libreria intera, feste comprese, mescolate;
        * `solo`     soltanto la cartella delle feste;
        * `alterna`  una di qua e una di la', a turno.

        Dove un gruppo e' vuoto si pesca dall'altro invece di saltare il
        turno: chi non ha ancora caricato niente nella cartella non deve
        accorgersi che questa manopola esiste.
        """
        root = cfg["media_dir"]
        quota = cfg.get("quota_animazioni", 60)
        feste_conf = cfg.get("natale") or {}
        if not feste_conf.get("enabled", True):
            return scegli(root, quota)
        feste, resto = natalizi_e_altri(
            root, feste_conf.get("cartella", NATALE_PREDEFINITA))
        if not feste:
            return scegli_fra(resto, quota)
        dentro = nel_periodo(datetime.date.today(),
                             feste_conf.get("da", NATALE_DA),
                             feste_conf.get("a", NATALE_A))
        if not dentro:
            return scegli_fra(resto, quota)
        modo = str(feste_conf.get("modo", "alterna")).strip().lower()
        if modo not in NATALE_MODI:
            modo = "alterna"
        if modo == "solo":
            return scegli_fra(feste, quota)
        if modo == "alterna" and resto:
            tocca = feste if self._tocca_feste else resto
            self._tocca_feste = not self._tocca_feste
            return scegli_fra(tocca, quota)
        if modo == "alterna":
            return scegli_fra(feste, quota)
        return scegli(root, quota)

    # ------------------------------------------------------------------ riproduzione

    def _publish(self, image):
        with self._lock:
            self._image = image
            self._dirty = True

    def _dimentica(self):
        """Lascia andare il fotogramma: non e' piu' roba da mostrare.

        `frame()` torna None finche' non ce n'e' uno nuovo, e un None vuol
        dire «non ho niente da dire»: il pannello resta a chi ce l'ha --
        l'orologio, di solito -- invece di ricevere una fotografia scaduta.
        """
        with self._lock:
            self._image = None
            self._dirty = False

    def _show_image(self, path, cfg):
        image = self._load_image(path, cfg)
        self._publish(image)
        self._showing = True
        deadline = time.time() + max(1, int(cfg["image_duration"]))
        while self._running and time.time() < deadline:
            time.sleep(0.1)

    def _load_image(self, path, cfg):
        """Carica con Pillow; se il formato non e' gestito ripiega su ffmpeg."""
        try:
            with Image.open(path) as src:
                return self._fit(src.convert("RGB"), cfg)
        except Exception:
            if not have_ffmpeg():
                raise
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", path, "-frames:v", "1",
                 "-vf", self._filter(cfg), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                capture_output=True, timeout=30).stdout
            expected = self.width * self.height * 3
            if len(raw) < expected:
                raise RuntimeError("ffmpeg non ha prodotto un fotogramma valido")
            return Image.frombytes("RGB", (self.width, self.height), raw[:expected])

    def _fit(self, image, cfg):
        """Adatta l'immagine al pannello secondo la modalita' configurata."""
        resample = Image.NEAREST if cfg["pixel_art"] else Image.LANCZOS
        target = self.width / self.height
        ratio = image.width / max(1, image.height)

        if cfg["scale_mode"] == "fill":
            if ratio > target:
                new_w = int(image.height * target)
                left = (image.width - new_w) // 2
                image = image.crop((left, 0, left + new_w, image.height))
            else:
                new_h = int(image.width / target)
                top = (image.height - new_h) // 2
                image = image.crop((0, top, image.width, top + new_h))
            return image.resize((self.width, self.height), resample)

        # fit: mantiene le proporzioni e centra su fondo nero
        scale = min(self.width / image.width, self.height / image.height)
        size = (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
        scaled = image.resize(size, resample)
        canvas = Image.new("RGB", (self.width, self.height), (0, 0, 0))
        canvas.paste(scaled, ((self.width - size[0]) // 2, (self.height - size[1]) // 2))
        return canvas

    def _filter(self, cfg):
        flags = "neighbor" if cfg["pixel_art"] else "lanczos"
        if cfg["scale_mode"] == "fill":
            return ("scale=%d:%d:force_original_aspect_ratio=increase:flags=%s,"
                    "crop=%d:%d" % (self.width, self.height, flags, self.width, self.height))
        return ("scale=%d:%d:force_original_aspect_ratio=decrease:flags=%s,"
                "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black"
                % (self.width, self.height, flags, self.width, self.height))

    def _show_video(self, path, cfg):
        if not have_ffmpeg():
            raise RuntimeError("ffmpeg non installato")

        fps = max(5, int(cfg["video_fps"]))
        duration = max(1, int(cfg["video_duration"]))
        frame_bytes = self.width * self.height * 3

        # -stream_loop -1 fa ripetere le animazioni brevi (tipiche di Pixelcade)
        # fino a coprire l'intera durata prevista.
        proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", path, "-an",
             "-vf", self._filter(cfg), "-r", str(fps),
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

        period = 1.0 / fps
        # Il tempo comincia **dal primo fotogramma**, non da adesso: ffmpeg ci
        # mette da mezzo secondo a due ad aprire un file grande, e quel tempo
        # veniva tolto ai secondi di visione invece che all'attesa.
        deadline = None
        try:
            while self._running and (deadline is None or time.time() < deadline):
                started = time.time()
                raw = proc.stdout.read(frame_bytes)
                if not raw or len(raw) < frame_bytes:
                    break
                self._publish(Image.frombytes("RGB", (self.width, self.height), raw))
                if deadline is None:
                    # Solo adesso il Media Player ha qualcosa da far vedere, e
                    # solo adesso chiede il pannello. Dichiararsi pronti prima
                    # vuol dire prenderselo per mostrarci sopra il contenuto
                    # di prima.
                    self._showing = True
                    deadline = time.time() + duration
                elapsed = time.time() - started
                if elapsed < period:
                    time.sleep(period - elapsed)
        finally:
            try:
                proc.kill()
                proc.stdout.close()
            except Exception:
                pass
            proc.wait(timeout=5)
