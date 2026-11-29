# Implementação da Fase 1 dos agentes — A1, A2, C1, C5, F1

Data: 29/09/2026. Executa o plano de [NOTA_VIABILIDADE_2026-09-29.md](./NOTA_VIABILIDADE_2026-09-29.md), passos 1 a 6, sobre o guia [agentes_mpfm_end_to_end.md](./agentes_mpfm_end_to_end.md).

## O que foi construído

| # | O quê | Arquivo |
|---|---|---|
| 1 | Serviço genérico de achados/propostas, reaproveitando `methodology_flow_items` e `ai_action_requests` (nenhuma tabela nova) | [services/agents/agent_findings_service.py](/c:/Apps/app_mpfm_end-main/services/agents/agent_findings_service.py) |
| — | Índice de apoio para consultar achados por agente sem depender de `recon_runs` | `idx_methodology_flow_items_scope` em [db_schema.py](/c:/Apps/app_mpfm_end-main/db_schema.py) |
| 2 | Agendador (APScheduler), desligado por padrão | [services/agents/scheduler.py](/c:/Apps/app_mpfm_end-main/services/agents/scheduler.py) |
| 4 | **A1** — Vigia de Pastas/Arquivos (N1) | [services/agents/a1_vigia_arquivos.py](/c:/Apps/app_mpfm_end-main/services/agents/a1_vigia_arquivos.py) |
| 4 | **A2** — Completude Horária/Diária (N1) | [services/agents/a2_completude.py](/c:/Apps/app_mpfm_end-main/services/agents/a2_completude.py) |
| 5 | **C1** — XML 042 / poço sem cadastro ANP (N2 — propõe, não aprova) | [services/agents/c1_xml042.py](/c:/Apps/app_mpfm_end-main/services/agents/c1_xml042.py) |
| 5 | **C5** — Prazos e Cronograma Regulatório (N1) | [services/agents/c5_prazos.py](/c:/Apps/app_mpfm_end-main/services/agents/c5_prazos.py) |
| — | **F1** — Auditor de Conformidade, consolida os achados dos demais (N1) | [services/agents/f1_auditor.py](/c:/Apps/app_mpfm_end-main/services/agents/f1_auditor.py) |
| — | Rotas HTTP de status/consulta/execução manual | [routes/agents_routes.py](/c:/Apps/app_mpfm_end-main/routes/agents_routes.py) |
| — | Wiring no bootstrap (import + registro de rotas + start do agendador) | [server.py](/c:/Apps/app_mpfm_end-main/server.py) |
| — | Nova dependência | [requirements-core.txt](/c:/Apps/app_mpfm_end-main/requirements-core.txt) (`apscheduler>=3.10.0,<4.0.0`) |

Passo 3 (converter `/api/ai/agent/alarms` e `/api/ai/agent/fechamento` em agentes agendados) **ficou fora desta rodada** — são reativos por natureza (usam LLM sob demanda) e exigem decisão de produto sobre custo de chamadas de IA em agenda fixa; recomendo tratá-los à parte, não incluídos na Fase 1 automática por padrão.

## Como ligar

Desligado por padrão (`MPFM_AGENTS_ENABLED` ausente = `false`). Para ativar o ciclo automático, adicionar ao `.env`:

```
MPFM_AGENTS_ENABLED=true
MPFM_AGENTS_INTERVAL_MINUTES=60   # opcional, padrão 60
```

Com isso, a cada intervalo o servidor roda a sequência **A1 → A2 → C1 → C5 → F1** (ordem do guia) automaticamente.

## Novos endpoints

- `GET /api/agents/status` — se a agenda está ligada e a última execução de cada agente.
- `GET /api/agents/findings?agent_code=C5&status=aberto` — lista achados (default: todos os agentes, status aberto).
- `POST /api/agents/{codigo}/run-now` — dispara um agente manualmente (`A1`, `A2`, `C1`, `C5`, `F1`), sem esperar a agenda.

Propostas do agente **C1** (N2) continuam aparecendo em `GET /api/ai/actions?status=pending` e só viram algo "oficial" quando aprovadas em `POST /api/ai/actions/{id}/approve` — nenhum caminho novo de aprovação automática foi criado.

## Validação feita nesta sessão

- Todos os módulos compilam (`python -m py_compile`).
- Os 5 agentes rodados diretamente contra `data/mpfm_local.db` (não uma cópia): resultados plausíveis e consistentes com o estado real —
  - A1/A2: 0 gaps em 28/09/2026 (bate com a cobertura completa já confirmada nesta sessão).
  - C1: 112 candidatos de setembro checados, **0 poços sem cadastro** (o caso motivador **PE_EO105** já não aparece mais como gap de cadastro).
  - C5: 43 itens de agenda ativos, **18 urgentes/atrasados** — incluindo, coincidentemente, um prazo real chamado *"Verificar Desempenho PE-EO105 — Verificação Mensal - Contra Separador"*, já **atrasado em 1 dia** no momento do teste.
  - F1: consolidou corretamente os 18 achados de C5 num único achado de auditoria.
- Idempotência confirmada: rodar C5/F1 duas vezes seguidas não duplicou linhas (mesmas 19 linhas antes e depois).
- Servidor reiniciado com o código novo: subiu limpo, `/api/agents/status`, `/api/agents/findings` e `/api/agents/{codigo}/run-now` responderam corretamente; endpoints pré-existentes (`/api/deadlines`, `/`) continuam OK.
- Medição de contenção (passo 6): ciclo completo A1→A2→C1→C5→F1 via HTTP levou **13,8s no total** (A1 7,1s e C1 6,4s são os mais pesados; A2/C5/F1 <0,2s cada) e o restante da aplicação (`/api/deadlines`) continuou respondendo normalmente durante e depois — nenhuma repetição do travamento de 240s observado antes no endpoint de relatório mensal.

## Pendências conscientes (não resolvidas nesta rodada)

- Passo 3 (converter os 2 agentes reativos existentes) — decisão de produto pendente.
- Fase 2/3 do roadmap (A3, B1–B3, C2–C4, D1–D3, E1–E2, F0, F2, F3) — não iniciadas.
- `C2` (Cartas ANP) continua dependente de leitura de Excel, não de tabela — mantém o risco já registrado na nota de viabilidade.

## Atualização 29/09 (rodada 2) — C4 implementado; B1/B3 revisados e adiados

**C4 (Relatórios Periódicos) foi implementado** em [c4_relatorios_periodicos.py](/c:/Apps/app_mpfm_end-main/services/agents/c4_relatorios_periodicos.py) e adicionado ao ciclo (`A1 → A2 → C1 → C4 → C5 → F1`) e ao `F1.SOURCE_AGENTS`. Testado de ponta a ponta:
- Verifica o mês fechado anterior (ago/2026): workbook existe, 31/31 dias completos → cria proposta N2 em `ai_action_requests` ("pronto para revisão"), visível em `GET /api/ai/actions?status=pending` e aprovável pelo fluxo já existente.
- Idempotente: rodar duas vezes não duplica a proposta pendente.
- Escopo desta versão: **só relatório mensal**. Relatório semestral fica para depois — formato/periodicidade ainda não mapeados com a mesma clareza.

**B1 (Envelope de Medição) e B3 (Calibração) foram investigados e adiados** — a investigação revelou que a premissa do guia ("já existe como base: `/api/painel-operador/measurement-limits`, `/operating-ranges`, `/calibration-control`") é mais complexa do que parecia:
- `painel_operador_measurement_limits` (tabela SQL, 48 linhas ativas) guarda a **definição** do envelope (pam_min/max, calibrated_min/max, alarm_low/high) por `tag` de **instrumento** (ex. `13FT1703`) e `metric_name` genérico (`pressure`, `temperature`, `differential`, `pam_flow_rate`) — convenção **diferente** da usada em `measurements_curated` (tag = poço/riser, metric_name = `"Pressão (barg)"` etc.).
- O campo `valid_to` (que seria a validade da calibração, base do B3) está **vazio nas 48 linhas ativas** — não há hoje nenhum dado de vencimento de calibração para o agente checar.
- A comparação "valor atual × envelope" (o que o B1 realmente precisa) parece viver em `limit_monitors`/`calibrationControl`, dados **derivados de Excel** (`PainelOperadorStagingService._load_dashboard_data()`), com uma sincronização (`_sync_measurement_limits`) que grava só a definição no SQL, não o resultado da comparação.
- Implementar B1/B3 recalculando essa comparação do zero, sem confirmar as regras de normalização de unidade já sinalizadas no próprio código (`"nao comparar m3 com t sem normalizacao por densidade"`), arriscaria gerar alertas tecnicamente errados numa área sensível (medição fiscal/regulatória).

**Recomendação:** antes de implementar B1/B3, decidir com o time se o agente deve (a) só vigiar o que a Excel/staging já calcula (`limit_monitors`, `calibrationControl`) — mais seguro, reaproveita regra já validada — ou (b) esperar a migração dessa lógica para SQL. Não implementei nenhuma das duas opções nesta rodada para não adivinhar a regra de negócio.

## Atualização (rodada 3) — B1 e B3 implementados, opção (a)

Decisão do usuário: opção (a) — vigiar o que a Excel/staging já calcula, sem recalcular nada. Implementado em [b1_envelope_medicao.py](/c:/Apps/app_mpfm_end-main/services/agents/b1_envelope_medicao.py) e [b3_calibracao.py](/c:/Apps/app_mpfm_end-main/services/agents/b3_calibracao.py):

- Ambos leem `Painel_Operador/dashboard-anp-radar/src/data/dashboard-data.json` via `PainelOperadorStagingService.data([...])`, blocos `limitMonitors` (B1) e `calibrationControl` (B3) — os mesmos já usados por `/api/painel-operador/technical-monitor` e `/calibration-control`. Nenhum recálculo de envelope/calibração foi feito; só leitura e alerta do que já vem pronto.
- **B1** também detecta e sinaliza quando o snapshot está desatualizado (achado `stale_snapshot`, severidade `info`) — importante porque `limitMonitors` não é recalculado em tempo real; no teste desta sessão, o snapshot mais recente era de **2026-07-05** (quase 3 meses antes da data do teste), então os 11 achados críticos de B1 podem não refletir mais o estado atual dos instrumentos.
- Ciclo do agendador atualizado para a ordem do guia: **A1 → A2 → B1 → B3 → C1 → C4 → C5 → F1**.

**Resultado real do teste** (contra `data/mpfm_local.db` + o snapshot Excel real, não dados sintéticos): B1 encontrou **11 instrumentos com status "critical"** (todos no mesmo snapshot de 05/07), B3 encontrou **1 calibração vencida** (`20FT2303`, certificado `LMV 48557-25`, vencida desde 21/01/2026). F1 consolidou **31 gaps abertos no total** (B1: 12 incl. stale_snapshot, B3: 1, C5: 18).

Ciclo completo com os 8 agentes via HTTP: **16s no total** (C1 é o mais lento, ~9,3s), app respondeu normalmente durante e depois. Idempotência reconfirmada (2 execuções seguidas de B1/B3/F1 mantiveram as mesmas 32 linhas, sem duplicar).

## Atualização (rodada 4) — Investigação de fonte viva (PI Vision / Painel ANP) e rotina de regeneração

Pedido do usuário: verificar se B1/B3 podem consultar PI Vision / Painel Operador ANP diretamente, em vez de depender do Excel/snapshot parado.

**Conclusão da investigação:** não existe nem nunca existiu conexão de API viva com PI System ou com o Painel Operador ANP neste código — ambos chegam como **planilhas exportadas manualmente** por ferramentas externas:
- PI Vision: [pi_vision_import_service.py](/c:/Apps/app_mpfm_end-main/services/importing/pi_vision_import_service.py) só importa um Excel gerado pelo "PI Vision Collector" (ferramenta separada, roda em `C:\PI_Vision_Collector\`).
- Painel Operador ANP: é uma aplicação externa cujas planilhas chegam em `C:\AplicativosMau\PainelOperador`.

**Mas existe um pipeline real e já funcional** — [build_dashboard_data.py](/c:/Apps/app_mpfm_end-main/Painel_Operador/dashboard-anp-radar/scripts/build_dashboard_data.py) — que lê essas pastas diretamente (configuradas em `config/data-sources.json`) e regenera o `dashboard-data.json` consumido por B1/B3. Confirmei que essas pastas **existem nesta máquina** com arquivos mais recentes (até ~07/08/2026) do que o snapshot atual (05/07/2026) — o gap é o pipeline não ter sido re-executado, não falta de dado.

**Tentativa de execução real:** rodei o pipeline manualmente. Travou por mais de 8 minutos sem terminar — uma das pastas de origem fica em `OneDrive - Equinor\...\03 REPORTS\00 - Daily Reports\2026`, provavelmente em modo "arquivos sob demanda" (download síncrono da nuvem). Parei o processo com segurança; o arquivo original não foi tocado (validado por hash/mtime/JSON íntegro).

### O que foi construído em resposta

[dashboard_snapshot_refresh.py](/c:/Apps/app_mpfm_end-main/services/agents/dashboard_snapshot_refresh.py) — rotina de suporte **separada** do ciclo A→F de 60 min (não é um agente da taxonomia A-F, é infraestrutura de apoio a B1/B3):

- Roda o pipeline como **subprocesso com timeout configurável** (`MPFM_DASHBOARD_REFRESH_TIMEOUT_SECONDS`, padrão 600s) — nunca trava o processo do servidor além do próprio timeout.
- Faz backup do `dashboard-data.json` antes de tentar, valida que o JSON gerado é íntegro, e **restaura automaticamente** o backup se o resultado vier corrompido.
- Grava o resultado (sucesso/falha/timeout) como achado em `methodology_flow_items` (`scope='agent:DASHREFRESH'`), consultável em `GET /api/agents/findings?agent_code=DASHREFRESH`.
- Agenda própria e independente do ciclo dos agentes (`MPFM_DASHBOARD_REFRESH_ENABLED`, `MPFM_DASHBOARD_REFRESH_INTERVAL_HOURS`, padrão 24h) — dispara 2 min após o servidor subir, depois no intervalo configurado.
- Disparo manual: `POST /api/agents/dashboard-refresh/run-now`.

**Testado:** com timeout curto (15s) para validar o caminho de timeout sem esperar 10 minutos — travou como esperado, gravou o achado corretamente ("Regeneração do snapshot travou (timeout de 15s)"), não alterou o arquivo original (JSON validado depois, `generatedAt` inalterado), não deixou backup órfão. Rota `/api/agents/dashboard-refresh/run-now` confirmada registrada via `/openapi.json` (não executada via HTTP nesta sessão para não travar a resposta por até 600s).

**Desligado por padrão** (`MPFM_DASHBOARD_REFRESH_ENABLED` ausente = false) — decisão pendente do usuário sobre quando ativar, idealmente só depois de confirmar a configuração do OneDrive ("sempre manter neste dispositivo") para a pasta de origem.

## Atualização (rodada 5) — C2 implementado lendo o SharePoint/OneDrive real, sem depender do Excel

Pedido do usuário: verificar as pastas reais do SharePoint (`02 MULTIPHASE MANAGEMENT SYSTEM` para Cartas ANP; `01 FPSO Bacalhau - Metering Management` para calibração/certificados) e, se possível, ler diretamente essas fontes em vez do JSON travado.

**Confirmado:** as duas pastas do link SharePoint estão sincronizadas nesta máquina via OneDrive (`C:\Users\MAUAM\OneDrive - Equinor\DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM` e `...- 01 FPSO Bacalhau - Metering Management`), com conteúdo **muito mais atual** que o snapshot Excel (arquivos de até 28/09/2026, contra 05/07/2026 do snapshot).

**Achado colateral importante:** ao investigar o instrumento `20FT2303` (que o B3 aponta como calibração vencida desde 21/01/2026, segundo o snapshot antigo), encontrei uma subpasta de calibração secundária mais recente (`2026-08-25`) na estrutura real de calibração (`01 METERING\02 FISCAL\01 OIL METERING SKID - 20JX101\01 Duty - 20FT2303\02 - Secondary\`). **O achado atual do B3 é muito provavelmente um falso positivo** causado pelo snapshot desatualizado — não corrigi isso automaticamente (não tenho certeza que esse é de fato o certificado válido sem abrir o arquivo), mas registro aqui para quem for revisar os achados de B3 saber que há evidência de calibração mais nova disponível.

**C2 (Cartas e Ofícios ANP) implementado** em [c2_cartas_anp.py](/c:/Apps/app_mpfm_end-main/services/agents/c2_cartas_anp.py), lendo diretamente `.../1. Documentos ANP/02 Ofícios Recebidos MPFM` (via listagem de arquivos/pastas, sem parsing de conteúdo, sem IA):
- Sinaliza itens recebidos/modificados nos últimos 30 dias (severidade `warn`) e itens cujo nome sugere alto risco regulatório — "auto de infra", "notifica", "multa", "auto de constata" (severidade `error`, mesmo se antigos).
- Caminhos configuráveis via `MPFM_CARTAS_ANP_RECEBIDOS_DIR` / `MPFM_CARTAS_ANP_ENVIADAS_DIR` (fallback = caminho confirmado nesta sessão, específico desta máquina/usuário).
- Achado é fechado manualmente pelo humano via `PUT /api/methodology-flow/items/{id}` (rota já existente) — o agente nunca resolve um achado sozinho por ele ter "envelhecido", evitando esconder pendência sem revisão.
- Adicionado ao ciclo (`A1 → A2 → B1 → B3 → C1 → C2 → C4 → C5 → F1`) e ao `F1.SOURCE_AGENTS`.

**Resultado real do teste:** 12 itens verificados em "Ofícios Recebidos", **5 achados abertos** — 4 avisos de itens recentes (autorizações de uso/comissionamento de Fev–Jun/2026) e **1 erro de alto risco**: *"05. Jun 26 - Auto de Infração_Suposto Atraso no envio dos Rel de desempenho"*, ainda com atividade em 28/09/2026 — ou seja, um **auto de infração real, possivelmente ainda em aberto**, que o snapshot Excel nunca teria mostrado. F1 consolidou o total para **36 gaps abertos** (B1: 12, B3: 1, C2: 5, C5: 18).

Idempotência confirmada (2 execuções seguidas mantiveram os mesmos 38 achados no total, sem duplicar). Ciclo completo agora com **9 agentes** via HTTP: ~17s no total, app saudável durante e depois.

## Atualização (rodada 6) — Todos os agentes restantes implementados (A3, B2, C3, D1, D2, D3, E1, E2, F0, F2, F3)

Pedido do usuário: terminar de construir todos os agentes do guia antes de parar para triar achados.

**Implementados nesta rodada** (todos N1, exceto onde indicado), cada um investigado contra dados reais antes de codificar:

| Agente | Arquivo | Fonte de dado real | Resultado do teste |
|---|---|---|---|
| A3 — Qualidade de Parsing | [a3_qualidade_parsing.py](/c:/Apps/app_mpfm_end-main/services/agents/a3_qualidade_parsing.py) | `validation_issues` (pdf/txt_rule_validation_failed, duplicate_hourly) | 9 achados (duplicidade horária recente) |
| B2 — CV/Incerteza | [b2_cv_criterios.py](/c:/Apps/app_mpfm_end-main/services/agents/b2_cv_criterios.py) | `painel_operador_cv_config_snapshots` (diff entre snapshots consecutivos) | 0 mudanças reais; **snapshot só cobre 01–02/06/2026** (`stale_snapshot`) |
| C3 — SGM-FM | [c3_sgmfm.py](/c:/Apps/app_mpfm_end-main/services/agents/c3_sgmfm.py) | `sgmfm_rotina_diaria` (1 linha total), `sgmfm_logbook` (0 linhas) | 2 achados **severidade `info`** (possível não adoção, não alarmado como erro) |
| D1 — Reconciliação MPFM×SEP | [d1_reconciliacao.py](/c:/Apps/app_mpfm_end-main/services/agents/d1_reconciliacao.py) | `recon_runs` + `sep_alignments`, 3 grupos oficiais | 3 achados — confirma que **nenhum dos 3 grupos tem reconciliação/alinhamento ativo** |
| D2 — Balanço Tanque/Gás | [d2_balanco_tanque_gas.py](/c:/Apps/app_mpfm_end-main/services/agents/d2_balanco_tanque_gas.py) | `painel_operador_tank_balance`/`gas_balance`/`offspec_tank` (status já calculado) | 6 achados (linhas "atenção" + snapshots parados em ~jul/2026) |
| D3 — Amostragem/Qualidade | [d3_amostragem_qualidade.py](/c:/Apps/app_mpfm_end-main/services/agents/d3_amostragem_qualidade.py) | `painel_operador_quality_lab_samples` | 2 achados (amostras "atenção" + última amostra de 08/07/2026) |
| E1 — Fila de Alarmes | [e1_alarmes.py](/c:/Apps/app_mpfm_end-main/services/agents/e1_alarmes.py) | `alarm_records` — **8.109 alarmes críticos abertos** | 1 achado consolidado (nunca 1 linha por alarme — evita inundar a tabela) |
| E2 — Checklist Diário | [e2_checklist_diario.py](/c:/Apps/app_mpfm_end-main/services/agents/e2_checklist_diario.py) | `painel_operador_daily_checklist_runs` | 1 achado — última importação de 09/07/2026 (82 dias) |
| F1 — Auditor (já existia) | [f1_auditor.py](/c:/Apps/app_mpfm_end-main/services/agents/f1_auditor.py) | consolidação A/B/C group | ampliado para incluir C2 |
| F2 — Backup/Recuperação (N3) | [f2_backup_recuperacao.py](/c:/Apps/app_mpfm_end-main/services/agents/f2_backup_recuperacao.py) | `data/backups/mpfm_daily_*.db` | 0 achados — backup saudável (rodou há 30 min) |
| F3 — Exportação (N2) | [f3_exportacao_distribuicao.py](/c:/Apps/app_mpfm_end-main/services/agents/f3_exportacao_distribuicao.py) | `data/outputs/xml042_lote_<mês>.zip` | 0 achados — lote de setembro já existe |
| F0 — Orquestrador/Digest | [f0_orquestrador.py](/c:/Apps/app_mpfm_end-main/services/agents/f0_orquestrador.py) | consolida achados de **todos** os 18 agentes A–E + F1–F3 | digest único: **62 achados abertos em 12 agentes, 31 de severidade ERROR** |

**Decisões de escopo conscientes (documentadas no código de cada agente, não escondidas):**
- **E1** nunca cria um achado por alarme (haveria milhares) — sempre 1 achado consolidado por severidade, com os 10 mais antigos no payload.
- **C3** usa severidade `info` (não `warn`/`error`) porque os dados sugerem baixíssima adoção da funcionalidade (1 linha total em `sgmfm_rotina_diaria`), não necessariamente uma não conformidade real.
- **D3** não afirma que uma amostra "foi perdida" (não há tabela de programação) — só reporta ausência de coleta recente.
- **F3** ficou com escopo reduzido: só confirma geração do lote XML 042; não há mecanismo de distribuição (e-mail/upload) no código para os demais artefatos citados no guia original (BOE mensal, cartas de poço) — implementar isso é decisão de produto pendente.
- **F0** escala achados abertos há 14+ dias como candidatos a "esquecidos" (`escalate`), mas nunca resolve nada sozinho.

**Validação:** todos os 11 agentes testados standalone contra `data/mpfm_local.db` real (não sintético); idempotência confirmada (65→65 achados em 2 execuções seguidas); ciclo completo com os **20 agentes** via HTTP após reiniciar o servidor: **~10s no total**, todos `ok`, app saudável antes/durante/depois (`/api/deadlines` 200 OK).

**Estado final do dia:** 62 achados abertos em 12 agentes ativos (A3=9, B1=12, B2=1, B3=1, C2=5, C3=2, C5=18, D1=3, D2=6, D3=2, E1=1, E2=2), 31 de severidade ERROR. C1, C4, F1, F2, F3 e F0 não têm achados de "problema" próprios neste momento (F1/F0 geram o digest mesmo sem gaps). Nenhuma triagem foi feita ainda — fica para a próxima etapa, por decisão explícita do usuário ("terminar tudo e depois rodar e resolver oq achar").
