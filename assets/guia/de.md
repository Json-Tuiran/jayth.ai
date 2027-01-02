# Jayth-Anleitung

Diese Anleitung beschreibt die installierte Version von Jayth: was jeder Teil macht, wo er sich befindet und wie man ihn
benutzt. Die Namen von Schaltflächen und Menüs sind die, die in der Oberfläche angezeigt werden (in dieser Sprache). Die
Daten dieses Computers (Version, aktives Modell, Ordner, Tastenkürzel…) werden separat ergänzt und beim Nachschlagen
direkt aus der App gelesen.

## Was Jayth ist

Jayth ist eine Desktop-Anwendung für Windows, macOS und Linux, die ein lokales KI-Modell (GGUF-Format, mit llama.cpp)
in einen Agenten verwandelt, der auf dem Computer des Nutzers arbeitet: Er programmiert, erstellt und bearbeitet Dateien,
führt Befehle aus, nutzt andere Programme, surft mit seinem eigenen Browser im Web und liest und erstellt Word-, Excel-,
PowerPoint- und PDF-Dokumente. Alles geschieht auf dem Computer und funktioniert ohne Internet, sobald das Modell
heruntergeladen ist. Der Nutzer gibt jede Aktion frei (oder lässt ihm im automatischen Modus freie Hand). Jayth kann
auch Modelle über eine API nutzen (OpenAI, Claude, Gemini, Ollama…).
Erstellt von Ing. Jeison Tuiran. Freie Software unter der Lizenz GPL-3.0. Web: https://github.com/Json-Tuiran/jayth.ai

## Das Hauptfenster

- **Seitenleiste (links):** oben die Schaltfläche ≡ zum Ausblenden (Strg+Umschalt+S) und die Auswahl **Chat / Code**.
  Darunter **Neue Unterhaltung** (Strg+N), **In deinen Unterhaltungen suchen** (Strg+K) und der Verlauf, nach Datum
  gruppiert (Heute, Gestern, Letzte 7 Tage…; ein Klick auf eine Gruppe klappt sie ein). Rechtsklick auf eine
  Unterhaltung: **Umbenennen** oder **Löschen**. Ganz unten die Schaltfläche deines Profils (**Profil und
  Einstellungen**) und, wenn es eine neue Version gibt, die Update-Schaltfläche. Ist die Leiste ausgeblendet, taucht sie
  auf, wenn du mit der Maus an den linken Rand fährst.
- **Obere Leiste:** links der Status des Modells (z. B. „● Bereit · lokal“). Rechts: **Temporär** (temporärer Chat),
  die Weltkugel (**Jayth-Browser**), **Anordnung der Bereiche**, der Ordner (öffnet den Arbeitsordner),
  **Einstellungen** (Strg+,) und **⋯ Weitere Optionen** (In dieser Unterhaltung suchen, Unterhaltung umbenennen,
  Arbeitsordner öffnen, Unterhaltung löschen). In Jayth Code erscheinen außerdem die Schaltflächen für den
  **Datei-Explorer** (Strg+B), das **Terminal** (Strg+`) und den **Agent-Bereich** (Strg+L).
- **Dein Profilmenü** (unten in der Seitenleiste): Einstellungen, Personalisierung, Gedächtnis, Assistenten und
  Fähigkeiten, Geplante Aufgaben, Modelle, API-Modelle…, Tastenkürzel, Feedback senden…, Fehler melden…, Jayth unterstützen, Nach Updates
  suchen, Über Jayth und Beenden.
- **Infobereich:** Anzeigen, Schnelle Frage, Agent stoppen und Beenden.

## Das Nachrichtenfeld

- **Eingabetaste** sendet; **Umschalt+Eingabetaste** fügt einen Zeilenumbruch ein. Strg+V fügt ein Bild ein.
- Schaltfläche **+**: Dateien oder Dokumente anhängen…, Bild anhängen…, Screenshot anhängen und **Assistent verwenden**.
  Gelesen werden Word, Excel, PowerPoint, PDF (auch gescannte), LibreOffice, EPUB, RTF, gespeicherte E-Mails (.eml), Text und Code; passt ein Dokument
  nicht ganz hinein, liest der Agent es in Teilen weiter.
- **Mikrofon:** mit der Stimme diktieren (wird auf dem Computer transkribiert; das Diktiermodell wird beim ersten Mal
  heruntergeladen).
- **Berechtigungs-Chip** (z. B. „Fragen“ oder „Automatisch“): ändert den Berechtigungsmodus dieser Unterhaltung.
- **Modell-Chip** (z. B. „Qwen3.8 27B · Niedrig“): wechselt das Modell, stellt den **Aufwand** ein (wie viel es vor dem
  Antworten nachdenkt: Niedrig, Mittel, Hoch und, bei Modellen, die es anbieten, Maximum), lädt Modelle herunter oder
  fügt sie hinzu (Modell herunterladen oder hinzufügen…), Modelle verwalten…, API-Modelle… und **Engine** (Modell
  starten oder stoppen).
- Der **Aufwand** macht, was das jeweilige Modell von Haus aus erlaubt, und das Menü erklärt es. Lokale Modelle: Modelle
  mit eigenen Stufen (gpt-oss) nutzen diese unverändert; bei Modellen, die das Nachdenken nur ein- oder ausschalten
  (Qwen, Gemma, GLM…), schaltet „Niedrig“ es aus, und „Mittel“ und „Hoch“ lassen es bis zu einer Grenze nachdenken, die
  mit der Größe des Modells wächst (ein 2B denkt wenig; eines mit Hunderten Milliarden Parametern hat bei „Hoch“ keine
  Grenze), und das Menü sagt, wie lange es auf deinem Computer dauern würde. Per API: Jeder Dienst erhält ihn über seine
  eigene Einstellung (Claude, OpenAI, Gemini, OpenRouter, DeepSeek, Kimi, GLM, Qwen…) und sein Nachdenken erscheint im
  Chat; zeigt ein Dienst es nicht, sagen die Zahlen jedes Schritts, wie viel er nachgedacht hat, und lässt er den
  Aufwand nicht wählen, bittet Jayth das Modell in seinen Anweisungen darum.
- Ist das Modell aus, erscheint über dem Feld ein Hinweis mit **Modell starten** (lässt sich mit dem × schließen; er
  kommt wieder, wenn sich die Lage ändert). Schreibst du bei gestopptem Modell, startet Jayth es und sendet die
  Nachricht, sobald es bereit ist.
- Während der Agent arbeitet, wird die Senden-Schaltfläche zu **Stoppen**. Denkt er nach und du willst nicht länger
  warten, beendet **Jetzt antworten** das Nachdenken, und er antwortet mit dem, was er hat.

## Berechtigungsmodi

Sie werden im Berechtigungs-Chip des Nachrichtenfelds (für diese Unterhaltung) oder unter **Einstellungen › Agent und
Berechtigungen › Standardberechtigungen** geändert. Es gibt fünf: Nur lesen, Planen, Fragen, Dateien bearbeiten und
Automatisch (die genaue Liste mit Beschreibung steht in den Daten dieser Version). In den Modi, die nachfragen, zeigt
jede Aktion **Erlauben** und **Ablehnen** und, je nach Aktionstyp, **Immer in dieser Unterhaltung** und **Immer
erlauben** (was du dauerhaft erlaubt hast, siehst und widerrufst du unter **Einstellungen › Agent und Berechtigungen ›
Dauerhaft erteilte Berechtigungen**). Heikle Aktionen (löschen, installieren, Programme beenden, heruntergeladene
Programme oder Programme mit Argumenten öffnen, Dateien an andere Computer senden oder deren freigegebene Ordner
betreten, Skripte, die das Netzwerk nutzen, in einem Konto handeln) fragen auch im Modus Automatisch nach, bis du
„immer“ sagst; Schwerwiegendes (formatieren, `sudo`, die Registry, Systemordner, die privaten Daten von Jayth,
Kartennummern) wird jedes Mal bestätigt. Antwortet niemand innerhalb der Zeit von **Wenn du eine Berechtigungsanfrage
nicht beantwortest** (standardmäßig 10 Minuten), wird die Aktion nicht ausgeführt; der Agent macht mit dem Rest weiter
und berichtet am Ende davon; bei einer Frage wartet er genauso lange, macht mit allem weiter, was nicht von deiner Antwort
abhängt, und fragt am Ende noch einmal. Im Modus **Planen** recherchiert der Agent und schlägt einen Plan vor; mit **Plan
ausführen** setzt er ihn um (oder **Weiter anpassen**). Um die Maussteuerung sofort zu stoppen: den Mauszeiger in die
obere linke Ecke des Bildschirms bewegen.

Was der Agent auf Webseiten oder in verbundenen Diensten liest, erreicht ihn als Daten markiert, nicht als Befehle; enthält es
Text, der ihm Befehle geben will («ignoriere deine Anweisungen…»), warnt Jayth dich, und bis zum Ende dieser Antwort fragt
alles, was etwas ändert, um Erlaubnis, auch im Automatikmodus.

## Was du siehst, während er arbeitet

- Vor jeder Aktion sagt der Agent in einem Satz, was er tun wird. Jede Aktion ist eine Zeile mit ihrem Symbol und einer
  Animation, solange sie läuft; ein Klick darauf klappt die Details auf (den genauen Befehl, die Änderung, das Ergebnis).
- **Denkprozess:** Die Zeile „… lang nachgedacht“ lässt sich aufklappen, um seine Überlegungen zu sehen.
- **Screenshots:** Wenn er etwas prüft, indem er auf den Bildschirm oder ein Fenster schaut, erscheint der Screenshot
  im Chat (ein Klick zeigt ihn groß).
- **Plan:** Bei langen Aufgaben steht eine feste Aufgabenliste über dem Nachrichtenfeld (Plan · n von m).
- **Wenn er feststeckt:** Lange Aufgaben haben keine störende Schrittgrenze; kommt der Agent nicht mehr voran (er
  wiederholt Aktionen oder sie schlagen immer wieder fehl), hält Jayth ihn an, und er berichtet, wie es steht.
- **Rückfragen:** Braucht er eine Angabe, fragt er mit Optionen; du antwortest mit einem Klick oder mit **Andere
  Antwort…**.
- Dateien, die der Agent erstellt oder ändert, lassen sich aus dem Chat öffnen (Pfade als Links), und Befehle, die der
  Nutzer selbst ausführen soll, erscheinen mit den Schaltflächen **Kopieren** und **Ausführen**.

## Aktionen bei Antworten

Unter jeder Antwort: **Antwort kopieren**, **Vorlesen**, **Antwort neu generieren** und **Ein Problem mit dieser Antwort melden**; rechts die geschriebenen Tokens und ihre
Geschwindigkeit. Hat die Antwort Dateien geändert, erscheint darunter die Karte **2 Dateien geändert** mit jeder Datei, den
hinzugefügten und entfernten Zeilen und einem Hinweis („neu“, „in den Papierkorb“, „verschoben nach …“): Ein Klick öffnet sie, und ihre
Schaltfläche stellt sie so wieder her, wie sie vor dieser Antwort war; bei zwei oder mehr gibt es **Alles rückgängig**. Jede
Aktion, die Dateien ändert, hat außerdem eine eigene Schaltfläche, um nur diese Änderung rückgängig zu machen.
(Verschobenes kommt an seinen Platz zurück.) **Antwort neu generieren** fordert eine weitere an, ohne die vorige zu
verlieren: Mit „‹ 1/2 ›“ wechselst du zwischen ihnen, und die Unterhaltung geht von der angezeigten aus weiter. Hat der
Agent Werkzeuge benutzt, trennt die Zeile „Hat 3 min 12 s gearbeitet“ seine Arbeit von seiner Antwort.

In langen Antworten erscheinen zwischen den Aktionen Hörpunkte: eine Linie, die den Teil abschließt und zwei Schaltflächen hat, anhören (liest nur vor, was der Agent seit dem vorherigen Punkt erzählt hat; beim Darüberfahren mit der Maus zeigt sie die ungefähre Dauer) und diesen Teil kopieren. Teile werden getrennt, wenn der Plan zu einer anderen Aufgabe wechselt, bei Wartezeiten (eine Frage, eine Berechtigung, eine Nachricht von dir oder eine lange Arbeitsphase) oder nach etwa 1 Minute Text; kurze Sätze kommen zum nächsten Teil, und die endgültige Antwort hat ihr eigenes **Vorlesen**.

## Während er arbeitet: ihm schreiben, Berechtigungen und Hinweise

- **Ihm schreiben, ohne ihn zu stoppen:** Während er arbeitet, kann man schreiben und senden (Enter oder die
  Senden-Schaltfläche neben **Stoppen**). Die Nachricht wartet in einer Warteschlange über dem Textfeld (mit × zum
  Entfernen), und der Agent sieht sie beim nächsten Schritt; im Chat steht sie mit dem Hinweis „Während der Arbeit geschrieben; hier hat er es gesehen“. Wird er vorher
  gestoppt, kommt der Text zurück ins Textfeld.
- **Gruppierte Schritte:** Was er zwischen den Aktionen denkt („Kurz nachgedacht“), steht in der Gruppe der Aktionen; am Ende
  klappt die Gruppe zu einer Zeile zusammen, die sich mit einem Klick öffnet. Oben zeigt der Status, wie lange er schon
  arbeitet („Arbeitet · lokal · 1:12“).
- **Berechtigungen:** Neben **Erlauben** und **Ablehnen** lehnt das Feld „Oder sag ihm, was er stattdessen tun soll, und drück Enter…“ die Aktion ab und gibt die Anweisung an
  den Agenten weiter; unter der Aktion steht „Du hast gebeten: „…““. **Immer in dieser Unterhaltung** fragt in dieser
  Unterhaltung nicht mehr nach diesem Aktionstyp, **Immer erlauben** in keiner mehr (nicht angeboten bei
  Schwerwiegendem und bei verbundenen Konten; Löschen per Befehl, Git-Änderungen, die sich nicht rückgängig machen
  lassen, geplante Aufgaben und Systemordner werden nur in der Unterhaltung gemerkt). Antwortest du nicht rechtzeitig,
  steht unter der Aktion „Keine Antwort rechtzeitig: Es wurde nicht ausgeführt…“.
- **Plan:** Nach **Plan ausführen** zeigt der Chat die Markierung „Du hast den Plan freigegeben: Er wird Schritt für Schritt ausgeführt“.
- **Computersteuerung:** Während er Maus und Tastatur benutzt, gibt es oben auf dem Bildschirm einen Hinweis mit
  **Pausieren** (der Agent wartet, und der Benutzer kann die Maus benutzen; danach **Weiter**) und **Stoppen**. Will der
  Agent dort klicken, wo der Hinweis ist, weicht dieser aus. Den Mauszeiger in die linke obere Ecke zu bewegen stoppt
  ihn ebenfalls.
- **Hinweise außerhalb des Fensters:** Wartet er auf eine Berechtigung oder Antwort, während Jayth im Hintergrund ist,
  blinkt das Taskleistensymbol und ein Hinweis erscheint; endet eine Aufgabe von mehr als 15 Sekunden, während der
  Benutzer etwas anderes ansieht, gibt es ebenfalls einen Hinweis (ein Klick darauf öffnet diese Unterhaltung).

## Gedächtnis der Unterhaltung (Kontext)

Neben dem Mikrofon im Nachrichtenfeld zeigt ein Ring, wie viel vom Gedächtnis des Modells die Unterhaltung belegt: in der
Akzentfarbe, solange Platz ist, ab 70 % bernsteinfarben (mit Prozentzahl) und ab 85 % rot. Bei 70 % kürzt Jayth alte
Ausgaben der Werkzeuge (der Anfang bleibt; die letzten drei bleiben ganz). Reicht das nicht, fasst das Modell bei 85 % das
Ältere zusammen: alles vor der letzten Nachricht des Benutzers oder, bei einer einzigen sehr langen Aufgabe, ihre ersten
Schritte (die letzten bleiben, wie sie sind). Die Länge der Zusammenfassung richtet sich nach dem Gedächtnis des Modells.
Ein Klick auf den Ring zeigt die Belegung, was Jayth tun wird, **Jetzt zusammenfassen** und **Neue Unterhaltung beginnen**. Der Hinweis der
Zusammenfassung hat **Zusammenfassung anzeigen**. Auf Computern ohne Grafikkarte kann das Zusammenfassen einige Minuten dauern.

## Aktionen bei deinen Nachrichten

Wenn du mit der Maus über eine deiner Nachrichten fährst: **Nachricht kopieren**, **Bearbeiten und erneut senden** (wird
direkt in der Nachricht bearbeitet; Strg+Eingabetaste sendet, Esc bricht ab), **Ab hier erneut versuchen** und **⋯
Weitere Aktionen**: **Zu diesem Punkt zurück** (entfernt diese Nachricht und alles danach und lässt dir den Text im
Feld) und **Neue Unterhaltung ab hier** (kopiert die Unterhaltung bis zu diesem Punkt; das Original bleibt unverändert).
Hat der Agent nach dieser Nachricht Dateien geändert, fragt Jayth, ob es **Diese Änderungen rückgängig machen** oder
**Dateien behalten** soll. Zu einer Nachricht, die schon in der Zusammenfassung einer sehr langen Unterhaltung steckt,
kann man nicht zurückkehren. Man muss warten, bis der Agent fertig ist (oder ihn stoppen).

## Unterhaltungen

- Sie werden automatisch im Verlauf gespeichert. **In deinen Unterhaltungen suchen** (Strg+K) durchsucht Titel und
  Nachrichten.
- **In dieser Unterhaltung suchen** (Strg+F) hebt das Gesuchte hervor und springt von Treffer zu Treffer; in Jayth Code
  wird die geöffnete Datei durchsucht.
- Den Titel vergibt das Modell nach der ersten Antwort; ändern lässt er sich mit **Umbenennen**.
- **Temporärer Chat** (Schaltfläche **Temporär** in der oberen Leiste): wird nicht im Verlauf gespeichert und nutzt
  oder ändert das Gedächtnis nicht.
- Fehler im Chat (z. B. „Ich kann mich nicht mit dem Modell … verbinden“) bieten **Erneut versuchen** und **Diesen
  Hinweis entfernen**.
- Alle als Markdown exportieren oder löschen: **Einstellungen › Daten und Datenschutz**.
- Wird eine Unterhaltung sehr lang, fasst Jayth den älteren Teil zusammen, damit das Modell ihn nicht vergisst.

## Jayth Code (Projekte)

- Du gelangst dorthin mit **Code** in der Seitenleiste (Strg+2; Strg+1 führt zurück zu Chat). **Neues Projekt** oder
  **Ordner öffnen…**. Die Projekte erscheinen im Abschnitt **Projekte** der Seitenleiste, jedes mit seinen
  Unterhaltungen (Rechtsklick: **Projekt bearbeiten…** für Name, Ordner und die **Anweisungen des Projekts**; **Aus der
  Liste entfernen**).
- **Datei-Explorer** (Strg+B): Symbole nach Dateityp; Dateien, die der Agent geändert hat, tragen einen grünen Punkt.
  Rechtsklick: Öffnen, Mit Standard-App öffnen, Neue Datei…, Neuer Ordner…, Umbenennen, Pfad kopieren, Relativen Pfad
  kopieren, In den Papierkorb verschieben. **Zu einer Datei wechseln…** mit Strg+P.
- **Editor:** Tabs (Strg+S speichert, Strg+W schließt). Markdown, HTML, SVG und CSV öffnen sich in der **Vorschau**;
  zum Bearbeiten wechselst du zu **Code**. Word, Excel, PowerPoint und PDF werden schreibgeschützt angezeigt, Bilder
  mit Zoom, Audio und Video (MP4, MOV, MKV, WebM, MP3, WAV, M4A, FLAC, OGG…) mit ihrem Player (erst nach Klick auf
  Abspielen ist etwas zu hören; Leertaste, ←/→ springt 5 s und M schaltet stumm). Jede Datei wird mit ihrer bisherigen
  Kodierung und ihren Zeilenenden gespeichert. **Mit Standard-App öffnen** öffnet die Datei mit der App des Systems.
  **Zeilen umbrechen** (Alt+Z) für lange Zeilen.
- **Automatisches Speichern (Autospeichern):** Standardmäßig wird nach 1 Sekunde ohne Tippen gespeichert. Ändern lässt
  es sich unter **Einstellungen › Allgemein › Editor von Jayth Code** (auch beim Wechsel des Tabs oder Fensters, oder
  aus: dann mit Strg+S speichern). Ein Tab mit „●“ hat ungespeicherte Änderungen; mit „⚠“ konnte er nicht gespeichert
  werden (der Grund erscheint, wenn du mit der Maus darüberfährst).
- **Änderungen im Projekt:** Nutzt der Ordner Git, zeigt die Schaltfläche für nicht gespeicherte Änderungen, welche
  Dateien sich geändert haben und wie; mit einem Satz und **Version speichern** werden sie in Git gespeichert, auf
  deinem Computer (nichts wird hochgeladen).
- **Terminal** (Strg+`): das des Systems (PowerShell unter Windows, zsh/bash unter macOS und Linux), im Projektordner;
  ↑ ↓ blättert durch den Verlauf. Für Befehle, nicht für interaktive Programme.
- **Agent-Bereich** (Strg+L): der Chat des Projekts; der Agent arbeitet im Projektordner und liest die Regeln aus
  AGENTS.md, JAYTH.md oder CLAUDE.md, falls vorhanden.
- **Anordnung der Bereiche** (obere Leiste): Bereiche ein- oder ausblenden, Agent links oder rechts, Terminal unter
  oder rechts neben dem Editor und **Fokusmodus (nur Editor)** (Strg+Umschalt+M). Die Trennlinien lassen sich ziehen;
  ein Doppelklick auf eine klappt den Bereich daneben ein. Alles wird gespeichert.

## Jayth-Browser

Die Weltkugel-Schaltfläche in der oberen Leiste. Der Nutzer kann darin surfen oder den Agenten bitten, eine Website zu
nutzen (innerhalb einer Seite suchen, Formulare ausfüllen, Seiten mit JavaScript). Der Agent bedient ihn sichtbar, mit
seinem eigenen Mauszeiger und einem Leuchten an den Rändern, solange er die Kontrolle hat; der Nutzer kann jederzeit
eingreifen. Passwörter gibt immer der Nutzer selbst ein, und der Agent bittet um Bestätigung, bevor er etwas kauft,
bezahlt, veröffentlicht oder persönliche Daten sendet.

In seiner Leiste: Zurück, Vorwärts, Neu laden (oder Stoppen, während die Seite lädt), die Adresse (oder ein
Suchbegriff), **Auf der Seite suchen** (Strg+F), die Seite im Browser des Systems öffnen und ein Menü mit
**Vergrößern** und **Verkleinern** (Strg++ und Strg+-), **Adresse kopieren**, **Seite als PDF speichern** (Strg+P;
landet in Downloads) und **Browserdaten löschen** (Cookies, Anmeldungen und Cache). Die rechte Maustaste bietet das
Übliche für Links, Bilder und Text. Seiten werden in der Sprache der Oberfläche angefordert. Beim Öffnen des
Browsers werden die anderen Bereiche schmaler, beim Schließen erhalten sie ihre Breite zurück.

## Canvas

Für Webseiten, lange Dokumente, SVG-Diagramme oder Programme, die der Nutzer sehen will: Der Agent zeigt sie in
einem Bereich neben dem Chat («Im Canvas ansehen»), mit Vorschau und Code. Jede Änderung ist eine neue Version (v1 von n).

- **Bearbeiten** (der Stift): Du änderst den Inhalt selbst, mit Syntaxfarben und der Vorschau darunter, während du
  schreibst. **Version speichern** (Strg+S) speichert ihn als neue, als deine markierte Version; **Verwerfen** lässt
  alles, wie es war. Der Agent erfährt von deiner Änderung mit deiner nächsten Nachricht und geht von deiner Version aus.
- **Um eine Änderung bitten** (die Sprechblase): Markiere einen Teil des Canvas und klicke auf die Schaltfläche; der
  Chat ist mit diesem Ausschnitt vorbereitet, damit du schreibst, was geändert werden soll.
- **Änderungen ansehen** (unter «⋯»): was sich gegenüber der vorherigen Version geändert hat, Hinzugefügtes grün,
  Entferntes rot. Unter «⋯» gibt es auch Kopieren, Speichern unter… und Im Browser öffnen.
- **Webseiten:** Über der Seite wählst du die Breite (Flexibel, Handy, Tablet oder Desktop), den Zoom und Neu laden.
  **Konsole** zeigt die Fehler und Meldungen ihres JavaScripts; bei Fehlern bringt **Beheben lassen** sie in den Chat.
  Der Agent erhält sie auch, wenn er die Seite zeigt oder ändert.
  Will sich die Seite mit einer anderen Website im Internet verbinden, blockiert der Canvas das und fragt dich vorher.
- **Vergrößern** (neben dem X): Der Canvas füllt das ganze Fenster; mit Esc kommt er wieder neben den Chat.
- **Exportieren als** (unter «⋯»): ein Dokument als PDF, Word, HTML oder PNG-Bild; eine Webseite als PDF oder Bild;
  eine Zeichnung als PNG, PDF oder HTML; Code als PDF oder HTML. **Im Projekt speichern** kopiert die angezeigte
  Version mit dem Namen des Inhalts in den Arbeitsordner (ohne eine Datei zu ersetzen).
- **Dokumente im Canvas:** Wenn der Agent eine Word-, Excel-, PowerPoint- oder PDF-Datei erstellt, hat ihre Karte im
  Chat **Ansehen**, das sie schreibgeschützt im Canvas öffnet (ebenso Bilder, CSV-Tabellen und geänderte Dateien, die
  du in der Änderungskarte anklickst, sowie Audio und Video mit ihrem Player). Ändert sich die Datei, zeigt der Canvas
  die neue Fassung. Unter «⋯»: Mit
  Standard-App öffnen, Im Ordner anzeigen und Pfad kopieren; für Korrekturen gibt **Um eine Änderung bitten**
  dem Agenten Namen und Pfad.
- **Kopie herunterladen…** speichert eine Kopie der Datei, wo du willst (beginnend in Downloads): auf der
  Dokumentkarte, bei jeder Datei der Änderungskarte, in der Bildansicht und unter «⋯» im Canvas. Im Chat bekommen auch
  die Markdown-, CSV-, HTML-, SVG- und Textdateien, die der Agent erstellt, ihre eigene Karte.
- Der Pfeil neben dem Titel listet alles auf, was in der Unterhaltung gezeigt wurde, und die Canvas-Schaltfläche in
  der oberen Leiste (sie erscheint, wenn die Unterhaltung etwas im Canvas hat) öffnet und schließt ihn.
- Der Agent ändert einen Teil, ohne alles neu zu senden (edit_canvas), und liest die aktuelle Version, auch deine
  (read_canvas).

## Bilder

Der Agent kann neue Bilder (Fotos, Illustrationen, Logos, Symbole, Hintergründe, Titelbilder) direkt auf dem Computer
erstellen: wenn du ihn darum bittest oder wenn eine Aufgabe sie braucht (eine Website, eine Präsentation oder ein
Dokument bebildern). Er kann auch ein vorhandenes Bild bearbeiten (mit FLUX.2 [klein]). Während er es erstellt, siehst
du den aktuellen Schritt, die verbleibende Zeit und eine Vorschau; danach erscheint es groß im Chat mit **Öffnen** und
**Im Ordner anzeigen**. Es wird im Ordner „Bilder“ des Arbeitsordners (oder des Projekts) gespeichert oder in dem
Ordner, der in den Einstellungen gewählt ist.

- Es funktioniert ohne Internet und ohne externe Dienste, mit stable-diffusion.cpp (MIT) und einem Bildmodell mit
  freier Lizenz (Apache-2.0 oder MIT): **FLUX.2 [klein] 4B** (vielseitig und mit Text im Bild, die Empfehlung mit
  Grafikkarte), **Z-Image Turbo** (realistischer, besser mit Grafikkarte) oder **Segmind Vega RT** (das schnellste
  ohne Grafikkarte, in 4 Schritten, mit weniger Details). Bei „Automatisch“ wählt Jayth passend zum Computer.
  Ohne Grafikkarte braucht FLUX.2 etwa 11 Minuten pro Bild (gemessen auf einem Laptop mit einem i5 mit 4 Kernen).
- Beim ersten Mal muss es installiert werden (etwa 5 GB, nur einmal): mit **Installieren** auf der Karte, die im Chat
  erscheint, wenn der Agent es braucht (danach **Weiter**), oder unter **Einstellungen › Bilder**. Der Fortschritt ist
  sichtbar, der Vorgang lässt sich abbrechen und wird fortgesetzt, wenn er unterbrochen wird. **Entfernen** löscht
  seine Dateien.
- Zeit: mit Grafikkarte weniger als eine Minute pro Bild, ohne mehrere Minuten (deshalb werden Bilder ohne Grafikkarte
  mit 512 px erstellt). Ändern lässt sich das unter Einstellungen › Bilder › „Bildgröße“.
- Es wird nur genutzt, wenn das aktive Textmodell nicht selbst Bilder erstellen kann (derzeit kann das keines der
  Modelle, die mit llama.cpp laufen). Abschalten lässt es sich mit „Dem Agenten erlauben, Bilder zu erstellen“.
- Jedes Bild ist eine Schreibaktion: Je nach Berechtigungsmodus wird es vor dem Erstellen freigegeben, und es lässt sich
  rückgängig machen.
- Für Datendiagramme nutzt der Agent Python, für Diagramme SVG im Canvas.

## Videos

Der Agent schneidet MP4-Videos direkt auf dem Computer zusammen, ohne dass du etwas installieren musst: Szene für
Szene, jede mit einem Bild (oder einem farbigen Hintergrund), einem Titel, einem Text unten und ihrer Sprecherstimme,
dazu Hintergrundmusik, die beim Sprechen von selbst leiser wird. Er fügt zusammen, was er einzeln erstellt (Bilder,
Stimme und Musik), oder deine eigenen Dateien (Fotos, Screenshots, Logos, Audios). Bitte ihn zum Beispiel so darum:
„mach mir ein Hochformatvideo für TikTok über meine Bäckerei, mit drei Szenen, Stimme und Musik“.

- Formate: 16:9 (YouTube, Präsentationen), 9:16 (Reels, TikTok, Shorts) oder 1:1. Bilder mit anderem
  Seitenverhältnis werden vollständig auf einem abgedunkelten Hintergrund gezeigt. Videos entstehen in 1080p, auf Wunsch
  auch in 720p oder 4k.
- Jede Szene dauert so lange, wie gesprochen wird; was erzählt wird, erscheint unten auch als Untertitel, Satz für Satz.
  Zwischen den Szenen gibt es eine Überblendung, und die Bilder bewegen sich langsam (heran, weg oder zur Seite).
- Es dauert etwa so lange wie das Video, plus die Zeit für die Stimme. Es wird im Ordner „videos“ des Arbeitsordners
  gespeichert und lässt sich aus dem Chat oder dem Datei-Explorer öffnen.

## Audio und Video transkribieren

Der Agent wandelt jede Aufnahme und jedes Video in Text um (Besprechungen, Vorlesungen, Interviews, Sprachnotizen), auch
stundenlange: „Transkribiere diese Besprechung und liste die Aufgaben auf“. Er speichert den Text mit der Zeit jedes
Absatzes in „transcripciones“ und auf Wunsch die Untertitel (`.srt`). Alles geschieht auf dem Computer, mit derselben
Spracherkennung wie beim Diktat; mit einer NVIDIA-Karte geht es um ein Vielfaches schneller.

## Viele Dokumente prüfen
Um dieselben Angaben aus vielen Dateien zu holen (Verträge, Rechnungen, Lebensläufe, Berichte…; Word, Excel, PDF, auch
gescannte, Bilder und Text): „Prüfe die Verträge in diesem Ordner und erstelle ein Excel mit Vertragspartner, Enddatum…“.
- Jayth liest die Dokumente **eines nach dem anderen**, jedes für sich: Das klappt mit 5 wie mit 500 und mit kleinen Modellen.
- Es entsteht ein Excel (oder CSV) mit einer Zeile pro Dokument, ein Blatt **Zitate** mit dem genauen Satz, aus dem jede
  Angabe stammt, und auf Wunsch eigene Blätter (Ablauf zwischen zwei Daten, Beträge über einer Summe…).
- Enthält jedes Dokument **mehrere Positionen** (die Produkte einer Bestellung, die Posten einer Rechnung), kommen sie in ein eigenes
  Blatt, eine pro Zeile, mit den Namen aus deiner Preis- oder Produktliste, wenn du sie angibst. Was dort fehlt, wird markiert.
- Bei Bestellungen zeigt die Spalte **Gültig**, welche nicht zählen, weil eine andere Nachricht sie korrigiert, wiederholt oder storniert.
- Jayth prüft, ob jedes Zitat, Datum und jede Zahl wirklich im Dokument steht, und rechnet Fristen selbst aus. Was nicht
  stimmt, steht in der Spalte **Zu prüfen**: Sieh im Original nach. Das ersetzt keine Fachperson.
- Außerdem vergleicht er sie miteinander: Fehlt einem Dokument etwas, das fast alle anderen haben, oder passt eine Zahl
  nicht zu den übrigen (bei Scans oft eine falsch gelesene Null), wird das markiert.
- Gewünschte Listen („Sag mir, welche zwischen Januar und März auslaufen“) zieht Jayth aus der Tabelle, nicht das Modell.
  Nennt die Antwort etwas, das nicht in den Dokumenten steht, oder fehlt eines, lässt er sie korrigieren.
- Bei einer Unterbrechung (Computer aus, Stoppen gedrückt) geht es bei derselben Bitte **an der gleichen Stelle weiter**.
- Es dauert: ohne Grafikkarte ein bis drei Minuten pro Dokument mit wenigen Seiten. Es kann über Nacht laufen: Solange Jayth
  arbeitet, geht der Computer nicht von selbst in den Ruhezustand (beim Zuklappen schon); am besten am Netzteil.

## Rechnen mit Tabellen
„Sag mir anhand dieser Bestellungen, der Preisliste und des Bestands, wie viel ich jedem Kunden berechne und was ich einkaufen muss.“
Der Agent summiert, gruppiert und verknüpft mehrere Excel-, CSV- oder LibreOffice-Dateien; jedes Ergebnis kommt in ein Blatt eines neuen Excel.
- Gerechnet wird von **Jayth**, direkt aus den Dateien: Das Modell sagt nur, was berechnet werden soll. Es schreibt keine Zahlen ab,
  lässt also keine Zeilen aus und verändert keine Werte. Excel oder Python sind nicht nötig.
- Steht etwas in der einen Tabelle, aber nicht in der anderen (ein Produkt ohne Preis, eine Zutat, die im Bestand fehlt), sagt er es.
- Deine Dateien bleiben unverändert: Das Ergebnis kommt in eine neue. „Tomate“ und „tomate“ oder „Pérez“ und „Perez“ zählen als dasselbe.
- Steht in einer Bestellung „Brote“ und in deiner Liste „Brot“, wird beides trotzdem zugeordnet, und du erfährst, welche Namen gleichgesetzt wurden.
- Auch für den Papierkram: mit **Rechnungen und Zahlungen**, was noch offen ist, wie viel du jedem Lieferanten schuldest und was
  fällig wird; mit **Angeboten mehrerer Lieferanten**, der Preis pro Stück und das günstigste; in deinen eigenen Angeboten der
  Rabatt und die Summe. Doppelte Rechnungen und solche, die nicht aufgehen, meldet er.
- Möchtest du später noch ein Blatt, kommt es in dieselbe Excel-Datei. Eine deiner Dateien überschreibt er nie: Er nimmt einen anderen Namen.

## Wissen

Unter **Einstellungen › Wissen** wählst du Ordner (Notizen, Dokumente, Projekte), und der Agent durchsucht sie nach
Bedeutung, nicht nur nach exakten Wörtern („Was hat die Reparatur vom Wagen gekostet?“ findet die Notiz zur Rechnung
fürs Auto), ohne sie ganz lesen zu müssen: ideal für lokale Modelle, die nur wenig Gedächtnis der Unterhaltung haben.
Dafür nutzt er eine kleine Suche, die auf dem Computer läuft (Qwen3-Embedding 0.6B, 640 MB, einmaliger Download) und
Deutsch, Spanisch, Englisch, Portugiesisch und viele weitere Sprachen versteht. Unterstützt werden Text, Code, Markdown,
Word, Excel, PowerPoint, PDF (auch gescannte), LibreOffice, EPUB und RTF.

- **Suche nach Bedeutung:** **Installieren** (einmalig).
- **Wissensordner:** **Ordner hinzufügen…** und **Entfernen**.
- **Index:** wie viele Dateien und Fragmente er enthält und wann er aktualisiert wurde; **Index aktualisieren** (liest
  nur Neues oder Geändertes erneut) und „Index beim Öffnen von Jayth aktualisieren“.
- Liegt ein Ordner auf einem nicht verbundenen Laufwerk, bleibt das bereits Gelesene erhalten, bis du es wieder
  anschließt.
- Der Agent nutzt es nur, wenn es nötig ist (z. B. „laut meinen Notizen…“), und nennt, aus welcher Datei jede Angabe
  stammt.

## Computersteuerung und andere Programme

Der Agent kann Programme und Dateien öffnen, die Schaltflächen und Felder jedes Fensters lesen (Barrierefreiheit des
Systems), klicken, ziehen, tippen, Tastenkürzel drücken, Fenster verwalten, die Zwischenablage nutzen und Screenshots
vom Bildschirm oder von einem Fenster machen; bei mehreren Bildschirmen von dem, der gebraucht wird. Während er steuert,
siehst du ein Leuchten an den Bildschirmrändern und seinen Mauszeiger. Ein- oder ausschalten lässt es sich unter
**Einstellungen › Werkzeuge › Computersteuerung erlauben**. Unter macOS braucht Jayth die Berechtigungen
**Bildschirmaufnahme** und **Bedienungshilfen** (Systemeinstellungen › Datenschutz & Sicherheit). Unter Linux mit X11
funktioniert es ohne Weiteres (zum Auflisten von Fenstern wird `wmctrl` oder `xdotool` benötigt). Unter Wayland nutzt
die Bildschirmaufnahme `grim`, `gnome-screenshot` oder `spectacle`, Maus und Tastatur `dotool` oder `ydotool`; Fenster
lassen sich unter Sway, Hyprland und KDE (mit `kdotool`) steuern, nicht unter GNOME. Schaltflächen über die
Bedienungshilfen lesen und drücken funktioniert in beiden gleich; fehlt etwas, sagt Jayth, was zu installieren ist.

## Modelle

- **Modelle** (Profilmenü oder Einstellungen › Modelle › Modelle verwalten…): Liste der installierten Modelle mit Typ,
  Variante und Größe. **Dieses verwenden**, **Modell hinzufügen…**, **Finden…** (wenn du die Datei verschoben hast),
  **In einem Ordner suchen…**, **Ordner öffnen**, **Aus der Liste entfernen** und **Dateien löschen…**.
- **Modell hinzufügen** (Assistent): ein Katalog offener Modelle von Hugging Face, markiert danach, ob sie auf den
  Computer passen (Agent = nutzt Werkzeuge; Vision = versteht Bilder; Denkt nach = überlegt vor der Antwort) und, sobald du etwas ins Suchfeld eingibst, die Modelle aller Autoren, ein von
  Hand eingegebenes Repository (nutzer/Modell-GGUF), eine eigene .gguf-Datei oder ein Ordner mit dem Originalmodell
  (config.json + .safetensors), das Jayth auf dem Computer in GGUF umwandelt. Du wählst die Quantisierung (die
  empfohlene ist markiert) und, falls vorhanden, „Bilder sehen lassen“ (Vision), damit das Modell Bilder und Screenshots
  sieht.
- **Kostenlose Cloud-KI** (Einrichtungsassistent, ideal auf Computern ohne Grafikkarte): die erste Option unter „Wähle das Modell“. Man wählt den Dienst (Gemini von Google oder Groq), **Schlüsselseite öffnen**, erstellt den kostenlosen Schlüssel, fügt ihn ein und **Testen**: Jayth wählt ein schnelles Modell, prüft, ob es antwortet, und speichert es als Dienst unter **API-Modelle…** (den Schlüssel verschlüsselt). Auf einem Computer ohne beschleunigende Grafikkarte (oder einem Mac mit Apple-Chip und weniger als 16 GB) empfiehlt der Assistent sie und wählt sie vor. Die Aktionen laufen weiter auf dem Computer mit denselben Berechtigungen; kostenlose Tarife haben Tageslimits und dürfen das Gesendete zur Verbesserung ihrer Produkte nutzen, daher ist für private Daten ein lokales Modell besser.
- **API-Modelle…**: OpenAI, Claude, Gemini, Ollama, LM Studio, Magnitude oder ein anderer OpenAI-kompatibler Server (auch ein
  eigener mit llama.cpp, vLLM oder SGLang, in deinem Netzwerk oder über Tailscale: Jayth behandelt ihn als eigenen
  Server, ohne Schlüssel). Auch unter
  **Einstellungen › Modelle › Anbieter** (URL, Modellname und Schlüssel). Bei einem API-Modell fragt Jayth den
  Dienst, wie viel Kontext und Ausgabe das Modell zulässt, und nutzt diese Werte (die Unterhaltung bis zu 200.000 Tokens
  pro Schritt, um die Kosten im Rahmen zu halten; änderbar unter Einstellungen › Modelle), passt sich von selbst an,
  wenn der Dienst einen Parameter ablehnt, und bietet dem Agenten **Helfer**: Teilaufgaben, die weitere Kopien des
  Modells erledigen, mehrere gleichzeitig, und von denen nur der Bericht zurückkommt. Der Agent legt fest, was jeder
  Helfer tun darf (nur lesen und suchen, auch Dateien in bestimmten Ordnern ändern oder zusätzlich Befehle ausführen),
  und steht dafür ein: Was der Helfer tut, ist im Chat zu sehen, lässt sich rückgängig machen, und braucht er eine
  Freigabe des Nutzers, wird sie ihm verweigert und der Agent erledigt es selbst. Der Auftrag bittet den Nutzer so um
  Erlaubnis, wie es die entsprechende Aktion täte. Derselbe Dialog zeigt den **Verbrauch** jedes gespeicherten Dienstes:
  Anfragen, Tokens und ungefähre Kosten von heute, der letzten 30 Tage und insgesamt, pro Modell; die Limits des Kontos
  laut der letzten Antwort des Dienstes; das Guthaben, falls der Dienst es angibt (OpenRouter, DeepSeek); und er weist
  auf neue oder eingestellte Modelle hin. **Offizieller Verbrauch** öffnet die Seite des Dienstes mit der tatsächlichen
  Zahl und dem Tarif (Jayth zählt nur, was von diesem Computer gesendet wurde), und mit **Preis eines Modells…** gibst
  du den Preis eines Modells ein, das Jayth nicht kennt. Im Chat endet jeder Durchgang mit einem API-Modell mit der
  Angabe, wie viele Tokens er verbraucht hat und was das ungefähr kostet. Diese Dienste denken nach, ohne es zu zeigen,
  und liefern jede Aktion auf einmal; der Chat kann daher eine Weile melden, dass der Dienst die Antwort vorbereitet.
  Bleibt eine Anfrage hängen, bricht Jayth sie ab und bittet das Modell fortzufahren.
- **Passend zu jedem Modell:** Schritte, Länge der Antworten, Textmenge pro Aktion, gemerkte Bilder und wie viele Dateien
  gleichzeitig gelesen werden, richten sich nach dem verwendeten Modell: Ein fähigeres arbeitet in größerem Umfang, ohne
  dass du etwas einstellst. Trägst du unter Einstellungen selbst einen Wert ein, gilt deiner.
- **Modell starten oder stoppen:** Modell-Chip › **Engine** oder die Schaltfläche **Modell starten** im Hinweis.
  Gestartet belegt es Speicher und antwortet sofort; gestoppt gibt es den Speicher frei.
- Downloads zeigen Prozent, Geschwindigkeit und Restzeit, werden fortgesetzt, wenn sie abbrechen, und mit SHA-256
  geprüft.
- Erscheint eine neue Version eines deiner Modelle, gibt Jayth Bescheid (abschalten unter Einstellungen › Updates).

## Welchen Computer brauche ich?

Wie schnell der Agent ist, hängt vom Computer ab: Das Modell liest (Nachricht, Anweisungen, Dateien) und schreibt mit
dem Prozessor oder der Grafikkarte. **Minimum:** 4-Kern-Prozessor (2018 oder neuer), 8 GB RAM (16 empfohlen), etwa
10 GB frei und kleine Modelle wie Gemma 4 E4B; ohne Grafikkarte liest es etwa 22 Token/s und schreibt etwa 5 (gemessen
auf einem i5-8250U), und die erste Antwort jeder Unterhaltung kann einige Minuten dauern. **Empfohlen:** 16 GB oder
mehr und eine Grafikkarte mit 8 GB (NVIDIA, AMD oder Intel Arc) oder ein Mac mit Apple-Chip und 16 GB, für mittlere
Modelle (8–14 B), mehrfach schneller. **Ideal:** Grafikkarte mit 16–24 GB oder Mac mit 32 GB oder mehr, für große
Modelle (27–32 B), die besten als Agenten. **Ohne Grenzen:** Workstations oder Server mit viel RAM (von 256 GB bis
über 1 TB) und mehreren Grafikkarten, ein Mac Studio mit 192–512 GB oder mehrere Computer zusammen, für riesige
Modelle (Qwen3.5 397B, GLM-5, DeepSeek V4 oder Kimi K3, das schon mit 1 Bit ab 466 GB belegt): Jayth verteilt das
Modell auf Grafikkarten und RAM und mit **Große Rechner und mehrere Computer** (Einstellungen › Leistung) auch auf
mehrere Computer im Netzwerk. Ohne leistungsstarken Computer ist ein API-Modell (Claude, Gemini,
OpenRouter) auf jedem Computer schnell, gegen Bezahlung des Dienstes. Wenn es langsam ist: ein kleineres Modell,
**Für diesen Computer optimieren** oder ein API-Modell.

## Engine und Leistung

Jayth lädt die offizielle llama.cpp-Version herunter, die zum Computer passt: Metal auf Macs mit Apple Silicon, CUDA für
NVIDIA, Vulkan für AMD oder Intel Arc, oder CPU. Unter **Einstellungen › Leistung**: **Engine wechseln oder
aktualisieren…**, **Beim Starten des Modells vorwärmen**, **Gedächtnis der Unterhaltung (Kontext)** (standardmäßig
**Automatisch**: der gesamte Kontext, den das Modell ab Werk unterstützt, verringert, wenn sein Speicher nicht auf den
Computer passt; mit **Kontext komprimiert** passt doppelt so viel oder mehr hinein; auf
automatisch komprimiert Jayth nur, wenn der ganze Kontext nicht passt), **Modell stoppen nach Inaktivität
von**, und in den
**Engine-Einstellungen**: CPU-Threads, Threads beim Lesen (automatisch: ohne Grafikkarte liest es mit allen Threads des Prozessors), Layer auf der GPU (automatisch verteilt das Modell auf GPU und RAM), Batch-Größe,
Kontext komprimiert, Flash attention, Beschleunigung beim Schreiben, mmap, im RAM halten und der lokale Port. Änderungen
an der Engine werden beim Neustart des Modells wirksam (**Modell neu starten**). Das Log der Engine steht unter
**Einstellungen › Modell-Log**.

- **Beschleunigung mit Grafikkarte:** Jayth erkennt die Grafikkarte des Computers und wählt selbst die passende Engine:
  CUDA für NVIDIA (Version 13 oder 12 je nach Treiber und Alter der Karte), Vulkan für dedizierte AMD- und
  Intel-Arc-Karten, Metal auf Macs mit Apple Silicon oder den Prozessor, wenn keine Karte hilft (integrierte Grafik ist
  meist langsamer als er). Die Engine verteilt das Modell selbst auf Karte und RAM. Hat der Computer später eine Karte,
  die die Engine nicht nutzt, bietet Jayth an, die beschleunigte Engine mit einem Klick zu installieren (abschaltbar mit
  „Beschleunigte Engine vorschlagen“). Scheitert die Karte beim Laden eines Modells (zum Beispiel, weil der Speicher
  nicht reicht), startet Jayth es auf dem Prozessor und gibt Bescheid. Auf dieser Seite steht, was das Modell
  beschleunigt und wie viele Layer auf der Karte liegen. „Engine wechseln oder aktualisieren…“ erlaubt, sie von Hand zu
  wählen und auf die neueste Version zu aktualisieren.
- **Für diesen Computer optimieren** (Einstellungen › Leistung): Statt zu schätzen, misst Jayth tatsächlich mit dem
  aktiven Modell (ein paar Minuten, währenddessen ist das Modell gestoppt): Es testet Threads und Flash attention mit
  llama-bench sowie die „Beschleunigung beim Schreiben“ (spekulatives Decoding: **MTP** für Modelle, die solche Layer
  mitbringen, wie Qwen 3.5 und 3.8, und **N-Gramme**, das das Umschreiben von Code oder Text beschleunigt) und übernimmt
  das Schnellste. Darunter steht das Ergebnis („liest … tok/s · schreibt … tok/s“). „Beschleunigung beim Schreiben“
  lässt sich in den Engine-Einstellungen auch von Hand wählen.
- **Das Modell mit deinen anderen Computern teilen** (Einstellungen › Leistung): Das Modell eines leistungsstarken
  Computers lässt sich von einem anderen Jayth oder jedem OpenAI-kompatiblen Programm in deinem Netzwerk nutzen.
  **Adresse kopieren** und **Schlüssel kopieren** liefern, was auf dem anderen Computer unter Einstellungen › Modelle ›
  Anbieter einzutragen ist. Der Schlüssel wird immer verlangt, und das Teilen endet, wenn du Jayth schließt oder das
  Modell stoppst. Es bedient mehrere Personen gleichzeitig, so viele, wie in den Kontext des Modells passen (bis zu 8;
  die Zahl steht bei derselben Option); die Geschwindigkeit des Computers teilt sich auf alle auf, die gerade fragen.
- **Speicher:** Beim Starten des Modells warnt Jayth, wenn es nicht auf den Computer passt (es wird sehr langsam, und
  eine kleinere Variante ist ratsam) oder wenn gerade andere Programme den Speicher belegen. Der Speicher, den llama.cpp
  für frühere Unterhaltungen vorhält, passt sich von selbst an das an, was übrig ist, damit er dem Modell nichts
  wegnimmt.

## Einstellungen

Du öffnest sie über das Profilmenü (**Einstellungen**). Änderungen werden automatisch gespeichert. Jede Option zeigt nur ihren Namen: Die Erklärung erscheint, wenn du mit der Maus über das **?** daneben fährst, und ein Klick darauf klappt sie darunter auf. Oben findet „Einstellung suchen“ jede Option über ihren Namen oder ihre Erklärung (und klappt die passenden Erklärungen auf). Seiten und Optionen
(mit ihrem genauen Namen):
- **Allgemein:** „Sprache der Oberfläche“, „Design“, „Textgröße“, „Animationen (Einblenden von Nachrichten,
  Seitenleiste, Hinweise)“, „Titelleiste ins Fenster integriert“ (nur Windows).
  - **Editor von Jayth Code:** „Dateien automatisch speichern“.
  - **Start und Fenster:** Jayth beim Systemstart öffnen (minimiert im Infobereich), „Modell beim Öffnen von Jayth
    starten“, „Beim Schließen des Fensters im Infobereich weiterlaufen“, „Benachrichtige mich, wenn der Agent meine
    Freigabe braucht“, „Tastenkürzel für das Schnellfenster“.
- **Personalisierung:** „Wie möchtest du genannt werden?“, „Was sollte Jayth über dich wissen?“, „Wie soll geantwortet
  werden?“, „Sprache der Antworten“, „Zusätzliche Anweisungen für den Agenten“.
  - **Gedächtnis:** „Gedächtnis nutzen (Dinge über Unterhaltungen hinweg merken)“, die Liste der Erinnerungen
    (hinzufügen, bearbeiten oder löschen) und **Gesamtes Gedächtnis löschen**.
- **Stimme:** „Stimme zum Vorlesen“: Automatisch (die beste auf dem Computer für flüssiges Vorlesen: Kann das Textmodell
  auch sprechen, dieses; sonst das Stimmmodell, wenn es heruntergeladen ist —ohne Grafikkarte die natürlichen Stimmen,
  die schneller sind, außer du wählst eine Stimme für diese Sprache—; sonst die natürlichen Stimmen; sonst die
  Systemstimme), Stimmmodell (ZONOS3, VoxCPM2…), Natürlich (Kokoro), Microsoft Azure mit deinem Schlüssel, Stimmserver
  per API (OpenAI-kompatibel) oder die Systemstimme; „Stimmtyp“ (weiblich oder männlich), „Vorlesegeschwindigkeit“ und
  **Stimme testen** mit der „Testsprache“ (zeigt, welche Stimme klingen wird und warum). Jayth liest jede Antwort in
  ihrer Sprache und so, wie ein Mensch sie sagen würde: Code liest es nicht vor (es sagt, dass welcher da ist), bei
  einem Befehl nennt es das Programm und die Aktion, bei einem Pfad oder einer Website nur den Namen, Tabellen
  zeilenweise und jeden Listenpunkt als eigenen Satz; Abkürzungen, Einheiten und Datumsangaben ausgeschrieben;
  Dateinamen mit ihrer Endung; was in einer anderen Sprache steht (ein Befehl, ein englischer Satz in
  Anführungszeichen), klingt in dieser Sprache mit derselben Stimme; und es macht abgestimmte Pausen zwischen Sätzen und
  Absätzen.
  - **Stimmmodelle** (llama.cpp, dieselbe Engine wie die Textmodelle): „Stimmmodell“ (ZONOS3 Mini von Zyphra, 2 GB:
    weiblich und männlich in den meisten Sprachen —Ximena und Rodrigo auf Spanisch, Leonor und Thiago auf
    Portugiesisch, Ginevra und Lorenzo auf Italienisch, Liesel und Wolfgang auf Deutsch, Gaspard auf Französisch,
    mehrere auf Englisch— und Klonen; VoxCPM2 von OpenBMB, 3,6 GB: entwirft außerdem Stimmen aus einer Beschreibung;
    Qwen3-TTS von Alibaba, 2,5 GB: nur Klonen, in 10 Sprachen, und langsamer), **Stimmmodell herunterladen**, **Engine
    installieren**, falls sie fehlt, **Stimmmodell entfernen** und „Stimme auf <Sprache>“ (für die Testsprache: eine
    des Modells oder eine aus Meine Stimmen; Automatisch wählt nach Stimmtyp). Alles funktioniert ohne Internet; ohne
    Grafikkarte ist ZONOS3 etwas langsamer als Echtzeit.
  - **Meine Stimmen**: **Meine Stimme erstellen…** (sie aufnehmen, indem du einen kurzen Text vorliest, oder eine
    Audio- oder Videodatei wählen; mit Name, Sprache, Typ, **Anhören** zum Prüfen der Aufnahme und der Bestätigung,
    dass es deine Stimme ist oder du die Erlaubnis hast), **Stimme entwerfen…** (mit VoxCPM2, indem du sie
    beschreibst, z. B. „A young woman, warm and calm“) und **Diese Stimme entfernen**. Beim Aufnehmen oder Auswählen
    der Datei prüft Jayth die Aufnahme (wie viel brauchbare Sprache sie enthält, ob sie leise, übersteuert oder
    verrauscht ist) und gibt vor dem Speichern konkrete Tipps; beim Speichern bereitet es eine saubere Kopie für die
    Modelle vor, die klonen (ohne lange Pausen oder Brummen und mit normaler Lautstärke), und beim Vorlesen gleicht es
    sie an die Lautstärke der anderen Stimmen an. Mit einer in der Liste gewählten Stimme: **Aufnahme anhören**,
    **Vorlesen testen** (ein Satz mit dieser Stimme) und **Zum Vorlesen verwenden**. Beim Erstellen wird sie zum
    Vorlesen in ihrer Sprache gewählt: Die Anhören-Schaltfläche jeder Antwort liest mit ihr vor, und der Agent kann
    Audios mit deiner Stimme erstellen. Sie werden im Datenordner (voces/) gespeichert und mit den Modellen genutzt,
    die klonen, oder mit einem API-Server, der das unterstützt.
  - **Stimmserver per API**: „Adresse des Stimmservers“ (z. B. http://192.168.1.20:8080/v1: OpenAI oder ein llama-server
    mit einem Stimmmodell auf einem anderen Computer im Netzwerk, der auch Meine Stimmen klont), „Schlüssel des
    Stimmservers“, „Modell auf dem Server“ und „Stimme auf dem Server“.
  - **Natürliche Stimmen** (Kokoro): **Natürliche Stimmen vorbereiten** (etwa 400 MB; Spanisch, Englisch, Portugiesisch,
    Französisch und Italienisch), **Natürliche Stimmen neu installieren** und **Natürliche Stimmen entfernen**. Azure:
    „Azure-Speech-Schlüssel“ und „Azure-Speech-Region“. Startet die gewählte Stimme nicht, liest die Systemstimme und
    der Grund wird angezeigt.
  - **Diktat**: „Sprache des Diktats“ (standardmäßig die der Oberfläche, oder automatisch erkennen) und „Genauigkeit des
    Diktats“: die Whisper-Modelle, von weniger zu mehr Genauigkeit und Rechenzeit (Tiny, Base, Small, Medium, Turbo und
    Large-v3); standardmäßig „Automatisch“, das nach Prozessor und Arbeitsspeicher des Computers wählt (z. B. Medium auf
    einem Laptop mit 4 Kernen). Das gewählte Modell wird bei der ersten Nutzung heruntergeladen, und die Diktatmodelle
    werden auch über Einstellungen › Updates aktualisiert. Mit einer NVIDIA-Karte mit freiem Speicher nutzt das Diktat
    sie und ist schneller.
  - **Der Agent erstellt auch Audio**: Wenn du ihn darum bittest, wandelt er einen Text mit einer Stimme in eine
    Audiodatei um (Erzählungen, Voiceovers, Stimmen für Videos), sagt dir, welche Stimmen es gibt, und erstellt neue
    Stimmen (entworfen oder aus einem Audio geklont; das Klonen bestätigst du jedes Mal).
- **Modelle:** das aktive Modell, **Modelle verwalten…**, **Modell hinzufügen…**, **Einrichtungsassistent…** und
  „Ordner, in den Modelle heruntergeladen werden“.
  - **Anbieter:** „Welche Engine nutzt der Agent?“ (lokal oder externer Server), „URL des externen Servers (endet auf
    /v1)“, „Modellname auf diesem Server“, „API-Schlüssel (falls der Server einen verlangt)“ und **Verbindung testen**. Der Schlüssel wird verschlüsselt auf dem Computer gespeichert, nicht in der Einstellungsdatei.
  - **Ausgaben für API-Modelle:** „Warnen, wenn eine Unterhaltung mehr kostet als (US$)“, „Warnen, wenn die
    Tagesausgaben mehr betragen als (US$)“ „Bei einer Warnung die Aufgabe anhalten, bis du sagst, ob es weitergeht“ und
    „Gesendete Unterhaltung pro Schritt, höchstens“.
- **Generierung:** „Standardmäßig gründlich nachdenken (bessere Antworten, langsamer)“, „Sampling-Parameter“ (empfohlen
  für das aktive Modell oder benutzerdefiniert), „Temperatur“, „Maximale Länge jeder Antwort (Tokens)“ (automatisch:
  alles, was das Modell zulässt).
  - **Erweitertes Sampling:** „Top-p“, „Top-k“, „Min-p“, „Wiederholungsstrafe“, „Seed“ und **Empfohlene Werte
    wiederherstellen**.
- **Leistung:** **Engine wechseln oder aktualisieren…**, „Beim Starten des Modells vorwärmen“, „Gedächtnis der
  Unterhaltung (Kontext)“, „Modell stoppen nach Inaktivität von“.
  - **Engine-Einstellungen:** „CPU-Threads“, „Threads beim Lesen“, „Layer auf der GPU“, „Batch-Größe“, „Kontext komprimiert“, „Flash
    attention“, „Modell mit mmap laden (schnellerer Start)“, „Modell im RAM halten (verhindert, dass das System es auf
    die Festplatte auslagert)“, „Lokaler Port der Engine“.
  - **Große Rechner und mehrere Computer:** „Modell auf andere Computer im Netzwerk verteilen“ (eine IP:Port-Adresse
    pro Zeile), „Diesen Computer einem anderen Jayth bereitstellen“ (Schaltfläche **Diesen Computer bereitstellen** /
    **Bereitstellung beenden**; startet den RPC-Server von llama.cpp, ohne Passwort: nur in vertrauenswürdigen
    Netzwerken), „Port zum Bereitstellen dieses Computers“ und „Zusätzliche Engine-Argumente (erweitert)“ (z. B.
    `-sm row -ts 3,1`, `--numa distribute`, `-ot exps=CPU`; Modell, Adresse und Port lassen sich damit nicht ändern).
  - **Downloads:** „Gleichzeitige Verbindungen beim Herunterladen von Modellen“.
  - „Das Modell mit deinen anderen Computern teilen“, mit **Adresse kopieren** und **Schlüssel kopieren**.
- **Agent und Berechtigungen:** „Standardberechtigungen“, „Arbeitsordner im Chat-Modus“, „Befehle, die ohne Nachfrage
  erlaubt sind“, „Wenn du eine Berechtigungsanfrage nicht beantwortest“ (warten oder nach 5, 10, 30 oder 60 Minuten
  ablehnen und weitermachen) und „Dauerhaft erteilte Berechtigungen“ (mit **Widerrufen**).
  - **Limits:** „Maximale Schritte pro Aufgabe“, „Maximale Zeit pro Befehl“, „Maximaler Text, den das Modell von jeder
    Aktion erhält“, „Screenshots und Bilder an das Modell senden (falls es Vision hat)“, „Letzte Bilder, die es sich
    merkt“. Was auf „automatisch“ steht, richtet sich nach dem Modell (ein Klick auf das **?** zeigt den aktuellen Wert).
- **Werkzeuge:** „Internetzugriff erlauben (suchen, Seiten lesen und herunterladen)“, „Computersteuerung erlauben (Maus,
  Tastatur, Screenshots)“, „Geladene Werkzeuge“ (standardmäßig nur die, die jede Aufgabe braucht: Der Agent hat die
  grundlegenden zur Hand und aktiviert die übrigen Gruppen – Web, Browser, PC-Steuerung, Dokumente, Python, Bilder,
  Kalender und jeden Connector –, wenn er sie braucht; so hat das lokale Modell mehr Gedächtnis und antwortet schneller).
  - **Verfügbare Werkzeuge:** Jedes Werkzeug des Agenten lässt sich einzeln abschalten.
  - **Websuche:** „Suchmaschine“ (automatisch mit DuckDuckGo und Bing, ohne Schlüssel; Brave Search oder SearXNG),
    „Brave-Search-Schlüssel“, „SearXNG-URL“.
  - **Dienste mit deinem Konto:** Karten, um Online-Dienste zu verbinden (**Verbinden**, **Trennen**, **Google
    einrichten…**).
  - **MCP-Connectors:** Vorlagen, Connectors hinzufügen (**Hinzufügen und testen**), testen und entfernen.
- **Wissen:** Suche nach Bedeutung (**Installieren**), Ordner (**Ordner hinzufügen…**, **Entfernen**), Index (**Index
  aktualisieren**) und „Index beim Öffnen von Jayth aktualisieren“.
- **Bilder:** „Dem Agenten erlauben, Bilder zu erstellen“.
  - **Bildmodell:** „Gewähltes Modell“ (Automatisch, FLUX.2 [klein] 4B, Z-Image Turbo oder Segmind Vega RT), sein Status und **Installieren**, **Abbrechen** oder
    **Entfernen**.
  - **Erstellte Bilder:** „Bildgröße“ (Automatisch, 512, 768 oder 1024 px) und „Ordner, in dem sie gespeichert werden“.
- **Musik:** Der Agent erstellt auf Wunsch Songs (Gesang und Begleitung) oder Musik ohne Text für Videos,
  Präsentationen oder Werbung, auf deinem Computer und ohne Internet. Mit Grafikkarte dauert es ein paar Minuten; ohne
  nutzt er einen Schnellmodus (etwas geringere Qualität) und braucht etwa 6 Minuten pro 20 Sekunden Musik.
  „Musikmodell“: YuE2 3B (5 GB, nur nicht-kommerzielle Nutzung) oder MiniMax Music 3 (15 GB, höhere Qualität,
  kommerzielle Nutzung erlaubt, wenn sein Name angezeigt wird; am besten mit einer Grafikkarte mit 16 GB), mit
  **Musikmodell herunterladen**, **Engine installieren**, falls sie fehlt, und **Musikmodell entfernen**; es warnt,
  wenn der Computer wenig Arbeitsspeicher hat. Es ahmt keine echten Künstler nach und kopiert keine Songs: Der Stil
  wird mit Genres, Tempo, Instrumenten und Stimme beschrieben, und der Songtext ist original.
- **Daten und Datenschutz:** „Was diesen Computer verlässt“ (was jeder Dienst mit den aktuellen Einstellungen erhält)
  und „Auf diesem Computer“: der Datenordner (**Ordner öffnen**).
  - **Unterhaltungen:** **Unterhaltungen exportieren (Markdown)…**, Platz von ungenutzten Bildern freigeben und alle
    Unterhaltungen löschen.
- **Modell-Log:** das Log der llama.cpp-Engine (zur Diagnose) und **Aktualisieren**.
- **Tastenkürzel:** die Liste der Tastenkürzel.
- **Updates:** alles, was aktualisiert wird, an einem Ort.
  - **Jayth:** die installierte Version, **Nach Updates suchen**, „Benachrichtige mich, wenn es eine neue Version von
    Jayth gibt“ und „Updates im Hintergrund herunterladen und beim Schließen von Jayth installieren“.
  - **Engines und Modelle:** was Jayth intern für jede Aufgabe nutzt: die Engine der Modelle (llama.cpp, auch für
    Stimme und Gedächtnis), die der Bilder (stable-diffusion.cpp), die Bild-, Stimm- und Gedächtnismodelle sowie die
    Python-Umgebungen für Diktat, natürliche Stimmen und Datenanalyse. „Wenn es eine neue Version gibt“: mich
    benachrichtigen (Standard), automatisch im Hintergrund installieren oder nichts (du suchst selbst). „Vorherige
    Versionen“: die vorherige behalten, um zu ihr zurückkehren zu können (Standard), beim Aktualisieren löschen, um
    Platz zu sparen, oder alle behalten. **Jetzt nach neuen Versionen suchen** und die Liste des Installierten:
    Version, Größe, die neue Version, falls es eine gibt, und die gespeicherten vorherigen; jede mit ihrem eigenen
    Modus (Wie allgemein eingestellt, Automatisch, Mich benachrichtigen oder Nur auf Anfrage) und den Schaltflächen
    **Auf … aktualisieren**, **Zurück zu…** und **Vorherige löschen**.
    - So funktioniert es: Es wird einmal pro Woche gesucht. Neues wird neben dem Funktionierenden installiert, es wird
      geprüft, ob es startet, und erst dann verwendet; schlägt es fehl, bleibst du beim Bisherigen. Bei den Engines
      werden die offiziellen Builds angeboten, die seit mindestens einem Tag veröffentlicht sind; neue Modelle kommen
      über den Katalog des Projekts (ohne auf eine Jayth-Version zu warten) und die Python-Umgebungen wechseln auf
      bereits getestete Versionen. Alles wird aus offiziellen Quellen heruntergeladen und mit SHA-256 geprüft. Startet
      das Modell mit einer frisch aktualisierten Engine nicht, kehrt Jayth von selbst zur vorherigen zurück und bietet
      diese Version nicht mehr an. Kehrst du zu einer vorherigen Version zurück, steht diese Komponente danach auf
      „Nur auf Anfrage“. Ein eigener Build der Engine wird nicht angetastet.
  - **Textmodelle:** „Benachrichtige mich, wenn eine neue Version meiner Modelle erscheint“ (gleiche Familie, Größe und
    Variante; du wirst benachrichtigt, nichts ändert sich von selbst).
- **Über:** Version, Autor und Lizenz (**Lizenz ansehen**, **Markenrichtlinie**), **Updates** und
  **Auf GitHub öffnen**.
  - **Feedback:** **Fehler melden…** und **Verbesserung vorschlagen…**.
  - **Jayth unterstützen:** **Jayth unterstützen** (öffnet die Seite mit den Möglichkeiten, das Projekt zu unterstützen) und **Auf GitHub einen Stern geben**.

## Personalisierung und Gedächtnis

Unter **Personalisierung** sagst du dem Agenten, wie er dich nennen soll, was er über dich wissen soll, wie er antworten
soll (Stil), in welcher Sprache er antworten soll (Automatisch = die Sprache deiner Nachricht) und gibst ihm zusätzliche
Anweisungen. Das **Gedächtnis** bewahrt dauerhafte Vorlieben über Unterhaltungen hinweg (der Agent speichert sie, wenn
du sie ihm sagst, z. B. „ich nutze pnpm“); ansehen, bearbeiten oder löschen lassen sie sich unter Personalisierung ›
Gedächtnis, und es lässt sich abschalten. Der temporäre Chat nutzt es nicht.

## Assistenten und Fähigkeiten

Profilmenü › **Assistenten und Fähigkeiten**. Ein **Assistent** ist ein Agent mit eigenen Anweisungen und
Referenzdateien (z. B. „Stilkorrektur“); du wählst ihn mit **+ › Assistent verwenden** im Nachrichtenfeld. Eine
**Fähigkeit** ist ein Ablauf, den der Agent nutzt, wenn er zur Aufgabe passt (z. B. „Managementberichte verfassen und
als Word-Datei liefern“); im Tab Fähigkeiten lassen sie sich erstellen, importieren, aktivieren oder deaktivieren
(**Beispiele hinzufügen** bringt einige Muster mit).
**Importieren…** akzeptiert einen Ordner mit `SKILL.md`, eine einzelne `.md` oder eine `.zip` wie aus Fähigkeiten-Shops
(auch Pakete mit mehreren); enthält eine davon typische Sätze von Prompt-Injection, warnt Jayth.

## Geplante Aufgaben

Profilmenü › **Geplante Aufgaben**. Eine Aufgabe ist ein Auftrag, den der Agent zur festgelegten Zeit selbstständig
erledigt (Einmal, Täglich, Montag bis Freitag, Wöchentlich an den gewählten Tagen oder In Abständen), und er meldet sich, wenn er fertig ist: **Neue Aufgabe**, Name, was zu tun ist, wann, wie er handelt (Berechtigungen),
**Jetzt ausführen** und **Letztes Ergebnis ansehen**. Die Aufgaben laufen, solange Jayth geöffnet ist (auch im
Infobereich). Der Agent kann sie auch selbst planen, wenn du ihn darum bittest. Schlägt eine Aufgabe fehl (kein
Internet, das Modell antwortet nicht …), versucht Jayth es nach 2, 10, 30 und 120 Minuten erneut, bevor es aufgibt, und
sagt dir Bescheid.

## Schnellfenster

Eine kleine Leiste, um Jayth aus jedem Programm heraus etwas zu fragen: Tastenkürzel **Strg+Alt+J** (ändern oder
deaktivieren unter Einstellungen › Allgemein › Tastenkürzel für das Schnellfenster) oder **Schnelle Frage** im
Infobereich. **Mit Screenshot** hängt ein Bild dessen an, was auf dem Bildschirm zu sehen war (Strg+S). Eingabetaste
sendet, Esc schließt.

## MCP-Connectors und Websuche

- **MCP-Connectors** (Einstellungen › Werkzeuge): erweitern die Werkzeuge des Agenten über den Standard Model Context
  Protocol (Dateien, Gedächtnis, Playwright-Browser, Git, Fetch, GitHub…). Es gibt Vorlagen, die das Formular
  ausfüllen; ein Connector kann ein Programm auf dem Computer sein (Befehl und Argumente, viele brauchen Node.js oder uv)
  oder ein entfernter Dienst (Adresse und Schlüssel). **Hinzufügen und testen** verbindet ihn; verlangt der Dienst eine
  Anmeldung, öffnet sich seine Seite (danach **Anmelden** oder **Abmelden** in seiner Zeile).
- **Dienste mit deinem Konto** (Einstellungen › Werkzeuge): alles optional; Jayth funktioniert lokal und ohne Internet.
  Es gibt Karten für Higgsfield (KI-Bilder und -Videos in der Cloud, mit deinen Credits), Notion, Canva, Gmail, Google
  Drive, Google Calendar, Linear, Jira und Confluence sowie Hugging Face (ohne Konto). **Verbinden** öffnet die Seite
  des Dienstes im Browser: Der Nutzer meldet sich dort an und erteilt die Berechtigung; Jayth sieht das Passwort nie und
  speichert die Berechtigung verschlüsselt auf dem Computer (sie erneuert sich von selbst). **Trennen** vergisst sie.
  Gmail, Drive und Calendar brauchen vorher **Google einrichten…**: einmalig in Google Cloud eine „OAuth-Client-ID“ vom
  Typ „Desktop-App“ erstellen (mit aktivierten MCP-APIs und der E-Mail-Adresse als Testnutzer) und die Client-ID und
  den Clientschlüssel einfügen; das gilt für alle drei.
- Wenn eine Aufgabe es erfordert, kann der Agent vorschlagen, einen Dienst zu verbinden: Seine Karte erscheint im Chat
  mit **Verbinden** und danach **Weiter**. Alles, was etwas im Konto ändert (senden, veröffentlichen, Credits
  ausgeben), braucht immer eine Freigabe, auch im Modus Automatisch; Lesen nicht.
- **Websuche:** funktioniert ohne Einrichtung: DuckDuckGo und, falls es eine Überprüfung verlangt (Jayth umgeht sie nicht), Bing über die Engine des integrierten Browsers, ohne ihn anzuzeigen. Wikipedia ist der letzte Ausweg. Ein Brave-Search-Schlüssel oder eine eigene SearXNG-Instanz sind optional.

## Sprache der Oberfläche

Jayth gibt es auf Spanisch, Englisch, Portugiesisch (Brasilien), Französisch, Deutsch,
Italienisch, Japanisch und vereinfachtem Chinesisch. Beim ersten Start
nutzt es die Sprache des Systems (sonst Englisch); ändern lässt sie sich unter **Einstellungen › Allgemein › Sprache der Oberfläche**,
und Jayth bietet einen Neustart an, um sie anzuwenden. Die Sprache, in der der Agent antwortet, ist davon unabhängig:
standardmäßig die der Nachricht des Nutzers (Einstellungen › Personalisierung › Sprache der Antworten).

## Updates

Gibt es eine neue Version, lädt Jayth sie im Hintergrund herunter (die Schaltfläche in der Seitenleiste zeigt „Update
wird geladen… %“), ohne etwas zu unterbrechen. Danach wird die Schaltfläche zu **Zum Aktualisieren neu starten**:
Klickst du darauf, schließt sich Jayth, die neue Version wird installiert (mit einem kleinen Fenster „Jayth wird auf
Version … aktualisiert…“) und Jayth öffnet sich wieder. Klickst du nicht darauf, wird sie beim Schließen von Jayth
automatisch installiert. Beim Öffnen der neuen Version erscheint ein Hinweis mit einem Link zu den **Neuigkeiten**. Von
Hand suchen kannst du über Profilmenü › **Nach Updates suchen**, und den automatischen Download schaltest du unter
Einstellungen › Updates ab. Unterhaltungen, Einstellungen und Modelle bleiben beim Aktualisieren erhalten.

## Wo alles gespeichert wird

- **Einstellungen, Unterhaltungen, Engine und Modelle:** Windows `%LOCALAPPDATA%\Jayth`, macOS `~/Library/Application
  Support/Jayth`, Linux `~/.local/share/jayth` (der tatsächliche Pfad auf diesem Computer steht in den Daten dieser
  Version).
- **Arbeitsordner im Chat-Modus:** standardmäßig `Dokumente/Jayth`; ändern unter Einstellungen › Agent und
  Berechtigungen.
- **Modellordner:** ändern unter Einstellungen › Modelle. Bildmodelle liegen in dessen Unterordner `imagen`, die
  Bild-Engine neben der von llama.cpp (`runtime/imagen`).
- **Wenn etwas beschädigt wird:** Jayth behält eine Kopie der beschädigten Datei und rettet, was lesbar ist. Ist die
  Festplatte voll, meldet es das und versucht das Speichern von selbst erneut.
- **Portabler Modus:** Eine Datei `portable.txt` neben dem Programm speichert alles in `userdata/` daneben (für einen
  USB-Stick).
- **Datenschutz:** Alles bleibt auf dem Computer; Jayth sendet keine Unterhaltungen oder Dateien an irgendeinen Server.
  Das Internet nutzt es nur, um Modelle und Engines herunterzuladen, nach Updates zu suchen und für die Web-Werkzeuge,
  die der Nutzer erlaubt (oder bei Nutzung eines API-Modells, das die Nachrichten dieser Unterhaltung erhält). Feedback und Berichte verlassen den Computer nur, wenn der Benutzer auf **Senden** drückt.
- **Deinstallieren:** Windows: Einstellungen › Apps › Jayth › Deinstallieren; macOS: Jayth in den Papierkorb ziehen;
  Linux: das AppImage löschen. Daten und Modelle werden beim Deinstallieren nicht gelöscht.

## Feedback und Hilfe

Profilmenü › **Feedback senden…** oder **Fehler melden…** (auch unter Einstellungen › Über): Der Nutzer prüft den Text,
bevor er ihn sendet. Unter jeder Antwort: **Ein Problem mit dieser Antwort melden**. Mit **Senden** geht das Feedback direkt und vertraulich an das Jayth-Team (es wird nicht veröffentlicht, und es braucht kein Konto); **Auf GitHub veröffentlichen** öffnet stattdessen ein öffentliches Issue auf GitHub. Hat Jayth einen unerwarteten Fehler, speichert es ihn auf dem Computer (ohne persönliche Pfade) und bietet **Bericht senden…** an; es sendet ihn nie von selbst. Das Projekt liegt auf
https://github.com/Json-Tuiran/jayth.ai (Downloads unter Releases).

## Häufige Probleme

- **„Das Modell ist aus.“ oder es antwortet nicht:** auf **Modell starten** klicken (oder einfach schreiben: Jayth
  startet es selbst). Startet es nicht, steht der Grund im Hinweis und unter Einstellungen › Modell-Log; meist reicht
  der Speicher nicht: eine kleinere Quantisierung wählen, das **Gedächtnis der Unterhaltung (Kontext)** verringern oder
  **Kontext komprimiert** nutzen.
- **Es ist langsam:** Auf Computern ohne GPU brauchen große Modelle lange; ein kleineres Modell ausprobieren, den
  Aufwand auf Niedrig senken oder, mit einer NVIDIA-GPU, prüfen, ob die Engine CUDA ist (Einstellungen › Leistung ›
  Engine wechseln oder aktualisieren…).
- **Es findet das Modell nicht („Ich finde die Datei von … nicht mehr dort, wo sie war“):** auf **Danach suchen**
  klicken oder unter Modelle **Finden…** bzw. **In einem Ordner suchen…** verwenden.
- **Es sieht keine Bilder:** Das Modell braucht Vision (Vision-Projektor); beim Hinzufügen „Bilder sehen lassen“
  ankreuzen. Einstellungen › Agent und Berechtigungen › Screenshots und Bilder an das Modell senden prüfen.
- **Es erstellt keine Bilder oder scheitert dabei:** den Generator unter Einstellungen › Bilder installieren und prüfen,
  ob „Dem Agenten erlauben, Bilder zu erstellen“ angehakt ist. Reicht der Speicher nicht, eine kleinere Größe oder
  FLUX.2 [klein] wählen und andere Programme schließen; Details zum letzten Versuch stehen im Log `imagen.log` im
  Datenordner.
- **Es kann das Internet oder die Maus nicht nutzen:** Einstellungen › Werkzeuge prüfen (Internetzugriff,
  Computersteuerung und die Liste der Werkzeuge).
- **Windows zeigt „Der Computer wurde durch Windows geschützt“:** Das Installationsprogramm ist noch nicht signiert:
  Weitere Informationen › Trotzdem ausführen. **macOS:** beim ersten Mal Rechtsklick auf Jayth › Öffnen.
- **Der Agent lässt nicht zu einer Nachricht zurückkehren:** warten, bis er fertig ist, oder ihn stoppen; bereits
  zusammengefasste Nachrichten lassen sich nicht zurückspulen (Neue Unterhaltung verwenden).
- **Ein Tab im Editor zeigt ⚠:** Er konnte nicht gespeichert werden (schreibgeschützte Datei oder geschützter Ordner);
  der Grund erscheint, wenn du mit der Maus über den Tab fährst.
