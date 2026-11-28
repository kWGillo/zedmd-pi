"""Interfaccia web del DMD.

Gira sulla porta 8080. La porta 80 e' riservata all'handshake ZeDMD,
servito da `zedmd_http.py`, che redirige qui ogni altro percorso.
"""

import hmac
import json
import os
import re
import secrets
import socket
import subprocess
import threading
import time

from flask import (Flask, has_request_context, jsonify, redirect,
                   render_template, request, send_file, url_for)
from werkzeug.utils import secure_filename

import bt
import cassa
import dmdconf
import domande
import energia
import fasce
import i18n
import libcheck
import compleanni
import doomsetup
import gbsetup
import autotune
import gcalendar
import lookup
import rifiuti
import scadenze
import nowplaying
import piattaforma
import presets
import ota
import pulizia
import pulsante
import rete
import satelliti
import statusplayer
import suoni
import vibra
import webcam
import spotifyapi
from sources import (DOOM_PULSANTI, DOOM_TASTI, FIELD_LIST, GB_PULSANTI,
                     HOLD_SECONDS, LANGUAGES, OVERFLOW_MODES,
                     PROVIDER_LIST, SIZE_KEYS, SLOTS, UNIT_KEYS,
                     controlla_wad, elenco_rom, giochi_elenco,
                     palette_scelte,
                     gruppi, invalidate_scan, is_supported, joystick,
                     normalize_list, scan_media, have_ffmpeg, tastiere, usable)
import sources.media as media_mod
from version import __version__

# Ogni quanto la pagina della gestione media dice che c'e' ancora qualcuno.
# Tre battiti stanno dentro il tempo di attesa dell'arbitro: uno perso per un
# wifi lento non fa cadere la modalita'.
MANAGER_BEAT = 10

# Dove finiscono le copie della configurazione prima di un'importazione.
BACKUP_DIR = "/var/lib/dmd"

COMMON_TIMEZONES = [
    "Europe/Rome", "Europe/London", "Europe/Paris", "Europe/Berlin",
    "Europe/Madrid", "Europe/Lisbon", "Europe/Amsterdam", "Europe/Zurich",
    "Europe/Vienna", "Europe/Athens", "UTC", "America/New_York",
    "America/Los_Angeles", "Asia/Tokyo", "Australia/Sydney",
]


def all_timezones():
    try:
        from zoneinfo import available_timezones
        return sorted(available_timezones())
    except Exception:
        return COMMON_TIMEZONES


def local_ips():
    found = []
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5)
        for token in out.stdout.split():
            if ":" not in token and not token.startswith("127."):
                found.append(token)
    except Exception:
        pass
    if not found:
        try:
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            probe.connect(("8.8.8.8", 80))
            found.append(probe.getsockname()[0])
            probe.close()
        except Exception:
            pass
    return found


def run_cmd(args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=15)
        return result.returncode == 0, (result.stdout + result.stderr).strip()
    except Exception as exc:
        return False, str(exc)


def apply_timezone(cfg):
    time_cfg = cfg["time"]
    if time_cfg["dst_auto"]:
        target = time_cfg["timezone"]
    else:
        # Convenzione POSIX: il segno di Etc/GMT e' invertito.
        target = "Etc/GMT%+d" % (-int(time_cfg["utc_offset"]))
    ok, message = run_cmd(["timedatectl", "set-timezone", target])
    if ok:
        os.environ["TZ"] = target
        time.tzset()
    return ok, message


def apply_ntp(cfg):
    server = cfg["time"]["ntp_server"].strip()
    if not server:
        return False, "server NTP vuoto"
    try:
        with open("/etc/systemd/timesyncd.conf", "w") as handle:
            handle.write("[Time]\nNTP=%s\nFallbackNTP=pool.ntp.org\n" % server)
    except OSError as exc:
        return False, str(exc)
    run_cmd(["timedatectl", "set-ntp", "true"])
    return run_cmd(["systemctl", "restart", "systemd-timesyncd"])


def ntp_status():
    ok, out = run_cmd(["timedatectl", "show",
                       "-p", "NTP", "-p", "NTPSynchronized", "-p", "Timezone"])
    info = {}
    if ok:
        for line in out.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                info[key] = value
    return info


def _clock_source():
    """La classe dell'orologio, importata al momento.

    In cima al file no: `sources` tira dentro PIL e tutte le sorgenti, e la
    web UI la si importa anche dalle prove che con il pannello non c'entrano.
    Serve solo per leggere una costante -- la corsa del cursore dell'offset --
    e quella deve stare accanto al codice che la usa, non copiata qui.
    """
    from sources.clock import ClockSource
    return ClockSource


def _colore_di_quest_ora():
    """Il colore casuale dell'ora in corso, per mostrarlo accanto alla spunta."""
    from sources.clock import colore_casuale, colore_esadecimale
    return colore_esadecimale(colore_casuale())


def create_app(runtime):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 512 * 1024 * 1024
    cfg = runtime.cfg

    def current_language():
        """Lingua di questa richiesta: preferenza salvata, poi browser.

        Fuori da una richiesta — un errore in fase di avvio, un template reso
        da codice di servizio — `request` non esiste: chiederglielo
        solleverebbe un'eccezione, quindi si guarda prima se il contesto c'e'.
        """
        header = ""
        if has_request_context():
            header = request.headers.get("Accept-Language", "")
        return i18n.resolve(cfg["web"].get("language"), header)

    @app.context_processor
    def inject_globals():
        # `display` si importa qui dentro come in `page_video`: in cima al
        # file tirerebbe dentro la libreria matrice all'avvio dell'interfaccia
        # web, che gira anche dove quella libreria non c'e'.
        import display as _display
        lang = current_language()
        return {
            "version": __version__,
            "lang": lang,
            "languages": i18n.LANGUAGES,
            "github_url": i18n.GITHUB_URL,
            # Il pallino accanto ad "Aggiornamenti" nel menu. Sta fra i
            # globali perche' deve vedersi da qualunque pagina: la pagina
            # degli aggiornamenti e' l'ultima che uno apre per caso, ed e'
            # esattamente il motivo per cui il controllo quotidiano non era
            # mai servito a niente.
            "c_e_novita": bool((getattr(runtime, "update_info", None)
                                or {}).get("available")),
            "c_e_esito": bool(ota.ultimo_esito()),
            # La voce «Video» nel menu: su un apparecchio col pannello non
            # c'e'. Il perche' sta in `display.video_nel_menu`.
            "menu_video": _display.video_nel_menu(cfg),
            # `t` chiude sulla lingua della richiesta: nei template basta
            # scrivere t('chiave'), senza ripetere ogni volta la lingua.
            "t": lambda key, **values: i18n.translate(key, lang, **values),
        }

    @app.template_filter("timestamp")
    def _timestamp(value):
        try:
            return time.strftime("%d/%m/%Y %H:%M", time.localtime(float(value)))
        except (TypeError, ValueError):
            return i18n.translate("common.never", current_language())

    @app.template_filter("mmss")
    def _mmss(value):
        return nowplaying.format_time(value)

    # ------------------------------------------------------------ protocollo ZeDMD
    # Serviti anche qui per poterli provare con curl sulla porta 8080;
    # il client reale usa il server dedicato sulla porta 80.

    def _bussola_web(gradi):
        if gradi is None:
            return "?"
        punti = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                 "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
        return punti[int((gradi + 11.25) % 360 / 22.5)]

    def _limite(valore, default, basso, alto, intero=False):
        """Un numero dal modulo web, tenuto dentro i suoi estremi."""
        try:
            n = float(valore)
        except (TypeError, ValueError):
            return default
        n = max(basso, min(alto, n))
        return int(n) if intero else n

    def plain(body):
        return app.response_class(str(body), mimetype="text/plain")

    @app.route("/handshake")
    def zedmd_handshake():
        return plain(runtime.zedmd.handshake_string())

    @app.route("/get_width")
    def zedmd_width():
        return plain(runtime.display.width)

    @app.route("/get_height")
    def zedmd_height():
        return plain(runtime.display.height)

    @app.route("/get_version")
    def zedmd_version():
        return plain(cfg["zedmd"]["firmware_version"])

    @app.route("/get_protocol")
    def zedmd_protocol():
        return plain(cfg["zedmd"]["transport"])

    # ------------------------------------------------------------ pagine

    @app.route("/")
    def page_settings():
        return render_template(
            "settings.html", cfg=cfg, ips=local_ips(),
            hostname=socket.gethostname(),
            sleeping=runtime.sleeping, night=runtime.night,
            presets=presets.choices(cfg["panel"]),
            preset_now=presets.detect(cfg["panel"]),
            pannello_possibile=piattaforma.pannello_possibile(),
            taratura=autotune.stato(), taratura_in_corso=autotune.in_corso(),
            cablaggi=presets.CABLAGGI,
            config_result=request.args.get("config_result"),
            audio=suoni.stato(cfg),
            result=request.args.get("result"), page="settings")

    @app.route("/telecamera")
    def page_telecamera():
        """La webcam: quale, che aspetto, e gli scatti fatti finora."""
        sorgente = getattr(runtime, "telecamera", None)
        cattura = getattr(sorgente, "cattura", None)
        sorgente = getattr(runtime, "telecamera", None)
        return render_template(
            "telecamera.html", cfg=cfg,
            dispositivi=webcam.dispositivi(),
            gpio_ammessi=pulsante.GPIO_AMMESSI,
            gpio_disponibile=pulsante.disponibile(),
            bottone=(sorgente.stato_pulsante() if sorgente else {}),
            gpiozero=pulsante.stato(),
            dal_vivo=bool(sorgente and sorgente.dal_vivo()),
            scelto=webcam.scelto(cfg),
            ffmpeg=webcam.disponibile(),
            stato=cattura.stato() if cattura else {},
            scatti=webcam.elenco_scatti(cfg),
            stili=webcam.STILI,
            result=request.args.get("result"), page="telecamera")

    @app.route("/api/telecamera", methods=["POST"])
    def api_telecamera():
        """Salva le impostazioni. Cambiare telecamera o formato la riapre.

        Stile, livelli e contrasto agiscono sul fotogramma **dopo** la
        cattura: cambiarli si vede al primo disegno e non vale la pena
        riaprire la telecamera per loro. Dispositivo, risoluzione, fps e
        specchio invece sono argomenti della riga di comando di ffmpeg: per
        quelli il processo va rifatto.
        """
        conf = cfg["webcam"]
        prima = (conf.get("device"), conf.get("capture_width"),
                 conf.get("capture_height"), conf.get("fps"),
                 conf.get("specchio"))

        device = request.form.get("device", "").strip()
        # Un percorso qualsiasi non si scrive: finirebbe nella riga di comando
        # di ffmpeg. Si accetta solo un nodo che esiste davvero, o il vuoto,
        # che significa «la prima che trovi».
        if not device or device in [d["path"] for d in webcam.dispositivi()]:
            conf["device"] = device

        stile = request.form.get("stile", "")
        if stile in webcam.STILI:
            conf["stile"] = stile

        for chiave, basso, alto, default in (("capture_width", 160, 1920, 640),
                                             ("capture_height", 120, 1080, 480),
                                             ("fps", 1, 30, 10),
                                             ("livelli_colore",
                                              webcam.LIVELLI_MIN,
                                              webcam.LIVELLI_MAX, 2),
                                             ("livelli_grigio", 2, 16, 4),
                                             ("gif_secondi", 1, 15, 3)):
            try:
                conf[chiave] = max(basso, min(alto, int(
                    request.form.get(chiave, default))))
            except ValueError:
                conf[chiave] = default

        conf["specchio"] = request.form.get("specchio") == "on"
        conf["contrasto_auto"] = request.form.get("contrasto_auto") == "on"
        dmdconf.save()

        dopo = (conf.get("device"), conf.get("capture_width"),
                conf.get("capture_height"), conf.get("fps"),
                conf.get("specchio"))
        sorgente = getattr(runtime, "telecamera", None)
        if prima != dopo and sorgente is not None and sorgente.enabled:
            sorgente.stop()
            sorgente.start()
        return redirect(url_for("page_telecamera"))

    @app.route("/api/telecamera/pulsante", methods=["POST"])
    def api_telecamera_pulsante():
        """Solo il pulsante: acceso/spento e piedino.

        Ha un modulo suo e non sta in quello delle impostazioni per la stessa
        ragione per cui il profilo del pannello ha imparato a non farsi
        riapplicare a ogni salvataggio: `api_telecamera` riscrive **tutti** i
        campi che riceve, quindi un modulo parziale azzererebbe dispositivo,
        risoluzione e aspetto. Un modulo che scrive due chiavi ne scrive due.
        """
        conf = cfg["webcam"].setdefault("pulsante", {})
        prima = (conf.get("enabled"), conf.get("gpio"))
        conf["enabled"] = request.form.get("pulsante") == "on"
        try:
            scelto_gpio = int(request.form.get("gpio", pulsante.GPIO_PREDEFINITO))
        except ValueError:
            scelto_gpio = pulsante.GPIO_PREDEFINITO
        # Un piedino fuori elenco non si scrive: quasi tutti gli altri li usa
        # la matrice, e prenderne uno vorrebbe dire un pannello che smette di
        # funzionare, con la causa nell'ultimo posto in cui si cercherebbe.
        conf["gpio"] = (scelto_gpio if pulsante.valido(scelto_gpio)
                        else pulsante.GPIO_PREDEFINITO)
        dmdconf.save()

        sorgente = getattr(runtime, "telecamera", None)
        if (conf["enabled"], conf["gpio"]) != prima and sorgente is not None \
                and sorgente.enabled:
            # Il piedino si apre in `start()`: cambiarlo vuol dire richiuderlo
            # e riaprirlo.
            sorgente.stop()
            sorgente.start()
        return redirect(url_for("page_telecamera"))

    @app.route("/api/telecamera/gpiozero", methods=["POST"])
    def api_telecamera_gpiozero():
        """Installa la libreria che legge il pulsante.

        Sta qui e non in una riga di istruzioni per lo stesso motivo per cui
        Doom e il Game Boy si preparano da un pulsante: chi ha appena saldato
        un pulsante sotto il pannello non ha un terminale aperto, e mandarlo
        a cercarne uno vanifica il pulsante stesso.
        """
        errore = pulsante.installa()
        if errore:
            return _telecamera_result("webcam.failed", error=errore)
        return _telecamera_result("webcam.gpiozero.started")

    @app.route("/api/telecamera/riarma", methods=["POST"])
    def api_telecamera_riarma():
        sorgente = getattr(runtime, "telecamera", None)
        if sorgente is None:
            return _telecamera_result("webcam.failed", error="telecamera assente")
        aperto, motivo = sorgente.riarma()
        if not aperto:
            return _telecamera_result("webcam.failed", error=motivo)
        return _telecamera_result("webcam.button.ready")

    @app.route("/api/telecamera/accendi", methods=["POST"])
    def api_telecamera_accendi():
        sorgente = getattr(runtime, "telecamera", None)
        if sorgente is None:
            return _telecamera_result("webcam.failed", error="telecamera assente")
        if request.form.get("valore") == "0":
            sorgente.spegni()
        else:
            sorgente.accendi()
        return redirect(url_for("page_telecamera"))

    @app.route("/api/telecamera/scatta", methods=["POST"])
    def api_telecamera_scatta():
        cattura = getattr(getattr(runtime, "telecamera", None), "cattura", None)
        if cattura is None:
            return _telecamera_result("webcam.failed", error="telecamera assente")
        percorso, motivo = cattura.scatta()
        if not percorso:
            return _telecamera_result("webcam.failed", error=motivo)
        return _telecamera_result("webcam.shot", name=os.path.basename(percorso))

    @app.route("/api/telecamera/registra", methods=["POST"])
    def api_telecamera_registra():
        cattura = getattr(getattr(runtime, "telecamera", None), "cattura", None)
        if cattura is None:
            return _telecamera_result("webcam.failed", error="telecamera assente")
        avviato, motivo = cattura.registra(cfg["webcam"].get("gif_secondi"))
        if not avviato:
            return _telecamera_result("webcam.failed", error=motivo)
        return _telecamera_result("webcam.recording",
                                  seconds=cfg["webcam"].get("gif_secondi", 3))

    def _telecamera_result(key, **values):
        return redirect(url_for("page_telecamera", result=i18n.translate(
            key, current_language(), **values)))

    @app.route("/rete")
    def page_rete():
        """Le reti wifi viste dal DMD, e quella a cui e' collegato.

        Sta fuori dalle Impostazioni per lo stesso motivo degli
        aggiornamenti: non regola il pannello, cambia il modo in cui la
        macchina sta al mondo. E soprattutto e' la pagina che si apre quando
        qualcosa non va — deve aprirsi anche se `nmcli` non c'e', anche se
        l'interfaccia wifi e' sparita, anche se la scansione fallisce. Da qui
        non si rimbalza da nessun'altra parte.

        La scansione si fa solo quando la si chiede: `--rescan yes` costa
        qualche secondo e, su una macchina che sta gia' facendo fatica,
        rifarla a ogni ricaricamento sarebbe un disturbo continuo.
        """
        cercare = request.args.get("scan") == "1"
        # Il Bluetooth: la scansione costa qualche secondo di radio, quindi si
        # fa solo a comando, come quella del wifi. Senza la richiesta si
        # mostra quello che BlueZ gia' conosce, che e' gratis.
        btscan = request.args.get("btscan") == "1"
        dispositivi, bterrore = bt.cerca() if btscan else (bt.elenco(), "")
        motori = {os.path.basename(p): n for p, n in vibra.motori(con_nome=True)}
        for voce in dispositivi:
            # Un pad collegato e con i motori: e' l'informazione che serve a
            # sapere se la vibrazione dei giochi avra' effetto su questo.
            voce["motori"] = bool(voce.get("collegato")) and any(
                voce.get("nome") and voce["nome"] in nome
                for nome in motori.values())
        return render_template(
            "rete.html", cfg=cfg,
            bt={"stato": bt.stato(), "dispositivi": dispositivi,
                "cercato": btscan, "errore": bterrore,
                "esito": bt.ultimo_esito()},
            stato=rete.stato(),
            # Da qui si configura anche il broker: la pagina Musica non lo
            # fa piu'.
            mqtt=runtime.mqtt.status(),
            reti=rete.scansiona(forza=True) if cercare else [],
            cercato=cercare,
            conosciute=rete.conosciute(),
            risparmio=rete.risparmio(),
            indirizzi=rete.indirizzi(),
            tentativo=rete.tentativo(),
            result=request.args.get("result"), page="rete")

    @app.route("/api/rete/connect", methods=["POST"])
    def api_rete_connect():
        """Avvia il collegamento a una rete. Non aspetta che finisca.

        Chi ha premuto il pulsante e' collegato al DMD **attraverso la rete
        di prima**: se il cambio riesce, questa risposta non gli arrivera'
        mai. Quindi si risponde subito, e l'esito si legge riaprendo la
        pagina — al nuovo indirizzo, che la pagina stessa elenca.
        """
        ssid = request.form.get("ssid", "")
        password = request.form.get("password", "")
        avviato, motivo = rete.connetti(ssid, password)
        if not avviato:
            return redirect(url_for("page_rete", result=i18n.translate(
                "rete.failed", current_language(), error=motivo)))
        return redirect(url_for("page_rete", result=i18n.translate(
            "rete.trying", current_language(), name=ssid)))

    @app.route("/api/rete/risparmio", methods=["POST"])
    def api_rete_risparmio():
        """La levetta «Wi-Fi sempre sveglio».

        Spenta la casella, si smette solo di **imporlo** a ogni avvio: quello
        che NetworkManager ha gia' salvato resta, perche' disfarlo da qui
        vorrebbe dire rimettere di nascosto il difetto che questa casella e'
        nata per togliere.
        """
        conf = cfg.setdefault("rete", {})
        voluto = request.form.get("wifi_sveglio") == "on"
        conf["wifi_sveglio"] = voluto
        dmdconf.save()
        messaggio = ""
        if voluto:
            fatto, dettaglio = rete.spegni_risparmio()
            messaggio = i18n.translate(
                "rete.risparmio.fatto" if fatto else "rete.risparmio.no",
                current_language(), dettaglio=dettaglio)
        return redirect(url_for("page_rete", result=messaggio or None))

    @app.route("/api/bt/collega", methods=["POST"])
    def api_bt_collega():
        """Accoppia, fidati, collega: i tre passi in un pulsante solo.

        Non si aspetta la fine dentro la richiesta: accoppiare un pad prende
        dai cinque ai venti secondi, e una pagina bianca per venti secondi la
        gente la ricarica a meta'. L'esito si legge riaprendo la pagina.
        """
        indirizzo = request.form.get("indirizzo", "")
        avviato, motivo = bt.avvia_collegamento(indirizzo)
        chiave = "bt.trying" if avviato else "bt.failed"
        return redirect(url_for("page_rete", result=i18n.translate(
            chiave, current_language(), address=indirizzo, error=motivo)))

    @app.route("/api/bt/scollega", methods=["POST"])
    def api_bt_scollega():
        fatto, motivo = bt.scollega(request.form.get("indirizzo", ""))
        chiave = "bt.disconnected" if fatto else "bt.failed"
        return redirect(url_for("page_rete", result=i18n.translate(
            chiave, current_language(), error=motivo)))

    @app.route("/api/bt/dimentica", methods=["POST"])
    def api_bt_dimentica():
        fatto, motivo = bt.dimentica(request.form.get("indirizzo", ""))
        chiave = "bt.forgotten" if fatto else "bt.failed"
        return redirect(url_for("page_rete", result=i18n.translate(
            chiave, current_language(), error=motivo)))

    @app.route("/api/rete/forget", methods=["POST"])
    def api_rete_forget():
        fatto, motivo = rete.dimentica(request.form.get("ssid", ""))
        chiave = "rete.forgotten" if fatto else "rete.failed"
        return redirect(url_for("page_rete", result=i18n.translate(
            chiave, current_language(), error=motivo,
            name=request.form.get("ssid", ""))))

    @app.route("/updates")
    def page_updates():
        """Aggiornamenti del programma e della libreria della matrice.

        Stanno insieme e fuori dalle Impostazioni perche' sono l'unica parte
        che *cambia il sistema* invece di regolarlo: ci si entra quando si
        vuole aggiornare, non mentre si cerca un colore o un orario.
        """
        # L'esito dell'ultimo aggiornamento si mostra **una volta**, e poi
        # si dimentica da solo. Prima c'era un pulsante «Ho letto»: un lavoro
        # in piu' chiesto a chi ha appena finito di aggiornare, per un
        # cartello che aveva gia' letto. Chi vuole rivederlo ha il registro
        # qui sotto.
        esito = ota.ultimo_esito()
        pagina = render_template(
            "updates.html", cfg=cfg,
            update=runtime.update_info, ota_log=ota.tail_log(12),
            esito=esito,
            lib=runtime.lib_info,
            lib_commands=libcheck.update_commands(libcheck.library_dir(cfg)),
            page="updates")
        # Si dimentica **dopo** aver disegnato: cosi' questa pagina mostra
        # ancora il cartello e il pallino rosso che l'ha fatta aprire, e la
        # volta dopo non c'e' piu' niente.
        if esito:
            ota.dimentica_esito()
        return pagina

    @app.route("/birthdays")
    def page_birthdays():
        return render_template(
            "birthdays.html", cfg=cfg,
            elenco=compleanni.imminenti(cfg["birthdays"]["lead_hours"]),
            testo=compleanni.read_text(), info=compleanni.stats(),
            sizes=SIZE_KEYS, tipi=compleanni.TIPI,
            risultato=request.args.get("risultato", ""),
            errori=_birthday_errors(), page="birthdays")

    @app.route("/api/birthdays", methods=["POST"])
    def api_birthdays():
        conf = cfg["birthdays"]
        for key, low, high, default in (("lead_hours", 1, 720, 48),
                                        ("interval_minutes", 1, 1440, 20),
                                        ("seconds", 3, 120, 12),
                                        ("speed", 10, 200, 40)):
            try:
                conf[key] = max(low, min(high, int(request.form.get(key, default))))
            except ValueError:
                conf[key] = default
        misura = request.form.get("size", "medium")
        conf["size"] = misura if misura in SIZE_KEYS else "medium"
        conf["color"] = request.form.get("color", "#ff40a0")
        conf["blink"] = request.form.get("blink") == "on"
        conf["show_age"] = request.form.get("show_age") == "on"
        dmdconf.save()
        return redirect(url_for("page_birthdays"))

    @app.route("/api/birthdays/text", methods=["POST"])
    def api_birthdays_text():
        voci, errori = compleanni.save(request.form.get("text", ""))
        _birthday_errors(errori)
        runtime.birthdays.trigger_now()
        return redirect(url_for("page_birthdays",
                                risultato="saved:%d" % len(voci)))

    @app.route("/api/birthdays/add", methods=["POST"])
    def api_birthdays_add():
        errore = compleanni.aggiungi(request.form.get("data", ""),
                                     request.form.get("nome", ""),
                                     request.form.get("tipo", ""))
        runtime.birthdays.trigger_now()
        return redirect(url_for("page_birthdays",
                                risultato="error:%s" % errore if errore else "added"))

    @app.route("/api/birthdays/upload", methods=["POST"])
    def api_birthdays_upload():
        """Carica un CSV: lo aggiunge in coda invece di sostituire.

        Sostituire sarebbe piu' semplice ma cancellerebbe senza avviso quello
        che c'e' gia'. Chi vuole ripartire da zero svuota la casella di testo,
        che e' un gesto esplicito.
        """
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return redirect(url_for("page_birthdays", risultato="error:nofile"))
        try:
            grezzo = upload.read().decode("utf-8", "replace")
        except Exception:
            return redirect(url_for("page_birthdays", risultato="error:read"))
        voci, errori = compleanni.parse(grezzo)
        esistenti = compleanni.read_text()
        righe = ["%02d/%02d%s,%s,%s" % (v["giorno"], v["mese"],
                                        "/%d" % v["anno"] if v["anno"] else "",
                                        v["nome"], v["tipo"]) for v in voci]
        nuovo = esistenti.rstrip("\n") + "\n" + "\n".join(righe) + "\n"
        _, errori_scrittura = compleanni.save(nuovo)
        _birthday_errors(errori + errori_scrittura)
        runtime.birthdays.trigger_now()
        return redirect(url_for("page_birthdays",
                                risultato="imported:%d" % len(voci)))

    @app.route("/clock")
    def page_clock():
        # Nome diverso da `languages`, che nel contesto globale sono le lingue
        # dell'interfaccia: queste sono quelle dei giorni sul pannello.
        import fusi as _fusi
        # L'anteprima accanto a ogni riga: e' il modo piu' corto per capire
        # se il fuso scelto e' quello giusto, senza aspettare il pannello.
        anteprima = []
        for voce in cfg["clock"]["world"]["voci"]:
            ora, scarto = _fusi.orario(voce["fuso"],
                                       cfg["clock"].get("format_24h", True))
            if not ora:
                anteprima.append("—")
                continue
            segno = "+" if scarto > 0 else ("-" if scarto < 0 else "")
            differenza = _fusi.scarto_orario(voce["fuso"])
            anteprima.append("%s%s  (%+g h)" % (ora, segno, differenza or 0))
        return render_template(
            "clock.html", cfg=cfg, clock_languages=LANGUAGES,
            timezones=all_timezones(), ntp=ntp_status(),
            citta=_fusi.elenco(), fusi_pronti=_fusi.DISPONIBILE,
            anteprima=anteprima,
            offset_massimo=_clock_source().OFFSET_MASSIMO,
            colore_adesso=_colore_di_quest_ora(),
            now=time.strftime("%d/%m/%Y %H:%M:%S"), page="clock")

    # Quanti file per pagina nell'elenco della libreria.
    MEDIA_PER_PAGINA = 200

    def _elenco_libreria():
        """Una pagina dell'elenco della libreria, con il peso di ogni file.

        Una libreria vera supera facilmente le poche centinaia di file:
        mostrarne solo i primi voleva dire non poter cancellare gli altri.
        """
        media_dir = cfg["mediaplayer"]["media_dir"]
        files = scan_media(media_dir)
        try:
            pagina = max(1, int(request.args.get("p", 1)))
        except ValueError:
            pagina = 1
        pagine = max(1, (len(files) + MEDIA_PER_PAGINA - 1) // MEDIA_PER_PAGINA)
        pagina = min(pagina, pagine)
        inizio = (pagina - 1) * MEDIA_PER_PAGINA

        listing = []
        for path in files[inizio:inizio + MEDIA_PER_PAGINA]:
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            listing.append({
                "rel": os.path.relpath(path, media_dir),
                "size": "%.1f MB" % (size / 1048576) if size >= 1048576
                        else "%d kB" % max(1, size // 1024),
            })
        return {"media_dir": media_dir, "files": listing, "total": len(files),
                "pagina": pagina, "pagine": pagine, "primo": inizio + 1,
                "ultimo": inizio + len(listing)}

    @app.route("/media")
    def page_media():
        elenco = _elenco_libreria()
        fermi, animati = gruppi(cfg["mediaplayer"]["media_dir"])
        return render_template(
            "media.html", cfg=cfg, total=elenco["total"],
            gruppi=(len(fermi), len(animati)),
            media_dir=elenco["media_dir"], ffmpeg=have_ffmpeg(),
            pulizia={"ultimo": runtime.pulitore.ultimo,
                     "cartelle": pulizia.cartelle(cfg)},
            feste=_stato_feste(),
            result=request.args.get("result", ""),
            status=runtime.media.status(current_language()), page="media")

    def _stato_feste():
        """Quanti contenuti ci sono nella cartella delle feste, e se e' il
        momento. Serve alla pagina per dire com'e' messa invece di lasciare
        indovinare."""
        import datetime

        conf = (cfg["mediaplayer"].get("natale") or {})
        cartella = conf.get("cartella") or media_mod.NATALE_PREDEFINITA
        feste, _resto = media_mod.natalizi_e_altri(
            cfg["mediaplayer"]["media_dir"], cartella)
        return {
            "cartella": cartella,
            "quanti": len(feste),
            "dentro": media_mod.nel_periodo(
                datetime.date.today(),
                conf.get("da", media_mod.NATALE_DA),
                conf.get("a", media_mod.NATALE_A)),
        }

    @app.route("/api/media/feste", methods=["POST"])
    def api_media_feste():
        """La cartella delle feste: acceso, quale, come e quando.

        Endpoint suo, come la fascia oraria: salvare la riproduzione non
        deve azzerare il periodo, e viceversa.
        """
        conf = cfg["mediaplayer"].setdefault("natale", {})
        conf["enabled"] = request.form.get("feste_enabled") == "on"
        nome = (request.form.get("feste_cartella") or "").strip()
        # Una sottocartella, non un percorso: niente barre e niente salti
        # all'indietro, perche' questo nome finisce dentro un `join`.
        nome = re.sub(r"[/\\]+", " ", nome).replace("..", "").strip()
        conf["cartella"] = nome[:64] or media_mod.NATALE_PREDEFINITA
        modo = (request.form.get("feste_modo") or "alterna").strip().lower()
        conf["modo"] = modo if modo in media_mod.NATALE_MODI else "alterna"
        for campo, chiave, difetto in (("feste_da", "da", media_mod.NATALE_DA),
                                       ("feste_a", "a", media_mod.NATALE_A)):
            scritto = (request.form.get(campo) or "").strip()
            mese_giorno = media_mod._giorno_e_mese(scritto, None)
            conf[chiave] = scritto if mese_giorno else difetto
        if conf["enabled"]:
            # La cartella si crea da sola: chi accende questa manopola la
            # prossima cosa che vuole fare e' metterci dentro le gif, e
            # trovarla gia' li' gli risparmia un giro di terminale.
            try:
                os.makedirs(os.path.join(cfg["mediaplayer"]["media_dir"],
                                         conf["cartella"]), exist_ok=True)
            except OSError as exc:                # pragma: no cover
                print("[media] cartella delle feste non creata: %s" % exc)
        media_mod.invalidate_scan()
        dmdconf.save()
        return redirect(url_for("page_media"))

    @app.route("/api/pulizia", methods=["POST"])
    def api_pulizia():
        """Le briciole dei Mac: impostazioni, un giro subito, o solo guardare.

        Il pulsante che **guarda e basta** esiste per una ragione sola: questo
        e' l'unico posto del programma che cancella file dell'utente. Chi
        vuole sapere cosa succederebbe prima che succeda deve poterlo fare, e
        deve costargli un clic invece di una riga di shell.
        """
        conf = cfg["pulizia"]
        conf["enabled"] = request.form.get("enabled") == "on"
        try:
            conf["ore"] = max(1, min(720, int(request.form.get("ore", 12))))
        except ValueError:
            conf["ore"] = 12
        dmdconf.save()

        chiave, valori = "", {}
        if request.form.get("guarda"):
            esito = runtime.pulitore.adesso(prova=True)
            chiave = "pulizia.found" if esito["file"] else "pulizia.clean"
            valori = {"count": esito["file"]}
        elif request.form.get("adesso"):
            esito = runtime.pulitore.adesso()
            chiave = "pulizia.done" if esito["file"] else "pulizia.clean"
            valori = {"count": esito["file"]}
        if not chiave:
            return redirect(url_for("page_media"))
        return redirect(url_for("page_media", result=i18n.translate(
            chiave, current_language(), **valori)))

    @app.route("/manager")
    def page_manager():
        """Gestione della libreria, con il pannello riservato a chi guarda.

        Entrare qui sospende tutte le sorgenti — ZeDMD compreso — perche' il
        problema dell'anteprima non era di priorita' ma di tempi: fra un file
        e l'altro c'e' sempre una finestra in cui qualcun altro puo'
        infilarsi, e allora si guarda un aereo invece della GIF su cui si e'
        appena premuto. Qui la domanda e' una sola — che cos'e' questo file —
        e finche' resta aperta il pannello non risponde ad altri.
        """
        runtime.manager_enter()
        elenco = _elenco_libreria()
        return render_template(
            "manager.html", cfg=cfg, ffmpeg=have_ffmpeg(),
            anteprima=request.args.get("anteprima", ""),
            battito=MANAGER_BEAT, stato=runtime.manager_state(),
            page="manager", **elenco)

    # --------------------------------------------------------------- rifiuti

    @app.route("/rifiuti")
    def page_rifiuti():
        elenco = []
        for voce in rifiuti.voci(cfg):
            elenco.append(dict(voce, prossima=rifiuti.prossima(voce)))
        return render_template(
            "rifiuti.html", cfg=cfg, voci=elenco,
            giorni=rifiuti.GIORNI_LUNGHI, cadenze=rifiuti.CADENZE,
            attive=rifiuti.attive(cfg),
            soppressioni=rifiuti.leggi_testo(rifiuti.SOPPRESSIONI),
            straordinari=rifiuti.leggi_testo(rifiuti.STRAORDINARI),
            page="rifiuti")

    @app.route("/api/rifiuti", methods=["POST"])
    def api_rifiuti():
        conf = cfg.setdefault("rifiuti", {})
        for chiave, predefinito in (("ora_avviso", 18), ("ora_fine", 8)):
            try:
                conf[chiave] = max(0, min(23, int(request.form.get(chiave, predefinito))))
            except ValueError:
                conf[chiave] = predefinito

        nuove = []
        for indice, vecchia in enumerate(rifiuti.voci(cfg)):
            voce = dict(vecchia)
            voce["nome"] = request.form.get("nome%d" % indice, voce["nome"]).strip()                 or voce["nome"]
            voce["colore"] = request.form.get("colore%d" % indice, voce["colore"]).strip()
            tipo = request.form.get("tipo%d" % indice, voce["tipo"])
            voce["tipo"] = tipo if tipo in rifiuti.TIPI else rifiuti.TIPO_PREDEFINITO
            cadenza = request.form.get("cadenza%d" % indice, voce["cadenza"])
            voce["cadenza"] = cadenza if cadenza in rifiuti.CADENZE                 else rifiuti.CADENZA_PREDEFINITA
            voce["attiva"] = request.form.get("attiva%d" % indice) == "on"
            voce["giorni"] = [g for g in range(7)
                              if request.form.get("g%d_%d" % (indice, g)) == "on"]
            # La data si conserva come testo: e' quello che l'utente ha
            # scritto, e riscriverlo normalizzato gli farebbe credere di aver
            # sbagliato quando invece era giusto.
            voce["riferimento"] = request.form.get("riferimento%d" % indice, "").strip()
            for campo, chiave in (("oi", "ora_inizio"), ("of", "ora_fine")):
                try:
                    voce[chiave] = max(0, min(23, int(
                        request.form.get("%s%d" % (campo, indice), voce[chiave]))))
                except ValueError:
                    pass
            nuove.append(voce)
        conf["voci"] = nuove
        dmdconf.save()
        runtime.clock.invalidate()
        return redirect(url_for("page_rifiuti"))

    @app.route("/api/rifiuti/eccezioni", methods=["POST"])
    def api_rifiuti_eccezioni():
        quale = request.form.get("quale", "")
        nome = {"soppressioni": rifiuti.SOPPRESSIONI,
                "straordinari": rifiuti.STRAORDINARI}.get(quale)
        if nome:
            rifiuti.salva_testo(nome, request.form.get("testo", ""))
            runtime.clock.invalidate()
        return redirect(url_for("page_rifiuti"))

    # -------------------------------------------------------------- scadenze

    @app.route("/scadenze")
    def page_scadenze():
        return render_template(
            "scadenze.html", cfg=cfg,
            aperte=scadenze.elenco(cfg), semaforo=scadenze.semaforo(cfg),
            cadenze=list(scadenze.CADENZE), csv_testo=scadenze.leggi_testo(),
            registro=list(reversed(scadenze.registro(20))),
            max_titolo=scadenze.MAX_TITOLO, max_descr=scadenze.MAX_DESCRIZIONE,
            page="scadenze")

    def _dopo_scadenze():
        """Il pannello deve accorgersene subito, non al prossimo minuto."""
        try:
            runtime.clock.invalidate()
        except Exception:
            pass
        try:
            runtime.hass.publish_state(force=True)
        except Exception:
            pass

    @app.route("/api/scadenze/aggiungi", methods=["POST"])
    def api_scadenze_aggiungi():
        scadenze.aggiungi(request.form.get("titolo", ""),
                          request.form.get("data", ""),
                          request.form.get("cadenza", ""),
                          request.form.get("descrizione", ""))
        _dopo_scadenze()
        return redirect(url_for("page_scadenze"))

    @app.route("/api/scadenze/completa", methods=["POST"])
    def api_scadenze_completa():
        scadenze.completa(request.form.get("id", ""))
        _dopo_scadenze()
        if request.form.get("ajax"):
            return jsonify({"ok": True})
        return redirect(url_for("page_scadenze"))

    @app.route("/api/scadenze/elimina", methods=["POST"])
    def api_scadenze_elimina():
        scadenze.elimina(request.form.get("id", ""))
        _dopo_scadenze()
        return redirect(url_for("page_scadenze"))

    @app.route("/api/scadenze/csv", methods=["POST"])
    def api_scadenze_csv():
        scadenze.salva_testo(request.form.get("testo", ""))
        _dopo_scadenze()
        return redirect(url_for("page_scadenze"))

    @app.route("/api/scadenze/registro")
    def api_scadenze_registro():
        percorso = scadenze.percorso(scadenze.FILE_LOG)
        if not os.path.exists(percorso):
            return app.response_class(
                ";".join(scadenze.CAMPI_LOG) + "\n", mimetype="text/csv")
        return send_file(percorso, mimetype="text/csv", as_attachment=True,
                         download_name="scadenze_log.csv")

    @app.route("/api/scadenze", methods=["POST"])
    def api_scadenze():
        conf = cfg.setdefault("scadenze", {})
        for chiave, basso, alto, predefinito in (
                ("soglia_verde", 1, 365, 10), ("soglia_giallo", 1, 365, 7),
                ("soglia_rosso", 0, 365, 3),
                ("interval_minutes", 1, 720, 20), ("seconds", 2, 60, 10),
                ("speed", 5, 120, 40)):
            try:
                conf[chiave] = max(basso, min(alto, int(
                    request.form.get(chiave, predefinito))))
            except (TypeError, ValueError):
                conf[chiave] = predefinito
        # Le soglie devono restare in ordine: una gialla piu' larga della verde
        # vorrebbe dire un semaforo che salta il verde, e non lo direbbe.
        conf["soglia_giallo"] = min(conf["soglia_giallo"], conf["soglia_verde"])
        conf["soglia_rosso"] = min(conf["soglia_rosso"], conf["soglia_giallo"])
        conf["semaforo_sempre"] = request.form.get("semaforo_sempre") == "on"
        dmdconf.save()
        _dopo_scadenze()
        return redirect(url_for("page_scadenze"))

    # ------------------------------------------------------------ calendario

    @app.route("/calendario")
    def page_calendario():
        # Solo il collegamento all'account: gli appuntamenti si scrivono su
        # Google, non qui. L'elenco che segue non e' una tabella modificabile,
        # e' la prova che il collegamento funziona.
        return render_template(
            "calendario.html", cfg=cfg, google=gcalendar.stato(cfg),
            eventi=gcalendar.eventi(cfg),
            authorize_url=request.args.get("authorize", ""),
            result=request.args.get("result", ""),
            page="calendario")

    @app.route("/api/google", methods=["POST"])
    def api_google():
        conf = cfg.setdefault("google", {})
        conf["client_id"] = request.form.get("client_id", "").strip()
        # Un campo lasciato vuoto non cancella il segreto gia' salvato: la
        # pagina non lo ristampa mai, e riscriverlo a ogni salvataggio
        # significherebbe perderlo al primo giro.
        segreto = request.form.get("client_secret", "").strip()
        if segreto:
            conf["client_secret"] = segreto
        conf["redirect_uri"] = (request.form.get("redirect_uri", "").strip()
                                or gcalendar.DEFAULT_REDIRECT)
        dmdconf.save()
        return redirect(url_for("page_calendario"))

    @app.route("/api/google/authorize", methods=["POST"])
    def api_google_authorize():
        lang = current_language()
        try:
            target = gcalendar.authorize_url(cfg)
        except ValueError as exc:
            return redirect(url_for("page_calendario", result=i18n.translate(
                "calendario.google.failed", lang, error=str(exc))))
        return redirect(url_for("page_calendario", authorize=target))

    @app.route("/api/google/complete", methods=["POST"])
    def api_google_complete():
        return _google_exchange(request.form.get("pasted", ""))

    @app.route("/api/google/callback")
    def api_google_callback():
        # Funziona se il browser che autorizza raggiunge davvero il DMD a
        # questo indirizzo; il percorso normale resta l'incolla a mano.
        if request.args.get("error"):
            return _google_result("calendario.google.failed",
                                  error=request.args["error"])
        return _google_exchange(request.url)

    def _google_exchange(pasted):
        try:
            gcalendar.complete(cfg, pasted)
        except Exception as exc:
            return _google_result("calendario.google.failed", error=str(exc))
        gcalendar.eventi(cfg, forza=True)
        return _google_result("calendario.google.ok")

    @app.route("/api/google/disconnect", methods=["POST"])
    def api_google_disconnect():
        esito = gcalendar.disconnect()
        # Due messaggi diversi perche' dicono due cose diverse: "scollegato"
        # vuol dire che il DMD ha smesso di leggere, "revocato" che anche
        # Google ha buttato via il permesso. Se la revoca non riesce, il
        # secondo passo lo si fa a mano e va detto.
        if esito.get("google"):
            return _google_result("calendario.google.revoked")
        return _google_result("calendario.google.gone")

    @app.route("/api/google/refresh", methods=["POST"])
    def api_google_refresh():
        gcalendar.aggiorna(cfg)
        errore = gcalendar.errore()
        if errore:
            return _google_result("calendario.google.failed", error=errore)
        return _google_result("calendario.google.refreshed")

    def _google_result(key, **values):
        return redirect(url_for("page_calendario", result=i18n.translate(
            key, current_language(), **values)))

    # ---------------------------------------------------------------- giochi

    # Quattro direzioni e non due: Snake le usa tutte, e senza su e giu' dal
    # telefono non si potrebbe giocare. Per Breakout e Invaders le due frecce
    # in piu' non fanno niente, ed e' meglio di due pulsantiere diverse a
    # seconda del gioco aperto.
    GIOCHI_PULSANTI = (("su", "\u25b2"), ("sinistra", "\u25c0"),
                       ("destra", "\u25b6"), ("giu", "\u25bc"),
                       ("fuoco", "FUOCO"), ("speciale", "SPECIALE"),
                       ("esci", "ESCI"))

    def _giochi_stato():
        stato = runtime.giochi_state()
        stato["testo"] = runtime.giochi.status(current_language())
        return stato

    @app.route("/giochi")
    def page_giochi():
        stato = _giochi_stato()
        conf = cfg.get("giochi") or {}
        errore = controlla_wad(cfg["doom"].get("wad", ""))
        return render_template(
            "giochi.html", cfg=cfg, stato=stato, stato_testo=stato["testo"],
            giochi=giochi_elenco(), record=(conf.get("record") or {}),
            pulsanti=GIOCHI_PULSANTI, pad=joystick(con_nome=True),
            motori=vibra.motori(con_nome=True),
            classifica=(conf.get("classifica") or {}),
            brani=suoni.musiche_disponibili(cfg),
            quiz_musiche=_quiz_musiche(),
            domande=domande.stato(), data_dir=domande.DATA_DIR,
            result=request.args.get("result"),
            doom_pronto=i18n.translate(
                "giochi.doom.no" if errore else "giochi.doom.si",
                current_language()),
            page="giochi")

    def _quiz_musiche():
        """I quattro brani del quiz, ciascuno con il suo stato.

        Serve a rispondere alla domanda giusta quando un momento resta muto:
        **quel** brano e' pronto? Prima l'unico modo di saperlo era giocare,
        e un silenzio non dice se il file manca, se ffmpeg si e' rifiutato o
        se la musica e' semplicemente spenta.
        """
        conf = cfg.get("giochi") or {}
        scelte = conf.get("quiz_musica") or {}
        fuori = []
        for momento in ("domanda", "attesa", "giusta", "sbagliata"):
            nome = (scelte.get(momento) or "").strip() or ("quiz_%s" % momento)
            if nome.startswith(suoni.PREFISSO_MEDIA):
                pronto = suoni.prepara(cfg, nome)
                motivo = "" if pronto else (suoni.motivo_musica(nome)
                                            or "non convertito")
                durata = suoni.durata(pronto) if pronto else 0.0
            else:
                pronto = suoni.effetto(nome)
                motivo = "" if pronto else "il file non c'e'"
                durata = suoni.durata(nome) if pronto else 0.0
            fuori.append({"momento": momento, "nome": nome,
                          "pronto": bool(pronto), "motivo": motivo,
                          "durata": round(durata, 1)})
        return fuori

    @app.route("/api/giochi/quiz/prova", methods=["POST"])
    def api_giochi_quiz_prova():
        """Fa sentire uno dei quattro brani, per qualche secondo.

        E' la prova che chiude il dubbio: se qui si sente e in partita no, il
        guasto non e' nel file; se non si sente nemmeno qui, la pagina dice
        gia' perche'.
        """
        lang = current_language()
        momento = (request.form.get("momento") or "").strip()
        voce = next((v for v in _quiz_musiche() if v["momento"] == momento), None)
        if voce is None:
            return redirect(url_for("page_giochi"))
        if not voce["pronto"]:
            return redirect(url_for("page_giochi", result=i18n.translate(
                "giochi.quiz.prova.muto", lang, motivo=voce["motivo"])))
        secondi = max(3.0, min(10.0, voce["durata"] or 6.0))
        acceso = False
        try:
            acceso = suoni.effetti_avvia(cfg)
            suoni.effetti_musica(cfg, voce["nome"], riparti=True)
        except Exception as exc:                        # pragma: no cover
            print("[giochi] prova musica non riuscita: %s" % exc)
        if acceso:
            # Il mixer si chiude da solo dopo il pezzo di brano: la pagina non
            # deve restare aperta ad aspettare, e nessuna partita lo vuole.
            def spegni():
                time.sleep(secondi)
                try:
                    suoni.effetti_musica(cfg, None)
                    suoni.effetti_ferma()
                except Exception:                       # pragma: no cover
                    pass
            threading.Thread(target=spegni, name="prova-musica",
                             daemon=True).start()
        chiave = ("giochi.quiz.prova.suona" if acceso
                  else "giochi.quiz.prova.muta")
        return redirect(url_for("page_giochi", result=i18n.translate(
            chiave, lang, nome=voce["nome"], secondi=int(secondi))))

    @app.route("/api/giochi/quiz", methods=["POST"])
    def api_giochi_quiz():
        """Le quattro musiche di Super Quiz, e il tempo per rispondere."""
        conf = cfg.setdefault("giochi", {})
        musica = conf.setdefault("quiz_musica", {})
        noti = set(suoni.musiche_disponibili(cfg))
        for momento in ("domanda", "attesa", "giusta", "sbagliata"):
            scelto = (request.form.get("quiz_%s" % momento) or "").strip()
            # Un nome inventato non si scrive: finirebbe in un percorso di
            # file, e il gioco resterebbe muto senza dire perche'.
            if scelto in noti:
                musica[momento] = scelto
                # Un brano della libreria si converte adesso, mentre si
                # salva la pagina: cosi' la partita lo trova gia' pronto
                # invece di far partire ffmpeg nel bel mezzo di una domanda.
                if scelto.startswith(suoni.PREFISSO_MEDIA):
                    suoni.prepara(cfg, scelto)
        try:
            conf["quiz_tempo"] = max(5, min(180, int(
                request.form.get("quiz_tempo", 60))))
        except (TypeError, ValueError):
            conf["quiz_tempo"] = 60
        dmdconf.save()
        return redirect(url_for("page_giochi"))

    @app.route("/api/giochi/vibra", methods=["POST"])
    def api_giochi_vibra():
        """Un colpo di prova sui motori del pad.

        Serve a rispondere alla sola domanda che conta prima di mettersi a
        giocare: *questo* pad vibra? Un pad senza motori non e' un errore, e
        la risposta lo dice invece di lasciar dubitare del gioco.
        """
        quanti = 0
        try:
            forza = max(0, min(100, int(
                (cfg.get("giochi") or {}).get("vibrazione_forza", 70)))) / 100.0
            vibra.apri()
            quanti = vibra.colpo(forza, 0.25)
        except Exception as exc:                    # pragma: no cover
            print("[giochi] prova vibrazione non riuscita: %s" % exc)
        finally:
            # I motori si lasciano subito: qui non c'e' nessuna partita aperta
            # che li debba tenere.
            try:
                vibra.chiudi()
            except Exception:
                pass
        chiave = "giochi.vibrazione.provata" if quanti else "giochi.vibrazione.muta"
        return redirect(url_for("page_giochi", result=i18n.translate(
            chiave, current_language(), quanti=quanti)))

    @app.route("/api/giochi/state")
    def api_giochi_state():
        return jsonify(_giochi_stato())

    @app.route("/api/giochi/play", methods=["POST"])
    def api_giochi_play():
        runtime.gioca("giochi", request.form.get("gioco", "").strip())
        if request.form.get("ajax"):
            return jsonify(_giochi_stato())
        return redirect(url_for("page_giochi"))

    @app.route("/api/giochi/stop", methods=["POST"])
    def api_giochi_stop():
        runtime.giochi.chiudi_sessione()
        if request.form.get("ajax"):
            return jsonify(_giochi_stato())
        return redirect(url_for("page_giochi"))

    @app.route("/api/giochi/tasto", methods=["POST"])
    def api_giochi_tasto():
        """Un comando dalla pagina web.

        Premuto e rilasciato arrivano separati, come da una tastiera vera:
        e' l'unico modo perche' tenere premuto il pulsante faccia scorrere la
        racchetta invece di farle fare un salto solo.
        """
        azione = request.form.get("azione", "").strip()
        if azione not in ("sinistra", "destra", "su", "giu", "fuoco",
                          "speciale", "avvia", "esci"):
            return jsonify({"ok": False}), 400
        if "giu" in request.form:
            runtime.giochi.premi(azione, request.form.get("giu") == "1")
        else:
            runtime.giochi.tocca(azione)
        return jsonify(_giochi_stato())

    @app.route("/api/giochi/impara", methods=["GET", "POST"])
    def api_giochi_impara():
        """Impara quale codice manda un pulsante del cabinato.

        POST mette in ascolto, GET chiede se e' arrivato qualcosa. Le
        pulsantiere da flipper mandano codici che non stanno su nessuna
        tastiera da ufficio: si preme il pulsante invece di cercarli.
        """
        if request.method == "POST":
            runtime.giochi.impara_tasto()
            return jsonify({"attivo": True, "codice": 0})
        return jsonify(runtime.giochi.stato_impara())

    @app.route("/api/giochi/azzera", methods=["POST"])
    def api_giochi_azzera():
        """Azzera il record di un gioco. Uno solo: quello indicato."""
        nome = request.form.get("gioco", "").strip()
        if nome not in dict(giochi_elenco()):
            return redirect(url_for("page_giochi"))
        conf = cfg.setdefault("giochi", {})
        (conf.setdefault("record", {})).pop(nome, None)
        dmdconf.save()
        # Se quel gioco e' aperto adesso, il record in memoria va azzerato
        # anche li': altrimenti alla chiusura della partita verrebbe
        # riscritto in configurazione, e l'azzeramento sparirebbe.
        if hasattr(runtime.giochi, "azzera_record"):
            runtime.giochi.azzera_record(nome)
        return redirect(url_for("page_giochi"))

    @app.route("/api/giochi/pongo", methods=["POST"])
    def api_giochi_pongo():
        """Il livello del computer di Pongo. Vale anche a partita aperta,
        dalla battuta successiva."""
        scelto = request.form.get("pongo_livello", "normale")
        if scelto not in ("facile", "normale", "difficile"):
            scelto = "normale"
        conf = cfg.setdefault("giochi", {})
        conf["pongo_livello"] = scelto
        dmdconf.save()
        if hasattr(runtime.giochi, "riconfigura"):
            runtime.giochi.riconfigura()
        return redirect(url_for("page_giochi"))

    @app.route("/api/giochi/ciclo", methods=["POST"])
    def api_giochi_ciclo():
        """Il tasto Start, ma dalla pagina: passa al gioco successivo."""
        runtime.giochi.ciclo()
        if request.form.get("ajax"):
            return jsonify(_giochi_stato())
        return redirect(url_for("page_giochi"))

    @app.route("/api/giochi", methods=["POST"])
    def api_giochi():
        conf = cfg.setdefault("giochi", {})
        for chiave in ("keyboard", "keyboard_starts",
                       "joystick", "joystick_starts", "ciclo_doom", "musica",
                       "vibrazione", "vibrazione_dettagli"):
            conf[chiave] = request.form.get(chiave) == "on"
        try:
            conf["vibrazione_forza"] = max(0, min(100, int(
                request.form.get("vibrazione_forza", 70))))
        except (TypeError, ValueError):
            conf["vibrazione_forza"] = 70
        # Da adesso la casella "Doom nel giro" e' una scelta dell'utente: la
        # migrazione non deve piu' rimetterci le mani.
        conf["ciclo_scelto"] = True
        conf["ciclo_gameboy"] = request.form.get("ciclo_gameboy") == "on"
        for chiave, predefinito in (("tasto_ciclo", 28), ("tasto_esci", 1)):
            try:
                conf[chiave] = max(0, min(767, int(
                    request.form.get(chiave, predefinito))))
            except (TypeError, ValueError):
                conf[chiave] = predefinito
        for chiave in ("keyboard_device", "joystick_device"):
            if chiave in request.form:
                conf[chiave] = request.form.get(chiave, "").strip()
        try:
            conf["session_timeout"] = max(0, min(3600, int(
                request.form.get("session_timeout", 180))))
        except ValueError:
            conf["session_timeout"] = 180
        dmdconf.save()
        # La lettura dei comandi dipende da queste caselle e dai due codici
        # scelti: senza rileggerli, cambiare il tasto Start non avrebbe
        # effetto fino al riavvio del servizio.
        runtime.giochi.ricarica_comandi()
        # La musica segue subito la casella, anche a partita aperta.
        if hasattr(runtime.giochi, "riapplica_musica"):
            runtime.giochi.riapplica_musica()
        return redirect(url_for("page_giochi"))

    # -------------------------------------------------------------- game boy

    @app.route("/gameboy")
    def page_gameboy():
        conf = cfg["gameboy"]
        return render_template(
            "gameboy.html", cfg=cfg, gb=conf,
            stato=runtime.gameboy_state(), pulsanti=GB_PULSANTI,
            rom=elenco_rom(conf.get("rom_dir") or ""),
            palette=palette_scelte(),
            tastiere=tastiere(), pad=joystick(con_nome=True),
            hostname=socket.gethostname(),
            prep=gbsetup.stato(cfg), page="gameboy")

    @app.route("/api/gameboy/setup", methods=["POST"])
    def api_gameboy_setup():
        """Installa PyBoy e apre la condivisione, in sottofondo."""
        errore = gbsetup.avvia(cfg)
        if request.form.get("ajax"):
            return jsonify(ok=not errore, error=errore, **gbsetup.stato(cfg))
        return redirect(url_for("page_gameboy"))

    @app.route("/api/gameboy/setup/state")
    def api_gameboy_setup_state():
        return jsonify(gbsetup.stato(cfg))

    @app.route("/api/gameboy/state")
    def api_gameboy_state():
        return jsonify(runtime.gameboy_state())

    @app.route("/api/gameboy/play", methods=["POST"])
    def api_gameboy_play():
        scelta = request.form.get("rom", "").strip()
        if scelta:
            # La cartuccia scelta si ricorda: alla prossima partita non si
            # deve ricercare in un elenco che intanto e' cresciuto.
            cfg["gameboy"]["rom"] = scelta
            dmdconf.save()
        runtime.gioca("gameboy", cfg["gameboy"].get("rom", ""))
        if request.form.get("ajax"):
            return jsonify(runtime.gameboy_state())
        return redirect(url_for("page_gameboy"))

    @app.route("/api/gameboy/stop", methods=["POST"])
    def api_gameboy_stop():
        runtime.gameboy.chiudi_sessione()
        if request.form.get("ajax"):
            return jsonify(runtime.gameboy_state())
        return redirect(url_for("page_gameboy"))

    @app.route("/api/gameboy/key", methods=["POST"])
    def api_gameboy_key():
        """Un tasto verso il Game Boy, dai pulsanti della pagina o dalla tastiera.

        `stato` vale `down`, `up` oppure `tap`: il terzo per i pulsanti sul
        telefono, dove un dito che scivola fuori non genera nessun rilascio.
        """
        azione = request.form.get("azione", "")
        stato = request.form.get("stato", "tap")
        if azione not in GB_PULSANTI:
            return jsonify(ok=False, error="tasto sconosciuto"), 400
        if stato == "tap":
            ok = runtime.gameboy.tocca(azione)
        else:
            ok = runtime.gameboy.premi(azione, stato == "down")
        return jsonify(ok=bool(ok), **runtime.gameboy_state())

    @app.route("/api/gameboy", methods=["POST"])
    def api_gameboy():
        conf = cfg["gameboy"]
        for chiave in ("rom_dir", "keyboard_device", "joystick_device"):
            if chiave in request.form:
                conf[chiave] = request.form.get(chiave, "").strip()
        for chiave, basso, alto, default in (("overscan", 0, 80, 0),
                                             ("spostamento", -72, 72, 0),
                                             ("fps", 10, 60, 30),
                                             ("session_timeout", 0, 3600, 300)):
            try:
                conf[chiave] = max(basso, min(alto, int(
                    request.form.get(chiave, default))))
            except ValueError:
                conf[chiave] = default
        try:
            conf["gamma"] = max(0.2, min(2.0, float(
                request.form.get("gamma", 1.0))))
        except ValueError:
            conf["gamma"] = 1.0
        for chiave in ("keyboard", "keyboard_starts", "joystick"):
            conf[chiave] = request.form.get(chiave) == "on"
        scelta = request.form.get("palette", "")
        if scelta in dict(palette_scelte()):
            conf["palette"] = scelta
        colori = []
        for indice in range(4):
            valore = request.form.get("pal%d" % indice, "").strip()
            colori.append(valore if len(valore) == 7 and valore.startswith("#")
                          else (conf.get("palette_custom") or
                                ["#ffffff"] * 4)[indice])
        conf["palette_custom"] = colori
        dmdconf.save()
        # Gamma, overscan e fotogrammi stanno nella riga di comando del
        # processo: cambiarli in configurazione non basta, va fatto ripartire.
        # E si riparte solo se si stava giocando: cambiare la gamma non deve
        # accendere una partita che nessuno ha chiesto.
        if runtime.gameboy.in_sessione():
            rom = runtime.gameboy.rom_corrente()
            runtime.gameboy.chiudi_sessione()
            runtime.gioca("gameboy", rom)
        return redirect(url_for("page_gameboy"))

    # ------------------------------------------------------------------ doom

    @app.route("/doom")
    def page_doom():
        return render_template(
            "doom.html", cfg=cfg, doom=cfg["doom"],
            stato=runtime.doom_state(), pulsanti=DOOM_PULSANTI,
            tastiere=tastiere(), pad=joystick(con_nome=True),
            prep=doomsetup.stato(cfg), page="doom")

    @app.route("/api/doom/setup", methods=["POST"])
    def api_doom_setup():
        """Compila Doom e prende i WAD, in sottofondo.

        Senza questo pulsante, per accendere una funzione bisognava aprire una
        sessione SSH — e dopo un aggiornamento via rete non c'e' nemmeno una
        cartella scompattata da cui lanciare lo script.
        """
        errore = doomsetup.avvia(cfg)
        return redirect(url_for("page_doom", prep="errore" if errore else "avviata"))

    @app.route("/api/doom/setup/state")
    def api_doom_setup_state():
        return jsonify(doomsetup.stato(cfg))

    @app.route("/api/doom/wad", methods=["POST"])
    def api_doom_wad():
        """Sceglie quale WAD usare fra quelli trovati."""
        scelto = request.form.get("wad", "").strip()
        disponibili = {w["path"] for w in doomsetup.wad_disponibili(cfg)}
        # Solo fra quelli trovati nella cartella: un percorso arbitrario da un
        # form e' un percorso che qualcuno puo' scrivere a mano.
        if scelto and scelto in disponibili:
            cfg["doom"]["wad"] = scelto
            dmdconf.save()
            # Si riavvia **sempre**, non solo se stava girando. Prima si
            # riavviava a condizione che il processo fosse vivo, e quella
            # condizione era falsa proprio nel caso in cui questo pulsante
            # serve: il WAD sbagliato aveva impedito l'avvio, si sceglieva
            # quello giusto e non succedeva niente.
            runtime.doom.chiudi_sessione(riavvia=False)
            runtime.doom.riavvia()
        return redirect(url_for("page_doom"))

    @app.route("/api/doom/key", methods=["POST"])
    def api_doom_key():
        """Un tasto verso Doom, dalla tastiera del browser o da un pulsante.

        `stato` vale `down`, `up` oppure `tap`. Il terzo esiste per i
        pulsanti sul telefono: un dito che scivola fuori dal pulsante non
        genera nessun rilascio, e un tasto rimasto premuto in Doom vuol dire
        camminare dentro un muro per sempre.
        """
        azione = request.form.get("azione", "")
        stato = request.form.get("stato", "tap")
        if azione not in DOOM_TASTI:
            return jsonify(ok=False, error="tasto sconosciuto"), 400
        if stato == "tap":
            ok = runtime.doom.tocca(azione)
        else:
            ok = runtime.doom.premi(azione, stato == "down")
        return jsonify(ok=bool(ok), **runtime.doom_state())

    @app.route("/api/doom/state")
    def api_doom_state():
        return jsonify(runtime.doom_state())

    @app.route("/api/doom/play", methods=["POST"])
    def api_doom_play():
        runtime.gioca("doom")
        if request.form.get("ajax"):
            return jsonify(runtime.doom_state())
        return redirect(url_for("page_doom"))

    @app.route("/api/doom/stop", methods=["POST"])
    def api_doom_stop():
        runtime.doom.chiudi_sessione()
        if request.form.get("ajax"):
            return jsonify(runtime.doom_state())
        return redirect(url_for("page_doom"))

    @app.route("/api/doom", methods=["POST"])
    def api_doom():
        conf = cfg["doom"]
        for chiave in ("binary", "wad", "work_dir", "keyboard_device",
                       "joystick_device", "start_map"):
            if chiave in request.form:
                conf[chiave] = request.form.get(chiave, "").strip()
        for chiave, basso, alto, default in (("band_top", 0, 190, 36),
                                             ("band_height", 8, 200, 96),
                                             ("skill", 1, 5, 3),
                                             ("session_timeout", 0, 3600, 180)):
            try:
                conf[chiave] = max(basso, min(alto, int(request.form.get(chiave, default))))
            except ValueError:
                conf[chiave] = default
        try:
            conf["gamma"] = max(0.2, min(2.0, float(request.form.get("gamma", 1.15))))
        except ValueError:
            conf["gamma"] = 1.15
        # La fascia non puo' sporgere dai 200 righe di Doom.
        if conf["band_top"] + conf["band_height"] > 200:
            conf["band_height"] = 200 - conf["band_top"]
        for chiave in ("keyboard", "keyboard_starts",
                       "joystick", "joystick_starts"):
            conf[chiave] = request.form.get(chiave) == "on"
        dmdconf.save()
        # La fascia e la gamma stanno nella riga di comando del processo:
        # cambiarle in configurazione non basta, va fatto ripartire. E si
        # riparte anche da fermo: se il processo era morto per un percorso
        # sbagliato, correggerlo qui deve bastare a rimetterlo in moto.
        runtime.doom.chiudi_sessione(riavvia=False)
        runtime.doom.riavvia()
        return redirect(url_for("page_doom"))

    @app.route("/api/manager/beat", methods=["POST"])
    def api_manager_beat():
        """Battito della pagina: rinnova la gestione e riferisce lo stato.

        Senza, una scheda chiusa lascerebbe il pannello fermo per sempre.
        """
        runtime.manager_enter()
        return jsonify(runtime.manager_state())

    @app.route("/api/manager/exit", methods=["POST"])
    def api_manager_exit():
        runtime.manager_leave()
        if request.form.get("beacon") or request.headers.get("X-Beacon"):
            return "", 204
        return redirect(url_for("page_media"))

    @app.route("/api/media/show", methods=["POST"])
    def api_media_show():
        """Mostra un file *preciso* della libreria sul pannello.

        Da non confondere con /api/media/preview, che fa avanzare il Media
        Player al contenuto successivo: qui si sceglie quale.

        Guardarlo sul computer non risponde alla domanda vera: come viene su
        *quel* pannello, con quella scala e quei colori.
        """
        media_dir = os.path.realpath(cfg["mediaplayer"]["media_dir"])
        rel = request.form.get("rel", "")
        percorso = os.path.realpath(os.path.join(media_dir, rel))
        pagina = request.form.get("p", "1")
        if not percorso.startswith(media_dir + os.sep) \
                or not os.path.isfile(percorso) or not is_supported(percorso):
            return redirect(url_for("page_manager", p=pagina, anteprima="error"))
        try:
            secondi = int(request.form.get("seconds", 0))
        except ValueError:
            secondi = 0
        # In gestione il file resta finche' non se ne chiede un altro: una GIF
        # continua a girare invece di fermarsi dopo dieci secondi.
        runtime.manager_enter()
        runtime.preview.show(percorso, rel, secondi or HOLD_SECONDS)
        return redirect(url_for("page_manager", p=pagina, anteprima=rel))

    @app.route("/media/file/<path:rel>")
    def media_file(rel):
        """Restituisce un file della libreria, per l'anteprima nella pagina.

        Prima di cancellare qualcosa serve vedere che cos'e': il nome del file
        raramente basta. Il percorso viene risolto e confrontato con la
        cartella della libreria, cosi' un `../` non porta da nessuna parte.
        """
        media_dir = os.path.realpath(cfg["mediaplayer"]["media_dir"])
        percorso = os.path.realpath(os.path.join(media_dir, rel))
        if not percorso.startswith(media_dir + os.sep):
            return "", 404
        if not os.path.isfile(percorso) or not is_supported(percorso):
            return "", 404
        return send_file(percorso)

    @app.route("/banner")
    def page_banner():
        return render_template(
            "banner.html", cfg=cfg,
            items=normalize_list(cfg["banner"]["items"]),
            sizes=SIZE_KEYS, slots=SLOTS,
            active=len(usable(cfg["banner"]["items"])),
            status=runtime.banner.status(current_language()), page="banner")

    @app.route("/nowplaying")
    def page_nowplaying():
        return render_template(
            "nowplaying.html", cfg=cfg,
            track=runtime.nowplaying.snapshot(),
            mqtt=runtime.mqtt.status(),
            spotify=runtime.spotify.status(),
            authorize_url=request.args.get("authorize", ""),
            result=request.args.get("result", ""),
            audio=suoni.stato(cfg), cassa=cassa.stato(cfg),
            metadati=(runtime.metadati.status() if runtime.metadati else None),
            status=runtime.player.status(current_language()), page="nowplaying")

    @app.route("/radar")
    def page_radar():
        return render_template("radar.html", cfg=cfg, providers=PROVIDER_LIST,
                               fields=FIELD_LIST, overflow_modes=OVERFLOW_MODES,
                               unit_keys=UNIT_KEYS,
                               log=runtime.radar.log_info(),
                               vicini=runtime.radar.vicini(),
                               status=runtime.radar.status(current_language()),
                               probe_callsign=request.args.get("callsign", ""),
                               probe_result=request.args.get("result"),
                               tables=[lookup.stats(k) for k in lookup.KINDS],
                               table_text={k: lookup.read_text(k)
                                           for k in lookup.KINDS},
                               unknown=lookup.unknown(),
                               data_dir=lookup.DATA_DIR,
                               lookup_result=request.args.get("lookup_result", ""),
                               lookup_errors=_lookup_errors(),
                               page="radar")

    def _lookup_errors():
        """Righe scartate all'ultimo salvataggio, passate via query string."""
        raw = request.args.get("lookup_bad", "")
        out = []
        for pezzo in raw.split("|"):
            if ":" in pezzo:
                numero, motivo = pezzo.split(":", 1)
                if numero.strip().isdigit():
                    out.append({"row": int(numero), "reason": motivo})
        return out

    @app.route("/services")
    def page_services():
        lang = current_language()

        def stato(nome):
            """Stato di una sorgente, vuoto se quella sorgente non c'e'.

            Questa e' la pagina dove si va quando qualcosa non funziona: deve
            aprirsi sempre. Una sorgente assente e' un caso da segnalare, non
            un motivo per far fallire l'unica pagina da cui si puo' rimediare.
            """
            sorgente = getattr(runtime, nome, None)
            try:
                return sorgente.status(lang) if sorgente else ""
            except Exception as exc:
                return str(exc)

        def stato_energia():
            """L'energia non e' una sorgente: non ha `status`, ha un lettore.

            La riga che si vede qui e' l'unica diagnosi del servizio, quindi
            dice **cosa e' arrivato** e non «acceso»: un interruttore acceso su
            un numero che non arriva fa credere che il pannello sia rotto,
            quando invece non ha parlato l'automazione.
            """
            lettore = getattr(runtime, "energia", None)
            if lettore is None:
                return ""
            try:
                dati = lettore.riepilogo()
            except Exception as exc:              # noqa: BLE001
                return str(exc)
            # Vale la stessa regola di `stato()` qui sopra, e per la stessa
            # ragione: questa e' la pagina dove si va quando qualcosa non
            # funziona, e deve aprirsi sempre. Un lettore che risponde qualcosa
            # di inatteso e' una riga vuota, non una pagina rotta.
            if not isinstance(dati, dict):
                return ""
            if dati["valore"] is None:
                return i18n.translate("energia.status.muto", lang)
            if not dati["fresco"]:
                return i18n.translate("energia.status.vecchio", lang,
                                      minuti=int((dati["da_quanto"] or 0) / 60))
            return i18n.translate("energia.status.ok", lang,
                                  valore=dati["testo"])

        services = [
            {"key": "zedmd", "label": "ZeDMD", "ready": True,
             "status": stato("zedmd")},
            {"key": "mediaplayer", "label": "Media Player", "ready": True,
             "status": stato("media")},
            {"key": "banner", "label": "Rolling Banner", "ready": True,
             "status": stato("banner")},
            {"key": "nowplaying", "label": "Now Playing", "ready": True,
             "status": stato("player")},
            {"key": "birthdays", "label": "Compleanni", "ready": True,
             "status": stato("birthdays")},
            {"key": "clock", "label": "Clock", "ready": True,
             "status": stato("clock")},
            {"key": "status_player", "label": "Status Player", "ready": True,
             "status": stato("status_player")},
            {"key": "air_radar", "label": "Air Radar", "ready": True,
             "status": stato("radar")},
            {"key": "scadenze", "label": "Scadenze", "ready": True,
             "status": stato("scadenze")},
            {"key": "calendario", "label": "Google Calendar", "ready": True,
             "status": stato("calendario")},
            {"key": "webcam", "label": "Funcam", "ready": True,
             "status": stato("telecamera")},
            {"key": "satelliti", "label": "Satelliti", "ready": True,
             "status": stato("satelliti")},
            {"key": "notifiche", "label": "Notifiche", "ready": True,
             "status": stato("notifiche")},
            {"key": "meteo", "label": "Meteo", "ready": True,
             "status": stato("meteo")},
            {"key": "inutili", "label": "Info inutili", "ready": True,
             "status": stato("inutili")},
            {"key": "sveglia", "label": "Sveglia", "ready": True,
             "status": stato("sveglia")},
            {"key": "onair", "label": "OnAir", "ready": True,
             "status": stato("onair")},
            {"key": "moon", "label": "Moon", "ready": True,
             "status": stato("cielo")},
            {"key": "energia", "label": "Energia", "ready": True,
             "status": stato_energia()},
        ]
        for voce in services:
            voce["suono"] = voce["key"] in suoni.SERVIZI_CON_SUONO
        # L'elenco dei selettori sonori non coincide con quello dei servizi, e
        # dalla 9.4 nemmeno per numero: le notifiche ne hanno **tre**, uno per
        # livello. Tenerli in una lista a parte evita l'alternativa brutta,
        # cioe' inventare tre finti servizi che comparirebbero anche fra gli
        # interruttori con tre levette che non accendono niente.
        # Qualche selettore porta in coda una precisazione che nell'elenco
        # degli interruttori non servirebbe: da dove arriva il messaggio, o
        # quando suona. Qui serve, perche' scegliendo un file si sta gia'
        # decidendo *quando* lo si sentira'.
        etichette_suono = {"onair": "suoni.onair"}
        suoni_servizi = [
            {"key": v["key"],
             "label": (i18n.translate(etichette_suono[v["key"]],
                                      current_language())
                       if v["key"] in etichette_suono else v["label"])}
            for v in services if v["suono"]]
        for livello in ("info", "avviso", "allarme"):
            suoni_servizi.append({
                "key": "notifiche_%s" % livello,
                "label": i18n.translate("suoni.notifica.%s" % livello,
                                        current_language())})
        # Alle venti regioni note si aggiungono quelle che il feed sta davvero
        # nominando adesso: se MeteoAlarm scrive un nome diverso da quello che
        # ci aspettiamo, si vede nella tendina invece di doverlo indovinare.
        try:
            import allerte
            regioni = sorted(set(allerte.REGIONI_IT)
                             | set(runtime.meteo._meteo.allerte.zone_viste()))
        except Exception:      # noqa: BLE001
            regioni = []
        current = runtime.arbiter.current
        vista = request.args.get("vista", "servizi")
        if vista not in ("servizi", "timing", "suoni"):
            vista = "servizi"
        return render_template(
            "services.html", cfg=cfg, services=services, regioni=regioni,
            suoni_servizi=suoni_servizi,
            audio=suoni.stato(cfg), suoni_file=suoni.file_disponibili(cfg),
            current=current.label if current else "—",
            mqtt=runtime.mqtt.status(),
            vista=vista, timing=_timing(services),
            result=request.args.get("result", ""),
            sleeping=runtime.sleeping, night=runtime.night, page="services")

    def _timing(services):
        """Le fasce dei servizi, ciascuna con il motivo per cui e' ferma.

        Il motivo e' il punto di questa pagina. Senza, una fascia oraria per
        ogni servizio moltiplica per quindici i modi in cui un servizio puo'
        non comparire, e la domanda «perche' non vedo X» torna ogni volta.
        """
        fuori = []
        for voce in services:
            if not voce["ready"]:
                continue
            chiave = voce["key"]
            accesa, inizio, fine = fasce.fascia(cfg, chiave)
            fuori.append({
                "key": chiave, "label": voce["label"],
                "fascia_accesa": accesa, "inizio": inizio, "fine": fine,
                "motivo": fasce.perche_fermo(
                    cfg, chiave, bool(cfg["services"].get(chiave))),
            })
        return fuori

    @app.route("/api/timing", methods=["POST"])
    def api_timing():
        """La fascia di un servizio solo, quello indicato da `key`.

        Un modulo per servizio e non uno per tutti: con un modulo unico, un
        campo assente dalla richiesta varrebbe il suo predefinito, e salvare
        la fascia del meteo azzererebbe in silenzio quelle degli altri
        quattordici. E' la stessa ragione delle sveglie e dei topic musicali.
        """
        chiave = request.form.get("key", "")
        if chiave not in cfg["services"]:
            return redirect(url_for("page_services", vista="timing"))
        fasce.scrivi_fascia(
            cfg, chiave,
            request.form.get("sempre") != "on",
            request.form.get("inizio", fasce.PREDEFINITA["inizio"]),
            request.form.get("fine", fasce.PREDEFINITA["fine"]))
        dmdconf.save()
        # La fascia e l'interruttore sono la stessa domanda, e la risposta la
        # da' l'arbitro: senza questa riga il servizio resterebbe come stava
        # fino al giro successivo del ciclo.
        runtime.arbiter.apply_services()
        return redirect(url_for("page_services", vista="timing",
                                result=i18n.translate("timing.salvata",
                                                      current_language())))

    @app.route("/sveglia")
    def page_sveglia():
        riepilogo = runtime.sveglia.riepilogo()
        quando = riepilogo.get("prossima_quando") or 0
        return render_template(
            "sveglia.html", cfg=cfg, sveglia=riepilogo,
            suoni_file=suoni.file_disponibili(cfg),
            nomi_giorni=_nomi_giorni(current_language()),
            prossima_testo=(time.strftime("%a %d/%m", time.localtime(quando))
                            if quando else ""),
            result=request.args.get("result", ""), page="sveglia")

    def _nomi_giorni(lang):
        """Le tre lettere di ogni giorno, lunedi' per primo.

        Non si usa `%a` di strftime: dipende dalla localizzazione del sistema,
        che su un Raspberry appena installato e' inglese anche quando la
        pagina e' in italiano. Qui la lingua e' quella scelta nella pagina.
        """
        from sources import DAY_NAMES
        nomi = DAY_NAMES.get(lang) or DAY_NAMES.get("it") or []
        if len(nomi) >= 7:
            return [str(n)[:3] for n in nomi]
        return ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]

    @app.route("/api/sveglia", methods=["POST"])
    def api_sveglia():
        """Una sveglia sola, quella indicata da `indice`.

        Un modulo per sveglia e non uno per tutte: con un modulo unico, un
        campo assente dalla richiesta varrebbe il suo predefinito, e salvare
        la prima sveglia azzererebbe in silenzio le altre tre. E' la stessa
        ragione per cui i topic della musica hanno una rotta propria.
        """
        from sources import SVEGLIE_QUANTE, normalizza_sveglia
        try:
            indice = int(request.form.get("indice", -1))
        except ValueError:
            indice = -1
        if not 0 <= indice < SVEGLIE_QUANTE:
            return redirect(url_for("page_sveglia"))

        conf = cfg.setdefault("sveglia", {})
        voci = list(conf.get("voci") or [])
        while len(voci) <= indice:
            voci.append({})
        giorni = [g for g in request.form.getlist("giorni") if g.isdigit()]
        voci[indice] = normalizza_sveglia({
            "enabled": request.form.get("enabled") == "on",
            "ora": request.form.get("ora", "07:00"),
            "giorni": [int(g) for g in giorni],
            "suono": request.form.get("suono", ""),
            "etichetta": request.form.get("etichetta", ""),
            "durata": request.form.get("durata", 120),
        })
        # `minuto` e' un comodo calcolato, non un dato: scriverlo in
        # configurazione vorrebbe dire avere due verita' sullo stesso orario.
        voci[indice].pop("minuto", None)
        conf["voci"] = voci[:SVEGLIE_QUANTE]
        dmdconf.save()
        return redirect(url_for("page_sveglia", result=i18n.translate(
            "sveglia.salvata", current_language(), n=indice + 1)))

    @app.route("/api/sveglia/zittisci", methods=["POST"])
    def api_sveglia_zittisci():
        fermata = runtime.sveglia.zittisci()
        return redirect(url_for("page_sveglia", result=i18n.translate(
            "sveglia.zittita" if fermata else "sveglia.gia.zitta",
            current_language())))

    @app.route("/api/timer", methods=["POST"])
    def api_timer():
        """Avvia un conto alla rovescia.

        I pulsanti rapidi e il campo libero mandano lo stesso nome, `minuti`:
        il modulo ne contiene piu' d'uno e il browser manda **tutti** quelli
        compilati, quindi si prende il primo valore utile invece del primo in
        assoluto -- altrimenti premere "5 minuti" con il campo libero vuoto
        manderebbe una stringa vuota e non partirebbe niente.
        """
        scelto = next((v for v in request.form.getlist("minuti")
                       if str(v).strip()), "")
        ok, motivo = runtime.sveglia.avvia_timer(
            scelto, request.form.get("nome", ""))
        if not ok and motivo == "in corso":
            # Non e' un errore dell'utente: la pagina che aveva aperto era di
            # prima che il timer partisse. Si dice com'e' andata senza la
            # riga rossa di un guasto.
            return redirect(url_for("page_sveglia", result=i18n.translate(
                "timer.occupato", current_language())))
        return redirect(url_for("page_sveglia", result=i18n.translate(
            "timer.avviato" if ok else "timer.no", current_language(),
            minuti=scelto, error=motivo)))

    @app.route("/api/timer/suono", methods=["POST"])
    def api_timer_suono():
        """Il suono del timer. Solo un file che esiste davvero, o vuoto."""
        scelto = request.form.get("suono_timer", "").strip()
        nomi = [f["nome"] for f in suoni.file_disponibili(cfg)]
        if scelto and scelto not in nomi:
            scelto = ""
        cfg.setdefault("sveglia", {})["suono_timer"] = scelto
        dmdconf.save()
        return redirect(url_for("page_sveglia", result=i18n.translate(
            "timer.suono.salvato", current_language())))

    @app.route("/api/timer/ferma", methods=["POST"])
    def api_timer_ferma():
        c_era = runtime.sveglia.ferma_timer()
        return redirect(url_for("page_sveglia", result=i18n.translate(
            "timer.annullato" if c_era else "timer.nessuno",
            current_language())))

    @app.route("/api/sveglia/prova", methods=["POST"])
    def api_sveglia_prova():
        """Fa squillare adesso, per capire com'e' senza aspettare le sette.

        Vale la stessa ragione del pulsante di prova delle notifiche: senza,
        l'unico modo di sapere se la sveglia funziona sarebbe metterla e
        andare a dormire.
        """
        ok, motivo = runtime.sveglia.prova()
        return redirect(url_for("page_sveglia", result=i18n.translate(
            "sveglia.prova.ok" if ok else "sveglia.prova.no",
            current_language(), error=motivo)))

    @app.route("/api/meteo", methods=["POST"])
    def api_meteo():
        conf = cfg.setdefault("meteo", {})

        def numero(nome, predefinito, minimo, massimo):
            try:
                valore = int(request.form.get(nome, predefinito))
            except (TypeError, ValueError):
                return predefinito
            return max(minimo, min(massimo, valore))

        conf["ora_bollettino"] = numero("ora_bollettino", 7, 0, 23)
        conf["ogni_ore"] = numero("ogni_ore", 4, 1, 24)
        # Zero è valido e vuol dire "niente giro periodico": non si può
        # limitare dal basso a 1, o si perderebbe quella scelta.
        conf["ogni_minuti"] = numero("ogni_minuti", 20, 0, 720)
        # La fascia del mattino. Un orario scritto male non si salva: si
        # tiene quello di prima, invece di trasformarlo in mezzanotte.
        conf["mattino"] = request.form.get("mattino") == "on"
        for chiave, predefinito in (("mattino_inizio", "06:30"),
                                    ("mattino_fine", "09:00")):
            scritto = (request.form.get(chiave) or "").strip()
            if re.match(r"^([01]?\d|2[0-3]):[0-5]\d$", scritto):
                conf[chiave] = "%02d:%s" % (int(scritto.split(":")[0]),
                                            scritto.split(":")[1])
            else:
                conf.setdefault(chiave, predefinito)
        conf["mattino_ogni_minuti"] = numero("mattino_ogni_minuti", 2, 1, 60)
        conf["regione"] = (request.form.get("regione") or "").strip()
        conf["allerte"] = request.form.get("allerte") == "on"
        unita = (request.form.get("unita") or "C").strip().upper()
        conf["unita"] = "F" if unita.startswith("F") else "C"
        dmdconf.save()
        # Il thread del meteo dorme un minuto alla volta: si sveglia subito,
        # altrimenti un'ora appena impostata potrebbe passare inosservata.
        try:
            runtime.meteo._wake.set()
        except Exception:      # noqa: BLE001
            pass
        return redirect(url_for("page_services"))

    @app.route("/moon")
    def page_moon():
        """La pagina Moon: stasera, i prossimi appuntamenti, le anteprime.

        Fino alla 10.0 Moon aveva solo una riga nella pagina Servizi, e un
        servizio che parla solo di notte e solo a turno, da una riga, non si
        vede: non si sapeva cosa avrebbe detto, ne' quando.
        """
        sorgente = runtime.cielo
        try:
            dati = sorgente.riepilogo()
            anteprime = sorgente.anteprime()
            errore = ""
        except Exception as exc:                  # noqa: BLE001
            print("[cielo] pagina non calcolata: %s" % exc)
            dati, anteprime, errore = None, [], str(exc)
        return render_template(
            "moon.html", dati=dati, anteprime=anteprime, errore=errore,
            conf=sorgente.conf(),
            attivo=bool(cfg["services"].get("moon")),
            stato=sorgente.status(current_language()),
            risultato=request.args.get("result", ""),
            page="moon")

    @app.route("/api/moon", methods=["POST"])
    def api_moon():
        cfg["services"]["moon"] = request.form.get("enabled") == "on"
        conf = cfg.setdefault("moon", {})
        try:
            conf["durata"] = max(4, min(60, int(request.form.get("durata", 15))))
        except ValueError:
            conf["durata"] = 15
        dmdconf.save()
        runtime.arbiter.apply_services()
        return redirect(url_for("page_moon", result=i18n.translate(
            "moon.salvato", current_language())))

    @app.route("/api/cielo/prova", methods=["POST"])
    def api_cielo_prova():
        """La Luna sul pannello subito, anche di giorno.

        Come il pulsante del meteo: senza, per sapere se funziona bisognerebbe
        aspettare il tramonto.
        """
        tipo = request.form.get("tipo", "luna")
        if tipo not in ("luna", "evento", "serata"):
            tipo = "luna"
        try:
            runtime.cielo.mostra_adesso(tipo)
        except Exception as exc:      # noqa: BLE001
            print("[cielo] prova non riuscita: %s" % exc)
        # Si torna da dove si e' premuto: la pagina Moon o la pagina Servizi.
        if request.form.get("da") == "moon":
            return redirect(url_for("page_moon"))
        return redirect(url_for("page_services"))

    @app.route("/api/inutili", methods=["POST"])
    def api_inutili():
        """Le caselle di Info inutili. Tre spunte e una durata."""
        conf = cfg.setdefault("inutili", {})
        conf["calendario"] = request.form.get("calendario") == "on"
        conf["eventi"] = request.form.get("eventi") == "on"
        conf["personaggi"] = request.form.get("personaggi") == "on"
        conf["morti"] = request.form.get("morti") == "on"
        for chiave, predefinito in (("durata_slide", 6), ("durata_eventi", 10)):
            try:
                durata = int(request.form.get(chiave, conf.get(chiave, predefinito)))
            except (TypeError, ValueError):
                durata = predefinito
            conf[chiave] = max(3, min(30, durata))
        dmdconf.save()
        sorgente = getattr(runtime, "inutili", None)
        if sorgente is not None and conf["personaggi"]:
            # Se i personaggi sono stati appena accesi, si prova subito a
            # prenderli invece di aspettare mezz'ora.
            sorgente._wake.set()
        return redirect(url_for("page_services"))

    @app.route("/api/inutili/prova", methods=["POST"])
    def api_inutili_prova():
        sorgente = getattr(runtime, "inutili", None)
        if sorgente is None:
            return redirect(url_for("page_services"))
        slide = request.form.get("slide", "festa")
        if slide not in ("festa", "eventi", "storia"):
            slide = "festa"
        fatto, motivo = sorgente.mostra_adesso(slide)
        chiave = "inutili.provato" if fatto else "inutili.non.provato"
        return redirect(url_for("page_services",
                                result=i18n.translate(chiave, current_language(),
                                                      motivo=motivo or "")))

    @app.route("/api/meteo/prova", methods=["POST"])
    def api_meteo_prova():
        """Mostra subito il meteo sul pannello.

        Vale per il meteo la stessa ragione del pulsante delle notifiche: e'
        una sorgente che parla poche volte al giorno, e senza un modo di
        chiamarla a comando l'unico modo di sapere se funziona sarebbe
        aspettare le sette del mattino.
        """
        modo = request.form.get("modo") or "aggiornamento"
        try:
            fatto, motivo = runtime.meteo.mostra_adesso(
                modo, 22 if modo == "bollettino" else 12)
        except Exception as exc:      # noqa: BLE001
            fatto, motivo = False, str(exc)
        return redirect(url_for("page_services",
                                result=motivo if not fatto else ""))

    @app.route("/api/notifiche/prova", methods=["POST"])
    def api_notifiche_prova():
        """Una notifica di prova, mandata a se' stessi.

        Passa **dal broker** invece che dritta alla sorgente, ed e' il punto
        di tutto il pulsante: cosi' prova quasi l'intera catena -- il broker
        raggiungibile, l'iscrizione viva, il payload interpretato, il disegno
        sul pannello. L'unico anello che resta fuori e' Home Assistant, che da
        qui non si potrebbe provare comunque.

        Se il broker non c'e', la notifica viene consegnata direttamente alla
        sorgente e il messaggio lo dice. Due risposte diverse dicono **quale
        meta' funziona**, che e' l'unica cosa che si voglia sapere da un
        pulsante di prova; una sola risposta buona per entrambi i casi
        nasconderebbe proprio il guasto che si sta cercando.
        """
        lingua = current_language()
        if not (cfg.get("services") or {}).get("notifiche"):
            # Il servizio spento non disegna niente: premere il pulsante e non
            # vedere nulla sembrerebbe un guasto del pulsante.
            return redirect(url_for("page_services", result=i18n.translate(
                "notifiche.prova.spento", lingua)))

        testo = (request.form.get("testo") or "").strip()
        if not testo:
            testo = i18n.translate("notifiche.prova.testo", lingua)
        livello = request.form.get("livello", "avviso")
        if livello not in ("info", "avviso", "allarme"):
            livello = "avviso"
        try:
            secondi = max(2, min(120, int(request.form.get("secondi", 12))))
        except ValueError:
            secondi = 12
        payload = json.dumps({"testo": testo, "livello": livello,
                              "secondi": secondi}, ensure_ascii=False)
        topic = str((cfg.get("notifiche") or {}).get("topic")
                    or "dmd/notifica").strip("/")

        passata = False
        if cfg["mqtt"].get("enabled") and runtime.mqtt.connected:
            passata = runtime.mqtt.publish(topic, payload)
        if not passata:
            runtime.notifiche.handle_mqtt(topic, payload)
        return redirect(url_for("page_services", result=i18n.translate(
            "notifiche.prova.broker" if passata else "notifiche.prova.diretta",
            lingua, topic=topic)))

    # ---------------------------------------------- contatore delle richieste
    #
    # Ogni richiesta alla web UI e' Python che lavora e rete che si muove:
    # e' il disturbo che la taratura sta misurando. Non si puo' spegnere
    # l'interfaccia mentre si misura — servirebbe per far partire la misura e
    # per leggerne i risultati — quindi si fa l'altra cosa: si conta il
    # traffico, e le finestre sporcate si dichiarano e si buttano.
    #
    # L'endpoint che espone il conteggio non conta se stesso: la taratura lo
    # interroga ai bordi della finestra, e se si contasse troverebbe sempre
    # traffico anche quando non ce n'e' stato.
    richieste = {"n": 0}

    @app.before_request
    def _conta_richieste():
        if request.path != "/api/richieste":
            richieste["n"] += 1

    @app.route("/api/richieste")
    def api_richieste():
        return jsonify(richieste=richieste["n"])

    # ------------------------------------------------------------ taratura

    @app.route("/api/autotune/start", methods=["POST"])
    def api_autotune_start():
        # La taratura dura tre quarti d'ora e riavvia il pannello a ogni
        # configurazione: non deve poter partire per una richiesta capitata
        # per caso su questo indirizzo. Il campo lo mette solo il modulo del
        # pulsante, e senza non si parte.
        if request.form.get("conferma") != "1":
            return _taratura_result("settings.autotune.failed",
                                    error="richiesta senza conferma")
        try:
            autotune.avvia(cfg)
        except ValueError as exc:
            return _taratura_result("settings.autotune.failed", error=str(exc))
        return _taratura_result("settings.autotune.started")

    @app.route("/api/autotune/stop", methods=["POST"])
    def api_autotune_stop():
        autotune.ferma()
        return _taratura_result("settings.autotune.stopping")

    def _taratura_result(key, **values):
        return redirect(url_for("page_settings", result=i18n.translate(
            key, current_language(), **values)))

    # ------------------------------------------------------------ API

    @app.route("/api/language", methods=["POST"])
    def api_language():
        # Stringa vuota ammessa: significa "torna a seguire il browser".
        cfg["web"]["language"] = i18n.normalize(request.form.get("language", ""))
        dmdconf.save()
        target = request.form.get("next") or url_for("page_settings")
        # Solo percorsi interni: un redirect verso l'esterno non deve passare.
        if not target.startswith("/") or target.startswith("//"):
            target = url_for("page_settings")
        return redirect(target)

    @app.route("/api/brightness", methods=["POST"])
    def api_brightness():
        # Con Night mode attivo la luminosita' applicata e' quella notturna, e
        # scrivere qui il valore diurno non cambierebbe niente sul vetro. La
        # pagina disabilita gia' il cursore; questa riga serve per chi arriva
        # lo stesso -- una scheda rimasta aperta da prima della mezzanotte,
        # per esempio. Meglio un rifiuto dichiarato di un'obbedienza finta.
        if getattr(runtime, "night", False):
            return jsonify(ok=False, motivo="night",
                           value=cfg["display"]["night_brightness"])
        value = runtime.set_brightness(int(request.form.get("value", 50)))
        return jsonify(ok=True, value=value)

    @app.route("/api/posizione", methods=["POST"])
    def api_posizione():
        """Dove sta il DMD. Una volta sola, per tre servizi.

        Stava sotto il Radar, e finche' il radar era l'unico a usarla andava
        bene. Con i satelliti e il meteo e' diventata la cosa che si cerca
        nella pagina sbagliata: sta qui, dove si cercano le impostazioni del
        DMD, e le tre pagine ci rimandano.
        """
        dove = cfg.setdefault("posizione", {})
        for chiave, basso, alto in (("latitude", -90.0, 90.0),
                                    ("longitude", -180.0, 180.0)):
            grezzo = (request.form.get(chiave) or "").strip().replace(",", ".")
            try:
                dove[chiave] = max(basso, min(alto, float(grezzo)))
            except ValueError:
                # Campo vuoto o illeggibile: si azzera, che e' il modo in cui
                # il progetto dice "nessuna posizione". Non si tiene il valore
                # vecchio: chi cancella il campo sta chiedendo di cancellarla.
                dove[chiave] = 0.0
        # Le due chiavi di prima si tengono allineate finche' esistono: una
        # configurazione esportata adesso e reimportata su una versione
        # precedente deve continuare a funzionare.
        cfg["air_radar"]["latitude"] = dove["latitude"]
        cfg["air_radar"]["longitude"] = dove["longitude"]
        dmdconf.save()
        return redirect(request.form.get("next") or url_for("page_settings"))

    @app.route("/api/display/power", methods=["POST"])
    def api_display_power():
        """Spegne o accende il pannello, lasciando acceso tutto il resto.

        Non spegne il Raspberry: il radar continua a registrare, le notifiche
        arrivano, questa pagina risponde. E' solo il vetro che diventa nero, e
        si torna indietro dallo stesso pulsante o da Home Assistant.
        """
        acceso = request.form.get("acceso") == "1"
        cfg["display"]["off"] = not acceso
        dmdconf.save()
        # Il ciclo di rendering rilegge la configurazione una volta al secondo:
        # non serve svegliarlo, serve solo che al risveglio ridisegni tutto,
        # perche' l'immagine sul pannello non e' piu' quella che credeva.
        runtime._ridisegna()
        runtime._applied_brightness = None
        try:
            runtime.hass.publish_state(force=True)
        except Exception as exc:      # noqa: BLE001
            print("[webui] stato display non pubblicato: %s" % exc)
        return redirect(request.form.get("next") or url_for("page_settings"))

    @app.route("/api/display", methods=["POST"])
    def api_display():
        """Lo Sleep mode. Il Night mode ha un indirizzo suo, qui sotto.

        Erano un modulo solo, e li ha divisi una richiesta che ha ragione: il
        Night mode e' una regola di **luminosita'**, e la luminosita' sta
        nelle Impostazioni. Dividere i moduli e' l'altra meta' del lavoro:
        finche' questo scriveva anche i campi del Night mode, una pagina che
        non li manda li avrebbe azzerati in silenzio.
        """
        display = cfg["display"]
        display["sleep_enabled"] = request.form.get("sleep_enabled") == "on"
        display["sleep_start"] = request.form.get("sleep_start", "01:00")
        display["sleep_end"] = request.form.get("sleep_end", "06:00")
        display["sleep_wake_on_zedmd"] = request.form.get("sleep_wake_on_zedmd") == "on"
        # E questa casella, che c'era nella pagina da sempre e non veniva
        # letta da nessuno: togliere la spunta non faceva niente, e una
        # partita si risvegliava comunque. Ora conta.
        display["sleep_wake_on_giochi"] = request.form.get("sleep_wake_on_giochi") == "on"
        dmdconf.save()
        runtime._applied_brightness = None
        return redirect(request.form.get("next") or url_for("page_services",
                                                            vista="timing"))

    @app.route("/api/display/notte", methods=["POST"])
    def api_display_notte():
        """Il Night mode: la fascia, la luminosita' e il volume di quella fascia."""
        display = cfg["display"]
        display["night_enabled"] = request.form.get("night_enabled") == "on"
        display["night_start"] = request.form.get("night_start", "22:00")
        display["night_end"] = request.form.get("night_end", "07:00")
        try:
            display["night_brightness"] = max(0, min(100, int(
                request.form.get("night_brightness", 15))))
        except (TypeError, ValueError):
            display["night_brightness"] = 15
        # Il volume notturno si scrive in percentuale nella pagina e si
        # conserva da 0 a 1, come tutti gli altri volumi del progetto: la
        # percentuale e' un fatto della pagina, non della configurazione.
        try:
            display["night_volume"] = max(0, min(100, int(
                request.form.get("night_volume", 0)))) / 100.0
        except (TypeError, ValueError):
            display["night_volume"] = 0.0
        dmdconf.save()
        runtime._applied_brightness = None
        return redirect(request.form.get("next") or url_for("page_settings"))

    @app.route("/api/clock", methods=["POST"])
    def api_clock():
        clock = cfg["clock"]
        # Un colore che non arriva non si sostituisce con quello di serie: si
        # tiene quello che c'era. Con il colore casuale acceso il selettore
        # e' spento a vista, e se un giorno un browser non lo spedisse il
        # salvataggio cancellerebbe in silenzio il colore scelto.
        clock["time_color"] = request.form.get("time_color") or clock.get("time_color", "#ff8c1a")
        clock["date_color"] = request.form.get("date_color") or clock.get("date_color", "#00a0d0")
        clock["format_24h"] = request.form.get("format_24h") == "on"
        clock["show_date"] = request.form.get("show_date") == "on"
        clock["blink_colon"] = request.form.get("blink_colon") == "on"
        clock["colore_casuale"] = request.form.get("colore_casuale") == "on"
        # Lo spostamento verticale. Si stringe nella corsa del cursore: il
        # campo arriva dal browser e non c'e' motivo di fidarsi di un numero
        # che sposterebbe le cifre fuori dal pannello.
        tetto = _clock_source().OFFSET_MASSIMO
        try:
            clock["offset_v"] = max(-tetto, min(tetto,
                                                int(request.form.get("offset_v", 0))))
        except (TypeError, ValueError):
            clock["offset_v"] = 0
        language = request.form.get("language", "it")
        clock["language"] = language if language in dict(LANGUAGES) else "it"
        dmdconf.save()
        runtime.clock.invalidate()
        return redirect(url_for("page_clock"))

    @app.route("/api/world", methods=["POST"])
    def api_world():
        import fusi as _fusi
        from sources.clock import normalizza_mondo
        mondo = cfg["clock"].setdefault("world", {})
        mondo["enabled"] = request.form.get("enabled") == "on"
        for chiave, predefinito in (("colore_nome", ""),
                                    ("colore_ora", "#c8c8c8")):
            mondo[chiave] = request.form.get(chiave, predefinito).strip()
        voci = []
        for indice in range(_fusi.QUANTE):
            # La tendina vince sul campo libero solo quando il campo libero
            # non e' cambiato: cosi' scegliere una citta' riempie la casella,
            # ma chi ci ha scritto dentro un fuso a mano non se lo vede
            # sovrascrivere al primo salvataggio.
            a_mano = request.form.get("fuso_%d" % indice, "").strip()
            scelta = request.form.get("citta_%d" % indice, "").strip()
            fuso = a_mano or scelta
            if scelta and scelta != a_mano and not _fusi.valido(a_mano):
                fuso = scelta
            voci.append({"enabled": request.form.get("on_%d" % indice) == "on",
                         "fuso": fuso,
                         "etichetta": request.form.get("etichetta_%d" % indice,
                                                       "")})
        mondo["voci"] = normalizza_mondo(voci)
        dmdconf.save()
        runtime.clock.invalidate()
        return redirect(url_for("page_clock"))

    @app.route("/api/media", methods=["POST"])
    def api_media():
        media = cfg["mediaplayer"]
        for key, low, high, default in (("min_interval", 3, 3600, 20),
                                        ("max_interval", 3, 3600, 30),
                                        ("image_duration", 1, 120, 5),
                                        ("video_duration", 1, 300, 8),
                                        ("video_fps", 5, 60, 20),
                                        ("quota_animazioni", 0, 100, 60)):
            try:
                media[key] = max(low, min(high, int(request.form.get(key, default))))
            except ValueError:
                media[key] = default
        if media["max_interval"] < media["min_interval"]:
            media["max_interval"] = media["min_interval"]
        mode = request.form.get("scale_mode", "fit")
        media["scale_mode"] = mode if mode in ("fit", "fill") else "fit"
        media["pixel_art"] = request.form.get("pixel_art") == "on"
        dmdconf.save()
        return redirect(url_for("page_media"))

    @app.route("/api/media/timer", methods=["POST"])
    def api_media_timer():
        """La fascia oraria del Media Player.

        Endpoint separato da quello della riproduzione perche' sono due
        moduli distinti nella stessa pagina: salvarne uno non deve azzerare
        i campi dell'altro, che e' quello che succederebbe leggendoli tutti
        da una richiesta che ne contiene meta'.
        """
        media = cfg["mediaplayer"]
        media["timer_enabled"] = request.form.get("timer_enabled") == "on"
        for chiave, predefinito in (("timer_start", fasce.MEDIA_INIZIO),
                                    ("timer_end", fasce.MEDIA_FINE)):
            valore = (request.form.get(chiave) or "").strip() or predefinito
            # Si riscrive normalizzato: "8:0" e "25:70" sono comunque un
            # orario, e vale la pena salvarli come tali invece di rifiutarli.
            minuti = fasce.parse_hhmm(valore, fasce.parse_hhmm(predefinito))
            media[chiave] = "%02d:%02d" % (minuti // 60, minuti % 60)
        dmdconf.save()
        # La fascia si applica al prossimo giro del ciclo comunque, ma
        # chiamarla qui vuol dire che la pagina che si ricarica dice gia' la
        # verita' invece di aspettare un secondo.
        try:
            runtime.arbiter.apply_services()
        except Exception:
            pass
        return redirect(url_for("page_media"))

    @app.route("/api/media/upload", methods=["POST"])
    def api_media_upload():
        media_dir = cfg["mediaplayer"]["media_dir"]
        os.makedirs(media_dir, exist_ok=True)
        for storage in request.files.getlist("files"):
            if not storage or not storage.filename:
                continue
            name = secure_filename(storage.filename)
            if not name or not is_supported(name):
                continue
            storage.save(os.path.join(media_dir, name))
        invalidate_scan(media_dir)
        return redirect(url_for("page_manager"))

    @app.route("/api/media/delete", methods=["POST"])
    def api_media_delete():
        media_dir = os.path.realpath(cfg["mediaplayer"]["media_dir"])
        target = os.path.realpath(os.path.join(media_dir, request.form.get("rel", "")))
        # Non si esce dalla cartella della libreria.
        if target.startswith(media_dir + os.sep) and os.path.isfile(target):
            try:
                os.remove(target)
            except OSError:
                pass
            invalidate_scan(cfg["mediaplayer"]["media_dir"])
        # Cancellare il file che si sta guardando lascerebbe a schermo
        # l'anteprima di una cosa che non c'e' piu'.
        if runtime.preview.current == request.form.get("rel", ""):
            runtime.preview.cancel()
            runtime.manager_enter()
            runtime.preview.hold()
        return redirect(url_for("page_manager", p=request.form.get("p", "1")))

    @app.route("/api/media/rescan", methods=["POST"])
    def api_media_rescan():
        # I file copiati via SMB non passano da qui: questo pulsante forza la
        # rilettura senza aspettare la scadenza della cache.
        scan_media(cfg["mediaplayer"]["media_dir"], force=True)
        return redirect(url_for("page_manager"))

    @app.route("/api/media/preview", methods=["POST"])
    def api_media_preview():
        runtime.media.trigger_now()
        return redirect(url_for("page_media"))

    @app.route("/api/panel", methods=["POST"])
    def api_panel():
        panel = cfg["panel"]
        for key, low, high, default in (("limit_refresh", 0, 300, 60),
                                        ("pwm_bits", 1, 11, 11),
                                        ("pwm_lsb_nanoseconds", 50, 3000, 130),
                                        ("pwm_dither_bits", 0, 2, 0),
                                        # Fino a 10, non a 6: la taratura prova
                                        # anche 7 e 8, e con il limite a 6 un
                                        # profilo tarato su 7 veniva silenziosamente
                                        # riportato a 6 al salvataggio successivo.
                                        # Due pezzi dello stesso programma non
                                        # possono avere due idee di cosa sia un
                                        # valore ammesso.
                                        ("slowdown", 0, 10, 3),
                                        ("spwm_register_config", 0, 77, 2)):
            try:
                panel[key] = max(low, min(high, int(request.form.get(key, default))))
            except ValueError:
                panel[key] = default
        panel["show_refresh"] = request.form.get("show_refresh") == "on"

        # I parametri dei pannelli classici. Tre numeri e due parole, e tutti
        # e cinque possono restare **vuoti**: vuoto vuol dire "quello che dice
        # la libreria". Un campo svuotato deve tornare vuoto davvero, non
        # ricadere su uno zero che per la libreria e' una scelta.
        for chiave, massimo in (("row_address_type", 5), ("multiplexing", 20),
                                ("scan_mode", 1)):
            if chiave not in request.form:
                continue
            grezzo = request.form.get(chiave, "").strip()
            if not grezzo:
                panel[chiave] = ""
                continue
            try:
                panel[chiave] = max(0, min(massimo, int(grezzo)))
            except ValueError:
                panel[chiave] = ""
        for chiave in ("pixel_mapper", "led_rgb_sequence"):
            if chiave in request.form:
                panel[chiave] = request.form.get(chiave, "").strip()[:60]
        if "pannello_classico" in request.form:
            # La spunta arriva solo dalla pagina del pannello: senza questo
            # marcatore una chiamata che non la contiene la spegnerebbe.
            panel["disable_hardware_pulsing"] = (
                True if request.form.get("disable_hardware_pulsing") == "on" else "")


        env = panel.setdefault("spwm_env", {})
        for name in list(env.keys()):
            raw = request.form.get(name, "").strip()
            # Un campo vuoto rimuove l'override e ripristina il predefinito.
            env[name] = str(int(raw)) if raw.lstrip("-").isdigit() else ""

        # Il profilo si riapplica *dopo* i campi, ma **solo se e' stato
        # cambiato**. La distinzione e' tutta qui, e mancava.
        #
        # Cambiare voce nel menu vuol dire "riportami ai valori di quel
        # profilo", e allora e' giusto che sovrascriva i campi della pagina.
        # Lasciarla dov'e' e modificare un numero vuol dire l'opposto — e
        # riapplicare il profilo anche in questo caso cancellava la modifica
        # appena fatta, senza dire niente: si cambiava PWM da 10 a 11, si
        # premeva Applica, e tornava 10.
        #
        # `preset_attuale` e' la voce che la pagina mostrava quando e' stata
        # disegnata. Se non arriva — una richiesta fatta a mano, una prova —
        # si ricade sul comportamento di prima, che applica sempre.
        scelto = request.form.get("preset", "")
        prima = request.form.get("preset_attuale")
        cambiato = bool(scelto) and (prima is None or scelto != prima)
        if cambiato and (presets.known(scelto, panel) or scelto == presets.CUSTOM):
            presets.apply(panel, scelto)
        else:
            # I valori restano quelli della pagina; la voce da mostrare la
            # decide `detect`, che tiene buona la scelta finche' i numeri le
            # corrispondono e passa a «Personalizzata» quando non piu'.
            if scelto:
                panel["preset"] = scelto
            panel["preset"] = presets.detect(panel)

        # Il cablaggio si scrive *dopo* il profilo, ed e' l'unico campo che il
        # profilo non puo' toccare: che pannello e' e come e' collegato sono
        # due fatti separati. Un nome fuori elenco si ignora, perche' scriverlo
        # non darebbe un errore ma un pannello spento al riavvio.
        cablaggio = request.form.get("hardware_mapping", "").strip()
        if presets.cablaggio_valido(cablaggio):
            panel["hardware_mapping"] = cablaggio

        # I registri forzati sono testo libero, ma non *qualsiasi* testo: la
        # libreria li legge come parole esadecimali, e un carattere fuori
        # posto la' dentro non da' un errore, da' un pannello che si comporta
        # male. Meglio rifiutare qui, dove c'e' ancora una pagina per capirlo.
        registri = request.form.get("spwm_force_register", "").strip()
        if presets.registri_validi(registri):
            panel["spwm_force_register"] = presets.normalizza_registri(registri)

        dmdconf.save()

        if request.form.get("restart") == "1":
            subprocess.Popen(["systemctl", "restart", "dmd"])
        return redirect(url_for("page_settings"))

    def _finezze(cfg, compositore):
        """L'elenco per la casella della finezza: (valore, etichetta).

        Si costruisce sullo schermo vero: su un 2560x1080 la tela del
        pannello ci sta dieci volte, su un 1024x768 quattro. Offrire finezze
        che non ci stanno sarebbe offrire una scelta finta.
        """
        # L'import sta qui dentro come in `page_video`: `display` tira su
        # PIL e la piattaforma, e la web UI deve poter nascere anche dove
        # l'uscita video non parte -- e' tutto il senso di `DisplayAssente`.
        import display as uscita_video
        pannello = uscita_video.tela_dmd(cfg)
        schermo = compositore.schermo if compositore else pannello
        massima = uscita_video.finezza_scelta("auto", pannello, schermo)
        lingua = current_language()
        voci = [("1", i18n.translate("video.finezza.dmd", lingua))]
        for quante in range(2, massima):
            voci.append((str(quante),
                         i18n.translate("video.finezza.volte", lingua,
                                        volte=quante)))
        if massima > 1:
            voci.append((str(massima),
                         i18n.translate("video.finezza.piena", lingua)))
        return voci

    @app.route("/video")
    def page_video():
        """Dove finisce il disegno: il pannello LED, o un monitor.

        Dalla 17.0 sono due cose diverse, e questa pagina e' l'unico posto
        dove si scelgono. Mostra prima quello che **sta succedendo adesso**
        -- che macchina e', dove sta andando il disegno, quanto e' grande la
        tela e di quanto viene ingrandita -- perche' il primo motivo per
        aprirla e' che il vetro e' nero e si vuole sapere perche'.
        """
        import display as uscita_video
        schermo = getattr(runtime.display, "compositore", None)
        return render_template(
            "video.html", cfg=cfg,
            macchina=piattaforma.nome(),
            pannello_possibile=piattaforma.pannello_possibile(),
            uscita=uscita_video.uscita_scelta(cfg),
            # Le misure le dichiara il monitor, e il kernel le scrive in
            # chiaro: la casella si riempie da sola invece di chiedere a chi
            # guarda di sapere a memoria che cosa regge il suo schermo.
            risoluzioni=uscita_video.risoluzioni_disponibili(),
            # Le finezze che questo schermo regge davvero: dalla tela del
            # pannello fino a quella che ci sta tutta intera.
            finezze=_finezze(cfg, schermo),
            motivo=getattr(runtime.display, "motivo", ""),
            tela_largo=runtime.display.width, tela_alto=runtime.display.height,
            schermo_largo=schermo.schermo[0] if schermo else 0,
            schermo_alto=schermo.schermo[1] if schermo else 0,
            scala=schermo.scala if schermo else 0,
            quante=getattr(runtime.display, "tele", 1),
            trattengono=runtime.arbiter.trattengono(),
            logica_largo=schermo.tela_logica[0] if schermo else 0,
            logica_alto=schermo.tela_logica[1] if schermo else 0,
            page="video")

    @app.route("/api/video", methods=["POST"])
    def api_video():
        """L'uscita, la risoluzione, la finestra: tutte cose da riavvio.

        La matrice e la superficie si creano una volta sola, all'avvio, e la
        misura della tela viene passata alle sorgenti li' e congelata. Non
        c'e' niente da applicare a caldo, ed e' la stessa ragione per cui la
        taratura del pannello riavvia il servizio.
        """
        conf = cfg["video"]
        scelta = (request.form.get("uscita") or "auto").strip().lower()
        conf["uscita"] = (scelta if scelta in ("auto", "pannello", "schermo")
                          else "auto")
        conf["risoluzione"] = (request.form.get("risoluzione") or "").strip()[:16]
        finestra = (request.form.get("finestra") or "auto").strip().lower()
        conf["finestra"] = finestra if finestra in ("auto", "si", "no") else "auto"
        modo = (request.form.get("modo") or "auto").strip().lower()
        # «fasce» era il nome nella 17.1: una configurazione salvata allora
        # continua a voler dire «dividi lo schermo», che e' quello che fa
        # «regioni» adesso.
        if modo == "fasce":
            modo = "regioni"
        conf["modo"] = modo if modo in ("auto", "regioni", "singola") else "auto"
        dmdconf.save()
        if request.form.get("restart") == "1":
            subprocess.Popen(["systemctl", "restart", "dmd"])
        return redirect(url_for("page_video"))

    @app.route("/api/video/filtro", methods=["POST"])
    def api_video_filtro():
        """Il filtro e la scala dei giochi, che valgono subito.

        Questi non toccano ne' la superficie ne' la misura della tela: sono
        numeri che il compositore legge mentre lavora, quindi si applicano
        senza riavviare. Il compositore pero' tiene la maschera in cache, e
        va avvisato.
        """
        conf = cfg["video"]
        if request.form.get("c_e_filtro") == "1":
            conf["filtro_dmd"] = request.form.get("filtro_dmd") == "on"
            netto = (request.form.get("testo_netto") or "auto").strip().lower()
            conf["testo_netto"] = (netto if netto in ("auto", "si", "no")
                                   else "auto")
            try:
                conf["finezza"] = max(1, int(request.form.get("finezza") or 1))
            except (TypeError, ValueError):
                conf["finezza"] = 1
            # Lo standby viaggia con il filtro perche' e' della stessa
            # natura: vale subito, non vuole un riavvio del servizio.
            conf["standby"] = request.form.get("standby") == "on"
        for chiave, basso, alto, predefinito in (
                ("filtro_punto", 10, 100, 80),
                ("filtro_bagliore", 0, 100, 25)):
            try:
                valore = max(basso, min(alto, int(
                    request.form.get(chiave, predefinito))))
            except (TypeError, ValueError):
                valore = predefinito
            conf[chiave] = valore / 100.0
        fondo = (request.form.get("filtro_fondo") or "").strip()
        if re.fullmatch(r"#[0-9a-fA-F]{6}", fondo or ""):
            conf["filtro_fondo"] = fondo.lower()
        scala = (request.form.get("scala_giochi") or "intera").strip().lower()
        conf["scala_giochi"] = scala if scala in ("intera", "pieno") else "intera"
        dmdconf.save()
        compositore = getattr(runtime.display, "compositore", None)
        if compositore is not None:
            compositore.filtro = conf["filtro_dmd"]
            compositore.a_colori = conf.get("filtro_a_colori", True)
            compositore.punto = conf["filtro_punto"]
            compositore.bagliore = conf["filtro_bagliore"]
            compositore.fondo = conf["filtro_fondo"]
            compositore.ridimensiona(compositore.schermo)
        aggiorna = getattr(runtime, "aggiorna_testo", None)
        if aggiorna is not None:
            aggiorna()
        runtime._ridisegna()
        return redirect(url_for("page_video"))

    @app.route("/api/update/check", methods=["POST"])
    def api_update_check():
        runtime.check_update()
        return redirect(url_for("page_updates"))

    @app.route("/api/update/settings", methods=["POST"])
    def api_update_settings():
        conf = cfg["ota"]
        conf["repo"] = request.form.get("repo", conf["repo"]).strip()
        conf["branch"] = request.form.get("branch", "main").strip() or "main"
        conf["auto_check"] = request.form.get("auto_check") == "on"
        conf["segnale"] = request.form.get("segnale") == "on"
        try:
            conf["check_interval_hours"] = max(1, min(720,
                int(request.form.get("check_interval_hours", 24))))
        except ValueError:
            conf["check_interval_hours"] = 24
        dmdconf.save()
        runtime.check_update()
        return redirect(url_for("page_updates"))

    @app.route("/api/update/install", methods=["POST"])
    def api_update_install():
        # Il tag di quello che la pagina sta promettendo, non la punta del
        # ramo: e' il senso del controllo sulle release.
        info = runtime.update_info or {}
        ota.dimentica_esito()
        ota.start_update(cfg, info.get("tag", ""))
        return redirect(url_for("page_updates"))

    @app.route("/api/audio", methods=["POST"])
    def api_audio():
        """Uscita e volume. Solo quelli: il resto dell'audio sta altrove."""
        conf = cfg["audio"]
        conf["enabled"] = request.form.get("enabled") == "on"
        conf["giochi"] = request.form.get("giochi") == "on"
        conf["doom"] = request.form.get("doom") == "on"
        device = request.form.get("device", "").strip()
        # Una scheda inventata non si scrive: finirebbe negli argomenti di un
        # processo lanciato da root, e per giunta non suonerebbe.
        if not device or device in [d["alsa"] for d in suoni.dispositivi()]:
            conf["device"] = device
        try:
            conf["volume"] = max(0.0, min(1.0,
                                          int(request.form.get("volume", 70)) / 100.0))
        except ValueError:
            conf["volume"] = 0.7
        try:
            conf["volume_giochi"] = max(0.0, min(
                1.0, int(request.form.get("volume_giochi", 90)) / 100.0))
        except ValueError:
            conf["volume_giochi"] = 0.9
        dmdconf.save()
        # Il volume dei giochi vale anche per la partita **in corso**: si
        # abbassa il cursore mentre si gioca, e deve abbassarsi subito.
        # Ognuno per la sua strada: il mixer per i giochi integrati, la pipe
        # dei tasti per Doom e il Game Boy.
        suoni.diffondi_volume_giochi(cfg, runtime)
        # Se l'uscita musicale e' accesa, shairport-sync deve seguire la
        # scheda scelta qui. Senza questa riga la cambiavi in Impostazioni e
        # la musica continuava a uscire da quella di prima, in silenzio e
        # senza un errore da leggere.
        try:
            cassa.riconcilia(suoni.uscita(cfg))
        except Exception as exc:
            print("[cassa] uscita musicale non riallineata: %s" % exc)
        return redirect(url_for("page_settings"))

    @app.route("/api/audio/prova", methods=["POST"])
    def api_audio_prova():
        """Suona un effetto per capire se l'audio esce davvero.

        `forza`: la prova serve proprio a decidere se accendere l'audio, e
        pretendere che sia gia' acceso renderebbe il pulsante inutile nel
        solo momento in cui serve.
        """
        percorso = suoni.effetto("livello")
        # Volume impostato, non quello in vigore: di notte quello in vigore e'
        # zero, e un pulsante di prova che suona il silenzio non prova niente
        # — anzi, fa credere che la scheda sia rotta.
        partito, motivo = suoni.riproduci(cfg, percorso, forza=True,
                                          vol=suoni.volume_impostato(cfg))
        if not partito:
            chiave = "audio.failed"
        elif not suoni.acceso(cfg):
            # Il tono si e' sentito, ma l'interruttore generale e' spento:
            # avvisi e giochi resteranno muti. Dire solo "suono inviato"
            # sarebbe vero e fuorviante insieme — si prova, funziona, e si
            # conclude che l'audio e' a posto.
            chiave = "audio.tested.off"
        else:
            chiave = "audio.tested"
        return redirect(url_for("page_settings", result=i18n.translate(
            chiave, current_language(), error=motivo)))

    @app.route("/api/audio/servizio", methods=["POST"])
    def api_audio_servizio():
        """Il file di avviso di un servizio. Scrive una chiave sola."""
        chiave = request.form.get("key", "")
        if chiave not in suoni.SERVIZI_CON_SUONO:
            return redirect(url_for("page_services"))
        scelto = request.form.get("file", "").strip()
        noti = [v["nome"] for v in suoni.file_disponibili(cfg)]
        servizi = cfg["audio"].setdefault("servizi", {})
        if not scelto:
            servizi.pop(chiave, None)
        elif scelto in noti:
            servizi[chiave] = scelto
        dmdconf.save()
        if request.form.get("prova") == "1":
            percorso = suoni.percorso_servizio(cfg, chiave)
            if percorso:
                suoni.riproduci(cfg, percorso, forza=True,
                                vol=suoni.volume_impostato(cfg))
        return redirect(url_for("page_services"))

    @app.route("/api/restart", methods=["POST"])
    def api_restart():
        subprocess.Popen(["systemctl", "restart", "dmd"])
        return redirect(url_for("page_settings"))

    # ------------------------------------------------------------ rolling banner

    @app.route("/api/banner", methods=["POST"])
    def api_banner():
        banner = cfg["banner"]
        items = []
        for index in range(SLOTS):
            def field(name, default=""):
                return request.form.get("%s_%d" % (name, index), default)
            items.append({
                "text": field("text"),
                "color": field("color", "#ff8c1a"),
                "size": field("size", "medium"),
                "speed": field("speed", 60),
                # Una casella spuntata arriva come "on"; una non spuntata
                # non arriva affatto, per questo si guarda la presenza.
                "blink": request.form.get("blink_%d" % index) == "on",
                "enabled": request.form.get("enabled_%d" % index) == "on",
            })
        # La normalizzazione e' la stessa del caricamento: un valore fuori
        # scala torna nei limiti invece di essere rifiutato.
        banner["items"] = normalize_list(items)

        for key, low, high, default in (("min_interval", 3, 3600, 30),
                                        ("max_interval", 3, 3600, 60),
                                        ("fps", 10, 60, 30)):
            try:
                banner[key] = max(low, min(high, int(request.form.get(key, default))))
            except ValueError:
                banner[key] = default
        if banner["max_interval"] < banner["min_interval"]:
            banner["max_interval"] = banner["min_interval"]
        banner["shuffle"] = request.form.get("shuffle") == "on"

        dmdconf.save()
        return redirect(url_for("page_banner"))

    @app.route("/api/banner/preview", methods=["POST"])
    def api_banner_preview():
        runtime.banner.trigger_now()
        return redirect(url_for("page_banner"))

    # ------------------------------------------------------------- now playing

    @app.route("/api/mqtt", methods=["POST"])
    def api_mqtt():
        """Il broker e Home Assistant. Il modulo sta nella pagina **Rete**.

        I due topic della musica -- shairport ed esterno -- non si toccano da
        qui: hanno il loro modulo nella pagina Musica e la loro rotta. E'
        l'unico modo perche' due moduli su due pagine diverse possano
        scrivere nella stessa sezione di configurazione senza cancellarsi a
        vicenda: un campo assente da una richiesta varrebbe il suo valore
        predefinito, e salvare il broker azzererebbe in silenzio il topic di
        shairport.
        """
        conf = cfg["mqtt"]
        conf["enabled"] = request.form.get("enabled") == "on"
        conf["discovery"] = request.form.get("discovery") == "on"
        for key, default in (("host", "127.0.0.1"), ("username", ""),
                             ("password", ""), ("client_id", "dmd"),
                             ("base_topic", "dmd"),
                             ("discovery_prefix", "homeassistant"),
                             ("node_id", "dmd"),
                             ("device_name", "kWGillo DMD Server")):
            conf[key] = request.form.get(key, default).strip()
        try:
            conf["port"] = max(1, min(65535, int(request.form.get("port", 1883))))
        except ValueError:
            conf["port"] = 1883
        # Un topic di base vuoto produrrebbe percorsi che iniziano con "/":
        # meglio riportarlo al valore predefinito che pubblicare a vuoto.
        conf["base_topic"] = conf["base_topic"] or "dmd"
        dmdconf.save()
        runtime.reconnect_mqtt()
        return redirect(url_for("page_rete"))

    @app.route("/api/mqtt/musica", methods=["POST"])
    def api_mqtt_musica():
        """I due topic da cui arriva il brano in ascolto, e basta.

        Non riconnette il broker: cambiare un topic vuol dire iscriversi
        altrove, non rifare la connessione.
        """
        conf = cfg["mqtt"]
        for key, default in (("shairport_topic", "shairport"),
                             ("external_topic", "")):
            conf[key] = request.form.get(key, conf.get(key, default)).strip()
        dmdconf.save()
        runtime.reconnect_mqtt()
        return redirect(url_for("page_nowplaying"))

    @app.route("/api/hass/announce", methods=["POST"])
    def api_hass_announce():
        # Via d'uscita manuale. Normalmente non serve: le dichiarazioni sono
        # ritenute dal broker e Home Assistant, quando riparte, annuncia la
        # propria presenza e il DMD si ridichiara da solo.
        ok = runtime.hass.reannounce()
        return _hass_result("nowplaying.hass.announced" if ok
                            else "nowplaying.hass.disabled")

    @app.route("/api/hass/remove", methods=["POST"])
    def api_hass_remove():
        runtime.hass.remove()
        return _hass_result("nowplaying.hass.removed")

    def _hass_result(key):
        # Su Rete, dove ora sta il modulo di Home Assistant.
        return redirect(url_for("page_rete", result=i18n.translate(
            key, current_language())))

    @app.route("/api/nowplaying", methods=["POST"])
    def api_nowplaying():
        conf = cfg["nowplaying"]
        for key in ("title_color", "artist_color", "album_color", "bar_color"):
            conf[key] = request.form.get(key, conf[key]).strip()
        try:
            conf["hold_seconds"] = max(5, min(3600,
                int(request.form.get("hold_seconds", 90))))
        except ValueError:
            conf["hold_seconds"] = 90
        conf["safe_colors"] = request.form.get("safe_colors") == "on"
        conf["artwork"] = request.form.get("artwork") == "on"
        conf["artwork_base"] = (request.form.get("artwork_base") or "").strip()

        def numero(nome, predefinito, minimo, massimo):
            try:
                return max(minimo, min(massimo,
                                       int(request.form.get(nome, predefinito))))
            except (TypeError, ValueError):
                return predefinito

        # Zero e' un valore valido e vuol dire "colore pieno": non si puo'
        # limitare dal basso a 2, o si perderebbe la scelta di non ridurre.
        livelli = numero("artwork_livelli", 4, 0, 6)
        conf["artwork_livelli"] = livelli if livelli == 0 else max(2, livelli)
        modo = (request.form.get("modo") or "sempre").strip().lower()
        conf["modo"] = "rotazione" if modo.startswith("rot") else "sempre"
        conf["ogni_n_media"] = numero("ogni_n_media", 5, 1, 100)
        conf["durata_turno"] = numero("durata_turno", 20, 5, 300)
        dmdconf.save()
        runtime.player.invalidate()
        return redirect(url_for("page_nowplaying"))

    @app.route("/api/nowplaying/cassa", methods=["POST"])
    def api_nowplaying_cassa():
        """L'uscita musicale: la musica AirPlay esce dalla scheda audio.

        Modulo per conto suo, come il pulsante della telecamera nella 5.0.2 e
        il profilo del pannello nella 4.8.5: `api_nowplaying` riscrive tutti i
        campi che riceve, e una spunta dentro quel modulo avrebbe azzerato i
        colori del player al primo salvataggio.

        Qui non si scrive niente in `config.json`: lo stato vero e' la
        configurazione di shairport-sync, e tenerne una copia da questa parte
        vorrebbe dire avere due verita' che prima o poi divergono.
        """
        acceso = request.form.get("cassa") == "on"
        ok, motivo = cassa.imposta(suoni.uscita(cfg), acceso)
        if ok and acceso:
            # Se si è dovuto ripiegare sul convertitore lo si dice: è un
            # compromesso, e un compromesso taciuto è una sorpresa rimandata.
            chiave = ("cassa.on.convertitore"
                      if cassa.uscita_attuale().startswith("plug")
                      else "cassa.on")
        elif ok:
            chiave = "cassa.off"
        else:
            chiave = "cassa.failed"
        return redirect(url_for("page_nowplaying", result=i18n.translate(
            chiave, current_language(), error=motivo)))

    @app.route("/api/nowplaying/metadati", methods=["POST"])
    def api_nowplaying_metadati():
        """(Ri)attiva la pipe dei metadati e riapre il lettore.

        Normalmente non serve premerlo: il DMD la attiva da solo all'avvio se
        manca. Esiste per quando qualcuno ha rimesso mano a
        /etc/shairport-sync.conf, o per rimettere in moto le cose senza
        riavviare il servizio intero.
        """
        percorso = (runtime.metadati.percorso() if runtime.metadati
                    else cassa.PIPE)
        ok, motivo = cassa.abilita_metadati(percorso)
        if ok and runtime.metadati is not None:
            # Il lettore va riaperto: il riavvio di shairport-sync ricrea la
            # FIFO, e il descrittore che avevamo in mano guarda un file che
            # non esiste piu'.
            try:
                runtime.metadati.stop()
                runtime.metadati.start()
            except Exception as exc:
                print("[metadati] lettore non riaperto: %s" % exc)
        return redirect(url_for("page_nowplaying", result=i18n.translate(
            "metadati.on" if ok else "metadati.failed",
            current_language(), error=motivo, percorso=percorso)))

    @app.route("/api/nowplaying/test", methods=["POST"])
    def api_nowplaying_test():
        # Un brano finto con una durata plausibile e una scadenza breve: si
        # vede subito com'e' fatto il player, senza dover far partire musica.
        runtime.nowplaying.update(
            "external", title="Bohemian Rhapsody", artist="Queen",
            album="A Night at the Opera", duration=355.0, position=167.0,
            playing=True, active=True, client="test", expires=60)
        runtime.player.invalidate()
        return redirect(url_for("page_nowplaying"))

    # ------------------------------------------------------------------ spotify

    @app.route("/api/spotify", methods=["POST"])
    def api_spotify():
        conf = cfg["spotify"]
        conf["enabled"] = request.form.get("enabled") == "on"
        conf["client_id"] = request.form.get("client_id", "").strip()
        conf["redirect_uri"] = (request.form.get("redirect_uri", "").strip()
                                or spotifyapi.DEFAULT_REDIRECT)
        try:
            conf["poll_interval"] = max(3, min(300,
                int(request.form.get("poll_interval", 8))))
        except ValueError:
            conf["poll_interval"] = 8
        dmdconf.save()
        runtime.spotify.poll_now()
        return redirect(url_for("page_nowplaying"))

    @app.route("/api/spotify/authorize", methods=["POST"])
    def api_spotify_authorize():
        lang = current_language()
        try:
            target = spotifyapi.authorize_url(cfg)
        except ValueError as exc:
            return redirect(url_for("page_nowplaying", result=i18n.translate(
                "nowplaying.spotify.failed", lang, error=str(exc))))
        return redirect(url_for("page_nowplaying", authorize=target))

    @app.route("/api/spotify/complete", methods=["POST"])
    def api_spotify_complete():
        return _spotify_exchange(request.form.get("pasted", ""))

    @app.route("/api/spotify/callback")
    def api_spotify_callback():
        # Raggiungibile solo se qualcuno riesce davvero ad arrivare qui; il
        # percorso normale resta l'indirizzo incollato a mano.
        if request.args.get("error"):
            return _spotify_result("nowplaying.spotify.failed",
                                   error=request.args["error"])
        return _spotify_exchange(request.url)

    def _spotify_exchange(pasted):
        try:
            spotifyapi.complete(cfg, pasted)
        except Exception as exc:
            return _spotify_result("nowplaying.spotify.failed", error=str(exc))
        runtime.spotify.poll_now()
        return _spotify_result("nowplaying.spotify.ok")

    @app.route("/api/spotify/disconnect", methods=["POST"])
    def api_spotify_disconnect():
        spotifyapi.disconnect()
        runtime.nowplaying.clear("spotify")
        return _spotify_result("nowplaying.spotify.gone")

    def _spotify_result(key, **values):
        return redirect(url_for("page_nowplaying", result=i18n.translate(
            key, current_language(), **values)))

    # ------------------------------------------------------- libreria del pannello

    @app.route("/api/library/check", methods=["POST"])
    def api_library_check():
        runtime.check_library()
        return redirect(url_for("page_updates"))

    # ------------------------------------------------------------ configurazione

    @app.route("/api/config/export")
    def api_config_export():
        keep = request.args.get("position") == "1"
        data = dmdconf.snapshot(include_position=keep)
        body = json.dumps(data, indent=2, ensure_ascii=False)
        name = "dmd-config-%s-%s-%s.json" % (
            socket.gethostname(), __version__, time.strftime("%Y%m%d"))
        response = app.response_class(body, mimetype="application/json")
        response.headers["Content-Disposition"] = 'attachment; filename="%s"' % name
        return response

    @app.route("/api/config/import", methods=["POST"])
    def api_config_import():
        lang = current_language()
        storage = request.files.get("file")
        if not storage or not storage.filename:
            return _config_result(lang, "settings.config.nofile")

        try:
            raw = json.loads(storage.read().decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return _config_result(lang, "settings.config.badjson")

        # Copia di sicurezza prima di sovrascrivere: se il file importato non
        # e' quello che l'utente credeva, deve poter tornare indietro.
        backup = ""
        try:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            backup = os.path.join(BACKUP_DIR, "config-%s.json"
                                  % time.strftime("%Y%m%d-%H%M%S"))
            with open(backup, "w") as handle:
                json.dump(dmdconf.get(), handle, indent=2)
        except OSError:
            backup = ""

        try:
            dmdconf.replace(raw)
        except (ValueError, RuntimeError) as exc:
            return _config_result(lang, "settings.config.rejected", error=str(exc))

        runtime.clock.invalidate()
        runtime._applied_brightness = None
        # Le impostazioni del pannello valgono solo alla creazione della
        # matrice: senza riavvio ne resterebbe applicata solo una parte.
        subprocess.Popen(["systemctl", "restart", "dmd"])
        return _config_result(lang, "settings.config.imported", backup=backup)

    def _config_result(lang, key, **values):
        return redirect(url_for("page_settings",
                                config_result=i18n.translate(key, lang, **values)))

    @app.route("/api/radar", methods=["POST"])
    def api_radar():
        radar = cfg["air_radar"]
        # Le coordinate non si leggono piu' da questo modulo: dalla 7.0 stanno
        # in Impostazioni, perche' le usano in tre. Qui resta il raggio, che e'
        # davvero una preferenza del radar.
        for key, low, high, default in (("radius_km", 0.5, 400.0, 3.0),):
            try:
                radar[key] = max(low, min(high, float(request.form.get(key, default)
                                                     .replace(",", "."))))
            except (ValueError, AttributeError):
                radar[key] = default
        for key, low, high, default in (("poll_interval", 15, 3600, 30),
                                        ("display_seconds", 2, 120, 10),
                                        ("cooldown", 30, 86400, 600),
                                        ("max_altitude_ft", 0, 60000, 0),
                                        ("page_seconds", 1, 30, 3),
                                        ("scroll_speed", 10, 200, 40),
                                        ("scroll_fps", 10, 60, 30)):
            try:
                radar[key] = max(low, min(high, int(request.form.get(key, default))))
            except ValueError:
                radar[key] = default
        provider = request.form.get("provider", "adsb.fi")
        radar["provider"] = provider if provider in dict(PROVIDER_LIST) else "adsb.fi"
        radar["log_route"] = request.form.get("log_route") == "on"
        chosen = request.form.getlist("fields")
        valid = [key for key, _ in FIELD_LIST]
        radar["fields"] = [k for k in valid if k in chosen]
        radar["log_enabled"] = request.form.get("log_enabled") == "on"
        radar["callsign_color"] = request.form.get("callsign_color", "#00d0ff")
        radar["info_color"] = request.form.get("info_color", "#ff8c1a")
        # Una casella lasciata vuota fa seguire alla rotta il colore dei
        # dettagli: e' il comportamento di prima, quando la rotta stava in
        # quella riga.
        radar["route_color"] = request.form.get("route_color", "").strip()
        # Come comportarsi quando i campi scelti non stanno su una riga.
        modo = request.form.get("overflow", "pages")
        radar["overflow"] = modo if modo in OVERFLOW_MODES else "pages"
        for campo, ammessi in (("unit_altitude", UNIT_KEYS["altitude"]),
                               ("unit_speed", UNIT_KEYS["speed"]),
                               ("unit_distance", UNIT_KEYS["distance"])):
            scelta = request.form.get(campo, "")
            radar[campo] = scelta if scelta in ammessi else ammessi[0]
        dmdconf.save()
        runtime.radar.poll_now()
        return redirect(url_for("page_radar"))

    _birthday_state = {"errors": []}

    def _birthday_errors(nuovi=None):
        """Errori dell'ultimo salvataggio, da mostrare una volta sola."""
        if nuovi is not None:
            _birthday_state["errors"] = nuovi
            return nuovi
        fuori = _birthday_state["errors"]
        _birthday_state["errors"] = []
        return fuori

    @app.route("/api/radar/lookup", methods=["POST"])
    def api_radar_lookup():
        kind = request.form.get("kind", "")
        if kind not in lookup.KINDS:
            return redirect(url_for("page_radar"))
        entries, errors = lookup.save(kind, request.form.get("text", ""))
        lang = current_language()
        if errors:
            messaggio = i18n.translate("lookup.saved.errors", lang,
                                       count=len(entries), errors=len(errors))
            # Le prime righe scartate viaggiano nella query string: sono
            # l'unica cosa che serve davvero per correggere.
            bad = "|".join("%d:%s" % (n, motivo) for n, motivo, _ in errors[:8])
            return redirect(url_for("page_radar", lookup_result=messaggio,
                                    lookup_bad=bad))
        return redirect(url_for("page_radar", lookup_result=i18n.translate(
            "lookup.saved", lang, count=len(entries))))

    @app.route("/api/radar/lookup/reload", methods=["POST"])
    def api_radar_lookup_reload():
        # Oltre a rileggere, si rifa' il confronto con il modello: senza,
        # chi ha appena corretto un file dalla condivisione dovrebbe
        # riavviare il servizio per vedersi arrivare le righe che mancano.
        lookup.ricontrolla()
        lookup.invalidate()
        lookup.scorda_catalogo()
        for kind in lookup.KINDS:
            lookup.load(kind, force=True)
        return redirect(url_for("page_radar", lookup_result=i18n.translate(
            "lookup.reloaded", current_language())))

    @app.route("/api/radar/lookup/add", methods=["POST"])
    def api_radar_lookup_add():
        lang = current_language()
        aggiunti = 0
        for kind in lookup.KINDS:
            codici = [item["code"] for item in lookup.unknown(kind)]
            aggiunti += lookup.append_missing(kind, codici)
        chiave = "lookup.added" if aggiunti else "lookup.added.none"
        if aggiunti:
            lookup.forget_unknown()
        return redirect(url_for("page_radar", lookup_result=i18n.translate(
            chiave, lang, count=aggiunti)))

    @app.route("/api/radar/lookup/forget", methods=["POST"])
    def api_radar_lookup_forget():
        lookup.forget_unknown()
        return redirect(url_for("page_radar"))

    @app.route("/api/radar/poll", methods=["POST"])
    def api_radar_poll():
        runtime.radar.poll_now()
        return redirect(url_for("page_radar"))

    @app.route("/api/radar/probe", methods=["POST"])
    def api_radar_probe():
        callsign = (request.form.get("callsign") or "").strip().upper()
        if not callsign:
            return redirect(url_for("page_radar"))
        radar = runtime.radar
        radar._route_cache.pop(callsign, None)
        dove = dmdconf.posizione(cfg) or (0.0, 0.0)
        radar.resolve_routes([{"flight": callsign,
                               "lat": dove[0], "lon": dove[1]}])
        route = radar._route_cache.get(callsign) or radar._lookup_route(callsign)
        result = ("rotta di %s: %s" % (callsign, route) if route
                  else "nessuna rotta disponibile per %s" % callsign)
        return redirect(url_for("page_radar", callsign=callsign, result=result))

    # ----------------------------------------------------------------- onair

    @app.route("/onair")
    def page_onair():
        sorgente = runtime.onair
        return render_template(
            "onair.html",
            conf=sorgente.conf(),
            in_onda=sorgente.in_onda(),
            stato=sorgente.status(current_language()),
            # Il nodo MQTT: senza, la pagina mostrerebbe «dmd» anche a chi
            # l'ha chiamato diversamente, cioe' un nome sbagliato scritto
            # con l'aria di essere giusto.
            nodo=runtime.hass.node(),
            page="onair")

    @app.route("/api/onair", methods=["POST"])
    def api_onair():
        from sources.onair import normalizza as _normalizza_onair
        conf = cfg.setdefault("onair", {})
        # Lo stato della diretta non si tocca da qui: questa pagina regola
        # **come** si vede, non **se** siamo in onda. Mescolare le due cose
        # vorrebbe dire far finire una registrazione salvando un colore.
        in_onda = bool(conf.get("in_onda"))
        conf["testo"] = request.form.get("testo", conf.get("testo", ""))
        for chiave in ("colore_sfondo", "colore_testo"):
            conf[chiave] = request.form.get(chiave, conf.get(chiave, ""))
        for chiave in ("ogni_n_media", "al_massimo_dopo", "secondi"):
            conf[chiave] = request.form.get(chiave, conf.get(chiave, 0))
        cfg["onair"] = _normalizza_onair(conf)
        cfg["onair"]["in_onda"] = in_onda
        dmdconf.save()
        return redirect(url_for("page_onair"))

    @app.route("/api/onair/diretta", methods=["POST"])
    def api_onair_diretta():
        """Accende o spegne la diretta a mano, senza passare da Home Assistant.

        Serve a due cose: provare il servizio prima di aver cablato qualunque
        sensore, e fermare una diretta rimasta accesa perche' l'automazione
        non ha parlato.
        """
        runtime.onair.imposta(request.form.get("in_onda") == "1")
        # Lo stato vero lo dice la sorgente, e Home Assistant deve vederlo
        # cambiare anche quando il comando arriva dalla pagina.
        try:
            runtime.hass.publish_state(force=True)
        except Exception:      # noqa: BLE001
            pass
        return redirect(url_for("page_onair"))

    # --------------------------------------------------------- status player

    # Il registro di scorta: serve quando la pagina gira senza la sorgente
    # accesa -- durante una prova, o con il servizio spento. Cosi' la pagina
    # si apre e si configura lo stesso, invece di dare errore proprio a chi
    # sta cercando di accendere il servizio.
    _registro_scorta = statusplayer.Registro()

    def _status_sorgente():
        return getattr(runtime, "status_player", None)

    def _status_registro():
        sorgente = _status_sorgente()
        return sorgente.registro if sorgente is not None else _registro_scorta

    def _status_vigile():
        sorgente = _status_sorgente()
        return sorgente.vigile if sorgente is not None else None

    def _status_minuti():
        try:
            return max(1, min(180, int(cfg["status_player"].get("minuti_vivo", 10))))
        except (TypeError, ValueError):
            return 10

    def _status_istruzioni():
        """Le tre righe da dare a un amico. Con il suo indirizzo dentro.

        Un'istruzione con scritto <indirizzo del pannello> e' un'istruzione
        che qualcuno copiera' cosi' com'e'. Qui l'indirizzo e il segreto
        sono quelli veri, e quello che resta da scrivere e' il nome.
        """
        conf = cfg["status_player"]
        indirizzo = "http://%s:%d" % (socket.gethostname(),
                                      int((cfg.get("web") or {}).get("port", 8080)))
        return "\n".join([
            "# Sulla Batocera, da SSH:",
            "mkdir -p /userdata/system/configs/emulationstation/scripts/game-start",
            "mkdir -p /userdata/system/configs/emulationstation/scripts/game-end",
            "curl -o /userdata/system/statusplayer.sh %s/static/statusplayer.sh" % indirizzo,
            "chmod +x /userdata/system/statusplayer.sh",
            "ln -sf /userdata/system/statusplayer.sh \\",
            "  /userdata/system/configs/emulationstation/scripts/game-start/statusplayer.sh",
            "ln -sf /userdata/system/statusplayer.sh \\",
            "  /userdata/system/configs/emulationstation/scripts/game-end/statusplayer.sh",
            "",
            "# E il file con i tre dati, sempre sulla Batocera:",
            "cat > /userdata/system/statusplayer.conf <<'FINE'",
            "PANNELLO=%s" % indirizzo,
            "TOKEN=%s" % (conf.get("token") or "<premi Genera qui sopra>"),
            "NOME=IL-SUO-NOME",
            "FINE",
            "batocera-save-overlay",
        ])

    # --------------------------------------------------------------- energia

    def _energia_lettore():
        return getattr(runtime, "energia", None)

    @app.route("/energia")
    def page_energia():
        """La pagina Energia: il modo, le soglie del modo, e cosa sta arrivando.

        Le soglie dei due modi stanno **tutte** nella pagina, e il browser
        mostra solo quelle del modo scelto. Non si cancellano passando da uno
        all'altro: chi prova la batteria e torna alla potenza ritrova i suoi
        watt dove li aveva lasciati.
        """
        lettore = _energia_lettore()
        try:
            dati = lettore.riepilogo() if lettore is not None else None
        except Exception as exc:                  # noqa: BLE001
            print("[energia] riepilogo non calcolato: %s" % exc)
            dati = None
        from sources.clock import ClockSource
        conf = cfg["energia"]
        return render_template(
            "energia.html", cfg=cfg, conf=conf, dati=dati,
            modi=energia.MODI,
            attivo=bool(cfg["services"].get("energia")),
            fusi_massimi=ClockSource.MONDO_CON_ENERGIA,
            esito=request.args.get("esito", ""),
            page="energia")

    @app.route("/api/energia", methods=["POST"])
    def api_energia():
        conf = cfg["energia"]
        modo = (request.form.get("modo") or "").strip().lower()
        conf["modo"] = modo if modo in energia.MODI else energia.MODO_PREDEFINITO
        conf["topic"] = ((request.form.get("topic") or "").strip()
                         or "dmd/energia")[:120]
        conf["etichetta"] = (request.form.get("etichetta") or "").strip()[:12]
        conf["unita"] = (request.form.get("unita") or "").strip()[:6]
        try:
            conf["decimali"] = max(0, min(3, int(request.form.get("decimali", 0))))
        except (TypeError, ValueError):
            conf["decimali"] = 0
        try:
            conf["scade_minuti"] = max(0, min(1440, int(
                request.form.get("scade_minuti", 5))))
        except (TypeError, ValueError):
            conf["scade_minuti"] = 5
        # Le soglie: una casella vuota resta vuota, cioe' spenta. Scrivere zero
        # al posto di «niente» accenderebbe un allarme che nessuno ha chiesto,
        # ed e' il genere di aiuto che fa lampeggiare un pannello di notte.
        potenza = conf.setdefault("potenza", {})
        for chiave in ("giallo", "rosso", "massima"):
            potenza[chiave] = energia.soglia(request.form.get("pot_%s" % chiave))
        # Le quattro caselle della 16.0 non esistono piu': si tolgono alla
        # prima scrittura, invece di restare nel file a far compagnia.
        for morta in ("minima", "preallarme_basso", "preallarme_alto"):
            potenza.pop(morta, None)
        batteria = conf.setdefault("batteria", {})
        for chiave in ("gialla", "rossa", "lampeggio"):
            valore = energia.soglia(request.form.get("bat_%s" % chiave))
            if valore is not None:
                valore = max(0.0, min(100.0, valore))
            batteria[chiave] = valore
        colori = conf.setdefault("colori", {})
        for chiave, predefinito in (("verde", energia.VERDE),
                                    ("giallo", energia.GIALLO),
                                    ("rosso", energia.ROSSO)):
            colori[chiave] = (request.form.get("colore_%s" % chiave)
                              or predefinito).strip()
        dmdconf.save()
        runtime.clock.invalidate()
        return redirect(url_for("page_energia"))

    @app.route("/api/energia/prova", methods=["POST"])
    def api_energia_prova():
        """Mette un valore finto, per vedere il pannello senza Home Assistant.

        Serve davvero: fra «ho scritto le soglie» e «il numero lampeggia come
        volevo» c'e' di mezzo un'automazione che magari non c'e' ancora, e
        provare le soglie aspettando che la batteria scenda al 10% e' un'altra
        cosa che chiedere al pannello di farlo vedere adesso.
        """
        lettore = _energia_lettore()
        if lettore is None:                       # pragma: no cover - difensivo
            return redirect(url_for("page_energia", esito="niente"))
        grezzo = (request.form.get("valore") or "").strip()
        if not grezzo:
            lettore.dimentica()
            runtime.clock.invalidate()
            return redirect(url_for("page_energia", esito="dimenticato"))
        fatto = lettore.aggiorna(grezzo)
        runtime.clock.invalidate()
        return redirect(url_for("page_energia",
                                esito="provato" if fatto else "illeggibile"))

    @app.route("/statusplayer")
    def page_statusplayer():
        sorgente = _status_sorgente()
        registro = _status_registro()
        conf = cfg["status_player"]
        vivi = []
        for voce in registro.in_gioco(_status_minuti()):
            voce["punti_testo"] = ("{:,}".format(voce["punti"]).replace(",", ".")
                                   if voce["punti"] else "\u2014")
            voce["quando_testo"] = time.strftime("%H:%M:%S",
                                                 time.localtime(voce["quando"]))
            vivi.append(voce)
        return render_template(
            "statusplayer.html", cfg=cfg, conf=conf, in_gioco=vivi,
            amici=(conf.get("amici") or []),
            massimo=statusplayer.MAX_AMICI,
            ha_chiave=bool((conf.get("chiave_ra") or "").strip()),
            errore=registro.errore,
            istruzioni=_status_istruzioni(),
            esito=request.args.get("esito", ""),
            stato=(sorgente.status(current_language()) if sorgente is not None
                   else i18n.translate("status.disabled", current_language())),
            page="statusplayer")

    def _status_torna(esito=""):
        return redirect(url_for("page_statusplayer", esito=esito))

    @app.route("/api/status/ra", methods=["POST"])
    def api_status_ra():
        conf = cfg["status_player"]
        conf["utente_ra"] = (request.form.get("utente_ra") or "").strip()[:32]
        # Una chiave vuota **non** cancella quella salvata: la casella si
        # presenta sempre vuota, perche' una credenziale non si rimanda al
        # browser, e chi salva l'intervallo non deve riscrivere la chiave.
        nuova = (request.form.get("chiave_ra") or "").strip()
        if nuova:
            conf["chiave_ra"] = nuova[:64]
        conf["intervallo"] = _limite(request.form.get("intervallo"),
                                     conf.get("intervallo", 120), 30, 3600,
                                     intero=True)
        conf["minuti_vivo"] = _limite(request.form.get("minuti_vivo"),
                                      conf.get("minuti_vivo", 10), 1, 180,
                                      intero=True)
        dmdconf.save()
        vigile = _status_vigile()
        if vigile is not None:
            vigile.adesso()
        return _status_torna()

    @app.route("/api/status/amici", methods=["POST"])
    def api_status_amici():
        conf = cfg["status_player"]
        amici = []
        for indice in range(statusplayer.MAX_AMICI):
            nome = (request.form.get("nome_%d" % indice) or "").strip()[:20]
            nick = (request.form.get("ra_%d" % indice) or "").strip()[:32]
            if not nome and not nick:
                continue
            # Un nickname che non puo' esistere non si salva: finirebbe in una
            # query string, e il giro fallirebbe ogni due minuti per sempre.
            if nick and not statusplayer.nick_valido(nick):
                continue
            amici.append({"nome": (nome or nick).upper(), "ra": nick})
        conf["amici"] = amici
        dmdconf.save()
        vigile = _status_vigile()
        if vigile is not None:
            vigile.adesso()
        return _status_torna()

    @app.route("/api/status/pannello", methods=["POST"])
    def api_status_pannello():
        conf = cfg["status_player"]
        conf["notifica"] = request.form.get("notifica") == "on"
        conf["giro"] = request.form.get("giro") == "on"
        conf["durata_notifica"] = _limite(request.form.get("durata_notifica"),
                                          conf.get("durata_notifica", 8), 3, 30,
                                          intero=True)
        conf["durata_schermata"] = _limite(request.form.get("durata_schermata"),
                                           conf.get("durata_schermata", 7), 3, 30,
                                           intero=True)
        conf["intervallo_giro"] = _limite(request.form.get("intervallo_giro"),
                                          conf.get("intervallo_giro", 300), 30, 7200,
                                          intero=True)
        dmdconf.save()
        return _status_torna()

    @app.route("/api/status/token", methods=["POST"])
    def api_status_token():
        conf = cfg["status_player"]
        if request.form.get("genera"):
            conf["token"] = secrets.token_urlsafe(18)
        else:
            conf["token"] = (request.form.get("token") or "").strip()[:64]
        dmdconf.save()
        return _status_torna()

    @app.route("/api/status/prova", methods=["POST"])
    def api_status_prova():
        lang = current_language()
        vigile = _status_vigile()
        if vigile is None:
            vigile = statusplayer.Vigile(cfg, _status_registro())
        if not vigile.api().pronto():
            return _status_torna(i18n.translate("player.prova.chiave", lang))
        try:
            quanti = vigile.giro()
        except Exception as exc:                        # pragma: no cover
            return _status_torna(i18n.translate("player.prova.errore", lang,
                                                error=str(exc)[:80]))
        registro = _status_registro()
        if registro.errore:
            return _status_torna(i18n.translate("player.prova.errore", lang,
                                                error=registro.errore))
        return _status_torna(i18n.translate("player.prova.ok", lang, count=quanti))

    @app.route("/api/status/svuota", methods=["POST"])
    def api_status_svuota():
        _status_registro().dimentica()
        return _status_torna()

    @app.route("/api/status/evento", methods=["POST"])
    def api_status_evento():
        """L'agente su Batocera che dice cosa e' partito. O cosa e' finito.

        Senza segreto configurato non si accetta niente: un indirizzo che
        prende qualunque messaggio e' un cartello «scrivi qui» per chiunque
        sia sulla rete di casa. Il confronto e' a tempo costante, perche' un
        confronto normale su una stringa segreta si puo' misurare.
        """
        conf = cfg["status_player"]
        atteso = (conf.get("token") or "").strip()
        dato = (request.form.get("token") or "").strip()
        if not atteso or not hmac.compare_digest(atteso, dato):
            return plain("no"), 403
        nome = (request.form.get("nome") or "").strip()
        if not nome:
            return plain("chi?"), 400
        evento = "fine" if (request.form.get("evento") or "").strip() in (
            "fine", "end", "game-end", "stop") else "inizio"
        _status_registro().da_agente(
            nome, evento,
            sistema=(request.form.get("sistema") or "").strip(),
            gioco=(request.form.get("gioco") or "").strip())
        return plain("ok")

    # ------------------------------------------------------------- satelliti

    @app.route("/satelliti")
    def page_satelliti():
        sorgente = runtime.satelliti
        conf = cfg["satelliti"]
        lat, lon = sorgente._coordinate()
        prossimi = []
        for p in sorgente._passaggi[:12]:
            motivo = ""
            if not p.get("visibile") and lat is not None:
                alto = satelliti.elevazione_sole(p["culmine"], lat, lon)
                # Perche' non si vede: quasi sempre perche' c'e' ancora luce.
                # Dirlo evita la domanda "e allora perche' non me l'ha detto?".
                motivo = (i18n.translate("satelliti.why.sun",
                                         current_language(),
                                         sun=int(round(alto)))
                          if alto > satelliti.BUIO_GRADI
                          else i18n.translate("satelliti.why.shadow",
                                              current_language()))
            spegnimento = p.get("spegnimento")
            prossimi.append({
                "nome": p.get("breve", p["nome"]),
                "sorge": p["sorge"].astimezone().strftime("%a %d %H:%M:%S"),
                "durata": "%.1f" % p["durata_min"],
                "elevazione": int(round(p["elevazione_massima"])),
                "da": _bussola_web(p["azimut_sorge"]),
                "a": _bussola_web(p["azimut_tramonta"]),
                "visibile": bool(p.get("visibile")),
                "motivo": motivo,
                "spegnimento": (spegnimento.astimezone().strftime("%H:%M:%S")
                                if spegnimento else ""),
            })
        tle = []
        for chiave in (conf.get("gruppi") or []):
            eta = satelliti.eta_dati(chiave, conf.get("cartella_tle", ""))
            tle.append({
                "gruppo": chiave,
                "oggetti": len(satelliti.carica(chiave,
                                                conf.get("cartella_tle", ""))),
                "eta": ("%.1f h" % eta) if eta is not None else "",
            })
        return render_template(
            "satelliti.html", cfg=cfg, conf=conf, prossimi=prossimi, tle=tle,
            gruppi=sorted(satelliti.GRUPPI.items()),
            registro=sorgente.info_registro(),
            disponibile=satelliti.DISPONIBILE,
            coordinate=lat is not None,
            stato=sorgente.status(current_language()),
            page="satelliti")

    @app.route("/api/satelliti", methods=["POST"])
    def api_satelliti():
        conf = cfg["satelliti"]
        conf["elevazione_minima"] = _limite(
            request.form.get("elevazione_minima"),
            conf["elevazione_minima"], 0.0, 80.0)
        conf["preavviso_minuti"] = _limite(
            request.form.get("preavviso_minuti"),
            conf["preavviso_minuti"], 1, 60, intero=True)
        conf["cadenza_minuti"] = _limite(
            request.form.get("cadenza_minuti"),
            conf["cadenza_minuti"], 1, 30, intero=True)
        scelti = [k for k in satelliti.GRUPPI
                  if request.form.get("gruppo_%s" % k) == "on"]
        # Mai lasciare l'elenco vuoto: un servizio acceso che non guarda niente
        # sembra rotto, e non lo e'.
        conf["gruppi"] = scelti or list(satelliti.GRUPPI_PREDEFINITI)
        conf["mostra_non_visibili"] = request.form.get("mostra_non_visibili") == "on"
        conf["tutti_gli_oggetti"] = request.form.get("tutti_gli_oggetti") == "on"
        # Da -18 (notte astronomica piena) a 90 (mai chiuso). Il limite basso
        # non e' zero: chi vuole il buio vero deve poterlo chiedere, anche se
        # cosi' perde gli avvisi della prima sera.
        conf["sole_massimo"] = _limite(
            request.form.get("sole_massimo"),
            conf.get("sole_massimo", 3.0), -18.0, 90.0)
        dmdconf.save()
        # I passaggi dipendono da questi numeri: ricalcolarli subito evita che
        # la pagina mostri l'elenco vecchio accanto ai valori nuovi.
        runtime.satelliti.ricalcola()
        return redirect(url_for("page_satelliti"))

    @app.route("/api/satelliti/log/toggle", methods=["POST"])
    def api_satelliti_log_toggle():
        cfg["satelliti"]["log_enabled"] = request.form.get("log_enabled") == "on"
        dmdconf.save()
        return redirect(url_for("page_satelliti"))

    @app.route("/api/satelliti/log")
    def api_satelliti_log():
        info = runtime.satelliti.info_registro()
        if not info["rows"]:
            return plain("Nessun passaggio registrato.")
        return send_file(info["path"], as_attachment=True,
                         download_name="satelliti.csv", mimetype="text/csv")

    @app.route("/api/satelliti/log/clear", methods=["POST"])
    def api_satelliti_log_clear():
        runtime.satelliti.svuota_registro()
        return redirect(url_for("page_satelliti"))

    @app.route("/api/radar/log")
    def api_radar_log():
        info = runtime.radar.log_info()
        if not info["exists"]:
            return plain("Nessun volo registrato.")
        return send_file(info["path"], as_attachment=True,
                         download_name="voli.csv", mimetype="text/csv")

    @app.route("/api/radar/log/clear", methods=["POST"])
    def api_radar_log_clear():
        runtime.radar.clear_log()
        return redirect(url_for("page_radar"))

    @app.route("/api/time", methods=["POST"])
    def api_time():
        cfg["time"]["ntp_server"] = request.form.get("ntp_server", "pool.ntp.org").strip()
        cfg["time"]["timezone"] = request.form.get("timezone", "Europe/Rome")
        cfg["time"]["dst_auto"] = request.form.get("dst_auto") == "on"
        try:
            cfg["time"]["utc_offset"] = int(request.form.get("utc_offset", 1))
        except ValueError:
            cfg["time"]["utc_offset"] = 1
        dmdconf.save()
        apply_timezone(cfg)
        apply_ntp(cfg)
        runtime.clock.invalidate()
        # Il riquadro vive nella pagina Orologio: si torna li'.
        return redirect(url_for("page_clock"))

    @app.route("/api/service", methods=["POST"])
    def api_service():
        key = request.form.get("key")
        if key in cfg["services"]:
            cfg["services"][key] = request.form.get("value") == "1"
            dmdconf.save()
            runtime.arbiter.apply_services()
        return redirect(url_for("page_services"))

    @app.route("/api/mqtt/toggle", methods=["POST"])
    def api_mqtt_toggle():
        """Accende o spegne il collegamento al broker, senza toccare altro.

        E' l'unico interruttore della pagina Servizi che non e' un servizio:
        non decide cosa va sul pannello, decide se il DMD parla con il resto
        della casa. Sta li' perche' e' li' che lo si cerca quando Home
        Assistant dice cose che non tornano — l'alternativa era in fondo alla
        pagina Now Playing, dentro un modulo di undici campi.

        Il resto delle impostazioni MQTT resta dov'e': questo pulsante non ne
        riscrive nessuna, per non trasformare un clic di prova in una perdita
        di indirizzo e credenziali.
        """
        acceso = request.form.get("value") == "1"
        if bool(cfg["mqtt"].get("enabled")) != acceso:
            cfg["mqtt"]["enabled"] = acceso
            dmdconf.save()
            # Spegnendo, `stop()` pubblica il "offline" ritenuto: e' cio' che
            # in Home Assistant fa comparire "non disponibile" invece di
            # lasciare le entita' congelate sull'ultimo valore.
            runtime.reconnect_mqtt()
        return redirect(url_for("page_services"))

    @app.route("/api/force", methods=["POST"])
    def api_force():
        cfg["arbiter"]["force_source"] = request.form.get("source", "auto")
        dmdconf.save()
        return redirect(url_for("page_services"))

    @app.route("/api/status")
    def api_status():
        current = runtime.arbiter.current
        lang = current_language()
        # Lo stato e' una fotografia, non un comando: una voce che manca non
        # deve far cadere la risposta intera. E' la lezione della 1.7.1
        # applicata a un campo alla volta.
        stato_gestione = getattr(runtime, "manager_state", None)
        return jsonify(
            version=__version__,
            current=current.name if current else None,
            brightness=cfg["display"]["brightness"],
            sleeping=runtime.sleeping,
            night=runtime.night,
            zedmd=runtime.zedmd.status(lang),
            media=runtime.media.status(lang),
            banner=runtime.banner.status(lang),
            radar=runtime.radar.status(lang),
            nowplaying=runtime.nowplaying.snapshot(),
            manager=stato_gestione() if stato_gestione else {"on": False},
            doom=(runtime.doom_state()
                  if getattr(runtime, "doom_state", None) else {"enabled": False}),
            mqtt=runtime.mqtt.status(),
            # Quante immagini sono davvero finite sul pannello e quante sono
            # state riconosciute uguali alla precedente. Serve durante la
            # taratura: e' la misura di quanto traffico di memoria stiamo
            # generando noi, che e' la parte di disturbo su cui abbiamo
            # potere.
            frame={"mostrati": getattr(runtime, "frame_mostrati", 0),
                   "saltati": getattr(runtime, "frame_saltati", 0)},
            time=time.strftime("%H:%M:%S"),
            update=runtime.update_info,
        )

    return app
