# Belastningsprøve: læseendpoints (T060/T061, KR-004, SC-009)

**Resultat: bestået.** Ved 51 samtidige brugere svarede alle tre målendpoints med p95 langt under to sekunder,
og ingen af de 30.600 målte kald fejlede.

| Endpoint | Målepunkt | Kald | Fejl | p50 | p95 | p99 | Maks. | Andel ≤ 2 s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Ticketliste `GET /api/member/tickets` | ja | 8.988 | 0 | 0,008 s | **0,014 s** | 0,021 s | 0,074 s | 100 % |
| Ticketdetalje `GET /api/member/tickets/{id}` | ja | 9.061 | 0 | 0,006 s | **0,012 s** | 0,019 s | 0,098 s | 100 % |
| Dashboard `GET /api/hq/dashboard` | ja | 600 | 0 | 0,035 s | **0,050 s** | 0,054 s | 0,118 s | 100 % |
| Historikpoll `GET /api/member/tickets/{id}/messages` | nej (belastning) | 11.951 | 0 | 0,007 s | 0,013 s | 0,021 s | 0,067 s | 100 % |

Målet i KR-004 (mindst 95 % af kaldene inden for to sekunder) er vurderet for hvert af de tre endpoints for sig.
Historikpolls er med som normal belastning (plan.md), men er ikke et målepunkt.

## Profil

| | |
|---|---|
| Brugere | 51 samtidige: 50 medlemskonti og én hovedkontorkonto, alle logget ind før opvarmningen |
| Tempo | Én handling pr. bruger pr. sekund (ca. 51 kald/s) |
| Medlemmer | 30 % ticketliste (oftest side 1, page_size 25), 30 % åbn egen ticket, 40 % genhent den åbne tickets mailhistorik |
| Hovedkontor | Henter dashboardet hvert sekund (strengere end frontendens 30 sekunder) |
| Tidsrum | 2 minutters opvarmning (tæller ikke) + 10 minutters måling, 10. december 2026: opvarmning kl. 21.21–21.23, måling kl. 21.23–21.33 |
| Vej | Alle kald gennem nginx (`http://web`) til API'et, som i drift |
| Percentil | Nærmeste rang: p95 er den værdi, som mindst 95 % af kaldene er hurtigere end eller lig med |
| Fejl | Alle svar med anden status end 200 og alle timeouts/forbindelsesfejl tæller som fejl |

## Data

Testdatabasen nulstilles og fyldes med belastningsfixturen (`tests/performance/seed_load.py`), se
[load-fixture.md](load-fixture.md):

| Konti | Forespørgsler | Tickets | Mails |
|---:|---:|---:|---:|
| 51 | 3.000 | 5.529 | 13.486 |

KR-004 kræver 3.000 forespørgsler og op til 9.000 tickets med mailhistorik. Fixturen har realistisk spredning
(1–3 steder pr. forespørgsel). Store steder som Esbjerg har derfor flere tickets end små.

## Miljø og versioner

| | |
|---|---|
| Hardware | Apple M4 Pro, 12 kerner, 24 GB RAM, macOS 26.6.2 |
| Docker | Docker Desktop 29.7.2, Linux-VM med 12 CPU'er og ca. 7,7 GB RAM |
| Database | `postgres:17.12-alpine` (server 17.12) |
| Webserver | `nginx:1.30.8-alpine` |
| API | `danhostel-backend:local`: Python 3.12, uvicorn 0.56.0 (én proces), FastAPI 0.165.2, SQLAlchemy 2.0.59, psycopg 3.3.10 |
| Testklient | Python 3.12.16, httpx 0.29.0, asyncio (én proces i testcontaineren) |
| Pakkeversioner | Låst i `backend/requirements.lock` og `backend/requirements-test.lock` |

## Rå måleresultat

- [performance/read-endpoints-20261210T203333Z.json](performance/read-endpoints-20261210T203333Z.json): profil,
  data, versioner og opsummering.
- [performance/read-endpoints-20261210T203333Z.csv](performance/read-endpoints-20261210T203333Z.csv): alle
  30.600 målte kald (endpoint, fiktiv demobruger, tidspunkt i målingen, svartid, status).

## Gentag målingen

```bash
docker compose -p danhostel-test --env-file .env.test --profile test up -d --wait db mail api web
mkdir -p test-results/performance
docker compose -p danhostel-test --env-file .env.test --profile test run --rm \
  -v "$PWD/test-results:/app/test-results" test pytest tests/performance --run-performance -s -q
```

Testen ([tests/performance/test_read_endpoints.py](../../tests/performance/test_read_endpoints.py)) fejler, hvis
p95 overstiger to sekunder eller et målt kald fejler. Med `LOAD_WARMUP_S` og `LOAD_MEASURE_S` kan man lave en
kortere prøvekørsel. Den tæller ikke som dokumenteret måling.

## Begrænsninger

- **Lokal maskine, ikke driftsmiljø.** Testklient, nginx, API og database kører på samme bærbare computer og deler
  CPU. Der er ingen netværksforsinkelse mellem brugere og server. Resultatet viser, at løsningen og datamængden
  ikke er en flaskehals ved denne profil. Det er ikke en garanti for svartider i et rigtigt driftsmiljø.
- **51 samtidige brugere er en aftalt testantagelse** (KR-004), ikke målt faktisk samtidighed hos Danhostel.
- **Login ligger før målingen.** nginx begrænser login pr. IP-adresse, og alle testbrugere deler én IP. De logges
  derfor ind én ad gangen før opvarmningen.
- **Kun læseendpoints.** Afsendelse gennem ekstern mailtransport og IMAP-polling indgår ikke i de tre mål (plan.md).
  Mailworkeren kører ikke i testprofilen.
- **Fiktive data.** Fordelingerne i fixturen er projektets antagelser (se load-fixture.md).
