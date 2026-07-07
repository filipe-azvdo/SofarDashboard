# SOFAR Real-Time Dashboard Specification

## Problem Statement

O usuário tem um inversor solar SOFAR com datalogger WiFi (LSW-3 ou similar) conectado à rede local. Hoje, o acompanhamento da geração depende do app/portal Solarman (cloud, atraso de minutos, dependência de internet). Ele quer coletar os dados localmente e acompanhar a geração em tempo (quase) real num dashboard próprio rodando na sua máquina Windows.

## Goals

- [ ] Coletar dados do inversor via rede local (protocolo Solarman V5 / Modbus, porta 8899) a cada ~10 segundos durante o dia
- [ ] Exibir dashboard web local com potência instantânea, energia do dia, e histórico
- [ ] Persistir histórico localmente para consulta de dias anteriores

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Controle/escrita no inversor (mudar modos, limitar potência) | Só leitura; escrita tem risco e não foi pedida |
| Acesso remoto pela internet | Dashboard é local (máquina Windows na mesma rede) |
| Integração com Home Assistant / MQTT | Projeto standalone; pode ser adicionado depois |
| App mobile | Navegador na rede local atende |
| Multi-inversor | Usuário tem 1 inversor |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | --------------- | --------- | ---------- |
| Protocolo de coleta | Solarman V5 (pysolarmanv5) na porta 8899, com registradores Modbus do SOFAR | Caminho comprovado pela comunidade para LSW-3; Modbus TCP puro na 8899 é instável no LSW-3 | n |
| Stack | Python (coletor + FastAPI) + SQLite + dashboard HTML/JS servido localmente | Simples de rodar 24/7 no Windows, sem dependências pesadas | n |
| Intervalo de polling | 10s durante o dia | "Tempo real" percebido sem sobrecarregar o logger | n |
| Serial do datalogger | Necessário para o protocolo V5 — será obtido do usuário (etiqueta do stick ou app Solarman) | Protocolo V5 exige o S/N no handshake | n |
| Modelo do inversor / mapa de registradores | Detectar família (G2/G3/HYD) no primeiro contato; começar com mapa K-TLX G3 | Modelo exato ainda não confirmado; teste real só amanhã com sol | n |
| Inversor offline à noite | Estado normal "Offline (noite)", sem alarmes; coletor reduz tentativas e retoma sozinho de manhã | LSW-3 é alimentado pelo inversor, que desliga sem sol | n |
| Retenção de histórico | Indefinida (SQLite local, dados são pequenos) | ~8k leituras/dia é trivial em disco | n |

**Open questions:** IP e serial do datalogger (usuário fornece; descoberta automática na rede também será implementada). Teste de conexão real só é possível com sol (amanhã de manhã).

---

## User Stories

### P1: Ver geração em tempo real ⭐ MVP

**User Story**: Como dono do sistema solar, quero ver a potência instantânea e a energia gerada hoje num dashboard que atualiza sozinho, para acompanhar minha geração sem depender do app da Solarman.

**Why P1**: É o propósito central do projeto.

**Acceptance Criteria**:

1. WHEN o coletor consegue ler o inversor THEN o sistema SHALL exibir potência AC atual (W), energia gerada hoje (kWh), energia total (kWh) e temperatura do inversor, com timestamp da última leitura
2. WHEN uma nova leitura chega THEN o dashboard SHALL atualizar os valores sem recarregar a página em até 5s após a leitura
3. WHEN o inversor está inalcançável (noite/queda) THEN o dashboard SHALL exibir estado "Offline" com o horário da última leitura bem-sucedida, sem exibir valores obsoletos como se fossem atuais
4. WHEN o inversor volta a responder (manhã) THEN o coletor SHALL retomar a coleta automaticamente sem intervenção manual

**Independent Test**: Com o inversor gerando, abrir `http://localhost:<porta>` e ver potência variando; desligar o logger e ver o estado mudar para Offline.

---

### P2: Histórico do dia (curva de geração)

**User Story**: Como dono do sistema, quero ver o gráfico da potência ao longo do dia, para entender o perfil de geração (nuvens, pico, sombreamento).

**Why P2**: Dá contexto ao número instantâneo; requer persistência.

**Acceptance Criteria**:

1. WHEN cada leitura é feita THEN o sistema SHALL persistir em SQLite (timestamp, potência, energia-dia, energia-total, temperatura, tensões/correntes das strings)
2. WHEN o dashboard é aberto THEN o sistema SHALL exibir gráfico da potência do dia atual desde o amanhecer
3. WHEN o coletor reinicia THEN o histórico já gravado SHALL permanecer intacto (sem perda ou duplicação por reinício)

**Independent Test**: Rodar o coletor por 1h, reiniciar o processo, verificar que o gráfico mostra a curva contínua do dia.

---

### P3: Histórico de dias anteriores

**User Story**: Como dono do sistema, quero navegar para dias anteriores e ver energia gerada por dia, para comparar a produção ao longo do tempo.

**Why P3**: Valioso, mas o portal Solarman já cobre isso; não bloqueia o MVP.

**Acceptance Criteria**:

1. WHEN o usuário seleciona um dia anterior THEN o sistema SHALL exibir a curva de potência e o total de kWh daquele dia
2. WHEN o usuário abre a visão mensal THEN o sistema SHALL exibir gráfico de barras de kWh/dia

---

## Edge Cases

- WHEN o logger responde com erro/timeout esporádico durante o dia THEN o coletor SHALL tentar novamente no próximo ciclo sem travar nem acumular processos
- WHEN a leitura retorna valores implausíveis (ex.: potência negativa, energia-dia menor que a anterior no mesmo dia) THEN o sistema SHALL descartar/registrar a leitura como inválida e não plotá-la
- WHEN o dashboard é aberto sem nenhuma leitura no banco (primeira execução à noite) THEN o sistema SHALL exibir estado vazio amigável ("aguardando primeira leitura") sem erros
- WHEN a máquina Windows dorme/reinicia THEN o coletor SHALL poder ser reiniciado facilmente (script/atalho) e retomar do ponto atual

---

## Requirement Traceability

| Requirement ID | Story | Phase | Status |
| -------------- | ----- | ----- | ------ |
| DASH-01 | P1: leitura + exibição tempo real | Done | Verified |
| DASH-02 | P1: atualização automática (WebSocket/poll) | Done | Verified |
| DASH-03 | P1: estado Offline (noite) | Done | Verified |
| DASH-04 | P1: retomada automática de manhã | Done | Verified |
| DASH-05 | P2: persistência SQLite | Done | Verified |
| DASH-06 | P2: gráfico do dia | Done | Verified |
| DASH-07 | P2: resiliência a reinício | Done | Verified |
| DASH-08 | P3: navegação dias anteriores | Done | Verified |
| DASH-09 | P3: visão mensal kWh/dia | Done | Verified |
| DASH-10 | Edge: descarte de leituras inválidas | Done | Verified |

**Coverage:** 10 total, 10 mapped to tasks, 0 unmapped — Verifier PASS 2026-07-07 (validation.md). Pendente: verificação ao vivo dos registradores com o inversor ligado (dia).

---

## Success Criteria

- [ ] Dashboard aberto no navegador mostra potência atualizando a cada ~10s com o inversor gerando
- [ ] De manhã, o sistema retoma sozinho após a noite offline, sem intervenção
- [ ] Curva do dia visível e contínua mesmo após reinício do coletor
