# Auxzenze Python-app

Flask-app voor het beheren van de doorschakeling. De app gebruikt Flask-Login,
een SQLite-database voor het beheeraccount, Jinja-templates en Tailwind CSS via
de CDN. De Tailwind-kleuren staan in `templates/base.html`.

## Benodigd

- Python 3.11 of hoger
- Een bereikbare BroadSoft/XSI-provider voor het ophalen en wijzigen van de
  doorschakelstatus
- Een verbinding met internet voor Tailwind CSS via de CDN
- Een Resend-account, een geverifieerd afzenderdomein en een API-key voor de
  tweefactorauthenticatie per e-mail

## Lokaal starten

Open een terminal in deze map en voer uit:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Vul in `.env` een willekeurige `SECRET_KEY`, een nieuw sterk
`INITIAL_ADMIN_PASSWORD` (minimaal 12 tekens) en de XSI-instellingen in:

- `XSI_USER` en `XSI_PASSWORD`: BroadSoft-beheerdersaccount
- `XSI_USER_ID`: BroadSoft-gebruiker of callcenter-ID voor de doorschakeling
- `XSI_BASE_URL`: XSI user API-basis-URL (standaard naar de bestaande provider)
- `RESEND_API_KEY`: API-key uit Resend
- `RESEND_FROM_EMAIL`: geverifieerde afzender, bijvoorbeeld
  `Auxzenze <security@voorbeeld.nl>`
- `TWO_FACTOR_EMAIL`: e-mailadres dat de inlogcodes ontvangt

De tweefactorauthenticatie staat standaard aan. Een geldig wachtwoord geeft
geen directe toegang meer: eerst moet een zescijferige code worden ingevoerd.
De code verloopt standaard na 10 minuten. Na vijf pogingen moet opnieuw worden
ingelogd en een nieuwe code kan standaard maximaal eenmaal per minuut worden
aangevraagd.

Gebruik niet de oude hardcoded PHP-inloggegevens. Deel geheimen niet in chat of
in versiebeheer. `.env` en de lokale SQLite-database worden genegeerd door Git.

Maak het eerste beheeraccount en de SQLite-database aan, en start daarna Flask:

```powershell
flask --app app create-admin
flask --app app run
```

Open vervolgens <http://127.0.0.1:5000>. Het beheeraccount wordt niet
automatisch aangemaakt bij het starten van de app.

Voor gebruik achter HTTPS moet `SESSION_COOKIE_SECURE=true` worden ingesteld.
De Flask-ontwikkelserver is alleen bedoeld voor lokaal testen; gebruik voor
productie een WSGI-server en HTTPS.

## Deployment op een eigen Windows-server

Je kunt hieronder kiezen tussen Docker Compose (aanbevolen als Docker
beschikbaar is) en een directe installatie van Python. Houd de PHP-app
beschikbaar totdat de Python-app op de server werkt en de telefoniekoppeling is
gecontroleerd.

### Optie A: Docker Compose

Installeer Docker Engine met de Compose-plugin. Plaats de map `python` op de
server, open een shell in die map en maak de configuratie aan:

```sh
cp .env.example .env
```

Configureer `.env` zoals beschreven in
[Secrets en provider configureren](#2-configureer-secrets-en-provider) hieronder.
Zorg voor een unieke `SECRET_KEY`, een sterk initieel beheerwachtwoord en de
juiste XSI-instellingen. Stel `SESSION_COOKIE_SECURE=true` in wanneer de app
achter HTTPS wordt aangeboden.

Bevat een wachtwoord of andere waarde in `.env` een `$`, zet dan de hele waarde
tussen enkele aanhalingstekens, bijvoorbeeld:

```dotenv
INITIAL_ADMIN_PASSWORD='kies-hier-een-eigen-sterk-wachtwoord'
XSI_PASSWORD='provider-wachtwoord'
```

Compose behandelt `$NAAM` en `${NAAM}` anders als variabele-interpolatie. Zonder
de enkele aanhalingstekens kan een wachtwoord dus gewijzigd worden voordat het
de container bereikt. Zie je `The "..." variable is not set`-waarschuwingen of
`INITIAL_ADMIN_PASSWORD must contain at least 12 characters`, controleer dan de
aanhalingstekens en voer opnieuw uit:

```sh
docker compose run --rm app flask --app app create-admin
```

Bouw de image en maak eenmalig het eerste beheeraccount aan:

```sh
docker compose build
docker compose run --rm app flask --app app create-admin
```

Start de applicatie en controleer de status:

```sh
docker compose up -d
docker compose ps
docker compose logs -f app
```

De huidige Compose-configuratie publiceert de app op poort `8822` en verbindt
haar met het externe Docker-netwerk `npm-network` voor de reverse proxy. Pas
deze instellingen aan als jouw proxy een ander netwerk of poort gebruikt.
Publiceer de app niet rechtstreeks op het internet zonder HTTPS. Tailwind CSS
wordt door de browser vanaf een CDN geladen.

Compose bewaart de SQLite-database in de hostmap `./app-data`, ook wanneer de
container wordt vervangen of bijgewerkt. De container herstelt bij iedere
start de schrijfrechten van deze gemounte map en de bestaande SQLite-database
voor de niet-root-appgebruiker. Hierdoor kan de eigenaar van `app-data` op de
host veranderen naar de containergebruiker. De build sluit `app-data` uit,
zodat de database niet in de Docker-image terechtkomt. Voer voor een update
uit:

```sh
docker compose down
docker compose build
docker compose up -d
```

`docker compose down` verwijdert de container maar laat `./app-data` staan.
Verwijder deze map niet als je de database wilt behouden. Maak regelmatig een
databasebackup; stop voor een eenvoudige bestandsbackup eerst de container en
kopieer daarna `app-data/auxzenze.sqlite`.

Als `create-admin` eerder faalde met `sqlite3.OperationalError: unable to open
database file`, haal de gewijzigde bestanden op en bouw de image opnieuw. De
entrypoint herstelt de permissies van de gemounte databasemap voordat de app
als beperkte gebruiker start:

```sh
docker compose down
docker compose build --no-cache
docker compose run --rm app flask --app app create-admin
docker compose up -d
```

Laat `app-data` intact: deze hostmap bevat de databasebestanden en wordt door
de nieuwe container hergebruikt.

Als Docker meldt
`exec /usr/local/bin/docker-entrypoint failed: No such file or directory`,
terwijl het script wel in de image is gekopieerd, kan het bestand Windows
CRLF-regelafbrekingen hebben. De Dockerfile normaliseert het script tijdens de
build naar Unix LF-regelafbrekingen. Haal de bijgewerkte Dockerfile op en bouw
de image zonder cache opnieuw:

```sh
docker compose build --no-cache
docker compose run --rm app flask --app app create-admin
```

Als de container alleen de Waitress-helptekst toont in plaats van de app te
starten, haal dan ook `serve.py` op. De huidige Dockerfile start Waitress
rechtstreeks via Python, zodat eventuele configuratie- of importfouten als
duidelijke traceback worden weergegeven.

### Optie B: Direct op Windows installeren

De onderstaande stappen zijn voor een server waarop Python 3.11+ is
geïnstalleerd.

### 1. Plaats de applicatie en installeer dependencies

Plaats de map `python` buiten de publieke webroot, bijvoorbeeld in
`C:\Apps\Auxzenze\python`. Open PowerShell in die map:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Configureer secrets en provider

Vul `.env` op de server in. Genereer een nieuwe sleutel, bijvoorbeeld met:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Gebruik de uitvoer voor `SECRET_KEY`. Stel daarnaast in:

- `SESSION_COOKIE_SECURE=true` zodra HTTPS via de reverse proxy is ingeschakeld.
- Een unieke `INITIAL_ADMIN_USERNAME` en sterk `INITIAL_ADMIN_PASSWORD`
  (minimaal 12 tekens). Deze waarden zijn nodig om het eerste account aan te
  maken; bewaar ze niet in versiebeheer.
- De echte `XSI_USER`, `XSI_PASSWORD` en `XSI_USER_ID` voor de provider.
- Eventueel `XSI_BASE_URL` en `XSI_TIMEOUT_SECONDS`.
- `RESEND_API_KEY`, `RESEND_FROM_EMAIL` en `TWO_FACTOR_EMAIL` voor de
  tweefactorauthenticatie. Gebruik een afzender uit een door Resend
  geverifieerd domein; `onboarding@resend.dev` is alleen geschikt om de
  koppeling te testen.

Beperk leesrechten op `.env` tot het account waarmee de app draait. De
standaard `DATABASE_URL=sqlite:///auxzenze.sqlite` bewaart de database in
`instance\auxzenze.sqlite`; die map bevat persistente gegevens en moet bij
updates behouden blijven. De app maakt de map aan als deze ontbreekt.

### 3. Maak het beheeraccount aan

Voer dit eenmalig uit vanuit de applicatiemap, met de virtuele omgeving actief:

```powershell
flask --app app create-admin
```

Het commando maakt de SQLite-tabellen aan en schrijft het account met een
gehashte wachtwoordwaarde. Het account wordt niet bij elke start opnieuw
aangemaakt.

### 4. Start de productie-Wsgi-server

Start Waitress vanuit dezelfde applicatiemap:

```powershell
waitress-serve --call app:create_app --listen=127.0.0.1:8000
```

Configureer Waitress als een Windows-service die automatisch start en onder
een apart, beperkt Windows-account draait. Stel de service-werkmap in op de
applicatiemap, zodat `.env` wordt gevonden. Gebruik niet `flask run` als
productieserver.

### 5. HTTPS en netwerk

Plaats een reverse proxy met een geldig TLS-certificaat vóór Waitress
(bijvoorbeeld IIS met reverse-proxyfunctionaliteit). Laat de proxy HTTPS
afhandelen en doorsturen naar `http://127.0.0.1:8000`. Omdat Waitress alleen
op loopback luistert, is de app niet rechtstreeks vanaf het netwerk bereikbaar;
publiceer poort 8000 niet in de firewall. Stel `SESSION_COOKIE_SECURE=true`
in en herstart de service nadat `.env` is aangepast.

Sta uitgaand HTTPS-verkeer toe naar de geconfigureerde XSI-provider en naar
`api.resend.com`. De pagina laadt Tailwind CSS vanaf een CDN, dus browsers
moeten ook die CDN kunnen bereiken. Controleer na deployment dat je kunt
inloggen met de via Resend ontvangen code en dat zowel de huidige
doorschakelstatus als een wijziging daarvan met de provider werken.

### 6. Updates en backups

Maak vóór een update een backup van `instance\auxzenze.sqlite` en `.env`.
Behoud beide bestanden bij het vervangen van applicatiecode; zet geen
productiesecrets of database in versiebeheer. Stop de service voordat je de
SQLite-database kopieert. Bewaar backups op een toegankelijke, beveiligde
locatie en controleer periodiek of herstel mogelijk is.

## Testen

```powershell
pytest
```

## Azure DevOps CI-pipeline

Bij iedere push naar een branch voert [azure-pipelines.yml](azure-pipelines.yml)
de tests uit en bouwt vervolgens de Docker-image. Selecteer in Azure DevOps
onder **Pipelines** de optie voor een bestaande YAML-pipeline en kies daarna
`azure-pipelines.yml` uit de repository.
