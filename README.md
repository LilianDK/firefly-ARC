# firefly-ARC · Mitarbeiterprofile und Projektreferenzen

Mitarbeiterprofile im **Europass-Format** pflegen: links das Formular mit allen Europass-Feldern, rechts füllt sich der Lebenslauf live beim Tippen. Im zweiten Fenster **Projektreferenzen** (hornet) werden Projekte gemeinsam gepflegt und mit den Profilen verknüpft. Die Daten liegen in **MongoDB Community**.

## Architektur

| Container | Technik | Port | Aufgabe |
|---|---|---|---|
| `frontend` | nginx | 3000 | Oberfläche (Formular + Live-Lebenslauf), leitet `/api` an den Profil-Service weiter |
| `profile-service` | Python 3.13, FastAPI | 8010 | Gemeinsames Backend für Mitarbeiterprofile und Projektreferenzen, API-Doku unter <http://localhost:8010/docs> |
| `text-extractor` | Python 3.13, FastAPI, pypdf, python-docx | intern | Liest den Text aus PDF- und Word-Dateien (.docx) |
| `ollama` | Ollama | intern | Lokales LLM (Standard `qwen2.5:7b`), ordnet beim Import den Text den Feldern zu |
| `ollama-pull` | Ollama | – | Lädt beim ersten Start das Modell herunter und beendet sich dann (nur lokal mit Docker Compose; im Cluster siehe „LLM (lokal, ohne Internet)“) |
| `mongo` | MongoDB Community 4.4 | 27018 | Datenbank `firefly_arc`, Collections `profiles` (Standardversion) und `profile_versions` (weitere Versionen), `project_references` (Projektreferenzen) und `counters` (intern) |
| `langfuse-*` | Langfuse 4 (optional, Profil `langfuse`) | 3100 | Tracing der LLM-Aufrufe beim Import |

## Starten (empfohlen: Docker)

Voraussetzung: Docker Desktop und ein kostenloses Docker-Konto. Die Basis-Images sind [Docker Hardened Images](https://docs.docker.com/dhi/) von `dhi.io` und brauchen eine Anmeldung.

```bash
docker login dhi.io           # einmalig, mit der Docker-ID
docker compose up -d --build
```

Dann im Browser öffnen: <http://localhost:3000>

- Ports belegt? `.env.example` nach `.env` kopieren und `FRONTEND_PORT`, `PROFILE_SERVICE_PORT` oder `MONGO_PORT` ändern. Service und MongoDB sind nur von diesem Rechner aus erreichbar (127.0.0.1).
- Daten liegen im Docker-Volume `mongo-data` und bleiben bei Neustarts erhalten.
- Wechsel von MongoDB 8 auf 4.4: MongoDB 4.4 kann Daten, die MongoDB 8 geschrieben hat, nicht öffnen und startet dann nicht. Vorhandene Profile vorher mit `mongodump` sichern, das Volume mit `docker compose down -v` leeren und nach dem Start mit `mongorestore` zurückspielen. Ohne wichtige Daten reicht `docker compose down -v`. Im Cluster gilt das Gleiche für das Volume der MongoDB.
- Beim ersten Start lädt `ollama-pull` das Sprachmodell (ca. 4,7 GB) ins Volume `ollama-home`. Fortschritt: `docker compose logs -f ollama-pull`. Bis der Download fertig ist, meldet der Import „Modell noch nicht geladen“.
- Umstieg von einer Version vor den gehärteten Images: Das Modell wird einmal neu ins Volume `ollama-home` geladen. Das alte Volume (`docker volume ls`, Name endet auf `_ollama-data`) kann gelöscht werden.
- Stoppen: `docker compose down` (Daten bleiben). Alles inkl. Daten löschen: `docker compose down -v`.

## Dummy-Daten zum Ausprobieren

15 frei erfundene Profile (Deutsch und Englisch) und 20 frei erfundene Projektreferenzen, zum Teil miteinander verknüpft. Sie werden nie von selbst angelegt:

```bash
docker compose exec profile-service python -m app.demo laden       # anlegen oder zurücksetzen
docker compose exec profile-service python -m app.demo entfernen   # wieder löschen
```

Im Cluster: `kubectl -n <namespace> exec deploy/firefly-arc-profile-service -- python -m app.demo laden`.

Die Kennungen beginnen mit `demo-`, die Referenznummern mit `hornet-arc-demo-`; andere Daten bleiben unberührt. Ohne Anmeldung öffnet man ein Profil z. B. mit <http://localhost:3000/?user=demo-miriam-falkenrath>, mit App-Portal sehen Admins alle unter „Alle Profile“. Die Daten stehen in `services/profile-service/app/demo_data.json`.

## Starten ohne Docker

Voraussetzung: Python ≥ 3.11 und eine laufende MongoDB Community auf `localhost:27017`.

```bash
cd services/profile-service
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
# Service liefert hier das Frontend gleich mit aus:
set STATIC_DIR=..\..\frontend\public   # Linux/macOS: export STATIC_DIR=../../frontend/public
uvicorn app.main:app --port 3000
```

Konfiguration über Umgebungsvariablen: `MONGODB_URI`, `MONGODB_DB`, `STATIC_DIR`, `CORS_ORIGINS`, `USER_HEADER`, `DEFAULT_USER_ID`, für den Import `EXTRACTOR_URL` (Standard `http://localhost:8001`), `LLM_PROVIDER`, `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT`, `LLM_MAX_TOKENS`, `LLM_RESPONSE_FORMAT`, `LLM_VERIFY_TLS`, `PROOFREAD_TIMEOUT`, für die Übernahme aus dem früheren hornet `HORNET_URL`, `HORNET_TIMEOUT`, `HORNET_VERIFY_TLS`, für das Tracing `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `LANGFUSE_CAPTURE_CONTENT`. Den Text-Extraktor startet man ebenso mit `uvicorn app.main:app --port 8001` in `services/text-extractor`.

## Funktionen

- **Mein Profil:** Jede Mitarbeiterin und jeder Mitarbeiter sieht und bearbeitet nur das eigene Profil. Admins können zusätzlich alle Profile lesen (siehe „Wer ist angemeldet?“).
- **Mehrere Profilversionen:** Neben der Version „Standard“ kann man weitere benannte Versionen anlegen, z. B. je Angebot oder Zielgruppe, und in der Leiste über dem Formular zwischen ihnen wechseln. Pflicht ist dabei die Angabe, was die Version anders macht. Eine neue Version startet als Kopie des aktuellen Formularinhalts und ist danach unabhängig: Änderungen, auch an Name und Foto, gelten nur für die geöffnete Version. Name und Unterschied lassen sich ändern, alle Versionen außer „Standard“ auch löschen. Höchstens 50 Versionen je Person.
- **Deutsch / Englisch:** Mit dem Umschalter DE/EN oben pflegt man zwei Fassungen des Lebenslaufs. Formular und Vorschau wechseln die Sprache mit. Name und Foto gelten für beide Fassungen. Ist eine Fassung noch leer, kann man die andere als Vorlage übernehmen oder übersetzen lassen.
- **Formular** mit den Europass-Abschnitten: Persönliche Informationen (akademischer Titel, Vor-/Nachname, Position, Foto, Staatsangehörigkeit, „Über mich“), Berufserfahrung, Schul- und Berufsbildung (inkl. Abschlussarbeit), Sprachkenntnisse (GER-Raster A1–C2), Digitale Kompetenzen (Freitext), Projekte, Veröffentlichungen, Zertifikate, Konferenzen, Mitgliedschaften, Sonstiges (Freitext, z. B. besondere Interessen, Weiterbildungs- und Projektwünsche).
- **Live-Vorschau** im A4-Layout; leere Abschnitte werden ausgeblendet. Mehrzeilige Beschreibungen werden zu Aufzählungen.
- **Ganzes Profil übersetzen:** Oben rechts die gewünschte Sprache wählen und über dem Formular „Profil auf Deutsch übersetzen“ bzw. „Translate profile to English“ drücken. Das Sprachmodell füllt diese Fassung mit einem ersten Vorschlag aus der anderen und ersetzt dabei, was dort stand. „Vorschlag verwerfen“ holt den vorherigen Stand zurück, gespeichert wird erst mit „Speichern“. Ist die andere Fassung leer, werden die Angaben der gewählten Fassung selbst übersetzt. Unverändert bleiben Name, Foto, Zeiträume, Links, Angaben aus hornet und Eigennamen (`properName: true` in `schema.js`, z. B. Arbeitgeber).
- **Lebenslauf importieren (Initial Load):** Bisherigen Lebenslauf als PDF oder Word-Datei (.docx) hochladen. Der Text-Extraktor liest den Text, ein lokales LLM ordnet ihn den Feldern zu und erstellt die deutsche und die englische Fassung. Das Ergebnis erscheint im Formular und wird erst mit „Speichern“ übernommen. Kontaktdaten, Hobbys usw. werden bewusst nicht übernommen; fachliche Interessen, Weiterbildungs- und Projektwünsche landen unter „Sonstiges“. Gescannte PDFs ohne Texterkennung und alte .doc-Dateien gehen nicht.
- **Projekte aus hornet verknüpfen:** Im Abschnitt „Projekte“ sucht man das Projekt in den Projektreferenzen und verknüpft es. Titel, Auftraggeber, Zeitraum und Beschreibung kommen von dort, auszufüllen ist nur die Eigenleistung nach STAR (Situation, Aufgabe, Vorgehen, Ergebnis).
- **Projektreferenzen pflegen:** siehe „Projektreferenzen (hornet)“.
- **Korrekturvorschläge beim Tippen:** Nach einer kurzen Tipp-Pause prüft das Sprachmodell die geänderte Zeile auf Tippfehler und Grammatik, auf Deutsch oder Englisch je nach Fassung. Vorschläge stehen unter dem Feld und lassen sich übernehmen (Strg+Z geht) oder verwerfen, von selbst wird nichts geändert. Geprüft werden mehrzeilige Felder und Felder mit `proof: true` in `schema.js`, also keine Namen, Firmen oder Orte. Bei Staatsangehörigkeit und Muttersprache gilt das auch für schon mit Enter bestätigte Einträge (dort ohne Strg+Z). Abschaltbar über das Häkchen über dem Formular (gilt je Browser).
- **Drucken / PDF** über den Browser-Druckdialog (nur der Lebenslauf wird gedruckt).
- **Datenmodell ansehen:** „Datenmodell“ in der Kopfzeile zeigt das ER-Diagramm mit Krähenfuß-Notation (ein Klick darauf vergrößert) und die YAML-Datei dazu, auch zum Herunterladen. Die YAML-Datei ist ein JSON Schema, gegen das sich Daten prüfen lassen, z. B. vor einem Initial Load. Nach Änderungen an `frontend/public/datenmodell.yaml` das Diagramm mit `python docs/er-diagramm.py` neu erzeugen.
- **Release Notes:** Das Info-Symbol neben der Versionsnummer öffnet die Neuerungen je Version. Gepflegt werden sie auf Deutsch und Englisch in `frontend/public/release-notes.js`; der oberste Eintrag bestimmt auch die Versionsnummer in der Kopfzeile.
- Speichern mit **Strg+S**; Warnung bei ungespeicherten Änderungen.

## Wer ist angemeldet?

Je Kennung gibt es ein eigenes Profil mit einer oder mehreren Versionen, niemand kann fremde Profile ändern. Woher die Kennung kommt, hängt vom Betrieb ab:

- **Mit App-Portal (`PORTAL_URL` gesetzt):** Es gilt die Anmeldung am [App-Portal](https://github.com/LilianDK/app-portal). Der Browser schickt dessen Sitzungs-Cookie mit, der Profil-Service fragt damit das Portal (`GET /api/me`) nach Name und Rolle. Die Kennung lässt sich nicht im Browser wählen, `?user=` und `X-User-Id` werden ignoriert. Ohne gültige Anmeldung antwortet der Service mit 401, ist das Portal nicht erreichbar mit 503. Portal und firefly müssen auf derselben Domain liegen (z. B. `/` und `/firefly`). Änderungen an Nutzern wirken nach höchstens 30 Sekunden.
- **Ohne Anmeldung (Standard, nur zum Ausprobieren):** Die Kennung kommt ungeprüft aus dem Header `X-User-Id` (Name per `USER_HEADER` änderbar), sonst aus `DEFAULT_USER_ID` (Standard: `mitarbeiter`). Mehrere Mitarbeiter ausprobieren: <http://localhost:3000/?user=anna>, die Kennung wird im Browser gemerkt. Admins gibt es hier nicht, weil sich jeder als Admin ausgeben könnte.

**Admin-Sicht:** Wer im Portal die Rolle `admin` hat (`python server/users.py add <name> --admin`), sieht oben „Alle Profile“: eine Zeile je Person mit der zuletzt gepflegten Version, dem Datum der letzten Pflege und einem Hinweis, wenn es mehrere Versionen gibt. Ein Klick auf den Namen zeigt den Lebenslauf. Admins können fremde Profile nur lesen, jeder Zugriff steht im Log des Profil-Service.

Lokal mit Portal: `python server/server.py` im Portal-Repo starten und in `.env` `PORTAL_URL=http://host.docker.internal:8097` sowie `PORTAL_LOGIN_URL=http://localhost:8097/login` setzen.

## API

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/api/me` | Eigenes Profil (`{ownerId, de, en, createdAt, updatedAt}`), 404 solange nichts gespeichert ist |
| PUT | `/api/me` | Eigenes Profil anlegen oder ersetzen, Body `{de: {...}, en: {...}}` |
| GET | `/api/me/versions` | Eigene Versionen ohne Inhalt, Antwort `{versions: [{id, name, difference}]}`; `standard` ist das Profil aus `/api/me` |
| POST | `/api/me/versions` | Version anlegen, Body `{name, difference, de, en}` |
| GET, PUT | `/api/me/versions/{id}` | Inhalt einer Version lesen oder ersetzen, Body `{de, en}` |
| PATCH | `/api/me/versions/{id}` | Name und Unterschied ändern, Body `{name, difference}` |
| DELETE | `/api/me/versions/{id}` | Version löschen (nicht `standard`) |
| GET | `/api/session` | Wer ist angemeldet? Antwort `{user, admin, loginUrl}`, ohne Anmeldung `user: null` |
| GET | `/api/admin/profiles` | Nur Admins: `{profiles: [{ownerId, name, jobTitle, updatedAt, versions}]}`, zuletzt gepflegte zuerst |
| GET | `/api/admin/profiles/{ownerId}` | Nur Admins: zuletzt gepflegte Version einer Person, nur lesend |
| POST | `/api/me/import` | Lebenslauf hochladen (multipart, Feld `file`), Antwort: Profilentwurf `{de, en}`, speichert nichts |
| POST | `/api/translate` | Texte eines Abschnitts übersetzen, Body `{lang, texts: {name: text}}` mit `lang` als Zielsprache, Antwort `{texts}`, speichert nichts |
| POST | `/api/formulierungen` | Notizen für ein Feld einer Projektreferenz ausformulieren, Body `{feld, text}`, Antwort `{vorschlaege: [{fassung, text, neueZahlen}]}`, speichert nichts |
| POST | `/api/proofread` | Eine Zeile prüfen, Body `{lang, text}`, Antwort `{corrections: [{start, end, original, replacement}]}`, speichert nichts |
| GET | `/api/hornet/projects?q=…` | Projektreferenzen für das Profil suchen, Antwort `{projects, total}` (höchstens 20 Treffer) |
| POST | `/api/hornet/projects/lookup` | Aktueller Stand verknüpfter Projekte, Body `{ids}`, Antwort `{projects, missing}` |
| GET, POST | `/api/referenzen` | Projektreferenzen auflisten (`?q=…&einheit=PT`) oder anlegen |
| GET, PUT, DELETE | `/api/referenzen/{id}` | Eine Referenz lesen, ersetzen, löschen |
| GET | `/api/referenzen/{id}/steckbrief.docx` | Eine Referenz als Word-Datei |
| POST | `/api/steckbriefe.docx` | Mehrere Referenzen in einer Word-Datei, Body `{ids}` |
| POST | `/api/dokument-auslesen` | Formularwerte aus PDF/Word vorschlagen (multipart, Feld `file`), Antwort `{felder}`, speichert nichts |
| GET | `/api/pflege/abteilungen` | Abteilungskürzel mit Anzahl |
| POST | `/api/pflege/abteilung-umbenennen` | Kürzel in allen Referenzen ändern, Body `{alt, neu}` |
| GET | `/api/export.csv`, `/api/export.json` | Alle Referenzen als Datei |
| POST | `/api/import` | Referenzen im Format des JSON-Exports anlegen, sie bekommen neue Nummern |
| GET | `/api/uebernahme` | Steht die Übernahme aus dem früheren hornet noch aus? Antwort `{offen}` |
| GET | `/api/status` | Text-Extraktor und LLM erreichbar? Antwort `{ok, extractor, llm}` |
| GET | `/api/health` | Datenbank-Check |

## Projektreferenzen (hornet)

hornet war früher eine eigene Anwendung und ist jetzt das zweite Fenster von firefly: „Projektreferenzen“ in der Kopfzeile, direkt erreichbar über `#referenzen` (z. B. `/firefly/#referenzen`). Profile und Referenzen teilen sich Profil-Service, Datenbank, Anmeldung und KI-Verbindung.

- **Referenzen pflegen:** anlegen, bearbeiten, löschen, nach Stichworten suchen, filtern, sortieren. Eine PDF- oder Word-Datei füllt das Formular vor, gespeichert wird erst nach Prüfung. Korrekturvorschläge gibt es wie im Profil. Die Oberfläche ist nur auf Deutsch.
- **Besser formulieren:** Projektname, Beschreibung, Ausgangssituation, Herausforderungen, Lösung und Sonstiges lassen sich grob ausfüllen. „✦ Besser formulieren“ am Feld schlägt dann bis zu drei Fassungen vor (knapp, sachlich, professionell), passend zum Zweck des Feldes. Der Text ändert sich erst mit „Übernehmen“, der eigene Text lässt sich zurückholen. Zahlen, die nicht in den Notizen stehen, werden markiert. Was in welches Feld gehört, steht als Anweisung in `app/hornet/formulierung.py`.
- **Weitergeben:** einzelne oder gemerkte Referenzen als Word-Steckbrief, alle als CSV oder JSON über die API.
- **Datenpflege:** ein Abteilungskürzel in allen Referenzen umbenennen.
- **Wer darf was?** Alle Angemeldeten sehen, ändern und löschen alle Referenzen, auch vertrauliche. Ohne App-Portal gibt es keine Anmeldung, dann gilt das für alle, die firefly erreichen.
- **Mit dem Profil verknüpfen:** Am Projekteintrag im Profil stehen die Kennung der Referenz, eine Kopie der Angaben für den Lebenslauf und die Eigenleistung (`star`). Beim Laden des Profils und beim Wechsel zurück ins Profil werden die Angaben aufgefrischt; ist die Referenz gelöscht, bleibt der letzte Stand.
- **Vertrauliche Projekte:** Bei „Vertraulich“ oder „Streng vertraulich“ werden Auftraggeber und Beschreibung weder im Profil gespeichert noch im Lebenslauf gezeigt. Der Titel lässt sich dann für den Lebenslauf ändern.
- **Zwei Sprachen:** Ein verknüpftes Projekt kommt auch in die andere Fassung, wenn diese schon Inhalte hat. Die Referenzen sind deutsch, deshalb entfällt die Beschreibung im englischen Lebenslauf, und der Titel ist dort änderbar.
- Projekte, zu denen es keine Referenz gibt, legt man im Profil weiterhin von Hand an. Der Lebenslauf-Import lässt verknüpfte Projekte stehen.

Neue KRITIS-Sektoren, Themen oder Klassifizierungen in `services/profile-service/app/hornet/labels.py`, `frontend/public/hornet/config.js` und `frontend/public/datenmodell.yaml` eintragen.

### Umstieg vom eigenständigen hornet

Beim Start übernimmt der Profil-Service einmalig alle Referenzen aus dem bisherigen hornet, dort wird nur gelesen. Kennungen und Nummern bleiben gleich, vorhandene Verknüpfungen in den Profilen stimmen also weiter.

1. Das bisherige hornet laufen lassen und firefly aktualisieren. Adresse über `HORNET_URL`:

   | Betrieb | Standard |
   |---|---|
   | Docker Compose | `http://host.docker.internal:38471` (hornet auf demselben Rechner) |
   | Ohne Docker | leer (keine Übernahme) |
   | Helm-Chart (`hornet.url`) | `http://hornet-arc-hornet-arc.hornet-arc.svc` |
   | Cluster (`values-prod.yaml`) | `http://hornet-arc-hornet-arc.ldk-dev.svc` |

2. Unter „Projektreferenzen“ prüfen, ob alles da ist. Solange die Übernahme aussteht, steht dort ein Hinweis; der Service versucht es jede Minute erneut. Im Log steht danach „… Projektreferenzen aus dem bisherigen hornet übernommen“.
3. Ab jetzt nur noch in firefly pflegen: Spätere Änderungen im alten hornet kommen nicht mehr an. Das alte hornet abschalten und `HORNET_URL` leeren.

Unter Linux ist der alte hornet-Container aus firefly heraus nur erreichbar, wenn er nicht allein an 127.0.0.1 gebunden ist (dort `HORNET_BIND` setzen). Weitere Einstellungen: `HORNET_TIMEOUT`, `HORNET_VERIFY_TLS`.

## Lebenslauf-Import: welches LLM?

Die KI-Verbindung kommt nur aus der Umgebung des Profil-Service: im Cluster aus dem Argo-CD-Manifest (siehe „LLM (lokal, ohne Internet)“), lokal aus der `.env`. In der Oberfläche lässt sie sich nicht ändern. Eine früher dort gespeicherte Einstellung (MongoDB-Sammlung `settings`) wird nicht mehr gelesen. Die Statuszeile über dem Formular (`GET /api/status`) zeigt, ob Text-Extraktor und LLM erreichbar sind; sie fragt nur die Modellliste ab, nicht das Modell selbst.

Standard ist ein lokales Modell über Ollama, die Daten verlassen den Rechner nicht. Einstellungen in `.env` (siehe `.env.example`):

- `OLLAMA_MODEL`: Standard `qwen2.5:7b`. Schneller, aber ungenauer: `qwen2.5:3b`. Genauer, braucht mehr RAM: `qwen2.5:14b`. Nach einer Änderung `docker compose up -d` ausführen, `ollama-pull` lädt das neue Modell.
- Ohne Grafikkarte dauert ein Import mit `qwen2.5:7b` je nach Rechner ein bis mehrere Minuten (zwei Durchgänge: Deutsch und Englisch). Mit NVIDIA-Grafikkarte in `docker-compose.yml` beim Dienst `ollama` das Image `dhi.io/ollama:0-debian13-cuda` eintragen und den `deploy`-Block einkommentieren.
- Läuft Ollama schon direkt unter Windows: `OLLAMA_URL=http://host.docker.internal:11434`.

### Tempo der Korrekturvorschläge

Je Browser läuft immer nur eine Prüfung; wer weiterschreibt, bricht die überholte Anfrage auch im LLM ab. Nach einem Fehler oder Timeout (`PROOFREAD_TIMEOUT`, Standard 90 Sekunden, im Chart `llm.proofreadTimeout`) pausiert die Prüfung eine Minute, das Formular bleibt benutzbar. Ohne Grafikkarte dauert eine Prüfung mit `qwen2.5:7b` spürbar; ein Server mit Grafikkarte oder ein kleineres Modell macht sie flüssig. Läuft gerade ein Import auf demselben Ollama, warten die Vorschläge. Die Prüfungen erscheinen nicht in Langfuse.

### Eigenes lokales LLM anschließen

Statt des mitgelieferten Ollama lässt sich jeder LLM-Server mit **OpenAI-kompatibler Schnittstelle** (`/v1/chat/completions`) anschließen, z. B. LM Studio, vLLM, llama.cpp-Server, LocalAI oder ein vorhandenes Ollama. Der Server kann auf demselben Rechner oder im eigenen Netz laufen. Eine Public-Cloud-API ist nicht vorgesehen; die Voreinstellungen zeigen nur auf den eigenen Rechner.

In `.env`:

```bash
LLM_PROVIDER=openai
LLM_BASE_URL=http://host.docker.internal:1234/v1   # Adresse des Servers inkl. /v1
LLM_MODEL=qwen2.5-7b-instruct                       # Modellname, wie ihn der Server unter /v1/models nennt
```

Danach `docker compose up -d profile-service`. `host.docker.internal` ist aus dem Container heraus der eigene Rechner (Windows, macOS und Linux).

| Server | `LLM_BASE_URL` (Server auf demselben Rechner) | Hinweis |
|---|---|---|
| LM Studio | `http://host.docker.internal:1234/v1` | Unter „Developer“ den Server starten, Modell laden |
| vLLM | `http://host.docker.internal:8000/v1` | `vllm serve <modell>` |
| llama.cpp | `http://host.docker.internal:8080/v1` | `llama-server -m modell.gguf` |
| Ollama (vorhanden) | `http://host.docker.internal:11434/v1` | Alternativ `LLM_PROVIDER=ollama` mit `OLLAMA_URL` |
| Server im Netz | z. B. `http://llm.intern:8000/v1` | Bei Bedarf `LLM_API_KEY` setzen |

Weitere Einstellungen:

- `LLM_API_KEY`: nur, falls der Server einen Schlüssel verlangt (wird als `Authorization: Bearer …` gesendet).
- `LLM_RESPONSE_FORMAT`: Standard `json_schema`, das Modell muss dann genau das Profil-Schema liefern. Meldet der Server einen Fehler, weil er kein JSON-Schema kennt, `json_object` oder `none` setzen; das Schema steht dann im Prompt.
- `LLM_TIMEOUT` (Sekunden je Sprachdurchgang, Standard 600) und `LLM_MAX_TOKENS` (Standard 8192).
- `LLM_VERIFY_TLS`: Standard `true`; `false` nur bei selbstsignierten Zertifikaten im eigenen Netz.
- Wie bei Ollama läuft der Import in zwei Durchgängen (Deutsch und Englisch). Modelle mit Denkphase (`<think>…</think>`) werden unterstützt, der Denkteil wird verworfen.
- Wer das mitgelieferte Ollama dann nicht braucht, startet ohne Ollama und ohne Modell-Download: `docker compose up -d --scale ollama=0 --scale ollama-pull=0`.

## Docker-Images (Docker Hub)

Die drei eigenen Images liegen in **einem** Docker-Hub-Repository `<namespace>/firefly-arc`, je Dienst ein Tag: `firefly-arc:profile-service`, `firefly-arc:text-extractor`, `firefly-arc:frontend`. Versionierte Stände tragen die Version im Tag, z. B. `firefly-arc:profile-service-0.5.0`.

**Gehärtet:** Die Images bauen auf Docker Hardened Images auf (`dhi.io/python`, `dhi.io/nginx`). Sie enthalten weder Shell noch Paketmanager und laufen als Nutzer 65532 statt als root. `docker compose exec … sh` geht deshalb nicht, zur Fehlersuche `docker debug` bzw. `kubectl debug` verwenden. MongoDB bleibt beim offiziellen Image, weil es 4.4 nicht gehärtet gibt.

**Fertige Images verwenden** (ohne Bauen): `docker compose pull` holt sie standardmäßig von `schiggyldk/firefly-arc` (anderer Namespace: `DOCKERHUB_NAMESPACE` in `.env`; für eine bestimmte Version zusätzlich z. B. `IMAGE_TAG_SUFFIX=-0.5.0`):

```bash
docker compose pull profile-service text-extractor frontend
docker compose up -d
```

**Selbst bauen und hochladen:**

```bash
docker login
docker login dhi.io
docker compose build profile-service text-extractor frontend
docker compose push profile-service text-extractor frontend
```

Automatisch: Der GitHub-Workflow `.github/workflows/docker-publish.yml` testet bei jedem Push und Pull Request, baut und startet die Images zur Probe, baut die Images bei jedem Push auf `main` (Tags `profile-service` usw.) und bei Versions-Tags `v*` (z. B. `v0.5.0` → `profile-service-0.5.0`) und lädt sie für `linux/amd64` und `linux/arm64` hoch. Dafür im GitHub-Repository unter *Settings → Secrets and variables → Actions* die Secrets `DOCKERHUB_USERNAME` (Docker-Hub-Benutzername, zugleich Namespace) und `DOCKERHUB_TOKEN` (Access Token von hub.docker.com mit Schreibrecht, dient auch zur Anmeldung an `dhi.io`) anlegen.

## Kubernetes mit Argo CD (Helm)

Für den Betrieb im Cluster gibt es den Helm-Chart [`charts/firefly-arc`](charts/firefly-arc), aufgebaut wie beim App-Portal: Argo CD synct `values-prod.yaml`, Rollback = Git-Revert.

```
 push auf main ──▶ docker-publish.yml: Images bauen ──▶ schiggyldk/firefly-arc:<dienst>-sha-xxxxxxx
                     └─ deploy: schreibt die neuen Tags in charts/firefly-arc/values-prod.yaml (Commit)
                 ──▶ chart.yml: helm lint/template mit values-prod.yaml

 Argo CD synct charts/firefly-arc + values-prod.yaml ──▶ Namespace firefly-arc:
   HTTPRoute/ListenerSet (Plattform) ─▶ frontend (nginx) ─▶ profile-service ─▶ text-extractor
                                                                  ├─▶ mongodb (StatefulSet + Volume)
                                                                  └─▶ ollama (Deployment + Volume, Modell aus dem Modell-Image)
```

**Einrichtung in Argo CD (UI):** *+ New App*

| Feld | Wert |
|---|---|
| Application Name | `firefly-arc` |
| Project | `default` (bzw. dein Projekt) |
| Sync Policy | Automatic, Prune Resources, Self Heal |
| Sync Options | Auto-Create Namespace |
| Repository URL | `https://github.com/LilianDK/firefly-ARC.git` |
| Revision | `main` |
| Path | `charts/firefly-arc` |
| Cluster URL | `https://kubernetes.default.svc` |
| Namespace | `firefly-arc` |
| Helm → Values Files | `values-prod.yaml` |

[`argocd/application.yaml`](argocd/application.yaml) ist dasselbe als YAML. Die Images sind öffentlich, ein Pull-Secret ist nicht nötig.

**Erreichbar machen:** Wie beim App-Portal legt die Plattform die HTTPRoute an, Ziel ist der Service `firefly-arc-frontend`, Port 80. Erwartet die Route einen anderen Namen (derzeit `firefly-arc-firefly-arc`), legt `service.aliases` einen zusätzlichen Service mit diesem Namen an. Der Import kann einige Minuten dauern, das Timeout der Route also großzügig setzen. Alternativ legt der Chart die Route selbst an (`httpRoute.enabled`, `parentRefs`, `hostnames`).

**Im App-Portal einbinden:** Dort steht firefly-ARC schon in `charts/app-portal/values-prod.yaml` (Bereich ARC). Sobald die Adresse feststeht, nur `url` der Kachel `firefly` darauf ändern.

**LLM (lokal, ohne Internet):** Der Cluster braucht keinen Internetzugang. Standard ist das mitgelieferte Ollama mit `qwen2.5:7b` (Volume 20 Gi, ohne Grafikkarte langsam; GPU über `ollama.resources.limits` und `ollama.nodeSelector`/`tolerations`). Das Modell kommt auf einem dieser Wege ins Volume, ohne Download aus dem Cluster:

1. **Modell-Image (Standard in `values-prod.yaml`):** Der Workflow [`ollama-model.yml`](.github/workflows/ollama-model.yml) baut auf GitHub ein Image mit fertig geladenem Modell (`schiggyldk/firefly-arc:ollama-model-qwen2.5-7b`, ca. 5 GB). Ein Init-Container kopiert es beim Start ins Volume. Anderes Modell: Workflow unter *Actions → Ollama-Modell-Image → Run workflow* mit dem Modellnamen starten, dann `llm.ollama.model` und `ollama.modelImage.tag` anpassen.
2. **Vorbefülltes Volume:** `ollama.persistence.existingClaim` auf ein PVC setzen, in dem das Ollama-Modellverzeichnis (`blobs/`, `manifests/`) schon liegt, `ollama.modelImage.enabled: false`.
3. **Vorhandener LLM-Server im eigenen Netz** (Ollama über `llm.ollama.url` oder OpenAI-kompatibel wie vLLM):

```yaml
llm:
  provider: openai
  openai:
    baseUrl: http://vllm.llm.svc:8000/v1
    model: qwen2.5-7b-instruct
ollama:
  enabled: false
```

Kurzform für Parameter im Argo-CD-Manifest (`spec.source.helm.parameters`); `llm.baseUrl` schaltet automatisch auf `provider: openai` um:

```yaml
helm:
  parameters:
    - name: llm.baseUrl
      value: https://ai-models.intern/api/v1
    - name: llm.model
      value: gemma-4-31B-it
    - name: llm.verifyTls              # nur bei selbstsignierten Zertifikaten
      value: "false"
    - name: llm.openai.responseFormat  # nur, falls der Server response_format nicht kennt
      value: none
```

Ein API-Schlüssel kommt als `LLM_API_KEY` ins Secret, nicht ins Manifest.

Der frühere Download-Job (`ollama.pull.enabled`) ist standardmäßig aus; er braucht Internet.

**Registry:** Alle Images (firefly-arc, Ollama, Modell-Image, MongoDB) kommen aus `global.imageRegistry`, falls gesetzt (z. B. ein Harbor-Spiegel im eigenen Netz), sonst von Docker Hub. Zugangsdaten über `imagePullSecrets`.

Es werden nur lokal bzw. im eigenen Netz betriebene Modelle eingetragen, keine Public-Cloud-Dienste.

**Datenbank:** MongoDB läuft ohne Passwort. Eine NetworkPolicy lässt deshalb nur den Profil-Service auf die Datenbank zu (`mongodb.networkPolicy.enabled`, Standard `true`). Sie wirkt nur, wenn das Netzwerk-Plugin des Clusters NetworkPolicies umsetzt. Der Zugriff aus dem Pod selbst (`kubectl exec`, z. B. für `mongodump`) bleibt möglich.

**Geheime Werte** gehören nicht in die Values (das Repo ist öffentlich). Sie kommen aus dem Secret `firefly-arc-env`, das von Hand angelegt wird; ohne Secret starten die Pods trotzdem. Mögliche Schlüssel: `LLM_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` und `MONGODB_URI` (nur mit `mongodb.enabled: false`, also vorhandener Datenbank):

```bash
kubectl -n firefly-arc create secret generic firefly-arc-env \
  --from-literal=LANGFUSE_PUBLIC_KEY=pk-lf-… --from-literal=LANGFUSE_SECRET_KEY=sk-lf-…
```

Danach `kubectl -n firefly-arc rollout restart deploy/firefly-arc-profile-service`, damit der Service die Werte liest.

**Anmeldung:** Ohne weitere Einstellung teilen sich alle das Profil `auth.defaultUserId`. Damit jeder nur das eigene Profil sieht, in Argo CD den Parameter `auth.portalUrl` auf den Service des App-Portals setzen (Name im App-Baum des Portals):

```yaml
helm:
  parameters:
    - name: auth.portalUrl
      value: http://app-portal   # anderer Namespace: http://app-portal.<namespace>.svc
```

Das bisher gemeinsame Profil bleibt gespeichert, sichtbar ist es danach nur noch für Admins. Alternativ kann ein Login-Proxy die Kennung als Header setzen: dann `auth.defaultUserId: ""` und ggf. `auth.userHeader`. Der Proxy muss einen vom Browser mitgeschickten Header überschreiben.

Chart prüfen:

```bash
helm lint charts/firefly-arc -f charts/firefly-arc/values-prod.yaml --strict
helm template firefly-arc charts/firefly-arc -f charts/firefly-arc/values-prod.yaml
```

## Tracing mit Langfuse

Jeder Lebenslauf-Import kann als Trace in [Langfuse](https://langfuse.com) erscheinen: Wer hat importiert, wie lange hat die Text-Extraktion gedauert, welches Modell lief, welche Prompts und Antworten, wie viele Tokens, wo ist ein Fehler aufgetreten. Ohne Keys ist das Tracing aus und der Service verhält sich wie bisher.

Aufbau eines Traces `lebenslauf-import` (Benutzer = Mitarbeiterkennung, Tags `import` und der LLM-Anbieter):

- `text-extraktion`: Aufruf des Text-Extraktors
- `llm-zuordnung-de` und `llm-zuordnung-en`: Generations mit Modell, Parametern, Prompt, Antwort und Tokens
- `nachbearbeitung`: Bereinigung des Entwurfs

**Langfuse lokal mitstarten** (Daten bleiben auf dem Rechner):

1. In `.env` die Langfuse-Zeilen aus `.env.example` übernehmen und `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` und `LANGFUSE_ADMIN_PASSWORD` setzen. Die Keys sind frei wählbar (`pk-lf-…` / `sk-lf-…`); Langfuse legt beim ersten Start damit das Projekt „firefly-ARC“ und den Admin-Zugang an.
2. `docker compose --profile langfuse up -d --build`
3. <http://localhost:3100> öffnen, mit `LANGFUSE_ADMIN_EMAIL` (Standard `admin@firefly.local`) und dem Passwort anmelden, einen Lebenslauf importieren, unter „Tracing“ nachsehen.

Ohne `--profile langfuse` startet Langfuse nicht mit; der Profil-Service versucht dann zwar zu senden, das schadet aber nicht. Langfuse braucht zusätzlich Postgres, ClickHouse, Redis und MinIO (ca. 2–3 GB RAM). Die Passwörter dieser Dienste in `docker-compose.yml` sind nur für den lokalen Betrieb gedacht.

**Vorhandenes Langfuse oder Langfuse Cloud:** Keys aus den Projekteinstellungen dort eintragen und `LANGFUSE_BASE_URL` setzen (z. B. `https://cloud.langfuse.com`). Dann gehen Lebenslauftexte an diesen Dienst. Mit `LANGFUSE_CAPTURE_CONTENT=false` werden keine Inhalte (Lebenslauftext, Dateiname, Prompts, Antworten) übertragen, nur Ablauf, Dauer, Modell, Tokens und Fehler.

## Struktur

```
docker-compose.yml
charts/firefly-arc/          Helm-Chart für Argo CD (values-prod.yaml = Cluster-Werte)
argocd/application.yaml      Argo-CD-Application als Referenz
ollama-model/Dockerfile      Image mit fertig geladenem Modell (Cluster ohne Internet)
frontend/                    Oberfläche (statisch, ohne Build-Schritt) + nginx
  public/schema.js           Europass-Felder – steuert Formular und Vorschau
  public/app.js              Einstieg: geöffnetes Profil laden, anzeigen, speichern, importieren
  public/profile.js          Profil-Objekt: leer anlegen, geladene Profile angleichen, zum Speichern aufbereiten
  public/form.js             Formular: Abschnitte und Listeneinträge
  public/fields.js           Einzelne Eingabefelder (Schlagwörter in tags.js, Foto in photo.js)
  public/api.js              Zugriff auf den Profil-Service
  public/storage.js          Lokale Ablage im Browser
  public/proofread.js        Korrekturvorschläge beim Tippen (Textarbeit in proofread-text.js)
  public/translate.js        Ganzes Profil übersetzen: Knopf, Ablauf, Vorschlag einsetzen (Texte sammeln in translate-texts.js)
  public/project-search.js   Projektreferenzen im Profil suchen
  public/linked-projects.js  Verknüpfte Projektreferenzen im Profil aktuell halten und anzeigen
  public/hornet/             Fenster „Projektreferenzen“ (Einstieg view.js, Aussehen hornet.css)
    formular.js, felder.js   Formular: Ablauf und Eingabefelder (Prüfung in pruefung.js)
    tabelle.js, filter.js    Tabelle, Suche, Filter, Sortierung
    steckbrief.js            Steckbrief einer Referenz
    panels.js                Seitenpanels öffnen und schließen
  public/views.js            Wechsel zwischen „Mein Profil“ und „Projektreferenzen“
  public/versions.js         Profilversionen wechseln, anlegen, bearbeiten, löschen
  public/datenmodell.yaml    Datenmodell: Sammlungen, Dokumente, Felder (JSON Schema als YAML)
  public/data-model.js       Datenmodell ansehen: ER-Diagramm und YAML
  public/firefly.js          Glühwürmchen, das der Maus folgt
  public/img/favicon.svg     Glühwürmchen als Favicon
  public/dom.js              Helfer zum Bauen von DOM-Elementen (html.js: Text in HTML einsetzen)
  public/status.js           Statuszeile: Text-Extraktor und LLM erreichbar?
  public/preview.js          Lebenslauf-Vorschau
  public/i18n.js             Eingabesprache, Datumsformate (static-text.js: Beschriftungen in index.html)
  public/en.js               Englische Beschriftungen für Formular und Lebenslauf
  public/tokens.css          Design-Tokens: Farben, Schriften, Textgrößen, Abstände (hier das Aussehen ändern)
  public/styles.css          Aufbau der Bausteine, liest alle Werte aus tokens.css
docs/er-diagramm.py          Zeichnet aus datenmodell.yaml das ER-Diagramm für die Oberfläche
sbom/                        Software-Stückliste (SBOM) und das Skript dazu
services/profile-service/    Python-Microservice (FastAPI + PyMongo Async)
  app/main.py                Aufbau der Anwendung
  app/routes/                REST-Endpunkte: Profil und Import, Versionen, Admin-Sicht, Schreibhilfen, Projektreferenzen, Status
  app/auth.py                Anmeldung über das App-Portal, Rollen
  app/profiles.py            Prüfung, Ausgabe und Speichern eines Profils
  app/db.py                  MongoDB-Anbindung
  app/hornet/                Projektreferenzen: Prüfung, Speichern, Word/CSV, Dokument auslesen, Formulierungsvorschläge, Übernahme
  app/llm_settings.py        KI-Verbindung: Werte aus der Umgebung, Erreichbarkeit prüfen
  app/llm.py                 Gemeinsames für LLM-Anfragen, Textanfragen für die Schreibhilfen
  app/json_schema.py         Bausteine für die Antwortschemas des LLM
  app/uploads.py             Hochgeladene Dateien prüfen und ihren Text auslesen lassen
  app/cv_import.py           Lebenslauf-Import: Ergebnis des LLM aufbereiten
  app/cv_llm.py              Lebenslauf-Import: Anfrage an Ollama oder OpenAI-kompatible Server
  app/cv_schema.py           Lebenslauf-Import: Zielschema und Anweisung für das LLM
  app/proofread.py           Korrekturvorschläge: Anweisung und Wortvergleich
  app/translate.py           Übersetzung der Texte eines Abschnitts (Deutsch/Englisch)
  app/demo.py                Dummy-Daten laden und entfernen (Daten in demo_data.json)
  app/tracing.py             Langfuse-Tracing (optional)
  tests/                     API-Tests (pytest, benötigen eine laufende MongoDB)
services/text-extractor/     Python-Microservice: Text aus PDF/.docx (POST /extract)
```

Neue Felder ergänzt man in `frontend/public/schema.js` (Formular), in `frontend/public/datenmodell.yaml` (Beschreibung des Datenmodells, danach `python docs/er-diagramm.py`) und bei Bedarf in `frontend/public/preview.js` (Darstellung). Der Service speichert das Profil-Dokument so, wie es kommt, und muss dafür nicht angepasst werden.

## SBOM

`sbom/firefly-arc.cdx.json` ist die Software-Stückliste der ganzen Anwendung im Format CycloneDX 1.6: alle Container-Images (eigene und fremde) mit Digest, darin die Betriebssystem- und Sprachpakete mit Version und, soweit bekannt, Lizenz, dazu das Sprachmodell. Die Langfuse-Images sind als `optional` markiert. Die Datei lässt sich z. B. in Dependency-Track laden.

Sie beschreibt den Stand, der in `metadata.component.version` steht (linux/amd64), und wird nicht automatisch erneuert. Nach geänderten Abhängigkeiten oder Images neu erzeugen, mit [Syft](https://github.com/anchore/syft) im `PATH` und angemeldet an `dhi.io`:

```bash
python sbom/generate.py
```

Nicht enthalten: Test-Pakete (`requirements-dev.txt`) und die GitHub Actions, weil sie nicht ausgeliefert werden. Das Modell-Image ist mehrere GB groß und steht deshalb von Hand in `sbom/ollama-model.json`; wurde es neu gebaut, bricht das Skript mit einem Hinweis ab.

## Aussehen anpassen

Alle visuellen Werte stehen zentral in `frontend/public/tokens.css` als CSS-Variablen, jeweils mit Kommentar, wo sie wirken. Wert ändern, speichern, Seite neu laden (Strg+F5), fertig. Kein Build nötig; im Docker-Betrieb `docker compose up -d --build frontend`.

- **Alle Texte größer oder kleiner:** `--ui-text-scale` (z. B. `1.1` = 10 % größer). Für den Lebenslauf getrennt: `--cv-text-scale`.
- **Einzelne Textgrößen:** `--text-label` (Feldbeschriftungen), `--text-page-title`, `--text-section-title` usw.
- **Abstände und Padding:** `--editor-padding`, `--form-padding`, `--input-padding`, `--button-padding`, `--field-gap-y` usw.
- **Rundungen:** `--radius-card`, `--radius-button`, `--radius-input` usw.
- **Farben:** heller Modus in Abschnitt 6, dunkler Modus in Abschnitt 8. Der Lebenslauf hat eigene Farben (`--cv-…`) und bleibt in beiden Modi hell.

`styles.css` muss man dafür nicht anfassen.

## Tests

```bash
docker compose up -d mongo
cd services/profile-service
pip install -r requirements-dev.txt
set MONGODB_URI=mongodb://localhost:27018   # Linux/macOS: export ...
pytest
# Text-Extraktor (ohne Datenbank):
cd ../text-extractor && pip install -r requirements-dev.txt && pytest
```
