"""Versione del DMD Controller.

Storico:
  1.0  Prima versione: ricevitore ZeDMD-WiFi, orologio, web UI.
  1.1  Colori di ora e data separati, formato 12/24h, lingua dei giorni,
       Media Player separato dall'orologio con foto e video a rotazione,
       Night mode e Sleep mode, condivisione SMB e upload da web.
  1.1.1 update.sh: installa ffmpeg e samba in modo indipendente.
  1.2  Regolazioni fini del driver S-PWM dalla web UI, per eliminare i lampi
       orizzontali; riavvio del servizio dall'interfaccia.
  1.3  Air Radar: informazioni degli aerei in transito entro un raggio da una
       coordinata GPS, tramite le API pubbliche ADS-B della comunita'.
  1.3.1 Nessuna coordinata preimpostata: la posizione resta solo nella
        configurazione locale, mai nel codice distribuito.
  1.4  Air Radar: scelta dei parametri di volo da mostrare e registro CSV dei
       passaggi, scaricabile dalla web UI.
  1.5  Aggiornamento via rete dal repository GitHub, con verifica preventiva
       dell'archivio e ripristino automatico se il servizio non riparte.
  1.5.1 Air Radar: la rotta veniva cercata solo se era attiva una seconda
        casella, ora rimossa; ricerca su hexdb.io piu' robusta.
  1.5.2 Le rotte arrivano dal servizio routeset di adsb.lol, in blocco e con
        codici IATA; prova diagnostica nella pagina Radar; pulsanti separati
        nella pagina Media.
  1.6  L'elenco della libreria media viene tenuto in memoria invece di
       rileggere il disco a ogni contenuto e a ogni richiesta della web UI:
       con librerie molto grandi la scansione continua occupava CPU e scheda
       SD e si vedeva come righe bianche sul pannello.
  1.7  Interfaccia web in italiano e inglese, con la lingua rilevata dal
       browser e un selettore in ogni pagina; link al progetto su GitHub nel
       piede di pagina.
  1.7.1 Un errore dell'interfaccia web non ferma piu' il servizio: il pannello
        resta acceso e il motivo finisce nel log invece di far riavviare il
        processo all'infinito.
  1.7.2 Impronte md5 di tutti i file e verifica automatica prima e dopo la
        copia: un file arrivato corrotto viene riconosciuto subito, per nome,
        invece di far fallire l'avvio senza spiegazioni.
  1.8  Esportazione e importazione della configurazione dalla web UI, con
       esclusione facoltativa delle coordinate del radar. La taratura del
       pannello, trovata per tentativi, non dipende piu' dalla scheda SD.
  1.9  Rolling banner: dieci testi scorrevoli con colore, dimensione,
       velocita' e lampeggio propri, a comparsa periodica. Controllo degli
       aggiornamenti della libreria della matrice, senza installazione
       automatica.
  1.9.1 L'aggiornamento via rete installa i file dichiarati dall'archivio
        scaricato, non quelli elencati nel codice gia' installato: una
        versione che aggiunge un file non lo lasciava indietro. Controllo
        dei file mancanti prima del riavvio e ripristino anche quando a
        fallire e' la copia.
  1.9.2 Il controllo della libreria funziona anche quando la cartella
        appartiene all'utente e il servizio gira come root: git rifiutava il
        repository con "dubious ownership".
  1.9.3 Il riquadro "Ora e sincronizzazione" passa dalla pagina Impostazioni
        a quella dell'Orologio, sotto le impostazioni di aspetto: le due cose
        si regolano insieme.
  1.9.4 Due leve nuove nella regolazione fine: durata del bit meno
        significativo e bit resi con dithering temporale. Alzano il refresh
        reale senza abbassare la profondita' PWM, che era l'unico rimedio
        allo sfarfallio dei mezzi toni.
  1.10  Now Playing: il pannello mostra titolo, artista, album e avanzamento
        del brano in ascolto. I metadati arrivano da shairport-sync via MQTT
        (AirPlay 2: qualunque applicazione di iPhone, iPad o Mac, quindi
        anche Amazon Music e Apple Music), dall'API di Spotify per la musica
        che non passa da AirPlay, oppure da un topic MQTT libero per tutto il
        resto. Il DMD si presenta da solo a Home Assistant con MQTT
        Discovery, ma funziona anche senza. Il testo del player si disegna
        senza antialiasing e con soli colori pieni: le intensita' intermedie
        erano la causa dello sfarfallio, non il numero di colori.
  1.10.1 setup_nowplaying.sh viene installato in /opt/dmd insieme al resto.
        Nella 1.10 restava solo dentro il pacchetto scompattato, per analogia
        con setup_share.sh: ma quello lo chiamano install.sh e update.sh,
        mentre questo lo lancia l'utente. Dopo un aggiornamento via rete non
        c'e' nessuna cartella scompattata, e lo script non si trovava.
  1.10.2 setup_nowplaying.sh: mancava il pacchetto libplist-utils fra le
        dipendenze, e senza il programma plistutil la configurazione di
        shairport-sync per AirPlay 2 si ferma. Corretto anche il flag di
        systemd, che e' --with-systemd-startup. E quando qualcosa fallisce lo
        script stampa la riga del registro che spiega il motivo, invece di
        limitarsi a dire dove trovarla.
  1.10.3 setup_nowplaying.sh: aggiunto systemd-dev, che serve a configure per
        interrogare systemd e su Debian recenti e' un pacchetto a parte.
        Soprattutto: prima di compilare, lo script verifica in due secondi
        tutto quello che configure andra' a cercare, e se manca qualcosa lo
        elenca con il nome del pacchetto. Prima ogni dipendenza mancante si
        scopriva a compilazione avviata, una per volta, e ogni giro era un
        altro tentativo da capo.
  1.10.4 setup_nowplaying.sh riconosceva la compilazione riuscita solo se la
        stringa di versione diceva "AirPlay-2" col trattino, mentre
        shairport-sync scrive "AirPlay2" attaccato: il binario era a posto e
        lo script lo rifiutava. Ora la grafia viene normalizzata prima di
        confrontare, e se il controllo fallisce lo script stampa la stringa
        che ha letto invece di limitarsi a dire che qualcosa non va.
  1.10.5 setup_nowplaying.sh scriveva /etc/shairport-sync.conf a 640 root:root
        quando c'e' la password del broker: il demone non gira come root e
        non riusciva a leggerlo, fallendo l'avvio con "file I/O error". Ora
        il file passa al gruppo del servizio, e lo script verifica davvero
        che quell'utente riesca a leggerlo invece di darlo per scontato.
        Prima di riavviare i servizi azzera il contatore dei fallimenti, che
        altrimenti fa rifiutare il riavvio anche a causa corretta.
  1.10.6 La pausa dal telefono non veniva vista: il pannello continuava a far
        avanzare il tempo di un brano fermo, e dieci secondi dopo faceva
        sparire tutto. L'unico avviso e' il codice grezzo `paus`, che ora
        viene ascoltato, insieme allo stato esplicito sul topic `playing`.
        La fine della sessione non cancella piu' il brano di colpo: resta
        fermo per la finestra di permanenza. Le sottoscrizioni non prendono
        piu' l'intero ramo: le copertine non attraversano piu' la rete per
        essere buttate.
  1.10.7 L'applicazione si chiama kWGillo DMD Server. Il menu parte
        dall'Orologio e finisce con le Impostazioni, che restano comunque la
        pagina di ingresso.
  1.11  Air Radar: due tabelle CSV modificabili traducono i codici in nomi
        leggibili — designatori ICAO degli aeromobili e codici IATA degli
        aeroporti. Un codice che non e' in tabella viene mostrato com'e', e
        il sistema tiene il conto di quelli che incontra senza saper
        tradurre, cosi' la pagina Radar dice che cosa conviene aggiungere per
        primo. I file vivono in /var/lib/dmd e non vengono mai sovrascritti
        dagli aggiornamenti.
  1.11.1 Air Radar su tre fasce: identificativo, rotta al centro, dettagli in
        basso. Fra il numero di volo e la riga dei dettagli restava una banda
        vuota, e su una riga sola i nomi lunghi facevano scartare modello e
        quota per far entrare tutto. Se la rotta tradotta non ci sta si
        mostrano i codici, invece di tagliarla a meta'.
  1.11.2 Le due tabelle di conversione arrivano anche con l'aggiornamento via
        rete. Nella 1.11 erano in una sottocartella nuova, e l'aggiornamento
        lo esegue il codice della versione precedente, che l'elenco dei file
        lo legge dall'archivio ma le cartelle da copiare le ha cablate: la
        cartella non veniva creata e le tabelle sarebbero rimaste vuote. Ora i
        modelli stanno in cima all'installazione, dove il codice vecchio li
        vede, e la scelta delle cartelle e' dichiarata dall'archivio come gia'
        avviene per i file, cosi' la prossima cartella nuova non ripetera' la
        storia. I file gia' presenti in /var/lib/dmd non vengono toccati.
  1.11.3 Le rotte non venivano tradotte quasi mai: la tabella degli aeroporti
        conosceva solo i codici IATA di tre lettere, ma il servizio delle
        rotte quel campo spesso non ce l'ha e ripiega sui codici ICAO di
        quattro, che restavano sigle. Ora ogni riga puo' portare piu' codici
        separati da una barra e la tabella distribuita li ha gia' entrambi
        (MXP/LIMC): tutti e 326 gli scali rispondono a tutte e due le grafie.
  1.11.4 Air Radar: scegliendo molti parametri di volo la riga in basso non ci
        stava, e i campi in eccesso venivano buttati via senza dirlo. Ora la
        pagina Radar decide che cosa fare: accorciare la riga come prima,
        alternare gruppi di campi che ci stanno per intero — nessuno perso —
        oppure farla scorrere. Finche' i campi ci stanno tutti le tre scelte
        si comportano allo stesso modo, e il pannello resta fermo. Identifica-
        tivo e rotta non si muovono mai: cambia solo la fascia bassa.
  1.11.5 "Disposizione informazioni": l'etichetta della scelta nuova era
        lunga, andava a capo e sfalsava le tre caselle affiancate.
  1.11.6 Lo scorrimento veniva interrotto allo scadere del tempo dell'aereo,
        anche a meta' riga: spariva un testo che si stava ancora leggendo,
        cioe' proprio il difetto per cui lo scorrimento esiste. Ora la durata
        a schermo e' un minimo: la passata arriva in fondo e si cambia aereo
        quando l'ultimo carattere e' uscito da sinistra. Stessa regola per le
        pagine, che si vedono per tutto il loro turno.
  1.12  Air Radar: la compagnia aerea fra i parametri mostrabili. Non e' un
        campo che arriva dal servizio — sta nelle prime tre lettere del
        nominativo, e in AFR1732 la compagnia e' Air France — quindi serve
        una terza tabella di conversione, modificabile come le altre due e
        distribuita con 129 compagnie. Un volo che non ha compagnia, come
        l'aviazione generale che usa l'immatricolazione, non mostra nulla in
        quel campo invece di inventarsi una sigla. Il registro dei passaggi
        guadagna la colonna airline_name.
  1.12.1 Il colloquio HTTP che precede il flusso ZeDMD finisce nel registro,
        con l'indirizzo di chi lo ha chiesto, e compare nello stato del
        servizio. "Nessun client" confondeva due guasti diversi: il client che
        non ha mai raggiunto il Pi, e il client che si e' presentato ma non ha
        aperto il flusso. Ora si distinguono senza indovinare.
  1.12.2 Un client ZeDMD collegato non si prende piu' il pannello per sempre.
        Su Batocera dmdserver e' un servizio permanente: resta agganciato
        anche a menu fermo, mandando keep-alive ogni 100 ms, e la connessione
        da sola bastava a dare la precedenza a ZeDMD — che senza partita non
        manda niente. Il pannello sarebbe rimasto nero e orologio, radar e
        banner non sarebbero piu' ricomparsi. Ora contano i fotogrammi, non la
        connessione ne' il traffico. Lo stato del servizio distingue i tre
        casi che prima si somigliavano: nessuno collegato, collegato e muto,
        collegato e in trasmissione. Corretto anche un errore della 1.12.1,
        che inizializzava i contatori dell'handshake solo allo spegnimento:
        la pagina dei servizi andava in errore fino al primo handshake.
  1.12.3 Due difetti dello stesso tipo, entrambi sul pannello che non si
        aggiorna. Gli aggiornamenti a zone scrivevano i pixel ma non
        chiedevano di ridisegnare: aspettavano un comando RenderFrame che non
        sempre arriva, e l'immagine restava indietro finche' un aggiornamento
        successivo non la sbloccava per caso — si vedeva come "cambio gioco e
        il DMD resta fermo, ne cambio un altro e allora si aggiorna". Ora le
        zone rimaste in sospeso si mostrano comunque dopo 120 ms, che durante
        il gioco non scattano mai. E per la stessa ragione il pannello tornava
        all'orologio dopo un minuto di menu fermo: la 1.12.2 misurava la
        vitalita' sull'ultimo fotogramma, ma un client collegato che ha gia'
        mandato qualcosa tiene il pannello finche' resta collegato — l'immagine
        del tavolo selezionato deve poter restare ferma per minuti.
  1.12.4 Lo stato di ZeDMD conta i fotogrammi ricevuti al secondo e quelli
        finiti davvero sul pannello. Sono numeri di diagnosi, non una
        correzione: quando l'immagine arriva in ritardo dicono se il Pi ne
        riceve pochi — e allora il limite e' a monte, rete o client — oppure
        se ne riceve tanti e ne mostra pochi, che sarebbe un limite del ciclo
        di disegno. Senza questa distinzione ogni ottimizzazione sarebbe a
        occhio.
  1.12.5 Documentazione: attivare il servizio dmd_real su Batocera era una riga
        sola ("attiva DMD reale"), e nessuna spiegava come accorgersi che non
        fosse partito. Il config.ini da solo non avvia niente, e il sintomo —
        Raspberry in ascolto, nessun client — e' identico a quello di un
        indirizzo sbagliato. Ora le due cause si distinguono in un comando, e
        sono documentate le trappole viste sul campo: la chiave lasciata da
        Pixelcade, l'indirizzo rimasto al Raspberry precedente, e il fatto che
        tenendo premuto il tasto di scorrimento EmulationStation non pubblica
        nessuna immagine.
  2.0  Compleanni: un elenco di date e nomi, caricabile da CSV o scritto a
       mano, e il pannello ricorda chi compie gli anni con un messaggio
       scorrevole a partire da due giorni prima. Profili hardware del
       pannello: un menu applica in blocco i venti parametri di un tipo di
       pannello, e soprattutto permette di tornare indietro dopo una
       configurazione sbagliata — che non da' un errore, da' un display
       illeggibile. La taratura trovata sul campo diventa il valore
       predefinito dell'installazione, invece di essere qualcosa da
       reimpostare a ogni scheda nuova. Night mode e Sleep mode si accendono
       da Home Assistant come i servizi. Air Radar: unita' di misura
       scegliibili per quota, velocita' e distanza; identificativo del volo
       allineato a destra con i codici della rotta accanto; freccia spaziata
       fra origine e destinazione. Tabelle di aerei, aeroporti e compagnie
       aggiornate.
  2.0.1 Il servizio Compleanni non compariva nella pagina Servizi: la
        sorgente funzionava, ma senza interruttore non partiva mai e sul
        pannello non si vedeva niente. L'elenco dei servizi era cablato nel
        codice e me ne ero dimenticato. Aggiunto anche il tipo di ricorrenza,
        compleanno o anniversario, perche' di un anniversario non si dice che
        compie gli anni. Aggiornamenti del programma e della libreria in una
        pagina propria, dopo le Impostazioni: sono le uniche due cose che
        cambiano il software invece di regolarlo. Air Radar: numero di volo a
        sinistra e codici della rotta a destra, centrati sul suo asse. La
        libreria media si sfoglia a pagine da 200 invece di fermarsi ai primi
        400 file, e accanto a Elimina c'e' Vedi: prima di cancellare qualcosa
        bisogna poter guardare che cos'e'.
  2.0.2 Il pulsante "Vedi" della libreria media mostra il file **sul
        pannello**, non nel browser: quello che conta e' come viene li', con
        quella scala e quei colori. L'anteprima e' una sorgente a se', con
        priorita' 90: sotto ZeDMD e sopra tutto il resto, perche' chi ha
        appena premuto sta guardando il pannello adesso. Nella stessa pagina
        il pulsante non si sovrappone piu' al peso del file. Air Radar mostra
        i codici della rotta nella forma IATA di tre lettere anche quando il
        servizio ha risposto in ICAO: MXP invece di LIMC. La frase
        dell'anniversario dice "Domani e' l'anniversario di", non "Domani
        l'anniversario di". Tolte dalle tre tabelle dieci righe con codici
        ripetuti.
  2.0.3 Gestione media: una pagina propria per la libreria, e finche' resta
        aperta il pannello e' di chi guarda — tutte le sorgenti sospese,
        ZeDMD compreso. La priorita' alta della 2.0.2 non bastava: fra un file
        e l'altro restava sempre una finestra in cui qualcun altro si
        infilava. Corretti due difetti dell'anteprima, che erano lo stesso
        difetto: "Vedi" mostrava il file *precedente*, e una GIF in corso si
        bloccava. L'anteprima riusava il ciclo video del Media Player
        dirottandogli il buffer di uscita, e quel ciclo non si puo' fermare da
        fuori; ora ne ha uno suo, interrompibile a ogni fotogramma.
  3.0  Doom sul pannello. Gira come programma a se' — doomgeneric con l'uscita
       ritagliata a 256x64 — e parla con il servizio da una pipe: fotogrammi
       da una parte, tasti dall'altra. Due processi e non una libreria perche'
       i sorgenti di Doom sono GPL2 e questo progetto e' GPLv3, e perche' se
       cade cade lui.
       Il problema non era la potenza di calcolo — e' software del 1993 — ma
       la forma dello schermo: Doom disegna 1,6:1 e il pannello e' 4:1, quindi
       si ritaglia una fascia attorno all'orizzonte, dove stanno i nemici, e
       si buttano via pavimento e soffitto.
       Quando nessuno tocca niente Doom gioca da solo, con i demo che ha
       sempre avuto dentro, e cede il pannello a chiunque abbia qualcosa da
       dire. Al primo comando comincia una partita e il pannello e' suo,
       Batocera compreso, finche' non si esce o non lo si lascia fermo. La
       presa del pannello e' quella della gestione media, generalizzata: sono
       la stessa cosa.
       Si comanda dalla tastiera collegata al Raspberry, letta da /dev/input
       senza librerie in piu', e dalla pagina web — pulsanti e tastiera del
       browser, stessa coda di tasti. Niente GPIO: sui pannelli nuovi D ed E
       sono collegati e i pin liberi non ci sono piu'.
  3.0.1 Doom si prepara dalla pagina web invece che da SSH: un pulsante lancia
        la compilazione in sottofondo e ne mostra il log. Serviva sia
        all'installazione pulita sia dopo un aggiornamento via rete, dove non
        c'e' nessuna cartella scompattata da cui lanciare lo script. I WAD si
        controllano davvero: i primi quattro byte dicono se e' un gioco
        completo, un'estensione o un file scaricato a meta', e la pagina
        elenca quelli trovati. Un WAD proprio, se c'e', viene prima di
        Freedoom, e la preparazione non lo scarica per niente.
  3.1  Corretto il difetto che rendeva Doom in attract mode una funzione
       inesistente: su un cabinato acceso non compariva mai. La colpa non era
       di Doom ma di ZeDMD, che resta padrone del pannello finche' Batocera e'
       collegato — e su un cabinato acceso quella condizione e' sempre vera.
       Ora l'arbitro distingue *avere diritto al pannello* da *avere qualcosa
       da dire*: una sorgente ferma da oltre un minuto lascia il posto a un
       riempitivo, e se lo riprende al primo fotogramma nuovo. La deroga vale
       solo finche' un riempitivo c'e', quindi l'orologio non torna a rubare
       il posto all'immagine del tavolo — che era il guasto della 1.12.2 — e
       un aereo di passaggio vale comunque piu' di Doom che gioca da solo.
       I WAD hanno una cartella condivisa in rete tutta loro, /srv/dmd/doom,
       esposta come \\<ip>\\dmd-doom accanto a quella dei media: sono l'unica
       cosa di Doom che si mette e si toglie a mano, e chiedere una sessione
       SSH per copiare un file non e' un modo di lavorare. Chi arriva dalla
       3.0.1 se li ritrova spostati li' dalla preparazione, e la
       configurazione si riallinea da sola.
  3.1.1 Tre difetti che insieme facevano sembrare Doom rotto.
        **Le migrazioni della configurazione non venivano eseguite.** Stavano
        in update.sh, e l'aggiornamento via rete non lo esegue: copia i file e
        riavvia. Le chiavi nuove sopravvivevano lo stesso, perche' i default
        si fondono a ogni caricamento, ma una *trasformazione di valore* no —
        e il percorso del WAD restava quello vecchio mentre la ricompilazione
        spostava i file. Doom si rifiutava di partire. Le trasformazioni ora
        stanno in dmdconf, l'unico punto attraversato da qualunque strada di
        aggiornamento.
        **Scegliere il WAD non faceva ripartire niente** se il processo era
        gia' morto — cioe' proprio nel caso in cui quel pulsante serve.
        **Una sorgente che non riesce ad avviarsi non ci riprovava mai**:
        `start()` si considerava gia' avviata. Ora il ciclo ritenta ogni 30 s,
        cosi' correggere un percorso sbagliato basta a rimettere in moto.
        Vietati sulle condivisioni SMB i file di servizio di macOS (`._*`,
        `.DS_Store`): il Finder non li crea piu', quelli gia' copiati vengono
        tolti, e non compaiono piu' fra i WAD. setup_share.sh ora viene
        installato in /opt/dmd, altrimenti setup_doom.sh non lo trovava e la
        condivisione dei WAD non nasceva.
  3.2  Doom non e' piu' un servizio: e' una partita. Si preme "Gioca", tutti i
       servizi si fermano, si gioca; si esce, e tutto riprende da dove stava.
       L'interruttore nella pagina Servizi non c'e' piu', e con lui se ne
       vanno l'attract mode della 3.0 e la deroga nell'arbitro della 3.1 —
       tre meccanismi per una funzione che nessuno aveva chiesto e che non ha
       mai funzionato: prima Doom non si vedeva mai, poi restava a schermo
       dopo l'uscita da una partita, con il Media Player che spuntava ogni
       tanto perche' aveva la priorita' piu' alta. Ora il processo esiste solo
       mentre si gioca, e il pannello e' suo per presa esclusiva.
       La tastiera del cabinato comanda il gioco ma non lo fa *cominciare*, a
       meno che non lo si chieda: il DMD sta in mezzo a un flipper, e un tasto
       sfiorato per caso non deve portarsi via il pannello a meta' partita.
  3.3  Joystick: pad PS4 e compatibili, e pad da PC. Sotto Linux sono
       dispositivi di /dev/input come le tastiere, quindi si leggono con lo
       stesso codice e senza librerie in piu'. Il lavoro vero e' negli assi:
       le levette non sono premute o rilasciate, hanno un valore dentro un
       intervallo che cambia da pad a pad — 0..255 su un DualShock 4,
       -32768..32767 su molti pad da PC — e l'intervallo si chiede al kernel
       invece di darlo per scontato. La conversione in premuto/rilasciato ha
       una zona morta al 40% e rilascia al 28%: senza due soglie diverse una
       levetta tenuta appena oltre il limite fa scattare il personaggio invece
       di farlo camminare. Options sul pad puo' far cominciare una partita, al
       contrario della tastiera: un pulsante preciso su un pad che si tiene in
       mano non si preme per sbaglio.
       Doom si accende e si spegne anche da Home Assistant, come interruttore
       MQTT. Lo stato non viene dalla configurazione — li' non c'e' — ma dalla
       partita in corso, cosi' una chiusura per inattivita' o un avvio fallito
       riportano l'interruttore a OFF da soli.
       Il gamma predefinito passa da 0.70 a 1.15. Lo 0.70 schiariva, ed era un
       ragionamento fatto a tavolino: sul pannello vero sbiancava e rendeva
       illeggibili i menu. Chi ha ancora il vecchio predefinito esatto viene
       corretto; chi ha tarato non viene toccato.
  3.4  Calendario della raccolta rifiuti nella colonna libera dell'orologio.
       Nessun portale da interrogare e nessuna credenziale da custodire: la
       raccolta ha una cadenza fissa, quindi si descrive una volta — quali
       giorni della settimana, con che cadenza (settimanale, quindicinale,
       prima e terza o seconda e quarta del mese) — e il calendario si
       calcola da solo, per sempre e senza rete. La cadenza quindicinale e'
       ancorata a una data di riferimento e non alla parita' della settimana
       ISO: un anno ha 52 o 53 settimane, e chi conta le settimane salta un
       turno a ogni Capodanno.
       Le eccezioni sono due tabelle separate, perche' sono due cose diverse:
       i giorni di mancato servizio e quelli di servizio straordinario. Una
       festivita' che sposta il giro si scrive come due righe, la soppressione
       e il recupero, e le due funzionano insieme.
       Accanto ai rifiuti stanno le attivita' comunali con una fascia oraria
       propria — il lavaggio strada che vieta la sosta dalle 00:00 alle 06:00
       vale finche' il divieto e' in vigore, non fino alle 8 come un bidone.
       Sul pannello i nomi compaiono a sinistra dell'orologio, che resta
       centrato: la colonna sceglie il carattere piu' grande in cui tutti i
       nomi ci stanno, invece di spostare l'ora per farsi posto. Il promemoria
       si accende alle 18 della sera prima e si spegne al passaggio.
       Home Assistant riceve l'evento, non il calendario: per ogni voce un
       binary_sensor che dice se stasera si espone e un sensore con la data
       della prossima raccolta. Con quei due si scrive un'automazione in tre
       righe.
       La voce "Gestione media" esce dal menu in alto: era un doppione del
       link che sta gia' nella pagina Media, ora un pulsante.
  3.4.1 La pagina Rifiuti rispondeva Internal Server Error. Dentro il ciclo dei
        sette giorni della settimana, "loop" e' quello interno, e in Jinja non
        esiste nessun modo di risalire a quello esterno: la casella non sapeva
        a quale voce apparteneva e la pagina cadeva prima di disegnarsi.
        L'indice della voce ora si lega una volta sola, all'inizio del blocco.
        Il difetto e' arrivato al browser perche' il giro di prova delle pagine
        web era rimasto fermo a otto indirizzi e non comprendeva ne' Rifiuti
        ne' Doom: ora le pagine provate sono dodici, e non basta piu' che
        rispondano — si controlla che i campi ci siano davvero, con i nomi che
        l'API rilegge, e che quello che si salva torni indietro intero.
  3.5  Fascia oraria del Media Player, con la stessa forma di Night mode: un
       flag, un'ora di inizio e una di fine, e il passaggio di mezzanotte
       gestito. Il flag viene prima di tutto — spento, che e' il predefinito,
       il Media Player lavora sempre e chi aggiorna non si accorge di niente.
       Fuori dalla fascia il servizio si ferma **davvero**: non e' una
       sorgente accesa che perde la gara, e' il thread che non gira, quindi
       niente decodifica e niente letture dalla scheda SD nelle ore in cui
       nessuno guarda. Riparte da solo quando la fascia si riapre.
       Lo Sleep resta prioritario, e lo resta perche' le due fasce non si
       parlano: il Media Player non sa niente dello Sleep e non puo' quindi
       svegliare un pannello che deve stare spento. Sommare le due condizioni
       dentro la regola della fascia avrebbe voluto dire scrivere la stessa
       precedenza in due posti, e prima o poi in due modi diversi.
       La regola delle fasce esce da dmdd e diventa un modulo suo: da dentro
       una sorgente dmdd non e' importabile, e senza quello il Media Player
       non poteva sapere perche' era fermo. Ora la riga di stato lo dice —
       "fuori dalla fascia 08:00-23:00" invece di "disabilitato", che e'
       un'altra cosa e ha un'altra soluzione.
  3.6  Due giochi scritti per il pannello, e una sezione Giochi che raccoglie
       anche Doom. Non sono emulatori: su 256x64 non calza nessuna piattaforma
       storica — la piu' vicina, il NES, andrebbe schiacciata di quasi quattro
       volte in verticale, e a quel punto un alieno alto otto pixel ne diventa
       due. Scriverli per il 4:1 costa meno che adattare qualcosa che 4:1 non
       e' mai stato, e permette di usare la forma invece di subirla: il campo
       prende i 200 pixel di sinistra, i 56 di destra diventano il tabellone
       con punteggio, record e vite.
       **Breakout** e' quello che soffre meno il pannello, perche' il muro e'
       largo per natura. Fra muro e racchetta pero' ci sono trenta pixel
       invece di duecento, quindi la palla parte lenta e accelera ogni quattro
       mattoni. **Invaders** ha tre file invece di cinque, un colpo per volta,
       ripari che si consumano dove vengono colpiti e la schiera che accelera
       man mano che si svuota.
       Come Doom dalla 3.2 sono una **partita, non un servizio**: si preme
       Gioca, i servizi si fermano, si esce e riprendono. La differenza e' che
       questi stanno dentro al processo — Doom sta fuori per la licenza GPL2 e
       ne paga il prezzo in pipe, compilazione e file che un aggiornamento puo'
       cancellare.
       La lettura di tastiere e pad esce da doom.py e diventa un modulo suo:
       una regola come la zona morta di una levetta non puo' esistere in due
       copie. Doom e i giochi ora leggono con lo stesso codice, e per la prima
       volta quel codice ha una prova che non richiede un pad in mano — gli
       eventi sono ventiquattro byte e si costruiscono a mano.
       Il menu andava a finire fuori dalla finestra: `nav` era un flex senza
       `flex-wrap`, e le voci che non ci stavano sparivano a destra senza che
       niente lo lasciasse intuire. Ora vanno a capo — su un telefono le undici
       voci stanno su tre righe, e non se ne nasconde nessuna.
  3.6.1 La pagina Giochi non aveva i campi per indicare tastiera e joystick a
        mano: la pagina Doom si', ed e' li' che si finisce quando il
        riconoscimento automatico sbaglia. Aggiunti, con lo stesso significato.
  3.7  I giochi si accendono e si spengono da Home Assistant, come Doom: un
       interruttore MQTT per gioco, costruito dall'elenco dei giochi invece
       che scritto a mano, cosi' aggiungerne uno domani basta a farlo comparire
       anche li'. Lo stato non viene dalla configurazione — una partita non e'
       un valore salvato, e' qualcosa che sta succedendo — ma dalla sessione:
       una chiusura per inattivita' riporta l'interruttore a OFF da sola.
       Gli interruttori sono mutuamente esclusivi perche' la presa del pannello
       e' una sola, e con essa e' emerso un difetto che c'era gia': aprire una
       partita mentre ne girava un'altra non dava errore, dava un processo Doom
       vivo dietro le quinte con Home Assistant convinto che si stesse ancora
       giocando a Doom mentre sul pannello c'era Breakout. Aprire una partita
       ora passa da un punto solo, il runtime, che e' l'unico a conoscerle
       entrambe — e ci passa anche la web UI, altrimenti la regola varrebbe
       solo per MQTT.
  3.7.1 In formato 12 ore "AM"/"PM" veniva scritto nell'angolo in alto a
        sinistra, che dalla 3.4 e' la prima riga della colonna dei rifiuti: le
        due scritte finivano una sopra l'altra. Ora sta attaccato alle cifre
        dell'ora, allineato in basso, che e' anche il posto in cui un orologio
        se lo aspetta. La colonna resta l'unica padrona dei suoi 68 pixel.
  3.8  Now Playing: le righe si impilano dalle **metriche dei font** invece
       che da frazioni fisse dell'altezza. Con le frazioni (0,33 e 0,56) su
       sessantaquattro righe l'artista finiva dove cominciava l'album — zero
       pixel di spazio — e la `g` di "D'Agostino" entrava nel titolo del
       disco. Non era un pixel da spostare a mano: era che nessuno aveva
       chiesto ai font quanto spazio volessero. Ora fra le righe ci sono tre
       pixel, uguali a qualunque altezza di pannello, e c'e' una prova che
       rende ogni riga da sola e verifica che l'inchiostro non tocchi quello
       della vicina — con i discendenti, che sono il caso peggiore.
       Il tasto **Start del pad scorre i giochi**: premuto una volta si gioca,
       premuto ancora si passa al successivo, e Select esce. Non c'e' un menu
       da attraversare, perche' su un pannello alto 64 pixel un menu costa
       piu' di quello che risolve. Doom entra nel giro solo se lo si chiede:
       parte in qualche secondo e vuole un WAD preparato, e finirci dentro per
       sbaglio cercando Breakout stona.
       Sulla tastiera del cabinato fanno lo stesso due tasti scelti, e non si
       cercano con evtest: si preme "Impara" nella pagina e poi il pulsante
       sul cabinato, e il codice arriva da solo. Le pulsantiere da flipper
       mandano codici che non stanno su nessuna tastiera da ufficio.
       Il tasto dedicato e' l'unico esente dalla casella "un tasto puo' far
       cominciare una partita", che resta spenta: quella protegge dai tasti
       sfiorati per caso, ma Start e' un gesto deliberato — se ci passasse
       sotto anche lui, la funzione nascerebbe spenta e sembrerebbe rotta.
  3.8.1 Il tasto Start apriva Doom una volta sola: dopo, il giro continuava
        fra gli altri giochi e Doom non tornava mai piu'. Tre difetti insieme,
        e nessuno dei tre si vedeva senza gli altri.
        **Il giro apriva i giochi senza passare dal runtime**, e quindi non
        chiudeva Doom: il processo restava vivo dietro le quinte, in sessione
        per sempre. La regola dell'esclusivita' era stata scritta nella 3.7 nel
        punto giusto, ma il giro le passava accanto.
        **Doom gia' in sessione usciva subito senza riprendere la presa del
        pannello.** "Sono in partita" e "ho il pannello" sono due fatti diversi,
        e un gioco apertosi sopra glielo aveva portato via: si rientrava in una
        partita che non si vedeva, e il pannello restava a nessuno.
        **La posizione nel giro si leggeva dalla partita in corso**, che con
        Doom acceso non e' dei giochi: la risposta era vecchia e il giro
        ripartiva da capo, saltando una casella per sempre.
        Ora la posizione si ricorda a parte, la prima pressione riprende
        l'ultimo gioco invece di saltare al successivo, e c'e' una prova per
        ciascuno dei tre: rimettendo uno qualsiasi dei difetti, fallisce.
        Tolte anche tre funzioni che esistevano in due copie identiche in
        doom.py e comandi.py — quella locale, definita dopo l'import, vinceva
        sull'originale. Erano proprio la duplicazione che lo spostamento della
        3.6 doveva togliere.
  3.8.2 Premendo Start o PS si vedeva un gioco per un attimo e poi Doom se lo
        mangiava. I lettori di Doom e dei giochi ricevono **lo stesso evento**,
        e quei due pulsanti erano di entrambi: "menu" per Doom, con il permesso
        di aprire una partita, e "ciclo" per i giochi. Una pressione sola
        faceva due cose, e vinceva l'ultima.
        Un pulsante deve avere un significato solo. Start, PS e Select ora sono
        **globali** e appartengono ai giochi: i primi due scorrono il giro,
        Select esce da qualunque partita, Doom compreso. Doom li perde, e in
        cambio menu e invio si spostano sulle levette premute (L3 e R3), che
        nessun altro usa: ci rimettono arma1 e arma2, che restano sui tasti
        numerici e sui pulsanti della pagina.
        **Nessun pulsante del pad puo' piu' far cominciare Doom**, e la regola
        e' scritta nel codice e non solo nella tabella dei pulsanti. A Doom ci
        si arriva dal giro — se lo si e' incluso — dalla sua pagina o da Home
        Assistant. La casella "il pad puo' far cominciare una partita" nella
        pagina Doom era diventata una promessa non mantenuta ed e' stata tolta.
        In piu' una guardia buona per il futuro: da un comando non si apre una
        partita **mentre il pannello e' di qualcun altro**. La presa e' l'unica
        cosa che sa chi sta lavorando, e adesso le si chiede.
  3.8.3 Doom non si avviava piu'. Colpa della correzione precedente: la 3.8.2
        ha tolto a Doom l'unica porta che aveva dal pad — Options, che ora
        scorre i giochi — senza accendere quella che doveva sostituirla. La
        casella "Doom nel giro" nasceva **spenta**, e dal cabinato Doom era
        diventato irraggiungibile.
        Ora e' accesa di serie, e chi aggiorna se la ritrova accesa una volta
        sola: da li' in poi la scelta e' sua e nessuno gliela sovrascrive.
        Due difetti trovati guardando, non segnalati.
        **Il giro non chiedeva se Doom fosse pronto**: controllava solo che
        qualcuno sapesse rispondere. Un Doom senza WAD sarebbe stato una
        casella su cui premere Start non fa niente. Ora si chiede davvero, e
        una domanda che solleva vale come un no.
        **Se una casella non parte, il giro passa alla successiva** invece di
        lasciare il pannello a nessuno. Premere Start e vedere il nero e'
        il peggio dei mondi; e se non parte proprio nessuno, dopo un giro
        completo si smette invece di provare all'infinito.
  4.0  Scadenze: appuntamenti e pagamenti, con un semaforo a destra
       dell'orologio. Assomiglia al calendario dei rifiuti, ma le differenze
       contano piu' delle somiglianze.
       **Le cadenze sono altre.** I rifiuti hanno un ritmo settimanale; una
       bolletta e' mensile, trimestrale, annuale — multipli di mesi, ancorati
       a una data di partenza. Il 31 gennaio piu' un mese e' il 28 febbraio e
       non il 3 marzo: una rata che scade il 31 non deve spostarsi di tre
       giorni ogni febbraio.
       **Una scadenza si chiude.** Un bidone si espone e basta; una bolletta
       si paga, e da quel momento quell'occorrenza e' storia. Chiudere una
       periodica apre da sola la successiva.
       **Il semaforo e' tre lampade, non un cerchio che cambia colore.** Con
       tre lampade la posizione dice gia' l'urgenza, e da lontano si legge
       prima il *dove* del *che colore* — che per chi non distingue bene i
       colori e' l'unica cosa che funziona. Spento oltre dieci giorni, verde
       da otto a dieci, giallo da quattro a sette, rosso da zero a tre, rosso
       lampeggiante quando la data e' passata. Le soglie si cambiano, e il
       lampeggio e' in fase con i due punti dell'ora: due cose che lampeggiano
       insieme sembrano un battito, sfasate sembrano un guasto.
       Ogni tanto il pannello mostra **che cosa**: titolo che scorre se e'
       lungo, data del colore del semaforo, descrizione. Scorre solo il
       titolo — far scorrere tre righe darebbe un pannello che si muove tutto
       e non si legge niente.
       **Il registro non si cancella mai.** Ogni occorrenza con l'ora in cui
       e' stata inserita e quella in cui e' stata completata, in un CSV a
       parte: e' l'unica parte del progetto in cui serve sapere *quando* e'
       successo qualcosa. Sopravvive alla cancellazione della scadenza, e se
       la riga aperta non c'e' piu' il completamento si scrive lo stesso —
       meglio una riga senza ora di inserimento che un pagamento senza traccia.
       Le scadenze si scrivono nella pagina, si incollano come CSV (separatore
       riconosciuto da solo), **e arrivano da Home Assistant**: cinque entita'
       fisse piu' l'elenco completo come attributi JSON, e due topic di
       comando per aggiungere e completare. Non un'entita' per scadenza: le
       scadenze nascono e muoiono, e ne resterebbero di orfane a ogni bolletta
       pagata. E' la prima parte del progetto in cui i dati viaggiano anche
       all'indietro.
  4.1  L'interruttore delle Scadenze c'era in configurazione ma non in
       pagina: la lista dei servizi era scritta a mano nel codice, quindi la
       chiave nuova non compariva. Ora c'e' anche in Home Assistant, e
       spegnere il servizio spegne pure il semaforo — lo disegna l'orologio,
       non la sorgente, e un interruttore che obbedisce a meta' e' peggio di
       nessun interruttore. Lampade del semaforo dimezzate: cerchi da 7 pixel
       invece di 13, centrati nella banda sotto la data.
  4.2  Il collegamento del pannello diventa una scelta della pagina
       Impostazioni: fili diretti sui GPIO, Adafruit RGB Matrix Bonnet, o
       Bonnet con la modifica PWM. Sta fuori dal profilo del pannello di
       proposito — che pannello e' e come e' collegato sono due fatti
       indipendenti, e tenerli insieme vorrebbe dire che riapplicare il
       profilo, con la Bonnet montata, riporta l'uscita sui piedini sbagliati
       e spegne il display. Nessun nome fuori elenco viene scritto: una
       mappatura inventata non da' un errore, da' un pannello nero, e la
       pagina per rimediare sta su quel pannello.
  4.3  Registri RGB forzati: un campo che scavalca il blocco di registro del
       profilo, per provare una parola alla volta quando nessun profilo del
       catalogo va bene del tutto. Campo vuoto = comanda il profilo, che
       resta sempre la via d'uscita. Il valore si convalida prima di salvarlo
       (parole esadecimali di quattro cifre, eventualmente per canale) perche'
       li' dentro un errore non da' un'eccezione, da' un pannello che si
       comporta male; e se la libreria installata non conosce l'opzione il
       servizio parte lo stesso col profilo, invece di lasciare il pannello
       nero per una funzione che nessuno ha chiesto.
  4.4  Il ciclo di rendering non riscrive piu' sul pannello un frame identico
       al precedente. Non e' pulizia: ogni scrittura rifa' l'intero buffer dei
       piani di bit, e quelle scritture contendono il bus di memoria alle
       letture del thread che aggiorna il pannello riga per riga — quando la
       lettura di una riga si ferma per qualche microsecondo, quella riga
       resta accesa piu' delle altre. E' la riga chiara che compare in un
       punto sempre diverso, misurata sul campo: peggiora sotto carico di
       memoria e di disco, non si vede nei contatori di interrupt, e non
       cambia con isolcpus. Con l'orologio fermo passiamo da trenta
       riscritture al secondo a una. Il conteggio dei frame mostrati e
       saltati e' in /api/status, per poterlo verificare invece di crederci.
  4.5  Game Boy sul pannello, con PyBoy. Come Doom: processo separato, pipe di
       fotogrammi grezzi, sessione che prende il pannello e lo restituisce.
       Lo schermo 160x144 sta in 71 pixel al centro tenendo le proporzioni, e
       l'**overscan** toglie righe sopra e sotto per allargarlo fino a
       riempire il pannello, perdendo cielo e terreno. Gamma regolabile come
       in Doom. Le ROM stanno in una condivisione SMB e sono di chi le
       possiede: qui dentro non ce n'e' nessuna. Dal pad non si apre mai una
       sessione, e Start e Select del Game Boy stanno sulle levette premute:
       i pulsanti con quel nome sono globali dalla 3.8.2, e un pulsante deve
       avere un significato solo.
  4.5.1 Doom e il Game Boy escono dalla scheda dei giochi scritti per il
       pannello e stanno in una scheda loro, "Emulatori esterni": sono
       programmi separati che fanno la stessa cosa — prendere il pannello per
       una partita — e mettere il Game Boy dentro Doom diceva una gerarchia
       che non esiste.
  4.5.2 La pagina Game Boy dice a che punto sta la preparazione: emulatore,
       cartella e **condivisione SMB**, ognuno con il suo stato, e il nome di
       rete scritto per esteso. Prima si poteva solo dedurlo, e la
       condivisione mancante sembrava un pezzo non implementato invece che un
       pulsante non ancora premuto. La condivisione ora si crea **prima**
       dell'emulatore: se pip fallisce, le ROM si possono copiare lo stesso.
  4.5.3 I pulsanti globali non rubano piu' i tasti al Game Boy. Premendo B
       (cerchio) si usciva dalla partita, e Start e Select — che su Tetris
       servono a scegliere i giocatori — scorrevano i giochi invece di
       arrivare alla console. Ora, a sessione aperta, il lettore dei giochi si
       fa da parte e lascia tutto all'emulatore: resta **PS** per uscire, che
       e' il significato che quel tasto ha sulla console vera. E il Game Boy
       entra nel giro del tasto Start, come Doom, se PyBoy c'e' e la cartuccia
       scelta e' valida.
  4.5.4 **Il servizio non partiva.** Il Runtime assegnava a `giochi.esclusiva`
       un metodo del Game Boy tre righe prima di costruirlo: AttributeError
       all'avvio, pannello nero. La correzione e' l'ordine giusto, piu' una
       lambda perche' il cablaggio non dipenda dall'ordine delle righe. La
       causa vera pero' e' che **nessuna prova costruiva il Runtime**: si
       provavano le sorgenti una per una e le pagine con un runtime finto,
       cioe' tutto tranne il punto in cui il programma si mette in piedi.
       Ora c'e' test_avvio.py: pannello finto, Runtime vero, e un giro di
       rendering completo.
  4.6  Spostamento verticale dell'immagine Game Boy. L'overscan taglia meta'
       sopra e meta' sotto, ma i giochi non sono simmetrici — il punteggio in
       alto, il campo di gioco in basso — e quale meta' interessa cambia da
       cartuccia a cartuccia. Un numero negativo alza la finestra, uno
       positivo la abbassa; oltre il bordo dello schermo il valore smette
       semplicemente di avere effetto, perche' li' non c'e' altro da vedere.
  4.6.1 **Colori dello schermo Game Boy**: verde DMG, grigio, ambra,
       arancione, blu notte o quattro colori scelti a mano. Il Game Boy non ha
       colori, ha quattro gradazioni, e su un pannello LED l'ambra si legge
       meglio del verde del 1989. Corretto anche un difetto della pagina: il
       log della preparazione la faceva ricaricare ogni tre secondi per
       sempre, e un valore appena scritto nei campi dell'immagine tornava
       indietro da solo se non si premeva Invio. E lo stato del WAD e' tornato
       nella pagina di Doom, dove appartiene.
  4.7  **Google Calendar** come servizio: gli appuntamenti dei prossimi tre
       giorni compaiono sul pannello a giro, come le scadenze — in alto a
       destra quando, al centro che cosa, sotto dove — ma **senza semaforo**,
       che e' la differenza chiesta: il semaforo dice "manca poco", e ha senso
       per una bolletta, non per un appuntamento, che succede quando succede.
       Sola lettura e solo il calendario principale: una vetrina, non
       un'agenda. L'autorizzazione si fa dal browser del proprio computer,
       perche' il DMD non ha tastiera; i token stanno in
       /var/lib/dmd/google.json a 0600, fuori dalla configurazione, e il
       segreto del client esce dall'export come la password del broker, e
       scollegando si chiede a Google di revocare il permesso invece di
       lasciare un consenso in piedi dal loro lato. README riscritto: era
       fermo alla 3.4.
  4.8  **Taratura automatica del pannello**, dalla pagina Taratura. Il
       pannello scrive nel log il refresh di ogni fotogramma: in regime sta
       fermo, e quando crolla vuol dire che la libreria ha aspettato la
       memoria mentre una riga restava accesa — che e' la riga chiara che si
       vede. La taratura prova un parametro alla volta, conta i fotogrammi
       rovinati e consiglia la configurazione migliore, che poi si applica e
       si salva come profilo. La soglia e' **relativa** al regime di ogni
       configurazione, altrimenti boccerebbe le piu' lente per il solo fatto
       di esserlo; e le finestre in cui qualcuno ha usato la web UI vengono
       **marcate e scartate**, perche' ogni richiesta e' esattamente il
       disturbo che si sta misurando.
  4.8.1 Quattro difetti trovati usando la 4.8 sul pannello vero. Scegliere un
       profilo non lo applicava, perche' il modulo del pannello era rimasto
       spezzato in due e il menu finiva nel pezzo senza pulsante. Il profilo
       tarato non compariva mai: `dmdconf` costruiva la configurazione
       scorrendo solo le chiavi dei valori predefiniti, e buttava via tutto il
       resto al caricamento — difetto vecchio quanto il progetto, che la
       taratura e' stata la prima a incontrare. La taratura moriva dopo pochi
       secondi, perche' `start_new_session` non la toglieva dal cgroup del
       servizio e il primo `systemctl restart` la ammazzava; lo stesso valeva
       per l'aggiornamento via rete lanciato dal pulsante web, dove sarebbe
       stato peggio. E una taratura interrotta da uno spegnimento continuava a
       dichiararsi in corso.
  4.8.2 La taratura esce dalla scheda del pannello e va in una scheda sua:
       «Salva» e «Avvia taratura» erano due pulsanti vicini che fanno cose
       incomparabili — uno scrive un campo, l'altro avvia tre quarti d'ora di
       riavvii. E l'avvio pretende un campo di conferma che solo quel modulo
       manda: una richiesta capitata su quell'indirizzo non fa piu' partire
       niente.
  4.8.3 Il menu dei profili tornava sempre su «Autotune» qualunque voce si
       scegliesse. Il profilo tarato contiene **un parametro solo**, e il
       riconoscimento automatico bastava quello: siccome lo `slowdown` scelto
       dalla taratura era lo stesso del profilo di fabbrica, ogni
       configurazione risultava "tarata". Ora il profilo tarato vale solo se
       e' stato scelto, non se i valori per caso coincidono.
  4.8.4 Il modulo del pannello tagliava lo `slowdown` a 6, mentre la taratura
       arriva a provare 7 e 8: un profilo tarato su 7 sarebbe stato riportato
       a 6 al primo salvataggio, in silenzio. Due pezzi dello stesso
       programma non possono avere due idee di cosa sia un valore ammesso, e
       ora una prova confronta i due elenchi.
  4.8.5 Il menu dei profili mostra la voce **scelta**, non quella a cui i
       numeri somigliano. Si sceglieva «Personalizzata», si salvava, si
       ricaricava e compariva «FM6373 & DP32020B»: i valori erano quelli —
       «Personalizzata» non li cambia, e' il suo mestiere — ma la scelta
       spariva dallo schermo.
       Non era estetica. Il profilo veniva riapplicato *dopo* i campi del
       modulo a ogni salvataggio, anche quando la voce del menu non era stata
       toccata: si portava il PWM da 10 a 11, si premeva Applica, e tornava
       10 senza dire niente. Ora il profilo si riapplica solo se la voce
       **cambia** — la pagina dichiara al modulo quale stava mostrando — e
       modificare un numero a mano porta il menu su «Personalizzata», che e'
       esattamente quello che e' successo.
  4.8.6 Il profilo tarato riporta anche i parametri che non ha misurato.
       Sequenza: «Personalizzata», PWM a 8, salva, ricarica, «Autotune»,
       salva — e il PWM restava 8. La taratura misura **un** parametro e nel
       profilo scriveva solo quello, quindi sceglierlo dal menu cambiava lo
       `slowdown` e lasciava gli altri diciannove com'erano: una voce di menu
       che non porta da nessuna parte precisa.
       Gli altri parametri sono quelli da cui la taratura e' partita, e ora
       il profilo se lo ricorda: salva il nome del profilo di partenza e
       applicarlo vuol dire «quel profilo, con questo parametro cambiato».
       Chi ha gia' una taratura fatta non deve rifarla: finche' di profili di
       pannello ne esiste uno solo non c'e' niente da indovinare. Se invece
       la taratura e' partita da una configurazione fatta a mano, resta
       scritto anche quello e si applica solo il parametro misurato: i numeri
       scelti dall'utente non si sovrascrivono per deduzione.
  4.8.7 Un interruttore per MQTT in cima alla pagina Servizi. Spegne e
       riaccende il collegamento al broker — e con esso il ponte verso Home
       Assistant — senza toccare nient'altro: indirizzo, utente, password e
       topic restano dove sono, quindi riaccendere e' un clic e non una
       ridigitazione. Prima l'unico modo era un campo in fondo alla pagina
       Musica, dentro un modulo di undici campi che vanno risalvati insieme.
       Spegnendo, il DMD saluta: il "offline" ritenuto fa comparire in Home
       Assistant le entita' come non disponibili invece di lasciarle ferme
       sull'ultimo valore, e il thread del ponte si ferma davvero — prima
       continuava a girare a vuoto, pubblicando su un client che non c'era
       piu'.
  4.9 La pagina Rete: le reti wifi si vedono e si scelgono dal browser.
       Prima, per cambiare rete, servivano un monitor, una tastiera e un
       mouse attaccati al Raspberry — per un oggetto che sta in soggiorno e'
       una procedura assurda.
       Si parla con `nmcli` e con nient'altro: NetworkManager e' il
       proprietario della rete, e due proprietari sono peggio di nessuno. Le
       password vanno a lui, che le custodisce gia' per mestiere; nel
       `config.json` non finisce niente, quindi non c'e' una credenziale da
       esportare per sbaglio ne' da perdere. Nel registro la password diventa
       `***`.
       Il collegamento non si fa dentro la richiesta web: chi ha premuto il
       pulsante e' collegato attraverso la rete di prima, e se il cambio
       riesce la risposta non gli arriva mai. Parte un thread, la pagina
       risponde subito, e l'esito si legge riaprendola sul nuovo indirizzo —
       che la pagina elenca. Se il tentativo fallisce non si perde niente:
       NetworkManager riattiva il profilo di prima, e per questo il vecchio
       non si cancella mai prima di aver provato il nuovo.
       Non si puo' dimenticare la rete attraverso cui si sta guardando la
       pagina: sarebbe staccarsi il filo sotto i piedi, e per rimediare
       servirebbe di nuovo il monitor.
       E' la prima meta'. La seconda — l'hotspot di soccorso che si alza da
       solo quando la connessione cade, e ogni tanto riprova le reti
       conosciute — si appoggera' a queste funzioni.
  4.10 La telecamera. Passi davanti alla webcam e ti vedi sul pannello,
       ridotto a quello che un computer di quarant'anni fa sapeva mostrare.
       Gli otto colori pieni non sono una scelta di stile: sono gli unici che
       su questo pannello non sfarfallano — sta scritto da tempo in
       `nowplaying.safe_colors` — ed e' anche la tavolozza dei primi computer
       a colori. Il vincolo hardware e l'estetica voluta sono la stessa cosa.
       Le sfumature che mancano le rimette il dithering ordinato di Bayer.
       Tre aspetti a scelta dalla pagina: otto colori, verde Game Boy, grigi.
       Il carico si tiene basso in tre modi, e il primo e' il piu' importante:
       i fotogrammi in piu' **non si scartano, non si chiedono**. Uno
       scartato dopo la cattura ha gia' attraversato l'USB e il bus, e il
       risparmio e' solo di CPU; uno mai prodotto non costa niente a nessuno.
       Poi si chiede YUYV e non MJPEG, cosi' non c'e' nessun JPEG da
       decodificare. E se il pannello e' di qualcun altro — ZeDMD, Doom — la
       cattura si ferma da sola dopo venti secondi e riparte quando serve.
       Foto e GIF da due pulsanti, salvate nella libreria media: il Media
       Player le rimette sul pannello da solo, piu' avanti. Se ci sono piu'
       telecamere si sceglie dal menu, e l'elenco mostra solo i nodi che
       catturano davvero — una webcam USB ne espone due o tre, e gli altri non
       danno un fotogramma nemmeno a insistere.
       Le immagini non escono dal Raspberry: niente rete, niente MQTT. Il
       servizio parte spento, perche' e' una telecamera in soggiorno.
  4.10.1 Tre cose sulla telecamera, che adesso si chiama **Funcam** e nel menu
       sta prima dei Servizi.
       **I colori si scelgono.** Da 2 a 8 livelli per canale: 2 sono gli otto
       pieni di prima, 6 ne danno 216 — in pratica la tavolozza da 256 colori
       dell\'epoca. Un 256 esatto con tre canali uniformi non esiste: quei 256
       erano una tavolozza scelta a mano. Salire non costa niente in CPU ne\'
       sul bus; costa solo il rischio che le tinte intermedie sfarfallino, e
       l\'unico modo di saperlo e\' guardare il pannello. La regola degli otto
       colori era nata disegnando **testo**, dove i pochi pixel sfumati di un
       bordo tremano contro uno sfondo fermo: un\'immagine di telecamera e\'
       fatta tutta di mezzi toni e potrebbe comportarsi diversamente. Il
       predefinito resta 2.
       **«Device or resource busy» corretto.** Il /dev/video si apre una volta
       sola, e la chiusura del processo precedente non veniva attesa fino in
       fondo: bastava che ffmpeg avesse chiuso lo stderr perche\' la cattura si
       dichiarasse spenta, mentre il dispositivo era ancora suo. Chi riapriva
       — un clic sull\'interruttore, o la ripartenza automatica dopo una pausa
       — trovava occupato, e restava spento con un errore che sembrava un
       guasto. Ora si aspetta l\'uscita vera del processo, accensioni e
       spegnimenti passano uno per volta, e chi non puo\' bloccarsi (il ciclo
       che disegna il pannello, trenta volte al secondo) se ne va e riprova.
       **E un errore non resta li\' per sempre.** Quasi tutti i motivi per cui
       una telecamera non si apre passano da soli: si riprova con attese che
       raddoppiano fino a mezzo minuto, invece di costringere a spegnere e
       riaccendere il servizio a mano.
  5.0  Il pulsante fisico della Funcam.
       Accendere la telecamera dalla pagina Servizi voleva dire tirare fuori
       il telefono, aprire il browser, trovare la voce: per una cosa che si
       fa passando davanti al pannello e' una procedura assurda — la stessa
       obiezione, e la stessa risposta, della pagina Rete.
       Un pulsante solo, tre gesti. Un clic a telecamera spenta la accende;
       un clic a telecamera accesa scatta una foto dopo tre secondi, con il
       conto alla rovescia grande sul pannello; tenuto premuto tre secondi la
       spegne — e lo fa **mentre** il dito e\' ancora sopra, che e\' l\'unico
       modo di sapere di aver tenuto abbastanza senza contare a mente. A
       servizio spento il pulsante non esiste: non si apre nemmeno il piedino.
       Con il pulsante acceso, il servizio cambia significato: non accende
       piu\' la telecamera, la **arma**. La webcam parte spenta e resta spenta
       finche\' non la si chiama, che su un oggetto con una telecamera in
       soggiorno non e\' una comodita\', e\' il punto. Senza pulsante tutto si
       comporta esattamente come prima.
       **Dove si collega.** GPIO 25, che sul connettore a 40 piedini e\' il
       piedino 22, con una massa accanto al piedino 20 — stessa fila. Un
       pulsante normalmente aperto fra i due e nient\'altro: la resistenza di
       richiamo e\' quella interna al Raspberry. Si salda sui fori del
       connettore della Bonnet, esposti sopra perche\' lo zoccolo sta sotto:
       e\' il metodo che Adafruit documenta per questa stessa scheda, e GPIO
       25 e\' anche il piedino che usa lei per un pulsante.
       La scelta non e\' libera e il programma non la lascia libera: con la
       Bonnet montata la matrice usa 4 (o 18 con la modifica PWM), 5, 6, 12,
       13, 16, 17, 20, 21, 22, 23, 24, 26 e 27, e prenderne uno vorrebbe dire
       un pannello che smette di funzionare con la causa nell\'ultimo posto in
       cui si andrebbe a cercare. Il menu propone solo i liberi, e un valore
       fuori elenco viene rifiutato.
       `gpiozero` si installa **da un pulsante nella pagina**, come Doom, il
       Game Boy e la condivisione SMB: chi ha appena saldato un pulsante
       sotto il pannello non ha un terminale aperto, e mandarlo a cercarne
       uno vanifica il pulsante stesso. L\'installazione gira fuori dal
       servizio — apt ucciso a meta\' lascia dpkg da riparare a mano — e
       aspetta il lucchetto di apt fino a due minuti, perche\' su un Raspberry
       appena acceso ce l\'hanno spesso gli aggiornamenti automatici.
       Se il pulsante non si apre, la telecamera **resta spenta**. La prima
       stesura la accendeva "per non lasciarla irraggiungibile", ed era il
       rovescio esatto di cio\' che serve: chi accende il pulsante vuole una
       webcam spenta finche\' non la chiama, e rispondere a un guasto
       lasciandola accesa in soggiorno per giorni e\' la peggiore delle
       interpretazioni. A non lasciarla irraggiungibile ci pensa la pagina,
       che adesso ha i suoi due comandi — accendi e spegni — utili comunque
       per quando non si e\' davanti al pannello.
  5.0.2 Il pulsante per installare `gpiozero` era nascosto dietro la spunta
       «Pulsante fisico»: per installare la libreria bisognava prima accendere
       una funzione che senza quella libreria non parte. Al contrario, e
       trovato usandolo — la 5.0.1 sembrava non avere affatto quel pulsante,
       e il servizio acceso faceva partire la webcam come sempre, che era il
       comportamento giusto per una spunta spenta ma sembrava un guasto.
       Adesso la scheda «Pulsante fisico» c'e\' sempre, e si legge nell'ordine
       in cui servono le cose: cosa fa, la libreria con il suo pulsante di
       installazione, dove si salda, e infine la spunta per accenderlo. Solo
       i comandi «accendi/spegni» restano nascosti finche\' il pulsante non e\'
       attivo, perche\' senza non farebbero niente.
       La spunta e il piedino hanno un modulo proprio, che scrive due chiavi e
       basta: `api_telecamera` riscrive tutti i campi che riceve, quindi una
       spunta dentro quel modulo avrebbe azzerato dispositivo, risoluzione e
       aspetto. E\' la stessa lezione del profilo del pannello nella 4.8.5.
  5.0.3 «non funziona: Error muxing a packet… Immediate exit requested» non
       era un guasto: era ffmpeg che **salutava**. Il codice -1414092869 e\'
       il suo AVERROR_EXIT, cioe\' "mi hanno chiesto di uscire subito" — e a
       chiederglielo eravamo noi.
       Il difetto stava nel giudizio: trattavo "c\'e\' del testo su stderr"
       come "e\' fallito". Ma ogni chiusura regolare ne stampa. Quindi ogni
       spegnimento del servizio, e soprattutto **ogni pausa automatica**
       — quella che ferma la cattura quando nessuno guarda, cioe\' il
       funzionamento normale — lasciava in pagina un errore mai avvenuto e
       faceva scattare l\'attesa prima di riprovare. Attesa che raddoppiava a
       ogni pausa, fino a mezzo minuto: la telecamera diventava sempre piu\'
       lenta a tornare, con scritto accanto un motivo falso.
       Adesso una chiusura chiesta da noi non viene nemmeno esaminata, e di
       quello che ffmpeg stampa si scartano i saluti noti: se non resta
       niente, non e\' successo niente. Se invece resta qualcosa, in pagina va
       **una riga sola** — quella che spiega — invece di quattrocento
       caratteri di chiacchiere del muxer.
  5.1  Il servizio arma, non accende. Sempre.
       L'interruttore nella pagina Servizi non fa piu\' partire la telecamera:
       dice che la si **puo\'** accendere. La ripresa parte solo quando
       qualcuno la chiama — il pulsante fisico, oppure i due comandi nella
       pagina Funcam, che adesso ci sono sempre. A servizio spento non
       succede niente: ne\' dal pulsante, ne\' dalla pagina.
       Fino alla 5.0.3 questo valeva **solo** con la spunta del pulsante
       fisico attiva; senza, il servizio accendeva la ripresa come una
       sorgente qualsiasi. Era un errore di impostazione, non un difetto di
       codice: legava il momento in cui una webcam in soggiorno si accende a
       una casella che riguarda tutt\'altro — se un pulsante e\' stato saldato
       o no. Su una telecamera *quando si accende* e\' la domanda importante,
       e la risposta non puo\' dipendere da un dettaglio di cablaggio.
       La spunta «Pulsante fisico» resta, ma adesso decide una cosa sola: se
       aprire il piedino per leggere un pulsante. Niente di piu\'.
  5.2  Audio: il pannello guadagna una voce.
       Serve una scheda audio USB, e non e\' un ripiego: la libreria della
       matrice si prende il blocco PWM del Raspberry, che e\' lo stesso che fa
       suonare l\'uscita jack. O si accende il pannello o si accende l\'audio
       interno — quindi l\'audio passa dall\'USB, sempre.
       Tre cose distinte, perche\' rispondono a domande distinte.
       *Le notifiche.* Quando una sorgente prende il pannello — e solo in quel
       momento, non finche\' ci resta — si sente il file scelto per lei nella
       pagina Servizi, preso dalla libreria media. Media, rolling banner e
       rifiuti non ne hanno: i primi due il pannello lo prendono di continuo, e
       un campanello a ogni foto sarebbe un tormento.
       *I giochi.* Invaders e Breakout hanno dodici effetti a onda quadra
       scritti per loro, che stanno in `suoni/` dentro il programma e non nella
       libreria media: sono parte del gioco, non roba da scegliere.
       *Doom.* Suona con la sua colonna sonora, dalla sua uscita ALSA. E\'
       l\'unico suono continuo del sistema, ed e\' anche l\'unico che pesa
       davvero sul bus: per questo ha una levetta tutta sua.
       Nessuna dipendenza nuova: a scrivere sulla scheda e\' ffmpeg, che c\'e\'
       gia\', col muxer `alsa` e il dispositivo `plughw` — che a differenza di
       `hw` converte frequenza e formato al volo, cosi\' un mp3 a 44,1 kHz esce
       anche da una chiavetta che sa fare solo 48 kHz.
       Un suono per volta: se ne arriva un secondo mentre il primo suona, viene
       **scartato**, non messo in coda. Una coda vorrebbe dire sentire il
       campanello di una notifica mezzo minuto dopo che e\' passata.
  5.3  Il DMD diventa una cassa. Un interruttore nella pagina Now Playing e la
       musica AirPlay esce davvero dalla scheda audio, invece di essere solo
       raccontata sul pannello.
       Fino a ieri `setup_nowplaying.sh` mandava l\'audio di shairport-sync
       nella scheda **fittizia** del kernel: dei brani si prendevano i
       metadati e il suono si buttava, perche\' non c\'era niente da cui farlo
       uscire. Con la scheda USB quella scelta non ha piu\' motivo di esistere,
       e cambiarla e\' una riga di `/etc/shairport-sync.conf`.
       Riguarda **solo AirPlay**, e va detto: Spotify racconta un brano che
       sta suonando su un altro dispositivo, e da un racconto non esce audio.
       Prima di scrivere si prova la scheda per davvero, in 44100 stereo e in
       accesso esclusivo, che e\' il formato di AirPlay: se non lo regge, non
       si tocca niente e il motivo si legge subito. Meglio un interruttore che
       non scatta di una cassa AirPlay che non suona piu\' e nessuno sa
       perche\'. La configurazione si modifica in un punto solo, perche\' nello
       stesso file c\'e\' la password del broker MQTT.
       A shairport si da\' `hw:`, ai nostri avvisi resta `plughw:`. Sembra
       un\'incoerenza: `plughw` mette un convertitore davanti alla scheda, ed
       e\' giusto per un mp3 qualunque, mentre shairport la frequenza la
       gestisce da se\' e la scheda vuole vederla com\'e\'.
       Mentre suona la musica gli avvisi dei servizi **tacciono**: la scheda e\'
       di shairport-sync, e comunque un campanello sopra il brano non lo vuole
       nessuno. Le notifiche sul pannello si vedono lo stesso. Doom, per la
       stessa ragione, parte muto — deciso da noi, invece di lasciare che SDL
       fallisca l\'apertura con qualche secondo di errori a inizio partita.
       Corretto un difetto della 5.2: la scelta automatica dell\'uscita
       prendeva l\'ultima scheda dell\'elenco, e su una macchina con Now Playing
       installato l\'ultima puo\' benissimo essere quella fittizia. Il risultato
       era silenzio perfetto senza un solo errore da leggere, che e\' il modo
       peggiore in cui una cosa possa non funzionare. Adesso la scelta
       automatica la salta, e nell\'elenco compare per quello che e\'.
       Degli errori di ffmpeg si mostra la **prima** riga e non l\'ultima: con
       `-v error` stampa prima la causa e poi la conseguenza, e l\'ultima riga
       — "Error opening output device" — e\' proprio quella che non dice
       niente.
       Due pulsanti di form diversi nella stessa scheda stavano attaccati: il
       margine che li stacca ce l\'ha il singolo tasto, e `form.inline` lo
       azzera. Adesso lo stacco lo mette la riga che li contiene. Succedeva in
       Impostazioni (Applica / Prova il suono) e in Funcam (foto / gif); nel
       Radar la coppia Aggiungi / Dimentica era incolonnata invece che
       affiancata, e passa nella stessa riga.
  5.4  **Cerchio spara, e non esce piu\'.** Era l\'ultimo posto in cui il tasto
       B del pad chiudeva una partita. La 4.5.3 aveva tolto quel significato
       al Game Boy, dove B appartiene al gioco; nei giochi interni era
       rimasto, con la motivazione — scritta nel codice — che "chi ce l\'ha
       nelle dita da Doom non deve reimpararla". La motivazione era **falsa**:
       in Doom cerchio e\' `usa`, non l\'uscita. Su un pad i quattro tasti
       frontali stanno sotto le stesse dita, e uno di loro non puo\' portare
       via la partita. Per uscire restano Select e PS, che si premono apposta.
       **Il pulsante di prova dell\'audio non inganna piu\'.** Suona anche a
       "Suono acceso" spento, ed e\' voluto — serve a decidere se accenderlo.
       Ma diceva solo "Suono inviato alla scheda": si provava, si sentiva il
       tono, e si concludeva che l\'audio funzionasse. Poi avvisi e giochi
       restavano muti, senza che il motivo fosse scritto da nessuna parte.
       Adesso, a interruttore spento, il riquadro lo dice **prima** di provare
       e il messaggio della prova lo ripete dopo.
       Le prove dei suoni montavano i giochi a mano, quindi non dicevano
       niente sul collegamento vero — quello che `apri_sessione` fa aprendo la
       partita, cioe\' esattamente il punto in cui il suono poteva mancare.
       Ora una partita vera gira dentro la prova e si controlla che gli
       effetti arrivino a ffmpeg.
  5.5  **Doom non poteva suonare, e l\'avevo scritto io nel Makefile.**
       La 5.2 ha aggiunto la levetta "Audio di Doom" e un manuale che
       spiegava come funzionava. Non funzionava: nel Makefile, in cima, c\'era
       scritto da anni "non vuole SDL e non fa suono", e infatti nessun modulo
       sonoro veniva compilato. `-nosound` era ininfluente, e le variabili
       `SDL_AUDIODRIVER`/`AUDIODEV` non le leggeva nessuno perche\' SDL non era
       collegato. Ho dichiarato una funzione senza verificarla.
       doomgeneric il modulo ce l\'ha — `i_sdlsound.c` e `i_sdlmusic.c`, quelli
       di chocolate-doom — e lo cerca sotto il nome `DG_sound_module` quando
       FEATURE_SOUND e\' definito. Adesso il Makefile lo compila se trova SDL2
       e SDL2_mixer, e se non li trova compila muto come prima invece di
       fallire: una libreria mancante non deve impedire di giocare.
       Serve una **ricompilazione** sul Raspberry, che l\'aggiornamento via
       rete non fa apposta. La pagina Doom se ne accorge da sola: guarda cosa
       ha collegato il binario, non cosa dice il sorgente, e lo dice a chi
       l\'audio di Doom l\'ha chiesto. E il controllo del binario vecchio
       adesso guarda anche il Makefile, non solo il `.c`: questa versione
       cambia **solo** il Makefile.
       **Breakout aveva pochi suoni**, e in parte era vero per costruzione —
       misurati 83 al minuto contro i 291 di Invaders. Ma mancava anche
       qualcosa: l\'effetto `livello` esisteva dalla 5.2 e non lo suonava
       nessuno (lo chiamava solo Invaders), quindi finire un muro passava in
       silenzio. Ora c\'e\', c\'e\' il lancio della palla, e soprattutto i
       mattoni hanno **una nota per fila** che sale scavando verso l\'alto:
       e\' il suono con cui il Breakout del 1976 diceva a che punto eri
       arrivato. Da 83 a 131 suoni al minuto, e non tutti uguali.
       **Il Game Boy suona.** Non con effetti nostri: con la sua APU, emulata
       da PyBoy, che con `sound_emulated=True` calcola i campioni senza aprire
       nessun dispositivo e ce li lascia leggere a ogni tick. Li mandiamo a
       ffmpeg come tutto il resto. Si raccolgono anche dai fotogrammi che non
       vengono disegnati: il video si puo\' saltare, l\'audio no. Segue la
       levetta degli effetti dei giochi, e tace quando la scheda e\' della
       musica AirPlay.
  5.5.1 **La ricompilazione di Doom falliva** con `multiple definition of
       I_InitTimidityConfig`, in fondo, dopo due minuti di attesa.
       Non era un difetto della libreria: era il Makefile che non ricompilava
       abbastanza. La 5.5 aggiunge `-DFEATURE_SOUND`, e quella flag cambia il
       **significato** dei sorgenti — `dummy.c` definisce uno stub di
       `I_InitTimidityConfig` proprio quando FEATURE_SOUND non c\'e\'. Ma
       nessun `.c` era cambiato, quindi make considerava tutti gli oggetti
       aggiornati e ricompilava solo i quattro file nuovi. Al collegamento si
       incontravano lo stub vecchio e la funzione vera.
       Adesso gli oggetti dipendono anche dalle **opzioni**: le opzioni in uso
       si scrivono in un\'impronta dentro la cartella di compilazione, e
       cambiarle rende vecchio tutto. Si ricompila una volta sola, e le
       compilazioni successive restano incrementali.
  5.6  Due difetti dell\'audio, con la stessa radice: **come il PCM arriva
       alla scheda**.
       *Il Game Boy suonava in ritardo.* Il muxer `alsa` di ffmpeg non accetta
       nessuna opzione e apre un buffer fisso di 32768 campioni: a 48 kHz sono
       **0,68 secondi**, piu\' i 340 ms del tubo. Per un avviso non conta
       niente, in una partita si sente eccome. Adesso si usa `aplay`, che il
       buffer lo prende come argomento — 80 ms — e il tubo si stringe a 16 KB.
       `aplay` sta in `alsa-utils`, lo stesso pacchetto di `alsamixer` che il
       manuale fa gia\' usare; se manca si ripiega su ffmpeg, perche\' in
       ritardo e\' meglio che muto.
       *Breakout aveva ancora suoni muti.* La causa era la regola "uno per
       volta": un processo per effetto, una scheda ALSA che sta in mano a un
       programma alla volta, e il secondo suono ravvicinato buttato via. Su
       Breakout se ne perdeva circa un quinto.
       Ora durante una partita c\'e\' un **mixer**: un riproduttore solo, aperto
       quanto dura la partita, e gli effetti sommati in memoria. Si
       sovrappongono invece di annullarsi, e partono nel blocco successivo —
       23 ms invece dei 150-300 ms che costava avviare un processo. Vive solo
       mentre si gioca: a pannello fermo non tiene occupata la scheda.
       Il ciclo che scrive ha un freno suo. Il ritmo lo detta la scheda audio,
       perche\' scrivere su un tubo pieno blocca; ma se il riproduttore
       consumasse piu\' in fretta del tempo reale il ciclo girerebbe a vuoto, e
       su un Pi la CPU bruciata sono righe chiare sul pannello. L\'ha trovato
       una prova, non il pannello.
  5.6.1 **Il mixer della 5.6 non e\' mai partito.** `sources/giochi` importava
       `suoni` dentro una funzione e non a livello di modulo: le due chiamate
       nuove — quella che apre il mixer con la partita e quella che lo chiude —
       riferivano un nome inesistente e sollevavano `NameError`. Il mio
       `except Exception` lo raccoglieva, stampava una riga nel registro e
       tirava dritto, quindi il gioco funzionava e gli effetti tornavano alla
       strada vecchia, quella che ne butta uno su due.
       Misurato sul percorso vero: **54% degli effetti perso** in nove secondi
       di Breakout. Adesso zero.
       Le prove non l\'avevano visto perche\' chiamavano `effetti_avvia`
       direttamente, mai passando da `apri_sessione`. Ora una partita vera si
       apre dentro la suite e si controlla che il mixer sia acceso — e che si
       spenga da solo quando la partita finisce.
       La lezione e\' sul `try/except`: avvolgere una chiamata nuova per non
       far cadere il servizio ha trasformato un errore rumoroso in una
       funzione che semplicemente non c\'era.
       **Il Game Boy spariva dal giro del tasto Start.** In `elenco_ciclo`
       c\'era un `return` anticipato quando "Doom nel giro" era spento, e si
       portava via anche il Game Boy: due caselle indipendenti nella pagina,
       una sola condizione nel codice. Chi toglieva Doom dal giro si ritrovava
       PyBoy fuori, senza nessun rapporto fra le due cose. Difetto vecchio, non
       della 5.6, ma il sintomo e\' identico.
  5.7  **L\'orologio compariva fra un gioco e l\'altro.** Nel giro del tasto
       Start, dopo Doom, il pannello tornava all\'orologio per qualche secondo
       e solo dopo partiva il Game Boy. Non era lentezza da sopportare: era
       l\'ordine di due righe. `apri_sessione` chiedeva la presa del pannello
       **dopo** aver avviato il processo, e avviare PyBoy vuol dire caricare
       Python, numpy e PIL piu\' la ROM — secondi, non millesimi. In quei
       secondi la partita precedente aveva gia\' mollato il pannello e la nuova
       non l\'aveva ancora preso: l\'arbitro lo dava a chi c\'era, cioe\'
       all\'orologio.
       Adesso la presa arriva **prima** dell\'avvio, e se l\'avvio fallisce si
       molla. Lo stesso schema c\'era in Doom, dove il binario parte in un
       attimo e non si vedeva: corretto anche li\', perche\' era sbagliato
       uguale.
       E il pannello non resta fermo sull\'ultimo fotogramma della partita
       precedente: durante il caricamento compare una schermata "GAME BOY" con
       il nome della cartuccia. Chi guarda sa che sta partendo qualcosa.
       **Documentazione allineata.** `docs/README.it.md` dichiarava ancora
       "DMD Controller 1.10" e ripeteva una descrizione del progetto ferma a
       quaranta versioni fa: adesso e\' soltanto l\'indice dei manuali. Nel
       manuale completo entrano la scheda audio USB, le pagine web aggiunte
       dalla 5.0 in poi e la tabella delle priorita\' completa di tutte e
       undici le sorgenti.
  5.8  **I satelliti.** Il pannello avvisa dieci minuti prima che la Stazione
       Spaziale passi sopra casa, lo ricorda a cinque, e durante il passaggio
       mostra dove guardare con l\'ora che lampeggia.
       Non e\' un secondo Air Radar. Il radar racconta quello che passa perche\'
       e\' interessante saperlo; questa sorgente esiste per **far uscire in
       terrazzo al momento giusto**, e da li\' discende ogni scelta.
       *Perche\' parla poco.* Di sedicimila oggetti attivi, a occhio nudo se ne
       vedono pochissimi: serve che il satellite sia al sole mentre qui e\'
       gia\' buio. Quella condizione, piu\' la tabella dei pochi di cui
       conosciamo davvero la luminosita\', porta sedicimila a **uno o due
       eventi al giorno**. La magnitudine nei TLE non c\'e\' e la fonte
       pubblica che la dava -- i file di Mike McCants -- e\' stata ritirata:
       senza quella tabella "visibile" vorrebbe dire soltanto "illuminato", e
       un CubeSat da dieci centimetri passerebbe il controllo come la
       Stazione. Il gruppo *stations* di CelesTrak, che credevo fossero le due
       stazioni, ne contiene venti: il pannello avrebbe mandato qualcuno a
       cercare una scatoletta invisibile.
       *Perche\' avvisa prima.* Un passaggio dura fra i due e i sette minuti,
       misurati. Annunciarlo mentre succede vuol dire arrivare a cose finite.
       *Perche\' durante il passaggio cambia mestiere.* Nei minuti in cui la
       Stazione e\' in cielo il pannello non serve piu\' a ricordare: serve a
       chi e\' fuori e sta cercando. Quindi disegna l\'arco vero del passaggio
       -- da dove sorge a dove tramonta, l\'altezza sull\'orizzonte -- con il
       puntino che ci scorre sopra. Il lampeggio va a secondi pari, la fase dei
       due punti dell\'orologio: due cose che lampeggiano insieme sembrano un
       battito, due sfasate sembrano un guasto.
       Niente rete per funzionare: gli elementi orbitali si scaricano una volta
       ogni sei ore e la posizione si calcola in casa, con SGP4. CelesTrak
       chiede di non interrogare piu\' di una volta all\'ora e di fermarsi al
       primo errore HTTP, pena il blocco dell\'indirizzo: il freno e\' scritto
       nel codice e una prova lo difende.
       Le coordinate sono quelle dell\'Air Radar -- una casa sola, un posto
       solo -- e possono anche essere volutamente imprecise: spostarsi di
       undici chilometri cambia gli orari di due secondi, misurati.
       Quattro difetti trovati provando sul campo, prima che una riga
       arrivasse al pannello: un passaggio gia\' in corso spacciato per appena
       sorto; uno a cavallo della finestra buttato via; la Stazione contata tre
       volte perche\' il catalogo numera a parte i moduli agganciati; e
       soprattutto **la bisezione del tramonto che andava dalla parte
       sbagliata**, scritta pensando solo al bordo che sale. Quest\'ultimo si
       vedeva solo lanciando due volte lo stesso comando: il sorgere restava
       identico al secondo, il tramonto ballava di decine di secondi.
       Manca ancora la pagina dedicata: elevazione minima, preavviso e cadenza
       si regolano da `config.json`. Arriva nella prossima.
  5.8.1 **Il radar non vedeva aerei che passavano davvero.** Segnalato dal
       campo: aerei sopra casa, pannello muto, e premendo "interroga adesso" i
       voli comparivano subito. La catena interrogazione-disegno funzionava:
       era la **cadenza**.
       Nel ciclo l\'intervallo si contava dalla **fine della sfilata** invece
       che dall\'inizio dell\'interrogazione. `_show_all` tiene ogni aereo a
       schermo per i suoi secondi, quindi tre aerei da quindici secondi
       aggiungevano tre quarti di minuto fra un\'interrogazione e la
       successiva: chi leggeva "ogni 40 secondi" ne otteneva ottantacinque. Ed
       era un circolo vizioso, perche\' peggiorava proprio quando il radar era
       piu\' utile: piu\' aerei trovava, meno spesso guardava.
       Misurato su un caso vero, raggio 3 km in un corridoio di atterraggio: la
       probabilita\' di vedere un aereo in avvicinamento passava dall\'89% al
       66% nei momenti di traffico. Con la correzione e venti secondi di
       intervallo si arriva al 99%, e all\'87% sui sorvoli alti e veloci.
       Nella stessa riga c\'era un secondo difetto: `int(cfg["poll_interval"])`
       stava **fuori** dal `try`. Un valore non numerico in configurazione
       avrebbe ucciso il thread del radar per sempre, senza una riga nel
       registro.
       E si e\' aggiunta la cosa che mancava di piu\': la riga di stato adesso
       riporta la cadenza **misurata**, non quella configurata. Il difetto e\'
       rimasto nascosto per versioni intere perche\' nessuno poteva
       accorgersene -- la pagina dichiarava trenta secondi e nessuno mostrava i
       novanta veri.
       L\'intervallo predefinito scende da 30 a 20 secondi: con un raggio di
       pochi chilometri un aereo di linea attraversa il cerchio in meno di
       mezzo minuto, e interrogare piu\' lentamente del transito vuol dire non
       vederlo mai. Sotto i 15 non si scende comunque: e\' un servizio gratuito
       della comunita\'.
  5.8.2 **Il registro dei passaggi.** Come quello dei voli, ma con una colonna
       che cambia il senso della cosa: dentro ci finiscono anche i passaggi
       **non visibili**, con l\'altezza del Sole accanto.
       Prima i non visibili non venivano nemmeno calcolati: si scartavano
       subito. Era il filtro al posto sbagliato. La visibilita\' e\' una scelta
       di cosa **mostrare**, non di cosa **sapere** -- e con due soli oggetti
       calcolarli tutti costa niente.
       Cosi\' il registro risponde alla domanda vera, quella che altrimenti
       resta senza risposta: *perche\' stasera il pannello non ha detto
       niente?* Perche\' la Stazione e\' passata a 82 gradi alle 11:46, con il
       Sole a 21 gradi. Su tre giorni: sedici passaggi, tre visibili.
       Si scrive **a cose fatte**, non al calcolo: un passaggio previsto non e\'
       un passaggio avvenuto, e un registro che mescola le due cose non
       risponde piu\' a niente. Stessa regola del registro dei voli.
  6.0  **I satelliti sono un servizio completo.** La pagina dedicata, il
       manuale, e le due cose che mancavano al pannello.
       *Il terzo colore.* I passaggi che non si vedono sono quattro al giorno
       contro uno: mostrarli cambia il servizio da "parla una volta al giorno"
       a "parla cinque volte". Arrivano in grigio-azzurro spento, senza
       preavviso e senza lampeggio, per venti secondi attorno al culmine --
       dove l\'arco e\' piu\' bello da guardare. La riga sotto dice perche\' non
       si vede: "SOLE +21" oppure "IN OMBRA". Il colore e l\'assenza di
       lampeggio dicono da soli che non e\' un invito a uscire, ed e\' la
       differenza fra un servizio piu\' vivo e un servizio che mente.
       *Lo spegnimento.* Nel 13% dei passaggi visibili la Stazione non
       tramonta: entra nell\'ombra della Terra e sparisce di colpo a meta\'
       cielo, in tre o quattro secondi. E\' la cosa piu\' spettacolare che
       faccia. Adesso l\'istante si calcola, sull\'arco c\'e\' un taglio che
       segna il punto, la curva oltre quel punto e\' in tono minore, e negli
       ultimi quarantacinque secondi il pannello scrive "SPARISCE 21:14".
       *La pagina.* Elevazione minima, preavviso, cadenza, famiglie, le due
       caselle, l\'eta\' degli elementi orbitali, l\'elenco dei prossimi
       passaggi -- con il motivo accanto a quelli invisibili -- e i pulsanti
       del registro. Con una regola scritta nel codice: togliendo tutte le
       spunte alle famiglie ne resta una, perche\' un servizio acceso che non
       guarda niente non da\' nessun errore, resta solo muto per sempre.
       *Il manuale*, `docs/satelliti.it.md`, con il PDF.
       Numero tondo perche\' il DMD fa una cosa che prima non faceva: non
       mostra piu\' soltanto quello che succede, **dice quando uscire a
       guardare**.
  6.0.1 **Un cane da guardia per il radar**, e tre etichette che mancavano.
       Il sintomo dal campo, tre volte in tre giorni: aerei sopra casa,
       pannello muto, e premendo "interroga adesso" i voli comparivano. Due
       spiegazioni possibili, e i dati raccolti non bastavano a separarle: il
       cerchio da 3 km troppo stretto per quello che si percepisce come
       "sopra casa", oppure il ciclo del radar fermo.
       Un ciclo fermo non puo' accorgersi da solo di essere fermo: serve
       qualcuno da fuori. Adesso il ciclo lascia un **battito** a ogni giro, e
       il giro principale del servizio -- che passa una volta al secondo -- lo
       guarda. Se il battito e' vecchio piu' di quattro intervalli (e mai meno
       di due minuti: una sfilata di aerei dura, e un cane da guardia nervoso
       sarebbe peggio del difetto) il ciclo viene riavviato.
       Non e' una cura, ed e' importante scriverlo: il difetto, se esiste,
       resta da trovare. Ma e' una **misura**: ogni rianimazione lascia una
       riga nel registro con un orario, e la riga di stato la conta. Se quel
       numero resta a zero per settimane, il blocco non c'era e la risposta
       era il raggio.
       Nella stessa passata, una prova di fumo sui template ha trovato **tre
       chiavi di traduzione inesistenti**, li' da versioni: sulla pagina Game
       Boy due etichette mostravano il nome grezzo della chiave, e su Now
       Playing il pulsante di salvataggio si chiamava "form.save".
  6.1  **Home Assistant parla al pannello**, e i sensori smettono di mandare
       il vuoto.
       Fino a qui il DMD parlava tanto e ascoltava pochissimo: una trentina
       di topic pubblicati, e in ascolto soltanto i comandi dei propri
       interruttori. Ma in casa la cosa che sa di piu\' e\' Home Assistant --
       chi c\'e\', se la porta e\' aperta, se l\'allarme e\' inserito -- e non ha
       uno schermo in soggiorno. Il DMD ha lo schermo e non sa niente.
       Il contratto e\' piccolo di proposito: un topic, un JSON con testo,
       livello e secondi, tre livelli. La politica sta di la\', dove stanno
       gia\' le automazioni.
       **Sul livello si regge tutto**: decide il colore, il lampeggio e --
       la cosa che conta -- se puo\' interrompere una partita. `info` e
       `avviso` aspettano il loro turno; `allarme` prende il pannello con la
       stessa presa degli emulatori. Ed e\' scomodo da usare apposta: se
       diventasse il livello di tutti, il pannello sarebbe una sveglia che
       non si spegne.
       Nella stessa passata, il difetto che si vedeva solo dall\'altra parte:
       cinquanta righe al giorno di `Invalid state message \'\'` nel registro
       di Home Assistant. Un sensore `device_class: date` riceveva la
       stringa vuota quando non c\'era nessuna scadenza. Il modo corretto di
       dire "non lo so" e\' la stringa `None`. La prova che lo copre non
       legge il codice: cattura i 71 messaggi veri e li valida contro la
       dichiarazione di discovery con cui li abbiamo annunciati.
       *Lo script pronto per Home Assistant*, `docs/ha/dmd_notifica.yaml`, e
       il manuale `docs/notifiche.it.md` con il PDF.
  6.2  **Il pannello scriveva l\'ora nel posto dell\'orologio**, e MQTT
       trasloca dalla pagina Musica alla pagina Rete.
       Il primo e\' arrivato con una fotografia del pannello: il preavviso
       diceva `ISS 21:10` in alto a destra e `FRA 5 MIN` sotto, e chi l\'ha
       guardato ha capito "sono le 21:10, passa alle 21:15". Lettura
       sbagliata e inevitabile: quel numero stava nella stessa posizione,
       con lo stesso corpo e quasi lo stesso colore dell\'orologio che il
       pannello mostra tutto il resto del tempo. Non era un\'ora messa male,
       era un orario di evento nel posto dell\'orologio.
       Adesso il posto grande lo prende il **conto alla rovescia**, che e\'
       anche l\'unica cosa che serva in quel momento, e l\'ora scende sulla
       riga piccola con `SORGE` davanti. Con i due corpi diversi le scritte
       si allineano sulla linea di base, e se il nome e il conto si
       toccherebbero il conto scende di corpo invece di sovrapporsi.
       Nella stessa riga arriva la **durata**, che prima mancava apposta per
       non affollare: ci torna perche\' decide se vale la pena uscire, ed e\'
       quella **visibile** e non quella geometrica. Il passaggio delle 22:48
       del 12 settembre durava 5,9 minuti sopra l\'orizzonte e quaranta
       secondi prima di entrare nell\'ombra: il pannello scrive `PER 40 S`.
       Il secondo e\' un trasloco. Il modulo del broker era nato dentro
       *Musica* perche\' all\'inizio dal broker passavano solo i metadati di
       AirPlay; oggi ci passano gli interruttori, la luminosita\', le
       scadenze, i rifiuti e le notifiche. Cercarlo sotto "Musica" era un
       indovinello -- la domanda e\' arrivata cosi\': *dove cavolo si
       cambiano i dati di connessione mqtt?* -- e Rete e\' comunque la pagina
       che si apre quando qualcosa non si collega. Nella pagina Musica
       restano i due topic da cui arriva il brano, che li\' sono al posto
       giusto.
       Spostare un modulo di configurazione ha esattamente una trappola: i
       due moduli scrivono nella stessa sezione, e un campo assente da una
       richiesta vale il suo valore predefinito. Senza precauzioni, salvare
       il broker avrebbe azzerato in silenzio il topic di shairport. Due
       rotte separate, e due prove che lo verificano.
       Il riquadro MQTT della pagina Servizi adesso ha un **collegamento**
       alla pagina Rete, e non piu\' solo il nome scritto in una frase.
  6.3  **Un pulsante per provare le notifiche**, nella pagina Servizi.
       Nasce da una sera di prove a vuoto: le notifiche arrivavano davvero,
       ma duravano dodici secondi e chi guardava il pannello arrivava tardi;
       e per rimandarne una bisognava passare da Home Assistant, aprire
       Strumenti per sviluppatori, cercare l\'azione. Un servizio che non si
       puo\' provare da solo sembra rotto ogni volta che non lo guardi
       nell\'istante giusto.
       Il pulsante **passa dal broker** invece che consegnare dritto alla
       sorgente, ed e\' tutto il punto: cosi\' prova quasi l\'intera catena --
       broker raggiungibile, iscrizione viva, payload interpretato, disegno
       sul pannello -- invece del solo disegno. Se il broker non c\'e\', la
       notifica viene consegnata lo stesso ma il messaggio lo dice: due
       risposte diverse dicono **quale meta\' funziona**, che e\' l\'unica cosa
       che si voglia sapere da un pulsante di prova. A servizio spento non
       finge: dice che e\' spento, invece di non far succedere niente.
  6.4  **Una freccia al posto di "FRA"**, e le briciole dei Mac.
       Segnalato dal campo guardando il vetro: *«quel FRA sta proprio
       male»*. Aveva ragione per una ragione che si vede solo sul pannello --
       su un LED le parole corte in stampatello si leggono come sigle, e una
       sigla accanto a un numero sembra un\'unita\' di misura. La freccia non
       si puo\' leggere male, ed e\' due caratteri piu\' corta.
       Aggiunta una cintura di sicurezza sul conto alla rovescia: se il
       passaggio e\' gia\' sorto, l\'avviso non si disegna. Non dovrebbe mai
       succedere -- ci pensa la macchina a stati -- ma "fra 5 min" accanto a
       "sorge 22:48" quando sono le 22:49 e\' una bugia, e sul vetro una
       bugia non si distingue da un guasto.
       **Le briciole dei Mac.** Ogni volta che un Mac copia qualcosa sulle
       condivisioni lascia un `.DS_Store` e, per **ogni singolo file**, un
       gemello invisibile che comincia con `._`. Su una libreria di migliaia
       di foto raddoppiano le voci da elencare. Un giro dentro il servizio,
       ogni dodici ore, le toglie.
       Due scelte contano. La prima: si cancellano **nomi conosciuti**, non
       "tutto quello che comincia con un punto" -- una condivisione e\' di chi
       la usa, e una regola cieca si mangerebbe un `.stfolder` di Syncthing o
       un `.git` senza che nessuno capisca perche\'. La seconda: un pulsante
       **Guarda e basta**, perche\' questo e\' l\'unico punto del programma che
       cancella file dell\'utente e chi vuole sapere cosa succederebbe deve
       poterlo fare in un clic.
       Le prove hanno trovato due difetti veri prima che partissero: il giro
       di prova cancellava lo stesso le cartelle di Spotlight e del cestino
       (il pulsante che serve a non fare danni ne faceva), e la libreria non
       veniva pulita mai perche\' il percorso si leggeva dalla sezione di
       configurazione sbagliata -- senza errori e senza messaggi.
  6.5  **L\'arco del passaggio non e\' mai stato disegnato**, e il pannello
       restava congelato.
       Trovato grazie a una fotografia con dentro l\'ora esatta: alle
       22:49:17 il pannello mostrava il promemoria "fra 5 minuti" di un
       passaggio sorto alle 22:48:06. Il conto alla rovescia non era
       sbagliato: era un fotogramma di sei minuti prima, rimasto li\'.
       Il meccanismo: `_componi` costruiva il record del passaggio **senza**
       l\'oggetto orbitale, e la schermata dell\'arco -- quella che serve a
       chi e\' in terrazzo e sta cercando -- faceva `passaggio["sat"]` e
       sollevava `KeyError: \'sat\'`. Ma `_stato` era gia\' scritto a
       "adesso" **prima** del disegno: la sorgente continuava a dichiararsi
       attiva, nessun\'altra poteva prendere il posto, e l\'ultimo fotogramma
       buono restava sul vetro.
       Quindi l\'arco non e\' mai comparso. Il segnale c\'era, e per due volte
       l\'ho spiegato via: la riga di stato della pagina Servizi diceva
       `\'sat\'`, con le virgolette, che e\' come Python scrive un KeyError.
       Tre correzioni. Il record si porta dietro il satellite. **Un disegno
       che fallisce molla il pannello**, perche\' chi non riesce a disegnare
       non ha diritto di occupare lo schermo -- ed e\' la rete che copre la
       classe, non il singolo caso. E i tre passi del ciclo hanno tre reti
       separate, perche\' prima un errore nello scaricamento o nel registro
       saltava anche il disegno.
  6.6  **Il pannello compare in Home Assistant accanto al telefono.**
       Il DMD si dichiara come tre entita\' `notify`, una per livello. In
       un\'automazione si sceglie "DMD - avviso" dalla tendina dei bersagli e
       si scrive il testo: niente script da chiamare, niente campo da
       ricordare, e **il livello e\' la scelta del bersaglio**.
       Tre topic (`dmd/notifica/avviso`) invece di un `command_template` che
       costruisca il JSON: il DMD accetta gia\' testo semplice come notifica
       valida, quindi il livello sta nel nome del topic. Una cosa in meno che
       possa avere un errore di battitura.
       Tre iscrizioni esplicite e non un carattere jolly: `dmd/notifica/#`
       coprirebbe anche il topic padre e ogni messaggio arriverebbe due volte.
       Un `livello` scritto dentro il JSON vince comunque su quello del
       topic, altrimenti uno script che pubblica sul topic generico non
       potrebbe piu\' mandare un allarme.
       Lo script resta e serve ancora: durata, colore e silenziatore. Le
       entita\' `notify` sanno mandare solo un testo -- ed e\' per questo che
       sono comode.
  6.7  **Il raggio del radar era un terzo di quello scritto**, e il sensore
       del brano in ascolto dice finalmente "non lo so".
       Il raggio: la distanza si chiedeva al provider in miglia nautiche con
       la virgola -- 3 km fanno 1,62 NM -- e il provider la tronca
       all\'intero. Un miglio: **1,85 km invece di 3**, cioe\' due terzi di
       cielo in meno in area, da sempre.
       Non l\'ha trovato una rilettura del codice, l\'hanno trovato i dati:
       nel registro di nove giorni la distanza massima e\' 1,82-1,85 km ogni
       singolo giorno, con il taglio esattamente su un miglio nautico, e le
       posizioni formano un disco pieno e non un corridoio di traffico.
       Adesso si chiede il numero intero arrotondato per eccesso e il taglio
       fine lo fa la distanza calcolata: chiedere di piu\' non costa niente,
       chiedere di meno fa perdere aerei in silenzio.
       **Il margine di cortesia.** Si guarda due chilometri piu\' in la\' di
       quanto si mostra, e gli aerei che cadono in quella fascia restano in
       memoria: la pagina Radar li elenca con la distanza vera. Nasce da una
       domanda tornata tre volte -- *"e\' passato vicino e non l\'ha visto"* --
       a cui finora si poteva rispondere solo misurando i pixel di una
       schermata di FlightRadar. Cosi\' ha una risposta invece di un\'opinione.
       **Now Playing**: quando non suona niente il sensore diceva stringa
       vuota, e in Home Assistant compariva bianco come se fosse rotto. Ora
       dice `None`, che HA traduce in *sconosciuto*. E\' l\'ultimo pezzo della
       correzione della 6.1, che allora si era fermata ai topic e non aveva
       guardato i template.
  6.8  **Aerei e satelliti escono dal pannello.** Il DMD sapeva gia\' queste
       cose e se le teneva: un registro da millesettecento voli e
       ventiquattro ore di passaggi calcolati, visibili solo sul vetro o
       nella pagina web -- cioe\' solo se eri li\' a guardare.
       Cinque entita\' nuove in Home Assistant: aerei registrati oggi (che si
       azzera da solo a mezzanotte), aerei nel raggio adesso, l\'ultimo
       passato con rotta e quota, l\'orario del prossimo passaggio della
       Stazione e quanti ne restano nelle ventiquattro ore.
       Due scelte che contano. Lo stato del passaggio e\' un **istante vero**
       (`device_class: timestamp`) e non una scritta: Home Assistant ci
       scrive "fra due ore" da solo, e un\'automazione ci si aggancia con un
       trigger sull\'ora. E negli attributi c\'e\' **l\'elenco completo delle
       ventiquattro ore** -- era la richiesta: sapere dei passaggi con un
       giorno di anticipo, non dieci minuti prima.
       Ci sono anche i passaggi che non si vedono, dichiarati come tali: sul
       pannello non vanno, ma chi costruisce un\'automazione decide da se\'.
  6.8.1 La procedura di pubblicazione sapeva tutto tranne le due cose che
       erano costate tempo davvero. La prima: dopo il push il Raspberry puo\'
       dire "sei aggiornato" per cinque minuti buoni, perche\' chiede la
       versione a una rete di cache che risponde con quella vecchia mentre su
       GitHub il file nuovo si vede gia\'. La seconda: che cosa fare quando un
       push porta piu\' versioni insieme -- un commit solo, una release sola, e
       nessun tag intermedio, che punterebbe comunque allo stato finale e
       sarebbe una bugia scaricabile.
  6.9  **Quattro segnalazioni dal campo, e tre erano comandi che mentivano.**
       Il cursore della luminosita' restava manovrabile durante il Night
       mode, dove la luminosita' applicata e' quella notturna: si muoveva,
       non cambiava niente, e faceva pensare che il pannello fosse guasto.
       Adesso e\' disabilitato nella pagina e dichiarato **non disponibile**
       in Home Assistant, con due condizioni invece di una; e un comando che
       arrivi lo stesso viene rifiutato invece che accettato e ignorato.
       Mancava un modo di spegnere il pannello: chi voleva il buio doveva
       staccare la spina a un Raspberry acceso. Adesso c\'e\' un interruttore
       che spegne **solo il vetro** -- il radar registra, le notifiche
       arrivano, la pagina web risponde -- e che vince su tutte le eccezioni
       di Sleep mode, perche\' se sono io ad aver premuto "spegni" quelle
       cortesie diventano un pannello che non si spegne.
       Il Game Boy non compariva in Home Assistant: i giochi del pannello si
       costruiscono dall\'elenco di `sources.giochi` e PyBoy non e\' li\'
       dentro, e\' un runtime a se\'. Adesso c\'e\', e parte con la cartuccia
       gia\' configurata.
       E il totale dei voli registrati esce su MQTT, contato una volta sola e
       poi tenuto a mente.
       Sotto, senza ancora farsi vedere, c\'e\' `pianeti.py`: posizioni dei
       pianeti e della Luna senza nessuna rete e senza dipendenze nuove,
       verificate contro un\'effemeride indipendente su quattro anni e quattro
       posti della Terra -- scarto massimo 2,8 primi d\'arco. E\' la base della
       finestra del cielo.
  7.0  **Il meteo.** Due finestre, e la differenza non e\' la quantita\' di
       dati ma a che domanda rispondono: al mattino il bollettino della
       giornata -- massima, minima, umidita\', pioggia, alba e tramonto --
       che risponde a "come mi vesto"; poi ogni poche ore un aggiornamento
       con la temperatura di adesso, grande, che risponde a "adesso".
       Non e\' sempre acceso, ed e\' la scelta che conta di piu\': un meteo
       fisso sul pannello smette di essere guardato dopo due giorni, diventa
       sfondo. E non prende mai il pannello a forza -- priorita\' 54, sotto
       il banner e molto sotto il radar.
       Le previsioni arrivano da Open-Meteo, che **non chiede nessuna
       chiave**: non e\' una comodita\', e\' che non c\'e\' nessun segreto da
       custodire sul Raspberry. La posizione e\' quella gia\' configurata nel
       radar, e nel codice non ne esiste nessuna.
       Le icone sono disegnate con cerchi e linee invece che caricate da
       file: a trenta pixel un PNG scalato e\' una poltiglia. Sono meno dei
       codici meteo, perche\' due icone identiche con due nomi diversi
       sarebbero una bugia grafica.
       Ci sono anche le **allerte**, e come si sia scelta la fonte vale quanto
       la funzione: sulla carta le tre strade possibili erano tutte incerte --
       MeteoAlarm risultava aver dismesso il feed, MeteoGate non dichiarava
       l\'accesso libero, il repository del Dipartimento si definiva in fase di
       caricamento. Invece di indovinare si e\' chiesto, con tre `curl` dal
       Raspberry: il feed dato per morto risponde 200, l\'API per posizione no.
       Nessuna delle due cose stava scritta da nessuna parte.
       L\'avviso prende tutto il pannello e compare quando arriva, poi vive in
       una tacca nell\'angolo: uno che ricompare ogni minuto smette di essere
       un avviso in mezza giornata. La regione si sceglie a mano, e senza
       regione non si mostra **niente** -- non tutto: l\'allerta di un\'altra
       regione non e\' un\'approssimazione, e\' un allarme falso.
       Corretti i **nomi lunghi dei satelliti**, che finivano sopra l\'arco del
       passaggio: il troncamento a otto caratteri non era una misura, era una
       speranza. Adesso si misura, si rimpicciolisce il corpo prima di
       tagliare, e quando si taglia lo si dice con i puntini. Difetto vecchio
       quanto la funzione, mai visto perche\' l\'unico nome mai comparso era
       "ISS".
       E la **posizione** esce dalla pagina Radar. La usano in tre -- radar,
       satelliti e meteo -- e tenerla li\' la faceva sembrare una preferenza
       del radar: chi accendeva i satelliti la cercava nella pagina sbagliata.
       La migrazione copia e non cancella: una posizione persa in un
       aggiornamento vuol dire tre servizi muti e nessuna spiegazione.
  7.1  **Tre cose viste guardando la 7.0 accesa**, che e\' l\'unico collaudo che
       conta davvero: nessuna delle tre l\'avrebbe trovata una suite.
       La finestra del meteo e\' ridisegnata, e la segnalazione che pesa di
       piu\' era "non si capisce la temperatura attuale". Aveva ragione, ed era
       un difetto di impostazione: il bollettino mostrava massima e minima
       grandi al centro, che si leggevano come il dato di adesso -- e quello
       vero non c\'era da nessuna parte. Ora al centro, grande, ci sono i gradi
       di adesso con accanto l\'umidita\', salita li\' dalla riga in fondo dove
       non la guardava nessuno; in alto a destra massima e minima, piccole, con
       una freccia ciascuna, **disegnata** e non scritta perche\' un carattere
       di freccia che manca dal font diventa un rettangolo vuoto. E c\'e\'
       l\'unita\', che prima mancava del tutto, scritta una volta sola sul
       numero grande: Celsius o Fahrenheit si sceglie nella pagina, e la
       conversione si fa al momento di scrivere, cosi\' cambiarla non butta via
       la previsione gia\' scaricata.
       Tre pulsanti che si toccavano: lo stacco passa da dodici a sedici. Su
       due pulsanti corti non si era mai notato, su tre lunghi si\'.
       E una frase che era diventata falsa: la scheda del meteo diceva ancora
       che la posizione sta nella pagina Radar, dove non sta piu\' dalla 7.0.
       Il codice si aggiorna perche\' altrimenti non funziona, le frasi no --
       nessuno le compila.
  7.2  **I satelliti diventano un servizio notturno.** La segnalazione era
       "non ha senso che venga mostrato di giorno", e la causa era piu\' stretta
       di cosi\': i passaggi visibili erano gia\' confinati alla notte per
       costruzione -- visibile vuol dire illuminato mentre qui e\' buio -- e
       quello che compariva di giorno era la cartolina grigio-azzurra dei
       passaggi che ci sono e non si vedono, che di condizioni sul buio non ne
       aveva nessuna.
       Adesso c\'e\' un cancello sull\'altezza del Sole, regolabile: a 3 gradi
       sopra l\'orizzonte si apre un quarto d\'ora prima del tramonto, a 0 al
       tramonto, a 90 non si chiude mai.
       La soglia **non** e\' quella della visibilita\', ed e\' la scelta che
       conta: il preavviso scatta dieci minuti prima che il satellite sorga, e
       in dieci minuti il Sole scende di due o tre gradi. Con il cancello a -6
       sparirebbe proprio l\'avviso della prima sera.
       E ferma il vetro, non il resto: i passaggi si calcolano lo stesso, il
       registro si scrive, i sensori pubblicano, e la pagina risponde alle nove
       del mattino a "quando passa stasera".
  7.3  **La copertina del brano, e una decisione ribaltata con cautela.** Fino
       alla 7.2 la copertina non si mostrava, e il motivo scritto nel progetto
       era buono: e\' fatta quasi solo di mezzi toni, il contenuto peggiore
       possibile per un pannello S-PWM -- lo stesso motivo per cui esiste
       `safe_colors`. Quella decisione non e\' stata cancellata ma aggirata con
       uno strumento gia\' in casa: la Funcam mostra una telecamera su questo
       stesso vetro riducendo i livelli per canale, e la copertina passa dalla
       stessa riduzione. Quattro livelli di serie, due danno gli otto colori
       pieni, zero lascia com\'e\'.
       L\'altezza e\' fissa e la larghezza no, cosi\' una copertina quadrata e
       una locandina 16:9 vanno bene tutte e due senza dover scegliere fra
       tagliare e mettere le bande nere.
       Non si scarica mai dove si disegna: chiedere una copertina guarda in
       cache, mette in coda e torna subito. Due difetti trovati dalle prove --
       la stessa immagine chiesta piu\' volte con un server lento, e il limite
       dei livelli copiato dalla Funcam a otto quando la tavolozza di PIL ne
       regge 256: veniva troncata e una faccia color pelle diventava verde.
       Nessuna credenziale: l\'indirizzo di Home Assistant porta dentro di se\'
       un token firmato.
       E **la rotazione**: il brano puo\' prendere il pannello una volta ogni
       tot foto invece di tenerlo per tutto il tempo in cui suona. Il conto e\'
       sui media mostrati e il contatore c\'era gia\'. Senza Media Player acceso
       decade a "sempre": senza foto non c\'e\' niente da dividere.
  7.4  **I metadati di AirPlay smettono di passare dalla rete.** Now Playing
       non partiva: il telefono vedeva la cassa, la musica usciva, e il
       pannello restava vuoto senza un errore da nessuna parte. La causa: il
       broker di casa aveva cambiato indirizzo, la pagina web aveva aggiornato
       la configurazione del DMD, e /etc/shairport-sync.conf era rimasto a
       puntare a quello vecchio. Due file che devono dire la stessa cosa e
       nessuno che li tenga allineati.
       La domanda giusta pero\' era un\'altra, ed e\' arrivata da fuori: perche\'
       due programmi sulla **stessa macchina** si parlano attraverso un server
       di rete? shairport-sync sa gia\' scrivere i metadati in una pipe locale,
       e i codici a quattro lettere che ne escono sono gli stessi che il DMD
       gestisce da sempre. Niente indirizzo, niente password, niente da tenere
       allineato, e il DMD configura shairport-sync da solo al primo avvio.
       MQTT resta e continua a funzionare -- chi ha gia\' tutto configurato non
       tocca niente, e le due strade finiscono nella stessa funzione -- ma chi
       non usa Home Assistant adesso puo\' spegnerlo senza perdere la musica.
       **Breakout perdeva i suoi suoni.** Con la palla ferma sulla racchetta,
       prima del lancio, quel ramo veniva attraversato a ogni fotogramma e ci
       suonava dentro: trenta "racchetta" al secondo da 50 ms l\'uno. Era il
       ronzio continuo prima di premere fuoco, ed era anche il motivo per cui
       i mattoni non si sentivano -- il mixer tiene otto voci e restava pieno
       di copie dello stesso colpo, sommate fino a saturare. Misurato: venti
       secondi di partita erano 438 chiamate, di cui 433 di troppo. Ora sono 7.
       **La scheda audio automatica era quella sbagliata.** La regola diceva
       "l\'ultima scheda non fittizia" ed era stata scritta quando in elenco ce
       n\'erano due; su un Pi 4 le due uscite vc4-hdmi si registrano dopo la
       chiavetta USB e le passavano davanti, mandando ogni avviso in un\'uscita
       HDMI a cui non e\' collegato niente. Ora le uscite interne del Raspberry
       sono l\'ultima risorsa, non la prima scelta.
       **Di notte il DMD abbassa la voce.** Sleep mode e display spento erano
       gia\' silenziosi -- li\' il ciclo si ferma prima di arrivare al punto in
       cui il suono nasce -- ma il night mode lasciava tutto al lavoro, solo
       piu\' fioco: alle tre di notte un aereo di passaggio suonava a volume
       pieno. C\'e\' un volume notturno, predefinito zero, con la stessa forma
       della luminosita\' notturna. Vale per quello che il pannello dice di sua
       iniziativa, non per una partita, che e\' una cosa che stai facendo tu. E
       lo slider della pagina continua a mostrare il volume di giorno: lo
       stesso inganno dello slider della luminosita\' non si ripete.
       **L\'uscita musicale segue la scheda scelta in Impostazioni.**
       L\'interruttore la fotografava una volta sola: cambiando scheda dopo,
       shairport-sync restava sulla vecchia, in silenzio. Stessa malattia
       dell\'indirizzo del broker, stessa cura.
  7.4.1 **Una scheda che non sa fare 44100 Hz adesso suona lo stesso.** La
        7.4, correggendo la scelta automatica, ha finalmente puntato la
        chiavetta USB invece dell\'HDMI -- e ha scoperto che quella chiavetta
        dichiara `Rates: 8000, 48000`. AirPlay trasmette a 44100 e a
        nient\'altro, quindi in accesso esclusivo ffmpeg rispondeva "sample
        rate 44100 not available" e l\'interruttore dell\'uscita musicale si
        ridisattivava da solo a ogni salvataggio. Non era un difetto nuovo:
        era quello vecchio che diventava visibile, perche\' prima si provava
        l\'HDMI, che si apre senza protestare e non suona niente.
        Adesso, se la prova esclusiva fallisce, si riprova la stessa scheda
        con il convertitore di ALSA davanti. La preferenza per `hw:` resta
        giusta -- con `plughw:` shairport-sync non vede piu\' che cosa la
        scheda sappia fare -- ma quel dettaglio conta per la sincronizzazione
        fra piu\' casse, che con una cassa sola non esiste. L\'alternativa era
        il silenzio. E la pagina lo dice: un compromesso taciuto e\' una
        sorpresa rimandata.
        La trappola di questa correzione era il riallineamento: in
        configurazione finisce `plughw:1,0`, e un confronto che si aspettava
        `hw:1,0` avrebbe riscritto e riavviato shairport-sync a ogni avvio del
        DMD, per sempre. Una prova lo verifica su tre avvii di fila.
        **E la riga dell\'uscita musicale dice finalmente la cosa giusta.** Era
        gia\' stata riscritta una volta e mostrava ancora il dispositivo di
        shairport-sync: a interruttore spento leggevi `hw:CARD=Dummy` e
        sembrava che il DMD avesse scelto la scheda finta. Adesso nomina la
        scheda scelta in Impostazioni -- "USB Audio", non `plughw:1,0` -- in
        tutti e due gli stati, e se le due configurazioni divergono lo dice
        invece di lasciarlo indovinare.
  7.5  **Il meteo si vede.** La segnalazione era "e\' veramente raro vedere il
       meteo", e non era un\'impressione: contando una giornata intera erano
       **sette apparizioni in ventiquattro ore, 94 secondi su 86400 -- lo
       0,11% del tempo.** Praticamente mai.
       La causa era che un solo numero faceva due mestieri: `ogni_ore`
       decideva insieme quando **chiedere** i dati a Open-Meteo e quando
       **mostrarli**. Ma una previsione non cambia ogni venti minuti, e per
       rimostrarla non c\'e\' nessun bisogno di richiederla. I due orologi
       adesso sono separati: i dati si chiedono ogni quattro ore come prima,
       e il meteo prende il pannello ogni venti minuti, come fa il Rolling
       Banner.
       Misurato dopo: **72 apparizioni al giorno, l\'1% del tempo, e le
       chiamate alla rete restano sette** -- identiche a prima, perche\' il
       giro disegna quello che ha gia\' in casa. Il bollettino del mattino
       resta uno solo e alle sette; le allerte mantengono la precedenza.
       Scrivendo 0 nel campo nuovo si torna esattamente al comportamento
       della 7.4, per chi il meteo lo preferiva raro.
  7.6  **La musica AirPlay esce davvero da una scheda che non fa 44100 Hz.**
       La 7.4.1 ripiegava sul convertitore di ALSA (`plughw:`), e sul campo il
       risultato e\' stato: dispositivo aperto, nessun errore, nessuna musica.
       Il motivo e\' che shairport-sync non si limita a scrivere campioni —
       legge dal dispositivo il **ritardo** e con quello tiene la sincronia —
       e attraverso il plugin `plug` quel numero non e\' piu\' quello vero.
       La strada giusta era dire la verita\' alla scheda invece di nasconderla:
       accesso esclusivo `hw:` piu\' `output_rate` alla frequenza che la scheda
       sa fare, e il ricampionamento lo fa shairport-sync con soxr, che questa
       installazione ha compilato dentro. Provato a mano sul Raspberry prima
       di scriverlo nel codice: la musica esce.
       Ordine dei tentativi: 44100 in esclusivo, poi 48000/96000/88200 in
       esclusivo con ricampionamento, e solo come terza spiaggia il
       convertitore. Le due righe si sanno anche **togliere**: collegando poi
       una scheda che i 44100 li fa, un `output_rate` dimenticato la
       inchioderebbe a una frequenza che non le serve piu\'.
       La cassa che ci metteva dieci minuti a comparire fra i device AirPlay
       non era un guasto: e\' la cache Bonjour dell\'iPhone dopo un riavvio di
       shairport-sync. Verificato interrogando l\'mDNS dal Raspberry — si
       annuncia subito, insieme alle altre otto casse di casa.
  7.7  **La sveglia.** Il DMD sta in soggiorno, e\' acceso tutta la notte, ha un
       orologio grande e una scheda audio: tutto quello che serve c\'era gia\',
       mancava di metterlo insieme. Quattro orari con i loro giorni; quando uno
       scatta il pannello diventa un orologio che lampeggia e la scheda suona,
       finche\' non si preme il pulsante della Funcam -- che mentre squilla
       appartiene alla sveglia e non scatta nessuna foto.
       Ha **tre eccezioni che nessun altro servizio ha**, e ognuna e\' stata
       necessaria. Vince sullo Sleep mode, perche\' il ciclo principale quando
       dorme si ferma prima di interpellare l\'arbitro: una sveglia alle 7 con
       lo Sleep fino alle 8 non suonerebbe mai, cioe\' proprio nel caso in cui
       serve. Vince sul display spento a mano, perche\' spegnere il pannello e\'
       una decisione sul presente e mettere una sveglia e\' una promessa fatta
       prima per dopo. E non la tocca il volume notturno, che esiste perche\' un
       aereo alle tre non merita di svegliarti -- mentre una sveglia si mette
       apposta per farlo.
       Resta dentro una regola sola: ad audio generale spento non suona, e il
       pannello lampeggia lo stesso.
       La regola delle tre eccezioni sta in una funzione a se\', e non e\'
       pignoleria: dentro il calcolo delle fasce sarebbe stata verificabile
       solo mettendo una sveglia vera e aspettando. Le prove fanno scorrere una
       settimana intera davanti alla sorgente e contano gli squilli -- cinque
       per una sveglia feriale, non trentacinque.
  8.0  **La sveglia diventa completa, e tre errori miei vengono corretti.**
       *Il timer.* Una sveglia si mette a un\'ora, un timer **fra quanto**: la
       pasta non scade alle 20:47. Quattro durate pronte da premere piu\' un
       campo libero, un nome facoltativo che compare sul pannello quando
       squilla, e uno solo per volta -- due timer che scadono insieme darebbero
       un unico squillo con due motivi.
       *Le partite si congelano davvero.* La 7.7 non congelava niente, con la
       motivazione che «le sveglie suonano al mattino, chi gioca a Doom alle
       sette?». La risposta e\' arrivata in una frase -- *metti che devo
       ricordarmi di scolare la pasta e mentre cucino decido di giocare a
       Doom* -- e ha demolito la premessa: una sveglia serve soprattutto
       mentre si e\' occupati a fare altro. E la stessa stesura affermava che i
       giochi interni si fermassero da soli: falso, hanno un thread loro come
       Doom e il Game Boy. Si tornava e ci si trovava morti in tutti e tre i
       casi. Adesso Breakout e Invaders si congelano con una variabile, i due
       processi esterni con SIGSTOP.
       *Le caselle degli orari uscivano dal bordo su iPhone.* Non bastava
       `width: 100%`: `input[type=time]` ha una larghezza minima propria -- il
       selettore nativo di iOS -- e una colonna di grid nasce con `min-width:
       auto`, cioe\' "non stringerti sotto il tuo contenuto". Il campo
       allargava la colonna, la colonna la griglia, e la griglia usciva dalla
       scheda.
       Resta un limite scritto invece che risolto: un processo sospeso non
       chiude la scheda audio, quindi con Doom che suona la sveglia lampeggia
       ma non si sente. Fra una sveglia muta e una partita persa vale di piu\'
       la partita.
  8.1  **Le finestre che avevo lasciato in coda per due versioni.** La pagina
       Servizi diventa **tre schede**: Servizi, Timing, Suoni. Non tre voci di
       menu e non tre sottopagine di Impostazioni -- sono tre colonne della
       stessa tabella: se un servizio e\' acceso, quando e\' acceso, che suono fa.
       *Timing* da\' a ogni servizio una fascia oraria, con il flag "sempre
       attivo" acceso di suo, e si porta dentro Night mode, Sleep mode e la
       fascia del Media Player, che stavano in tre pagine diverse. La regola
       e\' rimasta una sola: `Arbiter.consentito` era gia\' il cancello unico,
       bastava generalizzare `fasce` invece di aggiungere un secondo
       meccanismo.
       La colonna che conta pero\' non sono gli orari: e\' quella che dice se un
       servizio sta lavorando **adesso** e, se no, chi lo sta fermando. Senza,
       una fascia per servizio moltiplica per quindici i modi in cui qualcosa
       puo\' non comparire -- ed e\' gia\' successo col meteo, dove la colpa e\'
       stata data a una fascia che non c\'entrava niente.
       *Suoni* raccoglie in un posto solo le scelte che erano sparse nelle
       schede dei singoli servizi.
       **Il volume diventa uno slider**, e accanto compare il livello hardware
       della scheda -- quello che a -20 dB aveva zittito tutto per una serata
       senza che nessuna pagina lo mostrasse. Sotto il 70% la pagina dice anche
       come alzarlo.
       Nuova casella: risvegliare il display se qualcuno **apre una partita**
       durante lo Sleep. Era gia\' il comportamento, ma cablato: adesso e\' una
       scelta, accanto a quella dei frame da Batocera.
  8.2  **I suoni di Breakout, rifatti dalla parte che li faceva sparire.**
       La richiesta era netta: ripartire da capo, devono andare sempre. Il
       punto di partenza pero' non poteva essere il gioco -- misurando, la
       logica di Breakout chiede i suoi suoni e li chiede una volta sola.
       Sparivano dopo, lungo la strada, e la strada aveva tre buche.
       *Il riproduttore poteva morire senza che nessuno lo sapesse.* La scheda
       audio del DMD e' una sola. Se quando si preme Start c'e' un avviso di
       un servizio che la sta usando, `aplay` parte, non riesce ad aprirla ed
       esce. `Popen` pero' riesce sempre, quindi `avvia()` rispondeva "tutto
       bene", e il motivo vero -- *Device or resource busy* -- finiva in
       `/dev/null` perche' lo stderr era buttato via. Da quel momento ogni
       effetto della partita ripiegava sulla vecchia strada del processo per
       volta, che ne suona uno e **scarta tutti quelli che si sovrappongono**.
       Breakout i suoni li fa a grappoli -- muro, mattone e racchetta possono
       capitare dentro lo stesso frame -- e ne perdeva a manciate; Invaders,
       che li fa spaziati, quasi no. E' esattamente la differenza che si
       sentiva, ed e' il motivo per cui era sempre e solo Breakout.
       Adesso la morte del riproduttore si vede, si conta e **si ripara**: si
       riapre la scheda finche' non torna libera, per un minuto, e i suoni
       chiesti nel frattempo aspettano in coda invece di prendere la strada
       che li scartava. Quelli che aspettano piu' di mezzo secondo si buttano:
       una racchetta che arriva in ritardo non e' un suono recuperato.
       *Il cuscino era di venti millesimi di secondo.* Fra il mixer e
       l'altoparlante c'e' una coda, ed e' l'unica difesa contro un ritardo
       del thread: quando la coda finisce, la scheda mette silenzio. In ALSA
       si chiama underrun, per chi gioca e' "il suono e' saltato". La misura
       diceva 20-60 ms, e sul Pi il GIL e' uno solo -- Pillow lo tiene per
       tutta la durata di ogni operazione, e il pannello ridisegna 256x64
       trenta volte al secondo. Il cuscino adesso e' dichiarato e vale 120 ms:
       misurati dal banco, 133 ms fra il mattone e il suono. Si paga un
       ritardo che non si distingue da subito -- una cassa Bluetooth ne
       aggiunge di piu' -- e si compra un audio che una pausa di ottanta
       millesimi non buca piu'.
       *Il tetto di otto voci buttava la piu' vecchia.* Otto voci insieme
       vogliono dire otto suoni dentro 55 ms: non succede mai, quindi quel
       tetto non ha mai protetto niente e poteva solo far sparire un suono.
       Adesso e' 24, ed e' un freno di sicurezza, non una regola. Quando piu'
       suoni coincidono il blocco si abbassa quel tanto che basta invece di
       tagliare i picchi, cosi' cinque mattoni insieme si sentono come cinque
       mattoni e non come uno schiocco.
       *E l'ultimo suono della partita usciva davvero.* Il primato suona
       mentre la partita si sta gia' chiudendo, e la riga dopo spegneva il
       riproduttore: con un cuscino davanti, "la riga dopo" vuol dire sempre.
       Adesso si aspetta che la coda sia uscita.
       **I numeri, finalmente.** La pagina Giochi mostra durante la partita
       quanti effetti ha chiesto il gioco, quanti ne sono usciti davvero, la
       resa in percentuale, i buchi della scheda, le cadute e le riaperture
       del riproduttore, e le sue ultime righe di errore. "Ne salta troppi"
       adesso e' una domanda con una risposta, non un'impressione.
  8.3  **Il meteo dice di quando parla, e si fa vedere davvero.**
       *L'orizzonte.* Il pannello mostrava massima e minima senza dire a
       quale giorno appartenessero: la mattina si immagina che siano di oggi,
       la sera non si sa piu' se parlano delle prossime ore o del giorno dopo.
       E di sera erano peggio che ambigue, erano **passate**: la massima di
       oggi alle dieci di sera l'hai gia' vissuta, e la minima quotidiana e'
       quella della notte scorsa. Cronaca presentata come previsione.
       Adesso c'e' una parola accanto alle frecce -- OGGI o DOMANI -- e dopo
       il tramonto tutta la schermata passa al giorno dopo: icona,
       descrizione, estremi, pioggia, alba e tramonto vengono tutti dallo
       stesso giorno. La regola e' il tramonto vero, che sta gia' nei dati,
       non un'ora fissa: d'estate il passaggio e' alle nove e mezza, d'inverno
       alle cinque. La parola OGGI se n'e' andata dal titolo del bollettino,
       dove valeva per una schermata sola, ed e' finita dove vale per tutte e
       due.
       *E il turno bruciato.* «Sono dieci minuti che guardo il DMD e non ho
       mai visto le previsioni.» Il meteo ha priorita' 54 e il Rolling Banner
       55, e il banner coi valori predefiniti occupa il 38% della giornata.
       Il meteo segnava il turno come speso **nell'istante in cui apriva la
       finestra**, non quando il pannello era davvero suo: se in quel momento
       c'era il banner, la finestra si apriva e si chiudeva senza che nessuno
       vedesse niente, e il prossimo turno era fra venti minuti. Simulando una
       giornata: 48 comparse vere e **460 turni bruciati a vuoto**.
       Adesso il turno lo consuma `in_onda()`, un aggancio nuovo sulle
       sorgenti che il ciclo di rendering chiama quando l'arbitro assegna il
       pannello -- l'unico istante in cui si sa che qualcuno sta guardando.
       Perdere il turno costa sessanta secondi invece di venti minuti, e chi
       arriva a schermo a meta' finestra la ottiene intera invece dei tre
       secondi avanzati.
       *E il giro scende a dieci minuti*, con migrazione per chi ha ancora
       il vecchio predefinito esatto. Misurato: da 48 a 139 comparse al
       giorno, il due per cento del tempo del pannello.
       **Quello che invece non si e' fatto, ed e' la parte utile.** La
       proposta era di alzare anche la priorita' del meteo. La simulazione
       dice che, corretto il turno bruciato, passare davanti al banner vale
       **quattro comparse al giorno su 139** -- e costa banner tagliati a
       meta' frase, perche' l'arbitro rivaluta a ogni fotogramma. La
       priorita' non era la leva: era il turno.
       Minore, ma si vedeva: il puntino della previsione vecchia stava in alto
       a destra, addosso al grado della minima. Adesso sta in basso.
  8.4  **Dove NON sono i suoni di Breakout.** Versione di strumenti, non di
       rimedi: i due sospettati principali sono stati scagionati con dei
       numeri, e il terzo non si poteva nemmeno guardare.
       *Il gioco e' innocente.* La domanda giusta e' arrivata dal campo --
       «possiamo contare i contatti della palla e il numero di suoni
       emessi?». Contarli dalle stesse righe che suonano non proverebbe
       niente, quindi i contatti si rilevano dalla fisica: un mattone in
       meno, la velocita' che cambia segno, la palla riportata sul bordo.
       Quattro partite intere, tutte le vite: **510 contatti, 510 suoni**. E
       mai piu' di un suono per fotogramma, il che manda in soffitta anche
       l'ipotesi dei grappoli sommati dal limitatore.
       *Il mixer e' innocente.* Campionando i contatori durante una partita
       vera sul DMD: 90 chiesti, 90 resi, zero morti, zero riavvii, mixer
       sempre acceso -- mentre chi giocava sentiva sparire i suoni.
       *E il contatore dei buchi era cieco.* Leggeva gli `underrun!!!` di
       `aplay`, che `aplay` stampa **solo** in modalita' prolissa -- e gli si
       passava `-q`. Quello zero non poteva accendersi nemmeno con la scheda
       che restava a secco di continuo: era un contatore cieco spacciato per
       una prova, ed era mio. Adesso `aplay` va in prolisso, i buchi si
       contano davvero, e dal suo riepilogo si legge **quanto buffer ha
       concesso la scheda**: si chiedono 250 ms, ma ALSA da' quello che puo' e
       non lo dice a nessuno. Se il cuscino su cui contiamo non esiste, adesso
       si vede nella pagina Giochi accanto agli altri numeri.
       Le righe di `aplay` vengono ora divise in tre: buchi, riepilogo della
       negoziazione, errori veri. Prima un innocuo `buffer_size: 5512`
       sarebbe finito nella riga rossa della pagina come se fosse un guasto.
  8.5  **La scheda non ha mai fatto un buco: la coda si riempiva.**
       Misurato sul DMD in `/proc/asound` mentre si giocava: `state: RUNNING`
       per 58 secondi, **nessun XRUN**, e `buffer_size 12003` a 48000 Hz --
       i 250 ms chiesti, concessi per intero. Ma `delay` stava fra 229 e 263
       ms, cioe' l'anello era **pieno al 99%** tutto il tempo, piu' i 372 ms
       che poteva tenere il tubo: fino a sei decimi di secondo fra il colpo e
       il suono.
       La causa e' una riga della 8.2, mia. Il mixer si dava il ritmo con
       `time.monotonic()` -- scrivo un blocco ogni 23 ms, dopo un minuto avro'
       scritto un minuto -- e la scheda non va al nostro ritmo: gli effetti
       sono 22050 mono, la chiavetta suona 48000 stereo, e la conversione piu'
       il quarzo fanno un errore piccolo e sempre nello stesso verso. Un
       errore piccolo che si accumula riempie qualunque coda, e da li' in poi
       il ritardo e' il massimo possibile per costruzione.
       Adesso il ritmo lo detta **l'orologio della scheda**: ALSA pubblica in
       `/proc` quanti fotogrammi le restano da suonare, e il mixer smette di
       scrivere finche' non sono scesi sotto il cuscino. Il tubo passa al
       minimo che Linux concede (4096 byte, 93 ms) perche' quello che sta nel
       tubo e' ritardo che `/proc` non racconta. Misurato al banco con una
       scheda che deriva dello 0,4%: senza regolatore la coda cresce e si
       assesta al 90% dell'anello, con il regolatore la mediana cala del 31%
       e a fine corsa sta molto piu' in basso.
       **E una registrazione, per finirla.** `audio.registra_effetti` fa
       scrivere in `/tmp/dmd-effetti.raw` una copia esatta di quello che va
       alla scheda. I contatori dicono quello che il programma crede di aver
       fatto; questo dice quello che ha fatto. E' l'unico modo di rispondere
       a "questi suoni sono usciti dal DMD o no?" quando i contatori dicono di
       si' e l'orecchio dice di no.
  8.6  **Il video lo dimostra: un mattone rotto senza nessun suono.**
       Filmato del pannello, quaranta secondi, audio e immagine insieme. Il
       punteggio sullo HUD e' un testimone che non si puo' contestare: fra
       34,0 e 34,5 secondi passa da 001130 a 001140, cioe' **un mattone
       rotto**. Nello spettro dell'audio, in quella finestra, tutte e sette le
       note del gioco stanno al livello del rumore di fondo (rapporto 9-20);
       nelle finestre in cui i suoni ci sono lo stesso rapporto vale 60-500.
       Quel mattone non ha suonato.
       E non e' un caso isolato. Contando i suoni dalla loro nota, con la
       soglia tarata sulla parte buona del filmato: **racchetta 1,56 al
       secondo prima della palla persa, 0,16 dopo; muro 2,78 prima, 0,32
       dopo.** Sette secondi e mezzo di silenzio totale dal rilancio, e poi i
       suoni tornano. La segnalazione dal campo era esatta in ogni dettaglio.
       **E una causa l'ha messa la 8.5, cioe' io.** Il regolatore nuovo punta
       a tenere nell'anello della scheda un cuscino di `CUSCINO_ANELLO`
       millisecondi, e quel valore era calcolato come cuscino meno tubo: con
       il tubo al minimo faceva **30 ms**. La chiavetta del DMD lavora con
       periodi da 25 ms, e `delay` comprende anche i fotogrammi gia'
       consegnati al ferro: un bersaglio di 30 ms e' poco piu' di **un solo
       periodo** e non si raggiunge mai. Il regolatore restava in attesa fino
       a mezzo secondo e scriveva un blocco ogni tanto invece di trenta al
       secondo. La scheda a secco, il gioco muto.
       Adesso il bersaglio e' il cuscino intero -- 120 ms, quasi cinque
       periodi -- il tubo non si sottrae piu', e l'attesa massima scende da
       mezzo secondo a 150 ms, cosi' un errore dello stesso tipo non puo' piu'
       zittire niente. Una prova nuova rifiuta qualunque bersaglio sotto tre
       periodi.
  9.0  **Un gioco nuovo, uno rifatto, e due servizi ritarati sul campo.**
       Quattro cose sostanziali, tutte nate da una segnalazione di chi il DMD
       ce l'ha acceso in casa.
       *Breakout rifatto da capo, per il suono.* Per settimane e' stato
       l'unico gioco a cui mancavano degli effetti. Le misure dicevano che la
       logica li chiedeva tutti -- 510 contatti rilevati dalla fisica, 510
       chiamate -- ma quelle misure le avevo scritte io, e difendere il proprio
       codice a un certo punto vale meno che rifare la parte che ha qualcosa
       di unico. E qualcosa di unico ce l'aveva: **da dove** usciva il suono.
       Il passo di Breakout si spezza in micro-passi piu' corti di un pixel, e
       i suoni partivano da dentro quel ciclo: era l'unico gioco in cui una
       chiamata a `passo()` poteva emetterne tre o quattro, in un ordine
       deciso dalla fisica invece che dal fotogramma.
       Adesso la fisica non suona, **registra**: gli eventi finiscono in una
       lista e a fine fotogramma escono insieme, ordinati per importanza e
       senza ripetizioni. In tutto il file c'e' una sola riga che chiama
       `suona`, e una prova lo verifica leggendo il sorgente. E' diventata la
       regola del progetto, e Snake nasce gia' cosi'.
       Rifacendolo e' saltato fuori un difetto vecchio: rompere l'ultimo
       mattone e perdere la palla nello stesso fotogramma lasciava il livello a
       meta' fino al lancio successivo.
       *Snake.* Quello dei Nokia, su una griglia di **49x15** -- larghissima e
       bassa, il contrario degli undici quadrati per lato del 3310. Un serpente
       che cresce qui riempie prima l'altezza che la larghezza, quindi la
       partita e' fatta di corridoi orizzontali, e il cibo non compare **mai**
       nella riga in cui il serpente sta gia' viaggiando: su quindici righe
       sarebbe mezzo regalo.
       Si gioca con le quattro direzioni del pad. Il dietrofront si ignora, e
       si scarta al momento di muoversi e non alla pressione: altrimenti due
       tasti sfiorati dentro lo stesso trentesimo di secondo farebbero un mezzo
       giro e il serpente si morderebbe da solo senza aver percorso una
       casella. La pagina Giochi guadagna i pulsanti su e giu', perche' con due
       frecce sole dal telefono non era giocabile.
       Quattro effetti nuovi -- `mangia1/2/3` e `tonfo` -- e la nota del
       boccone **sale con il livello**: e' il modo in cui il gioco dice "stai
       andando bene" senza scrivere niente. Hanno una **ricetta** invece di
       essere wav opachi: `diagnostica/genera_suoni.py` li rifa' da frequenze e
       inviluppi.
       *I satelliti: trenta gradi invece di dieci.* Una sera il pannello
       annuncia un passaggio e il satellite risulta sopra la Spagna. Quella
       parte non era un difetto -- il preavviso e' di dieci minuti, e in dieci
       minuti un oggetto in orbita bassa percorre 4600 km: e' da li' che si
       arriva sopra l'Italia. Ma la soglia era sbagliata lo stesso: dieci gradi
       e' la regola dei radioamatori, sotto cui l'atmosfera attenua il segnale
       **radio**, e qui il ricevitore sono gli occhi di chi sta in terrazzo. A
       dieci gradi un oggetto a 420 km e' a 1390 km di distanza al suolo e
       **2,8 magnitudini piu' fioco**: tredici volte. A trenta ne perde 1,3, e
       bisogna alzare il naso invece di guardare fra i comignoli. Costa circa
       meta' degli annunci; a sessanta ne resterebbe il 16% e il servizio
       smetterebbe di esistere. La levetta c'era gia': mancava un predefinito
       pensato per gli occhi.
       *Il meteo diceva «nuvolo» mentre pioveva.* Il codice del cielo viene da
       un modello; i millimetri d'acqua caduti nell'ultima ora sono una misura,
       e non li chiedevamo nemmeno. Adesso si chiedono, e quando i due si
       contraddicono si crede al millimetro. Al contrario non si corregge: un
       codice che dice pioggia con zero millimetri puo' essere un rovescio
       appena finito. E un campo in piu' non deve poter spegnere il meteo,
       quindi se il servizio lo rifiutasse la richiesta ripiega su quella di
       prima.
       *E i testi smettono di parlare di un cabinato.* Le righe che si leggono
       nelle pagine dicevano «la tastiera del cabinato», «il pulsante sul
       cabinato», «una pulsantiera da flipper». Era il mio modello mentale, non
       la macchina di chi lo usa: un pannello su una mensola e un controller in
       mano. Adesso dicono il pad, o la tastiera collegata al DMD, o
       semplicemente il tasto che vuoi usare.
  9.1  **I suoni dei giochi: due difetti, nessuno dei due dentro i giochi.**
       Per settimane la caccia e' stata fatta dentro la logica dei giochi --
       Breakout e' stato riscritto da capo -- e non era li'. Lo ha dimostrato
       una registrazione byte per byte di quello che il DMD manda alla scheda
       durante una partita vera: **gli effetti c'erano tutti.** Venticinque
       sbuffi in 129 secondi, i contatori a 26 chiesti e 26 resi, zero
       underrun, e fra un suono e l'altro zero digitale perfetto.
       *Primo difetto: il volume.* I giochi usavano il volume generale, che si
       regola pensando agli avvisi che il pannello da' da solo, magari di
       sera: sul DMD dove il problema si vedeva era a 0,05. Nella
       registrazione ogni sbuffo aveva il picco **esattamente** 0,05 volte
       quello del suo file -- 800 su 32767 dove il file ne ha 16000 -- senza
       una sola eccezione. Intanto Doom, il Game Boy e la musica AirPlay si
       sentivano benissimo: scrivono sulla scheda per conto loro, a fondo
       scala, cioe' 26 dB piu' forte. Ora i giochi hanno la loro manopola in
       Impostazioni, predefinita a 0,90, e chi aggiorna non eredita il volume
       degli avvisi. Un effetto dura cinquanta millesimi e l'orecchio integra
       il volume su due decimi di secondo: un suono cosi' corto ha bisogno di
       ampiezza per pareggiare uno lungo.
       *Secondo difetto: il silenzio.* Fra un effetto e l'altro il mixer
       scriveva zero digitale esatto -- il 98% dei campioni della
       registrazione. Molti convertitori USB si automutano su zero e riaprono
       l'uscita con una rampa di qualche decina di millesimi per non fare il
       "plop": un effetto da settanta millesimi ci sparisce dentro quasi
       intero. Da qui il sintomo che sembrava impossibile, «quando lo sento, lo
       sento bene», e la differenza fra Snake -- che suona ogni cinque secondi
       e ne perdeva nove su dieci -- e Breakout, che suona a raffica e ne
       salvava la maggior parte. La prova che lo ha inchiodato: lo stesso beep,
       dieci volte, con in mezzo silenzio digitale oppure un fruscio
       inudibile; col silenzio non si sentiva, col fruscio si'. Adesso durante
       una partita il mixer non scrive mai zero, ma rumore bianco a -60 dBFS:
       sotto il fondo di qualunque stanza, e abbastanza perche' la scheda non
       vada a dormire. Si spegne con `audio.sottofondo` a zero.
       *E due numeri che mentivano.* La pagina diceva `buffer_ms: 544` dove il
       cuscino vero e' 250: si divideva il `buffer_size` della scheda -- in
       fotogrammi a 48000 -- per 22050. Con `plughw` aplay stampa un blocco
       per ogni anello della catena, e tenendone solo quaranta righe si
       perdeva proprio il primo, l'unico che parla del flusso che scriviamo
       noi. Quel numero sbagliato rassicurava nel momento peggiore, mentre si
       cercava un difetto di cuscino. E quattro righe di riepilogo finivano
       nel cestino degli errori: l'ultima diventava la riga rossa della
       pagina, e un flusso negoziato alla perfezione si presentava come un
       guasto.
  9.2  **La sveglia si prende il pulsante, e il timer si vede sul pannello.**
       Cinque cose trovate montando la macchina, non leggendo il codice.
       *Il pulsante non era di nessuno.* Il piedino GPIO lo apriva `start()`
       della **telecamera**, quindi esisteva solo mentre il servizio Funcam
       era acceso. Con la Funcam spenta — il caso normale di chi la webcam non
       la usa — la sveglia squillava, la pagina diceva di premere il pulsante,
       e premerlo non faceva niente: da fuori sembrava una saldatura sbagliata.
       Il pulsante invece era perfetto, tredici pressioni su tredici lette a
       servizio fermo. Adesso il pulsante e' del DMD: mentre la sveglia
       squilla e' suo, e se lo apre da sola quando nessun altro lo tiene. Se
       ce l'ha la telecamera non glielo si strappa, perche' il clic le arriva
       e lei lo gira comunque alla sveglia. Si rilascia dal ciclo principale e
       non da `zittisci`, che la chiama il callback del pulsante stesso:
       chiudere un oggetto `gpiozero` da dentro il suo gestore di eventi e' il
       modo piu' rapido di piantare un thread.
       *Il timer non si vedeva.* Si mette da una pagina web, ma la pasta si
       guarda in cucina, e in cucina l'unica cosa che si guarda e' il
       pannello. Adesso l'orologio ha in fondo una barra rossa spessa due
       pixel che **si accorcia**: una riga fissa direbbe solo che un timer
       c'e', una che si accorcia costa gli stessi due pixel e dice anche
       quanto manca, senza scrivere numeri sopra un orologio.
       *Il timer inventava un errore.* Con un conto alla rovescia in corso la
       pagina lasciava sotto i comandi per avviarne un altro: premerne uno con
       il campo vuoto rispondeva «Timer non avviato: durata non valida» mentre
       il timer stava andando benissimo. Adesso i comandi di avvio non
       compaiono proprio: c'e' il conto alla rovescia e «Annulla il timer». Un
       timer alla volta era gia' la regola, ma la si diceva sostituendo quello
       in corso; adesso ci si rifiuta, e si spiega.
       *E due cose storte nella pagina.* Il campo dei minuti e il pulsante
       Avvia stavano in una griglia meta' e meta', che per un numero di quattro
       cifre faceva un campo largo mezza scheda con il pulsante spaiato di
       fianco. Adesso hanno una riga loro: campo largo quanto serve, i due
       allineati in mezzo.
  9.3  **Le spiegazioni nelle pagine diventano una riga.**
       Un giudizio dal campo: *l'interfaccia è ottima, ma la quantità di testo
       descrittivo potrebbe non essere gradevole.* Era vero, e si misurava: due
       terzi di tutto il testo dell'interfaccia — 41.000 caratteri su 65.000 —
       erano spiegazioni, con una media di 203 caratteri l'una. Chi apre una
       pagina per spuntare una casella non legge un paragrafo: lo salta, e
       saltandolo perde anche la riga che serviva.
       Riscritti **183 testi**: media da 203 a 80 caratteri, il 61% in meno su
       quelli descrittivi e il 34% su tutto il testo dell'interfaccia. Ognuno
       dice adesso che cosa fa il comando, in una riga. Il perche' non e'
       sparito, e' nei commenti del codice — dove serve a chi lo cambia e non
       pesa a chi lo usa.
       Restano lunghe poche cose, ed e' una scelta: la taratura del pannello,
       la libreria della matrice, il cablaggio del pulsante e la preparazione
       di Doom e PyBoy. Sono le cose che si fanno una volta, con il saldatore o
       il terminale in mano, dove una parola in meno costa un pomeriggio.
       Una prova nuova tiene il tetto a novantacinque caratteri e l'elenco
       delle eccezioni scritto una per una: allungare un testo si potra'
       ancora, ma diventa una decisione dichiarata invece di un'abitudine che
       torna da sola.
  9.4  **Le pagine dicono meno, il radar ricorda di piu'.**
       *Musica, Radar, FunCAM e Audio dimagriscono ancora.* Venti spiegazioni
       tolte dove il titolo diceva gia' tutto, e qualche etichetta riscritta
       con le parole di chi la usa: «Uscita musicale (solo AirPlay)», «Usa
       cassa integrata», «Altoparlante attivo», «Volume effetti sonori
       servizi». La Funcam si chiama **FunCAM**, e della sua pagina resta una
       riga sola sul cablaggio: il pulsante va fra GPIO 25 e massa.
       *Il radar non dimenticava piu' niente, e invece dimenticava tutto.*
       L'elenco delle sigle mai tradotte — la lista della spesa di che cosa
       conviene aggiungere in tabella — viveva solo in memoria: a ogni riavvio
       del servizio la pagina tornava vuota mentre nel registro c'erano
       centinaia di passaggi senza nome. Adesso all'avvio il registro si
       rilegge e l'elenco si ricostruisce, con i conteggi veri e l'ora vera
       dell'ultimo avvistamento. Non ripassando da una regola nuova, ma dalle
       stesse funzioni che traducono un aereo mentre passa: la regola che
       distingue una compagnia da un'immatricolazione resta in un posto solo.
       *E le tabelle imparano da quello che e' passato davvero.* Da 846
       passaggi registrati sul campo sono usciti 22 aeroporti, 9 modelli e 12
       compagnie che il pannello mostrava come sigle. Gli aeroporti sono stati
       verificati uno per uno sull'elenco ICAO invece che a memoria; dei
       modelli e delle compagnie sono stati aggiunti solo quelli confermati da
       una fonte, e gli altri restano in elenco come sigle da tradurre, che e'
       piu' onesto di un nome inventato. Dopo l'aggiunta, degli aeroporti del
       registro non ne resta ignoto **nessuno**.
       Le impronte delle tabelle precedenti entrano in `lookup.DISTRIBUITI`,
       che e' la riga senza la quale l'aggiornamento arriverebbe con le
       tabelle vecchie e tutto questo non si vedrebbe.
       *E i manuali dicono di nuovo la verita'.* Dieci su diciassette erano
       rimasti indietro e in un paio di punti mentivano: la tabella delle
       priorita' nel manuale completo ne elencava undici su quindici -- senza
       sveglia, notifiche, satelliti e meteo, cioe' proprio quelle aggiunte
       dopo che la tabella era stata scritta -- e la riga sul pulsante della
       sveglia mandava a cercare una casella della FunCAM che non c'entra piu'.
       Adesso raccontano Snake, il volume separato dei giochi, il fruscio che
       tiene sveglia la scheda, la sveglia che si prende il pulsante, la barra
       del timer, i trenta gradi dei satelliti, la pioggia del meteo e le
       tabelle delle sigle. I PDF sono rigenerati.
  9.5  **Le notifiche stanno ferme, dentro una cornice, e hanno una voce.**
       *Il sistema di visualizzazione non mi fa impazzire.* Il giudizio era
       giusto e i difetti erano due, tutti e due nel posto peggiore. Un
       messaggio che non stava in una riga **scorreva** da destra a sinistra
       come il banner; e il colore del livello era quello delle **lettere**.
       Messi insieme: un allarme lungo era scritto in rosso scuro, in
       movimento e per giunta lampeggiante, cioe' da leggere aspettando che
       ripassasse l'inizio. Proprio l'allarme, cioe' l'unico messaggio per cui
       la fretta conta.
       Adesso il testo **sta fermo**, spezzato su quante righe servono e nel
       carattere piu' grande in cui ci sta: una riga a 32 px, due a 29, tre a
       18, quattro a 13. Si parte dal grande e si scende, cosi' un messaggio
       corto resta corto e grande invece di rimpicciolirsi per uniformita'.
       Le parole non si spezzano mai a meta'.
       Il livello lo porta una **cornice di due pixel** e non piu' il testo,
       che resta bianco: la gravita' si vede da lontano e le lettere si
       leggono da vicino, che sono due lavori diversi e prima li faceva un
       colore solo. Dell'allarme lampeggia **solo la cornice** — prima
       lampeggiava tutto, e meta' del tempo il messaggio non c'era.
       Quello che non ci sta nemmeno a quattro righe **si taglia, con i
       puntini a dirlo**, e per intero resta nella pagina web. Un testo che
       non entra in 256x64 non diventa leggibile scorrendo: diventa lento.
       *E ogni livello ha il suo campanello.* Era l'assenza piu' strana del
       progetto: le notifiche erano l'unico servizio a cui un suono non si
       poteva dare, e sono l'unica cosa del pannello che succede mentre non lo
       stai guardando. L'impianto c'era tutto, mancava la voce nell'elenco.
       Adesso in *Servizi -> Suoni* ci sono tre righe -- info, avviso,
       allarme -- e si scelgono come quelle di tutti gli altri servizi. Tre e
       non uno perche' un campanello solo direbbe «e' successo qualcosa» e
       obbligherebbe ad alzarsi per sapere che cosa.
       In elenco entrano i tre livelli, non «notifiche»: se ci fosse anche la
       voce generica, il gancio del runtime suonerebbe una seconda volta a
       ogni messaggio. Un suono che non parte -- scheda occupata, file
       sparito -- non si porta via la notifica: il pannello la mostra lo
       stesso.
  9.5.1 I tre selettori sonori delle notifiche dicono anche da dove arriva il
       messaggio: «Notifica · info — MQTT / Home Assistant», e cosi' avviso e
       allarme. Nell'elenco dei suoni tutte le altre righe sono servizi del
       pannello, che si sa gia' che cosa fanno; queste tre sono le uniche che
       vengono da fuori, e senza dirlo si fa presto a chiedersi che cosa
       siano.
  9.6  **Venti sigle nuove, e il motivo per cui le altre venti non si vedevano.**
       Dalla pagina Radar e' arrivato un elenco di quaranta sigle mai tradotte.
       Guardandolo e' venuta fuori una cosa piu' interessante della richiesta:
       **la maggior parte c'erano gia'**. Tutti e sei gli aeroporti -- Paderborn,
       Marsa Alam, Baku, Hahn, Chengdu Tianfu, Zhengzhou -- cinque modelli su
       sette e nove compagnie su ventisette stavano nel pacchetto dalla 9.4, e
       sul pannello continuavano a comparire come codici.
       Il motivo sta in una riga. `lookup.DISTRIBUITI` tiene le impronte delle
       tabelle che abbiamo distribuito: una copia dell'utente che corrisponde a
       una di quelle non e' mai stata toccata e si puo' sostituire; una che non
       corrisponde a **nessuna** vale come lavoro suo e si lascia stare. Nella
       9.4 le tabelle sono cambiate ma la loro impronta non e' entrata in
       elenco, e da quel momento si sono comportate come se le avesse scritte
       lui: gli aggiornamenti successivi le hanno lasciate dov'erano. Adesso in
       elenco ci sono anche le tabelle della 9.4-9.5.1, e una prova nuova
       confronta ogni tabella con quella distribuita prima: se e' cambiata
       pretende l'impronta vecchia in elenco, se e' rimasta uguale pretende che
       non ci sia -- perche' dichiarare vecchio il modello attuale vorrebbe
       dire sostituirlo con se stesso a ogni avvio. E' la dimenticanza che si
       fa in silenzio: il pacchetto e' giusto, e ad arrivare storto e' solo
       quello che si vede.
       *E le sigle che mancavano davvero sono venti.* Diciotto compagnie --
       Aeroitalia, flynas, Air Cairo, Corsair, BA CityFlyer, Dan Air, Electra,
       Cargo Air, Norwegian Air Sweden, 2Excel, Arcus Air, e sette operatori
       d'affari fra Italia, Germania, Francia e Malta -- e due modelli, il
       Tecnam P92 Echo e l'Alpi Pioneer 300, che sono due ultraleggeri italiani
       e spiegano da soli perche' passassero di li'.
       Ognuna verificata su due fonti indipendenti che dicono la stessa cosa,
       e non sulle liste di Wikipedia, che su questo sono vecchie: danno AEZ a
       un operatore statunitense chiuso da anni invece che ad Aeroitalia, e CFE
       al nome che BA CityFlyer aveva prima del 2007.
       In tutto sono ventitre': un secondo elenco, letto una sera dopo, ne ha
       portate altre tre -- Executive Jet Management, Air Horizont e
       l'aeroporto di Long Island MacArthur, entrato da una rotta e non da un
       aereo di passaggio.
       *E l'elenco delle sigle da tradurre dice quante ne sta nascondendo.* La
       pagina ne mostra quaranta e in memoria ne tiene cinquecento: oltre la
       quarantesima sparivano senza dirlo, e lo si e' visto proprio adesso --
       fra i due elenchi, tre codici nuovi ne hanno spinti fuori tre vecchi
       dal fondo. Adesso sotto la tabella c'e' scritto quante sono in tutto.
       Il pulsante che le aggiunge al file le ha sempre prese tutte, anche
       quelle non mostrate: era il numero a mentire, non il comando.
  9.7  **Le tabelle si fondono, e il pulsante smette di essere una trappola.**
       La 9.6 ha rimesso le impronte in elenco, e sul pannello non e' cambiato
       niente: le stesse sigle di prima, comprese quelle aggiunte mesi fa. Il
       difetto era piu' a monte, e piu' brutto.
       La regola vecchia aveva due sole uscite. Se il tuo file era **identico**
       a un modello nostro lo sostituivo tutto; se era diverso da tutti i
       modelli valeva come lavoro tuo e non lo toccavo **mai piu'**. Bastava
       una riga in piu' per cadere per sempre nel secondo caso. E a scriverla
       non eri tu: era il nostro pulsante «Aggiungi in coda al file», che
       mette un `CODICE,,` come promemoria. Da quel momento il pacchetto
       portava tabelle nuove e il pannello continuava a mostrare sigle -- senza
       un errore, senza una riga di log, senza niente. Il pulsante che aiuta
       era lo stesso che tagliava fuori.
       Adesso non si sceglie piu' fra tutto e niente: si **fonde**. Le tue
       traduzioni vincono sempre, anche quando contraddicono le nostre; del
       modello entra solo quello che nel tuo file non traduce nessuno; e i
       promemoria vuoti che finalmente hanno una risposta se ne vanno, che e'
       la ragione per cui erano stati scritti. Accanto resta una copia di
       sicurezza col suffisso `.bak`. Un file gia' a posto non viene toccato:
       niente riscritture inutili sulla scheda SD.
       Il confronto con il modello si fa **una volta per avvio** e non a ogni
       aereo: prima `ensure` rileggeva il file intero e ne calcolava l'md5 a
       ogni singola traduzione, e nessuno se n'era accorto perche' il costo
       era invisibile finche' non ci si e' guardato dentro. «Rileggi le
       tabelle» lo fa rifare su richiesta.
       Il pulsante scrive i promemoria con **il separatore del tuo file**:
       chi aveva un CSV esportato da un foglio di calcolo italiano, con i
       punti e virgola, si ritrovava due righe scritte con la virgola e quindi
       illeggibili. La fusione rispetta la stessa regola.
       *E cinque sigle nuove:* gli aeroporti di Almaty e -- di nuovo dal
       registro -- tre modelli che raccontano da soli dove vive questo
       pannello: il Magni M-24 Orion, autogiro costruito a Besnate, il CSA
       SportCruiser e il Pitts S-2. Brasov, che l'elenco dava per ignota,
       era invece gia' in tabella dalla 9.4: un'altra vittima del file
       congelato, non una sigla mancante.
  9.8  **OnAir: il pannello dice che si sta registrando.**
       Tutti gli altri servizi parlano a chi **guarda** il pannello. Questo
       parla a chi **entra nella stanza**, e non sta neanche guardando -- che
       e' la ragione per cui la luce rossa fuori dagli studi esiste da
       cent'anni. Un DMD in soggiorno puo' fare la stessa cosa senza aggiungere
       un oggetto alla parete, e puo' farla meglio, perche' sa anche scrivere.
       Quando la porta si chiude compare **ON AIR** -- fondo rosso, lettere
       nere, ferma, nel carattere piu' grande in cui ci sta -- e suona il
       campanello. Per tutta la diretta l'orologio porta un trattino rosso di
       32x2 pixel centrato in cima: sta dalla parte opposta della barra del
       timer, che e' in fondo ed e' lunga, cosi' i due segnali non si possono
       confondere. La scritta ricompare ogni due contenuti del Media Player,
       perche' chi entra dopo deve scoprirlo lo stesso. Alla riapertura
       sparisce tutto.
       *Il DMD non sa che esiste una porta.* Sa solo se e' in onda, e lo chiede
       con un interruttore: il sensore lo sceglie Home Assistant, con
       un'automazione di tre righe che trovi pronta in `docs/ha/dmd_onair.yaml`.
       Il giorno che il segnale verra' da un pulsante, da un orario o da un
       mixer, qui non cambia niente. E l'interruttore si comanda anche a mano,
       dalla pagina e a voce, quindi il servizio si prova prima di aver saldato
       qualunque cosa.
       *Il campanello suona una volta sola*, alla chiusura. Il rischio era
       concreto: il runtime ha un gancio che suona l'avviso di **qualunque**
       sorgente prenda il pannello, e con la cadenza dei media una diretta di
       un'ora avrebbe voluto dire trenta din-don. Una spia annuncia il cambio
       di stato, non lo stato. La riga che lo esclude ha un nome che lo dice,
       `suoni.SUONO_PROPRIO`, e una prova che la difende.
       *«Ogni due media» da solo non bastava.* Se il Media Player e' acceso ma
       non passa niente -- libreria vuota, fascia oraria, Night mode -- il
       contatore non avanza e la scritta non comparirebbe mai, proprio quando
       serve. C'e' anche un tetto di tempo, centottanta secondi, che si toglie
       mettendolo a zero.
       Priorita' **52**: sopra il Media Player, sotto il meteo, e mai sopra una
       partita. Chi gioca la porta l'ha chiusa lui.
       *E l'impaginazione del testo adesso vive in un posto solo.* La regola --
       prova una riga, poi due, poi tre, tieni la prima che entra, e se non
       entra taglia con i puntini -- era stata scritta per le notifiche nella
       9.5. Copiarla in OnAir sarebbe stato piu' veloce oggi e piu' caro ogni
       volta dopo: e' in `sources/testo.py`, e i due servizi la chiamano.
       *Ventisei sigle nuove*, tutte viste una volta sola: la coda lunga vera,
       quella che si e' potuta leggere solo dopo che la 9.7 aveva sbloccato le
       tabelle. Venti compagnie -- quasi tutte operatori d'affari e air taxi --
       due aeroporti e tre modelli, fra cui il Tecnam P2010 e l'Aura Aero
       Integral R.
  9.8.1 **Il testo che sbordava, e i nomi che non si indovinano.**
       *«Se il testo e' troppo lungo sborda e non lo ridimensiona.»* Quattro
       parole, e dentro c'erano due difetti, tutti e due nati dalla stessa
       scorciatoia: **contare le righe invece di misurarle**.
       L'altezza vera di una riga non e' il corpo del carattere. Un DejaVu da
       13 px disegna un blocco alto quindici o sedici quando ci sono accenti e
       lettere che scendono: quattro righe cosi' fanno 59 pixel su 58, e la
       quarta esce dal basso. La larghezza e' peggio: `spezza` non taglia mai
       una parola a meta' -- apposta, perche' una parola spezzata a caso rende
       illeggibili tutte e due le meta' -- quindi una parola sola piu' larga
       del pannello resta **una riga sola**, e una riga sola «entra» in
       qualunque impaginazione se ci si limita a contarle. Usciva di lato per
       mille pixel e niente la rimpiccioliva.
       Adesso si misura, e se non entra si scende di corpo un pixel per volta
       tagliando solo quando non c'e' piu' niente da rimpicciolire. In regalo,
       frasi che prima venivano troncate a 13 px adesso ci stanno **intere** a
       12. Vale per OnAir e per le notifiche, che condividono l'impaginatore.
       *E i nomi delle entita' non si indovinano.* Un'automazione che non
       funzionava e' costata una serata, per tre errori in fila. Il DMD
       propone `switch.dmd_onair_diretta`, ma Home Assistant puo' assegnare
       altro -- `switch.dmd_controller_in_onda` -- unendo il nome del
       dispositivo a quello dell'entita': la documentazione dava per certo il
       primo. La pagina Entita' cerca nel **nome**, non nell'identificativo,
       quindi cercando «onair» l'entita' sembrava mancare mentre c'era: si
       cerca «onda». E il nome del sensore compariva in **due** punti del file
       YAML: correggendone uno solo, l'automazione scattava regolarmente e
       spegneva **sempre**, perche' `is_state()` su un'entita' inesistente e'
       falso. Nessun errore, nessun avviso, solo una cosa che non va.
       L'automazione nel pacchetto adesso tiene i nomi in `variables`, marca
       tutte e tre le righe da correggere, e se il sensore non ha un valore
       leggibile **non spegne niente** e scrive il motivo nel registro di Home
       Assistant. Un errore di battitura deve farsi sentire.
       C'e' un manuale nuovo, `docs/onair-automazione.it.md`, che di questa
       parte racconta tutto: chi legge il sensore, i due nomi da leggere, lo
       YAML, le tre prove che isolano i tre anelli della catena, e i tre
       errori raccontati per nome.
       *E due frasi che mancavano.* Nella pagina Servizi, sotto «OnAir», si
       leggeva `services.desc.onair` invece della descrizione -- e cercandola
       e' saltato fuori che mancava anche quella della **sveglia**, da
       versioni. Una prova nuova controlla adesso le 897 chiavi scritte nei
       modelli, in italiano e in inglese: e' il tipo di difetto che non si
       vede provando il codice, perche' il codice funziona.
  9.9  **World Time: che ore sono adesso dall'altra parte del mondo.**
       Fino a cinque localita' in una banda alta dieci pixel sotto le cifre.
       Nome nel colore della data, ora in grigio chiaro, e un `+` o un `-`
       quando la' e' un altro giorno -- che e' l'informazione che l'ora da
       sola nasconde: a Roma le 05:54 sono l'una e cinquantaquattro di New
       York, ma di **ieri**.
       *Il fuso, non le coordinate.* Si salva l'identificativo IANA e non
       un'ora di scarto, perche' «New York = UTC-5» e' sbagliato per meta'
       dell'anno e sbagliato in silenzio. Le regole dell'ora legale stanno
       gia' nel database dei fusi del sistema, si aggiornano con gli
       aggiornamenti di sistema, e non chiedono rete. Il GPS e' stato
       scartato per aritmetica: tradurre una coordinata in un fuso vuole un
       archivio di poligoni da cinquanta megabyte, su un pacchetto che ne
       pesa tre. Una tendina di un centinaio di citta' riempie il campo, e
       chi sta altrove scrive il fuso a mano fra i quasi cinquecento noti.
       *Le due preoccupazioni sull'ingombro erano infondate, e si e' visto
       misurando.* Il semaforo delle scadenze occupa **sette** pixel di
       larghezza, da 219 a 225, non i 68 della sua fascia; e da y=53 in giu'
       il pannello era gia' vuoto per tutti i 256. Non serviva ne' confinare
       la banda nella larghezza dell'orologio ne' spostare le lampade.
       Le cifre salgono di cinque pixel -- sopra lo spazio c'era -- e sotto
       quei cinque pixel sono la differenza fra un carattere da otto e uno da
       dieci, cioe' fra leggere e no.
       *Quello che invece dava fastidio davvero* e' arrivato da chi ce l'ha:
       con **quattro** raccolte differenziate nello stesso giorno, l'ultima
       finiva alla riga 59, dentro la banda. Adesso la colonna sa dove deve
       fermarsi e si stringe. Con una, due o tre non cambia niente, ed e' il
       motivo per cui il difetto non si sarebbe visto provando in casa.
       Quante se ne vedono insieme dipende dalle etichette: quattro con le
       sigle corte, tre con i nomi interi, due con «LOS ANGELES». Le altre
       ruotano a gruppi ogni otto secondi, con un cambio netto -- niente
       scorrimento, che obbliga ad aspettare il giro, e niente dissolvenza,
       che su un pannello LED e' una scala di grigi. Il conto delle citta'
       per gruppo si fa sulla **piu' larga** e non sulle prime: altrimenti un
       giro su due l'ultima usciva dal bordo, e questa l'hanno presa le prove
       prima del pannello.
  9.10 L'avviso di aggiornamento. La domanda era se aggiungere un
       aggiornamento quotidiano **automatico**, e la risposta e' no: il
       controllo quotidiano c'era gia' dalla 1.5 -- ogni ventiquattro ore,
       acceso di serie -- e scriveva una riga in `ota.log`, cioe' parlava a
       nessuno. Il buco non era il controllo, era l'annuncio. Installare da
       soli, di notte, su un pannello che ha un utente solo e coinvolto,
       avrebbe risolto un problema che non c'e' e portato in casa quello che
       c'e': una versione sbagliata che arriva mentre dormi.
       Adesso l'avviso si vede in tre posti. In Home Assistant il pannello
       si dichiara come **entita' update nativa** -- "installata 9.9 ->
       disponibile 9.10", note di rilascio, pulsante -- e finisce nella
       stessa lista degli aggiornamenti di sistema, invece che in un sensore
       acceso/spento che nessuno va a cercare. Sull'orologio compaiono
       **quattro pixel verdi** nell'angolo in alto a destra, che e' il punto
       dove non c'e' mai niente: la data comincia alla riga 2, il trattino
       della diretta sta al centro, la colonna dei rifiuti sta a sinistra.
       Nel menu della pagina web c'e' un pallino.
       *Il controllo ora guarda la release pubblicata*, non la punta del
       ramo, e se l'API non risponde ricade sul metodo di prima invece di
       smettere di funzionare. La differenza non e' formale: `version.py` sul
       ramo cambia quando si fa push, anche a meta' di un lavoro, mentre la
       release esiste quando qualcuno ha deciso che quella versione si puo'
       installare. E quello che la pagina promette e' quello che si installa,
       perche' l'archivio si scarica dal **tag** e non dal ramo.
       *Il difetto che il ripristino automatico aveva creato*: funzionava, e
       proprio per questo era invisibile. Rimetteva in piedi la versione
       precedente e l'unica traccia era una riga in fondo a un log. Dal
       pannello, la mattina dopo, un aggiornamento fallito e uno mai tentato
       erano indistinguibili -- salvo che nel primo caso continui a premere
       Installa e continua a non succedere niente. Adesso l'esito finisce in
       `ota-esito.json`, che sopravvive al riavvio, e da li' in un banner
       della pagina, in un pallino rosso nel menu e in un sensore di Home
       Assistant a cui si puo' attaccare un'automazione.
  9.11 L'ora si sposta a gusto, e due bugie in meno.
       L'alzata del World Time scende da cinque pixel a **tre**, e il motivo
       si e' visto solo sul pannello vero: a cinque le cifre e la data
       condividevano tre righe. Lo stacco orizzontale fra il minuto e il
       giorno della settimana e' cinque pixel e non cambia mai, ma finche' i
       due blocchi stanno ad altezze diverse nessuno li confronta; affiancati,
       a tre metri, per un istante si leggono come una cosa sola. A tre righe
       di alzata la riga in comune e' una. Il prezzo sono due righe di respiro
       in meno sotto le cifre, otto invece di dieci -- uno squilibrio che non
       si nota, in cambio di una quasi collisione che si notava.
       *E la posizione giusta non e' la stessa per tutti*, perche' la decide
       l'altezza a cui sta il pannello e da dove lo si guarda: due cose che da
       qui non si possono sapere. Quindi c'e' un **cursore** nella pagina
       Orologio, da -12 a +12 pixel, che vale sempre e non solo con il World
       Time acceso. Lo zero e' la posizione calcolata dal programma, e il
       cursore e' uno scostamento da quella. Oltre il limite fisico -- la
       banda degli orari del mondo, il bordo -- smette di muovere invece di
       spingere le cifre dove non si leggono.
       *La tendina delle citta' diceva il falso*, ed e' venuto fuori
       cercando Seattle. Il valore salvato e' il fuso, e un fuso ha piu'
       citta': Roma e Milano, New York e Miami, adesso Seattle e Los Angeles.
       Marcando tutte le opzioni che corrispondono si ottiene un menu con due
       `selected`, e il browser tiene l'ultima -- chi sceglieva Roma tornava
       sulla pagina e trovava scritto Milano. Adesso la tendina non mostra
       niente: e' una scorciatoia che riempie la casella del fuso **mentre
       guardi**, e la casella e' l'unica cosa che il pannello legge. Questo
       chiude anche il secondo equivoco, quello per cui il campo sembrava da
       compilare a mano e la colonna «Adesso» rispondeva con un trattino.
       In tendina entrano Seattle, San Francisco e Las Vegas: `America/Seattle`
       non esiste, tutta la costa del Pacifico ha le stesse regole, ma non
       trovarle fa credere che manchino.
  9.12 Un colore diverso a ogni ora, e tre fusi insieme anche di notte.
       *Il colore* si accende dalla pagina Orologio ed e' spento di serie.
       Si sceglie la tinta e non i tre canali -- tre numeri a caso fra 50 e
       255 danno quasi sempre un grigio -- con la luminosita' sempre piena e
       la saturazione fra 0,55 e 0,80, cosi' il canale piu' basso vale almeno
       51 per costruzione. Il colore dipende dall'ora e non da un dado: resta
       lo stesso per tutta l'ora e un riavvio non lo cambia. E due ore di fila
       non si assomigliano mai, perche' la tinta avanza ogni ora dell'angolo
       aureo con una deviazione a caso: il salto sta fra 98 e 177 gradi. Il
       colore scelto a mano non si perde, e spegnendo il casuale si ritrova.
       *I fusi.* Tre citta' stavano insieme finche' erano nello stesso giorno
       di Roma: ogni segno `+` o `-` aggiunge sei pixel, e di notte Seattle e
       New York sono ancora a ieri. La banda passava da tre citta' a due che
       si alternano, e al mattino tornava a tre. Nome e ora ora stanno a tre
       pixel invece di uno spazio intero, fra le citta' ne restano almeno sei
       invece di otto, e il posto del segno si tiene sempre: il conto e' lo
       stesso a mezzogiorno e a mezzanotte. Tre citta' stanno insieme se le
       etichette fanno in tutto al massimo venti caratteri.
       *Il cursore dell'ora parte da +2* nelle installazioni nuove: il centro
       geometrico non e' il centro che si vede da sotto una mensola. Chi aveva
       gia' mosso il cursore se lo tiene.
  9.13 Il meteo al mattino, e il bollettino che non si perde piu'.
       Dalle 6 alle 9, con la configurazione di serie, il meteo stava a
       schermo 226 secondi su 10.800: il 2%, dodici secondi ogni dieci minuti
       e quasi sempre la temperatura del momento. Adesso una fascia del
       mattino, accesa di serie dalle 6:30 alle 9:00, lo fa comparire ogni due
       minuti con il bollettino della giornata: il 18% del tempo nella fascia,
       e fuori non cambia niente.
       *Il difetto:* il bollettino era dato per fatto quando la finestra si
       apriva, non quando qualcuno la vedeva. Con il Calendario, una notifica
       o lo Sleep sul pannello alle sette, si perdeva fino al giorno dopo. La
       8.2 aveva corretto lo stesso difetto per l'aggiornamento e non per il
       bollettino. Adesso riprova finche' non viene visto, per tre ore, con i
       dati gia' in mano.
       Nella pagina Aggiornamenti le note di rilascio perdono i cancelletti
       del Markdown, e il tag fra parentesi accanto al numero si vede solo
       quando dice qualcosa in piu' del numero stesso.
  9.13.1 Nella pagina Aggiornamenti le note di rilascio vanno sotto il
         pulsante Installa, non sopra. Sono lunghe -- la sezione intera del
         CHANGELOG -- e messe prima spingevano il pulsante in fondo alla
         pagina.
  10.0 **Moon.** Il pannello guarda il cielo. Di notte, a turno con il
       meteo, compare la Luna: la fase vera disegnata pixel per pixel,
       giallo panna con i suoi mari, la percentuale, CRESCENTE o CALANTE,
       quando sorge e tramonta. E quando c'e' qualcosa da dire, lo dice:
       la Luna del Raccolto -- la piena piu' vicina all'equinozio d'autunno,
       che sorge con il tramonto per diverse sere di fila -- la superluna,
       la luna blu, equinozi e solstizi con la loro luce, gli sciami di
       meteore con quello che la Luna fa alla notte del picco, e la serata
       buona: cielo buio, poche nuvole secondo la previsione, e il pianeta
       da cercare.
       *Il turno.* Uno ogni due media compare il meteo o la Luna, e si danno
       il cambio; di giorno lo spazio e' tutto del meteo. Senza media vale il
       tetto dei minuti del meteo, come per OnAir. La fascia del mattino
       resta del meteo. E il turno si consuma quando qualcuno lo vede.
       *I conti* si fanno sul Raspberry senza rete, a partire da
       `pianeti.py`, e sono stati confrontati con gli orari pubblicati e con
       un'effemeride indipendente: fasi entro 2,5 minuti, sorgere della Luna
       entro mezzo minuto, stagioni entro 10. Per arrivarci il Sole e' stato
       portato al riferimento della data: nel riferimento dell'anno 2000,
       quello di `pianeti.py`, l'equinozio d'autunno veniva con nove ore di
       scarto.
       Niente semina e raccolto secondo le fasi: e' una tradizione, non un
       effetto misurabile, e il pannello non la presenta come un fatto.
  10.1 *Il volume dei giochi vale per tutti i giochi.* Doom non lo riceveva
       affatto: doomgeneric non legge il suo `default.cfg` (e' dentro
       `#if ORIGCODE`), e registrando l'uscita con `sfx_volume 0` gli
       effetti erano identici. Adesso lo riceve con `--volume=` e, a partita
       aperta, sulla pipe dei tasti con lo stato 2; va ricompilato una volta.
       Il Game Boy usava il volume degli avvisi, che di notte e' zero: era
       muto. I giochi integrati lo fissavano all'apertura della partita.
       *Moon* ha la sua voce nel menu, con stasera, le anteprime delle
       schermate e i prossimi appuntamenti.
       *La sveglia* posava la casella del carattere invece delle cifre: l'ora
       stava bassa, e con l'etichetta la scritta TIMER usciva dal pannello.
       *Il suono del timer* si sceglie nella scheda del timer.
  10.2 La copia di sicurezza dell'aggiornamento salta cio' che non e' un
       file. L'aggiornamento alla 10.1 falliva con "`/opt/dmd/.lgd-nfy0` is
       a named pipe": e' la pipe di notifica di lgpio, la libreria sotto
       gpiozero che legge il pulsante fisico, e la apre nella cartella di
       lavoro del servizio. `copytree` non sa copiarla. La correzione vale
       dagli aggiornamenti *successivi* a questo, perche' la copia la fa la
       versione installata: per arrivare qui la pipe va tolta a mano.
  10.3 **Pongo.** Due racchette e una pallina, tu a sinistra e il computer a
       destra, su tutto il pannello e undici punti per vincere. Il nome non
       e' PONG perche' PONG e' un marchio di Atari. Il computer ha tre
       difetti umani -- reagisce in ritardo, ha una velocita' massima, stima
       male dove arriva la pallina, e peggio quando va veloce -- dosati in
       tre livelli e tarati con una prova: rimanda circa il 60, 75 e 95%
       delle palle, e contro un giocatore automatico che sbaglia come una
       persona si vince quasi sempre, circa meta' delle volte, quasi mai. Il
       record e' lo scambio piu' lungo. La racchetta puo' avanzare fino a
       meta' del proprio campo, e colpendo mentre avanza schiaccia: +15%.
       Le levette ora contano anche in verticale in tutti i giochi.
  10.4 **Squadriglia.** Uno sparatutto aereo in stile 1942, girato in
       orizzontale perche' su 64 righe un nemico che arriva dall'alto e' gia'
       addosso. Squadriglie in formazione con quattro traiettorie, il
       looping (tre per livello, cerchio o Alt), il POW delle squadriglie
       rosse abbattute per intero -- doppio colpo, poi due aerei di scorta
       che fanno da scudo -- e il bombardiere a fine livello. Cerchio diventa
       il tasto speciale; nei giochi che non ne hanno uno spara come prima.
       Provato con un pilota automatico che arriva al livello 6-7, e con
       tasti a caso che non passano il primo.
  10.5 Accanto a ogni Gioca c'e' Azzera: cancella il record di quel gioco,
       dopo una conferma. Spento quando non c'e' niente da azzerare. A
       partita aperta si toglie il record vecchio e la partita in corso
       resta com'e': se fa meglio, diventa il nuovo record.
  10.5.1 *Doom partiva forte.* Il volume arrivava dopo `doomgeneric_Create`,
       che fa gia' partire musica e suoni: per un secondo e mezzo Doom
       suonava al volume di serie. Adesso e' impostato anche prima (serve
       ricompilare Doom). *Pongo*: la racchetta sta ferma finche' c'e' la
       scritta centrale, il riquadro della scritta e' stretto quanto il
       testo, e la racchetta e' rossa. *Squadriglia*: il mare e' quasi nero,
       perche' il blu mostrava le righe del refresh.
  10.6 La 10.5.1, piu' i tre volumi in Home Assistant: avvisi, giochi e
       notturno, come cursori in percento. Il volume dei giochi cambiato da
       li' arriva subito anche alle partite aperte, per la stessa strada
       della pagina Impostazioni.
  10.6.1 Squadriglia: il fondo e' nero, LED spenti. Anche il quasi nero
       mostrava le righe del refresh. Il mare resta nelle onde e nelle isole.
  10.6.2 Gioca vince sul giro del tasto Start. Cambiare gioco richiede un
       momento (si aspetta l'ultimo suono), e in quel momento il Gioca della
       pagina e il giro si intrecciavano: partiva il gioco scelto e un
       attimo dopo lo sostituiva quello del giro. Adesso le partite si aprono
       una alla volta, una scelta esplicita ferma il giro per tre secondi, e
       il giro riparte dal gioco scelto.
  10.7 **Gnam Gnam.** Un labirinto disegnato per il pannello, 50 caselle
       per 16, simmetrico, con il tunnel e senza vicoli ciechi; 400 palline
       e quattro pillole. Quattro fantasmi con il loro modo di inseguire --
       il cacciatore, l'agguato, l'imprevedibile, il timido -- a fasi di
       caccia e di tregua. Il nome non e' Pac-Man perche' Pac-Man e' di
       Bandai Namco.
  10.8 La musica di Gnam Gnam: un motivo originale di sedici battute, onda
       quadra, basso a triangolo e charleston, a un terzo del volume degli
       effetti. Il mixer dei giochi ha una voce di sottofondo che ricomincia
       senza buchi quando finisce; il gioco la accende mentre si gioca e la
       spegne quando ti prendono, a fine livello e a partita finita.
  10.9 La musica in tutti i giochi integrati, un motivo originale per
       ciascuno: Breakout veloce, Invaders una base senza ritmo sotto la
       marcia, Snake ad arpeggi, Pongo quasi niente, Squadriglia una
       fanfara. Il generatore compone da una ricetta (tempo, melodia,
       accordi, timbro, basso, percussioni). La casella "Musica di
       sottofondo nei giochi" la spegne lasciando gli effetti.
  11.0 **Mine vaganti**, il primo gioco vettoriale: solo linee luminose su
       nero, con un bagliore sotto, come il fosforo del Vectrex. Una nave
       che ruota, spinge e spara; la posamine semina, le mine si schiudono
       e abbattute ne fanno nascere due piu' piccole. Quattro specie, una in
       piu' per livello: galleggianti, di fuoco, magnetiche, magnetiche di
       fuoco. Cerchio e' il salto. I bordi del campo si riattaccano. Con la
       sua musica. Il pulsante LOOP della pagina ora si chiama SPECIALE.
       Il livello del computer di Pongo e' anche una tendina in Home
       Assistant, che lo mostra e lo cambia. Il colore casuale dell'orologio
       e' un colore pieno (R, G, B, C, M, Y) meta' delle ore, e vivo le altre.
  11.1 Due giochi nuovi. **T-Rex**: la corsa del dinosauro, disegnato qui,
       che salta i cactus (piu' alto tenendo premuto) e si abbassa sotto gli
       pterodattili, a tre quote; velocita' che cresce, urti al pixel, giorno
       e notte con la luna e le stelle invece dei colori invertiti.
       **Kingo Bongo**: due gorilla sui tetti che si tirano banane, con
       angolo, velocita' e vento; i palazzi si bucano. Tu contro il computer,
       che calcola i tiri con la stessa fisica e sbaglia come una persona:
       largo al primo tiro, meno ai successivi, meno a ogni livello. Tre
       riprese per vincere la partita. Tutti e due con la loro musica.
       Corretto il record che passava da un gioco all'altro: aprendo un
       gioco dopo un altro, il record del primo compariva come HI del
       secondo e a fine partita ci restava.
  11.2 Kingo Bongo: i palazzi occupavano troppo pannello. Le altezze si
       abbassano tutte insieme finche' il piu' basso non resta di due o tre
       righe --
       i dislivelli fra i tetti restano quelli -- e sopra resta cielo per la
       banana. A ogni ripresa la citta' entra dall'alto e si abbassa fino al
       suo posto: il punto di vista e' fermo, scendono i palazzi coi gorilla
       sopra. Mentre scende non si mira e non si tira.
  11.3 Le musiche dei giochi erano insipide. Il generatore ha ora la
       batteria (cassa, rullante, charleston), il basso a ottavi e una voce
       di arpeggi a sedicesimi, capisce gli accordi minori e le alterazioni;
       tutti e nove i brani sono riscritti piu' veloci, piu' staccati e piu'
       presenti. Pongo resta il piu' discreto, Invaders senza rullante.
  11.4 **Info inutili**, il servizio che non serve a niente: subito dopo il
       meteo, due schermate. La prima e' calendario e sta nel programma --
       santo del giorno, nomi che festeggiano, giornata mondiale, 366 giorni
       in santi.csv e 209 giornate in giornate.csv -- e non chiede niente a
       nessuno. La seconda sono un nato e un morto famosi da Wikipedia, una
       volta al giorno: senza rete non si fa, e il servizio si accorcia
       invece di rompersi. In fondo alla prima, quando capita, l'onomastico
       di qualcuno della lista compleanni. Interruttore e tre sensori in
       Home Assistant.
  11.5 Il pannello si puo' pilotare anche con la libreria standard di
       hzeller: profilo **ICND2038S+ICN2012**, che svuota tutto quello che appartiene
       al fork S-PWM. I parametri di quel fork si assegnano solo se la
       libreria li conosce -- assegnarli a vuoto dava pannello nero
       all'avvio -- e la misura del display la dice la matrice invece del
       prodotto colonne per catena. In Impostazioni la sezione dei pannelli a
       indirizzamento diretto: multiplexing, indirizzamento righe, scan mode,
       ordine dei colori, pixel mapper, pulsing hardware. I valori sono
       quelli trovati sul campo: slowdown 2, indirizzamento diretto, niente
       multiplexing, scan progressivo, Rotate:180.
  11.5.1 Il profilo nuovo si chiama con i suoi due chip -- ICND2038S+ICN2012
       -- invece che con il nome del venditore. Chi aveva gia' scelto quello
       vecchio se lo ritrova scelto: il nome cambia, la configurazione no.
  11.6 *«Accadde oggi» era sempre vuota.* Il feed on-this-day di it.wikipedia
       non ha nati e morti: risponde con una lista vuota tutti i giorni, e la
       chiamata riusciva. Adesso si chiede prima all'italiano e poi
       all'inglese, con i nomi tradotti via langlinks e le descrizioni prese
       in italiano; se non c'e' niente, la riga di stato dice il motivo. E la
       pagina web non riparte piu' dall'alto dopo Applica: il punto in cui si
       stava lavorando viene ricordato.
  12.0 **I fatti storici del giorno** in Info inutili: l'anno grande a
       sinistra e il fatto a destra, dieci secondi. Dal feed on-this-day
       italiano -- sezione selected/events, che in italiano c'e' davvero --
       o, se non risponde, dalla pagina del giorno di Wikipedia, sezione
       Eventi. Il turno resta di due schermate: il calendario e, a turno, i
       fatti o i personaggi. La schermata dei personaggi si intitola NATI E
       MORTI. **Il Wi-Fi non si addormenta piu'**: il risparmio energetico
       della radio -- che lasciava il pannello acceso e irraggiungibile, ne'
       SSH ne' pagina web, fino al riavvio -- viene spento a ogni avvio,
       sulla radio e nella connessione di NetworkManager, con la casella
       «Wi-Fi sempre sveglio» nella pagina Rete. E il cartello
       dell'aggiornamento non chiede piu' di dichiarare di averlo letto: si
       mostra una volta e si toglie da solo.
  12.1 **I cataloghi**: sotto le tre tabelle dei codici ci sono ora tre file
       distribuiti con il programma -- 2.767 tipi di aeromobile dal Doc 8643
       dell'ICAO, 18.361 aeroporti da OurAirports, 5.904 operatori dal
       database CC0 di Virtual Radar Server -- che rispondono quando la
       tabella scritta a mano non risponde. Le righe dell'utente vincono
       sempre; il catalogo riempie il resto. Su un registro vero di 2.145
       passaggi i codici non tradotti passano da 47 a 1. Aggiunte anche alle
       tabelle a mano le sigle viste sul campo: otto modelli, sei aeroporti e
       cinque compagnie.
  12.2 I promemoria vuoti lasciati dal pulsante «Aggiungi in coda al file»
       spariscono anche quando la risposta arriva dal catalogo e non dal
       modello: in un file vero erano ventotto codici che sembravano domande
       aperte ed erano gia' tutti tradotti. Non bloccavano niente -- una riga
       senza forma breve si lascia scavalcare -- ma un elenco che mente su se
       stesso e' peggio di un elenco lungo. E la fusione non riscrive piu' il
       file quando non c'e' niente da portare ne' da togliere.
  12.3 **La riga in fondo a Info inutili non e' piu' quasi sempre vuota**: il
       calendario dell'ONU copre 179 giorni su 366, e piu' di un giorno su due
       non aveva niente da dire. Aggiunte 181 giornate minori e goliardiche --
       il gatto nero, la Nutella, il parlare come un pirata, Festivus -- tutte
       a data fissa e documentate: i giorni coperti passano a 360. Portano
       `pop` in terza colonna e valgono solo dove non c'e' niente di
       ufficiale. E nel Media Player una manopola **quante animazioni**: si
       sorteggia prima il gruppo e poi il file, cosi' la proporzione fra foto
       ferme e animazioni la decidi tu invece della composizione della
       cartella.
  12.4 **Il cursore del volume segue l'orecchio.** Il numero arrivava a
       ffmpeg giusto -- a meta' cursore il segnale usciva a -6 dB esatti, e
       si e' misurato -- ma un cursore lineare sull'ampiezza ha la meta' alta
       della corsa quasi inutile: da 100 a 70 sono 3 dB, che nessuno sente.
       Adesso in configurazione sta la posizione del cursore e il guadagno lo
       da' una curva quadratica: meta' cursore e' un quarto del segnale.
       Vale per tutte e tre le strade del suono -- ffmpeg per gli avvisi, il
       mixer per i giochi, la pipe dei tasti per Doom e il Game Boy.
  12.5 **Il pad si collega dalla pagina, e vibra.** Nella pagina Rete, sotto
       il wifi, c'e' il Bluetooth: cerca, collega, scollega, dimentica, con
       la carica del pad e un pulsante che fa accoppia+fidati+collega in un
       colpo -- la riga `trust`, quella che tutti dimenticano e senza la
       quale il pad non torna dopo un riavvio, non la deve piu' ricordare
       nessuno. E i motori del pad si sentono nei giochi: solo i colpi
       grossi, cinque in tutto -- una vita persa, un'esplosione, la palla
       sulla racchetta -- con interruttore, forza e prova nella pagina
       Giochi. Un pad senza motori non e' un errore: non compare e basta.
  12.6 **La vibrazione prende carattere.** Ogni colpo adesso ha una forma
       invece di un impulso secco: la vita persa e' un botto che si spegne in
       tre impulsi calanti, il record una salita, il cambio di livello due
       tocchi con la pausa in mezzo. E con la casella «anche i dettagli»
       vibrano anche mattoncini, spari, bocconi, salti e punti -- quasi tutti
       sul motorino piccolo, tre centesimi l'uno: si sentono in punta di dita
       e non scuotono. Un intervallo minimo di 45 ms tiene il pad vivibile
       anche quando si spara a raffica, e un colpo piu' forte di quello in
       corso passa comunque.
  13.0 **Super Quiz**, il decimo gioco, e la classifica dei tre migliori.
       Quindici domande a scelta multipla con il montepremi che raddoppia,
       due traguardi, e la conferma «La accendiamo?» prima che una risposta
       valga -- il primo fuoco chiede, il secondo risponde. Quattro musiche,
       una per momento (la domanda che compare, l'attesa, la risposta giusta,
       quella sbagliata), sostituibili dalla pagina senza toccare il codice.
       Le domande stanno in due file, `domande.it.csv` e `domande.en.csv`:
       1.301 per lingua, con lo stesso identificativo, ricavate da
       OpenQuizzDB (CC BY-SA 4.0) e ripulite -- di 3.323 ne sono state buttate
       due su cinque, la maggior parte perche' la traduzione automatica
       francese aveva tradotto un nome proprio. E in **tutti e dieci** i
       giochi, a fine partita: le tre lettere da comporre con la leva se si
       entra fra i migliori, e la classifica dei tre, come nei cabinati.
  13.0.1 *Il contenuto di prima restava in faccia a quello dopo.* Il Media
       Player teneva l'ultimo fotogramma pubblicato, e alla presa del
       pannello l'arbitro chiede di ridisegnare tutto: quello che si
       ridisegnava era il contenuto **precedente**, finche' il nuovo non era
       pronto -- e per un video «pronto» vuol dire aspettare che ffmpeg apra
       il file, da mezzo secondo a due. Sulle GIF non si vedeva perche' venti
       fotogrammi al secondo lo coprono in cinquanta millesimi. Adesso il
       fotogramma si butta quando il contenuto finisce, e un video si
       dichiara pronto **dopo** il primo fotogramma: i suoi secondi di
       visione cominciano da li' invece di essere mangiati dall'attesa.
  13.1 *Super Quiz: il tempo si sceglie.* Sessanta secondi invece di trenta
       (regolabili da 5 a 180), e prima della prima domanda una schermata
       dove la leva sceglie fra CON IL TEMPO e SENZA TEMPO -- chi non sceglie
       entro venti secondi gioca con il tempo, come prima. Senza tempo il
       conto alla rovescia e la barra spariscono, e il gioco non si chiude
       piu' da solo mentre si pensa: ogni gioco puo' dire la sua
       sull'inattivita', e il quiz senza tempo chiede mezz'ora invece di tre
       minuti, che tornano tre appena la partita finisce.
       La domanda dopo aspetta che la musica della risposta finisca invece di
       tagliarla a meta': comanda il brano, non un numero nel codice. E le
       quattro musiche si possono prendere dalla **libreria media**, mp3
       compresi: si convertono una volta con ffmpeg nel formato del mixer,
       quando si sceglie il brano e all'apertura del gioco, e restano in
       /var/lib/dmd/musiche.
  14.0 **Status Player**, il servizio che era un segnaposto. Chi sta giocando
       adesso sulle Batocera degli amici: nome, gioco e punteggio. Il
       punteggio e' quello di RetroAchievements -- Batocera lo integra gia',
       ed e' l'unico numero confrontabile fra uno che gioca a Sonic e uno che
       gioca a Metal Slug, perche' un punteggio dentro un gioco vive nella
       RAM dell'emulatore e non lo scrive nessuno. Due sorgenti che si
       sommano in un registro solo: l'API di RetroAchievements, che non
       chiede niente agli amici e funziona anche fuori casa, e un agente di
       dieci righe su Batocera, che vede anche i giochi senza cheevos. Sul
       pannello due modi di comparire, separabili: l'avviso quando qualcuno
       comincia e il giro di chi sta giocando, con i punti guadagnati da
       quando ha cominciato quella partita. La chiave API esce
       dall'esportazione come la password del broker; il segreto dell'agente
       resta, o dopo un ripristino tutti gli agenti gia' installati
       smetterebbero di parlare.
       E quattro correzioni dette dal campo: il quiz si puo' rigiocare con il
       fuoco a partita finita (prima non rispondeva piu' a niente, e
       rientrando si ritrovava la stessa partita finita); un caricamento
       audio fallito non resta piu' in tabella per sempre -- era il motivo
       per cui un mp3 scelto a partita aperta non partiva mai piu'; un brano
       della libreria che non si converte torna al nostro invece di lasciare
       il silenzio, con il motivo di ffmpeg nel log; e i dettagli della
       vibrazione durano il doppio e partono da mezza scala, perche' a
       trentacinque millesimi il motore non faceva in tempo a partire.
  14.1 *Super Quiz, e il Night mode dove deve stare.* La conferma della
       risposta si sceglie con le frecce -- SI o NO, si parte da SI -- invece
       di ricordare quale tasto vuol dire no. Un tasto tenuto premuto vale
       una volta: la schermata "con il tempo o senza" non si attraversa piu'
       da sola con il tasto ancora giu' di chi e' appena rientrato, e il
       cabinato dice al gioco cosa era premuto all'apertura. Il brano della
       risposta riparte sempre dall'attacco anche se stava gia' suonando, e
       la domanda dopo aspetta che finisca fino a quarantacinque secondi
       invece di venti. La pagina Giochi dice se ogni brano e' pronto e
       quanto dura, o perche' non lo e', e lo fa sentire. Il Night mode torna
       nelle Impostazioni sotto la luminosita' -- e' una regola di
       luminosita' -- mentre lo Sleep mode resta nel Timing; i due moduli
       sono divisi, e per strada si e' scoperto che la casella del risveglio
       dei giochi non veniva letta da nessuno.
  14.2 *Il brano della risposta suona una volta.* La 14.1 lo faceva ripartire
       dall'attacco ma lo lasciava girare come un sottofondo, e con un brano
       corto si risentiva da capo mentre la domanda dopo aspettava la fine:
       "lo ripete una volta e mezza". Il mixer adesso sa suonare un brano una
       volta sola, e il quiz lo chiede per le due schermate della risposta.
       Nella pagina Giochi i quattro pulsanti di prova hanno una riga loro,
       staccata dal tasto Applica, con etichette corte: attaccati com'erano,
       su un telefono si leggeva un blocco unico. Le caselle `password` non
       erano mai state vestite nel foglio di stile e restavano bianche dentro
       una pagina scura. E lo Sleep mode raggiunge il Night mode nelle
       Impostazioni: sono due modi del display, non due servizi.
  15.0 *Le due banche di domande non sono piu' gemelle.* Erano legate dallo
       stesso identificativo per far valere in tutte e due la memoria delle
       domande uscite, e ogni traduzione rotta in **una** delle due lingue
       buttava la riga da entrambe: adesso ogni lingua ha la sua banca, le
       sue regole di pulizia e i suoi identificativi, e il conto delle
       domande uscite e' uno per lingua (quello vecchio diventa l'italiano).
       Il generatore sa leggere anche Open Trivia DB (5.298 domande
       verificate a mano) e OpenTriviaQA (49.192), tutte e due solo in
       inglese e tutte e due CC BY-SA 4.0: per l'italiano OpenQuizzDB resta
       l'unica fonte ridistribuibile che esista. Con l'archivio di Open
       Trivia DB scaricato dal computer di casa -- il proxy di rete non ci
       arriva -- la banca inglese passa a 4.820 domande. E l'italiana cresce
       con le traduzioni fatte a mano, una riga per volta, che stanno in
       diagnostica/traduzioni.tsv e si possono correggere: prima ondata 335
       domande, da 1.307 a 1.642. Niente traduzione automatica: quello che in
       italiano non ha senso si salta, con il motivo scritto accanto.
  15.1 *La Luna e le info inutili escono su MQTT.* Chiesto cosi': il pannello
       la Luna la sapeva gia' -- la disegna ogni sera -- e se la teneva.
       Adesso in Home Assistant ci sono sette sensori e due binari: fase per
       nome, percentuale illuminata, eta' in giorni, sorgere, tramonto,
       prossima piena e prossimo quarto come timestamp, crescente o calante e
       sopra l'orizzonte; negli attributi tutto quello che racconta la pagina
       Moon. I conti si rifanno ogni cinque minuti e non ogni due secondi,
       che e' il ritmo del ciclo di pubblicazione. Delle info inutili ne
       uscivano tre su sette: adesso escono anche gli onomastici della
       rubrica su un sensore loro, l'accadde oggi gia' in forma di frase, i
       nati di oggi e quante giornate mondiali cadono oggi. Lo stato resta
       corto -- un sensore di Home Assistant si ferma a 255 caratteri, e una
       riga piu' lunga non accorcia l'entita': la fa sparire -- e gli elenchi
       interi stanno negli attributi.
  15.2 *Tre difetti piccoli, tutti e tre di testo.* Segnalati guardando il
       pannello, che e' l'unico posto dove si vedevano.
       **Nei giochi le lettere accentate erano uguali a quelle senza
       accento.** Il font e' disegnato a mano, 3x5, e una «È» non ci sta:
       fino alla 12.6 spariva del tutto -- «piu'» con l'accento diventava
       «pi» -- e dalla 12.6 diventava «PIU», leggibile ma falso. Adesso
       l'accento sta **fuori dal corpo**, nel pixel di interlinea sopra la
       lettera: grave a sinistra, acuto a destra, circonflesso al centro,
       dieresi ai due estremi, tilde tutti e tre, cediglia sotto. La
       larghezza non cambia -- la «È» occupa una cella come la «E» -- quindi
       una riga centrata resta centrata e il testo a capo conta gli stessi
       caratteri.
       **Nelle info inutili il santo e la giornata mondiale finivano con i
       puntini**, cioe' mezza riga non si leggeva. Adesso scorrono: ferme un
       secondo, poi verso sinistra a trenta pixel al secondo, e all'ultima
       parola si fermano. Niente giro infinito: su una schermata di sei
       secondi un testo che riparte da capo ricomincia sempre e viene
       interrotto sempre a meta'. E la schermata si allunga quanto serve a
       vederlo tutto, fino a venti secondi, perche' una riga che scorre per
       sei secondi dentro una schermata di sei secondi e' ancora una riga
       tagliata. Il disegno resta uno per turno: quello che si rifa' trenta
       volte al secondo e' solo la finestra che si sposta.
  15.3 *L'accadde oggi sale come i titoli di coda.* Chiesto cosi': «dovrebbe
       scorrere verso l'alto come la sigla di Guerre Stellari, e dovrebbe
       esserci qualche secondo di pausa alla fine, per permetterne la
       lettura». Era l'ultimo testo tagliato del servizio, e non si poteva
       curare come gli altri due: non e' una riga lunga, e' un paragrafo --
       una frase di Wikipedia va a capo su quattro o cinque righe, e di lato
       sarebbero cinque strisce in movimento insieme. Adesso il testo si
       impagina quanto e' lungo, fino a dodici righe, e la colonna sale a
       dodici pixel al secondo con tre secondi di pausa in cima: di lato si
       inseguono le lettere, in verticale si leggono righe intere, quindi piu'
       piano e con una pausa piu' lunga, perche' le ultime righe sono appena
       arrivate e sono quelle che nessuno ha ancora letto. Il titolo e l'anno
       grande non si muovono: sale solo la colonna del testo, e un pannello in
       cui si muove tutto non si legge.
  15.4 *I due punti dell'orologio stanno in mezzo alle cifre.* Nel font sono
       appoggiati alla linea di base -- in una frase e' giusto, dividono due
       parole scritte in minuscolo -- e accanto a cifre alte il doppio
       finivano nella meta' di sotto: quattro pixel sotto il centro su un
       pannello alto 64, e l'ora sembrava scritta di sbieco. Adesso si
       disegnano a parte, alzati di quanto serve a far coincidere il loro
       centro con quello delle cifre. Due cose fatte apposta: le cifre
       restano **esattamente** dove erano, perche' la posizione di ogni pezzo
       e' la penna del font sul testo intero e non la somma delle larghezze;
       e l'alzata si misura sullo zero e non sull'ora di adesso, perche' il
       riquadro di «14:11» e quello di «14:22» non sono identici -- la pancia
       del 2 sfiora una riga piu' in alto dell'1 -- e misurando l'ora vera i
       due punti scatterebbero di un pixel al cambio di minuto. Lo stesso
       anche nella schermata della sveglia, che e' lo stesso orologio grande.
  16.0 *Energia: un numero di Home Assistant sotto l'orologio.* Il pannello non
       misura niente -- misurare la casa e' il mestiere di Home Assistant, che
       ha gia' l'inverter e il contatore -- e qui arriva il numero gia' fatto,
       su un topic MQTT, al centro della banda sotto le cifre.
       **Due tipi, con soglie diverse e separate.** La *potenza* deve stare
       dentro un intervallo: verde in mezzo, giallo nelle due fasce di
       preallarme, rosso e lampeggiante oltre i due estremi, e ogni soglia
       facoltativa, perche' chi guarda solo il picco mette la massima e basta.
       L'*accumulo* fotovoltaico e' una scala che scende: un semaforo -- verde,
       giallo, rosso -- con il lampeggio su una soglia sua, piu' in basso del
       rosso, perche' un accumulo al 18% si guarda e al 10% chiama. Un solo
       insieme di soglie per tutti e due avrebbe voluto dire, in meta' dei
       casi, campi che non vogliono dire niente; separati, cambiare tipo non
       cancella i numeri dell'altro.
       **Il centro e' del numero**, e per questo il World Time si ferma a due
       localita', una per lato: un valore che si sposta quando cambia una
       citta' non si trova piu' con la coda dell'occhio. Chi ne ha configurate
       di piu' le vede comunque tutte, a turno. E le cifre dell'ora si alzano
       anche con il solo servizio Energia acceso: la banda in fondo esiste
       perche' c'e' qualcosa dentro, non perche' c'e' il World Time.
       **Un valore vecchio diventa due trattini in grigio**, dopo cinque minuti
       di serie: un numero fermo da mezz'ora e' peggio di nessun numero, perche'
       ci si fida di un dato che non esiste piu'. La riga non sparisce -- il
       servizio e' acceso, e deve dire «non mi arriva niente», che e' una
       informazione.
       Sul topic si pubblica un numero e basta; un JSON con valore, unita' ed
       etichetta serve a chi alterna due misure sullo stesso topic. La pagina ha
       un pulsante di prova, perche' tarare la soglia del lampeggio aspettando
       che la batteria scenda davvero al 10% e' un'altra cosa. Le automazioni
       pronte stanno in docs/ha/dmd_energia.yaml, e quello che conta piu' di
       tutto il resto e' non pubblicare trenta volte al minuto: un sensore di
       potenza cambia ogni due secondi, e il pannello si leggerebbe come un
       tachimetro.
  16.1 *Le soglie della potenza diventano tre, come un quadrante.* Segnalate
       guardando la pagina: «mi sembrano confusionarie; devo dichiararti la
       potenza massima dell'impianto, il livello di giallo e quello di rosso,
       il resto deve essere verde». Aveva ragione. La 16.0 ne aveva quattro --
       minima, preallarme basso, preallarme alto, massima -- perche' trattava
       la potenza come «un valore che deve stare dentro un intervallo». Sulla
       carta e' giusto, davanti alla pagina no: un contatore di casa si guarda
       in una direzione sola, e di quattro caselle due restavano sempre vuote
       senza che si capisse perche' ci fossero.
       Adesso sono i tre numeri del quadrante di Home Assistant: **da qui
       giallo, da qui rosso, potenza dell'impianto**, e tutto il resto verde.
       La massima e' quella del contratto -- il punto in cui salta -- e da li'
       lampeggia: arrivarci non e' «un po' piu' rosso», e' la cosa che si vuole
       sapere subito. Ogni soglia resta facoltativa e si guardano dall'alto in
       basso, cosi' chi riempie solo la potenza dell'impianto ha comunque
       l'allarme che conta e chi riempie solo il giallo ha un avviso senza
       doversi inventare il resto. Un valore negativo -- l'energia che si
       immette in rete -- resta verde: si guarda in una direzione sola.
       Chi aveva gia' scritto le quattro soglie se le ritrova dove vogliono
       dire la stessa cosa: il preallarme alto diventa il giallo, la vecchia
       massima diventa il rosso, e le caselle morte spariscono dal file.
  16.2 *Due «accadde oggi» di fila, e il secondo che dura un lampo.* Segnalato
       guardando il pannello, ed erano due difetti sovrapposti.
       **Il giro delle due schermate di coda era fermo.** Chi sceglieva fra i
       fatti storici e i personaggi contava le *comparse*, che crescono di uno
       per ogni schermata che va in onda, cioe' di **due** a ogni turno --
       festa piu' l'altra. Con due schermate possibili, due modulo due fa
       sempre lo stesso resto: usciva «accadde oggi» ogni volta e «nati e
       morti» mai, e dei fatti storici solo quelli di posto pari. Adesso il
       giro conta i **turni**, e quale fatto raccontare lo decide un terzo
       conto ancora, quante volte quella schermata si e' aperta: tre numeri
       diversi perche' contano tre cose diverse, ed e' confonderne due che ha
       fatto nascere il difetto. Il codice lo prometteva da tre versioni --
       «un passaggio l'uno, un passaggio l'altro» -- e non lo faceva, perche'
       nessuna prova faceva girare piu' di un turno.
       **E il tempo di una schermata correva anche mentre non si vedeva.**
       Questo servizio ha priorita' 49 e il Media Player 50: la foto
       successiva gli porta via il pannello, ed e' voluto. Ma l'orologio della
       schermata andava avanti lo stesso, quindi una schermata lunga -- dalla
       15.3 l'«accadde oggi» puo' durare fino a venti secondi, se il testo
       sale -- interrotta da una foto tornava indietro con mezzo secondo di
       vita: un lampo, con la salita gia' arrivata in fondo. Adesso il tempo
       passato fuori dal pannello non conta: scadenza e scorrimento si
       spostano dell'intervallo perso e la riga riprende da dove era rimasta,
       con un tetto a un'altra volta la durata -- senza, un Media Player molto
       attivo terrebbe viva la stessa schermata per sempre.
  16.3 **Satelliti: la casella «visual» torna a contare.** Gli oggetti del
       gruppo venivano scaricati, calcolati e poi scartati dal filtro dei
       noti, che conosce solo ISS e CSS. Quel filtro serve contro i CubeSat,
       ma `visual` CelesTrak lo compila apposta per luminosita': adesso i suoi
       oggetti passano (`GRUPPI_FIDATI`). Sotto c'era un secondo difetto: il
       tetto di 40 passaggi contava visibili e non visibili insieme in ordine
       di tempo, e con centocinquanta oggetti la sera restava fuori. Adesso i
       tetti sono due. E gli oggetti del gruppo visual hanno un promemoria
       solo, al preavviso: ISS e CSS mantengono il giro intero.
  16.4 **Air Radar: gli aerei che passano sopra casa non si perdono piu'.**
       Si interrogava solo il raggio piu' il margine, e fra due giri un aereo
       veloce percorre piu' strada di quanto sia largo il cerchio: con 1,5 km
       e 40 s un liner ci sta dentro una decina di secondi, e il radar lo
       vedeva solo se l'interrogazione cadeva li'. Adesso si interroga largo
       quanto la corsa possibile fra due giri (`raggio_di_ascolto`) e il
       passaggio si decide sulla traiettoria: tratto fra le due ultime
       posizioni e tratto previsto con rotta e velocita' fino al giro dopo
       (`avvicinamento_minimo`). La distanza registrata e' quella minima di
       passaggio.
       Nel registro pero' va quello che e' **successo**: un passaggio soltanto
       previsto si mostra sul pannello e aspetta la conferma del giro dopo,
       altrimenti un aereo che vira lascerebbe nel CSV una distanza minima mai
       accaduta. E il raggio di interrogazione ha un tetto, li' dove due
       posizioni smettono di potersi unire con un segmento: senza, con
       l'intervallo a un'ora si sarebbero chieste cinquecento miglia nautiche
       a ogni giro a un servizio gratuito.
       Le prove tornano dentro il progetto, in `diagnostica/`: vivevano in una
       cartella di servizio fuori dal repository e sono sparite con lei,
       ottanta file. Con loro `rifai_manifest.sh`, che genera le impronte che
       `verify.sh` controllava da sempre senza che niente le scrivesse.
       Dodici sigle nuove dai passaggi sul campo: otto operatori, e quattro
       che non sono aeromobili ma mezzi di terra (GND, SERV, TWR, EMER).
  16.5 **Informazioni inutili: nati e morti famosi, non recenti.** Il pannello
       mostrava sempre nati nella seconda meta' degli anni Novanta e morti nel
       2024, e la causa era una riga sola con una giustificazione che sembrava
       buona: «dalle piu' recenti, sono quelle che uno riconosce». Per i
       **fatti** e' vero, ed e' rimasta. Per le **persone** e' il contrario:
       l'anno di nascita piu' recente seleziona chi e' appena arrivato -- di
       un calciatore del 1997 Wikipedia sa tutto perche' e' di oggi, non
       perche' sia famoso -- e l'anno di morte piu' recente inchioda la
       schermata ai necrologi dell'anno scorso per dodici mesi.
       Adesso la fama non si misura con l'orologio: fra i candidati del giorno
       si tengono i sei **piu' letti su it.wikipedia nell'ultimo mese**, che
       e' il numero che dice quanta gente in Italia e' andata davvero a
       cercarli. Le letture arrivano nella stessa chiamata delle descrizioni
       brevi (`prop=description|pageviews`), quindi non costano una richiesta
       in piu'; i titoli viaggiano a gruppi di cinquanta, il massimo per
       chiamata. Se quella wiki le letture non le conta, lo si scopre alla
       prima risposta e non si insiste piu'.
       Senza letture non si torna al difetto: i nomi si pescano **a
       ventaglio** sull'arco degli anni, prendendo ogni volta l'anno piu'
       lontano da quelli gia' presi -- non a passo costante nell'elenco, che
       dove i coetanei si affollano si affollerebbe con loro.
       La prova sta in `diagnostica/prova_nati_e_morti.py`: trentaquattro
       controlli, compreso quello che riproduce la segnalazione con la
       vecchia regola.
  17.0 **Il programma esce dal pannello: Ubuntu, un monitor, il filtro DMD.**
       Fino alla 16.5 c'era una macchina sola -- un Raspberry con un pannello
       LED sui GPIO -- e cento punti del codice lo davano per scontato senza
       dirlo. Adesso `piattaforma.py` fa la domanda una volta sola, leggendo
       quello che la macchina dice di se' (`/proc/device-tree/model`), e la
       risposta decide tre cose: se offrire il pannello -- solo Pi 3 e 4,
       perche' la libreria pilota il PWM del BCM e sul Pi 5 il controller
       GPIO e' un altro -- quali schede audio rimandare in seconda fila, e
       dove mandare il disegno.
       **La tela e l'uscita diventano due cose.** `display.width` non e' solo
       la misura del pannello: e' anche quello che viene passato a trenta
       sorgenti all'avvio e congelato li', ed e' il protocollo ZeDMD, che
       nell'handshake dichiara larghezza e altezza. Farla diventare la
       risoluzione di un monitor romperebbe tre cose insieme. Quindi la tela
       resta 256x64 e sul monitor viene ingrandita: `display.crea()` torna il
       pannello o uno schermo, e il `Compositore` -- che non parla con nessun
       dispositivo, quindi si prova -- fa moltiplicatore intero, centraggio,
       filtro e luminosita'. La tela a pieno schermo e' la 17.1.
       Il **filtro DMD** fa di ogni pixel un punto con la sua intercapedine.
       Il bagliore sta nella maschera e non in una sfocatura per fotogramma:
       otto millisecondi a 1920x1080 invece di venti, e un punto di un
       pannello vero e' fatto cosi' davvero. La **luminosita' su schermo** e'
       una moltiplicazione, perche' senza di quella lo slider e la modalita'
       notte fingerebbero di funzionare.
       I **giochi** restano 256x64 e si ingrandiscono di un intero, centrati,
       con il nero intorno. Una funzione in un file solo: i tredici giochi
       non si toccano, la fisica di bongo non si rimette in discussione e il
       labirinto di gnam resta quello disegnato a mano.
       **Il vetro e' un accessorio quanto l'interfaccia web.** Se l'uscita
       non si accende il programma continua, stampa il motivo e lo mostra
       nella pagina Video: prima l'eccezione usciva dal costruttore, systemd
       riavviava all'infinito e non c'era nessun posto dove guardare.
       Contorno: l'audio interno non si scarta piu' dove e' l'unico che c'e',
       e gli innesti ALSA (`default`, `pulse`) si accettano, per i desktop
       dove PipeWire tiene la scheda; `install.sh` non compila i binding
       della matrice dove non servono; la taratura del pannello e la libreria
       matrice non compaiono dove il pannello non c'e'; un profilo con un
       `profile_dir` che non esiste non lo scrive; `diagnostica/` si installa
       intera, come l'OTA faceva gia' e `install.sh` no.
       Prove nuove: `diagnostica/prova_schermo.py` (89) e
       `diagnostica/prova_piattaforma.py` (46).
  17.1 **Le fasce: il monitor smette di essere un pannello con le bande.**
       La tela e' 4:1 e lo schermo non lo e', quindi ingrandendola al massimo
       restano due bande nere sopra e sotto -- e quelle bande sono alte un
       numero **esatto** di tele: a 1024x768 con scala 4 lo schermo e' alto
       192 righe logiche, cioe' tre tele. Adesso ci stanno dentro altre
       sorgenti, e il pannello diventa un cruscotto.
       L'orologio sta nella fascia in cima e non concorre per le altre; sotto
       vanno le sorgenti attive per priorita'; quando non c'e' nient'altro
       l'orologio resta solo, e una fascia sola centrata **e'** il pannello
       di prima. Il gruppo delle fasce occupate si centra in verticale.
       **Le fasce non cambiano posto.** Chi ne ha una la tiene finche' resta
       attivo; se quella sopra finisce, le altre non salgono e il posto va al
       prossimo in attesa. Una fascia che si sposta quando quella sopra
       sparisce e' il modo piu' sicuro di rendere illeggibile un cruscotto.
       Meteo, cielo e Info inutili condividono **una** fascia: non sono mai
       attivi insieme -- li da' il cambio `turni.py` -- e per l'occhio sono
       una cosa sola, la fascia che ogni tanto cambia argomento. Il posto lo
       tiene il loro `gruppo`, non il nome, altrimenti alla chiusura di una
       finestra lo prenderebbe un altro e il carosello salterebbe in giro.
       E con le fasce **il carosello non aspetta piu' i media**: la regola
       «ogni due media» esisteva perche' su uno schermo solo le foto avrebbero
       tenuto il posto per sempre, e adesso il Media Player ha la sua fascia.
       Sul pannello LED Turni resta esattamente com'era.
       Restano a schermo intero le sorgenti interattive -- Doom, Game Boy, i
       giochi, l'anteprima (`in_fascia = False`) -- chi tiene la presa, e una
       sorgente forzata a mano. Le notifiche ci arrivano gratis: `interrompe`
       e' gia' il solo livello `allarme`, e la presa ora vuol dire schermo
       intero.
       Dettaglio che senza non funzionerebbe: `frame()` torna `None` quando
       non e' cambiato niente, e con una sorgente sola voleva dire «non
       ridisegnare». Con tre, il compositore deve ricordarsi l'ultimo
       fotogramma di ognuna, o una fascia ferma diventa nera appena le altre
       si muovono.
       `video.modo` (auto, fasce, singola) e `video.fasce` (auto, o quante se
       ne vogliono: fasce grandi o fasce tante). Prova nuova:
       `diagnostica/prova_fasce.py`, 40 controlli.
  17.1.1 **Il cursore che restava sullo schermo, e un orologio che sa
       crescere.** Dopo l'avvio compariva per un istante il login di Debian,
       l'orologio tornava subito, ma restava un cursore a lampeggiare. Non
       era il disegno: con SDL su KMS prendiamo la scheda, ma `fbcon` -- la
       console di testo del kernel -- possiede ancora il terminale virtuale.
       `getty` ci scrive sopra il prompt, e il suo cursore continua a
       lampeggiare perche' lo disegna il kernel, sotto al nostro fotogramma.
       Adesso, appena preso lo schermo a tutto schermo, si spengono cursore e
       risparmio schermo della console. `video.console_staccata`, spenta di
       suo, stacca `fbcon` del tutto e toglie anche il lampo del login -- al
       prezzo che se il servizio muore lo schermo resta nero.
       Sotto, la preparazione della 17.2: l'orologio sa disegnare su tele
       piu' alte delle 64 righe del pannello. Tutte le sue misure sono
       diventate proporzionali, con **due** fattori distinti -- l'altezza e
       la larghezza -- e la regola e' che **i testi seguono la larghezza e le
       cifre seguono l'altezza**: quanto testo ci sta lo decide la larghezza,
       e su una tela logica alta la larghezza non cambia. Con un fattore solo
       la data diventava un titolo e gli orari del mondo passavano da tre
       citta' a una. Le cifre dell'ora sono inoltre limitate dalla larghezza:
       a 256x192 il sessanta per cento dell'altezza vorrebbe 345 colonne su
       256, e uscivano dai bordi.
       A 64 righe e 256 colonne i conti tornano **identici** ai numeri di
       prima, verificato uno per uno: il pannello LED non si muove di un
       pixel. Non e' fortuna, e' il motivo per cui la conversione si e' fatta
       cosi' invece che con un secondo layout da tenere allineato a mano.
  17.2 **Due regioni: l'orologio grande, e il contenuto sotto.** *«Non mi
       piace la soluzione a tre livelli. Con l'orologio da solo, va
       ingrandito l'orologio.»* Le tre fasce uguali della 17.1 lasciano il
       posto a **due regioni**: da solo l'orologio disegna su tutta la tela
       logica -- a 1024x768 con scala 4 sono 256x192 pixel logici, tre volte
       le righe del pannello -- e le cifre crescono con lui; quando c'e'
       qualcos'altro da mostrare scende al cinquanta per cento e la meta' di
       sotto e' del contenuto.
       **Cresce la tela logica, non la risoluzione**, ed e' il punto che
       tiene in piedi tutto: il filtro DMD funziona perche' ogni pixel della
       tela diventa una cella di celle intere. Disegnando l'orologio a
       1024x384 veri i punti sparirebbero, e le due meta' dello schermo non
       si somiglierebbero piu'. Crescendo la tela logica i pixel ci sono
       ancora, sono solo di piu'.
       Nella meta' di sotto ci va **una** sorgente, scelta dalla priorita'
       come ha sempre fatto l'arbitro: finche' un aereo sta passando resta
       l'aereo. Le sorgenti non si toccano -- disegnano su 256x64 perche'
       quelle misure sono le loro -- e dentro la regione si centrano senza
       stirarsi. Restano a schermo intero le interattive (`in_fascia`), chi
       tiene la presa, e una sorgente forzata a mano.
       L'orologio cambia misura mentre il programma gira, da 184 righe
       logiche a 88 e viceversa: `ridimensiona` invece di ricostruirlo, che
       butterebbe via l'offset scelto dall'utente e il giro degli orari.
       `video.modo` diventa auto, regioni, singola -- e una configurazione
       della 17.1 che dice ancora "fasce" vuol dire "regioni", che e' la
       stessa intenzione. La chiave `video.fasce` non serve piu'.
       Prova nuova: `diagnostica/prova_regioni.py`, 46 controlli; via la
       `prova_fasce.py`, che provava un meccanismo che non c'e' piu'.
  17.2.1 **L'orologio grande solo quando non puo' arrivare nient'altro.**
       *«L'orologio grande deve essere attivo solo se tutti i servizi sono
       spenti o al di fuori della fascia oraria.»* Nella 17.2 le regioni le
       decideva chi c'era **adesso**: passava un aereo e l'orologio si
       rimpiccioliva, finiva il passaggio e tornava grande, una decina di
       volte all'ora. Un orologio che cambia misura da solo mentre lo guardi
       non e' un cruscotto, e' un difetto.
       Adesso le decide chi **potrebbe** arrivare, e la risposta era gia'
       dentro `enabled`: `apply_services` lo accende solo quando il servizio
       e' acceso **e** dentro la sua fascia oraria, e lo rifa' una volta al
       secondo. Quindi «nessuno acceso e in fascia» si legge senza chiedere
       niente a nessuno, e il layout smette di oscillare.
       **E la pagina Video dice chi lo tiene a meta'.** Con la
       configurazione di serie cinque servizi sono gia' accesi -- sveglia,
       zedmd, moon, inutili, scadenze -- quindi chi si aspetta l'orologio
       grande vedrebbe un orologio piccolo e nessuna spiegazione. Elencarli
       trasforma «non funziona» in «ah, devo spegnere quelli».
  17.2.2 **Le istruzioni per un PC, che non c'erano.** `docs/debian.it.md`:
       dall'immagine netinst al servizio avviato su Debian 13 trixie, con
       dentro le cose che si scoprono solo provandole -- la password di root
       da lasciare vuota perche' l'utente finisca nel gruppo sudo, le quattro
       verifiche sulle scatolette Atom (larghezza dell'UEFI, audio Cherry
       Trail, `/dev/dri`, zram), il lampo del login, i cinque servizi accesi
       di serie che tengono l'orologio a meta', e il misuratore del
       compositore da lanciare sulla macchina vera.
       Il README principale si intitolava ancora **8.1**, nove versioni
       indietro, ed era il primo file che uno legge. Adesso non ha un numero
       -- un titolo con la versione dentro invecchia da solo -- e
       l'installazione si divide in due strade dichiarate, con il rimando al
       manuale del PC.
  17.3 **Doom e il Game Boy a tutto schermo.** *«Doom resta piccolo come se
       fosse su un dmd. Non va in full screen. Presumo anche PyBoy.»* Giusto
       tutte e due le volte, e per due motivi diversi.
       Il **Game Boy** era un difetto latente dalla 17.0: all'helper si
       passava la misura vera della tela e poi si leggevano fotogrammi da
       `256*64*3` byte **fissi**. A qualunque altra misura i due numeri non
       coincidevano e la pipe si desincronizzava per sempre. Adesso la misura
       la dice la tela, e l'helper -- che e' Python e onora gia'
       `--larghezza`/`--altezza` -- disegna grande quanto gli si chiede.
       **Doom** aveva la misura di uscita compilata dentro: `#define USCITA_L
       256`, `USCITA_A 64`. Sono diventate due opzioni, `--uscita-larga` e
       `--uscita-alta`, con il buffer allocato e un tetto a 1024 -- oltre non
       ci sarebbe niente da ingrandire, visto che Doom disegna 320x200.
       **Serve ricompilare l'helper** (`sudo /opt/dmd/doom/setup_doom.sh`):
       il sorgente e' cambiato, il binario no.
       E su una tela alta la **fascia non serve piu'**: esiste per schiacciare
       200 righe dentro 64, e dove lo spazio c'e' si prende il fotogramma
       intero con le sue proporzioni -- 256x160 su una tela da 192, cioe'
       1024x640 centrati su 1024x768.
       Sotto, `componi` accetta qualunque tela fino alla tela logica, non piu'
       solo i 256x64 del pannello: e' la riga che fa la differenza fra «a
       tutto schermo» e «una fascia come sul pannello», e serviva a tutte e
       due le partite. Una tela da 256x64 resta la striscia di sempre.
       I tredici giochi scritti per il pannello restano come sono: la loro
       geometria e' fatta di costanti di modulo e di righe assolute, e
       riproporzionarli e' il lavoro della 17.4.
  17.3.1 **Lo schermo nero: si metteva a tacere la console dopo aver preso la
       scheda.** *«Dopo l'aggiornamento lo schermo e' tutto nero»*, con il
       giornale pieno di `Could not queue pageflip: -22`. Il servizio era
       vivo e aveva lo schermo: fallivano tutti gli scambi di pagina.
       EINVAL da `drmModePageFlip` vuol dire che il framebuffer non
       corrisponde piu' al modo impostato sulla CRTC, e la colpa era
       dell'ordine: dalla 17.1.1 `zittisci_console` stava **in fondo** al
       costruttore della superficie, quindi SDL impostava il modo e subito
       dopo noi andavamo a toccare `fbcon`, che si riprendeva la CRTC con il
       suo. Da li' in poi il programma girava, credeva di disegnare, e non si
       vedeva niente: il nero era la console, non un difetto di disegno.
       Adesso la console si mette a tacere **prima** di prendere la scheda.
       Chi la prende per ultimo la tiene.
       E l'interruttore booleano `video.console_staccata` diventa
       `video.console` con tre valori: **zitta** (il predefinito: cursore e
       risparmio schermo spenti), **staccata** (`fbcon` staccata dal
       framebuffer, cosi' nessuno puo' riprendersi niente -- al prezzo che se
       il servizio muore lo schermo resta nero), **lascia** (non si tocca
       niente, il comportamento fino alla 17.1, come via d'uscita). Chi aveva
       messo `console_staccata: true` se la ritrova migrata su "staccata":
       l'aveva accesa proprio per questo.
  17.3.2 **SDL diceva di disegnare e non disegnava.** La 17.3.1 aveva
       sistemato l'ordine, ma lo schermo e' rimasto nero: *«ho caricato la
       17.3.1 ma lo schermo e' sempre buio»*. L'ordine non era la causa.
       La prova dal vivo ha messo le due strade una accanto all'altra sulla
       stessa macchina -- una VM con `virtio_gpu` -- e ha risposto senza
       possibilita' di equivoco: sul framebuffer il rosso compare e la barra
       scorre, con SDL arriva prima **`Could not set videomode on CRTC`** e
       poi i soliti `-22` a ripetizione. Non e' lo scambio di pagina che
       fallisce: e' che la CRTC non si riesce proprio a prendere, e i
       pageflip rifiutati sono la conseguenza.
       Il difetto vero non e' quello, pero'. Il difetto vero e' che **SDL
       sul KMS non solleva niente**: lo scrive sul canale degli errori e tira
       dritto. `set_mode()` restituisce una superficie regolare, `flip()` non
       si lamenta, e il programma passa le settimane convinto di disegnare
       mentre il vetro e' nero -- e `/dev/fb0`, che su quella stessa macchina
       funziona benissimo, non viene mai provato perche' la prima strada
       aveva «funzionato».
       Adesso la superficie SDL si controlla da sola: per il tempo
       dell'apertura e dei primi tre fotogrammi il canale degli errori viene
       dirottato su un file, e se ci si trova dentro una delle frasi che
       vogliono dire «non ho disegnato» la superficie **si rifiuta**, cosi'
       `_apri_superficie` passa alla successiva. Le righe non si perdono: si
       ristampano nel giornale di bordo, senza le ripetizioni -- quarantuno
       righe uguali diventano una.
       Il ripiego non e' silenzioso. Chi ripiega se lo porta scritto addosso,
       la pagina Video lo mostra in cima, e all'avvio si legge
       `[display] si ripiega su SuperficieFramebuffer -- ...`.
       Nuova `diagnostica/schermo_dal_vivo.py`: dipinge tre schermate piene
       sullo schermo vero -- framebuffer, SDL, SDL con la console staccata --
       e chiede quali si sono viste. Le altre prove di `display.py` girano su
       superfici finte apposta, perche' una macchina di sviluppo non ha un
       vetro; questa e' l'altra meta', e si lancia dove il vetro c'e'.
  17.3.3 **I due punti che lampeggiano spostavano le cifre.** *«Quando i due
       punti scompaiono, l'ultima cifra si sposta a sinistra di qualche
       pixel.»* Il lampeggio li sostituiva con uno spazio: con
       `DejaVuSansMono-Bold` -- il primo della lista, e quello che c'e' su un
       Raspberry -- occupano lo stesso posto e non si e' mai visto niente. Su
       una macchina senza quel font si ripiega su `DejaVuSans-Bold`, che e'
       proporzionale, e lo spazio e' piu' stretto dei due punti di quattro
       pixel a corpo 83: i minuti scattavano, e il riquadro piu' stretto
       spostava anche le ore dall'altra parte, per via del centraggio.
       Adesso il lampeggio **spegne** i due punti invece di sostituirli: la
       riga misurata e la penna sono sempre quelle di `14:22`. Con qualunque
       font, niente si puo' muovere. La prova guarda i pixel con tutti e due
       i font: deve sparire una colonna sola, larga quanto i due punti, in
       mezzo alle cifre.
       **E il font viaggia nel progetto.** Le proporzioni giuste restano
       quelle del monospaziato, e l'installer se ne occupa da solo: se il
       font di sistema c'e' non si tocca niente, se manca si prova
       `fonts-dejavu-mono` da apt, e se neanche quello si installa la copia
       che sta in `font/`, in `/usr/local/share/fonts/dmd/`. Niente rete:
       una copia dentro il progetto funziona anche su una macchina
       scollegata, e fra cinque anni, quando un indirizzo che oggi risponde
       potrebbe non rispondere piu'. `sources/clock.py` la cerca comunque da
       se', subito dopo quella di sistema, cosi' anche un aggiornamento OTA
       -- che `install.sh` non lo lancia -- si ritrova il font giusto.
       Licenza Bitstream Vera, che la ridistribuzione la permette
       espressamente: il testo sta in `font/LICENZA-DejaVu.txt`.
       **Le risoluzioni si leggono dal monitor.** La casella Risoluzione
       della pagina Video si apre su quello che la macchina dichiara in
       `/sys/class/drm/card0-*/modes` -- niente SDL, niente sessione
       grafica, si legge anche dal servizio. Solo le uscite collegate, e la
       stessa misura a frequenze diverse una volta sola. Resta una casella
       di testo, cosi' ci si puo' ancora scrivere quello che si vuole.
  17.3.4 **La voce «Video» sparisce dove non serve.** *«Il menu video non
       dovrebbe comparire se la piattaforma e' Raspberry ed e' configurato il
       DMD.»* Giusto: su un apparecchio col pannello quella pagina non ha
       niente da dire -- la risoluzione e' 256x64 e non si discute, il filtro
       DMD su un DMD vero non vuol dire niente, le due regioni nemmeno -- ed
       e' nata per i monitor.
       Contano tutte e due le condizioni. Un PC con `uscita: pannello`
       scritto a mano **non** e' un apparecchio col pannello: quel pannello
       non si accendera' mai, ed e' esattamente il caso in cui la pagina
       Video serve, perche' in cima c'e' scritto perche' il vetro e' nero.
       Sparisce la voce, non la pagina. Dentro la pagina Video si sceglie
       **Monitor**, e su un Pi con uno schermo sulla scrivania e' una scelta
       legittima: toglierla dal menu e basta vorrebbe dire renderla
       impossibile senza mettere le mani nel file di configurazione. Quindi
       le Impostazioni, sul pannello, mostrano un riquadro «Uscita video» che
       porta li'. E se ci si arriva per indirizzo, la voce ricompare nel menu
       finche' quella pagina e' aperta, altrimenti ci si ritrova senza il
       segnaposto di dove si e'.
  17.3.5 **Il cursore e i caratteri che comparivano premendo i tasti.** *«Ho
       avviato un gioco e vedevo il cursore lampeggiante. Inoltre se premo
       qualche tasto sulla tastiera, appaiono i caratteri in alto.»* Erano
       il cursore e l'eco del terminale, disegnati dal kernel sopra il
       nostro fotogramma.
       Il motivo e' il ripiego della 17.3.2. Con SDL non succedeva, perche'
       SDL, quando prende il KMS, mette da solo il terminale in modalita'
       grafica; sul framebuffer non lo fa nessuno, e la console resta viva
       sotto al disegno. Spegnere `cursor_blink` toglieva il lampeggio e
       basta: l'eco dei tasti il kernel la disegna comunque.
       Adesso «zitta» -- il predefinito -- mette il terminale in modalita'
       grafica con `KDSETMODE`, come fa SDL. Il kernel smette di disegnare
       sulla console: niente cursore, niente eco, niente prompt di login.
       Non e' una porta che si chiude dietro: `rianima_console()` rimette la
       modalita' testo quando il servizio si ferma, ed e' registrata anche
       su `atexit`, per le uscite che da li' non passano. Resta scoperto
       solo un `kill -9`, e il manuale di Debian dice la riga per rimediare.
       Non si tocca invece la **tastiera** (`KDSKBMODE` a `K_OFF`), che
       toglierebbe anche i caratteri dalla coda del terminale: se il
       programma morisse prima di rimetterla a posto, su quel terminale non
       si potrebbe piu' scrivere. Il prezzo e' che i tasti premuti durante
       una partita ricompaiono sulla riga del `login:` quando il servizio si
       ferma: e' l'eco che riemerge, e si preferisce quello a una tastiera
       che puo' restare morta.
  17.3.6 **Il cursore tornava lo stesso, e la colpa era della mia memoria.**
       *«Nonostante le tue correzioni, continuano ad apparire caratteri.»*
       La 17.3.5 metteva il terminale in modalita' grafica e poi si fidava
       di una sua variabile. Ma sulla macchina dove serve il primo
       tentativo e' sempre SDL, SDL fallisce, e `pygame.display.quit()`
       **rimette il terminale in modalita' testo** uscendo -- rimette a
       posto quello che crede di aver preso. La chiamata successiva, quella
       del framebuffer, trovava la variabile gia' a vero e non faceva
       niente. Il terminale restava di testo, e il cursore e l'eco dei tasti
       tornavano a disegnarsi sopra la partita.
       Adesso si guarda **com'e' adesso** e non com'era quando l'abbiamo
       chiesto: `KDGETMODE` prima di `KDSETMODE`. E non basta una volta
       sola: ogni trenta fotogrammi -- circa un secondo -- la superficie del
       framebuffer ricontrolla, e se qualcuno ha rimesso la modalita' testo
       da sotto la riprende. Costa una `ioctl` che non legge un byte dal
       disco.
       **La scheda di Super Quiz** prende la riga intera. Dentro ha quattro
       musiche, il tempo di risposta e una pulsantiera di prova: in una
       colonna della griglia diventava una striscia stretta e alta un metro
       accanto a schede alte un dito. I suoi comandi adesso si dispongono in
       colonne per conto loro, e su un telefono tornano in fila.
  17.4 **I giochi su una tela qualunque: le fondamenta, e i primi due.**
       *«I giochini sono sempre per dmd. Non vengono riproporzionati.»* Vero,
       e il censimento dei tredici ha detto perche' non bastava una
       moltiplicazione: la geometria di ogni gioco e' fatta di costanti di
       modulo, di righe assolute, di sprite disegnati a mano, di fisica in
       pixel al secondo quadrato e di equilibri tarati su 64 righe.
       Riproporzionarli e' riprogettarli, uno per uno.
       Quindi prima le fondamenta. `LARGHEZZA`, `ALTEZZA` e `CAMPO` non sono
       piu' il destino: `Gioco` ha una tela (`largo`, `alto`) e un campo
       (`campo_x/y/l/a`), e `configura_tela` gliela dice. Chi non l'ha ancora
       imparata lo dichiara (`TELA_LIBERA` falso) e resta 256x64 ingrandito
       di un intero, esattamente come prima: **i giochi si convertono uno
       per volta senza che gli altri si rompano nel frattempo.**
       **Il tabellone cambia posto.** Sul pannello resta la colonna di
       destra: il 4:1 la impone, ed e' il ragionamento della 3.6. Da
       novantasei righe in su diventa una striscia di sette in cima, e il
       campo si riprende le 56 colonne **e** tutte le righe in piu'. Anche
       «GAME OVER» scende al centro del campo invece di restare a meta' di
       64 righe.
       E il taglio ai bordi segue la tela. Fino alla 17.3 `_riga_di_bit`
       tagliava sulle costanti 256x64: su una tela alta qualunque scritta
       sotto la riga 64 sarebbe sparita **in silenzio**, che e' il modo
       peggiore di rompersi.
       **Convertiti: Snake e Breakout.** Snake calcola la casella dal campo
       -- quadrata, sempre: due lati diversi e il serpente va piu' veloce in
       una direzione che nell'altra -- e passa da 49x15 a 50x36 caselle.
       Breakout tiene due fattori, uno per asse, e con quelli muove mattoni,
       racchetta, palla e velocita'; l'angolo di rimbalzo si conserva **in
       proporzione al campo** e non in radianti, se no su un campo tre volte
       piu' alto un tiro a sessanta gradi diventerebbe quasi verticale.
       Su 200x64 tutti e due tornano al numero esatto che avevano, e la
       nuova `diagnostica/prova_giochi.py` lo controlla misura per misura --
       piu' la prova che conta davvero: la stessa partita, con lo stesso
       seme, rompe gli stessi mattoni sulle due tele.
       Restano da convertire gli altri undici. Bongo per primo, che e' il
       piu' facile dei difficili: il censimento dice che basta far scendere
       la base dei palazzi, perche' quello che conta in una parabola e' il
       dislivello fra i tetti e quello non cambia.
  17.4.1 **La tela non arrivava al gioco, e il terminale tornava di testo.**
       Due difetti in una volta, e tutti e due nella stessa riga di
       ragionamento: una cosa provata nei pezzi e non nel percorso intero.
       **I giochi restavano 4:1.** Le fondamenta erano giuste, i due giochi
       convertiti erano giusti, e sullo schermo non cambiava niente: a
       `GiochiSource` si passava `display.width/height`, cioe' la tela del
       **DMD** -- 256x64 anche su un monitor -- invece di `tela_piena`, che
       e' quella che prendono Doom e il Game Boy dalla 17.3. Una riga.
       Adesso la prova segue il percorso intero, dalla riga di `dmdd` fino
       alla tela che il gioco si ritrova addosso.
       **Il testo del login tornava premendo Invio** fra una partita e
       l'altra. Il ricontrollo della modalita' grafica stava dentro la
       superficie del framebuffer e si contava in **fotogrammi**: ma un
       fotogramma che non cambia non si ridisegna, e il momento in cui
       `getty` si riprende il vetro e' proprio quello in cui lo schermo sta
       fermo. Il controllo non girava mai quando serviva. Adesso lo chiede
       il giro di disegno, quattro volte al secondo, che gira comunque: sono
       tre chiamate di sistema, ed e' la differenza fra un lampo che si
       intravede e una riga di login che resta li'.
       Su una macchina che fa solo da apparecchio, la risposta definitiva
       resta `video.console: "staccata"`: con `fbcon` staccato dal
       framebuffer nessuno puo' scriverci sopra, nemmeno quando il
       terminale torna in modalita' testo.
  17.4.2 **Pongo e T-Rex.** Due conversioni, due strade diverse, e la
       differenza la fa la forma del gioco.
       **Pongo** e' un campo chiuso, e si riproporziona come Breakout: due
       fattori, uno per asse. Racchette piu' alte, rete col passo in
       proporzione, punti piu' grandi -- ma di un salto intero, perche' il
       font si ingrandisce replicando pixel e mezzo pixel non esiste -- e
       l'angolo di rimbalzo conservato in proporzione al campo. La pallina
       prende la **media** dei due fattori e non il minimo: attraversa
       campo aperto e deve vedersi, mentre in Breakout vive in mezzo a una
       griglia di mattoni e il minimo e' piu' prudente.
       **T-Rex scorre di lato**, e li' il 4:3 impone uno scambio: lo
       schermo e' piu' alto ma non piu' largo, quindi o le figure restano
       piccole, o si ingrandiscono e si vedono arrivare per meno tempo. La
       scelta e' stata la seconda, e la si e' presa guardando i numeri: a
       zoom due un cactus attraversa in poco piu' di un secondo invece che
       in due e mezzo; a zoom tre in otto decimi, e non si fa piu' in tempo
       a saltarlo. Quindi `ZOOM_MAX = 2`.
       Il modo in cui e' fatto e' la parte che conta: **il mondo di T-Rex
       resta in unita' di pannello**. La fisica, le velocita', i salti, le
       maschere di collisione non sono stati toccati -- il mondo e' sempre
       alto 64 e largo 256 unita'. Cambia soltanto lo zoom con cui lo si
       disegna, e di conseguenza quante unita' ci stanno nella tela: a zoom
       due la finestra e' larga 128 unita' invece di 256. Lo zoom vive in
       due funzioni di disegno, e nient'altro del gioco sa che esista.
       La prova lo mostra: stessa partita, stesso seme, **stesso punteggio**
       sulle due tele, per tutti e quattro i giochi convertiti.
  17.4.3 **Mine vaganti e Kingo Bongo.** Sei su tredici.
       **Mine vaganti** e' vettoriale: le mine ruotano, la nave ruota, e
       tutto e' fatto di raggi. Due fattori diversi sui due assi farebbero
       diventare una mina un'ellisse che cambia misura mentre gira. Quindi
       uno zoom intero solo, come in T-Rex, e il campo che vive in unita'.
       Qui pero' il guadagno e' doppio: il campo cambia **forma**, dal
       4,5:1 del pannello a qualcosa di quadrato, e per un campo di
       asteroidi e' esattamente quello che ci vuole -- c'e' davvero dove
       scappare in verticale. Per questo lo schiacciamento verticale delle
       mine, che sul pannello vale 0,6 perche' cinquantasette righe sono
       poche, si rilassa fino a sparire. I semi del fondo seguono la
       densita' per area, non il numero.
       Il disegno non e' stato toccato: il campo si costruisce in unita'
       come sempre e si ingrandisce di un intero prima di attaccarlo alla
       tela. Gli spessori delle linee -- tre pixel per il bagliore, uno per
       il filo -- vengono su giusti da soli.
       **Kingo Bongo** non si puo' ingrandire: i due gorilla devono stare
       tutti e due nello schermo, e le colonne restano 256. E' il caso in
       cui vale la tua intuizione, e il censimento l'ha confermata con i
       numeri: in una parabola conta il **dislivello fra i tetti**, e quello
       non cambia se i palazzi si allungano tutti insieme verso il basso.
       Quindi i palazzi si allungano -- il piu' basso passa da tre righe a
       centosette -- e la traiettoria e' identica a quella del pannello,
       senza ritarare niente.
       Il cielo cresce, ma non quanto la tela: a 45 gradi l'apice sta a un
       quarto della gittata, e la gittata e' inchiodata dalla larghezza. Con
       un cielo tre volte piu' alto la banana non ci arriverebbe mai, e quel
       «esce dal bordo di sopra» che fa parte del gioco sparirebbe. Ventotto
       righe di cielo diventano cinquantuno, e le stelle crescono con lui.
       Restano Invasori, Squadriglia, Gnam e Super Quiz.
  17.4.4 **Si scarica da GitHub, e le istruzioni lo dicono.** Il repository
       e' pubblico, quindi sulla macchina basta `git clone` -- niente
       account, niente chiavi, e soprattutto niente copiare un archivio da
       un altro computer. Il manuale di Debian e il README raccontavano
       ancora la strada vecchia, con `scp` da un Mac, che era quella giusta
       quando il programma non stava su GitHub.
       Adesso dicono le due strade vere: `git clone` -- consigliata, perche'
       la cartella resta collegata e aggiornare diventa `git pull` e
       `update.sh` -- e, per chi non vuole git, l'archivio del ramo con
       `curl`, che su Debian c'e' gia'. Con la nota che li' la cartella si
       chiama `zedmd-pi-main` e non `zedmd-pi`, perche' e' GitHub a
       nominarla cosi'.
       E una sezione nuova sull'**aggiornare**, che non c'era: la pagina
       Aggiornamenti, `git pull`, o il riscaricamento dell'archivio. Con il
       promemoria che `update.sh` non tocca `/etc/dmd/config.json`.
       Le istruzioni sono state **eseguite** prima di scriverle, da un clone
       anonimo: 192 file, zero alterati, i permessi di esecuzione al loro
       posto e `piattaforma.py` che risponde.
  17.4.5 **Invasori, e tornano le cinque file.** Sette su tredici.
       Qui lo zoom non si poteva usare, e il motivo e' aritmetico: gli
       alieni sono larghi otto pixel e le colonne sono otto, e con un passo
       doppio la schiera occuperebbe 268 colonne su 256. Non ci starebbe, e
       soprattutto non avrebbe piu' dove muoversi di lato -- che e' tutto il
       gioco. Quindi gli alieni restano della loro misura e cresce lo
       **spazio fra loro**: la schiera si allarga, la discesa si allunga, e
       ci mette molto piu' tempo ad arrivarti addosso.
       Il regalo vero e' un altro. Nel cabinato del 1978 le file sono
       **cinque**, e qui erano tre solo perche' su 64 righe le altre due non
       ci stavano. Da 128 righe in su tornano cinque, con i tipi
       dell'originale: una fila del primo, due del secondo, due del terzo. I
       punti seguono il tipo, non piu' il numero di fila.
       Rifatti anche due numeri scritti a mano: l'arco del riparo stava «a
       cinque pixel dal bordo», che su un riparo piu' largo non e' piu' il
       centro di niente, e il buco che apre un colpo era 3x3 fisso, che su
       ripari piu' spessi li rendeva quasi indistruttibili.
       Questa e' la prima conversione in cui la partita sulle due tele **non
       e' la stessa**, ed e' voluto: con cinque file invece di tre il gioco
       e' un altro. La prova quindi non pretende lo stesso punteggio -- che
       sul pannello resti identico al pixel, e che sulla tela alta la schiera
       abbia dove muoversi e stia tutta sopra i ripari.
  17.4.6 **`nomemacchina.local` non rispondeva, e mancava un pacchetto.**
       *«Ho chiamato il computer virtuadmd, mi aspettavo di accedervi
       scrivendo virtuadmd.local.»* Aspettativa giusta, e il motivo per cui
       non succedeva e' che su Raspberry Pi OS **avahi c'e' di serie**: in
       sette anni di Raspberry la cosa non si e' mai notata, perche' non
       c'era niente da installare. Su una Debian minimale non c'e'.
       `install.sh` adesso installa `avahi-daemon` e `libnss-mdns`, che
       fanno due cose diverse e vale la pena distinguerle: il primo fa in
       modo che **questa** macchina risponda al suo nome -- ed e' quello che
       serve per scrivere `virtuadmd.local` dal Mac -- il secondo che
       **questa** macchina sappia chiamare le altre per nome, che serve a
       lei per raggiungere il broker MQTT o la cassa AirPlay senza IP.
       Alla fine l'installazione lo dice: *«questa macchina risponde come
       virtuadmd.local»*. E il manuale di Debian spiega anche il caso che
       fa impazzire, cioe' due macchine con lo stesso nome: avahi rinomina
       la seconda in `-2` da sola, e quando `.local` smette di rispondere
       senza motivo e' il primo sospetto.
  17.4.7 **Il monitor va in standby quando il DMD si spegne.** *«Quando premo
       il tasto spegni DMD, sarebbe possibile mandare un segnale di standby
       al monitor?»* Si', e senza dipendenze: il valore `4` di `FB_BLANK_*`
       scritto in `/sys/class/graphics/fb0/blank` e' `FB_BLANK_POWERDOWN`, e
       il driver lo traduce in DPMS verso il monitor. LED arancione, pannello
       spento, consumo che se ne va.
       Prima di scriverlo nel programma lo si e' **provato sulla macchina
       vera**, perche' non tutti i driver propagano il blanking a DPMS e non
       tutti i monitor lo onorano. Quello di prova ci ha messo quindici
       secondi a decidersi: e' il monitor, non noi, e intanto lo schermo e'
       gia' nero.
       Tre dettagli di ordine, e nessuno e' casuale. Lo standby arriva
       **dopo** il fotogramma nero, cosi' se il monitor non onora il segnale
       resta comunque nero invece di restare acceso sull'ultima cosa che
       c'era. Il risveglio arriva **prima** di disegnare, perche' un
       fotogramma mandato a uno schermo addormentato e' un fotogramma perso.
       E alla chiusura del servizio il monitor si riaccende comunque:
       lasciarlo addormentato senza nessuno che lo risvegli sarebbe un guasto
       travestito da funzione.
       Un interruttore nella pagina Video, acceso di serie, e **solo dove c'e'
       un monitor**: sul pannello LED «spento» vuol dire matrice a zero, e non
       c'e' nessuno a cui mandare un segnale.
  17.4.8 **Squadriglia.** Otto su tredici, e restano i due veri: Gnam e
       Super Quiz.
       Scorre di lato come T-Rex, quindi vale lo stesso scambio e la stessa
       tecnica: il mondo vive in unita', lo zoom e' intero, e lo zoom esiste
       **in una funzione sola** -- quella che mette un pixel sulla tela.
       Rotte, collisioni e velocita' non sanno nemmeno che la tela sia
       diversa.
       Una cosa pero' non si poteva lasciare com'era: le posizioni
       orizzontali scritte come numeri assoluti su un pannello largo 256.
       «Non oltre la colonna 120» su un mondo largo 128 vorrebbe dire
       lasciarti arrivare in fondo al cielo nemico; «quando il caccia arriva
       alla colonna 190 comincia la picchiata» non vorrebbe dire niente.
       Quelle tre -- il limite di avanzata, l'innesco della picchiata, il
       centro del giro della morte -- seguono la larghezza del mondo.
       Le onde del mare seguono l'**area**, non il numero: ventisei su un
       mare che cambia forma sarebbero una manciata o una folla.
       Si gioca un po' piu' stretti, ed e' il prezzo che era stato messo in
       conto: il mondo e' largo 128 unita' invece di 256, quindi un caccia
       attraversa in meta' tempo. In cambio gli aerei sono grandi il doppio
       e il mare ha dove respirare.
  17.4.9 **Super Quiz e Gnam: tredici su tredici.**
       **Super Quiz** e' l'unico gioco fatto solo di parole, e per lui
       riproporzionare non vuol dire ingrandire delle figure: vuol dire
       decidere quanto e' grande il testo e quante righe ci stanno. Prima
       pero' bisognava insegnare al font a ingrandirsi, perche' il 3x5 del
       progetto era a misura fissa: adesso `scrivi`, `larghezza_testo` e
       `centra` prendono una scala intera, e ogni pixel diventa un quadrato.
       Si **replica**, non si interpola: un glifo ingrandito resta netto, ed
       e' la stessa ragione per cui quel font e' disegnato a mano invece di
       essere un file.
       La scala e' **due**, e il perche' e' aritmetico: a tre su 256 colonne
       ci stanno venti caratteri per riga, e una domanda da centoventi
       caratteri vorrebbe sei righe -- piu' di quante ne restano per le
       risposte. A due ce ne stanno trentadue, la domanda ci sta in tre
       righe, e le quattro risposte tornano in **colonna sola** invece che
       nelle due colonne da sedici caratteri che su 64 righe erano l'unico
       modo di farcele stare.
       Le due disposizioni adesso stanno scritte una accanto all'altra in
       una tabella sola, invece di essere sparse in otto metodi di disegno.
       **Gnam** ha un tetto, ed e' il labirinto stesso: e' arte disegnata a
       mano, sedici righe da venticinque caratteri specchiate, e le sue
       cinquanta colonne devono stare nella larghezza della tela. A quattro
       pixel per casella fanno duecento -- le colonne del pannello, esatte --
       a cinque fanno duecentocinquanta, e a sei sarebbero trecento. Quindi
       su un monitor Gnam cresce **di un quarto** e si centra. Crescere di
       piu' non e' una moltiplicazione: vuol dire un labirinto nuovo,
       disegnato da una persona e riprovato per raggiungibilita'.
       Nel farlo e' venuta fuori una trappola che aspettava: l'avvolgimento
       del tunnel era `% CAMPO`, cioe' la larghezza del **campo**, e
       funzionava solo perche' cinquanta caselle da quattro pixel fanno
       esattamente le duecento colonne del pannello. Due numeri uguali per
       coincidenza. Appena le due misure si separano -- ed e' quello che
       succede su un monitor -- Gnam sarebbe sparito nello scarto.
  17.4.10 **Due regioni anche su uno schermo ultralargo, e il pannello che
       parlava inglese.** Due difetti diversi, trovati tutti e due su una
       macchina vera.
       **Su un 2560x1080 le due regioni non si formavano.** Il conto della
       scala prendeva sempre il moltiplicatore **piu' grande**, cioe' quello
       che riempie la larghezza: dieci. A dieci la tela logica viene alta
       108 righe, e 108 non bastano a due tele da 64 -- quindi una regione
       sola, uno schermo enorme, e niente orologio sopra e media sotto.
       Adesso si prende la scala piu' grande che lascia stare **due** tele
       in altezza. Su quello schermo scende da dieci a otto: il disegno e'
       largo 2048 invece di 2560, con due bande ai lati, e in cambio ci sono
       135 righe logiche e le due regioni. Dove la scala massima gia'
       lasciava due tele -- 1024x768, 1920x1080, 2560x1440 -- il conto nuovo
       da' esattamente lo stesso numero di prima.
       **E il pannello parlava inglese.** *«Nelle previsioni del tempo,
       domani viene mostrato come Tomorrow.»* La regola e' scritta anche in
       `config.json`: «`web.language` non ha effetto sul testo mostrato sul
       pannello, che segue `clock.language`». Solo che `Source.t()` guardava
       proprio `web.language`, che di serie e' **vuoto** -- vuol dire
       «decidi tu dalla lingua del browser» -- e il vuoto cadeva su
       `FALLBACK`, che e' l'inglese.
       Si vedeva nel meteo, ma riguardava **tutte** le sorgenti che scrivono
       una parola sul vetro: quattordici punti in sei file. Adesso il testo
       senza lingua esplicita segue `clock.language`, e una lingua chiesta
       da una pagina web continua a vincere su tutto.
  17.4.11 **Le due regioni su uno schermo 21:9, senza rimpicciolire niente.**
       *«Non possiamo riproporzionare la larghezza del layer, per il 21:9, in
       modo da far stare 2 righe?»* La domanda giusta, e la risposta e'
       anche meglio: la larghezza non si tocca affatto.
       La 17.4.10 aveva risolto rimpicciolendo -- scala da dieci a otto, due
       bande nere ai lati, 2048 pixel invece di 2560. Funzionava, ma pagava
       la soluzione sul lato sbagliato. Il problema non era la scala: era la
       **spartizione delle righe**. Le due regioni si dividevano sempre a
       meta', e su 108 righe logiche la meta' fa 54 -- meno delle 64 che una
       sorgente disegna, quindi non ci stava e le regioni non si facevano.
       Adesso, dove la meta' non basta, il contenuto prende **esattamente la
       sua tela** -- 64 righe -- e l'orologio tutto quello che resta. Su un
       2560x1080 fa 36 righe di orologio e 64 di contenuto, con il disegno
       largo tutti i 2560. Trentasei righe logiche su uno schermo ingrandito
       dieci volte sono 360 pixel di cifre: l'orologio ci sta comodo, e
       ridimensionarsi lo sa fare dalla 17.2.
       Dove la meta' basta -- 1024x768, 1920x1080 -- resta la meta' esatta,
       che e' quello che era stato chiesto allora: «50% dello schermo
       all'orologio, il restante 50% ai medi».
       E la domanda che decide se dividere non e' piu' «quante tele da
       pannello ci stanno», che su un 21:9 rispondeva **una**: e' piu'
       modesta e piu' giusta -- ci sta una sorgente con la sua tela, piu' un
       orologio che si legga?
  17.4.12 **Le proporzioni dell'orologio su una regione bassa.**
       *«La scritta della data e' troppo grande rispetto all'ora. L'ora e'
       troppo piccola rispetto a tutto il resto.»* Dalla foto di un 2560x1080
       con le due regioni della 17.4.11 al lavoro.
       Due conti sbagliavano insieme, e solo lì: la regione dell'orologio su
       un 21:9 e' alta **36 righe logiche**, cioe' **meno** delle 64 del
       pannello, e tutti e due i conti davano per scontato che la tela
       crescesse. Le cifre prendevano il sessanta per cento dell'altezza --
       che a 36 righe fa 21 contro le 38 del pannello -- e i testi seguivano
       la sola larghezza, che su un 21:9 e' quella del pannello: la data
       restava a corpo 12, grande come sul pannello, accanto a cifre piu'
       piccole di quelle del pannello.
       Adesso i testi seguono il **minore** fra i due fattori, che tiene
       tutte e due le promesse -- su una tela alta vale la larghezza e la
       data resta piccola, su una regione bassa vale l'altezza e la data si
       rimpicciolisce con lei -- e sotto le 64 righe le cifre prendono tutto
       lo spazio sopra la banda degli orari, invece di una frazione tarata su
       una tela che cresce.
       A 36 righe: ora da 21 a **27**, data da 12 a **7**, banda da 10 a
       **6**. A 256x64 i due fattori valgono entrambi uno e il pannello non
       si muove di un pixel: ora 38, data 12, banda 10, come dalla 1.0.
  17.4.13 **I fusi orari si leggono anche sulla regione di un 21:9.**
       *«I testi del fuso orario sono troppo piccoli e illeggibili.»* Dalla
       foto di un 2560x1080 con la 17.4.12 installata: l'ora adesso era
       grande, ma la banda delle citta' era diventata corpo 6.
       Il difetto non era la misura sullo schermo -- sei righe logiche per
       dieci fanno sessanta pixel, un'altezza da titolo -- era la
       **risoluzione**: con sei righe una lettera non si forma, e il filtro
       DMD ingrandisce la macchia.
       Due correzioni, una per causa. **Il pavimento dei testi e' il
       pannello**: sotto quei corpi non si scende, perche' si leggono su un
       pannello vero da sempre, e a pagare sono le cifre, che di spazio ne
       hanno; dove non c'e' posto per tutti e due e' la banda a cedere, e
       l'ora non scende mai sotto il suo minimo. **E la scala non e' piu'
       sempre la piu' grande**: se da quella viene fuori una regione
       d'orologio troppo bassa, si scende di una scala finche' la larghezza
       non costa troppo -- al massimo un quindici per cento.
       Su un 2560x1080 fa scala 9 invece di 10: la regione dell'orologio
       passa da 36 righe logiche a 48, le cifre da 23 a 33, la banda e la
       data tornano a 10 e 12. Il prezzo sono due bande nere da 128 pixel,
       un ottavo dello schermo; la 17.4.10 ne chiedeva un quinto, e per
       quello era stata scartata.
       Dove la scala massima gia' andava bene -- 1024x768, 1920x1080,
       2560x1440, 4K -- non cambia niente, e il pannello LED nemmeno.
  17.4.14 **Quattro segnalazioni dello stesso pomeriggio.**
       *«Il radar va in confusione quando amplio il raggio e ho molti
       voli»*, e quello che si vedeva erano dati sbagliati. La sfilata degli
       aerei non aveva un tetto: trenta aerei da dieci secondi fanno cinque
       minuti, e quello che va sul pannello e' la fotografia scattata
       all'inizio del giro -- al quinto minuto quella distanza di passaggio
       e' una notizia vecchia. Peggio: una cadenza vera di cinque minuti
       sfonda `TRATTO_MASSIMO_S`, quindi due posizioni non si uniscono piu'
       con un segmento e il radar perde il suo stimatore migliore proprio
       dove c'e' piu' traffico. Adesso la sfilata dura al massimo quanto
       l'intervallo; chi resta fuori e' nel registro e al giro dopo ha la
       precedenza, e la riga di stato lo dice.
       *«Il gioco Quiz time ora e' in inglese.»* Lo stesso difetto della
       17.4.10, un piano piu' sotto: i giochi chiedevano la lingua a
       `web.language`, che di serie e' **vuoto** -- vuol dire «decidila dal
       browser» -- e il vuoto passato a `i18n.resolve` diventa inglese. La
       regola adesso sta scritta una volta sola, in
       `sources.base.lingua_del_pannello`, e la usano i giochi, il meteo e i
       compleanni: sul vetro comanda `clock.language`.
       *«In Accade oggi i testi finiscono a ridosso della scritta.»* Il
       paragrafo partiva all'altezza di una frazione fissa -- riga 11 su 64
       -- e il titolo scritto dalla riga 1 arriva alla 10: un pixel di aria,
       con la colonna del testo che per di piu' passa sotto il titolo.
       Adesso comincia dove comincia l'anno, e le righe che si vedono
       restano tre.
       *«I giochi sul mini PC Z83 col monitor 21:9 sono lenti e a scatti:
       risoluzione o risorse?»* Tutte e due, e sono fattore e
       moltiplicatore: il filtro DMD lavora sui pixel veri -- 22,9 ms a
       2560x1080 contro 4,3 a 1024x768, su una CPU di fascia alta -- e su un
       Atom quel conto si moltiplica. Non si indovina, si misura:
       `diagnostica/misura_video.py` cronometra i quattro stadi del
       fotogramma su **quella** macchina e dice se ci si sta dentro.
  17.4.15 **Il filtro DMD per colore, e il menu delle risoluzioni che si
       apre.**
       *«Abbassa il numero di colori.»* L'idea giusta, e viene da chi
       guardava gli scatti. Il filtro moltiplicava ogni pixel **vero** per
       la maschera: a 2560x1080 sono due milioni e mezzo di moltiplicazioni
       per tre canali, trenta volte al secondo, ed e' la voce piu' cara del
       fotogramma. Ma la maschera e' la stessa piastrella ripetuta, e un
       pixel della tela diventa sempre quella piastrella tinta del suo
       colore: il risultato dipende dal **colore**, non da dove sta. Con una
       dozzina di colori -- quelli di un gioco -- le piastrelle diverse sono
       una dozzina, si tingono una volta sola, e il fotogramma diventa una
       copia. Non cambia un pixel, e una prova lo verifica a tappeto su
       quattro risoluzioni e con la luminosita' abbassata. Dove non si puo'
       fare -- una fotografia, un fotogramma di video, oltre mille colori --
       si torna da sola alla strada di sempre, e il conto dei colori lo fa
       PIL in microsecondi. Si spegne con `video.filtro_a_colori`.
       *«Dopo aver selezionato una risoluzione, il menu a tendina non mostra
       nient'altro: devo cancellare il testo per rivedere le altre.»* Era
       una casella di testo con un `datalist`, e un `datalist` filtra i
       suggerimenti con quello che c'e' gia' scritto: con una risoluzione
       impostata l'unico suggerimento che corrispondeva era quella. Adesso
       e' un elenco vero, con «automatica» in cima, e una misura scritta a
       mano non si perde. Dove il monitor non dichiara niente resta la
       casella, che e' il caso per cui era nata.
  17.4.16 **Il cartello degli indirizzi, il monitor che arriva dopo, e
       l'ingrandimento che non sfuma.**
       *«Sarebbe utile che all'avvio sia il DMD sia il monitor pubblichino
       per 5 secondi il loro IP o il loro indirizzo .local.»* Adesso lo
       fanno: cinque secondi di cartello, il nome `.local` e l'IPv4, e poi
       via. Prende la **presa** del pannello invece di vincere una gara di
       priorita': per quei cinque secondi lo schermo e' suo, niente regioni
       e nessuna sorgente che lo scavalca -- un indirizzo letto a meta' non
       serve. L'IPv4 si trova senza `nmcli`: un socket UDP verso un
       indirizzo di documentazione, nessun pacchetto spedito, e il kernel
       dice da quale scheda sarebbe uscito.
       *«Se il sistema si avvia con il monitor staccato, permane la finestra
       di login e non ritenta di agganciarsi.»* Era vero: l'uscita video si
       provava una volta sola. Adesso, quando non si apre, una vedetta
       guarda ogni dieci secondi se in `/sys` e' comparso un connettore
       collegato -- una lettura di file, non un tentativo di aprire SDL -- e
       solo allora riprova. Quando ci riesce mette la nuova uscita al posto
       della vecchia e rifa il cartello degli indirizzi, che e' esattamente
       quello che serve a chi ha appena attaccato un monitor per vedere che
       cosa c'e' dentro. Se la tela cambiasse misura, esce con un codice di
       errore e systemd riavvia pulito.
       *«Sembra che sia stato applicato un antialiasing.»* Un posto dove il
       disegno poteva sfumare c'era davvero: quando la misura composta non
       e' quella del framebuffer, si ridimensionava **senza dire con quale
       filtro**, e il valore di serie di PIL e' il bicubico. Un pannello DMD
       sfumato non e' piu' un pannello DMD. Adesso e' a blocchi, come tutto
       il resto della catena.
  17.4.17 **I pixel dentro la memoria dello schermo, senza copie di mezzo.**
       La misura che ha cambiato le idee, fatta sul mini PC Atom con un
       fotogramma da 2560x1080 e il filtro spento: composizione 24,6 ms,
       **impacchettamento 49,5 ms**, scrittura 8,6. Il collo di bottiglia
       non era il disegno: era la consegna -- `tobytes("raw", "BGRX")`
       costruisce undici megabyte in un buffer nuovo, la `write` li ricopia
       nel kernel e il kernel li ricopia nello schermo. Tre giri per gli
       stessi pixel, ottantadue millisecondi, dodici fotogrammi al secondo.
       Adesso la memoria dello schermo si mappa una volta sola e i pixel ci
       si scrivono dentro **al loro posto definitivo**: tre colonne di
       numpy, niente buffer intermedio, niente `write`. Il quarto byte --
       la X di BGRX, che nessuno guarda -- si azzera all'apertura e non si
       tocca piu': un quarto del lavoro in meno a ogni fotogramma.
       Dove non si puo' fare -- niente numpy, `mmap` rifiutata, riga
       allineata in modo insolito -- si torna alla strada di prima, che non
       ha mai smesso di funzionare, e i byte scritti sono identici: una
       prova li confronta a 32 e a 16 bit.
       E **la misura la decide il framebuffer, non la configurazione**: una
       risoluzione chiesta nella pagina Video non si applica a questa
       strada, dove non si cambia modo video. Prima la si prendeva per
       buona, e scrivere righe della lunghezza sbagliata non da' uno
       schermo piu' piccolo: ne da' uno storto.
  17.4.18 **Il fotogramma scritto dentro lo schermo, invece che composto e
       poi ricopiato.**
       I numeri dell'Atom, a 2560x1080 con il **filtro acceso**: comporre
       64,7 ms, consegnare 34. Dieci fotogrammi al secondo, e la 17.4.17 da
       sola non bastava -- perche' il problema non era la consegna, erano
       **due lavori che facevano lo stesso lavoro**. Comporre vuol dire
       costruire un'immagine da undici megabyte; consegnare vuol dire
       ricopiarla. Undici megabyte scritti due volte.
       La via dei colori sapeva gia' che un pixel della tela diventa sempre
       la stessa piastrella tinta del suo colore. Allora la piastrella si
       scrive **direttamente dove deve stare**, riga per riga, dentro la
       memoria dello schermo: niente immagine intermedia, niente copia,
       niente `tobytes`. Una passata sola, e le righe si scrivono per intero
       e in ordine, che e' come la memoria di uno schermo vuole essere
       scritta.
       Misurato in laboratorio sullo stesso fotogramma: **3,9 ms contro
       21,1**. Il conto vero lo fara' l'Atom.
       Gli stessi pixel di prima, e due prove lo verificano: la schermata
       intera e le due regioni, con il filtro acceso e spento, confrontate
       con quello che usciva da `componi`. Dove la strada non si puo' fare
       -- una fotografia, troppi colori, niente numpy, SDL invece del
       framebuffer -- si compone e si consegna come sempre.
  17.4.19 **Il testo netto, dove il pixel logico e' grosso.**
       *«Col filtro spento, potremmo avere delle linee piu' secche e
       nitide, con meno antialiasing?»* Si', e il posto dove intervenire non
       e' alla fine della catena: e' all'inizio. PIL disegna le lettere con
       i bordi **sfumati** -- mezzi accesi -- e su un pannello LED e' giusto
       cosi', perche' un LED a meta' intensita' esiste. Ma su un monitor
       quella tela viene ingrandita nove volte, e ogni mezzo pixel diventa
       un quadrato grigio da 9x9 accanto a uno arancione: non una
       sfumatura, un mattone. Da li' veniva l'impressione dell'antialiasing
       acceso per sbaglio.
       Con i punti accesi quel mattone torna a essere un punto meno acceso e
       si legge bene; senza punti, no. Quindi `video.testo_netto`: **auto**
       lo accende dove serve -- monitor e filtro spento -- **si** sempre,
       **no** mai, com'era prima.
       Si applica in un posto solo: le sorgenti sono venticinque e ognuna si
       fa il suo `ImageDraw`, e passare un'opzione da venticinque parti
       sarebbe stato un modo di sbagliarla in ventiquattro. Si cambia quello
       che `ImageDraw.Draw` restituisce, una volta, e si torna indietro
       quando si vuole.
  17.4.20 **La finezza della tela: linee vere invece di mattoni.**
       *«Con la risoluzione del monitor non si potrebbero ottenere delle
       linee simili a vettoriali?»* Si', e la meta' del lavoro era gia'
       fatta senza saperlo: dalla 17.2 le sorgenti si ridimensionano, quindi
       sanno gia' disegnare a qualunque misura. Nessuno aveva mai chiesto
       loro la misura vera del monitor -- la tela era 256x64 per definizione,
       e tutto il resto era ingrandimento.
       La **finezza** e' quella domanda, ed e' un numero: quante volte piu'
       fine del pannello disegnano le sorgenti. A 1 e' il DMD di sempre, ed
       e' li' che il filtro dei punti ha senso. Al massimo la tela e' grande
       quanto ci sta nello schermo -- su un 2560x1080 diventa 2560x640 -- le
       lettere si disegnano alla loro misura vera e le curve sono curve.
       **I giochi, Doom e il Game Boy restano sulla tela del pannello**, e li
       ingrandisce il compositore: sono fatti di pixel grossi apposta, e a
       nove volte i pixel non starebbero nei trenta fotogrammi al secondo
       appena conquistati. Per questo il compositore adesso ingrandisce
       **ogni pezzo per conto suo**: la stessa uscita porta una schermata
       disegnata a risoluzione piena e un gioco ingrandito dieci volte.
       Di serie la finezza e' **1**: chi aggiorna non si ritrova lo schermo
       cambiato sotto gli occhi senza averlo chiesto. La si sceglie nella
       pagina Video, e l'elenco offre solo le finezze che quello schermo
       regge davvero.
  17.4.21 **La pagina Video si riapre, e una prova che apre le pagine.**
       Una schermata del browser: *Internal Server Error* su `/video`. Dentro,
       una riga sola di vero -- `NameError: name 'uscita_video' is not
       defined`. Nella web UI il modulo `display` si importa **dentro** la
       funzione della pagina e con un altro nome; la funzione nuova della
       finezza, accanto, usava quel nome senza averlo. Python non se ne
       accorge finche' non ci passa, e li' ci passa solo chi apre quella
       pagina: a scoprirlo e' andato chi la usa, che e' il modo peggiore.
       La correzione e' una riga. Quello che conta e' il resto: nessuna
       prova di questo progetto apriva una pagina. Adesso `prova_schermo`
       apre la pagina Video con un'uscita finta -- a finezza 1 e a finezza
       piena -- e guarda che esca davvero.
       E c'e' una prova nuova, `diagnostica/prova_nomi.py`: chiede a
       pyflakes quali nomi, in tutto il progetto, vengono usati senza essere
       mai definiti. Costa un secondo e avrebbe fermato questo 500 prima che
       partisse. Dove pyflakes non c'e' si salta dicendolo: e' uno strumento
       da banco di lavoro, non una dipendenza dell'apparecchio.
       Lanciata la prima volta ha trovato anche un `precedente` che non
       nasceva da nessuna parte, nel calcolo dello spegnimento dei
       satelliti: oggi quella riga e' protetta da un'altra riga, il che vuol
       dire che funziona per caso. Adesso nasce.
  17.4.22 **Il player che non compariva, e Breakout che non partiva.**
       Now Playing: la musica AirPlay usciva, il pannello restava sulle
       foto. La pipe dei metadati, `/tmp/shairport-sync-metadata`, non
       c'era piu': shairport-sync la crea solo quando parte, e la pulizia
       periodica di `/tmp` di systemd l'aveva tolta. Il lettore aspettava
       per sempre una pipe che nessuno avrebbe rifatto. Adesso se la rifa'
       da solo, e al primo avvio scrive una regola in
       `/etc/tmpfiles.d/dmd-shairport.conf` che la toglie dalla pulizia.
       Breakout: la scritta FUOCO PER LANCIARE, per un rientro sbagliato
       dalla 17.4, stava dentro la funzione che disegna un pixel. Con la
       palla ferma la si ridisegnava per ogni pixel del muro: fotogramma
       cento volte piu' lento, racchetta a scatti, e un FUOCO breve non lo
       vedeva nessuno. Una prova nuova confronta il primo fotogramma con
       gli altri, in tutti i giochi.
  17.4.23 **La cartella delle feste, e il fatto storico che si legge.**
       *«Voglio una sottocartella nei media che si chiama Santa con dentro
       le gif natalizie, un flag per decidere se far vedere tutto, solo
       quelle di Natale o entrambe una per tipo, e poter stabilire in che
       periodo.»* C'e': `mediaplayer.natale`, con la cartella, il modo
       (`tutto`, `solo`, `alterna`) e il periodo in giorno e mese -- che
       puo' scavalcare capodanno, perche' dal primo dicembre al sei gennaio
       si passa per il primo dell'anno.
       La regola che non era stata chiesta ma e' il motivo di tutto:
       **fuori dal periodo quella cartella non si apre affatto**, qualunque
       sia il modo. Senza, una libreria con dentro Santa mostrerebbe pupazzi
       di neve a luglio, e allora tanto valeva tenere tutto in un mucchio.
       Chi quella cartella non ce l'ha non si accorge di niente.
       *«Quando vengono visualizzati fatti storici, il display cambia
       praticamente subito e non si ha mai il tempo di leggere.»* Vero, e
       l'ho rotto io con la finezza della 17.4.20. Il paragrafo sale a
       **dodici pixel al secondo**, un numero tarato sul pannello: dodici
       pixel su 64 righe sono una riga di testo. Su una tela nove volte piu'
       fine la riga e' alta nove volte tanto, e a dodici pixel al secondo
       scorreva nove volte piu' lenta -- dentro una schermata che dura al
       massimo venti secondi. Si leggeva un quinto del fatto.
       Quello che deve restare costante non sono i pixel al secondo: sono le
       **righe** al secondo. Adesso le velocita' di scorrimento si
       moltiplicano con la tela, e non solo qui: i compleanni, le scadenze,
       i banner e la riga del radar avevano lo stesso difetto, con lo stesso
       metro -- `sources.base.fattore_tela`, scritto in un posto solo.
  17.4.24 **«Accadde oggi» con il tempo di leggerlo.**
       *«Continuo a vedere per poco tempo Accade oggi: non mi da' il tempo
       di leggere fino in fondo.»* La 17.4.23 aveva sistemato le tele fini;
       sul pannello il conto era sbagliato da prima. Un fatto di 54 parole
       sta su undici righe, e a dodici pixel al secondo si chiedeva di
       leggere quattro parole al secondo **mentre il testo sale**, con tre
       righe gia' piene e un secondo solo prima che si muovessero.
       Adesso il paragrafo sale a **mezza riga al secondo** (sei pixel sul
       pannello, sempre moltiplicati per la finezza), resta **fermo tre
       secondi** all'inizio, e ha un tetto suo di **quaranta secondi**: alla
       velocita' giusta un fatto lungo ne chiede venticinque, e il tetto di
       venti delle altre schermate l'avrebbe tagliato di nuovo. Le righe che
       scorrono di lato e le altre schermate non cambiano.
  17.4.25 **La 17.4.24, questa volta installabile.**
       La 17.4.24 si fermava con *«archivio non integro: .DS_Store
       mancante»*. I manifest erano stati rigenerati su un Mac, e
       `rifai_manifest.sh` prendeva con `find` tutto quello che c'era nella
       cartella, compreso il `.DS_Store` che il Finder ci lascia e che git
       ignora: il manifest chiedeva un file che l'archivio non aveva. Adesso,
       in un clone, lo script elenca i file **del progetto** secondo git, e
       scarta comunque ogni `.DS_Store`. Il contenuto e' quello della
       17.4.24: «Accadde oggi» sale a mezza riga al secondo, fermo tre
       secondi all'inizio, con un tetto di quaranta.
"""

__version__ = "17.4.25"
