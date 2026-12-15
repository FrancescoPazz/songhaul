<p align="center">
  <img src="assets/icon.svg" alt="Icona: una nota musicale dentro un anello, con una freccia di download sotto" width="128">
</p>

<h1 align="center">Songhaul</h1>

<p align="center">
  Un'app desktop e uno script da riga di comando che scaricano una playlist, o un singolo brano, da YouTube, YouTube Music o SoundCloud in MP3 o M4A.<br>
  Numera i file nell'ordine della playlist, scrive i tag, ricorda cosa ha già scaricato e può usare la sessione del browser per i video con restrizioni.
</p>

<p align="center">
  Leggi in: <a href="README.md">English</a> · Italiano
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-e0475b?style=flat&labelColor=1d1517" alt="Python 3.11 o successivo">
  <img src="https://img.shields.io/badge/yt--dlp-2026.12.12-e0475b?style=flat&labelColor=1d1517" alt="yt-dlp 2026.12.12">
  <img src="https://img.shields.io/badge/MP3-128%E2%80%93320%20kbps-e0475b?style=flat&labelColor=1d1517" alt="MP3 da 128 a 320 kbps">
  <img src="https://img.shields.io/badge/M4A-senza%20FFmpeg-e0475b?style=flat&labelColor=1d1517" alt="M4A senza FFmpeg">
  <img src="https://img.shields.io/badge/app%20desktop-Flet-e0475b?style=flat&labelColor=1d1517" alt="App desktop fatta con Flet">
  <img src="https://img.shields.io/badge/license-MIT-e0475b?style=flat&labelColor=1d1517" alt="Licenza MIT">
</p>

## Da dove partire

| Vuoi | Vai a |
|---|---|
| **Installare l'app** | [Scarica l'app](#scarica-lapp): zip per Windows e APK per Android dalle Release. |
| **Scaricare con finestra e pulsanti** | [App desktop](#app-desktop): incolla un link, scegli i brani, premi Scarica. |
| **Scaricare su un telefono Android** | [App Android](#app-android): M4A direttamente nella cartella Musica. |
| **Scaricare dal terminale** | [Installazione](#installazione), poi [Uso](#uso): due comandi e un link. |
| **Sapere cosa finisce sul disco** | [Come funziona](#come-funziona): nomi dei file, tag, brani saltati e nuove esecuzioni. |
| **Scaricare video con limite d'età o privati** | [Cookie del browser](#cookie-del-browser): usa la sessione in cui hai già fatto l'accesso. |
| **Sapere cosa puoi scaricare** | [Termini e responsabilità](#termini-e-responsabilità): cosa dicono i termini di YouTube e SoundCloud. |
| **Sapere quali siti funzionano** | [Piattaforme](#piattaforme): cosa funziona e cosa non si può scaricare. |
| **Usarlo dal tuo codice Python** | [Sviluppo](#sviluppo): il pacchetto `songhaul` e i suoi eventi. |
| **Qualcosa è andato storto** | [Domande](#domande-frequenti): FFmpeg, buchi nella numerazione, file `NA`, HTTP 403. |

[Termini](#termini-e-responsabilità) · [Come funziona](#come-funziona) · [Piattaforme](#piattaforme) · [Scarica l'app](#scarica-lapp) · [App desktop](#app-desktop) · [App Android](#app-android) · [Installazione](#installazione) · [Uso](#uso) · [Cookie del browser](#cookie-del-browser) ·
[Sviluppo](#sviluppo) · [Roadmap](docs/ROADMAP.md) · [Domande](#domande-frequenti)

## Termini e responsabilità

Leggilo prima di usarlo. È un riassunto, non un parere legale.

| | Cosa dicono i suoi termini |
|---|---|
| **[YouTube](https://www.youtube.com/t/terms)** (termini del 30 maggio 2023) | Non si possono scaricare contenuti se non come lo consente il servizio stesso (per esempio il pulsante di download di Premium), con il permesso scritto di YouTube e dei titolari dei diritti, o come lo permette la legge applicabile. Sono vietati anche l'accesso con mezzi automatici e l'aggiramento delle funzioni che limitano la copia. |
| **[SoundCloud](https://soundcloud.com/terms-of-use)** (ultima versione che abbiamo potuto leggere: dicembre 2020) | L'audio si può copiare solo con le funzioni di download o di ascolto offline di SoundCloud, dove chi l'ha caricato lo consente. Le protezioni dalla copia non vanno aggirate. |

Quindi scaricare con Songhaul va oltre ciò che questi termini consentono, salvo che una delle loro eccezioni valga per te.
Il diritto d'autore è un'altra questione: usalo solo per ciò che hai il diritto di copiare, come i tuoi caricamenti, le
opere di pubblico dominio o quelle la cui licenza lo consente. Sei tu responsabile dell'uso che ne fai.

Per SoundCloud c'è un modo che resta nei suoi termini: l'impostazione **Solo i download consentiti da chi carica**
(`--allowed-only`) scarica solo le tracce in cui chi le ha caricate ha attivato il download, nel file originale, con il
tuo account. Vedi [SoundCloud](#soundcloud).

Cosa fa Songhaul dalla sua parte: non aggira DRM, anteprime o abbonamenti; usa solo l'accesso che hai già (niente account
condivisi né chiavi); non ridistribuisce niente; è per uso personale.

Songhaul non è affiliato a YouTube, Google o SoundCloud, né approvato o sponsorizzato da loro. YouTube e YouTube Music sono
marchi di Google LLC; SoundCloud è un marchio del suo titolare.

## Come funziona

Gli dai il link di una playlist. Lo passa a [yt-dlp](https://github.com/yt-dlp/yt-dlp), scarica l'audio
migliore di ogni video e lo salva in MP3 o M4A.

| Passo | Cosa fa lo script |
|---|---|
| **1. Controllo** | Per l'MP3, si ferma con codice di uscita 2 se `ffmpeg` non è nel PATH, prima di scaricare qualsiasi cosa. |
| **2. Link** | Un link di `music.youtube.com` o `youtube.com` con il parametro `list=` diventa `https://www.youtube.com/playlist?list=…`, quindi funziona anche il link copiato da un brano in riproduzione dentro la playlist. Il link di un brano (`watch?v=…`) scarica solo quel brano, anche quando suona dentro un mix radio (`list=RD…`), che non finisce mai. |
| **3. Download** | Prende il miglior flusso audio. YouTube nasconde i flussi dietro una verifica in JavaScript: yt-dlp la risolve con Deno, Node.js, QuickJS o Bun, quello che trova installato. |
| **4. Conversione** | **MP3**: FFmpeg converte l'audio al bitrate scelto (192 kbps se non dici altro). **M4A**: il flusso AAC originale del sito viene salvato così com'è, senza conversione e senza perdere qualità. |
| **5. Tag** | Gli stessi tag in MP3 e M4A, da ogni piattaforma: titolo, artista, album, posizione nella playlist come numero di traccia, anno di uscita (su SoundCloud, di caricamento se c'è solo quello) e genere, quando c'è. Gli MP3 ricevono tag ID3v2.3, la versione letta da Esplora file di Windows e dai lettori più vecchi. A scelta anche la copertina, ritagliata quadrata, un titolo pulito (`--clean-titles`) e l'artista nel nome del file (`--artist-names`). |
| **6. Salto** | Un video rimosso, privato o bloccato nel tuo paese viene saltato e il resto della playlist prosegue. |
| **7. Memoria** | Ogni brano scaricato viene annotato in `.ytmpd-archive.txt` nella cartella di output. Rilanciando la stessa playlist scarica solo i brani aggiunti nel frattempo. |

I file finiscono in `downloads/` con la posizione nella playlist davanti al titolo:

```text
downloads/
├── .ytmpd-archive.txt
├── 001 - Jain - Makeba (Ian Asher Remix).mp3
├── 002 - Felix Jaehn, Whitney Houston - It's Not Right But It's Okay (Official Video).mp3
├── 004 - David Guetta & Bebe Rexha - I'm Good (Blue) [Djs From Mars Remix] [VISUALIZER].mp3
└── …
```

Per ogni brano il terminale mostra il titolo, poi percentuale, velocità e tempo rimanente, poi il nome del file salvato.

## Piattaforme

| | Brani | Playlist | Non supportato |
|---|---|---|---|
| **YouTube, YouTube Music** | Sì | Sì, anche private con i tuoi cookie | I mix radio infiniti (si scarica il brano da cui partono) |
| **SoundCloud** | Sì | Set, anche con link segreto | Tracce con DRM e Go+, profili, like, stazioni |
| **Spotify** | No | No | L'audio è protetto da DRM. Il motivo per cui la ricerca altrove è sospesa è nella [roadmap](docs/ROADMAP.md#spotify) (in inglese) |

I link di altri siti passano a yt-dlp così come sono: possono funzionare, senza promesse.

### SoundCloud

Le tracce e i set funzionano come i brani e le playlist, compresi i link brevi `on.soundcloud.com`. Profili, like e
stazioni no: il link dev'essere di una traccia o di un set.

| | |
|---|---|
| **Tracce con DRM** | Molte tracce commerciali sono trasmesse cifrate. Non si possono scaricare e vengono saltate con il motivo; nell'app sono segnalate appena carichi il set. Aggirare il DRM qui non è previsto. |
| **Tracce Go+** | Senza abbonamento SoundCloud manda solo 30 secondi. Vengono saltate anche queste, invece di salvarle come se fossero il brano. |
| **Solo i download consentiti da chi carica** | Disattivo di default. Se attivo, prende solo le tracce in cui chi le ha caricate ha attivato il download, nel file originale che dà il pulsante di download di SoundCloud: il modo che i suoi termini consentono. Le altre sono segnalate appena carichi il set. SoundCloud dà quel file solo a chi ha fatto l'accesso, quindi servono i cookie del tuo account (browser o `cookies.txt`). Il formato lo sceglie chi carica (spesso MP3 o WAV): l'MP3 lo converte se serve, l'M4A lo prende solo se lo è già. |
| **Tracce e set privati** | Usa il link segreto (quello che finisce con `/s-…`). |
| **Con il tuo account** | I cookie del browser o un `cookies.txt` di soundcloud.com vengono passati a yt-dlp, per le tracce private a cui hai accesso. Le tracce Go+ vengono saltate anche con l'abbonamento: SoundCloud le offre offline solo nella sua app. |
| **Qualità** | AAC a 96 o 160 kbps, che l'M4A conserva così com'è. Un MP3 a 320 kbps occupa solo più spazio. |
| **Tag** | Titolo, artista, il set come album, e la copertina. |

## Scarica l'app

| | |
|---|---|
| **Dove** | [Release](https://github.com/FrancescoPazz/songhaul/releases/latest): `songhaul-windows-<versione>.zip` per Windows, `songhaul-<versione>.apk` per Android 7 o successivo. |
| **Su Windows** | Estrai lo zip dove vuoi e apri `songhaul.exe`; Python, yt-dlp e FFmpeg sono già dentro. L'app non è firmata, quindi SmartScreen può dire di aver protetto il PC: **Ulteriori informazioni**, poi **Esegui comunque**. Il primo avvio richiede fino a 40 secondi. |
| **Sul telefono** | Scarica l'`.apk` dal telefono e aprilo. Android chiede il permesso di installare app da quel browser o file manager, e Play Protect può segnalare l'app come sconosciuta perché non arriva dal Play Store, che non accetta app per scaricare da YouTube. |
| **Aggiornamenti** | All'avvio l'app controlla GitHub e avvisa quando esce una versione più nuova. Ogni APK è firmato con la stessa chiave, quindi uno nuovo si installa sopra il precedente e mantiene impostazioni e cronologia. Su Windows, estrai il nuovo zip al posto della vecchia cartella: impostazioni e cronologia stanno in `%APPDATA%` e restano. |
| **Se avevi YT Music Playlist Downloader** | È la stessa app con un nuovo nome (0.6.0). L'APK si installa sopra il vecchio; su Windows il primo avvio copia impostazioni, cronologia e `cookies.txt` dalla vecchia cartella in `%APPDATA%`. La vecchia cartella Musica, se esiste, resta in uso, quindi non si riscarica niente. |
| **Come viene compilata** | Ogni tag `v*` avvia [`release.yml`](.github/workflows/release.yml) su GitHub: test, build Windows, APK firmato e una nuova release con i due file e il loro SHA-256. Ci vogliono circa 15 minuti. Ogni lunedì [`yt-dlp-update.yml`](.github/workflows/yt-dlp-update.yml) controlla PyPI e, quando esce una nuova versione di yt-dlp, la adotta, crea il tag di una release di correzione e avvia la build: YouTube cambia spesso, e un'app non può aggiornare da sola il proprio yt-dlp. |

## App desktop

| | |
|---|---|
| <img src="docs/screenshots/it/download.png" alt="Schermata Scarica durante un download: il disco della playlist dentro l'anello di avanzamento, quattro brani con la spunta, uno saltato, il sesto in corso, formato MP3 a 192 kbps e la cartella di destinazione" width="420"> | <img src="docs/screenshots/it/history.png" alt="Schermata Cronologia: tre download con data, formato, cartella, un brano saltato e i pulsanti Apri cartella, Ricarica e Sincronizza" width="420"> |
| *Scarica: i brani, cosa è fatto e dove finisce* | *Cronologia: ogni download, con cosa è stato saltato e perché* |
| <img src="docs/screenshots/it/settings.png" alt="Schermata Impostazioni: opzioni dei file, cookie del browser, cookies.txt, solo i download consentiti su SoundCloud, lingua, tema, versioni in uso e la nota di non affiliazione" width="420"> | |
| *Impostazioni: cookie, lingua, tema, e cosa l'app ha trovato sul computer* | |

| Schermata | Cosa c'è |
|---|---|
| **Scarica** | Il campo del link, riempito dagli appunti quando contengono un link di YouTube o SoundCloud. **Carica** elenca i brani con posizione e durata; spunta quelli che vuoi. I brani già presenti nella cartella di destinazione sono segnati e lasciati fuori. Formato, qualità MP3 e cartella stanno in basso; ogni playlist ha la sua sottocartella, un brano singolo va direttamente nella cartella. Durante il download ogni brano mostra l'avanzamento, poi una spunta o un'icona rossa con il motivo del salto nel suggerimento. **Annulla** si ferma dopo il blocco in corso. |
| **Cronologia** | Gli ultimi 100 download: playlist, data, formato, cartella, quanti brani sono stati salvati e quali saltati, con il motivo. **Apri cartella**, **Ricarica**, e **Sincronizza**, che ricarica la playlist e scarica solo i brani aggiunti nel frattempo. |
| **Impostazioni** | Copertina nei file (attiva di default), titoli puliti e artista nel nome del file (disattivi), solo i download consentiti da chi carica su SoundCloud (disattivo), cookie del browser (vedi [Cookie del browser](#cookie-del-browser)) o un file `cookies.txt`, lingua (italiano, inglese o quella del sistema), tema (chiaro, scuro o quello del sistema), le versioni di yt-dlp, FFmpeg e del runtime JavaScript in uso, e **Segnala un problema**: copia quelle versioni e gli ultimi errori (senza link) e apre una nuova issue su GitHub già compilata. |

L'app usa un suo FFmpeg (dal pacchetto `imageio-ffmpeg`) quando nel PATH non ce n'è uno, quindi l'MP3 funziona senza
installare altro. Impostazioni e cronologia sono salvate in
`%APPDATA%\Francesco Pazzaglia\Songhaul\data` dall'app impacchettata, e in `.songhaul` nella
cartella utente quando si avvia dal codice sorgente.

**Su Windows**, vedi [Scarica l'app](#scarica-lapp). **Dal codice sorgente**, su qualsiasi sistema:

```bash
python -m pip install -r requirements.txt "flet[all]==1.1.2" imageio-ffmpeg
python main.py              # se SONGHAUL_URL contiene il link di una playlist, la carica subito
```

Al primo avvio Flet scarica una volta il suo runtime per le finestre (circa un minuto).

Per compilare tu l'app Windows servono Visual Studio Build Tools 2022 con il carico di lavoro C++ per desktop e la
Modalità sviluppatore di Windows attiva (Flutter usa i collegamenti simbolici):

```bash
PYTHONUTF8=1 flet build windows --yes   # risultato in build/windows, circa 210 MB con Python e FFmpeg
```

## App Android

| | |
|---|---|
| <img src="docs/screenshots/it/android-download.png" alt="Schermata Scarica su Android: un brano con la spunta, salvato in M4A in Music/Songhaul, barra di navigazione in basso" width="240"> | <img src="docs/screenshots/it/android-settings.png" alt="Impostazioni su Android: importa un file cookies.txt, lingua, tema, e QuickJS come runtime JavaScript" width="240"> |
| *Scarica, impaginata per il telefono* | *Impostazioni: cookies.txt al posto del browser* |

La stessa app con le stesse schermate, con quello che cambia sul telefono:

| | Su Android |
|---|---|
| **Formato e cartella** | Solo M4A (sul telefono non c'è FFmpeg), sempre in `Music/Songhaul/<playlist>`, dove i lettori musicali lo trovano. Non serve nessun permesso di archiviazione. |
| **Come passare il link** | In YouTube Music o SoundCloud, **Condividi → Songhaul**: l'app si apre con la playlist (o il brano) caricata, o ci passa se è già aperta. Funziona anche **Copia link** e poi aprire l'app, tramite gli appunti. I link di YouTube alle playlist e ai brani si possono anche aprire con l'app, se nelle impostazioni Android dell'app attivi *Apri link supportati*. |
| **Video riservati** | Sul telefono i cookie del browser non si possono leggere: in **Impostazioni** importa un `cookies.txt` esportato da un computer. |
| **Playlist lunghe** | Il download gira come servizio in primo piano con una notifica, quindi continua a schermo spento (la prima volta Android chiede di consentire le notifiche). L'app chiede conferma prima di scaricare con i dati mobili. |
| **JavaScript** | L'app include un suo QuickJS-ng, quindi le verifiche di YouTube vengono risolte anche sul telefono. |

L'APK è nelle [Release](https://github.com/FrancescoPazz/songhaul/releases/latest) (vedi [Scarica l'app](#scarica-lapp)). Per compilarlo da te servono l'Android SDK
e, su Windows, la Modalità sviluppatore; i wheel di QuickJS sono già in `android/wheels`:

```bash
PIP_FIND_LINKS="$PWD/android/wheels" PYTHONUTF8=1 flet build apk --arch arm64-v8a x86_64 --yes
```

## Installazione

Serve Python 3.11 o successivo. FFmpeg serve solo per l'MP3, e un runtime JavaScript (Deno o Node.js) è fortemente
consigliato: senza, YouTube offre meno formati e alcuni download falliscono.

```bash
python -m pip install -r requirements.txt
ffmpeg -version
node --version     # oppure: deno --version
```

| Manca | Installalo con (Windows) |
|---|---|
| FFmpeg | `winget install Gyan.FFmpeg`, poi apri un nuovo terminale così il PATH viene ricaricato |
| Deno | `winget install DenoLand.Deno` |
| Node.js | `winget install OpenJS.NodeJS.LTS` |

YouTube cambia spesso e le versioni vecchie di yt-dlp smettono di funzionare: aggiornalo quando i download iniziano a
fallire.

```bash
python -m pip install -U "yt-dlp[default]"
python -m yt_dlp --version
```

## Uso

```bash
python downloader.py "https://music.youtube.com/playlist?list=..."
python downloader.py "https://music.youtube.com/watch?v=..."      # un singolo brano
python downloader.py "https://soundcloud.com/artista/sets/nome"
```

| Opzione | Valori | Predefinito | Cosa fa |
|---|---|---|---|
| `url` | un link di playlist o di brano | | Cosa scaricare. Mettilo tra virgolette: altrimenti la `&` di alcuni link spezza il comando. |
| `-o`, `--output` | una cartella | `downloads` | Dove vanno i file. La cartella viene creata se non esiste. |
| `-f`, `--format` | `mp3`, `m4a` | `mp3` | MP3 (serve FFmpeg) o M4A (l'audio AAC originale, senza FFmpeg). |
| `-b`, `--bitrate` | `128`, `192`, `256`, `320` | `192` | Bitrate degli MP3 in kbps. Ignorato con l'M4A. |
| `--browser` | `none`, `chrome`, `edge`, `firefox`, `brave`, `opera`, `vivaldi` | `none` | Browser da cui yt-dlp legge i cookie. Vedi [Cookie del browser](#cookie-del-browser). |
| `--items` | posizioni, es. `1,3,5-8` | tutti | Scarica solo questi brani. |
| `--list` | | | Elenca i brani con posizione e durata, senza scaricarli. |
| `--covers` | | no | Inserisce la copertina (per i video, la miniatura), ritagliata quadrata (il ritaglio richiede Pillow). |
| `--artist-names` | | no | Mette l'artista nel nome del file, se il titolo non lo contiene già. |
| `--allowed-only` | | no | Da SoundCloud solo le tracce di cui chi le ha caricate consente il download, nel file originale. Servono i cookie del tuo account. |
| `--clean-titles` | | no | Toglie "(Official Video)", "[VISUALIZER]" e simili da titoli e nomi dei file; "(Remix)", "(feat. …)" restano. |

```bash
python downloader.py "URL" --list                        # guarda cosa contiene
python downloader.py "URL" --items 1-10 -b 320           # primi dieci brani, MP3 alla qualità massima
python downloader.py "URL" -f m4a -o "D:\Musica\Estate"  # audio originale, un'altra cartella
python downloader.py "URL" --browser firefox             # con i cookie di Firefox
```

## Cookie del browser

Alcuni video chiedono l'accesso: quelli con limite d'età, le playlist private o non in elenco, i contenuti solo
Premium. Con `--browser`, yt-dlp legge i cookie della sessione YouTube aperta in quel browser e scarica a nome tuo.

| Caso | Cosa fare |
|---|---|
| **Playlist pubblica** | Niente: basta il predefinito `--browser none`. |
| **Video con limite d'età** | Accedi a YouTube nel browser, poi aggiungi `--browser firefox` (o quello che usi). |
| **Una tua playlist privata** | Come sopra, con l'account proprietario della playlist. |
| **Chrome o Edge su Windows** | Chiudi il browser prima di lanciare lo script, perché mentre è aperto blocca i cookie. Le versioni recenti li cifrano anche in un modo che yt-dlp spesso non riesce a leggere: se ricevi un errore sui cookie, accedi con Firefox e usa `--browser firefox`. |

Lo script riusa solo l'accesso che hai già nel browser. Non aggira DRM né controlli di accesso, e i video che non puoi
riprodurre nel browser non si scaricano nemmeno qui.

YouTube ruota spesso i cookie, quindi una sessione letta dal browser può scadere a metà di una playlist lunga. Se
succede di frequente, il [wiki di yt-dlp](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies)
spiega come esportare da una finestra in incognito dei cookie che durano di più.

## Sviluppo

Il codice è nel pacchetto `songhaul`: `core` fa il lavoro e non stampa niente, `cli` è la riga di comando costruita sopra.
L'[app desktop](#app-desktop) (`songhaul/gui.py`) usa `core` allo stesso modo.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; su macOS e Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest            # test, non serve la rete
```

```python
import threading
from songhaul import core

cancel = threading.Event()        # cancel.set() da un altro thread ferma il download
result = core.download("https://music.youtube.com/playlist?list=...", "downloads", fmt="m4a",
                       on_event=print, cancel=cancel)
# result == {"type": "finished", "done": 12, "skipped": 1, "cancelled": False}
```

| `type` dell'evento | Altre chiavi | Quando |
|---|---|---|
| `track_started` | `index`, `title` | Arrivano i primi byte di un brano |
| `progress` | `index`, `percent`, `speed` (byte/s), `eta` (s) | Più volte al secondo durante il download; ognuna può essere `None` |
| `track_done` | `index`, `title`, `path` | Il file è al suo posto, con i tag |
| `track_skipped` | `id`, `title`, `reason` (il messaggio di yt-dlp), `kind` (vedi `core.reason_kind()`) | Un brano non si è potuto scaricare; gli altri proseguono |
| `warning` | `message` | yt-dlp ha segnalato qualcosa, per esempio l'assenza di un runtime JavaScript |
| `finished` | `done`, `skipped`, `cancelled` | Sempre per ultimo; è anche il valore restituito |

`core.list_playlist(url)` restituisce in pochi secondi il titolo della playlist e i suoi brani (`index`, `id`, `title`,
`duration`, `thumbnail`, `problem`: perché non si può scaricare, se si sa), senza scaricare niente.

<details>
<summary><b>Struttura del progetto</b></summary>

| Percorso | Contenuto |
|---|---|
| `songhaul/core.py` | Opzioni di yt-dlp, elenco della playlist, download con eventi e annullamento, tag, copertine |
| `songhaul/sources/` | Un file per piattaforma: quali link sono suoi, la loro forma normale, i suoi errori |
| `songhaul/cli.py` | Opzioni da riga di comando e messaggi in italiano |
| `songhaul/gui.py` | App desktop: le tre schermate, i thread in background, i file di impostazioni e cronologia |
| `songhaul/theme.py` | L'aspetto in un solo posto: colori dei due temi, font, misure, movimento; i test controllano il contrasto |
| `songhaul/update.py` | Chiede a GitHub l'ultima release, per l'avviso di aggiornamento |
| `songhaul/mp4.py` | Ripara gli M4A di SoundCloud dove non c'è FFmpeg |
| `songhaul/paths.py` | Nome dell'app, cartelle dei dati e della musica, e copia di ciò che le versioni prima della 0.6.0 hanno lasciato sul disco |
| `songhaul/i18n.py` | Testi dell'app in italiano e inglese; i test controllano che abbiano le stesse chiavi |
| `main.py` | Avvia l'app desktop |
| `assets/fonts/` | Bricolage Grotesque e Figtree, pesi statici ricavati dai font variabili, con la loro SIL Open Font License |
| `pyproject.toml` | Nome, versione e dipendenze dell'app per `flet build` |
| `downloader.py` | Wrapper di due righe, così `python downloader.py` continua a funzionare |
| `tests/` | Test su link, opzioni, tag, logica dell'app e contrasto del tema (`python -m unittest`; quelli dell'app si saltano senza Flet) |
| `requirements.txt` | `yt-dlp[default]`, che porta con sé `yt-dlp-ejs` (il risolutore della verifica JavaScript) e `mutagen` (tag) |
| `android/qjs/build_wheels.py` | Compila QuickJS-ng per Android con l'NDK e lo impacchetta nei wheel `ytmpd-qjs` |
| `.github/workflows/yt-dlp-update.yml` | Ogni settimana: un nuovo yt-dlp diventa una nuova release di correzione; `.github/scripts/bump_ytdlp.py` aggiorna i file |
| `.github/workflows/tests.yml` | Esegue i test a ogni push |
| `.github/workflows/release.yml` | Compila le due app e pubblica una release a ogni tag `v*`; `.github/scripts/version.sh` imposta la versione |
| `android/extension/` | `ytmpd_android`, una piccola estensione Flet (Python + Dart, basata sui plugin `receive_sharing_intent` e `flutter_foreground_task`): menu Condividi e servizio in primo piano; `build_wheel.py` la impacchetta |
| `android/wheels/` | Quei wheel, così per compilare l'APK non serve l'NDK |
| `docs/ROADMAP.md` | Piano per più piattaforme: SoundCloud fatto, Spotify sospeso (in inglese) |
| `ROADMAP.md` | Il piano, concluso, dell'app desktop e Android (in inglese) |
| `DEVLOG.md` | Cosa ha scoperto ogni fase, a partire dalla prova su Android |
| `spike/android/` | App Flet usa e getta per provare `ytmpd.core` su Android |
| `assets/icon.svg` | Icona dell'app, anche logo di questo README |
| `docs/screenshots/` | Screenshot per i README, in inglese e italiano |
| `downloads/` | Cartella di output predefinita, ignorata da git |

</details>

<details>
<summary><b>Dove cambiare le cose</b></summary>

| Vuoi cambiare | Guarda |
|---|---|
| Schema dei nomi dei file | `outtmpl` in `core.build_options()`. I campi sono quelli dell'[output template di yt-dlp](https://github.com/yt-dlp/yt-dlp#output-template). |
| Quali tag vengono scritti | `core.tags_for()` e `core.write_tags()`. |
| Inserire la copertina | Il postprocessor `Covers` e `square_jpeg()` in `core.py`. |
| Link ed errori di una piattaforma | Il suo file in `sources/`. |
| Browser e formati supportati | `BROWSERS` e `FORMATS` in cima a `core.py`. |

</details>

<details>
<summary><b>Codici di uscita</b></summary>

| Codice | Significato |
|---|---|
| `0` | Scaricato tutto (o era già nell'archivio). |
| `1` | Almeno un brano è stato saltato, oppure il download si è fermato per un errore imprevisto. |
| `2` | Scelto l'MP3 e FFmpeg non è nel PATH. |

</details>

## Domande frequenti

<details>
<summary><b>"FFmpeg non è presente nel PATH", ma l'ho installato.</b></summary>

Il terminale legge il PATH quando si apre. Chiudilo, aprine uno nuovo e prova `ffmpeg -version`. Se ancora non lo
trova, la cartella con `ffmpeg.exe` (di solito una cartella `bin`) va aggiunta al PATH a mano. Oppure fai a meno di
FFmpeg con `-f m4a`.

</details>

<details>
<summary><b>Mancano alcuni numeri, per esempio non c'è il 003.</b></summary>

Quel brano non si è potuto scaricare: rimosso, privato, bloccato nel tuo paese, con restrizioni o protetto da DRM. Il numero è la sua
posizione nella playlist, quindi il buco resta. Se era un problema di accesso, riprova con `--browser`: i brani già
scaricati vengono saltati.

</details>

<details>
<summary><b>Un file non ha il numero davanti al titolo.</b></summary>

Viene dal link di un brano, non di una playlist, quindi non c'è una posizione da mettere. Per avere i numeri usa il
link della playlist, quello con `list=`.

</details>

<details>
<summary><b>L'ho rilanciato e non ha scaricato niente.</b></summary>

Era già tutto in `.ytmpd-archive.txt`. Per riscaricare un brano, cancella la sua riga da quel file (o cancella il file
per ricominciare da capo). Le cartelle riempite con le versioni precedenti all'archivio vengono riscaricate una volta.

</details>

<details>
<summary><b>I download falliscono con "Sign in to confirm you're not a bot" o HTTP 403.</b></summary>

Un 403 isolato può essere un momento storto di YouTube: rilancia il comando, i brani già fatti vengono saltati. Se
continua, aggiorna yt-dlp (`python -m pip install -U "yt-dlp[default]"`), controlla che Deno o Node.js siano
installati, e poi prova `--browser` con un browser in cui hai fatto l'accesso.

</details>

Usalo solo come descritto in [Termini e responsabilità](#termini-e-responsabilità).

Rilasciato con [licenza MIT](LICENSE).
