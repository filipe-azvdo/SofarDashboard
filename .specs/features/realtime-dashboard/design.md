# Realtime Dashboard Design

**Spec**: `.specs/features/realtime-dashboard/spec.md`
**Status**: Draft

---

## Architecture Overview

Processo único em Python: um loop coletor (asyncio) fala Solarman V5 com o datalogger, valida e grava leituras no SQLite, e um servidor FastAPI (mesmo processo) serve a API + dashboard estático, empurrando atualizações por WebSocket.

```mermaid
graph TD
    INV[Inversor SOFAR + LSW-3<br/>porta 8899, Solarman V5] -->|pysolarmanv5| CL[Collector loop<br/>polling 10s / backoff noturno]
    CL -->|leitura validada| DB[(SQLite<br/>data/readings.db)]
    CL -->|broadcast| WS[WebSocket /ws/live]
    DB --> API[FastAPI<br/>/api/current /api/day /api/months]
    API --> UI[Dashboard HTML/JS<br/>localhost:8080]
    WS --> UI
    DISC[discovery.py<br/>UDP 48899 broadcast] -.->|acha IP + serial| CFG[config.json]
    CFG --> CL
```

**Abordagens consideradas** (recomendada = escolhida):

1. **✅ Processo único Python (coletor asyncio + FastAPI)** — simples de rodar no Windows (um `python run.py`), sem broker, sem serviços extras.
2. Coletor separado + Home Assistant/Grafana — mais infra pra manter; usuário quer dash próprio.
3. Node-RED/MQTT — mais peças móveis para o mesmo resultado.

---

## Code Reuse Analysis

Repo novo — reuso é de bibliotecas/conhecimento da comunidade, não de código existente:

| Recurso | Origem | Como usar |
| ------- | ------ | --------- |
| `pysolarmanv5` | PyPI | Framing Solarman V5 sobre TCP 8899 (requer serial do logger) |
| Mapa de registradores SOFAR G3 (K-TLX) | Comunidade ([MichaluxPL/Sofar_LSW3](https://github.com/MichaluxPL/Sofar_LSW3), [Nedel124/Sofar_G3_LSW3](https://github.com/Nedel124/Sofar_G3_LSW3)) | Base para `registers.py`; endereços verificados ao vivo no primeiro contato |
| Descoberta UDP `WIFIKIT-214028-READ` porta 48899 | Protocolo Solarman | `discovery.py` acha IP + serial do logger |
| FastAPI + uvicorn | PyPI | API + estáticos + WebSocket |
| Chart.js (vendorado em `web/vendor/`) | CDN → cópia local | Gráficos do dia/mês sem depender de internet |

**Incerteza declarada:** o mapa de registradores exato depende da família do inversor (G2 vs G3 vs HYD). O serial `SH3ES250...` sugere G3 monofásico, mas **não confirmei o modelo** — `registers.py` embarca os dois mapas e o primeiro contato real (amanhã, com sol) decide. Não vou inventar endereços: os mapas vêm dos repositórios da comunidade citados.

---

## Components

### config (`src/sofar_dashboard/config.py`)
- **Purpose**: Carregar/salvar `config.json` (IP, serial, porta, intervalo, backoff, porta web).
- **Interfaces**: `load_config() -> Config`, `save_config(cfg)`; dataclass `Config` com defaults.
- **Dependencies**: stdlib apenas.

### discovery (`src/sofar_dashboard/discovery.py`)
- **Purpose**: Broadcast UDP 48899 → lista de loggers `(ip, mac, serial)`; CLI `python -m sofar_dashboard.discovery`.
- **Interfaces**: `discover(timeout: float) -> list[LoggerInfo]`.
- **Dependencies**: stdlib (socket).

### registers (`src/sofar_dashboard/registers.py`)
- **Purpose**: Mapas de registradores por família (G3 default, G2 fallback) + escalas/unidades; decodifica bloco bruto → dict de métricas.
- **Interfaces**: `REGISTER_MAPS: dict[str, RegisterMap]`, `decode(raw: list[int], map) -> dict`.
- **Dependencies**: stdlib.

### reader (`src/sofar_dashboard/reader.py`)
- **Purpose**: Uma leitura completa: conecta via pysolarmanv5, lê blocos, decodifica, valida plausibilidade (DASH-10) → `InverterReading | InvalidReading | Unreachable`.
- **Interfaces**: `read_inverter(cfg) -> ReadResult`; `validate(reading, previous) -> bool`.
- **Dependencies**: pysolarmanv5, registers.
- **Nota**: pysolarmanv5 é síncrona → roda em thread executor no loop asyncio.

### storage (`src/sofar_dashboard/storage.py`)
- **Purpose**: SQLite (WAL): insere leituras, consulta dia/mês, última leitura.
- **Interfaces**: `insert(reading)`, `latest() -> Reading | None`, `day(date) -> list[Reading]`, `daily_totals(month) -> list[(date, kwh)]`.
- **Dependencies**: stdlib sqlite3.

### collector (`src/sofar_dashboard/collector.py`)
- **Purpose**: Loop asyncio: agenda leituras (10s), aplica backoff noturno (falhas consecutivas → intervalo cresce até 120s; sucesso → volta a 10s), publica no WebSocket hub, grava no storage. DASH-03/04.
- **Interfaces**: `run_collector(cfg, storage, hub)` (task asyncio); estado `CollectorState` (ONLINE/OFFLINE, última leitura ok).
- **Dependencies**: reader, storage, hub.

### server (`src/sofar_dashboard/server.py` + `web/`)
- **Purpose**: FastAPI: `GET /api/current` (última leitura + estado online/offline), `GET /api/day/{date}`, `GET /api/months/{ym}`, `WS /ws/live`; serve `web/` estático. Sobe collector como task no lifespan.
- **Interfaces**: `create_app(cfg) -> FastAPI`; hub `Hub.broadcast(msg)`, `Hub.register(ws)`.
- **Dependencies**: fastapi, uvicorn, collector, storage.

### dashboard (`web/index.html`, `web/app.js`, `web/style.css`)
- **Purpose**: UI: cards (potência, kWh dia, kWh total, temperatura, estado), gráfico do dia, navegação de dias/mês. WebSocket com fallback para polling de `/api/current`.
- **Dependencies**: Chart.js vendorado.

### entrypoint (`run.py`)
- **Purpose**: `python run.py` → carrega config (roda discovery se faltar IP/serial), sobe uvicorn.

---

## Data Models

```sql
CREATE TABLE readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,              -- ISO-8601 local
    power_w REAL NOT NULL,
    energy_today_kwh REAL,
    energy_total_kwh REAL,
    temp_c REAL,
    pv1_v REAL, pv1_a REAL,
    pv2_v REAL, pv2_a REAL,
    raw_json TEXT                  -- dict decodificado completo (debug/futuro)
);
CREATE INDEX idx_readings_ts ON readings(ts);
```

`InverterReading` (dataclass) espelha as colunas. Estado do coletor não é persistido — deriva de `latest()` + relógio.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| Timeout/conexão recusada (noite ou queda) | Contador de falhas; backoff 10s→30s→60s→120s (teto); estado OFFLINE após 3 falhas | Card "Offline desde HH:MM"; sem erro vermelho |
| Volta a responder | Primeira leitura ok → estado ONLINE, intervalo 10s | Dashboard reanima sozinho (DASH-04) |
| Leitura implausível (potência <0 ou >20kW, energia-dia regride no mesmo dia) | Descarta, loga warning, não grava nem plota | Nenhum — gráfico limpo (DASH-10) |
| Banco vazio (primeira execução) | `/api/current` → `{state: "waiting"}` | "Aguardando primeira leitura" |
| WebSocket cai | Frontend refaz conexão com retry + fallback polling 10s | Atualização continua |
| Serial/IP errados na config | Erro claro no log + `/api/current` expõe `config_error` | Mensagem no dashboard com dica de rodar discovery |

---

## Risks & Concerns

| Concern | Location | Impact | Mitigation |
| ------- | -------- | ------ | ---------- |
| Mapa de registradores errado para o modelo real | `registers.py` | Valores absurdos/zero | Dois mapas embarcados + validação de plausibilidade + verificação ao vivo amanhã antes de dar por pronto |
| LSW-3 aceita 1 conexão TCP por vez e pode conflitar com a cloud Solarman | `reader.py` | Timeouts esporádicos | Conexão aberta/fechada por ciclo (não persistente) + retry no próximo ciclo |
| Firmware do logger muda comportamento após update | protocolo | Coleta quebra no futuro | Fora do nosso controle; logging claro de frames inválidos |
| Máquina Windows dorme | operação | Buracos no histórico | Documentar no README (config de energia); fora de escopo automatizar |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Testes | pytest; unit para registers/reader-validação/storage; integração da API com `TestClient` do FastAPI e reader mockado | Repo novo, sem convenção prévia; hardware só disponível de dia — tudo testável sem inversor |
| Conexão por ciclo | Abre/fecha TCP a cada leitura | LSW-3 derruba conexões ociosas e disputa com a cloud |
| Sem ORM | sqlite3 puro | Uma tabela; menos dependência |
| Chart.js vendorado | Cópia local em `web/vendor/` | Dashboard funciona sem internet |
