# Interface "Agentes IA" — perfil detalhado por agente

Data: 29/09/2026. Responde ao pedido: "onde consigo ver, visualizar, saber oq tão fazendo... um perfil detalhado e único para cada um deles".

## O que existia antes

Nada — os 20 agentes + DASHREFRESH só eram visíveis via API JSON crua (`GET /api/agents/status`, `/findings`). Não havia UI. A UI existente de `methodology_flow_items` (página "Fluxo Metodológico") é amarrada a `run_id` de reconciliação e não serve para achados de agente (`run_id` sempre `NULL`).

## O que foi construído

### Backend
- [services/agents/registry.py](/c:/Apps/app_mpfm_end-main/services/agents/registry.py) — metadados estáticos de cada agente (missão real, pergunta, camada, nível, dados de entrada, arquivo, variáveis de configuração) — fonte única de verdade, escrita a partir do que cada módulo **realmente faz**, não da descrição aspiracional do guia original.
- Novas rotas em [routes/agents_routes.py](/c:/Apps/app_mpfm_end-main/routes/agents_routes.py):
  - `GET /api/agents/registry` — metadados + config global.
  - `GET /api/agents/overview` — 1 chamada combinando registro + última execução + achados abertos por severidade + propostas pendentes, por agente (evita N chamadas no frontend).
  - `GET /api/agents/actions?agent_code=X` — propostas N2 (`ai_action_requests`) filtradas por agente.

### Frontend
- Nova página "Agentes IA" no menu (grupo Administração), com:
  - **Card "Ciclo automático"**: liga/desliga, intervalo atual.
  - **Grade de 21 cards** (20 agentes + DASHREFRESH), cada um mostrando: código, nome, camada, nível de autonomia, badge de última execução (ok/erro/nunca rodou), achados abertos por severidade, propostas pendentes.
  - **Perfil detalhado** (ao clicar num card), com 4 abas:
    - **Visão Geral**: camada, nível, pergunta que responde, missão real, arquivo-fonte, última execução, dados de entrada.
    - **Achados**: tabela filtrável (abertos/resolvidos/todos) com severidade, título, resumo, data.
    - **Ações/Propostas**: propostas N2 pendentes/aprovadas/arquivadas, com botões **Aprovar**/**Arquivar** ligados diretamente em `/api/ai/actions/{id}/approve|archive` (já existente — nenhuma aprovação nova foi inventada).
    - **Configuração**: variáveis de ambiente que afetam aquele agente especificamente (nome, descrição, valor atual, padrão).
  - Botão **"▶ Rodar agora"** por agente, chamando `/api/agents/{codigo}/run-now`.

Arquivos novos: [static/app.agentes.js](/c:/Apps/app_mpfm_end-main/static/app.agentes.js), [static/app.agentes.css](/c:/Apps/app_mpfm_end-main/static/app.agentes.css). Integrado ao roteamento SPA existente (`index.html`, `app.main.js`) seguindo o mesmo padrão de lazy-load das demais páginas.

## Validação

Testado visualmente no navegador (não só compilado):
- Grade renderiza os 21 agentes com dados reais (severidades, contagens, timestamps corretos).
- Clique no card B1 abre o perfil; aba "Achados" mostra os 12 achados reais (incl. o de snapshot desatualizado).
- Aba "Configuração" do C2 mostra as 2 variáveis de ambiente reais (`MPFM_CARTAS_ANP_RECEBIDOS_DIR`/`ENVIADAS_DIR`), com valor atual "(vazio, usando padrão)".
- Aba "Ações/Propostas" do C4 mostra a proposta pendente real ("Relatório mensal de 2026-08 pronto para revisão") com botões Aprovar/Arquivar funcionais (não cliquei em Aprovar para não alterar estado sem instrução explícita).

## Nota operacional

Durante o teste, um processo antigo do servidor (PID 22664) ficou preso na porta 8765 de um restart anterior desta sessão e precisou ser encerrado manualmente antes de subir a versão nova — vale lembrar disso se outro restart for necessário no futuro.

## Atualização — Pausar/retomar agentes (individual, em lote, por camada)

Pedido do usuário: "como desligamos ou pausamos os agentes... um a um, todos, em grupo". Antes só existia o interruptor global `MPFM_AGENTS_ENABLED` (exige reiniciar o servidor) — sem granularidade nenhuma.

### Backend
- Nova tabela `agent_settings` (`agent_code`, `enabled`, `updated_at`, `updated_by`) em [db_schema.py](/c:/Apps/app_mpfm_end-main/db_schema.py). Ausência de linha = habilitado (padrão).
- [services/agents/agent_settings_service.py](/c:/Apps/app_mpfm_end-main/services/agents/agent_settings_service.py) — `is_enabled`, `set_enabled`, `set_enabled_bulk`, `get_all_settings`.
- [scheduler.py](/c:/Apps/app_mpfm_end-main/services/agents/scheduler.py) — `_run_daily_cycle` consulta `agent_settings` antes de cada agente e **pula** os pausados (registra `{"skipped": true, "reason": "paused"}` em vez de rodar). Execução manual (`run-now`) **não** respeita a pausa de propósito — permite testar um agente pausado antes de reativá-lo.
- Novas rotas em [routes/agents_routes.py](/c:/Apps/app_mpfm_end-main/routes/agents_routes.py):
  - `POST /api/agents/{codigo}/pause` | `/resume` — individual.
  - `POST /api/agents/bulk-pause` | `/bulk-resume` — corpo opcional `{"codes": [...]}` ou `{"layer": "B"}`; sem nenhum dos dois = todos.
  - `enabled` incluído em `GET /api/agents/overview`.

### Frontend
- Grade agora agrupada por camada (A-F, Suporte), cada grupo com cabeçalho + botões **"⏸ Pausar camada"** / **"▶ Retomar camada"**.
- Cada card tem um botão pequeno de pausa/retomada individual; agente pausado fica com borda tracejada, opacidade reduzida e badge "pausado".
- Card "Ciclo automático" ganhou **"⏸ Pausar todos"** / **"▶ Retomar todos"**.
- Painel de detalhe ganhou botão **"⏸ Pausar"/"▶ Retomar"** ao lado de "Rodar agora".
- Ações em lote pedem confirmação (`confirm()`) antes de aplicar.

### Validação
Testado via API (`POST /api/agents/A1/pause` → `{"enabled": false}` → `/resume` → `{"enabled": true}`) e visualmente no navegador: cliquei no botão de pausa do card A1, a UI atualizou imediatamente mostrando "pausado" com borda tracejada e o ícone virou play; cliquei de novo para reativar e voltou ao normal — sem precisar reiniciar o servidor em nenhum momento.
