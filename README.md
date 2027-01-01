# firefly-ARC · Employee profiles and project references

Maintain employee profiles in the **Europass format**: the form with all Europass fields is on the left, and the CV fills in live on the right while you type. In the second window, **Project references** (hornet), projects are maintained together and linked to the profiles. The data is stored in **MongoDB Community**.

## Architecture

| Container | Technology | Port | Task |
|---|---|---|---|
| `frontend` | nginx | 3000 | Interface (form + live CV), forwards `/api` to the profile service |
| `profile-service` | Python 3.13, FastAPI | 8010 | Shared backend for employee profiles and project references, API documentation at <http://localhost:8010/docs> |
| `text-extractor` | Python 3.13, FastAPI, pypdf, python-docx | internal | Reads the text from PDF and Word files (.docx) |
| `ollama` | Ollama | internal | Local LLM (default `qwen2.5:7b`), assigns the text to the fields during the import |
| `ollama-pull` | Ollama | – | Downloads the model at the first start and then exits (only locally with Docker Compose; for the cluster see “LLM (local, without internet)”) |
| `mongo` | MongoDB Community 4.4 | 27018 | Database `firefly_arc`, collections `profiles` (standard version) and `profile_versions` (further versions), `project_references` (project references), `translation_log` (lineage of their translations) and `counters` (internal) |
| `langfuse-*` | Langfuse 4 (optional, profile `langfuse`) | 3100 | Tracing of the LLM calls during the import |

## Getting started (recommended: Docker)

Requirement: Docker Desktop and a free Docker account. The base images are [Docker Hardened Images](https://docs.docker.com/dhi/) from `dhi.io` and need a sign-in.

```bash
docker login dhi.io           # once, with your Docker ID
docker compose up -d --build
```

Then open in the browser: <http://localhost:3000>

- Ports taken? Copy `.env.example` to `.env` and change `FRONTEND_PORT`, `PROFILE_SERVICE_PORT` or `MONGO_PORT`. Service and MongoDB can only be reached from this computer (127.0.0.1).
- The data is in the Docker volume `mongo-data` and is kept across restarts.
- Changing from MongoDB 8 to 4.4: MongoDB 4.4 cannot open data written by MongoDB 8 and then does not start. First back up existing profiles with `mongodump`, empty the volume with `docker compose down -v` and restore them with `mongorestore` after the start. Without important data, `docker compose down -v` is enough. In the cluster, the same applies to the volume of MongoDB.
- At the first start, `ollama-pull` downloads the language model (approx. 4.7 GB) into the volume `ollama-home`. Progress: `docker compose logs -f ollama-pull`. Until the download is finished, the import reports that the model has not been loaded yet.
- Changing from a version before the hardened images: the model is downloaded once more into the volume `ollama-home`. The old volume (`docker volume ls`, name ends with `_ollama-data`) can be deleted.
- Stop: `docker compose down` (data is kept). Delete everything including data: `docker compose down -v`.

## Languages

The interface is available in German and English, in both windows. The switch DE/EN in the header selects the language, and the browser remembers it. Without a choice, firefly follows the language of the browser. Switching keeps everything that has been typed.

- **My profile:** the switch also selects which version of the CV you edit, German or English. The two versions are stored separately, and “Translate profile to English” or “Translate profile to German” fills one from the other (see “Features”).
- **Project references:** the switch changes the interface, the selection lists, the messages of the server, numbers and dates. Descriptions are translated in both directions, see “Translation of the entries”. Names stay as people wrote them, and selection values such as `Energie` or `Vertraulich` are stored in German. The Word fact sheet and the exports stay in German.

German is the language in the code. For “My profile”, the English texts are in `frontend/public/en.js` (used by `t()` in `i18n.js`). For “Project references” they are in `frontend/public/hornet/lang-en.js`; `frontend/public/lang.js` applies them to the area `#hornet`, except for elements with `translate="no"`. `services/profile-service/tests/test_lang.py` fails if a text of this window or a message of its server has no English version.

### Translation of the entries

In the project references, German and English have equal rank. Whoever changes a text in one language makes it the source, and the connected LLM overwrites the other version in the background. A translation never starts another one.

- **Fields:** project description, initial situation, challenges, solution and other information. Entries of fewer than three words are the same in both languages. Names, department codes and links are not translated.
- **Without a model:** the text is saved, the other version stays as it was and is marked “Übersetzung ausstehend” (translation pending). The service tries again after every save and every 5 minutes. Texts from before this function count as German and are translated the same way.
- **Check:** an answer that is empty, far too long or short, or that has lost a number is rejected, and the translation stays pending until the next restart or change.
- **Lineage:** every translation is recorded in the collection `translation_log` with source, translation, direction, time, model, prompt version and person. The fact sheet shows it under “Übersetzungen” (translations), the API under `GET /api/referenzen/{id}/uebersetzungen`. The server log contains direction, model and prompt version, but never a text. If a reference is deleted, its entries are deleted as well.
- **API:** the header `X-Language: de` or `en` sets the language of the texts in requests and answers, without it German applies. On `PUT`, the list `geaendert` names the fields that were really changed. Search, exports, the Word fact sheet and the profiles use the German version. Corrections, wording suggestions and values read from a document come in the language of the form.

The **CV** is different: its German and English versions are maintained separately, and a translation only happens on click (see “Translate the whole profile”). A CV is personal data, so its lineage contains no text: the collection `profile_translations` holds one entry per click with direction, time, model, prompt version, person and number of texts. It is shown under “Bisherige Übersetzungen” (previous translations) and at `GET /api/translations`, only for the person the CV belongs to. The server log says nothing about it.

The rules and the prompt are in `app/bilingual.py`, the storage is in `app/hornet/uebersetzung.py`.

## Dummy data for trying things out

15 fictitious profiles (German and English) and 20 fictitious project references, some of them linked to each other. They are never created on their own:

```bash
docker compose exec profile-service python -m app.demo laden       # create or reset
docker compose exec profile-service python -m app.demo entfernen   # delete again
```

In the cluster: `kubectl -n <namespace> exec deploy/firefly-arc-profile-service -- python -m app.demo laden`.

The identifiers start with `demo-`, the reference numbers with `hornet-arc-demo-`; other data is not touched. Without a sign-in, you open a profile with, for example, <http://localhost:3000/?user=demo-miriam-falkenrath>; with the app portal, admins see all of them under “All profiles”. The data is in `services/profile-service/app/demo_data.json`.

## Getting started without Docker

Requirement: Python ≥ 3.11 and a running MongoDB Community on `localhost:27017`.

```bash
cd services/profile-service
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
# Here the service also delivers the frontend:
set STATIC_DIR=..\..\frontend\public   # Linux/macOS: export STATIC_DIR=../../frontend/public
uvicorn app.main:app --port 3000
```

Configuration through environment variables: `MONGODB_URI`, `MONGODB_DB`, `STATIC_DIR`, `CORS_ORIGINS`, `USER_HEADER`, `DEFAULT_USER_ID`, for the import `EXTRACTOR_URL` (default `http://localhost:8001`), `LLM_PROVIDER`, `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT`, `LLM_MAX_TOKENS`, `LLM_RESPONSE_FORMAT`, `LLM_VERIFY_TLS`, `PROOFREAD_TIMEOUT`, for taking over data from the former hornet `HORNET_URL`, `HORNET_TIMEOUT`, `HORNET_VERIFY_TLS`, for tracing `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `LANGFUSE_CAPTURE_CONTENT`. The text extractor is started in the same way with `uvicorn app.main:app --port 8001` in `services/text-extractor`.

## Features

- **My profile:** Every employee sees and edits only their own profile. Admins can additionally read all profiles (see “Who is signed in?”).
- **Several profile versions:** Besides the version “Standard” you can create further named versions, e.g. per proposal or audience, and switch between them in the bar above the form. You must state what the version does differently. A new version starts as a copy of the current form and is independent afterwards: changes, also to name and photo, only apply to the open version. Name and difference can be changed, and all versions except “Standard” can also be deleted. At most 50 versions per person.
- **German / English:** With the switch DE/EN at the top you maintain two versions of the CV. Form and preview change language as well. Name and photo apply to both versions. If one version is still empty, you can use the other one as a template or have it translated.
- **Form** with the Europass sections: personal information (academic title, first/last name, position, photo, nationality, “About me”), work experience, education and training (incl. thesis), language skills (CEFR grid A1–C2), digital skills (free text), projects, publications, certificates, conferences, memberships, other (free text, e.g. special interests, wishes for training and projects).
- **Live preview** in A4 layout; empty sections are hidden. Descriptions with several lines become bullet points.
- **Translate the whole profile:** Press “Translate profile to German” or “Translate profile to English” above the form, whichever language is selected at the top right. The form switches to that version, and the language model fills it with a first draft from the other one. If the version already has content, the app asks before replacing it. “Discard draft” brings back the previous state, and nothing is saved until you press “Save”. If the other version is empty, the information of the target version itself is translated, also only after confirmation. Name, photo, periods, links, information from hornet and proper names (`properName: true` in `schema.js`, e.g. employers) stay unchanged.
- **Import a CV (initial load):** Upload your existing CV as a PDF or Word file (.docx). The text extractor reads the text, a local LLM assigns it to the fields and creates the German and the English version. The result appears in the form and is only stored with “Save”. Contact details, hobbies etc. are deliberately not taken over; professional interests and wishes for training and projects go under “Other”. Scanned PDFs without text recognition and old .doc files do not work.
- **Link projects from hornet:** In the section “Projects” you search for the project in the project references and link it. Title, client, period and description come from there; you only fill in your own contribution following STAR (situation, task, action, result).
- **Maintain project references:** see “Project references (hornet)”.
- **Suggested corrections while typing:** After a short pause in typing, the language model checks the changed line for typing mistakes and grammar, in German or English depending on the version. Suggestions are shown below the field and can be applied (Ctrl+Z works) or discarded; nothing is changed automatically. Fields with several lines and fields with `proof: true` in `schema.js` are checked, so no names, companies or places. For nationality and mother tongue this also applies to entries already confirmed with Enter (without Ctrl+Z there). It can be switched off with the checkbox above the form (per browser).
- **Download the CV as PDF, ODT or YAML:** The menu “Download” at the top right creates the file in the selected language, with the content of the preview, including changes that are not saved yet. The ODT file can be edited further in LibreOffice and Word. The YAML file contains the same information as data, with the field names of the data model, without the photo and without internal details of linked project references. “Print” in the same menu opens the print dialogue of the browser (only the CV is printed).
- **View the data model:** “Data model” in the header shows the ER diagram in crow's foot notation (a click enlarges it) and the matching YAML file, also for download. The YAML file is a JSON Schema against which data can be checked, e.g. before an initial load. After changes to `frontend/public/datenmodell.yaml`, create the diagram again with `python docs/er-diagramm.py`.
- **Release notes:** The info icon next to the version number opens the news of every version. They are maintained in German and English in `frontend/public/release-notes.js`; the topmost entry also determines the version number in the header.
- Save with **Ctrl+S**; warning about unsaved changes.

## Who is signed in?

Every identifier has its own profile with one or more versions, and nobody can change other people's profiles. Where the identifier comes from depends on the operation:

- **With the app portal (`PORTAL_URL` set):** The sign-in at the [app portal](https://github.com/LilianDK/app-portal) applies. The browser sends its session cookie, and the profile service uses it to ask the portal (`GET /api/me`) for name and role. The identifier cannot be chosen in the browser; `?user=` and `X-User-Id` are ignored. Without a valid sign-in the service answers with 401, and with 503 if the portal is not reachable. Portal and firefly must be on the same domain (e.g. `/` and `/firefly`). Changes to users take effect after at most 30 seconds.
- **Without a sign-in (default, only for trying things out):** The identifier comes unchecked from the header `X-User-Id` (name can be changed with `USER_HEADER`), otherwise from `DEFAULT_USER_ID` (default: `mitarbeiter`). To try out several employees: <http://localhost:3000/?user=anna>; the browser remembers the identifier. There are no admins here, because anyone could claim to be one.

**Admin view:** Anyone with the role `admin` in the portal (`python server/users.py add <name> --admin`) sees the switch “Admin mode” at the top, off at first and remembered in the browser. Switched on, it shows the menu “Admin”. The switch only shows and hides functions; the profile service checks the role. “All profiles” shows one row per person with the version maintained last, the date of the last change and a hint if there are several versions. A click on the name shows the CV. Admins can only read other people's profiles, and every access is recorded in the log of the profile service. “Labels and lists” maintains the field names and selection lists of the project references, see “Project references (hornet)”.

Locally with the portal: start `python server/server.py` in the portal repository and set `PORTAL_URL=http://host.docker.internal:8097` and `PORTAL_LOGIN_URL=http://localhost:8097/login` in `.env`.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/me` | Your own profile (`{ownerId, de, en, createdAt, updatedAt}`), 404 as long as nothing is stored |
| PUT | `/api/me` | Create or replace your own profile, body `{de: {...}, en: {...}}` |
| GET | `/api/me/versions` | Your own versions without content, answer `{versions: [{id, name, difference}]}`; `standard` is the profile from `/api/me` |
| POST | `/api/me/versions` | Create a version, body `{name, difference, de, en}` |
| GET, PUT | `/api/me/versions/{id}` | Read or replace the content of a version, body `{de, en}` |
| PATCH | `/api/me/versions/{id}` | Change name and difference, body `{name, difference}` |
| DELETE | `/api/me/versions/{id}` | Delete a version (not `standard`) |
| GET | `/api/session` | Who is signed in? Answer `{user, admin, loginUrl}`, without a sign-in `user: null` |
| GET | `/api/admin/profiles` | Admins only: `{profiles: [{ownerId, name, jobTitle, updatedAt, versions}]}`, most recently maintained first |
| GET | `/api/admin/profiles/{ownerId}` | Admins only: version of a person maintained last, read-only |
| GET | `/api/begriffe` | Current labels and selection lists of the project references in both languages |
| GET | `/api/admin/begriffe` | Admins only: additionally revision, delivered labels and how often an entry is used |
| PUT | `/api/admin/begriffe/bezeichnungen` | Admins only: change labels, body `{revision, eintraege: {key: {de, en}}}`, 409 if someone else has saved in the meantime |
| PUT | `/api/admin/begriffe/{klassifizierung\|themen\|kritis}` | Admins only: change a selection list, body `{revision, eintraege: [{id, de, en, aktiv}]}`. Renames an entry in all references |
| POST | `/api/lebenslauf.pdf`, `/api/lebenslauf.odt` | Create the CV as a file from the content of the preview (format: `app/lebenslauf/models.py`), stores nothing |
| POST | `/api/me/import` | Upload a CV (multipart, field `file`), answer: draft profile `{de, en}`, stores nothing. If it takes longer than 5 seconds: 202 with `{auftrag: id}` |
| GET | `/api/auftraege/{id}` | Fetch the result of your own job (CV import, reading a document, translation, wording, corrections), 202 while it is still running |
| POST | `/api/translate` | Translate the texts of a section, body `{lang, texts: {name: text}, source, run}` with `lang` as the target language, answer `{texts}`. Stores no text, only the lineage, one entry per `run` |
| GET | `/api/translations` | Lineage of the translations of your own CV: `{source, target, count, model, prompt_version, at, user}`, without texts |
| POST | `/api/formulierungen` | Turn notes for a field of a project reference into proper wording, body `{feld, text}`, answer `{vorschlaege: [{fassung, text, neueZahlen}]}`, stores nothing |
| POST | `/api/proofread` | Check one line, body `{lang, text}`, answer `{corrections: [{start, end, original, replacement}]}`, stores nothing |
| GET | `/api/hornet/projects?q=…` | Search project references for the profile, answer `{projects, total}` (at most 20 matches) |
| POST | `/api/hornet/projects/lookup` | Current state of linked projects, body `{ids}`, answer `{projects, missing}` |
| GET, POST | `/api/referenzen` | List project references (`?q=…&einheit=PT`) or create one |
| GET, PUT, DELETE | `/api/referenzen/{id}` | Read, replace, delete a reference |
| GET | `/api/referenzen/{id}/uebersetzungen` | Lineage of the translations of a reference, newest first |
| GET | `/api/referenzen/{id}/steckbrief.docx` | One reference as a Word file |
| POST | `/api/steckbriefe.docx` | Several references in one Word file, body `{ids}` |
| POST | `/api/dokument-auslesen` | Suggest form values from PDF/Word (multipart, field `file`), answer `{felder}` or 202 as with the CV import, stores nothing |
| GET | `/api/pflege/abteilungen` | Department codes, used or added, with the number of references |
| POST | `/api/pflege/abteilungen` | Add a code, body `{kuerzel}`, 409 if it already exists |
| DELETE | `/api/pflege/abteilungen?kuerzel=…` | Delete a code that no reference uses, otherwise 409 |
| POST | `/api/pflege/abteilung-umbenennen` | Change a code in all references, body `{alt, neu}` |
| GET | `/api/export.ods`, `/api/export.yaml`, `/api/export.csv`, `/api/export.json` | All references as a file |
| POST | `/api/import` | Create references in the format of the JSON export; they get new numbers |
| GET | `/api/uebernahme` | Is the takeover from the former hornet still pending? Answer `{offen}` |
| GET | `/api/status` | Text extractor and LLM reachable? Answer `{ok, extractor, llm}` |
| GET | `/api/health` | Database check |

## Project references (hornet)

hornet used to be a separate application and is now the second window of firefly: “Project references” in the header, directly reachable through `#referenzen` (e.g. `/firefly/#referenzen`). Profiles and references share profile service, database, sign-in and AI connection.

- **Maintain references:** create, edit, delete, search by keywords, filter, sort. A PDF or Word file prefills the form, and nothing is saved until you have checked it. Suggested corrections work as in the profile.
- **Improve wording:** Project name, description, initial situation, challenges, solution and other information can be filled in roughly. “✦ Improve wording” at the field then suggests up to three versions (concise, factual, professional) that suit the purpose of the field. The text only changes with “Apply”, and your own text can be restored. Numbers that are not in the notes are marked. What belongs in which field is written as an instruction in `app/hornet/formulierung.py`.
- **Pass on:** individual or bookmarked references as Word fact sheets, all of them as a spreadsheet (ODS for LibreOffice and Excel) or YAML under “Export all”, regardless of search and filters. CSV and JSON are available through the API. ODS and CSV use the maintained field names as column headings, YAML and JSON the fixed field names of the data model.
- **Data maintenance:** add department codes, rename a code in all references, delete unused codes. Admins can also change the name of the field here, in German and English.
- **Who may do what?** Everyone who is signed in sees, changes and deletes all references, including confidential ones. Without the app portal there is no sign-in, and this then applies to everyone who can reach firefly.
- **Link to the profile:** The project entry in the profile contains the identifier of the reference, a copy of the information for the CV and your own contribution (`star`). When the profile is loaded and when you switch back to the profile, the information is refreshed; if the reference has been deleted, the last state remains.
- **Confidential projects:** For “Confidential” or “Strictly confidential”, client and description are neither stored in the profile nor shown in the CV. The title can then be changed for the CV.
- **Two languages:** A linked project is also added to the other version if that already has content. References are written in German, so the description is left out in the English CV, and the title can be changed there.
- Projects without a reference are still created by hand in the profile. The CV import leaves linked projects as they are.

### Labels and selection lists

Admins change the names of the fields and the lists of classifications, topics and critical infrastructure sectors under “Admin” → “Labels and lists”, in German and English. Changes apply at once and without a new image.

- **Rename:** The service replaces the name in all references. Imports and open forms with the former name still find the right entry.
- **Hide and delete:** Hidden entries can no longer be selected, existing references keep them. Only entries that an admin has added and that no reference uses can be deleted. “Intern” and “Kein KRITIS” apply if nothing is specified and cannot be hidden.
- **Confidentiality** does not depend on the name: only the two delivered classifications “Öffentlich” and “Intern”, whatever they are called now, let client and description into the CV. Every classification added later counts as confidential.
- What applies without changes is in `services/profile-service/app/hornet/labels.py`; the collection `reference_settings` only contains the changes.

The link to SharePoint is no longer part of a reference. Links stored earlier stay in the database until they are deleted there, but neither the interface nor the API shows them.

### Changing from the standalone hornet

At startup, the profile service takes over all references from the former hornet once; it only reads there. Identifiers and numbers stay the same, so existing links in the profiles remain correct.

1. Leave the former hornet running and update firefly. Address through `HORNET_URL`:

   | Operation | Default |
   |---|---|
   | Docker Compose | `http://host.docker.internal:38471` (hornet on the same computer) |
   | Without Docker | empty (no takeover) |
   | Helm chart (`hornet.url`) | `http://hornet-arc-hornet-arc.hornet-arc.svc` |
   | Cluster (`values-prod.yaml`) | `http://hornet-arc-hornet-arc.ldk-dev.svc` |

2. Check under “Project references” whether everything is there. As long as the takeover is pending, a notice is shown; the service tries again every minute. Afterwards the log contains “… Projektreferenzen aus dem bisherigen hornet übernommen”.
3. From now on, only maintain references in firefly: later changes in the old hornet no longer arrive. Switch off the old hornet and empty `HORNET_URL`.

On Linux, the old hornet container can only be reached from firefly if it is not bound to 127.0.0.1 alone (set `HORNET_BIND` there). Further settings: `HORNET_TIMEOUT`, `HORNET_VERIFY_TLS`.

## CV import: which LLM?

The AI connection only comes from the environment of the profile service: in the cluster from the Argo CD manifest (see “LLM (local, without internet)”), locally from `.env`. It cannot be changed in the interface. A setting stored there earlier (MongoDB collection `settings`) is no longer read. The status line above the form (`GET /api/status`) shows whether text extractor and LLM are reachable; it only asks for the list of models, not the model itself.

The default is a local model through Ollama, so the data does not leave the computer. Settings in `.env` (see `.env.example`):

- `OLLAMA_MODEL`: default `qwen2.5:7b`. Faster but less accurate: `qwen2.5:3b`. More accurate but needs more RAM: `qwen2.5:14b`. After a change, run `docker compose up -d`, and `ollama-pull` downloads the new model.
- Without a graphics card, an import with `qwen2.5:7b` takes one to several minutes depending on the computer (two passes: German and English). With an NVIDIA graphics card, enter the image `dhi.io/ollama:0-debian13-cuda` for the service `ollama` in `docker-compose.yml` and uncomment the `deploy` block.
- If Ollama already runs directly on Windows: `OLLAMA_URL=http://host.docker.internal:11434`.

### Speed of the suggested corrections

Only one check runs per browser at a time; if you keep writing, the outdated request is cancelled in the LLM as well. After an error or timeout (`PROOFREAD_TIMEOUT`, default 90 seconds, in the chart `llm.proofreadTimeout`), checking pauses for one minute and the form stays usable. Without a graphics card, a check with `qwen2.5:7b` takes a noticeable time; a server with a graphics card or a smaller model makes it smooth. If an import is running on the same Ollama, the suggestions wait. The checks do not appear in Langfuse.

### Connecting your own local LLM

Instead of the Ollama provided, any LLM server with an **OpenAI-compatible API** (`/v1/chat/completions`) can be connected, e.g. LM Studio, vLLM, llama.cpp server, LocalAI or an existing Ollama. The server can run on the same computer or in your own network. A public cloud API is not intended; the defaults only point to your own computer.

In `.env`:

```bash
LLM_PROVIDER=openai
LLM_BASE_URL=http://host.docker.internal:1234/v1   # address of the server incl. /v1
LLM_MODEL=qwen2.5-7b-instruct                       # model name as the server lists it under /v1/models
```

Then run `docker compose up -d profile-service`. From inside the container, `host.docker.internal` is your own computer (Windows, macOS and Linux).

| Server | `LLM_BASE_URL` (server on the same computer) | Note |
|---|---|---|
| LM Studio | `http://host.docker.internal:1234/v1` | Start the server under “Developer”, load a model |
| vLLM | `http://host.docker.internal:8000/v1` | `vllm serve <model>` |
| llama.cpp | `http://host.docker.internal:8080/v1` | `llama-server -m model.gguf` |
| Ollama (existing) | `http://host.docker.internal:11434/v1` | Alternatively `LLM_PROVIDER=ollama` with `OLLAMA_URL` |
| Server in the network | e.g. `http://llm.intern:8000/v1` | Set `LLM_API_KEY` if needed |

Further settings:

- `LLM_API_KEY`: only if the server requires a key (sent as `Authorization: Bearer …`).
- `LLM_RESPONSE_FORMAT`: default `json_schema`; the model then has to deliver exactly the profile schema. If the server reports an error because it does not know JSON Schema, set `json_object` or `none`; the schema is then in the prompt.
- `LLM_TIMEOUT` (seconds per language pass, default 600) and `LLM_MAX_TOKENS` (default 8192).
- The import requests the answer as a stream, so proxies in front of the LLM server do not cut idle connections. If a request is cut off anyway, the import repeats it in four shorter parts.
- `LLM_VERIFY_TLS`: default `true`; `false` only for self-signed certificates in your own network.
- As with Ollama, the import runs in two passes (German and English). Models with a thinking phase (`<think>…</think>`) are supported, and the thinking part is discarded.
- If you then do not need the Ollama provided, start without Ollama and without downloading a model: `docker compose up -d --scale ollama=0 --scale ollama-pull=0`.

## Docker images (Docker Hub)

The three images of this project are in **one** Docker Hub repository `<namespace>/firefly-arc`, one tag per service: `firefly-arc:profile-service`, `firefly-arc:text-extractor`, `firefly-arc:frontend`. Versioned states carry the version in the tag, e.g. `firefly-arc:profile-service-0.5.0`.

**Hardened:** The images build on Docker Hardened Images (`dhi.io/python`, `dhi.io/nginx`). They contain neither a shell nor a package manager and run as user 65532 instead of root. `docker compose exec … sh` therefore does not work; use `docker debug` or `kubectl debug` for troubleshooting. MongoDB stays with the official image because there is no hardened 4.4.

**Use the finished images** (without building): by default, `docker compose pull` gets them from `schiggyldk/firefly-arc` (different namespace: `DOCKERHUB_NAMESPACE` in `.env`; for a specific version also e.g. `IMAGE_TAG_SUFFIX=-0.5.0`):

```bash
docker compose pull profile-service text-extractor frontend
docker compose up -d
```

**Build and upload yourself:**

```bash
docker login
docker login dhi.io
docker compose build profile-service text-extractor frontend
docker compose push profile-service text-extractor frontend
```

Automatically: the GitHub workflow `.github/workflows/docker-publish.yml` tests on every push and pull request, builds the images and starts them as a trial, builds the images on every push to `main` (tags `profile-service` etc.) and for version tags `v*` (e.g. `v0.5.0` → `profile-service-0.5.0`) and uploads them for `linux/amd64` and `linux/arm64`. For this, create the secrets `DOCKERHUB_USERNAME` (Docker Hub user name, also the namespace) and `DOCKERHUB_TOKEN` (access token from hub.docker.com with write permission, also used to sign in at `dhi.io`) in the GitHub repository under *Settings → Secrets and variables → Actions*.

## Kubernetes with Argo CD (Helm)

For operation in the cluster there is the Helm chart [`charts/firefly-arc`](charts/firefly-arc), structured as with the app portal: Argo CD syncs `values-prod.yaml`, rollback = Git revert.

```
 push to main ──▶ docker-publish.yml: build images ──▶ schiggyldk/firefly-arc:<service>-sha-xxxxxxx
                     └─ deploy: writes the new tags into charts/firefly-arc/values-prod.yaml (commit)
              ──▶ chart.yml: helm lint/template with values-prod.yaml

 Argo CD syncs charts/firefly-arc + values-prod.yaml ──▶ namespace firefly-arc:
   HTTPRoute/ListenerSet (platform) ─▶ frontend (nginx) ─▶ profile-service ─▶ text-extractor
                                                                  ├─▶ mongodb (StatefulSet + volume)
                                                                  └─▶ ollama (deployment + volume, model from the model image)
```

**Setup in Argo CD (UI):** *+ New App*

| Field | Value |
|---|---|
| Application Name | `firefly-arc` |
| Project | `default` (or your project) |
| Sync Policy | Automatic, Prune Resources, Self Heal |
| Sync Options | Auto-Create Namespace |
| Repository URL | `https://github.com/LilianDK/firefly-ARC.git` |
| Revision | `main` |
| Path | `charts/firefly-arc` |
| Cluster URL | `https://kubernetes.default.svc` |
| Namespace | `firefly-arc` |
| Helm → Values Files | `values-prod.yaml` |

[`argocd/application.yaml`](argocd/application.yaml) is the same as YAML. The images are public, so no pull secret is needed.

**Making it reachable:** As with the app portal, the platform creates the HTTPRoute; the target is the service `firefly-arc-frontend`, port 80. If the route expects a different name (currently `firefly-arc-firefly-arc`), `service.aliases` creates an additional service with this name. Everything that waits for the language model runs as a job in the background and the interface asks for the result, so the timeout of the route only has to be longer than 5 seconds. Alternatively, the chart creates the route itself (`httpRoute.enabled`, `parentRefs`, `hostnames`).

**Adding it to the app portal:** firefly-ARC is already in `charts/app-portal/values-prod.yaml` there (area ARC). As soon as the address is fixed, only change `url` of the tile `firefly` to it.

**LLM (local, without internet):** The cluster needs no internet access. The default is the Ollama provided with `qwen2.5:7b` (volume 20 Gi, slow without a graphics card; GPU through `ollama.resources.limits` and `ollama.nodeSelector`/`tolerations`). The model gets into the volume in one of these ways, without a download from the cluster:

1. **Model image (default in `values-prod.yaml`):** The workflow [`ollama-model.yml`](.github/workflows/ollama-model.yml) builds an image with the model already loaded on GitHub (`schiggyldk/firefly-arc:ollama-model-qwen2.5-7b`, approx. 5 GB). An init container copies it into the volume at startup. Different model: start the workflow under *Actions → Ollama-Modell-Image → Run workflow* with the model name, then adjust `llm.ollama.model` and `ollama.modelImage.tag`.
2. **Prefilled volume:** set `ollama.persistence.existingClaim` to a PVC that already contains the Ollama model directory (`blobs/`, `manifests/`), `ollama.modelImage.enabled: false`.
3. **Existing LLM server in your own network** (Ollama through `llm.ollama.url` or OpenAI-compatible such as vLLM):

```yaml
llm:
  provider: openai
  openai:
    baseUrl: http://vllm.llm.svc:8000/v1
    model: qwen2.5-7b-instruct
ollama:
  enabled: false
```

Short form for parameters in the Argo CD manifest (`spec.source.helm.parameters`); `llm.baseUrl` automatically switches to `provider: openai`:

```yaml
helm:
  parameters:
    - name: llm.baseUrl
      value: https://ai-models.intern/api/v1
    - name: llm.model
      value: gemma-4-31B-it
    - name: llm.verifyTls              # only for self-signed certificates
      value: "false"
    - name: llm.openai.responseFormat  # only if the server does not know response_format
      value: none
```

An API key goes into the secret as `LLM_API_KEY`, not into the manifest.

The former download job (`ollama.pull.enabled`) is off by default; it needs internet access.

**Registry:** All images (firefly-arc, Ollama, model image, MongoDB) come from `global.imageRegistry` if it is set (e.g. a Harbor mirror in your own network), otherwise from Docker Hub. Credentials through `imagePullSecrets`.

Only models operated locally or in your own network are entered, no public cloud services.

**Database:** MongoDB runs without a password. A NetworkPolicy therefore only lets the profile service access the database (`mongodb.networkPolicy.enabled`, default `true`). It only takes effect if the network plugin of the cluster implements NetworkPolicies. Access from the pod itself (`kubectl exec`, e.g. for `mongodump`) remains possible.

**Secret values** do not belong in the values (the repository is public). They come from the secret `firefly-arc-env`, which is created by hand; without the secret, the pods still start. Possible keys: `LLM_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `MONGODB_URI` (only with `mongodb.enabled: false`, i.e. an existing database):

```bash
kubectl -n firefly-arc create secret generic firefly-arc-env \
  --from-literal=LANGFUSE_PUBLIC_KEY=pk-lf-… --from-literal=LANGFUSE_SECRET_KEY=sk-lf-…
```

Then run `kubectl -n firefly-arc rollout restart deploy/firefly-arc-profile-service` so that the service reads the values.

**Sign-in:** Without further settings, everyone shares the profile `auth.defaultUserId`. So that everyone only sees their own profile, set the parameter `auth.portalUrl` in Argo CD to the service of the app portal (name in the app tree of the portal):

```yaml
helm:
  parameters:
    - name: auth.portalUrl
      value: http://app-portal   # different namespace: http://app-portal.<namespace>.svc
```

The profile shared so far stays stored but is then only visible to admins. Alternatively, a login proxy can set the identifier as a header: then `auth.defaultUserId: ""` and, if needed, `auth.userHeader`. The proxy must overwrite a header sent by the browser.

Check the chart:

```bash
helm lint charts/firefly-arc -f charts/firefly-arc/values-prod.yaml --strict
helm template firefly-arc charts/firefly-arc -f charts/firefly-arc/values-prod.yaml
```

## Tracing with Langfuse

Every CV import can appear as a trace in [Langfuse](https://langfuse.com): who imported, how long the text extraction took, which model ran, which prompts and answers, how many tokens, where an error occurred. Without keys, tracing is off and the service behaves as before.

Structure of a trace `lebenslauf-import` (user = employee identifier, tags `import` and the LLM provider):

- `text-extraktion`: call to the text extractor
- `llm-zuordnung-de` and `llm-zuordnung-en`: generations with model, parameters, prompt, answer and tokens
- `nachbearbeitung`: cleaning up the draft

**Start Langfuse locally alongside** (data stays on the computer):

1. Copy the Langfuse lines from `.env.example` into `.env` and set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_ADMIN_PASSWORD`. You can choose the keys freely (`pk-lf-…` / `sk-lf-…`); at the first start, Langfuse uses them to create the project “firefly-ARC” and the admin access.
2. `docker compose --profile langfuse up -d --build`
3. Open <http://localhost:3100>, sign in with `LANGFUSE_ADMIN_EMAIL` (default `admin@firefly.local`) and the password, import a CV and look under “Tracing”.

Without `--profile langfuse`, Langfuse does not start; the profile service then still tries to send, which does no harm. Langfuse additionally needs Postgres, ClickHouse, Redis and MinIO (approx. 2–3 GB of RAM). The passwords of these services in `docker-compose.yml` are only meant for local operation.

**Existing Langfuse or Langfuse Cloud:** Enter the keys from the project settings there and set `LANGFUSE_BASE_URL` (e.g. `https://cloud.langfuse.com`). CV texts then go to this service. With `LANGFUSE_CAPTURE_CONTENT=false`, no contents (CV text, file name, prompts, answers) are transferred, only sequence, duration, model, tokens and errors.

## Structure

```
docker-compose.yml
charts/firefly-arc/          Helm chart for Argo CD (values-prod.yaml = cluster values)
argocd/application.yaml      Argo CD application for reference
ollama-model/Dockerfile      image with the model already loaded (cluster without internet)
frontend/                    interface (static, no build step) + nginx
  public/schema.js           Europass fields – controls form and preview
  public/app.js              entry point: load, show, save, import the open profile
  public/profile.js          profile object: create empty, align loaded profiles, prepare for saving
  public/form.js             form: sections and list entries
  public/fields.js           individual input fields (keywords in tags.js, photo in photo.js)
  public/api.js              access to the profile service
  public/storage.js          local storage in the browser
  public/proofread.js        suggested corrections while typing (text work in proofread-text.js)
  public/translate.js        translate the whole profile: buttons, sequence, insert the draft (collecting texts in translate-texts.js)
  public/project-search.js   search project references in the profile
  public/linked-projects.js  keep linked project references in the profile up to date and show them
  public/hornet/             window “Project references” (entry point view.js, look hornet.css, English texts lang-en.js)
    formular.js, felder.js   form: sequence and input fields (validation in pruefung.js)
    tabelle.js, filter.js    table, search, filters, sorting
    steckbrief.js            fact sheet of a reference
    panels.js                open and close side panels
  public/views.js            switch between “My profile” and “Project references”
  public/versions.js         switch, create, edit, delete profile versions
  public/datenmodell.yaml    data model: collections, documents, fields (JSON Schema as YAML)
  public/data-model.js       view the data model: ER diagram and YAML
  public/europass.js         explanation of the term “Europass format” in the introduction
  public/firefly.js          firefly that follows the mouse
  public/img/favicon.svg     firefly as favicon
  public/dom.js              helpers for building DOM elements (html.js: insert text into HTML)
  public/status.js           status line: text extractor and LLM reachable?
  public/preview.js          CV preview
  public/cv-document.js      reads the preview for the download as PDF or ODT
  public/cv-data.js          information of the CV for the download as YAML
  public/i18n.js             language, date formats (static-text.js: labels in index.html)
  public/en.js               English labels for form and CV
  public/lang.js             applies the English texts to the window “Project references”
  public/tokens.css          design tokens: colours, fonts, text sizes, spacing (change the look here)
  public/styles.css          structure of the building blocks, reads all values from tokens.css
docs/er-diagramm.py          draws the ER diagram for the interface from datenmodell.yaml
sbom/                        software bill of materials (SBOM) and its script
services/profile-service/    Python microservice (FastAPI + PyMongo Async)
  app/main.py                structure of the application
  app/routes/                REST endpoints: profile and import, versions, admin view, writing aids, project references, status
  app/auth.py                sign-in through the app portal, roles
  app/profiles.py            validation, output and saving of a profile
  app/db.py                  MongoDB connection
  app/lebenslauf/            CV as a PDF (ReportLab, font Open Sans under the OFL) and ODT file, download as YAML
  app/hornet/                project references: validation, saving, Word/ODS/YAML/CSV, reading documents, wording suggestions, takeover
  app/llm_settings.py        AI connection: values from the environment, check reachability
  app/llm.py                 shared code for LLM requests, text requests for the writing aids
  app/json_schema.py         building blocks for the answer schemas of the LLM
  app/jobs.py                long-running uploads as background jobs, in memory only
  app/uploads.py             check uploaded files and have their text extracted
  app/cv_import.py           CV import: prepare the result of the LLM
  app/cv_llm.py              CV import: request to Ollama or OpenAI-compatible servers
  app/cv_schema.py           CV import: target schema and instruction for the LLM
  app/bilingual.py           entries in two languages: rules, prompt, translation in the background
  app/proofread.py           suggested corrections: instruction and word comparison
  app/translate.py           translation of the texts of a section (German/English)
  app/demo.py                load and remove dummy data (data in demo_data.json)
  app/tracing.py             Langfuse tracing (optional)
  tests/                     API tests (pytest, need a running MongoDB; test_lang.py and test_lebenslauf.py do not)
services/text-extractor/     Python microservice: text from PDF/.docx (POST /extract)
```

New fields are added in `frontend/public/schema.js` (form), in `frontend/public/datenmodell.yaml` (description of the data model, then `python docs/er-diagramm.py`) and, if needed, in `frontend/public/preview.js` (display). The service stores the profile document as it arrives and does not have to be adapted for this.

## SBOM

`sbom/firefly-arc.cdx.json` is the software bill of materials of the whole application in the format CycloneDX 1.6: all container images (own and third-party) with digest, containing the operating system and language packages with version and, as far as known, licence, plus the language model. The Langfuse images are marked as `optional`. The file can be loaded into Dependency-Track, for example.

It describes the state given in `metadata.component.version` (linux/amd64) and is not renewed automatically. After dependencies or images have changed, create it again, with [Syft](https://github.com/anchore/syft) in the `PATH` and signed in at `dhi.io`:

```bash
python sbom/generate.py
```

Not included: test packages (`requirements-dev.txt`) and the GitHub Actions, because they are not delivered. The model image is several GB in size and is therefore entered by hand in `sbom/ollama-model.json`; if it was rebuilt, the script stops with a hint.

## Adjusting the look

All visual values are kept centrally in `frontend/public/tokens.css` as CSS variables, each with a comment saying where they take effect. Change the value, save, reload the page (Ctrl+F5), done. No build is needed; with Docker, run `docker compose up -d --build frontend`.

- **All texts larger or smaller:** `--ui-text-scale` (e.g. `1.1` = 10 % larger). Separately for the CV: `--cv-text-scale`.
- **Individual text sizes:** `--text-label` (field labels), `--text-page-title`, `--text-section-title` etc.
- **Spacing and padding:** `--editor-padding`, `--form-padding`, `--input-padding`, `--button-padding`, `--field-gap-y` etc.
- **Rounded corners:** `--radius-card`, `--radius-button`, `--radius-input` etc.
- **Colours:** light mode in section 6, dark mode in section 8. The CV has its own colours (`--cv-…`) and stays light in both modes.

You do not have to touch `styles.css` for this.

## Tests

```bash
docker compose up -d mongo
cd services/profile-service
pip install -r requirements-dev.txt
set MONGODB_URI=mongodb://localhost:27018   # Linux/macOS: export ...
pytest
# Text extractor (without a database):
cd ../text-extractor && pip install -r requirements-dev.txt && pytest
```
