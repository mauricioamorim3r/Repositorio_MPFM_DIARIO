# Análise técnica — MPFM Manager / PulseFlow Ops Studio

Data: 13/09/2026. Aplicação examinada: `C:\MPFM\app_mpfm_end-main`.

> **Atualização de 14/09/2026:** as correções de estabilização derivadas deste diagnóstico foram implementadas e validadas. Uma cópia de staging para recarga de agosto/setembro foi preparada sem alterar a base original. O estado, os testes e as pendências que exigem arquivos reais estão em [RELATORIO_EXECUCAO_ESTABILIZACAO_2026-09-14.md](./RELATORIO_EXECUCAO_ESTABILIZACAO_2026-09-14.md). As contagens e reproduções abaixo permanecem como fotografia anterior às correções.

**Conclusão:** a aplicação tem um objetivo operacional consistente e funcionalidades úteis, mas a camada que transforma arquivos em dados oficiais apresenta falhas comprovadas de integridade, recuperação e rastreabilidade. A prioridade deve ser estabilizar essa camada e uniformizar seus consumidores. Uma reescrita integral, neste momento, aumentaria o risco de perder regras já incorporadas.

Este relatório documenta o estado encontrado; não é uma certificação metrológica. Código operacional, cadastro e base de produção não foram modificados. Foram acrescentados somente scripts e documentos da auditoria. A base foi aberta com `mode=ro` e `query_only=ON`; testes de escrita, API e navegador utilizaram bases temporárias.

## 1. Objetivo, arquitetura e interfaces

O produto deve receber evidências diárias e horárias, extrair medições determinísticas, identificar ponto/período/unidade, validar, publicar uma versão oficial e disponibilizá-la às funcionalidades operacionais. A IA não é necessária para extrair PDF/TXT no fluxo principal.

Fluxo encontrado:

```mermaid
flowchart TD
  A[Upload, pasta, ZIP e monitor automático] --> B[Classificação PDF/TXT]
  B --> C[Hash, período e identificação de banco]
  C --> D[Parsing e validações]
  D --> E[Histórico de arquivos e eventos RAW]
  D --> F[Estado mensal JSON]
  D --> G[Medições CURATED no SQLite]
  G --> H[Visão measurements_active]
  H --> I[Resumo, gráficos, cards, relatórios e exportações]
  G --> J[Separador, reconciliação e XML042]
  G --> K[Excel mensal em segundo plano]
  L[Excel, documentos e dados auxiliares] --> M[Painel Operador e SGM-FM]
  G --> M
```

O diagrama representa o fluxo atual, inclusive a coexistência do controle JSON e do SQLite. Há uma tabela `measurements_raw`, mas ela não está sendo preenchida pelo núcleo de ingestão examinado.

| Camada | Componentes | Papel |
|---|---|---|
| Inicialização | `app_config.py`, `server.py`, atalhos BAT/PowerShell | Configuração, autenticação, conexões, migrações e composição |
| Entrada | `routes/system_routes.py`, `services/importing/` | Upload, descoberta, monitor, deduplicação, preparação e processamento |
| Extração | `mpfm_engine.py`, `services/sep/sep_detail_service.py` | Regex/texto PDF, layouts TXT, DataFrames e conversões |
| Persistência | `db_schema.py`, `repositories/` | SQLite, oficialidade, histórico, consultas e sobrescritas |
| Reconciliação | `recon_engine.py`, `services/recon/`, `routes/recon_routes.py` | Comparações em linha/standard, PVT, cobertura e campanhas |
| Entregas | `services/importing/monthly_workbook_service.py`, rotas de exportação/relatórios/XML042 | Artefatos derivados da base |
| Interface | `index.html`, `static/app.*.js` e CSS | Navegação por domínio, filtros, tabelas, gráficos e edição |
| Extensões | Painel Operador, SGM-FM, automação, Twin e IA | Dados auxiliares, acompanhamento, propostas e visualizações |

Inventário sintático do núcleo: **94 arquivos Python, 41.808 linhas e 233 declarações de rotas HTTP**. Não inclui todos os projetos auxiliares dentro de `twin`, `design-system`, `AUTOMACAO_HTML` e `Painel_Operador`. Nenhum erro de sintaxe nos 94 arquivos.

As 19 entradas de navegação foram acionadas no navegador:

| Interface | Objetivo e dependência relevante |
|---|---|
| Resumo do Mês | Produção, cobertura e desvios; precisa distinguir ausência, zero e carga parcial |
| Dados MPFM | Consulta por período/banco/TAG/métrica e ajustes rastreados |
| Monitoramento MPFM | Situação diária e observações operacionais |
| Cards Diários | Resumos, resolução e edições; são outra representação dos mesmos dados |
| Gráficos | Séries e comparações; precisam usar mesma revisão e unidade das tabelas |
| Processar Arquivos | Entrada central por upload/pasta/monitor; ponto principal de estabilização |
| Dados Separador | Detalhes de óleo/gás/água, oficialidade e alinhamentos |
| XML 042 | Cadastro de poços, candidatos, potenciais e geração/importação de documentos |
| Alarmes MPFM | PDFs FCS320, ocorrências, referências, ações e auditoria |
| Painel Operador | Fechamento e comparações, com dependências de planilhas auxiliares |
| Reconciliação | Campanhas MPFM × separador e propostas de ajuste |
| Fluxo Metodológico | Explicação e acompanhamento das etapas da campanha |
| Twin MPFM | Diagramas e leitura do cenário operacional |
| Relatórios Mensais | Prévia HTML, impressão/PDF e consolidação por grupo |
| Registros SGM-FM | Rotina, logbook e análise PVT |
| Exportar | Consulta/download de derivados |
| Prazos | Calendário, periodicidade e contadores |
| Cadastro | Identificação e ativação de bancos/pontos; influencia consultas históricas |
| Assistente IA | Consulta contextual e propostas; usa serviços externos quando acionado |

## 2. Regras identificadas e contexto a preservar

- A data operacional deve vir do período interno do arquivo. O dia de emissão/nome pode ser o dia seguinte ao período de produção.
- PDFs diários devem representar 24 horas e horários devem representar uma hora. O parser atual do PDF horário adota a hora inicial.
- Bancos MPFM reconhecidos: B03, B05, B08, B10, B13 e B15. O separador tem domínio próprio `SEP`.
- O núcleo TXT examinado aceita somente óleo `20FT0247`, gás `20FT0244` e água `20FT0251`. Os demais TXT não pertencem automaticamente ao mesmo parser.
- Conteúdo idêntico deve ser idempotente. Conteúdo diferente na mesma janela precisa de política explícita de revisão, preservando a versão anterior.
- O separador preserva candidatos/oficialidade, com seleção manual e prioridade por tipo de relatório. MPFM hoje substitui janelas fisicamente, de forma diferente.
- MPFM corrigido, não corrigido, PVT e PVT a 20 °C são grandezas distintas. Não devem ser intercambiados silenciosamente.
- Reconciliação distingue comparação em linha e em condição standard; usa parâmetros PVT, cobertura horária e referência do separador. O desvio é `(MPFM - referência) / referência × 100` quando a referência permite o cálculo.
- Massa, volume, densidade, pressão e temperatura precisam manter unidade e condição de referência. Foi conferida, por exemplo, a conversão de Sm³ para kSm³ no adaptador de gás da reconciliação; isso não homologa todas as fórmulas.
- Ausência de evidência não deve significar zero nem conformidade. TAG reconhecida sozinha não comprova extração válida.
- Alarmes FCS320 devem continuar separados de relatórios de produção.
- Excel mensal e relatórios devem ser derivados. A documentação local proíbe reintroduzir `CARDS_RESUMO` no Excel sem nova decisão operacional.
- O cadastro atual afeta `measurements_active`; hoje não há vigência temporal nessa exclusão.

**Diferença entre o objetivo amplo e a implementação:** “PDF/TXT dos pontos de medição” ainda não é um contrato genérico para todos os pontos. Existem parsers específicos e fluxos auxiliares. É necessário cadastrar explicitamente quais famílias de documentos e pontos cada parser atende, sem forçar dados fiscais ou de outros medidores para o domínio SEP.

## 3. Evidência do banco atual

As contagens são de linhas de métricas, registros e eventos, não de arquivos físicos únicos nem de medições independentes.

| Indicador | Resultado |
|---|---:|
| Tamanho do arquivo SQLite | 2.016.481.280 bytes, aproximadamente 1,88 GiB |
| Execuções registradas | 923 |
| Histórico `files_imported` | 84.317 |
| Metadados `source_files_raw` | 85.638 |
| Eventos de parsing | 88.256 |
| Métricas em `measurements_curated` | 2.295.211 |
| Métricas em `measurements_raw` | **0** |
| Ocorrências de validação históricas | 14.496 |
| Fontes SEP | 692 |
| Grupos duplicados oficiais MPFM | **93**, com 93 linhas excedentes |
| Violações retornadas por `foreign_key_check` | **20.052** |
| Execuções antigas ainda `running` | **2** |

Distribuição: 95.028 linhas diárias; 1.899.622 horárias; 71.172 de reconciliação; 31.520 de resumo SEP; demais em detalhes das três fases. MPFM chega a **09/09/2026** e SEP a **10/09/2026**. Isso informa cobertura presente nesta cópia; não prova ausência dos arquivos posteriores no ambiente do time.

As violações de vínculo são: `files_imported` 1.096, `measurements_curated` 13.720 e `parsing_events_raw` 5.236. São referências a pais ausentes; não equivalem a corrupção física do arquivo.

As duplicatas estão em 20/07/2026, banco B15: PE_1, PI_1 e PI_2 têm 22 grupos cada, todos zero; PW-104DA tem 27 grupos, **25 com algum valor não zero**. A visão ativa exclui os três primeiros, mas não PW-104DA. Portanto, a duplicidade pode afetar consumidores que somam esses valores; não foi quantificado o impacto em cada fechamento/exportação histórica.

Todas as 95.028 linhas diárias e 1.899.622 horárias têm `source_file=instrument` e nenhuma tem `source_record_id`. Na amostra dos 100 caminhos de origem mais recentes, nenhum existe neste computador. Os caminhos apontam para outro ambiente e pastas temporárias; isso não prova que o time perdeu todos os originais, mas demonstra que esta distribuição não permite abri-los a partir desses vínculos.

Os 14.496 avisos incluem 1.932 `postcheck_missing_output`, 3.138 falhas de validação PDF e 616 TXT. São histórico acumulado, não uma contagem de defeitos ainda abertos. A última execução, 978, validou oito arquivos e rejeitou vários TXT desconhecidos ou fora do escopo SEP: parte desse volume é ruído de descoberta, não falha na regra que corretamente barra outro instrumento.

O `quick_check` foi interrompido pelo orçamento de execução da consulta; **a integridade física completa permanece não certificada**. O módulo SQLite local não oferece `dbstat`; não foi possível medir ocupação por tabela/índice. `freelist_count=0`, portanto não há evidência de que um simples VACUUM resolveria o tamanho da base.

## 4. Achados priorizados

Prioridades: **P0** = risco de perda/recuperação incorreta de dados; **P1** = integridade analítica, disponibilidade ou acesso; **P2** = consistência, manutenção e experiência. “Reproduzido” significa cenário controlado; “observado” significa presente nesta cópia; “inspeção” é evidência do código sem exercício de todos os cenários.

### A01 — P0 — Falha de gravação impede uma nova tentativa válida

**Reproduzido.** O pipeline registra `processed_ok=1` ainda na preparação. Depois da tentativa de persistir as métricas, salva `state_*.json` mesmo quando `db_write_ok=False`. A busca por identidade considera o histórico de sucesso, sem exigir a publicação real das métricas.

Teste com falha de escrita injetada: primeira carga terminou `warn`; o dia ficou em `state.processed`; a segunda respondeu “PDF idêntico já importado — ignorado”; a base continuou com **zero linhas desse dia**.

Referências: [orquestração](C:/MPFM/app_mpfm_end-main/server.py:1940), [estado salvo](C:/MPFM/app_mpfm_end-main/server.py:1961), [busca por identidade](C:/MPFM/app_mpfm_end-main/repositories/importing/import_repository.py:138).

**Correção:** estados separados `recebido`, `extraído`, `validado`, `publicado`, `falhou`; apenas `publicado` participa da deduplicação definitiva. Publicar medições e estado de sucesso na mesma transação. JSON deve virar cache reconstruível. Aceite: falha em qualquer ponto seguida de retry recupera exatamente uma versão completa.

### A02 — P0 — Sobrescrita remove mais do que foi validado e não é atômica

**Inspeção e reprodução do escopo.** `_apply_mpfm_overwrite_purges` exclui dados e confirma antes da geração/gravação substituta. Além disso, `store_sheet_rows` apaga por banco/dia/tipo/hora, sem incluir instrumento/TAG. Um arquivo parcial do mesmo banco pode eliminar dados de outro ponto.

Teste: dois pontos P5/P6 na mesma janela; atualização somente de P5 deixou apenas P5. A identidade do PDF também não inclui conjunto de instrumentos. Essa substituição ampla só seria segura com contrato de relatório integral e validação rigorosa de completude, que hoje não está garantida.

Referências: [purga](C:/MPFM/app_mpfm_end-main/server.py:1556), [sobrescrita](C:/MPFM/app_mpfm_end-main/server.py:1665), [persistência](C:/MPFM/app_mpfm_end-main/repositories/importing/import_repository.py:306).

**Correção:** preparar nova versão em staging; validar todas as chaves esperadas; promover em uma transação; manter anterior como superseded. Definir se o documento cobre banco completo ou ponto individual. Aceite: exceção ou relatório parcial preserva a versão anterior.

### A03 — P0 — Backup ZIP não preserva alterações confirmadas em WAL

**Reproduzido.** `_backup_db_now` usa corretamente a API SQLite de backup, mas `_build_backup_zip` compacta diretamente `DB_PATH`. O ZIP é também usado em fluxos de recuperação/limpeza.

Teste: uma linha confirmada estava disponível na base aberta; o ZIP criado pela função da aplicação restaurou a tabela com **zero linhas**. A diferença decorre do WAL não incluído num snapshot consistente.

Referências: [ZIP](C:/MPFM/app_mpfm_end-main/server.py:2166), [restauração](C:/MPFM/app_mpfm_end-main/routes/ops_routes.py:217).

**Correção:** produzir snapshot com `sqlite3.Connection.backup()`, verificar o snapshot e então compactá-lo com manifesto. Restaurar primeiro em diretório temporário, validar schema/integridade e só depois trocar a base sob manutenção exclusiva. Hoje a restauração limpa a base antes de verificar que o SQLite recebido abre corretamente.

A orientação é consistente com a [API oficial de backup SQLite](https://www.sqlite.org/backup.html) e as regras do [WAL](https://www.sqlite.org/wal.html). Aceite: restauração preserva contagens, revisões e hashes com gravação concorrente; backup inválido nunca apaga a base ativa.

### A04 — P1 — Rastreabilidade RAW incompleta

**Observado e reproduzido.** `measurements_raw` está vazia; o repositório persiste o instrumento no campo destinado ao arquivo; uploads são apagados. Há metadados/hashes/eventos úteis, mas não uma cadeia individual completa da métrica até a evidência física.

Referências: [campo source_file](C:/MPFM/app_mpfm_end-main/repositories/importing/import_repository.py:339), [limpeza do upload](C:/MPFM/app_mpfm_end-main/routes/system_routes.py:1507), [schema RAW](C:/MPFM/app_mpfm_end-main/db_schema.py:84).

**Correção:** arquivo original imutável por hash; `source_file_id` obrigatório nas métricas extraídas; texto bruto/página/linha quando disponível; parser_version, valor bruto e unidade original. Guardar também revisão, autor e motivo de ajuste. Recuperar vínculos históricos somente quando houver evidência, sem inventar associações.

### A05 — P1 — Duplicidade e referências órfãs presentes na base

**Observado.** As contagens acima demonstram ausência de garantia efetiva de unicidade e integridade referencial. `db_conn` não habilita `PRAGMA foreign_keys=ON`; declarar FOREIGN KEY no schema não assegura sua aplicação nessa conexão.

Referências: [conexão](C:/MPFM/app_mpfm_end-main/server.py:305), [schema CURATED](C:/MPFM/app_mpfm_end-main/db_schema.py:106).

**Correção:** primeiro inventariar, classificar e corrigir inconsistências numa cópia. Só então criar restrições de chave natural/oficialidade, habilitar FKs em todas as fábricas e testar os caminhos de exclusão. Não escolher automaticamente o último `id` como verdade para saneamento histórico. Aceite: zero chaves oficiais duplicadas e zero órfãos, com relatório das decisões.

### A06 — P1 — Convenção de hora inconsistente entre MPFM e SEP

**Observado e reproduzido.** MPFM horário usa 0–23; detalhes SEP armazenam 1–24; `build_sep_horas_full` devolve essas horas sem normalização e a rota cruza por igualdade. Num dia completo sintético há 23 pares, MPFM 0 sem SEP e SEP 24 sem MPFM. A tabela legada `sep` contém inclusive referências 0 e 24.

No gerador de planilha existe ainda outra regra, `24 → 0`; os comentários se referem à hora final, embora o parser MPFM use início da janela. Não basta trocar o número 24 por 0 sem conferir o significado temporal do TXT.

Referências: [hora PDF](C:/MPFM/app_mpfm_end-main/mpfm_engine.py:219), [adaptador SEP](C:/MPFM/app_mpfm_end-main/services/recon/recon_query_service.py:16), [junção](C:/MPFM/app_mpfm_end-main/routes/recon_routes.py:619), [exportação](C:/MPFM/app_mpfm_end-main/services/importing/monthly_workbook_service.py:69).

**Correção:** representar `period_start` e `period_end` com convenção de fuso explícita e intervalos semiabertos. Cruzar o mesmo intervalo físico; manter rótulo original para exibição/evidência. Aceite: 24 pares corretos, incluindo virada de dia/mês, sem deslocar as séries.

### A07 — P1 — Validação permite cabeçalho válido com extração inválida

**Reproduzido.** `validate_pdf_import_rule` aceita `UNK` porque testa somente string não vazia e aceita TAG sem métricas. O parser diário descarta os horários reais; o pipeline fabrica meia-noite para validar a duração. Um cabeçalho sintético de 06h a 05h do dia seguinte, portanto 23h, passou como diário válido.

Referências: [parser diário](C:/MPFM/app_mpfm_end-main/mpfm_engine.py:206), [validador](C:/MPFM/app_mpfm_end-main/services/importing/import_validation_service.py:39), [metadados fabricados](C:/MPFM/app_mpfm_end-main/services/importing/import_pipeline_service.py:92).

**Correção:** preservar timestamps originais, validar domínio de banco/ponto, presença e finitude de métricas essenciais, unidades e completude por layout. Rejeitar/quarentenar com motivo. Não substituir falha por zero. A pós-checagem atual confere TAGs/contagens, mas não todos os valores essenciais.

### A08 — P1 — Upload bloqueia o processamento de requisições

**Inspeção.** `api_process_files` é `async def`, mas chama diretamente `process_file_list`, que faz parsing, pandas, SQLite e filesystem síncronos. Isso ocupa o event loop durante o trabalho. A leitura usa `await file.read()` integral, aumentando memória por arquivo.

Referência: [upload](C:/MPFM/app_mpfm_end-main/routes/system_routes.py:1472). A distinção entre execução assíncrona e operações bloqueantes consta da [documentação FastAPI](https://fastapi.tiangolo.com/async/).

**Correção:** receber/enfileirar e devolver `job_id`; executor de ingestão dedicado, progresso persistido e limite de volume. Streaming para disco. Aceite: health/consultas continuam respondendo durante lotes representativos. A latência sob carga real ainda precisa ser medida.

### A09 — P1 — Concorrência e retomada não têm coordenação integral

**Inspeção, com sintoma observado.** Upload, pasta e monitor chegam ao mesmo processamento; locks locais do monitor e do Excel não protegem toda a publicação. JSON é read-modify-write sem transação/controle de revisão. Reconciliação e Excel rodam em threads daemon, sem fila durável. Execuções 902 e 913 permanecem `running` desde 31/08 e 01/09.

Referências: [estado JSON](C:/MPFM/app_mpfm_end-main/services/importing/import_state_service.py:26), [derivados em thread](C:/MPFM/app_mpfm_end-main/server.py:1966), [scheduler](C:/MPFM/app_mpfm_end-main/server.py:1180).

**Correção:** um escritor coordenado; jobs e checkpoints no SQLite; encerramento/retomada de cargas interrompidas; revisão dos derivados. Preparar/parsing fora da transação e manter transação de publicação curta. Aceite: duas cargas simultâneas do mesmo mês não perdem atualizações e reinício retoma ou marca interrupção corretamente.

### A10 — P1 — Associação de referência e parâmetros precisa ser imposta no cálculo

**Inspeção.** O adaptador recebe `has_sep_alignment` e `bank`, mas não usa o alinhamento para selecionar o separador. A rota aceita um `pvt_params_id` e carrega esse registro sem, nesse ponto, verificar compatibilidade banco/TAG/vigência. O cálculo pode ser solicitado diretamente pela API com combinações que a UI não pretendia permitir.

Referências: [adaptador](C:/MPFM/app_mpfm_end-main/services/recon/recon_query_service.py:16), [entrada do cálculo](C:/MPFM/app_mpfm_end-main/routes/recon_routes.py:579).

**Correção:** a campanha deve registrar referência, intervalo de alinhamento e revisão PVT válidos. Exigir isso no serviço de cálculo, ou um modo exploratório explicitamente identificado e sem promoção oficial. Homologar essa regra com os registros técnicos da equipe antes de recalcular o histórico.

### A11 — P1 — Segurança de equipe concentrada em uma credencial

**Inspeção.** Existe Basic Auth e comparação segura de credenciais, mas não há separação por papel no middleware. O mesmo acesso chega às rotas de limpar/reiniciar/restaurar e editar cadastro. Basic Auth em HTTP não protege o transporte da senha. O cabeçalho HSTS sozinho não transforma HTTP em HTTPS.

Referências: [autenticação](C:/MPFM/app_mpfm_end-main/server.py:200), [limpeza administrativa](C:/MPFM/app_mpfm_end-main/routes/ops_routes.py:3273), [edição cadastro](C:/MPFM/app_mpfm_end-main/routes/admin_routes.py:26).

**Correção:** leitura, operador e administrador; identidade individual para alterações; TLS no acesso de rede; autorização no backend; trilha para ações destrutivas. Restringir diretórios de importação/edição a raízes configuradas e limites de upload/ZIP. Não foi executado teste de intrusão nem verificada a exposição de rede do host operacional.

### A12 — P1 — Planilha auxiliar ausente derruba todo o Painel Operador

**Reproduzido via navegador/API.** `/api/painel-operador/nfsm-abertas-excel` devolve 500 pela falta de `Painel_Operador/Falha de Medição.xlsx`; `/dashboard-principal` propaga esse erro e perde o restante do painel. Não é necessário haver dados de medição para reproduzir.

Referências: [leitura NFSM](C:/MPFM/app_mpfm_end-main/routes/painel_operador_routes.py:786), [dashboard](C:/MPFM/app_mpfm_end-main/routes/painel_operador_routes.py:858).

**Correção:** importar/validar NFSM para tabela própria ou configurar a fonte; ausência vira “fonte não configurada” nesse bloco. O restante do painel permanece utilizável. Não criar planilha vazia fictícia para simular zero falhas.

### A13 — P2 — Previews em iframe são bloqueados pelo próprio servidor

**Reproduzido para iframe de mesma origem; aplicação real usa esse mecanismo.** Todas as respostas recebem `X-Frame-Options: DENY`; Relatórios Mensais usa `mrFrame`. O navegador bloqueou inclusive uma resposta de mesma origem no teste.

Referências: [header](C:/MPFM/app_mpfm_end-main/server.py:288), [iframe](C:/MPFM/app_mpfm_end-main/index.html:969).

**Correção:** política de embedding por rota, permitindo a mesma origem para previews necessários e restringindo origens externas. Testar preview/print com dados e cabeçalhos reais.

### A14 — P2 — Pacote e testes não correspondem à documentação de entrega

**Observado.** `pytest` atual: **17 passed, 1 failed**. Falha por `templates/MPFM_MAR_template.xlsx` ausente. O README cita 289 testes de entrega anterior; essa cobertura não está presente na suíte descoberta atual. O smoke de API passou em ambiente temporário autenticado, mas não cobre os defeitos acima.

Os atalhos `iniciar.bat` e `iniciar_rede.bat` instalam uma lista antiga com PyPDF2, enquanto o motor importa `pypdf`; outras dependências atuais também não estão nessa lista. A configuração exige credenciais e falha antecipadamente sem elas, mas o caminho simples de instalação não explica essa configuração no mesmo fluxo. Não há diretório `.git` nesta cópia.

**Correção:** um lançador oficial, versão Python homologada, ambiente virtual, dependências travadas, manifesto de templates, configuração guiada e teste em máquina limpa/offline. Recuperar a suíte histórica ou substituir a afirmação documental pela cobertura realmente embarcada. Não desativar autenticação silenciosamente para facilitar a instalação.

### A15 — P2 — Múltiplas representações podem apresentar verdades diferentes

**Inspeção.** A edição genérica de Excel salva apenas o workbook; não atualiza medições. A geração assíncrona pode substituí-lo. A flag de ativo retira a TAG de toda a visão histórica; não há vigência. Salvar o cadastro completo não executa a mesma reconstrução da view feita pelo toggle. Dimensões são adicionadas incrementalmente e não removidas/recalculadas em todas as mudanças.

Referências: [edição Excel](C:/MPFM/app_mpfm_end-main/routes/admin_routes.py:67), [cadastro](C:/MPFM/app_mpfm_end-main/routes/admin_routes.py:26), [visão ativa](C:/MPFM/app_mpfm_end-main/db_schema.py:1483), [dimensões](C:/MPFM/app_mpfm_end-main/services/measurement_dimensions.py:13).

**Correção:** distinguir edição de apresentação de ajuste oficial; ajustes entram como revisões da base. Cadastro versionado com vigência, política explícita de inclusão histórica e invalidação uniforme. Mostrar revisão/data de geração em todas as saídas.

### A16 — P2 — Crescimento por módulos ainda deixa concentração e contratos implícitos

**Observado.** `staging_service.py` tem 4.862 linhas, `ops_routes.py` 3.705 e `server.py` 2.607. Há repetição de mapas instrumento/banco, regras temporais, consultas e tratamento de exceções. Os decorators `@shared_db` aparecem acima de `@app.get` no painel: a rota registra a função antes de receber o wrapper, portanto a otimização pretendida não é aplicada nesse registro. Apenas inverter a ordem sem corrigir quem fecha conexões compartilhadas pode introduzir outro defeito.

**Correção:** extrair serviços por operação e contratos tipados, centralizar catálogo e fábrica de conexões, ter dono claro da transação. Refatorar por testes de comportamento; manter interfaces atuais enquanto o núcleo é substituído gradualmente.

## 5. Otimização do uso diário e desempenho

O maior ganho esperado vem de reduzir retrabalho e divergência, seguido de diminuir trabalho síncrono repetido. Não há medição suficiente para prometer percentuais de aceleração.

| Mudança | Benefício para a equipe | Como medir |
|---|---|---|
| Central de ingestão com fila e estado por arquivo | Saber exatamente o que entrou, falhou ou está fora do escopo | arquivos recebidos/publicados/rejeitados/ignorados por lote |
| Ação “reprocessar falhas” idempotente | Evitar apagar mês inteiro ou reenviar tudo | recuperação com zero duplicação |
| Cobertura por ponto, período e métricas essenciais | Evitar “dia verde” baseado só em existência de TAG | dias completos, parciais e sem evidência |
| Evidência acessível da célula/gráfico | Conferência rápida PDF/TXT → valor | cliques/tempo para localizar fonte |
| Separar “fora de escopo” de “erro no arquivo esperado” | Reduzir alertas repetidos de ZIP geral da planta | proporção de alertas acionáveis |
| Filtros de data/banco/TAG compartilhados | Manter contexto ao alternar telas | consistência de período entre módulos |
| Falha localizada em bloco auxiliar | Painel continua útil sem NFSM/planilha | disponibilidade parcial e mensagens específicas |
| Indicação de revisão/atualização dos derivados | Saber quando Excel/recon já refletem a carga | atraso entre publicação e derivação |
| Progresso real e processamento fora da requisição | Evitar sensação de travamento | p50/p95 de API durante lote e tempo por arquivo |
| Consulta agregada e paginação no servidor | Reduzir transferência e renderização | linhas retornadas, memória e tempo por consulta |

O cache de PDF por conteúdo/versão, a escrita em lote e o scheduler de Excel já são boas bases. Devem ser mantidos com limites de memória/disco e invalidação por revisão publicada. A consulta mensal amostrada já usa índice; criar índices indiscriminadamente amplia a base e encarece a escrita. Usar `EXPLAIN QUERY PLAN` e medir as consultas reais antes de alterar índices.

SQLite pode continuar como armazenamento local com um host e escritor coordenado; o tamanho isolado não justifica migração imediata. Reavaliar banco servidor se testes de carga mostrarem necessidade de múltiplos escritores/processos, disponibilidade contínua ou maior concorrência. A migração não corrige chaves, datas ou dados inválidos por si só.

Na UI, as 19 telas abrem sem exceções JavaScript não tratadas no percurso examinado. O resumo não apresentou overflow horizontal global em 375 e 768 px. Isso é smoke responsivo, não validação de todas as tabelas cheias, acessibilidade AA ou todos os formulários. A primeira captura desktop inclui estado de carregamento.

## 6. Arquitetura alvo com preservação do contexto

Conservar FastAPI, extração determinística e interfaces operacionais inicialmente. Substituir progressivamente o fluxo de publicação:

```mermaid
flowchart LR
  A[Arquivo original imutável] --> B[Extração versionada RAW]
  B --> C[Validação e quarentena]
  C --> D[Transação de publicação]
  D --> E[Revisão oficial de medição]
  E --> F[Consultas comuns por período e ponto]
  F --> G[Dashboards e gráficos]
  F --> H[Reconciliação e XML]
  F --> I[Relatórios e Excel]
```

Contrato mínimo de medição: identificador de ponto, banco conforme vigência, início/fim do intervalo, fuso, granularidade, grandeza, unidade/condição de referência, valor bruto e normalizado, arquivo/hash, posição na evidência, versão do parser, status de qualidade e revisão oficial. Ajustes devem registrar valor anterior/novo, responsável, motivo e evidência.

Estado de job e publicação ficam no banco. Arquivos JSON podem continuar como configuração/cache, mas não decidir que medições existem. Produtos derivados guardam a revisão de entrada e status `pendente`, `gerando`, `atualizado` ou `falhou`.

## 7. Sequência de execução recomendada

| Etapa | Entrega | Critério de saída |
|---|---|---|
| 1 — Recuperação e proteção | Backup WAL-safe, restauração validada, baseline versionada | restaurar cópia com contagens/revisões conferidas |
| 2 — Publicação confiável | Jobs persistidos, transação única, retry e revisão de sobrescrita | falhas e simultaneidade sem perda ou falso sucesso |
| 3 — Contrato temporal e de ponto | Períodos reais, normalização SEP/MPFM, validação de métricas | 24 intervalos correspondentes e rejeição correta de layouts incompletos |
| 4 — Saneamento histórico | Inventário de duplicatas/órfãos, vínculo recuperável, comparação de resultados | decisões documentadas; nenhuma escolha automática sem evidência |
| 5 — Consumo consistente | Serviço de leitura comum, cadastro com vigência, derivados por revisão | tela, Excel e API retornam os mesmos valores oficiais |
| 6 — Operação e manutenção | Painel tolerante a fontes ausentes, permissões, testes, empacotamento | máquina limpa e homologação representativa pelo time |

Entregar em alterações pequenas e reversíveis. Para migrar dados, usar cópia restaurada e relatório antes/depois por ponto/dia/hora/métrica; promover somente após explicar todas as diferenças. Não recalcular toda a história apenas porque uma função mudou. Não eliminar funcionalidades em uso como atalho para simplificar a arquitetura.

## 8. Testes de aceitação que faltam

1. PDFs Daily/Hourly reais de todos os layouts ativos e banco/ponto, com valores esperados conferidos na fonte.
2. TXT óleo/gás/água reais, arquivos fora do escopo, encoding, número concatenado, campo ausente e unidade inesperada.
3. Virada 23h–00h, dia/mês/ano, início/fim de janela, timezone e período diário diferente de 24h.
4. Mesmo arquivo renomeado; mesmo nome com novo conteúdo; correção parcial; dois arquivos conflitantes no mesmo lote.
5. Falha antes/depois do commit, disco indisponível, banco bloqueado, reinício e duas cargas simultâneas.
6. Preservação da versão anterior, retry sem duplicar e coerência do estado da UI.
7. Alinhamento SEP e PVT incompatíveis/fora da vigência; cálculo exploratório distinto do oficial.
8. Comparação da mesma revisão entre gráfico, tabela, cards, reconciliação, XML e Excel.
9. Backup com WAL ativo, restauração de ZIP truncado/inválido e ausência de fontes auxiliares.
10. Permissões de operador/leitor/admin e auditoria de ajustes.
11. Navegação com base representativa, tabelas extensas, teclado, contraste, mensagens e preview/print.
12. Regressão do XML042 e critérios metrológicos com documentos oficiais e casos aprovados pelo time. Esta análise não certificou conformidade regulatória.

## 9. Verificações realizadas, evidências e limites

- Leitura do fluxo principal e dos módulos consumidores, documentação funcional, regras de reconciliação, configuração, schema e migrações.
- Inventário AST e sintaxe do núcleo: 94 arquivos, 233 declarações de rotas, sem erros sintáticos.
- Suíte atual com base temporária: **17 passaram, 1 falhou** por template ausente.
- `scripts/api_smoke_test.py`: **SMOKE TEST PASSED**, com credenciais exclusivas do teste e base temporária.
- Seis sondas reproduzíveis: substituição parcial; banco desconhecido/métricas ausentes; diário 23h aceito; junção de horas; falha/retry; perda no ZIP WAL.
- Navegação das 19 telas no Chromium headless, em instância isolada; dois endpoints do painel com 500; 404 esperado por ausência de PDF de alarmes; iframe bloqueado; screenshots desktop/tablet/mobile.
- Banco de produção consultado somente em leitura: contagens, duplicatas, relacionamentos, amostra de origens, estado dos jobs e plano de consulta.
- Não houve alteração de dados de produção, reprocessamento histórico, submissão à IA externa, envio de mensagens ou exposição de dados a serviços externos. As consultas web foram somente às documentações públicas SQLite/FastAPI.
- Não foi possível homologar extração ponta a ponta com um conjunto completo de PDFs/TXTs reais representativos nesta cópia. Os PDFs de teste consultados eram vazios ou de alarmes. As sondas de ingestão simulam o resultado da extração para isolar os defeitos de persistência.
- Integridade física integral, cálculos regulatórios, todos os projetos auxiliares, performance sob carga real e todos os controles/formulários permanecem fora da validação concluída. Não se presume que todo aviso histórico seja defeito ainda ativo.

Evidências locais:

- [Snapshot do banco](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/database_snapshot.json)
- [Detalhes e última execução](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/database_details.json)
- [Escopo das duplicatas](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/duplicate_scope.json)
- [Resultados das reproduções](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/probe_results.json)
- [Navegação e erros HTTP](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/browser_snapshot.json)
- [Inventário do código/rotas](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/code_inventory.json)
- [Captura desktop](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/desktop.png), [375 px](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/viewport_375.png), [768 px](C:/MPFM/app_mpfm_end-main/docs/auditoria_20260913/viewport_768.png)

Scripts adicionados: `scripts/audit_readonly_20260913.py`, `scripts/audit_details_20260913.py`, `scripts/audit_probes_20260913.py` e `scripts/audit_browser_20260913.py`. As sondas detectam o comportamento atual; não são ainda testes de regressão de uma correção. O script de navegador exige instância isolada em 127.0.0.1:8876 e o executável Chromium local indicado nele; não deve ser redirecionado para produção.
