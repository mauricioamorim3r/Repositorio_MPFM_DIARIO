# Nota de viabilidade — pacote de agentes (verificação contra o código real)

Data: 29/09/2026. Complementa [agentes_mpfm_end_to_end.md](./agentes_mpfm_end_to_end.md), copiado de `para_repositorio_mpfm/docs/agents` para este local conforme instruído no `LEIA-ME.md` original do pacote.

## Conclusão

**Viável e benéfico.** O guia foi checado linha a linha contra o código do MPFM Manager (não aceito por fé) e ~95% das referências a tabelas e rotas batem exatamente com o que existe. O caso motivador (poço sem XML 042 por meses) é real, não hipotético. A Fase 1 do roadmap (A1, A2, C1, C5, F1) é de baixo risco porque reaproveita infraestrutura já em produção.

## O que já existe e reduz o custo de implementação

- Todas as tabelas citadas no guia (`deadline_items`, `xml042_documents`, `well_catalog_042`, `sep_alignments`, `recon_runs`, `validation_issues`, `alarm_records`, `sgmfm_rotina_diaria`, `painel_operador_*`) existem em [db_schema.py](/c:/Apps/app_mpfm_end-main/db_schema.py) com as colunas descritas.
- Todas as rotas citadas (`/api/auto-folder-monitor`, `/api/calendar-repair/run`, `/api/xml042/candidates`, `/api/painel-operador/cartas-anp`, `/api/recon/calcular`, `/api/deadlines`, `/api/admin/recovery/*`) existem nos módulos apontados.
- Já existe um framework genérico de ação de IA com aprovação humana — `ai_actions` (`pending → approve/archive`) em [routes/ai_routes.py](/c:/Apps/app_mpfm_end-main/routes/ai_routes.py) — que é exatamente o padrão de governança N2 pedido para os agentes.
- Já existe abstração multi-provedor de LLM (Gemini configurado, mais Azure/OpenAI/Anthropic) em [services/ai_assistant.py](/c:/Apps/app_mpfm_end-main/services/ai_assistant.py), reaproveitável por C2 e F0.
- **Dois agentes propostos já têm um protótipo funcionando:** `POST /api/ai/agent/alarms` (≈ **E1**) e `POST /api/ai/agent/fechamento` (≈ parte de A2/F1), em [routes/ai_agent_routes.py](/c:/Apps/app_mpfm_end-main/routes/ai_agent_routes.py).

## O que falta construir (não coberto explicitamente no guia)

| Lacuna | Impacto | Onde tratar |
|---|---|---|
| Não há scheduler/fila de jobs — a única execução periódica hoje é uma `threading.Thread` manual do monitor de pastas | Bloqueia o F0 e a cadência diária A→B→D→C→E do roadmap | Introduzir um agendador simples (ex.: APScheduler embutido) antes da Fase 2. Não há `apscheduler` no `requirements*.txt` hoje — é dependência nova |
| `painel_operador_cartas_anp` é servido a partir de Excel (`service.data(["cartasAnp"])`), não de uma tabela SQL | O agente **C2** vai precisar ler arquivo, não só SQL — mais frágil a mudança de layout da planilha | Avaliar migrar para tabela antes de automatizar C2, ou aceitar o acoplamento ao Excel como está |
| Contenção observada no processo em produção (endpoint de relatório mensal sem responder por 240s nesta sessão) | Rodar 20 vigias sobre a mesma base SQLite sem cuidado pode agravar concorrência | Medir antes de escalar da Fase 1 para a Fase 2/3; considerar conexões somente leitura dedicadas para os agentes N1 |

## Atualização (29/09, revisão 2) — o backbone de governança é mais completo do que eu havia registrado

Ao inspecionar [routes/methodology_flow_routes.py](/c:/Apps/app_mpfm_end-main/routes/methodology_flow_routes.py) e [routes/ai_routes.py](/c:/Apps/app_mpfm_end-main/routes/ai_routes.py) em detalhe, encontrei uma cadeia **já implementada e funcionando** que cobre boa parte do que eu havia listado como lacuna (`agent_findings`/`agent_runs`):

1. **`ai_action_requests`** ([db_schema.py](/c:/Apps/app_mpfm_end-main/db_schema.py)) — fila de ações propostas por IA com `status: pending/approved/...`, `requested_by`, `approved_by`, `payload_json`, `result_json`. É exatamente o padrão N2 (sugere e prepara) que o guia pede.
2. **`methodology_flow_items`** (criada por `_ensure_methodology_flow_items_table`, usada tanto em `methodology_flow_routes.py` quanto em `ai_routes.py`) — tabela genérica de "itens de trilha" com `item_type` (nota/decisao/pendencia/revisao), `scope`, `status`, `owner`, `due_date`, `summary`, `payload_json`, vinculada a `recon_runs`. Já existe CRUD completo (`GET/POST/PUT/DELETE /api/methodology-flow/items`).
3. **`_materialize_ai_action_as_flow_item`** — a função-ponte: quando uma `ai_action_request` é aprovada, ela vira uma linha em `methodology_flow_items`. Ou seja, **o fluxo "achado → proposta → aprovação humana → registro rastreável" já existe de ponta a ponta**, só que hoje amarrado ao contexto de reconciliação (`run_id → recon_runs`).
4. **`ai_write_audit_log`** ([db_schema.py](/c:/Apps/app_mpfm_end-main/db_schema.py)) — log de auditoria de toda escrita feita pela IA via tool-calling (nunca expõe DELETE). Cobre o requisito de trilha de auditoria do nível N3.

**Correção à recomendação anterior:** não é necessário criar `agent_findings`/`agent_runs` do zero. O caminho de menor esforço é **generalizar `methodology_flow_items`** para aceitar `scope` sem depender de `recon_runs` (hoje `run_id` tem FK obrigatória para essa tabela) — por exemplo, tornando `run_id` opcional/nulo e usando `item_key` para referenciar o "achado" de qualquer agente (ex.: `A1:2026-09-29:B05`), em vez de criar uma tabela paralela.

- **Endpoints E1/A2 já existem, mas são reativos, não autônomos:** `POST /api/ai/agent/alarms` e `POST /api/ai/agent/fechamento` ([routes/ai_agent_routes.py](/c:/Apps/app_mpfm_end-main/routes/ai_agent_routes.py)) chamam a LLM sob demanda e devolvem texto — não persistem em `methodology_flow_items`/`ai_action_requests` automaticamente, nem rodam em agenda. Faltam dois passos para virarem "agentes" no sentido do guia: (a) rodar em agenda (scheduler), (b) gravar o achado como `ai_action_requests`/`methodology_flow_items` em vez de só retornar texto para uma conversa.

## Recomendação de sequência (revisada)

1. **Fase 1 como está (A1, A2, C1, C5, F1)** — maior retorno, reaproveita quase tudo.
2. **Antes de codificar A1/A2/C1/C5/F1:** decidir se `methodology_flow_items` vira o registro genérico de achados (recomendado, menor esforço) ou se cria uma tabela nova dedicada — não fazer as duas coisas.
3. **Resolver o agendador** (nova dependência, ex. APScheduler) — pré-requisito de A1/A2 rodarem sem intervenção manual.
4. **Adaptar `/api/ai/agent/alarms` e `/api/ai/agent/fechamento`** para gravar o resultado como `ai_action_requests` (não só retornar texto) — assim eles passam a alimentar a mesma fila de aprovação que os novos agentes vão usar, em vez de ficar isolados.
5. Reavaliar C2 (Cartas ANP) quanto à fonte de dado (Excel vs. tabela) antes de automatizar.
