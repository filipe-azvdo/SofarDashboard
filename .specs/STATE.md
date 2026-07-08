# Project State

## Decisions

| ID | Date | Decision | Rationale |
| -- | ---- | -------- | --------- |
| AD-001 | 2026-07-07 | Coleta local via protocolo Solarman V5 (porta 8899) com pysolarmanv5, não Modbus TCP puro nem API cloud | LSW-3 WiFi não fala Modbus TCP puro de forma confiável; API cloud tem atraso de minutos e dependência externa |
| AD-002 | 2026-07-07 | Stack: Python + FastAPI + SQLite + dashboard HTML/JS local, rodando na máquina Windows do usuário | Simplicidade de operação 24/7 no Windows; sem nuvem |
| AD-003 | 2026-07-07 | "Inversor offline à noite" é estado normal do domínio (logger é alimentado pelo inversor, que desliga sem sol) | Descoberto na sessão: scan às 18:33 não achou o logger; pôr do sol já havia ocorrido |

## Handoff

**Status:** Feature `realtime-dashboard` COMPLETA — T1–T11 implementados (commits fa33e26..6302de1), 54 testes verdes, Verifier PASS (validation.md, sensor 3/3 mutantes mortos). Serial do inversor: SH3ES250P21562 (provável G3). Serial do datalogger: será auto-descoberto pelo `run.py` via UDP.

**Feature ativa:** `realtime-dashboard` (`.specs/features/realtime-dashboard/spec.md`)

**Contexto da rede (sessão 2026-07-07):**
- Subnet 192.168.1.0/24; PC do usuário = 192.168.1.6 (DESKTOP-3ILQP2M); roteador = 192.168.1.1
- Datalogger NÃO encontrado no scan às 18:33 (noite — inversor desligado). Repetir descoberta com sol.
- 192.168.1.22 = provavelmente celular (MAC randomizado ee-51-32-36-5f-45), não é o logger.

**Validação AO VIVO (2026-07-08, manhã):** ✅ Conexão real confirmada.
- Datalogger descoberto: IP 192.168.1.24, serial 2740839595 (salvo em config.json, fora do git)
- Mapa G3 CORRETO — valores batem: rede BR 60Hz/233V, state=2 (generating), balanço DC→AC coerente, energy_total 10459 kWh. Não precisou de G2.
- Coleta ao vivo funcionando: estado online, leituras gravando a cada 10s, dashboard atualizando via WebSocket.
- Dois bugs achados e corrigidos no teste real: (a) gráfico mensal não atualizava ao vivo se a página abrisse com banco vazio [commit 2f49165]; (b) StaticFiles sem revalidação servia JS/CSS velho após update [commit a23165d]. 55 testes verdes.

**Notas não-bloqueantes do Verifier:** P1-AC2 (latência 5s provada estruturalmente) e P2-AC1 (sem round-trip de pv1/pv2 não-nulos no SQLite) — lições L-001/L-002 registradas.

**Estado:** feature entregue e validada em hardware real. Nada pendente.
