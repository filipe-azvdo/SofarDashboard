# Realtime Dashboard Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path.

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Design**: `.specs/features/realtime-dashboard/design.md`
**Status**: Done — T1–T11 completos, Verifier PASS (ver validation.md)

---

## Test Coverage Matrix

> Repo novo, sem testes nem guidelines existentes — strong defaults aplicados. Test types decididos no design (pytest; sem hardware nos testes).

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Domínio (registers, reader/validação, collector/backoff) | unit | Todos os branches; 1:1 com ACs do spec; todos os edge cases listados | `tests/test_*.py` | `python -m pytest -q` |
| Storage (SQLite) | unit | Caminhos de consulta chave + reinício sem perda (DASH-07) | `tests/test_storage.py` | `python -m pytest -q` |
| API/WS (FastAPI) | integration (TestClient, reader mockado) | Todas as rotas: happy + edge (banco vazio, offline) + erro | `tests/test_server.py` | `python -m pytest -q` |
| Frontend estático, config, scaffold | none | — (gate de import/build apenas) | — | build gate |

## Parallelism Assessment

| Test Type | Parallel-Safe? | Isolation Model | Evidence |
| --------- | -------------- | --------------- | -------- |
| unit/integration (pytest) | Yes | SQLite por teste via `tmp_path`; sem estado global | Convenção definida no design (repo novo) |

Suite pequena → execução sequencial simples (`[P]` = apenas ordem livre).

## Gate Check Commands

| Gate Level | When to Use | Command |
| ---------- | ----------- | ------- |
| Quick | Tasks com unit tests | `python -m pytest -q` |
| Full | Tasks com integração (API/WS) | `python -m pytest -q` |
| Build | Scaffold/frontend/config-only | `python -c "import sofar_dashboard"` + `python -m pytest -q` (suite existente) |

---

## Execution Plan

### Phase 1: Fundação (sequencial)
T1 → T2 → T3 → T4

### Phase 2: Coleta e persistência
T5 [P] e T6 [P] (ordem livre) → T7

### Phase 3: API e dashboard
T8 → T9 → T10 → T11

---

## Task Breakdown

### T1: Scaffold do projeto

**What**: Estrutura `src/sofar_dashboard/`, `web/`, `tests/`, `requirements.txt` (pysolarmanv5, fastapi, uvicorn, pytest, httpx), `pyproject.toml`, `.gitignore`, `git init` + commit inicial.
**Where**: raiz do repo
**Depends on**: None | **Requirement**: infra
**Tools**: nenhum MCP/skill
**Done when**:
- [ ] `python -c "import sofar_dashboard"` funciona (venv criado, deps instaladas)
- [ ] Repo git inicializado, primeiro commit

**Tests**: none | **Gate**: build
**Commit**: `chore: scaffold project structure`

### T2: Config

**What**: `config.py` — dataclass `Config` + `load_config`/`save_config` (config.json com defaults; validação de campos obrigatórios).
**Where**: `src/sofar_dashboard/config.py`, `tests/test_config.py`
**Depends on**: T1 | **Requirement**: infra
**Done when**:
- [ ] Defaults corretos quando arquivo ausente; round-trip save/load; erro claro p/ JSON inválido
- [ ] Gate passes: `python -m pytest -q`

**Tests**: unit | **Gate**: quick
**Commit**: `feat: config load/save`

### T3: Mapas de registradores + decode

**What**: `registers.py` — mapas G3 (default) e G2 dos repositórios da comunidade, escalas/unidades, `decode()` bruto→métricas.
**Where**: `src/sofar_dashboard/registers.py`, `tests/test_registers.py`
**Depends on**: T1 | **Requirement**: DASH-01
**Done when**:
- [ ] `decode()` converte blocos conhecidos (fixtures dos repos da comunidade) nos valores esperados, com escala correta (0.01 kWh, 0.1 V etc.)
- [ ] Gate passes: `python -m pytest -q`

**Tests**: unit | **Gate**: quick
**Commit**: `feat: SOFAR register maps and decoder`

### T4: Discovery UDP

**What**: `discovery.py` — broadcast `WIFIKIT-214028-READ` porta 48899, parse `ip,mac,serial`, CLI `python -m sofar_dashboard.discovery`.
**Where**: `src/sofar_dashboard/discovery.py`, `tests/test_discovery.py`
**Depends on**: T1 | **Requirement**: infra (obtém IP/serial)
**Done when**:
- [ ] Parse de resposta válida/malformada testado (socket mockado); timeout sem resposta → lista vazia sem exceção
- [ ] Gate passes: `python -m pytest -q`

**Tests**: unit | **Gate**: quick
**Commit**: `feat: Solarman logger UDP discovery`

### T5: Storage SQLite [P]

**What**: `storage.py` — schema readings + WAL, `insert`, `latest`, `day`, `daily_totals`; idempotente a reinício (DASH-07).
**Where**: `src/sofar_dashboard/storage.py`, `tests/test_storage.py`
**Depends on**: T2 | **Requirement**: DASH-05, DASH-07
**Done when**:
- [ ] insert/latest/day/daily_totals testados; reabrir o banco preserva dados; banco vazio → `latest() is None`
- [ ] Gate passes: `python -m pytest -q`

**Tests**: unit | **Gate**: quick
**Commit**: `feat: SQLite storage for readings`

### T6: Reader + validação de plausibilidade [P]

**What**: `reader.py` — leitura via pysolarmanv5 (client mockável), decode via T3, `validate()` (potência 0–20kW, energia-dia não regride no mesmo dia, temperatura -20..120); resultados tipados Ok/Invalid/Unreachable.
**Where**: `src/sofar_dashboard/reader.py`, `tests/test_reader.py`
**Depends on**: T2, T3 | **Requirement**: DASH-01, DASH-10
**Done when**:
- [ ] Leitura ok, timeout→Unreachable, valores implausíveis→Invalid (cada edge case do spec com teste)
- [ ] Gate passes: `python -m pytest -q`

**Tests**: unit | **Gate**: quick
**Commit**: `feat: inverter reader with plausibility validation`

### T7: Collector loop com backoff noturno

**What**: `collector.py` — loop asyncio, intervalo 10s, backoff 10→30→60→120s após falhas, estado ONLINE/OFFLINE (3 falhas), retomada automática, grava no storage, publica no hub.
**Where**: `src/sofar_dashboard/collector.py`, `tests/test_collector.py`
**Depends on**: T5, T6 | **Requirement**: DASH-03, DASH-04
**Done when**:
- [ ] Com reader mockado: sucesso grava+broadcast; falhas escalonam backoff e viram OFFLINE; sucesso após OFFLINE volta ONLINE e intervalo 10s; leitura Invalid não é gravada
- [ ] Gate passes: `python -m pytest -q`

**Tests**: unit | **Gate**: quick
**Commit**: `feat: collector loop with night backoff`

### T8: API REST

**What**: `server.py` — `create_app()`: `GET /api/current` (leitura + estado ONLINE/OFFLINE/waiting), `GET /api/day/{date}`, `GET /api/months/{ym}`; serve `web/` estático.
**Where**: `src/sofar_dashboard/server.py`, `tests/test_server.py`
**Depends on**: T7 | **Requirement**: DASH-01, DASH-06, DASH-08, DASH-09
**Done when**:
- [ ] TestClient: rotas happy path + banco vazio (`waiting`) + data inválida (422/400) + estado offline refletido
- [ ] Gate passes: `python -m pytest -q`

**Tests**: integration | **Gate**: full
**Commit**: `feat: REST API for current and history`

### T9: WebSocket live

**What**: Hub de broadcast + rota `WS /ws/live` conectada ao collector; mensagem JSON = payload de `/api/current`.
**Where**: `src/sofar_dashboard/server.py` (extend), `tests/test_server.py` (extend)
**Depends on**: T8 | **Requirement**: DASH-02
**Done when**:
- [ ] TestClient WS: cliente conectado recebe broadcast ≤ momento da leitura; desconexão não derruba o hub
- [ ] Gate passes: `python -m pytest -q`

**Tests**: integration | **Gate**: full
**Commit**: `feat: websocket live updates`

### T10: Dashboard frontend

**What**: `web/index.html`, `app.js`, `style.css` + Chart.js vendorado — cards (potência, kWh dia/total, temp, estado offline/waiting), gráfico do dia, navegação dias anteriores + barras mensais; WS com reconexão + fallback polling.
**Where**: `web/`
**Depends on**: T9 | **Requirement**: DASH-01, DASH-02, DASH-03, DASH-06, DASH-08, DASH-09
**Tools**: Skill `dataviz` (antes de escrever código de gráfico)
**Done when**:
- [ ] Página carrega via FastAPI sem erros de console; estados waiting/offline renderizam; gráficos plotam dados de fixture (verificação manual via preview + suite continua verde)

**Tests**: none (camada estática; comportamento coberto pela API nos T8/T9) | **Gate**: build
**Commit**: `feat: dashboard UI`

### T11: Entrypoint + README

**What**: `run.py` (config ausente → roda discovery e salva; sobe uvicorn), `README.md` (setup, execução, config de energia do Windows, troubleshooting noite/offline).
**Where**: `run.py`, `README.md`
**Depends on**: T10 | **Requirement**: infra, edge "máquina reinicia"
**Done when**:
- [ ] `python run.py` sobe o servidor e loga estado do coletor; README cobre setup do zero
- [ ] Gate passes: `python -m pytest -q`

**Tests**: none | **Gate**: build
**Commit**: `feat: entrypoint and docs`

---

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram | Status |
| ---- | ----------------- | ------- | ------ |
| T1 | None | início Phase 1 | ✅ |
| T2 | T1 | T1→T2 | ✅ |
| T3 | T1 | T2→T3 (sequencial na fase; dep real T1) | ✅ |
| T4 | T1 | T3→T4 (sequencial na fase; dep real T1) | ✅ |
| T5 | T2 | Phase 2 [P] | ✅ |
| T6 | T2, T3 | Phase 2 [P] | ✅ (não depende de T5) |
| T7 | T5, T6 | T5,T6→T7 | ✅ |
| T8 | T7 | T7→T8 | ✅ |
| T9 | T8 | T8→T9 | ✅ |
| T10 | T9 | T9→T10 | ✅ |
| T11 | T10 | T10→T11 | ✅ |

## Test Co-location Validation

| Task | Code Layer | Matrix Requires | Task Says | Status |
| ---- | ---------- | --------------- | --------- | ------ |
| T1 | scaffold | none | none | ✅ |
| T2 | config | none→unit (validação) | unit | ✅ |
| T3 | domínio | unit | unit | ✅ |
| T4 | domínio | unit | unit | ✅ |
| T5 | storage | unit | unit | ✅ |
| T6 | domínio | unit | unit | ✅ |
| T7 | domínio | unit | unit | ✅ |
| T8 | API | integration | integration | ✅ |
| T9 | API/WS | integration | integration | ✅ |
| T10 | frontend estático | none | none | ✅ |
| T11 | entrypoint | none | none | ✅ |
