# Guida di Jayth

Questa guida descrive la versione installata di Jayth: cosa fa ogni parte, dove si trova e come si usa. I nomi di
pulsanti e menu sono quelli che si vedono nell'interfaccia (in questa lingua). I dati di questo computer (versione,
modello attivo, cartelle, scorciatoie…) vengono aggiunti a parte, presi dall'app stessa al momento della consultazione.

## Cos'è Jayth

Jayth è un'applicazione desktop per Windows, macOS e Linux che trasforma un modello di IA locale (formato GGUF, con
llama.cpp) in un agente che lavora sul computer dell'utente: programma, crea e modifica file, esegue comandi, usa altri
programmi, naviga sul web con il proprio browser e legge e crea documenti Word, Excel, PowerPoint e PDF. Tutto avviene
sul computer e funziona senza internet una volta scaricato il modello. L'utente approva ogni azione (o gli lascia campo
libero in modalità automatica). Può anche usare modelli via API (OpenAI, Claude, Gemini, Ollama…).
Creato da Ing. Jeison Tuiran. Software libero con licenza GPL-3.0. Web: https://github.com/Json-Tuiran/jayth.ai

## La finestra principale

- **Barra laterale (a sinistra):** in alto, il pulsante ≡ per nasconderla (Ctrl+Shift+S) e il selettore **Chat / Code**.
  Sotto, **Nuova conversazione** (Ctrl+N), **Cerca nelle tue conversazioni** (Ctrl+K) e la cronologia raggruppata per
  data (Oggi, Ieri, Ultimi 7 giorni…; clic su un gruppo per comprimerlo). Clic destro su una conversazione: **Rinomina**
  o **Elimina**. In fondo, il pulsante del tuo profilo (**Il tuo profilo e le impostazioni**) e, quando c'è una nuova
  versione, il pulsante di aggiornamento. Con la barra nascosta, compare passando il mouse sul bordo sinistro.
- **Barra superiore:** a sinistra, lo stato del modello (ad es. «● Pronto · locale»). A destra: **Temporanea**
  (chat temporanea), il globo (**Browser di Jayth**), **Disposizione dei pannelli**, la cartella (apre la cartella di
  lavoro), **Impostazioni** (Ctrl+,) e **⋯ Altre opzioni** (Cerca in questa conversazione, Rinomina conversazione, Apri
  cartella di lavoro, Elimina conversazione). In Jayth Code compaiono anche i pulsanti di **Esplora file** (Ctrl+B), del
  **Terminale** (Ctrl+`) e del **Pannello dell'agente** (Ctrl+L).
- **Menu del tuo profilo** (in basso nella barra laterale): Impostazioni, Personalizzazione, Memoria, Assistenti e
  abilità, Attività pianificate, Modelli, Modelli via API…, Scorciatoie da tastiera, Invia feedback…, Segnala un
  errore…, Sostieni Jayth, Cerca aggiornamenti, Informazioni su Jayth ed Esci.
- **Area di notifica:** Mostra, Domanda rapida, Interrompi agente ed Esci.

## La casella del messaggio

- **Invio** invia; **Maiusc+Invio** va a capo. Ctrl+V incolla un'immagine.
- Pulsante **+**: Allega file o documenti…, Allega immagine…, Allega screenshot e **Usa un assistente**.
  Si leggono Word, Excel, PowerPoint, PDF (anche scansionati), LibreOffice, EPUB, RTF, e-mail salvate (.eml), testo e codice; se un documento
  non entra per intero, l'agente continua a leggerlo a parti.
- **Microfono:** detta con la voce (la trascrizione avviene sul computer; il modello di dettatura viene scaricato la
  prima volta).
- **Chip delle autorizzazioni** (ad es. «Chiedi» o «Automatico»): cambia la modalità di autorizzazione di questa
  conversazione.
- **Chip del modello** (ad es. «Qwen3.8 27B · Basso»): cambia modello, l'**Impegno** (quanto ragiona prima di
  rispondere: Basso, Medio, Alto e, nei modelli che lo offrono, Massimo), scarica o aggiunge modelli, Gestisci modelli…,
  Modelli via API… e **Motore** (avvia o arresta il modello).
- L'**Impegno** fa ciò che ogni modello consente di fabbrica, e il menu stesso lo spiega. Modelli locali: quelli con
  livelli propri (gpt-oss) li usano così come sono; in quelli che possono solo attivare o disattivare il ragionamento
  (Qwen, Gemma, GLM…), «Basso» lo disattiva e «Medio» e «Alto» lo lasciano pensare fino a un limite che cresce con le
  dimensioni del modello (un 2B pensa poco; uno da centinaia di miliardi di parametri non ha limite in «Alto»), e il
  menu dice quanto ci vorrebbe sul tuo computer. Via API: ogni servizio lo riceve con la propria impostazione (Claude,
  OpenAI, Gemini, OpenRouter, DeepSeek, Kimi, GLM, Qwen…) e il suo ragionamento si vede nella chat; se un servizio non
  lo mostra, le cifre di ogni passo dicono quanto ha pensato, e se non permette di scegliere l'impegno, Jayth lo chiede
  al modello nelle sue istruzioni.
- Se il modello è spento, sopra la casella compare un avviso con **Avvia modello** (si può chiudere con la ×; ricompare
  se la situazione cambia). Se scrivi con il modello spento, Jayth lo avvia e invia il messaggio quando è pronto.
- Mentre l'agente lavora, il pulsante di invio diventa **Interrompi**. Se sta ragionando e non vuoi più aspettare,
  **Rispondi ora** interrompe il ragionamento e risponde con quello che ha.

## Modalità di autorizzazione

Si cambiano nel chip delle autorizzazioni della casella del messaggio (per quella conversazione) o in **Impostazioni ›
Agente e autorizzazioni › Autorizzazioni predefinite**. Sono cinque: Sola lettura, Pianifica, Chiedi, Modifica file e
Automatico (l'elenco esatto con la descrizione è nei dati di questa versione). Nelle modalità che chiedono, ogni azione
mostra **Consenti** e **Nega** e, secondo il tipo di azione, **Sempre in questa conversazione** e **Consenti sempre**
(ciò che hai consentito per sempre si vede e si revoca in **Impostazioni › Agente e autorizzazioni › Autorizzazioni
date per sempre**). Le azioni delicate (eliminare, installare, chiudere programmi, aprire programmi scaricati o con
argomenti, inviare file ad altri computer o entrare nelle loro cartelle condivise, script che usano la rete, agire su un
account) chiedono il permesso anche in Automatico finché non dici «sempre»; quelle gravi (formattare, `sudo`, il
registro, le cartelle di sistema, i dati privati di Jayth, i numeri di carta) si confermano ogni volta. Se nessuno
risponde a un permesso entro il tempo di **Se non rispondi a una richiesta di autorizzazione** (10 minuti di default),
quell'azione non viene fatta e l'agente prosegue con il resto e lo racconta alla fine;
con una domanda aspetta lo stesso tempo, prosegue con ciò che non dipende dalla tua risposta e te la ripete alla fine. In **Pianifica** l'agente indaga
e propone un piano; con **Esegui il piano** lo mette in pratica (oppure **Continua a perfezionare**). Per fermare
all'istante il controllo del mouse: porta il puntatore nell'angolo in alto a sinistra dello schermo.

Ciò che l'agente legge su pagine web o servizi collegati gli arriva marcato come dati, non come ordini; se contiene testo che
cerca di dargli ordini («ignora le tue istruzioni…»), Jayth ti avvisa e, fino alla fine di quella risposta, tutto ciò che
cambia qualcosa chiede il permesso anche in Automatico.

## Cosa si vede mentre lavora

- Prima di ogni azione l'agente dice in una frase cosa sta per fare. Ogni azione è una riga con la sua icona e
  un'animazione mentre è in esecuzione; facendo clic si espande il dettaglio (il comando esatto, la modifica, il
  risultato).
- **Ragionamento:** la riga «Ha ragionato per…» si espande per mostrare il suo ragionamento.
- **Screenshot:** quando verifica qualcosa guardando lo schermo o una finestra, lo screenshot compare nella chat (clic
  per vederlo in grande).
- **Piano:** nelle attività lunghe, un elenco di attività fisso sopra la casella del messaggio (Piano · n di m).
- **Se si blocca:** le attività lunghe non hanno un limite di passaggi che intralci; se l'agente non avanza più (ripete
  azioni o continuano a fallire), Jayth lo ferma e ti racconta a che punto è.
- **Domande:** se ha bisogno di un'informazione, chiede con delle opzioni; si risponde con un clic o con **Altra
  risposta…**.
- I file che l'agente crea o modifica si possono aprire dalla chat (percorsi come link) e i comandi che deve eseguire
  l'utente compaiono con i pulsanti **Copia** ed **Esegui**.

## Azioni sulle risposte

Sotto ogni risposta: **Copia risposta**, **Leggi ad alta voce**, **Rigenera risposta** e **Segnala un problema con questa risposta**; a destra, i token scritti e la loro velocità. Se
la risposta ha modificato dei file, sotto compare la scheda **Ha cambiato 2 file** con ogni file, le righe aggiunte e tolte e una
nota («nuovo», «nel Cestino», «spostato in …»): un clic lo apre e il suo pulsante lo riporta com'era prima di quella risposta; con
due o più, **Annulla tutto**. Ogni azione che modifica file ha anche un proprio pulsante per annullare solo quella
modifica. (Ciò che ha spostato torna al suo posto.) **Rigenera risposta** ne chiede un'altra senza perdere la
precedente: con «‹ 1/2 ›» passi dall'una all'altra e la conversazione prosegue da quella che lasci in vista. Quando
l'agente ha usato strumenti, la riga «Ha lavorato per 3 min 12 s» separa quello che ha fatto dalla risposta.

Nelle risposte lunghe, tra le azioni compaiono punti di ascolto: una linea che chiude la parte, con due pulsanti, ascolta (legge solo ciò che l'agente ha raccontato dal punto precedente; passandoci sopra con il mouse indica la durata approssimativa) e copia quella parte. Le parti si dividono quando il piano passa a un'altra attività, nelle attese (una domanda, un permesso, un tuo messaggio o un lungo tratto di lavoro) o dopo ~1 min di testo; le frasi brevi si uniscono alla successiva e la risposta finale usa il proprio **Leggi ad alta voce**.

## Mentre lavora: scrivergli, permessi e avvisi

- **Scrivergli senza fermarlo:** mentre lavora si può scrivere e inviare (Invio o il pulsante di invio che compare
  accanto a **Interrompi**). Il messaggio resta in coda sopra la casella di testo (con × per toglierlo) e l'agente lo vede al
  passo successivo; nella chat compare con la nota «L'hai scritto mentre lavorava; l'ha visto qui». Se viene fermato prima, il testo torna nella casella.
- **Passi raggruppati:** ciò che pensa tra un'azione e l'altra («Ha ragionato un attimo») sta dentro il gruppo di azioni; alla fine, il
  gruppo si chiude in una riga che si apre con un clic. In alto, lo stato dice da quanto sta lavorando («Al lavoro · locale · 1:12»).
- **Permessi:** oltre a **Consenti** e **Nega**, il campo «Oppure digli cosa fare invece e premi Invio…» nega l'azione e passa l'indicazione all'agente;
  sotto l'azione resta «Gli hai chiesto: «…»». **Sempre in questa conversazione** non chiede più per quel tipo di
  azione nella conversazione; **Consenti sempre**, in nessuna (non viene offerto per le azioni gravi né per gli
  account collegati, ed eliminare con comandi, le modifiche Git irreversibili, le attività pianificate e le cartelle
  di sistema si ricordano solo nella conversazione). Se non rispondi in tempo, sotto l'azione resta «Nessuna risposta
  in tempo: non è stato fatto…».
- **Piano:** premendo **Esegui il piano**, la chat mostra il segno «Hai approvato il piano: viene eseguito passo per passo».
- **Controllo del computer:** mentre usa mouse e tastiera, in alto sullo schermo c'è un avviso con **Pausa** (l'agente
  aspetta e l'utente può usare il mouse; poi, **Riprendi**) e **Ferma**. Se l'agente sta per cliccare dove si trova
  l'avviso, questo si sposta. Si ferma anche portando il puntatore nell'angolo in alto a sinistra.
- **Avvisi fuori dalla finestra:** se aspetta un permesso o una risposta mentre Jayth è in secondo piano, l'icona della
  barra delle applicazioni lampeggia e compare un avviso; se un'attività di più di 15 secondi finisce mentre l'utente
  guarda altro, avvisa anche (cliccando l'avviso si apre quella conversazione).

## Memoria della conversazione (contesto)

Accanto al microfono della casella del messaggio, un anello mostra quanta memoria del modello occupa la conversazione:
del colore di accento se c'è spazio, ambra dal 70 % (con la percentuale) e rosso dall'85 %. Al 70 % Jayth accorcia i
vecchi output degli strumenti (ne lascia l'inizio; gli ultimi tre restano interi). Se non basta, all'85 % il modello
riassume la parte vecchia: ciò che precede l'ultimo messaggio dell'utente o, in un'unica attività molto lunga, i suoi
primi passi (gli ultimi restano com'erano). La lunghezza del riassunto si adatta alla memoria del modello. Cliccando
l'anello: quanto occupa, cosa farà Jayth, **Riassumi ora** e **Inizia una nuova conversazione**. L'avviso lasciato dal riassunto ha
**Vedi il riassunto**. Sui computer senza scheda grafica, riassumere può richiedere qualche minuto.

## Azioni sui tuoi messaggi

Passando il mouse su un tuo messaggio: **Copia messaggio**, **Modifica e invia di nuovo** (si modifica direttamente nel
messaggio; Ctrl+Invio invia, Esc annulla), **Riprova da qui** e **⋯ Altre azioni**: **Torna a questo punto** (rimuove
quel messaggio e tutto ciò che segue e ti lascia il testo nella casella) e **Nuova conversazione da qui** (copia la
conversazione fino a quel punto, l'originale non cambia). Se dopo quel messaggio l'agente ha modificato dei file, Jayth
chiede cosa fare: **Annulla quelle modifiche** o **Mantieni i file**. Non si può tornare a un messaggio che è già finito
nel riassunto di una conversazione molto lunga. Bisogna aspettare che l'agente finisca (o interromperlo).

## Conversazioni

- Si salvano da sole nella cronologia. **Cerca nelle tue conversazioni** (Ctrl+K) cerca nei titoli e nei messaggi.
- **Cerca in questa conversazione** (Ctrl+F) evidenzia ciò che cerchi e passa da un risultato all'altro; in Jayth Code
  cerca nel file aperto.
- Il titolo lo assegna il modello dopo la prima risposta; si cambia con **Rinomina**.
- **Chat temporanea** (pulsante **Temporanea** della barra superiore): non viene salvata nella cronologia e non usa né
  modifica la memoria.
- Gli errori della chat (ad es. «Non riesco a connettermi al modello») includono **Riprova** e **Rimuovi questo avviso**.
- Esportarle tutte in Markdown o eliminarle: **Impostazioni › Dati e privacy**.
- Quando una conversazione è molto lunga, Jayth riassume la parte più vecchia perché il modello non la dimentichi.

## Jayth Code (progetti)

- Ci si entra con **Code** nella barra laterale (Ctrl+2; Ctrl+1 torna a Chat). **Nuovo progetto** o **Apri cartella…**.
  I progetti compaiono nella sezione **Progetti** della barra laterale, ognuno con le sue conversazioni (clic destro:
  **Modifica progetto…** per il nome, la cartella e le **istruzioni del progetto**; **Rimuovi dall'elenco**).
- **Esplora file** (Ctrl+B): icone per tipo; i file modificati dall'agente hanno un punto verde. Clic destro: Apri, Apri
  con la sua app, Nuovo file…, Nuova cartella…, Rinomina, Copia percorso, Copia percorso relativo, Sposta nel cestino.
  **Vai a un file…** con Ctrl+P.
- **Editor:** schede (Ctrl+S salva, Ctrl+W chiude). Markdown, HTML, SVG e CSV si aprono in **Anteprima** e si passa a
  **Codice** per modificarli. Word, Excel, PowerPoint e PDF si vedono in sola lettura; le immagini, con lo zoom;
  l'audio e il video (MP4, MOV, MKV, WebM, MP3, WAV, M4A, FLAC, OGG…), con il loro lettore (non suona finché non premi
  riproduci; barra spaziatrice, ←/→ per saltare di 5 s e M per disattivare l'audio).
  Ogni file si salva con la codifica e i fine riga che aveva. **Apri con la sua app** apre il file con l'app del
  sistema. **A capo automatico** (Alt+Z) per le righe lunghe.
- **Salvataggio automatico (autosalvataggio):** di default salva dopo 1 secondo senza scrivere. Si cambia in
  **Impostazioni › Generale › Editor di Jayth Code** (anche al cambio di scheda o di finestra, oppure disattivato: salva
  con Ctrl+S). Una scheda con «●» ha modifiche non salvate; con «⚠», non è stato possibile salvarla (il motivo compare
  passando il mouse).
- **Modifiche del progetto:** se la cartella usa Git, il pulsante delle modifiche non salvate mostra quali file sono
  cambiati e le differenze; con una frase e **Salva versione** restano salvate in Git, sul tuo computer (non si carica
  nulla).
- **Terminale** (Ctrl+`): quello del sistema (PowerShell su Windows, zsh/bash su macOS e Linux), nella cartella del
  progetto; ↑ ↓ scorre la cronologia. Per i comandi, non per i programmi interattivi.
- **Pannello dell'agente** (Ctrl+L): la chat del progetto; l'agente lavora nella cartella del progetto e legge le
  regole di AGENTS.md, JAYTH.md o CLAUDE.md se esistono.
- **Disposizione dei pannelli** (barra superiore): mostrare o nascondere i pannelli, agente a sinistra o a destra,
  terminale sotto o a destra dell'editor e **Modalità focus (solo l'editor)** (Ctrl+Shift+M). I divisori si
  trascinano; un doppio clic su uno comprime il pannello accanto. Tutto viene ricordato.

## Browser di Jayth

Pulsante del globo nella barra superiore. L'utente può navigare al suo interno o chiedere all'agente di usare un sito
web (cercare all'interno di un sito, compilare moduli, pagine con JavaScript). L'agente lo usa sotto gli occhi
dell'utente, con il proprio puntatore e un bagliore sui bordi mentre ha il controllo; l'utente può intervenire quando
vuole. Le password le scrive sempre l'utente, e l'agente chiede conferma prima di acquistare, pagare, pubblicare o
inviare dati personali.

Nella sua barra: indietro, avanti, ricarica (o interrompi durante il caricamento), l'indirizzo (o ciò che si vuole
cercare), **Cerca nella pagina** (Ctrl+F), aprire la pagina nel browser di sistema e un menu con **Ingrandisci** e
**Riduci** (Ctrl++ e Ctrl+-), **Copia l'indirizzo**, **Salva la pagina come PDF** (Ctrl+P; va in Download) e
**Cancella i dati del browser** (cookie, accessi e cache). Il tasto destro offre le opzioni tipiche di link,
immagini e testo. Le pagine vengono richieste nella lingua dell'interfaccia. All'apertura del browser gli altri
pannelli si restringono e alla chiusura recuperano la loro larghezza.

## Canvas

Per pagine web, documenti lunghi, diagrammi SVG o programmi che l'utente vuole vedere: l'agente li mostra in un
pannello accanto alla chat («Vedi nel canvas»), con anteprima e codice. Ogni modifica è una nuova versione (v1 di n).

- **Modifica** (la matita): cambi tu il contenuto, con i colori della sintassi e l'anteprima sotto mentre scrivi.
  **Salva versione** (Ctrl+S) lo salva come nuova versione segnata come tua; **Scarta** lo lascia com'era. L'agente
  viene a sapere della tua modifica al tuo prossimo messaggio e parte dalla tua versione.
- **Chiedi una modifica** (il fumetto): seleziona una parte del canvas e premi il pulsante; la chat è pronta con quel
  frammento perché tu scriva cosa cambiare.
- **Vedi le modifiche** (in «⋯»): cosa è cambiato rispetto alla versione precedente, in verde l'aggiunto e in rosso
  il rimosso. In «⋯» ci sono anche Copia, Salva con nome… e Apri nel browser.
- **Pagine web:** sopra la pagina scegli la larghezza (Adattabile, Cellulare, Tablet o Desktop), lo zoom e Ricarica.
  **Console** mostra gli errori e i messaggi del suo JavaScript; se ci sono errori, **Chiedi di correggerlo** li porta
  nella chat. L'agente li riceve anche quando mostra o modifica la pagina.
  Se la pagina vuole collegarsi a un altro sito internet, il canvas la blocca e te lo chiede prima.
- **Ingrandisci** (accanto alla X): il canvas occupa tutta la finestra; con Esc torna accanto alla chat.
- **Esporta come** (in «⋯»): un documento in PDF, Word, HTML o immagine PNG; una pagina web in PDF o immagine; un
  disegno in PNG, PDF o HTML; il codice in PDF o HTML. **Salva nel progetto** copia la versione che vedi nella cartella
  di lavoro con il nome del contenuto (senza sostituire alcun file).
- **Documenti nel canvas:** quando l'agente crea un Word, Excel, PowerPoint o PDF, la sua scheda nella chat ha
  **Mostra**, che lo apre nel canvas in sola lettura (anche immagini, tabelle CSV e file modificati che clicchi nella
  scheda delle modifiche, e l'audio e il video con il loro lettore). Se il file cambia, il canvas mostra la nuova
  versione. In «⋯»: Apri con la sua app,
  Mostra nella cartella e Copia il percorso; per correggerlo, **Chiedi una modifica** passa all'agente nome e percorso.
- **Scarica una copia…** salva una copia del file dove vuoi (partendo da Download): è sulla scheda del documento,
  su ogni file della scheda delle modifiche, nel visualizzatore di immagini e in «⋯» del canvas. Nella chat, anche i
  file Markdown, CSV, HTML, SVG e di testo creati dall'agente hanno la loro scheda.
- La freccia accanto al titolo elenca tutto ciò che è stato mostrato nella conversazione, e il pulsante del canvas
  nella barra superiore (compare quando la conversazione ha qualcosa nel canvas) lo apre e lo chiude.
- L'agente cambia una parte senza reinviare tutto (edit_canvas) e legge la versione attuale, anche la tua
  (read_canvas).

## Immagini

L'agente può creare immagini nuove (foto, illustrazioni, loghi, icone, sfondi, copertine) direttamente sul computer:
quando glielo chiedi o quando un'attività ne ha bisogno (illustrare un sito web, una presentazione o un documento).
Modifica anche un'immagine che hai già (con FLUX.2 [klein]). Mentre la crea si vedono il passaggio in corso, quanto
manca e un'anteprima; alla fine compare in grande nella chat con **Apri** e **Mostra nella cartella**. Viene salvata
nella cartella «immagini» della cartella di lavoro (o del progetto), o in quella scelta nelle Impostazioni.

- Funziona senza internet né servizi esterni, con stable-diffusion.cpp (MIT) e un modello per immagini con licenza
  libera (Apache-2.0 o MIT): **FLUX.2 [klein] 4B** (versatile e con testo all'interno dell'immagine, quello consigliato
  con una scheda grafica), **Z-Image Turbo** (più realistico, meglio con una scheda grafica) o **Segmind Vega RT** (il
  più veloce senza scheda grafica, in 4 passaggi, con meno dettagli). In «Automatico», Jayth sceglie in base al computer.
  Senza scheda grafica, FLUX.2 impiega circa 11 minuti per immagine (misurato su un portatile con un i5 a 4 core).
- La prima volta bisogna installarlo (circa 5 GB, una sola volta): con **Installa** nel riquadro che compare nella chat
  quando l'agente ne ha bisogno (poi, **Continua**), o in **Impostazioni › Immagini**. Si vede l'avanzamento, si può
  annullare e riprende se si interrompe. **Rimuovi** elimina i suoi file.
- Tempo: con una scheda grafica, meno di un minuto per immagine; senza, diversi minuti (per questo, senza scheda grafica
  si creano a 512 px). Si cambia in Impostazioni › Immagini › «Dimensione delle immagini».
- Si usa solo se il modello di testo attivo non crea immagini da sé (oggi nessuno di quelli che funzionano con
  llama.cpp lo fa). Si disattiva con «Consenti all'agente di creare immagini».
- Ogni immagine è un'azione di scrittura: a seconda della modalità di autorizzazione si approva prima di crearla, e si
  può annullare.
- Per i grafici di dati l'agente usa Python, e per i diagrammi, SVG nel canvas.

## Video

L'agente monta video MP4 sul computer stesso, senza installare altro: per scene, ognuna con un'immagine (o uno sfondo
colorato), un titolo, un testo in basso e la sua voce narrante, e con una musica di sottofondo che si abbassa da sola
mentre si parla. Unisce ciò che crea separatamente (immagini, voce e musica) o i tuoi file (foto, screenshot, loghi,
audio). Chiediglielo così: «fammi un video verticale per TikTok della mia panetteria, con tre scene, voce e musica».

- Formati: 16:9 (YouTube, presentazioni), 9:16 (Reels, TikTok, Shorts) o 1:1. Le immagini con un'altra proporzione si
  vedono intere su uno sfondo scurito. Escono in 1080p; anche in 720p o 4k se lo chiedi.
- Ogni scena dura quanto la sua voce narrante; ciò che viene narrato compare anche in basso come sottotitoli, frase per
  frase. Tra una scena e l'altra c'è una dissolvenza, e le immagini si muovono lentamente (avvicinandosi, allontanandosi
  o di lato).
- Ci vuole più o meno quanto dura il video, più il tempo della voce. Si salva nella cartella «videos» della cartella di
  lavoro e si apre dalla chat o da Esplora file.

## Trascrivere audio e video

L'agente trasforma in testo qualsiasi registrazione o video (riunioni, lezioni, interviste, note vocali), anche di ore:
«trascrivi questa riunione e ricava le attività». Salva il testo con l'ora di ogni paragrafo in «transcripciones» e, se
lo chiedi, i sottotitoli (`.srt`). Tutto avviene sul computer, con lo stesso riconoscimento vocale della dettatura; con
una scheda NVIDIA è varie volte più veloce.

## Esaminare molti documenti
Per ricavare gli stessi dati da molti file (contratti, fatture, curriculum, relazioni…; Word, Excel, PDF, anche scansionati,
immagini e testo): «esamina i contratti di questa cartella e fai un Excel con la controparte, la data di fine…».
- Legge i documenti **uno alla volta**, ciascuno per conto suo: funziona allo stesso modo con 5 o con 500 e con modelli piccoli.
- Crea un Excel (o CSV) con una riga per documento, un foglio **Citazioni** con la frase esatta da cui viene ogni dato e, se
  richiesto, fogli a parte (quelli che scadono tra due date, importi superiori a una cifra…).
- Se ogni documento ha **più righe** (i prodotti di un ordine, le voci di una fattura), vanno in un foglio a parte, una per riga, con i
  nomi del tuo listino prezzi o elenco prodotti, se lo indichi. Ciò che non è nell'elenco viene segnalato.
- Per gli ordini, la colonna **Valido** dice quali non contano perché un altro messaggio li corregge, li ripete o li annulla.
- Jayth verifica che ogni citazione, data e cifra sia davvero nel documento e fa lui i conti con le date. Ciò che non torna
  è segnalato nella colonna **Da verificare**: conviene guardare l'originale. Non sostituisce un professionista.
- Li confronta anche tra loro: segnala il documento a cui manca un dato che quasi tutti hanno o la cifra che non somiglia
  alle altre (in una scansione, di solito uno zero letto male).
- Gli elenchi che chiedi («dimmi quali scadono tra gennaio e marzo») li ricava Jayth dalla tabella, non il modello. E se la
  risposta nomina qualcosa che non è nei documenti o ne dimentica uno, la fa correggere.
- Se si interrompe (il computer si spegne, premi Ferma), chiedendo la stessa cosa **riprende da dove era rimasto**.
- Richiede tempo: senza scheda grafica, da uno a tre minuti per documento di poche pagine. Si può lasciare di notte: mentre
  Jayth lavora il computer non va in sospensione da solo (sì se chiudi il coperchio); meglio con il caricatore collegato.

## Conti con le tabelle
«Con questi ordini, il listino prezzi e l'inventario, dimmi quanto far pagare a ogni cliente e cosa devo comprare». L'agente somma,
raggruppa e incrocia più file Excel, CSV o LibreOffice e mette ogni risultato in un foglio di un nuovo Excel.
- I conti li fa **Jayth**, leggendo i file: il modello dice solo quale conto vuole. Non ricopia i numeri, quindi non salta righe e non
  cambia le cifre. Non servono Excel né Python.
- Se qualcosa è in una tabella e non nell'altra (un prodotto senza prezzo, un ingrediente che manca nell'inventario), lo dice.
- I tuoi file non vengono toccati: il risultato va in uno nuovo. «Tomate» e «tomate», o «Pérez» e «Perez», contano come la stessa cosa.
- Se un ordine dice «cornetti» e il tuo listino «Cornetto», li incrocia lo stesso e ti dice quali nomi ha considerato uguali.
- Serve anche per le scartoffie: con le **fatture e i pagamenti**, cosa resta da pagare, quanto devi a ogni fornitore e cosa scade;
  con i **preventivi di più fornitori**, il prezzo per unità e quale conviene; e nei tuoi, lo sconto e il totale. Segnala la fattura
  doppia e quella che non torna.
- Se poi chiedi un altro foglio, lo aggiunge allo stesso Excel. Un file tuo non viene mai sovrascritto: usa un altro nome.

## Conoscenza

In **Impostazioni › Conoscenza** si scelgono delle cartelle (note, documenti, progetti) e l'agente cerca al loro interno
per significato, non solo per parole esatte («quanto è costato riparare la macchina?» trova la nota della fattura
dell'auto), senza doverle leggere per intero: ideale con i modelli locali, che hanno poca memoria di conversazione. Lo
fa con un piccolo motore di ricerca che funziona sul computer (Qwen3-Embedding 0.6B, 640 MB, un solo download) e
capisce italiano, spagnolo, inglese, portoghese e molte altre lingue. Supporta testo, codice, Markdown, Word, Excel,
PowerPoint, PDF (anche scansionati), LibreOffice, EPUB e RTF.

- **Ricerca per significato:** **Installa** (una volta).
- **Cartelle di conoscenza:** **Aggiungi cartella…** e **Rimuovi**.
- **Indice:** quanti file e frammenti contiene e quando è stato aggiornato; **Aggiorna l'indice** (rilegge solo ciò che
  è nuovo o cambiato) e «Aggiorna l'indice all'apertura di Jayth».
- Se una cartella è su un disco non collegato, quanto già letto si conserva per quando lo ricollegherai.
- L'agente lo usa solo quando serve (ad es. «secondo le mie note…») e cita da quale file viene ogni dato.

## Controllo del computer e altri programmi

L'agente può aprire programmi e file, leggere i pulsanti e i campi di qualsiasi finestra (accessibilità del sistema),
fare clic, trascinare, scrivere, premere scorciatoie, gestire le finestre, usare gli appunti e fare screenshot dello
schermo o di una finestra; con più schermi, di quello che serve. Mentre ha il controllo, si vedono un bagliore sui bordi
dello schermo e il suo puntatore. Si attiva o disattiva in **Impostazioni › Strumenti › Consenti il controllo del
computer**. Su macOS bisogna concedere a Jayth i permessi di **Registrazione schermo** e **Accessibilità** (Impostazioni
di Sistema › Privacy e sicurezza). Su Linux con X11 funziona così com'è (per elencare le finestre serve `wmctrl` o
`xdotool`). Su Wayland, la cattura usa `grim`, `gnome-screenshot` o `spectacle`; mouse e tastiera, `dotool` o `ydotool`;
le finestre si gestiscono su Sway, Hyprland e KDE (con `kdotool`), non su GNOME. Leggere e premere i pulsanti tramite
l'accessibilità funziona allo stesso modo; se manca qualcosa, Jayth dice cosa installare.

## Modelli

- **Modelli** (menu del profilo, o Impostazioni › Modelli › Gestisci modelli…): elenco dei modelli installati con tipo,
  variante e dimensione. **Usa questo**, **Aggiungi modello…**, **Individua…** (se hai spostato il file), **Cerca in
  una cartella…**, **Apri cartella**, **Rimuovi dall'elenco** ed **Elimina file…**.
- **Aggiungere un modello** (configurazione guidata): catalogo di modelli aperti di Hugging Face contrassegnati a seconda
  che entrino o no nel computer (Agente = usa strumenti; Visione = capisce le immagini; Ragiona = pensa prima di
  rispondere) e, scrivendo nella ricerca, quelli di qualsiasi autore, un repository scritto a mano (utente/Modello-GGUF), un tuo file .gguf o una cartella con il modello
  originale (config.json + .safetensors), che Jayth converte in GGUF sul computer. Si sceglie la quantizzazione (quella
  consigliata è contrassegnata) e, se esiste, «Che possa vedere le immagini» (visione), perché il modello veda immagini
  e screenshot.
- **IA gratuita nel cloud** (assistente di configurazione, ideale sui computer senza scheda grafica): la prima opzione di «Scegli il modello». Si sceglie il servizio (Gemini di Google o Groq), **Apri la pagina della chiave**, si crea la chiave gratuita, la si incolla e **Prova**: Jayth sceglie un modello veloce, verifica che risponda e lo salva come servizio in **Modelli via API…** (la chiave, cifrata). Su un computer senza una scheda grafica che acceleri (o un Mac con chip Apple con meno di 16 GB) l'assistente la consiglia e la lascia selezionata. Le azioni continuano ad avvenire sul computer con gli stessi permessi; i piani gratuiti hanno limiti giornalieri e possono usare ciò che viene inviato per migliorare i loro prodotti, quindi per i dati privati è meglio un modello locale.
- **Modelli via API…**: OpenAI, Claude, Gemini, Ollama, LM Studio, Magnitude o un altro server compatibile con OpenAI (anche uno
  tuo con llama.cpp, vLLM o SGLang, nella tua rete o tramite Tailscale: Jayth lo tratta come server proprio, senza
  chiave). Anche in
  **Impostazioni › Modelli › Provider** (URL, nome del modello e chiave). Con un modello via API, Jayth chiede al
  servizio quanto contesto e quanto output ammette quel modello e li usa (la conversazione, fino a 200.000 token per
  passo per contenere la spesa; si cambia in Impostazioni › Modelli), si adatta da solo se il servizio rifiuta qualche
  parametro e offre all'agente gli **aiutanti**: sottoattività svolte da altre copie del modello, più d'una alla volta,
  di cui torna solo il resoconto. L'agente decide che cosa può fare ogni aiutante (solo leggere e cercare, anche
  modificare file di alcune cartelle precise, oppure in più eseguire comandi) e ne risponde: ciò che fa l'aiutante si
  vede nella chat, si può annullare e, se serve un'autorizzazione dell'utente, gli viene negata e lo fa l'agente.
  L'incarico chiede l'autorizzazione all'utente come la chiederebbe l'azione equivalente. La stessa finestra mostra il
  **consumo** di ogni servizio salvato: richieste, token e costo approssimativo di oggi, degli ultimi 30 giorni e in
  totale, per modello; i limiti dell'account secondo l'ultima risposta del servizio; il saldo, se il servizio lo
  fornisce (OpenRouter, DeepSeek); e segnala i modelli nuovi o ritirati. **Consumo ufficiale** apre la pagina del
  servizio con la cifra e il piano reali (Jayth conta solo ciò che è stato inviato da questo computer) e **Prezzo di un
  modello…** serve a scrivere il prezzo di un modello che Jayth non conosce. Nella chat, ogni turno con un modello via
  API termina indicando quanti token ha consumato e il loro costo approssimativo. Questi servizi ragionano senza
  mostrarlo e consegnano ogni azione in una volta sola, quindi la chat può passare un po' di tempo a dire che il
  servizio sta preparando la risposta; se una richiesta resta bloccata, Jayth la interrompe e chiede al modello di
  continuare.
- **Su misura per ogni modello:** i passaggi, la lunghezza delle risposte, quanto testo riceve da ogni azione, le
  immagini che ricorda e quanti file legge insieme si calcolano in base al modello che usi: uno più capace lavora più in
  grande senza toccare nulla. Se imposti un valore in Impostazioni, vale il tuo.
- **Avviare o arrestare il modello:** chip del modello › **Motore**, o il pulsante **Avvia modello** dell'avviso.
  Avviato occupa memoria e risponde subito; arrestato la libera.
- I download mostrano percentuale, velocità e tempo, riprendono se si interrompono e vengono verificati con SHA-256.
- Se esce una nuova versione di uno dei tuoi modelli, Jayth ti avvisa (si disattiva in Impostazioni › Aggiornamenti).

## Di che computer ho bisogno

La velocità dell'agente dipende dal computer: il modello legge (messaggio, istruzioni, file) e scrive con il processore
o la scheda grafica. **Minimo:** processore a 4 core (2018 o successivo), 8 GB di RAM (16 consigliati), circa 10 GB
liberi e modelli piccoli come Gemma 4 E4B; senza scheda grafica legge circa 22 token/s e ne scrive circa 5 (misurato su
un i5-8250U), e la prima risposta di ogni conversazione può richiedere qualche minuto. **Consigliato:** 16 GB o più e una
scheda grafica da 8 GB (NVIDIA, AMD o Intel Arc) o un Mac con chip Apple e 16 GB, per modelli medi (8–14 B), molto più
veloce. **Ideale:** scheda grafica da 16–24 GB o Mac con 32 GB o più, per modelli grandi (27–32 B), i migliori come
agenti. **Senza limiti:** workstation o server con molta RAM (da 256 GB a oltre 1 TB) e più schede grafiche, un Mac
Studio con 192–512 GB o più computer insieme, per modelli enormi (Qwen3.5 397B, GLM-5, DeepSeek V4 o Kimi K3, che
occupa da 466 GB a 1 bit): Jayth distribuisce il modello tra schede grafiche e RAM e, con **Macchine potenti e più
computer** (Impostazioni › Prestazioni), anche tra più computer della rete. Senza un computer potente, un modello via
API (Claude, Gemini, OpenRouter) è veloce su qualsiasi computer,
pagando il servizio. Se è lento: un modello più piccolo, **Ottimizza per questo computer** o un modello via API.

## Motore e prestazioni

Jayth scarica la versione ufficiale di llama.cpp adatta al computer: Metal sui Mac con Apple Silicon, CUDA per NVIDIA,
Vulkan per AMD o Intel Arc, oppure CPU. In **Impostazioni › Prestazioni**: **Cambia o aggiorna il motore…**,
**Preriscalda all'avvio del modello**, **Memoria della conversazione (contesto)** (di default **Automatico**: tutto il
contesto che il modello supporta di fabbrica, ridotto se la sua memoria non entra nel computer; con **Contesto
compresso** ne entra il doppio o più; in automatico Jayth lo comprime solo se il contesto completo
non entra), **Arresta il modello se non viene usato per**, e in
**Impostazioni del motore**: Thread della CPU, Thread in lettura (automatico: senza scheda grafica legge con tutti i thread del processore), Layer sulla GPU (in automatico il modello viene ripartito tra GPU e RAM),
Dimensione del batch, Contesto compresso, Flash attention, Accelerazione in scrittura, mmap, blocco nella RAM e la porta
locale. Le modifiche del motore si applicano al riavvio del modello (**Riavvia modello**). Il registro del motore è in
**Impostazioni › Registro del modello**.

- **Accelerazione con scheda grafica:** Jayth rileva la scheda del computer e sceglie da solo il motore adatto: CUDA per
  NVIDIA (la versione 13 o 12 in base al driver e all'età della scheda), Vulkan per le schede AMD e Intel Arc dedicate,
  Metal sui Mac con Apple Silicon, oppure il processore se non c'è una scheda che aiuti (quelle integrate di solito sono
  più lente). Il motore ripartisce da solo il modello tra la scheda e la RAM. Se in seguito il computer ha una scheda
  che il motore non sfrutta, Jayth propone di installare il motore accelerato con un clic (si può disattivare con
  «Proponi il motore accelerato»). Se la scheda non riesce a caricare un modello (per esempio, per mancanza di memoria),
  Jayth lo avvia sul processore e avvisa. In questa pagina si vede cosa accelera il modello e quanti layer sono sulla
  scheda. «Cambia o aggiorna il motore…» permette di sceglierlo a mano e di aggiornarlo all'ultima versione.
- **Ottimizza per questo computer** (Impostazioni › Prestazioni): invece di stimare, misura davvero con il modello
  attivo (qualche minuto, con il modello arrestato nel frattempo): prova i thread e la flash attention con llama-bench e
  l'«Accelerazione in scrittura» (decodifica speculativa: **MTP**, per i modelli che includono quei layer come Qwen 3.5
  e 3.8, e **n-grammi**, che accelerano la riscrittura di codice o testo), e mantiene la combinazione più veloce. Sotto
  si vede il risultato («legge … tok/s · scrive … tok/s»). L'«Accelerazione in scrittura» si può scegliere anche a mano
  in Impostazioni del motore.
- **Condividi il modello con gli altri tuoi computer** (Impostazioni › Prestazioni): il modello di un computer potente
  si usa da un altro Jayth, o da qualsiasi programma compatibile con OpenAI, nella tua rete. **Copia l'indirizzo** e
  **Copia la chiave** danno ciò che va inserito nell'altro computer, in Impostazioni › Modelli › Provider. Chiede sempre
  la chiave, e smette di essere condiviso quando chiudi Jayth o arresti il modello. Risponde a più persone
  contemporaneamente, quante ne entrano nel contesto del modello (fino a 8; il numero si vede in quella stessa opzione);
  la velocità del computer si divide tra chi sta chiedendo in quel momento.
- **Memoria:** all'avvio del modello, Jayth avvisa se non entra nel computer (andrà molto lento e conviene una variante
  più piccola) o se in quel momento altri programmi occupano la memoria. La memoria che llama.cpp conserva delle
  conversazioni precedenti si adatta da sola a quella che avanza, per non toglierla al modello.

## Impostazioni

Si aprono dal menu del profilo (**Impostazioni**). Le modifiche si salvano da sole. Ogni opzione mostra solo il suo nome: la spiegazione compare passando il mouse sul **?** accanto, e facendo clic si apre sotto. In alto, «Cerca impostazione» trova qualsiasi opzione per nome o per spiegazione (e apre le spiegazioni corrispondenti). Pagine e opzioni (con il loro nome
esatto):
- **Generale:** «Lingua dell'interfaccia», «Tema», «Dimensione del testo», «Animazioni (comparsa dei messaggi, barra
  laterale, avvisi)», «Barra del titolo integrata nella finestra» (solo Windows).
  - **Editor di Jayth Code:** «Salvataggio automatico dei file».
  - **Avvio e finestra:** aprire Jayth all'avvio del sistema (ridotto nell'area di notifica), «Avvia il modello
    all'apertura di Jayth», «Alla chiusura della finestra, continua a funzionare nell'area di notifica», «Avvisami
    quando l'agente ha bisogno della mia approvazione», «Scorciatoia della finestra rapida».
- **Personalizzazione:** «Come vuoi che ti chiami?», «Cosa dovrebbe sapere Jayth di te?», «Come vuoi che risponda?»,
  «Lingua delle risposte», «Istruzioni aggiuntive per l'agente».
  - **Memoria:** «Usa la memoria (ricorda cose tra una conversazione e l'altra)», l'elenco dei ricordi (aggiungere,
    modificare o eliminare) e **Cancella tutta la memoria**.
- **Voce:** «Voce per la lettura ad alta voce»: Automatica (la migliore disponibile sul computer per leggere in modo
  scorrevole: se anche il modello di testo parla, lui; altrimenti il modello vocale se è scaricato —senza scheda
  grafica, le voci naturali, più veloci, a meno che tu non scelga una voce per quella lingua—; altrimenti le voci
  naturali; altrimenti quella di sistema), Modello vocale (ZONOS3, VoxCPM2…), Naturale (Kokoro), Microsoft Azure con la
  tua chiave, Server vocale via API (compatibile con OpenAI) o quella di sistema; «Tipo di voce» (donna o uomo),
  «Velocità di lettura» e **Prova la voce** con la sua «Lingua della prova» (dice quale voce suonerà e perché). Jayth
  legge ogni risposta nella sua lingua e come la direbbe una persona: non legge il codice (dice che c'è), di un comando
  dice il programma e l'azione, di un percorso o di un sito solo il nome, le tabelle per righe e ogni punto di un elenco
  come una frase; abbreviazioni, unità e date per esteso; i nomi dei file con la loro estensione; ciò che è in un'altra
  lingua (un comando, una frase in inglese tra virgolette) suona in quella lingua con la stessa voce; e fa pause
  misurate tra frasi e paragrafi.
  - **Modelli vocali** (llama.cpp, lo stesso motore dei modelli di testo): «Modello vocale» (ZONOS3 Mini, di Zyphra, 2
    GB: donna e uomo nella maggior parte delle lingue —Ximena e Rodrigo in spagnolo, Leonor e Thiago in portoghese,
    Ginevra e Lorenzo in italiano, Liesel e Wolfgang in tedesco, Gaspard in francese, diverse in inglese— e
    clonazione; VoxCPM2, di OpenBMB, 3,6 GB: progetta anche voci da una descrizione; Qwen3-TTS, di Alibaba, 2,5 GB:
    solo clonazione, in 10 lingue, e più lento), **Scarica il modello vocale**, **Installa il motore** se manca,
    **Rimuovi il modello vocale** e «Voce in <lingua>» (per la lingua della prova: una del modello o una delle Mie
    voci; Automatica sceglie in base al tipo di voce). Tutto funziona senza internet; senza scheda grafica ZONOS3 è un
    po' più lento del tempo reale.
  - **Le mie voci**: **Crea la mia voce…** (registrarla leggendo un testo breve, o scegliere un file audio o video;
    con nome, lingua, tipo, **Ascolta** per controllare la registrazione e la conferma che è la tua voce o che hai il
    permesso), **Progetta una voce…** (con VoxCPM2, descrivendola, ad es. «A young woman, warm and calm») e **Rimuovi
    questa voce**. Quando registri o scegli il file, Jayth controlla la registrazione (quanta voce utile contiene, se
    è bassa, saturata o con rumore di fondo) e dà consigli concreti prima di salvarla; al salvataggio prepara una
    copia pulita per i modelli che clonano (senza lunghi silenzi né ronzio e a volume normale), e in lettura la porta
    al volume delle altre voci. Con una voce scelta nell'elenco: **Ascolta la registrazione**, **Prova come legge**
    (una frase con quella voce) e **Usala per leggere**. Quando la crei viene scelta per leggere nella sua lingua: il
    pulsante di ascolto di ogni risposta legge con essa e l'agente può creare audio con la tua voce. Si salvano nella
    cartella dei dati (voces/) e si usano con i modelli che clonano o con un server via API che lo supporti.
  - **Server vocale via API**: «Indirizzo del server vocale» (ad es. http://192.168.1.20:8080/v1: OpenAI, o un
    llama-server con un modello vocale su un altro computer della rete, che clona anche le Mie voci), «Chiave del server
    vocale», «Modello sul server» e «Voce sul server».
  - **Voci naturali** (Kokoro): **Prepara le voci naturali** (circa 400 MB; spagnolo, inglese, portoghese, francese e
    italiano), **Reinstalla le voci naturali** e **Rimuovi le voci naturali**. Azure: «Chiave di Azure Speech» e
    «Regione di Azure Speech». Se la voce scelta non si avvia, legge la voce di sistema e viene mostrato il motivo.
  - **Dettatura**: «Lingua della dettatura» (di default quella dell'interfaccia, o rilevamento automatico) e «Precisione
    della dettatura»: i modelli Whisper, dal meno al più preciso e lento (Tiny, Base, Small, Medium, Turbo e Large-v3);
    di default «Automatica», che sceglie in base al processore e alla memoria del computer (ad es. Medium su un
    portatile a 4 core). Il modello scelto si scarica la prima volta che si usa, e i modelli della dettatura si
    aggiornano anche da Impostazioni › Aggiornamenti. Con una scheda NVIDIA con spazio libero, la dettatura la usa ed è
    più veloce.
  - **Anche l'agente crea audio**: se glielo chiedi, converte un testo in un file audio con una voce (narrazioni, voci
    fuori campo, voci per video), ti dice quali voci ci sono e crea voci nuove (progettate o clonate da un audio;
    confermi tu ogni clonazione).
- **Modelli:** il modello attivo, **Gestisci modelli…**, **Aggiungi modello…**, **Configurazione guidata…** e «Cartella
  in cui vengono scaricati i modelli».
  - **Provider:** «Quale motore usa l'agente?» (locale o server esterno), «URL del server esterno (termina con /v1)»,
    «Nome del modello su quel server», «Chiave API (se il server la richiede)» e **Prova connessione**. La chiave viene salvata cifrata sul computer, non nel file delle impostazioni.
  - **Spesa per i modelli via API:** «Avvisa se una conversazione supera (US$)», «Avvisa se la spesa del giorno supera
    (US$)» «Quando avvisa, metti in pausa l'attività finché non dici se continuare» e «Conversazione inviata a ogni
    passo, al massimo».
- **Generazione:** «Ragiona a fondo di default (risposte migliori, più lento)», «Parametri di campionamento» (consigliati
  per il modello attivo o personalizzati), «Temperatura», «Lunghezza massima di ogni risposta (token)» (automatico:
  tutto ciò che il modello consente).
  - **Campionamento avanzato:** «Top-p», «Top-k», «Min-p», «Penalità di ripetizione», «Seme» e **Ripristina i valori
    consigliati**.
- **Prestazioni:** **Cambia o aggiorna il motore…**, «Preriscalda all'avvio del modello», «Memoria della conversazione
  (contesto)», «Arresta il modello se non viene usato per».
  - **Impostazioni del motore:** «Thread della CPU», «Thread in lettura», «Layer sulla GPU», «Dimensione del batch», «Contesto compresso»,
    «Flash attention», «Carica il modello con mmap (avvio più rapido)», «Blocca il modello nella RAM (evita che il
    sistema lo sposti su disco)», «Porta locale del motore».
  - **Macchine potenti e più computer:** «Distribuisci il modello su altri computer della rete» (un indirizzo IP:porta
    per riga), «Presta questo computer a un altro Jayth» (pulsante **Presta questo computer** / **Smetti di
    prestarlo**; avvia il server RPC di llama.cpp, senza password: solo su reti fidate), «Porta per prestare questo
    computer» e «Argomenti extra del motore (avanzato)» (ad es. `-sm row -ts 3,1`, `--numa distribute`,
    `-ot exps=CPU`; non permettono di cambiare il modello, l'indirizzo né la porta).
  - **Download:** «Connessioni simultanee per scaricare i modelli».
  - «Condividi il modello con gli altri tuoi computer», con **Copia l'indirizzo** e **Copia la chiave**.
- **Agente e autorizzazioni:** «Autorizzazioni predefinite», «Cartella di lavoro della modalità Chat», «Comandi
  consentiti senza chiedere», «Se non rispondi a una richiesta di autorizzazione» (aspettare, oppure negare dopo 5,
  10, 30 o 60 minuti e continuare) e «Autorizzazioni date per sempre» (con **Revocali**).
  - **Limiti:** «Passaggi massimi per attività», «Tempo massimo per ogni comando», «Testo massimo che il modello riceve
    da ogni azione», «Invia screenshot e immagini al modello (se ha la visione)», «Immagini recenti che ricorda».
    Quelli su «automatico» si calcolano in base al modello (premi il **?** per vedere il valore attuale).
- **Strumenti:** «Consenti l'accesso a internet (cercare, leggere pagine e scaricare)», «Consenti il controllo del
  computer (mouse, tastiera, screenshot)», «Strumenti caricati» (di default, solo quelli che servono a ogni attività:
  l'agente ha a portata di mano quelli di base e attiva gli altri gruppi —web, browser, controllo del PC, documenti,
  Python, immagini, agenda e ogni connettore— quando gli servono; così il modello locale ha più memoria e risponde prima).
  - **Strumenti disponibili:** ogni strumento dell'agente si può disattivare separatamente.
  - **Ricerca web:** «Motore di ricerca» (automatico con DuckDuckGo e Bing, senza chiave; Brave Search o SearXNG), «Chiave di
    Brave Search», «URL di SearXNG».
  - **Servizi con il tuo account:** riquadri per collegare servizi online (**Connetti**, **Disconnetti**, **Configura
    Google…**).
  - **Connettori MCP:** template, aggiungere (**Aggiungi e prova**), provare e rimuovere connettori.
- **Conoscenza:** ricerca per significato (**Installa**), cartelle (**Aggiungi cartella…**, **Rimuovi**), indice
  (**Aggiorna l'indice**) e «Aggiorna l'indice all'apertura di Jayth».
- **Immagini:** «Consenti all'agente di creare immagini».
  - **Modello per immagini:** «Modello scelto» (Automatico, FLUX.2 [klein] 4B, Z-Image Turbo o Segmind Vega RT), il suo
    stato e **Installa**, **Annulla** o **Rimuovi**.
  - **Immagini create:** «Dimensione delle immagini» (Automatico, 512, 768 o 1024 px) e «Cartella in cui vengono
    salvate».
- **Musica:** l'agente crea canzoni (voce e accompagnamento) o musica senza testo per video, presentazioni o
  pubblicità quando glielo chiedi, sul tuo computer e senza internet. Con una scheda grafica ci vogliono alcuni minuti;
  senza, usa una modalità rapida (qualità un po' inferiore) e ci vogliono circa 6 minuti ogni 20 secondi di musica.
  «Modello musicale»: YuE2 3B (5 GB, solo uso non commerciale) o MiniMax Music 3 (15 GB, più qualità, uso commerciale
  consentito mostrandone il nome; meglio con una scheda grafica da 16 GB), con **Scarica il modello musicale**,
  **Installa il motore** se manca e **Rimuovi il modello musicale**; avvisa se il computer ha poca memoria. Non imita
  artisti reali né copia canzoni: lo stile si descrive con generi, tempo, strumenti e voce, e il testo è originale.
- **Dati e privacy:** «Cosa esce da questo computer» (cosa riceve ogni servizio con le impostazioni attuali) e «Su
  questo computer»: la cartella dei dati (**Apri cartella**).
  - **Conversazioni:** **Esporta conversazioni (Markdown)…**, liberare lo spazio delle immagini non usate ed eliminare
    tutte le conversazioni.
- **Registro del modello:** il registro del motore llama.cpp (per la diagnosi) e **Aggiorna**.
- **Scorciatoie da tastiera:** l'elenco delle scorciatoie.
- **Aggiornamenti:** tutto ciò che si aggiorna, in un solo posto.
  - **Jayth:** la versione installata, **Cerca aggiornamenti**, «Avvisami quando c'è una nuova versione di Jayth» e
    «Scarica gli aggiornamenti in background e installali alla chiusura di Jayth».
  - **Motori e modelli:** ciò che Jayth usa internamente per ogni cosa: il motore dei modelli (llama.cpp, anche per la
    voce e la memoria), quello delle immagini (stable-diffusion.cpp), i modelli di immagini, voce e memoria, e gli
    ambienti Python della dettatura, delle voci naturali e dell'analisi dei dati. «Quando c'è una nuova versione»:
    avvisami (predefinito), installala da sola in background o niente (la cerchi tu). «Versioni precedenti»: conserva
    la precedente per poterci tornare (predefinito), eliminale all'aggiornamento per risparmiare spazio o conservale
    tutte. **Cerca nuove versioni ora** e l'elenco di ciò che è installato: versione, dimensione, la nuova versione se
    c'è e le precedenti conservate; ognuno con la propria modalità (Come quella generale, Automatico, Avvisami o Solo
    quando lo chiedo) e i pulsanti **Aggiorna a…**, **Torna a…** e **Elimina le precedenti**.
    - Come funziona: si cerca una volta a settimana. Il nuovo si installa accanto a ciò che funziona, si verifica che
      si avvii e solo allora si usa; se non va, resti con ciò che avevi. Dei motori si propongono le build ufficiali
      pubblicate da almeno un giorno; i nuovi modelli arrivano dal catalogo del progetto (senza aspettare una versione
      di Jayth) e gli ambienti Python passano a versioni già testate. Tutto si scarica da fonti ufficiali e si verifica
      con SHA-256. Se il modello non si avvia con un motore appena aggiornato, Jayth torna da solo al precedente e non
      propone più quella versione. Tornando a una versione precedente, quel componente passa a «Solo quando lo
      chiedo». Una build personale del motore non viene toccata.
  - **Modelli di testo:** «Avvisami quando esce una nuova versione dei miei modelli» (stessa famiglia, dimensione e
    variante; ti avvisa, non cambia nulla da solo).
- **Informazioni:** versione, autore e licenza (**Visualizza la licenza**, **Politica sul marchio**),
  **Aggiornamenti** e **Apri su GitHub**.
  - **Feedback:** **Segnala un errore…** e **Suggerisci un miglioramento…**.
  - **Sostieni Jayth:** **Sostieni Jayth** (apre la pagina con i modi per sostenere il progetto) e **Metti una stella su GitHub**.

## Personalizzazione e memoria

In **Personalizzazione** dici all'agente come chiamarti, cosa sapere di te, come rispondere (stile), in che lingua
rispondere (Automatico = la lingua del tuo messaggio) e istruzioni aggiuntive. La **memoria** conserva preferenze
durature tra una conversazione e l'altra (l'agente le salva quando gliele dici, ad es. «uso pnpm»); si rivede, modifica
o elimina in Personalizzazione › Memoria e si può disattivare. La chat temporanea non la usa.

## Assistenti e abilità

Menu del profilo › **Assistenti e abilità**. Un **assistente** è un agente con istruzioni e file di riferimento propri
(ad es. «Correttore di stile»); si sceglie con **+ › Usa un assistente** nella casella del messaggio. Un'**abilità** è
una procedura che l'agente usa quando è adatta all'attività (ad es. «Redigere report esecutivi e consegnarli in Word»);
si creano, importano, attivano o disattivano nella scheda Abilità (**Aggiungi esempi** ne aggiunge alcune di esempio).
**Importa…** accetta una cartella con `SKILL.md`, un `.md` singolo o un `.zip` come quelli dei negozi di abilità (anche
pacchetti con più abilità); se una contiene frasi tipiche di prompt injection, Jayth lo segnala.

## Attività pianificate

Menu del profilo › **Attività pianificate**. Un'attività è un incarico che l'agente svolge da solo all'ora stabilita (Una
volta, Ogni giorno, Dal lunedì al venerdì, Ogni settimana nei giorni scelti o A intervalli) e avvisa quando ha finito:
**Nuova attività**, nome, cosa deve fare, quando, come agisce (autorizzazioni), **Esegui ora** e **Visualizza ultimo
risultato**. Le attività vengono eseguite mentre Jayth è aperto (anche nell'area di notifica). L'agente può anche
pianificarle se glielo chiedi. Se un'attività non riesce (niente internet, il modello non risponde…), Jayth riprova dopo
2, 10, 30 e 120 minuti prima di rinunciare, e ti avvisa.

## Finestra rapida

Una piccola barra per chiedere a Jayth da qualsiasi programma: scorciatoia **Ctrl+Alt+J** (si cambia o disattiva in
Impostazioni › Generale › Scorciatoia della finestra rapida) o **Domanda rapida** nell'area di notifica. **Con
screenshot** allega un'immagine di ciò che c'era sullo schermo (Ctrl+S). Invio invia, Esc chiude.

## Connettori MCP e ricerca web

- **Connettori MCP** (Impostazioni › Strumenti): ampliano gli strumenti dell'agente con lo standard Model Context
  Protocol (file, memoria, browser Playwright, Git, Fetch, GitHub…). Ci sono template che compilano il modulo; possono
  essere un programma del computer (comando e argomenti, molti richiedono Node.js o uv) o un servizio remoto (indirizzo
  e chiave). **Aggiungi e prova** li collega; se il servizio chiede di accedere, si apre la sua pagina (poi, **Accedi**
  o **Esci dall'account** nella sua riga).
- **Servizi con il tuo account** (Impostazioni › Strumenti): è tutto facoltativo; Jayth funziona in locale e senza
  internet. Ci sono riquadri per Higgsfield (immagini e video con IA nel cloud, con i tuoi crediti), Notion, Canva,
  Gmail, Google Drive, Google Calendar, Linear, Jira e Confluence, e Hugging Face (senza account). **Connetti** apre la
  pagina del servizio nel browser: l'utente accede lì e autorizza; Jayth non vede mai la password e conserva
  l'autorizzazione cifrata sul computer (si rinnova da sola). **Disconnetti** la dimentica. Gmail, Drive e Calendar
  richiedono prima **Configura Google…**: creare una volta un «ID client OAuth» di tipo «App desktop» in Google Cloud
  (con le API MCP attivate e il proprio indirizzo email come utente di test) e incollarne l'ID e il segreto; vale per
  tutti e tre.
- Se un'attività lo richiede, l'agente può proporre di collegare un servizio: compare il suo riquadro nella chat con
  **Connetti** e, alla fine, **Continua**. Ciò che modifica qualcosa nell'account (inviare, pubblicare, spendere crediti)
  chiede sempre l'approvazione, anche in modalità Automatico; leggere no.
- **Ricerca web:** funziona senza configurare nulla: DuckDuckGo e, se chiede una verifica (Jayth non la aggira), Bing tramite il motore del browser integrato, senza mostrarlo. Wikipedia resta l'ultima risorsa. Una chiave di Brave Search o un'istanza propria di SearXNG sono facoltative.

## Lingua dell'interfaccia

Jayth è disponibile in spagnolo, inglese, portoghese (Brasile), francese, tedesco, italiano,
giapponese e cinese semplificato. La prima volta usa la
lingua del sistema (altrimenti l'inglese); si cambia in **Impostazioni › Generale › Lingua dell'interfaccia** e Jayth propone di riavviarsi per
applicarla. La lingua in cui risponde l'agente è a parte: di default, quella del messaggio dell'utente (Impostazioni ›
Personalizzazione › Lingua delle risposte).

## Aggiornamenti

Quando c'è una nuova versione, Jayth la scarica in background (il pulsante della barra laterale mostra «Download
dell'aggiornamento… %») senza interrompere nulla. Al termine, il pulsante diventa **Riavvia per aggiornare**: premendolo,
Jayth si chiude, viene installata la nuova versione (con una piccola finestra «Aggiornamento di Jayth…») e si riapre. Se
non lo premi, si installa da sola alla chiusura di Jayth. All'apertura della nuova versione compare un avviso con un
link alle **Novità**. Si può controllare a mano dal menu del profilo › **Cerca aggiornamenti** e disattivare il download
automatico in Impostazioni › Aggiornamenti. Conversazioni, impostazioni e modelli si conservano con
l'aggiornamento.

## Dove viene salvato tutto

- **Impostazioni, conversazioni, motore e modelli:** Windows `%LOCALAPPDATA%\Jayth`, macOS `~/Library/Application
  Support/Jayth`, Linux `~/.local/share/jayth` (il percorso reale di questo computer è nei dati di questa versione).
- **Cartella di lavoro della modalità Chat:** di default `Documenti/Jayth`; si cambia in Impostazioni › Agente e
  autorizzazioni.
- **Cartella dei modelli:** si cambia in Impostazioni › Modelli. I modelli per immagini vanno nella sua sottocartella
  `imagen`, e il motore delle immagini accanto a quello di llama.cpp (`runtime/imagen`).
- **Se qualcosa si danneggia:** Jayth conserva una copia del file danneggiato e recupera ciò che si può leggere. Se il
  disco è pieno, lo segnala e riprova a salvare da solo.
- **Modalità portatile:** un file `portable.txt` accanto al programma salva tutto in `userdata/` lì accanto (per una
  chiavetta USB).
- **Privacy:** tutto resta sul computer; Jayth non invia conversazioni né file a nessun server. Usa internet solo per
  scaricare modelli e motori, cercare aggiornamenti e per gli strumenti web che l'utente consente (o quando si usa un
  modello via API, che riceve i messaggi di quella conversazione). Feedback e rapporti lasciano il computer solo quando l'utente preme **Invia**.
- **Disinstallare:** Windows, Impostazioni › App › Jayth › Disinstalla; macOS, trascina Jayth nel Cestino; Linux,
  elimina l'AppImage. I dati e i modelli non vengono eliminati con la disinstallazione.

## Feedback e aiuto

Menu del profilo › **Invia feedback…** o **Segnala un errore…** (anche in Impostazioni › Informazioni): l'utente
rivede il testo prima di inviarlo. Sotto ogni risposta, **Segnala un problema con questa risposta**. Con **Invia**, il feedback arriva direttamente e in privato al team di Jayth (non viene pubblicato e non serve un account); **Pubblica su GitHub** apre invece una segnalazione pubblica su GitHub. Se Jayth ha un errore imprevisto, lo salva sul computer (senza percorsi personali) e propone **Invia rapporto…**; non lo invia mai da solo. Il progetto è su
https://github.com/Json-Tuiran/jayth.ai (download in Releases).

## Problemi frequenti

- **«Il modello è spento» o non risponde:** premi **Avvia modello** (o scrivi: Jayth lo avvia da solo). Se non parte,
  il motivo compare nell'avviso e in Impostazioni › Registro del modello; di solito è memoria insufficiente: scegli una
  quantizzazione più piccola, riduci la **Memoria della conversazione (contesto)** o usa il **Contesto compresso**.
- **È lento:** sui computer senza GPU i modelli grandi richiedono tempo; prova un modello più piccolo, abbassa l'impegno
  a Basso o, con una GPU NVIDIA, controlla che il motore sia CUDA (Impostazioni › Prestazioni › Cambia o aggiorna il
  motore…).
- **Non trova il modello («Non trovo il file…»):** premi **Cercalo** o, in Modelli, **Individua…** o **Cerca in una
  cartella…**.
- **Non vede le immagini:** il modello ha bisogno della visione (proiettore); quando lo aggiungi, seleziona «Che possa
  vedere le immagini». Controlla Impostazioni › Agente e autorizzazioni › Invia screenshot e immagini al modello.
- **Non crea immagini o non riesce a crearle:** installa il generatore in Impostazioni › Immagini e controlla che
  «Consenti all'agente di creare immagini» sia selezionato. Se esaurisce la memoria, scegli una dimensione minore o
  FLUX.2 [klein] e chiudi altri programmi; il dettaglio dell'ultimo tentativo è nel registro `imagen.log` della cartella
  dei dati.
- **Non può usare internet o il mouse:** controlla Impostazioni › Strumenti (accesso a internet, controllo del computer
  e l'elenco degli strumenti).
- **Windows mostra «Windows ha protetto il PC»:** il programma di installazione non è ancora firmato: Ulteriori
  informazioni › Esegui comunque. **macOS:** la prima volta, clic destro su Jayth › Apri.
- **L'agente non permette di tornare a un messaggio:** aspetta che finisca o interrompilo; i messaggi già riassunti non
  si possono riavvolgere (usa Nuova conversazione).
- **Una scheda dell'editor mostra ⚠:** non è stato possibile salvarla (file di sola lettura o cartella protetta); il
  motivo compare passando il mouse sulla scheda.
