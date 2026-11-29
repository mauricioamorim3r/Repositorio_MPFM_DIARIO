# Guia de Estudo — Arquitetura de Agentes de IA para Governança End-to-End do Sistema de Gestão Multifásico (MPFM)

**Data:** 18/09/2026
**Finalidade:** material de estudo/planejamento. Não é uma implementação; é a análise de quantos agentes seriam necessários, o que cada um faria, com que dados, com que gatilhos e com que nível de autonomia, para cobrir 100% do ciclo de vida do dado — da pasta de rede até o envio regulatório à ANP — sem lacunas de conformidade.

---

## 1. Como este guia foi construído

Em vez de propor agentes genéricos, foi feito um levantamento real da aplicação MPFM Manager para ancorar cada agente em uma funcionalidade que **já existe** (rota, serviço ou tabela), evitando redesenhar o sistema:

- **~180 endpoints de API** mapeados em `routes/*.py` (ingestão, cadastro, cards diários, alarmes, reconciliação, XML 042, painel do operador, SGM-FM, prazos, admin/recovery, exportação).
- **38 módulos de serviço** em `services/*` (importação, alarme, relatórios mensais, monitoramento, painel do operador, SEP, SGM-FM, XML 042, IA/ferramentas).
- **Tabelas de banco já regulatórias por natureza**, por exemplo:
  - `deadline_items` já possui `norm_ref`, `evidence_required`, `responsible_area`, `trigger_event`, `risk_level`, `recommended_action` — ou seja, o "cronograma regulatório" pedido já tem um lugar para existir, falta um agente que o alimente e vigie.
  - `painel_operador_cv_config_snapshots` / `_cv_config_changes` já capturam mudanças de parâmetros do Computador de Vazão (CV) — a base para o "agente de critérios/variáveis".
  - `painel_operador_measurement_limits` já guarda faixas calibradas (PAM) e alarmes — a base do "agente de envelope".
  - `xml042_documents`, `xml042_imported_files/rows`, `well_catalog_042` — a base do "agente XML 042/ANP".
  - `painel_operador_cartas_anp`, `painel_operador_anp_exports*` — já existe leitura de Cartas/Ofícios ANP e exportações ANP.

Cada agente proposto abaixo é, portanto, um **consumidor/produtor de dados de uma dessas tabelas/rotas já existentes**, e não uma peça nova desconectada do sistema.

---

## 2. Princípio de governança (não negociável)

> **Nenhum agente autônomo deve enviar dado à ANP, aprovar XML 042 fiscal, ou alterar um envelope de medição sem uma etapa de confirmação humana registrada.**

Todos os agentes abaixo são classificados em 3 níveis de autonomia:

| Nível | Significado | Exemplo |
|---|---|---|
| **N1 — Observa e alerta** | Só lê, compara e notifica. Não grava nada. | Vigia de pastas, vigia de horários |
| **N2 — Sugere e prepara** | Gera um rascunho/preview e aguarda aprovação humana para persistir. | Agente XML 042 monta o candidato; humano aprova |
| **N3 — Executa com trilha de auditoria** | Só em tarefas operacionalmente reversíveis e já testadas (ex.: reparo de calendário, backup). Toda ação grava quem/quando/o quê. | Agente de calendário, agente de backup |

Nenhum agente deve operar em **N4 (execução irreversível sem revisão)** para qualquer ação que toque XML 042, Cartas ANP, ou relatórios oficiais.

---

## 3. Arquitetura em 6 camadas + orquestrador

```
                         ┌───────────────────────────┐
                         │   AGENTE ORQUESTRADOR (0)  │
                         │  agenda diária · digest ·  │
                         │  escalonamento de exceções │
                         └─────────────┬─────────────┘
                                       │
   ┌───────────────┬───────────────┬──┴────────────┬───────────────┬───────────────┐
   ▼               ▼               ▼               ▼               ▼               ▼
CAMADA A        CAMADA B        CAMADA C        CAMADA D        CAMADA E        CAMADA F
Ingestão &      Medição,        Regulatório     Reconciliação   Operação &      Governança,
Completude      Envelope &      ANP / XML 042   & Balanços      Alarmes         Auditoria &
                Incerteza                                                       Infraestrutura
```

A ordem de execução diária recomendada é **A → B → D → C → E**, com **F** rodando em paralelo (auditoria contínua) e **orquestrador (0)** consolidando o resultado no fim do dia. Ou seja: primeiro garante-se que o dado chegou e está íntegro (A), depois que está dentro do envelope/critério (B), depois reconcilia-se (D), só então se gera o documento regulatório (C), e por fim atualiza-se o operacional (E).

---

## 4. Registro de agentes (18 agentes especializados + 1 orquestrador)

### CAMADA A — Ingestão & Completude de Dados

**A1. Agente Vigia de Pastas e Arquivos (File Watcher)**
- **Missão:** conferir, todos os dias, se os arquivos esperados chegaram nas pastas de rede (`3.1 Registros Diarios MPFM`, `Zip\Registros Automacao Email`, etc.): Daily, Hourly, alarmes FCS320, XML 042 recebidos.
- **Gatilho:** varredura agendada (ex.: a cada 30–60 min) + varredura sob demanda.
- **Dados de entrada:** sistema de arquivos de rede; `source_files_raw`, `files_imported`.
- **Saída:** lista de arquivos esperados vs. recebidos, por banco (B03/B05/B08/B10/B13/B15) e por tipo (Daily/Hourly/Alarme/XML).
- **Nível de autonomia:** N1 (observa e alerta). Pode disparar import automático apenas para arquivos **novos e nunca vistos** (idempotente), nunca reprocessar por mudança de `mtime` sem checagem de hash.
- **Já existe como base:** `/api/auto-folder-monitor`, `/api/process-folder`, `services/importing/import_pipeline_service.py`.

**A2. Agente de Completude Horária/Diária (Calendar Coverage Agent)**
- **Missão:** para cada dia operacional, confirmar 24/24 horas e 6/6 bancos antes de considerar o dia "fechado"; aplicar corretamente a regra de janela (arquivo `HH=00` do dia seguinte fecha a hora 23 do dia anterior).
- **Gatilho:** ao final de cada varredura da Camada A; diariamente às 01:00 para fechar o dia anterior.
- **Dados de entrada:** `source_files_raw` (report_start/report_end), `measurements_curated`.
- **Saída:** matriz "dia × banco × hora", status do dia (aberto/fechado/pendente), motivo do gap.
- **Nível de autonomia:** N1, com N3 apenas para o botão já existente "Reparar calendário".
- **Já existe como base:** `/api/calendar-repair/run`, `/api/monthly-gap-scan`.

**A3. Agente de Qualidade de Parsing (Ingestion QA)**
- **Missão:** validar se o parser está extraindo TAGs esperadas (ativas no cadastro na data de conteúdo), sinalizar falsos positivos/negativos, versão de parser desatualizada, cache inconsistente.
- **Gatilho:** após cada ingestão em lote.
- **Dados de entrada:** `validation_issues`, `cadastro.json`, `PARSER_VERSION`.
- **Saída:** relatório de divergências TAG-a-TAG, recomendação de invalidar cache.
- **Nível de autonomia:** N1/N2 (pode sugerir a troca de `PARSER_VERSION`, nunca aplica sozinho).

---

### CAMADA B — Medição, Envelope de Operação & Incerteza

**B1. Agente de Envelope de Medição (Operating Range / Envelope Control)**
- **Missão:** verificar diariamente se cada TAG opera dentro da faixa calibrada (PAM mín/máx) e dos alarmes configurados; sinalizar quando um poço opera fora do envelope aprovado por período relevante.
- **Dados de entrada:** `painel_operador_measurement_limits`, `measurements_curated`.
- **Saída:** lista de excursões de envelope por TAG/dia/duração, com severidade.
- **Nível de autonomia:** N1.
- **Já existe como base:** `/api/painel-operador/measurement-limits`, `/api/painel-operador/operating-ranges`.

**B2. Agente de Critérios, CV (Computador de Vazão) e Incerteza**
- **Missão:** monitorar mudanças de parâmetros do Computador de Vazão (CV/FCS), sinalizar alterações não documentadas, acompanhar incerteza de medição associada a PVT.
- **Dados de entrada:** `painel_operador_cv_config_snapshots`, `painel_operador_cv_config_changes`, `pvt_params`, `sgmfm_analise_pvt`.
- **Saída:** diff de configuração do CV (antes/depois, quem mudou, quando), alerta de incerteza fora do esperado.
- **Nível de autonomia:** N1 (é o agente mais sensível a falso-positivo/negativo; deve sempre citar o parâmetro exato e o arquivo-fonte).
- **Já existe como base:** `/api/painel-operador/calibration-control`, `/api/painel-operador/technical-monitor`.

**B3. Agente de Calibração**
- **Missão:** acompanhar prazos e evidências de calibração de instrumentos (datas de última calibração, próxima calibração, certificados).
- **Dados de entrada:** `painel_operador_measurement_limits` (evidence_ref), `deadline_items` (categoria calibração).
- **Saída:** lista de instrumentos com calibração vencida/próxima do vencimento.
- **Nível de autonomia:** N1, alimenta diretamente o Agente de Prazos (C5).

---

### CAMADA C — Regulatório ANP (XML 042, Cartas, Relatórios, Prazos)

**C1. Agente XML 042 (Geração, Aprovação e Rastreio ANP)**
- **Missão:** identificar candidatos elegíveis (dia × poço × banco), sinalizar poços "sem cadastro" (`catalog_missing`) antes que isso vire gap de meses, preparar o candidato e **aguardar aprovação humana** para gerar/enviar.
- **Dados de entrada:** `well_catalog_042`, `tpoc_daily_potential_curated`, `xml042_documents`, `xml042_imported_rows`.
- **Saída:** matriz de cobertura "dia × poço × tipo M", lista de pendências de cadastro ANP.
- **Nível de autonomia:** N2 para geração (prepara, humano aprova) — é exatamente o fluxo que já usamos manualmente (candidatos → aprovar → gerar → lote).
- **Já existe como base:** `/api/xml042/candidates`, `/api/xml042/approve`, `/api/xml042/batch-process`.
- **Gap típico que este agente evita:** um poço subsea produzindo normalmente (ex.: caso real do PE_EO105) mas nunca gerando XML 042 por meses, por falta de cadastro — hoje só descoberto quando alguém pergunta manualmente.

**C2. Agente de Cartas e Ofícios ANP**
- **Missão:** ler e classificar cartas/ofícios ANP recebidos, extrair prazos e obrigações, vincular ao Agente de Prazos (C5), sinalizar cartas sem resposta.
- **Dados de entrada:** `painel_operador_cartas_anp` (endpoint já existente), pasta de correspondência oficial.
- **Saída:** lista de cartas por status (pendente/respondida/vencida), com prazo e responsável.
- **Nível de autonomia:** N1/N2 (pode rascunhar resposta-modelo, nunca envia).

**C3. Agente SGM-FM (Rotina Diária, Logbook, "Atas")**
- **Missão:** verificar se a rotina diária do SGM-FM (`sgmfm_rotina_diaria`) e o logbook (`sgmfm_logbook`) foram preenchidos no prazo, cobrindo os registros que fazem as vezes de "atas" de operação/medição.
- **Dados de entrada:** `sgmfm_rotina_diaria`, `sgmfm_logbook`, `sgmfm_visibility_prefs`.
- **Saída:** lista de dias sem rotina/logbook preenchido, alerta de atraso.
- **Nível de autonomia:** N1.
- **Já existe como base:** `/api/sgmfm/{record_type}`, `/api/sgmfm/summary`.

**C4. Agente de Relatórios Periódicos (Mensal/Semestral/Anual)**
- **Missão:** garantir que os relatórios mensais e semestrais obrigatórios foram gerados, com os dados do período fechado (não parcial), e que a geração aconteceu dentro do prazo.
- **Dados de entrada:** `services/monthly_reports/*`, arquivos em `data/outputs`, `deadline_items` (periodicidade mensal/semestral).
- **Saída:** checklist "relatório X do mês Y — gerado? aprovado? enviado?".
- **Nível de autonomia:** N2 (prepara o relatório para revisão).
- **Já existe como base:** `/api/monthly-reports/preview`, `/api/monthly-reports/html`.

**C5. Agente de Prazos e Cronograma Regulatório (Deadlines/Agenda)**
- **Missão:** este é o agente "que vê o cronograma diário de atividades e traz os próximos itens a planejar" pedido. Cruza todos os prazos (calibração, cartas ANP, relatórios, boletins) numa única agenda, ordenada por urgência/risco, e alimenta um resumo diário "o que vence essa semana".
- **Dados de entrada:** `deadline_items` (já tem `risk_level`, `recommended_action`, `responsible_area`), alimentado pelos agentes B3, C2, C4.
- **Saída:** agenda priorizada, com recomendação de ação e responsável.
- **Nível de autonomia:** N1, é o "painel de comando" — não executa, só organiza e prioriza.
- **Já existe como base:** `/api/deadlines`, tela "Prazos".

---

### CAMADA D — Reconciliação & Balanços

**D1. Agente de Reconciliação MPFM × Separador**
- **Missão:** comparar produção medida pelo MPFM contra o separador de teste (SEP), sinalizar desvios acima do critério.
- **Dados de entrada:** `recon_runs`, `recon_campaigns`, `sep_alignments`.
- **Saída:** relatório de desvio por campanha/poço, com memorial de cálculo.
- **Nível de autonomia:** N1/N2 (o cálculo já existe: `/api/recon/calcular`; o agente prepara e explica, humano valida antes de assinar memorial oficial).

**D2. Agente de Balanço de Tanque e Gás**
- **Missão:** verificar consistência do balanço de massa entre produção reportada e movimentação de tanque/gás.
- **Dados de entrada:** `painel_operador_tank_balance`, `painel_operador_gas_balance`, `painel_operador_offspec_tank`.
- **Saída:** alerta de desvio de balanço acima do limite, com decomposição por causa provável.
- **Nível de autonomia:** N1.

**D3. Agente de Amostragem e Qualidade (Lab Samples)**
- **Missão:** verificar se as amostras de qualidade (densidade, BSW, etc.) programadas foram coletadas e lançadas no prazo, e se os resultados batem com o PVT usado no cálculo.
- **Dados de entrada:** `painel_operador_quality_lab_samples`.
- **Saída:** lista de amostras em atraso ou fora de especificação.
- **Nível de autonomia:** N1.

---

### CAMADA E — Operação, Alarmes & Painel Diário

**E1. Agente de Alarmes (FCS/CV Queue)**
- **Missão:** processar o PDF/planilha de alarmes do FCS320, priorizar alarmes ainda abertos, sugerir reconhecimento/fechamento com justificativa.
- **Dados de entrada:** `alarm_records`, `alarm_actions`, `alarm_reference_values`.
- **Saída:** fila de alarmes priorizada, com tempo em aberto e severidade.
- **Nível de autonomia:** N1/N2 (sugere fechamento; humano confirma via `/api/alarmes/{id}/close`).

**E2. Agente de Checklist Diário / Painel do Operador**
- **Missão:** confirmar execução do checklist diário operacional (`painel_operador_daily_checklist_rows`), consolidar visão "overview" do turno.
- **Dados de entrada:** `painel_operador_daily_checklist_runs/rows`, `/api/painel-operador/overview`.
- **Saída:** status do checklist do dia, pendências do turno.
- **Nível de autonomia:** N1.

---

### CAMADA F — Governança, Auditoria & Infraestrutura

**F1. Agente Auditor de Conformidade (Gap Analysis)**
- **Missão:** este é o "agente dos agentes" da conformidade — roda por cima de A a E e responde a pergunta central do usuário: **"existe algum gap de regulação/ANP hoje?"** Cruza: dias sem XML 042 gerado, poços sem cadastro ANP, cartas sem resposta, calibrações vencidas, relatórios atrasados, envelopes violados sem justificativa.
- **Dados de entrada:** saída consolidada de todos os agentes acima (não acessa arquivo bruto diretamente).
- **Saída:** **um único relatório diário "Gaps de Conformidade"**, com severidade e prazo para regularização.
- **Nível de autonomia:** N1. É propositalmente o agente com menor autonomia de ação e maior autoridade de alerta — nunca deve "resolver" um gap sozinho, apenas prová-lo e escalar.

**F2. Agente de Backup e Recuperação**
- **Missão:** garantir backup do banco antes de qualquer operação destrutiva (`backup-and-clear`, `rebuild-month`, `recompute-month`), validar integridade pós-restauração.
- **Dados de entrada:** rotas `/api/admin/recovery/*`, `/api/admin/backup-*`.
- **Nível de autonomia:** N3 (executa com trilha de auditoria; é reversível e já testado no fluxo atual).

**F3. Agente de Exportação e Distribuição**
- **Missão:** gerar e distribuir automaticamente os Excel/relatórios já existentes (BOE mensal, XML 042 tipo M, cartas de poço) para os destinatários certos, no horário certo, sem depender de pedido manual.
- **Dados de entrada:** `services/*` de exportação já existentes, `/api/export-*`.
- **Nível de autonomia:** N2 (gera e deixa pronto para revisão/envio).

**F0. Agente Orquestrador (Supervisor / Daily Digest)**
- **Missão:** disparar os agentes na ordem correta (A→B→D→C→E, F em paralelo), consolidar um **digest único diário** ("o que aconteceu, o que falta, o que precisa de decisão humana hoje"), e escalar exceções críticas (ex.: poço sem cadastro há mais de 5 dias, envelope violado sem justificativa, carta ANP vencendo em 48h).
- **Nível de autonomia:** N1 para decisão, N3 apenas para reexecutar agentes com falha transitória (retry).

---

## 5. Tabela-resumo (visão rápida)

| # | Agente | Camada | Autonomia | Pergunta que responde |
|---|---|---|---|---|
| A1 | Vigia de Pastas/Arquivos | Ingestão | N1 | "Chegou tudo que eu esperava hoje?" |
| A2 | Completude Horária/Diária | Ingestão | N1/N3 | "O dia fechou 24h × 6 bancos?" |
| A3 | Qualidade de Parsing | Ingestão | N1/N2 | "O parser extraiu certo?" |
| B1 | Envelope de Medição | Medição | N1 | "Algum poço saiu da faixa calibrada?" |
| B2 | Critérios/CV/Incerteza | Medição | N1 | "Mudou algum parâmetro do CV sem explicação?" |
| B3 | Calibração | Medição | N1 | "Algum instrumento está com calibração vencendo?" |
| C1 | XML 042 | Regulatório | N2 | "Todo poço elegível tem XML tipo M do mês gerado?" |
| C2 | Cartas/Ofícios ANP | Regulatório | N1/N2 | "Alguma carta ANP está sem resposta?" |
| C3 | SGM-FM (rotina/logbook) | Regulatório | N1 | "A rotina/logbook diária foi preenchida?" |
| C4 | Relatórios Periódicos | Regulatório | N2 | "O relatório mensal/semestral saiu no prazo?" |
| C5 | Prazos/Cronograma | Regulatório | N1 | "O que vence essa semana e quem é o responsável?" |
| D1 | Reconciliação MPFM×SEP | Balanço | N1/N2 | "O MPFM bate com o teste de poço?" |
| D2 | Balanço Tanque/Gás | Balanço | N1 | "O balanço de massa fecha?" |
| D3 | Amostragem/Qualidade | Balanço | N1 | "As amostras foram coletadas e batem com o PVT?" |
| E1 | Alarmes FCS/CV | Operação | N1/N2 | "Que alarme está aberto há mais tempo?" |
| E2 | Checklist Diário | Operação | N1 | "O checklist do turno foi concluído?" |
| F1 | Auditor de Conformidade | Governança | N1 | "Existe algum gap regulatório hoje?" |
| F2 | Backup/Recuperação | Governança | N3 | "Está seguro executar essa operação destrutiva?" |
| F3 | Exportação/Distribuição | Governança | N2 | "Os relatórios já estão prontos para quem precisa?" |
| F0 | Orquestrador/Digest | Governança | N1/N3 | "Qual o resumo do dia e o que precisa de mim agora?" |

**Total: 19 agentes especializados + 1 orquestrador = 20 unidades de automação/monitoramento.**

---

## 6. Roadmap sugerido (3 fases)

**Fase 1 — Fundação (maior retorno, menor risco)**
A1, A2, C1, C5, F1 — resolve exatamente os gaps já vividos nesta sessão (arquivo não chegou, dia não fechou, poço sem cadastro, prazo perdido, "existe gap?").

**Fase 2 — Qualidade de medição e regulatório amplo**
A3, B1, B2, B3, C2, C3, C4, D1 — adiciona envelope, CV, cartas ANP, relatórios periódicos e reconciliação.

**Fase 3 — Operação fina e automação de distribuição**
D2, D3, E1, E2, F2, F3, F0 — fecha o ciclo com balanço, alarmes, checklist, backup e orquestração/distribuição automática.

---

## 7. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| Falso positivo em excursão de envelope/CV gera alarme desnecessário | B1/B2 sempre citam TAG, valor, limite e arquivo-fonte; nunca decidem sozinhos |
| Agente gera XML 042 errado e "parece" enviado à ANP | C1 nunca ultrapassa N2; toda geração fica com rótulo de rascunho até aprovação humana |
| Dependência de IA generativa para tarefas determinísticas simples (lentidão, custo) | Agentes A, B, D, E devem ser implementados como regras/consultas determinísticas (SQL/Python), **sem chamar modelo de linguagem**; IA generativa só entra em C2 (interpretação de texto de carta) e no resumo do orquestrador (F0) |
| Acúmulo de alertas sem dono | F0 consolida e prioriza; C5 atribui responsável e prazo a cada item |
| Múltiplos agentes reprocessando o mesmo arquivo | Todos herdam a idempotência já implementada em `import_pipeline_service.py` (hash de arquivo, não `mtime`) |

---

## 8. Como isso fecha o ciclo "sem gap com a ANP"

A combinação **C1 (XML 042) + C2 (Cartas) + C3 (SGM-FM) + C4 (Relatórios) + C5 (Prazos) + F1 (Auditor)** cobre as três perguntas regulatórias centrais:
1. **Todo poço elegível está gerando o dado que a ANP espera?** → C1 + F1.
2. **Toda obrigação de prazo (carta, calibração, relatório) está sendo cumprida?** → C5, alimentado por B3/C2/C4.
3. **Se algo falhar, existe um único lugar que avisa antes de virar não conformidade?** → F1 + F0.

Isso é exatamente o padrão que resolveu, nesta sessão, o caso real do poço **PE_EO105**: meses gerando dado normalmente mas sem XML 042 por falta de cadastro — um gap que só foi encontrado porque alguém perguntou manualmente. Com C1 + F1 ativos, esse tipo de lacuna apareceria no primeiro dia, não meses depois.
