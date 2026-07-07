# Project State

## Decisions

| ID | Date | Decision | Rationale |
| -- | ---- | -------- | --------- |
| AD-001 | 2026-07-07 | Coleta local via protocolo Solarman V5 (porta 8899) com pysolarmanv5, não Modbus TCP puro nem API cloud | LSW-3 WiFi não fala Modbus TCP puro de forma confiável; API cloud tem atraso de minutos e dependência externa |
| AD-002 | 2026-07-07 | Stack: Python + FastAPI + SQLite + dashboard HTML/JS local, rodando na máquina Windows do usuário | Simplicidade de operação 24/7 no Windows; sem nuvem |
| AD-003 | 2026-07-07 | "Inversor offline à noite" é estado normal do domínio (logger é alimentado pelo inversor, que desliga sem sol) | Descoberto na sessão: scan às 18:33 não achou o logger; pôr do sol já havia ocorrido |

## Handoff

**Status:** Design + Tasks escritos (design.md, tasks.md) — aguardando aprovação do usuário para Execute. Serial do inversor identificado na etiqueta: SH3ES250P21562 (prefixo SH3ES = SOFAR, provável G3 monofásico; família confirmada no primeiro contato real). Serial do DATALOGGER ainda desconhecido — será obtido via discovery UDP amanhã com sol.

**Feature ativa:** `realtime-dashboard` (`.specs/features/realtime-dashboard/spec.md`)

**Contexto da rede (sessão 2026-07-07):**
- Subnet 192.168.1.0/24; PC do usuário = 192.168.1.6 (DESKTOP-3ILQP2M); roteador = 192.168.1.1
- Datalogger NÃO encontrado no scan às 18:33 (noite — inversor desligado). Repetir descoberta com sol.
- 192.168.1.22 = provavelmente celular (MAC randomizado ee-51-32-36-5f-45), não é o logger.

**Pendências do usuário:**
1. Confirmar o spec
2. Fornecer o serial do datalogger (etiqueta do stick LSW-3 ou app Solarman) — necessário para o protocolo V5
3. Modelo exato do inversor (opcional; ajuda a escolher o mapa de registradores)

**Próximo passo:** Após confirmação → Design (arquitetura coletor/API/dashboard) → Tasks → Execute. Teste de conexão real só com sol (manhã).
