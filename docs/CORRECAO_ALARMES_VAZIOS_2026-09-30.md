# Correção: tela "Alarmes MPFM" sempre vazia

Data: 30/09/2026. Pergunta do usuário: "a tela Alarmes possui algum banco de dados? toda vez que entro em alarmes está vazio... o que subimos dos alarmes não fica por aqui?"

## Resposta curta

Sim, existe banco de dados, e ele **não estava vazio** — `alarm_records` tinha 33.618 linhas (33.348 ativas) no momento da investigação. O problema era um **bug de correspondência de caminho de arquivo** no frontend, não ausência de dado.

## Causa raiz (2 bugs relacionados)

### Bug 1 — filtro incorreto por padrão (o que causava a tela vazia)
Toda vez que a tela abria, `loadAlarmWorkspace()` chamava `GET /api/alarmes/latest-pdf-preview`, que devolve uma prévia do PDF mais recente na pasta de **upload local temporário** (`data/uploads/alarmes/`). O frontend então **fixava esse caminho como filtro obrigatório** (`source_ref`) para a grade principal de ocorrências (item 4 da tela) e para os KPIs de resumo.

O problema: os alarmes **realmente persistidos** no banco têm `source_ref` apontando para o caminho de origem usado no momento da importação real (pipeline automático de pasta), que quase nunca é igual ao caminho do arquivo de prévia temporário. Resultado: o filtro nunca batia com nada, e a grade sempre voltava vazia — não importa quantos alarmes existissem no banco.

**Correção:** [app.alarme.js](/c:/Apps/app_mpfm_end-main/static/app.alarme.js) — `loadAlarmWorkspace()` não fixa mais `workspace.currentSourceRef` a partir da prévia passiva. A prévia continua sendo mostrada (informativa), mas a grade principal e os KPIs agora não têm filtro de arquivo por padrão — mostram todos os alarmes do banco. `resetAlarmFilters()` ("Limpar filtros") também limpa esse vínculo, para o caso de o usuário ter acabado de analisar um PDF manualmente e querer voltar à visão geral.

### Bug 2 — lentidão/instabilidade (achado durante a investigação)
`_latest_alarm_pdf_paths()` em [alarme_routes.py](/c:/Apps/app_mpfm_end-main/routes/alarme_routes.py) retornava **todos os PDFs já acumulados** na pasta de upload (76 arquivos, de meses de uso), e `preview_alarm_pdf_import()` reprocessa (parseia) cada um deles **do zero, a cada vez que a tela carrega**. Isso fazia o endpoint `/api/alarmes/latest-pdf-preview` demorar minutos e, em um teste desta sessão, chegou a derrubar o processo do servidor.

**Correção:** a função agora retorna só o **lote mais recente** (arquivos com até 5 minutos de diferença do mais novo), reduzindo de 76 para ~28 arquivos no caso testado. Tempo do endpoint caiu de "trava/derruba o servidor" para ~16s.

## Validação

- `GET /api/alarmes?limit=5` (sem filtro de source_ref): confirmado retornando alarmes reais (incidentes de 20/08/2026, banco B08, severidade crítica, etc.).
- Testado no navegador: após a correção, a tela "Alarmes MPFM" carregou **50 linhas reais** de ocorrências (18–20/08/2026) na grade principal, com detalhe do primeiro incidente aberto automaticamente — confirmado via árvore de acessibilidade da página, não só via API.
- Endpoint de prévia testado isoladamente: ~16s (antes: 8+ minutos / travava o servidor).

## Achado secundário (não corrigido, fica registrado)

Os dados persistidos de alarmes vão só até **20/08/2026** — mais de um mês desatualizado em relação à data de hoje (30/09/2026). Isso já havia sido identificado independentemente pelo agente **E1** (fila de alarmes) na Fase 1 dos agentes de monitoramento. Há um PDF de 16/09 sentado na pasta de upload que nunca foi efetivamente importado — vale investigar por que esse upload não persistiu, se alguém precisar dos dados de setembro.

## Atualização — Setembro importado direto da origem (OneDrive)

Pedido do usuário: indicou o caminho real de origem —
`...DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM\3.1 Registros Diarios MPFM\3.1.7_ALARMES_FCS_320\2026\09. Setembro` — pedindo para ver os alarmes de lá.

Confirmei que a pasta tem os **28 PDFs reais** de setembro (01 a 28), nunca importados. Em vez de depender da tela de upload (que copia para `data/uploads/alarmes` e alimentou os 2 bugs corrigidos acima), importei **diretamente da pasta de origem**, reaproveitando a mesma função de serviço já usada pela rota de upload (`import_alarm_pdfs`, sem duplicar lógica):

```python
from repositories.alarme import AlarmRepository
from services.alarme import import_alarm_pdfs
pdfs = sorted(folder.glob("*.pdf"))  # pasta OneDrive de origem
import_alarm_pdfs(pdfs, AlarmRepository(db_conn))
```

**Resultado:** 1.958 registros importados (1.530 eventos + 428 incidentes), cobrindo os 29 dias de setembro disponíveis no momento (dados chegam até **29/09/2026** — o dia 29 já estava na pasta, mesmo antes do fim do mês). `source_ref` gravado corretamente com o caminho real do OneDrive (mesmo padrão dos registros históricos), não o caminho de upload temporário — evita reproduzir o Bug 1.

**Validado:**
- Banco: `MAX(production_date)` foi de `2026-08-20` para `2026-09-29`; total geral 33.618 → **35.576** registros.
- Tela "Alarmes MPFM": grade principal agora mostra ocorrências reais de 28-29/09/2026 no topo (mais recentes primeiro), confirmado via inspeção da página no navegador.
- Agente **E1** (fila de alarmes) re-executado: fila de críticos abertos foi de 8.109 para **9.136**, `max_production_date` atualizado para 2026-09-29.

Import idempotente (dedup por `source_kind+source_ref+source_sheet+record_type+external_code` em `AlarmRepository.save_alarm`) — pode ser rodado de novo sem duplicar caso o mês seja reprocessado.
