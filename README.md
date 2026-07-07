# SOFAR Dashboard

Dashboard local em tempo real para inversor solar SOFAR com datalogger WiFi
(LSW-3 / Solarman). Coleta leituras a cada ~10 s pela rede local (protocolo
Solarman V5, porta 8899), guarda o histórico em SQLite e serve um dashboard
web em `http://localhost:8080`.

## Requisitos

- Windows (testado) ou Linux/macOS
- Python 3.11+
- Inversor SOFAR com stick datalogger (LSW-3/LSE-3) na mesma rede

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Executar

```powershell
.\.venv\Scripts\python.exe run.py
```

Na primeira execução, se `config.json` não existir, o programa procura o
datalogger na rede via broadcast UDP e salva IP + serial automaticamente.
**Isso só funciona de dia** — à noite o inversor desliga e o stick sai da rede.

Para rodar a descoberta manualmente:

```powershell
.\.venv\Scripts\python.exe -m sofar_dashboard.discovery
```

Depois abra <http://localhost:8080>.

## Configuração (`config.json`)

| Campo | Default | Descrição |
| ----- | ------- | --------- |
| `logger_ip` | `null` | IP do datalogger (auto-descoberto) |
| `logger_serial` | `null` | Serial do datalogger (auto-descoberto) |
| `logger_port` | `8899` | Porta Solarman V5 |
| `poll_interval_s` | `10` | Intervalo de leitura |
| `max_backoff_s` | `120` | Intervalo máximo quando offline (noite) |
| `web_port` | `8080` | Porta do dashboard |
| `register_map` | `"g3"` | Família do inversor: `g3` ou `g2` |

## Comportamento à noite

O stick é alimentado pelo inversor, que desliga sem sol. O dashboard mostra
**"offline (noite?)"** com o horário da última leitura, espaça as tentativas
(10 s → 30 s → 60 s → 120 s) e retoma sozinho de manhã. Isso é normal, não é erro.

## Solução de problemas

- **Valores zerados ou absurdos**: a família do inversor pode ser outra —
  troque `register_map` para `"g2"` no `config.json` e reinicie.
- **Timeouts esporádicos durante o dia**: o stick aceita poucas conexões
  simultâneas e disputa com a nuvem Solarman; leituras perdidas são
  recuperadas no ciclo seguinte.
- **Buracos no histórico**: se a máquina dorme, a coleta para. Em
  *Configurações > Sistema > Energia*, desative a suspensão automática
  (ou configure "nunca suspender" quando ligado na tomada).
- **Descoberta não acha o logger**: confirme que o inversor está ligado
  (dia), que o PC está na mesma rede/subrede e que o firewall do Windows
  permite UDP de saída na porta 48899.

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Arquitetura

```
Inversor SOFAR + LSW-3 (porta 8899, Solarman V5)
        │ pysolarmanv5 (conexão por ciclo)
        ▼
Collector (asyncio, backoff noturno)
        ├──► SQLite (data/readings.db)
        └──► WebSocket /ws/live
FastAPI: /api/current, /api/day/{date}, /api/months/{ym} + web/ estático
```

Specs completos em `.specs/features/realtime-dashboard/`.
