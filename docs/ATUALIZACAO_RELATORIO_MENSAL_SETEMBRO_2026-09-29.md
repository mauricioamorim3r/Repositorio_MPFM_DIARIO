# Atualização do relatório mensal de setembro/2026 — MPFM Manager

Data da análise: 29/09/2026. Aplicação: `C:\Apps\app_mpfm_end-main`. Base analisada: `data/mpfm_local.db` (consulta somente leitura, `mode=ro` + `query_only=ON`; nenhum dado de produção foi alterado). O servidor local já estava em execução (porta 8765) durante a análise.

Este documento atualiza o quadro de setembro descrito em [RELATORIO_EXECUCAO_ESTABILIZACAO_2026-09-14.md](./RELATORIO_EXECUCAO_ESTABILIZACAO_2026-09-14.md), que registrava setembro com MPFM carregado só até 09/09 e SEP até 10/09. Duas semanas depois, a carga avançou substancialmente.

## 1. O que mudou

| Item | 14/09/2026 (relatório anterior) | 29/09/2026 (hoje) |
|---|---|---|
| Cobertura MPFM (hourly/daily) | até 09/09 | até **28/09** (28 de 30 dias) |
| Cobertura SEP (txt separador) | até 10/09 | até **28/09** (28 dias, 5.600 linhas `sep` + detalhes óleo/gás/água) |
| Linhas CURATED em setembro | 104.910 | **318.493** |
| Workbook mensal `MPFM_SET_2026.xlsx` | não avaliado | presente em `data/outputs/`, regenerado automaticamente pelo próprio app às 11:25 de hoje, já refletindo os 28 dias completos |

Os dias 29 e 30/09 aparecem como `PENDENTE` (0/24 horas) no workbook — consistente com o fato de o dia 29 ainda estar em curso e o dia 30 ser futuro; não é uma falha de carga.

## 2. Relatório oficial mensal (motor `services/monthly_reports`)

Não havia execução recente do relatório mensal oficial (o endpoint `/api/monthly-reports/*`, usado pela aba "Relatórios") para setembro/2026. Gerei essa atualização chamando o mesmo motor de geração usado pela aplicação (`build_monthly_report_payload` + `render_monthly_report_html`), em modo leitura, para os 3 grupos padrão:

| Grupo | Subsea | Topside | Dias com MPFM | Dias com SEP | Dias com XML 042 |
|---|---|---|---|---|---|
| PE-04 × Riser P5 | B05 · PE_4 | B03 · Riser_P5 | 28/30 | 0/30 | 27/30 |
| PE-02 × Riser P2 | B10 · PE_2 | B08 · Riser_P2 | 28/30 | 0/30 | 27/30 |
| PW-104DA × Riser P4 | B15 · PW-104DA | B13 · Riser_P4 | 28/30 | 0/30 | 27/30 |

Totais mensais (MPFM corrigido, somando os 3 grupos): **Óleo 614.786,7 t · Gás 38.838,2 t · Água 219,1 t**. XML 042: 102 gerados na aplicação + 10 importados. Exceções vinculadas às TAGs do relatório: 535.

Artefato gerado: [RELATORIO_MENSAL_SETEMBRO_2026.html](./RELATORIO_MENSAL_SETEMBRO_2026.html) — mesmo HTML que a aplicação serviria em `/api/monthly-reports/html?month=2026-09&mode=default`, pronto para impressão/PDF.

> Nota operacional: o endpoint HTTP `/api/monthly-reports/preview` no servidor ao vivo não respondeu em 240 s (provável contenção com outras tarefas em segundo plano do processo já em execução). Chamar a mesma função diretamente contra uma conexão somente leitura levou ~1–2 s por grupo — não há indício de problema no cálculo em si, mas o endpoint ao vivo merece investigação de lock/concorrência se isso se repetir para o usuário final.

## 3. Achado relevante: alinhamento SEP×MPFM vazio para setembro

Apesar de existirem 5.600 linhas de separador (`row_kind='sep'`) e ~24.360 linhas de detalhe (óleo/gás/água) para setembro em `measurements_curated`, a tabela `sep_alignments` **tem apenas 3 registros no total**, todos com `is_active=0` / `resolution_status='deleted'`, e nenhum cobrindo setembro/2026. Por isso:

- O relatório mensal oficial mostra 0 dias com SEP validado para os 3 grupos, mesmo com dado de separador disponível no banco.
- O card `STATUS_MES` do workbook mensal mostra coluna "Daily SEP" como `-` em todos os dias de setembro.
- Isso é coerente com o alerta recorrente `sep_missing_files` (88 ocorrências) e com o item A06 do relatório de 14/09 ("hora SEP/MPFM"), mas indica que a causa raiz (falta de alinhamento cadastrado) ainda não foi resolvida para o mês corrente.

**Recomendação:** cadastrar/reativar os alinhamentos SEP↔MPFM válidos para setembro em `sep_alignments` (via tela de cadastro) antes de fechar oficialmente o mês; sem isso, a reconciliação com o separador de testes não aparece no relatório mensal nem no Excel.

## 4. Qualidade dos dados de setembro (workbook `MPFM_SET_2026.xlsx`)

Aba `ALERTAS_MES`: 2.946 registros — 44 `error`, 2.563 `warn`, 339 `info`. Principais tipos:

| Tipo | Ocorrências | Observação |
|---|---|---|
| `postcheck_missing_output` | 2.109 | Arquivo lido, mas não gerou medições (maior volume, concentrado em 07/09) |
| `measurement_overwritten` | 333 | PDF mais recente sobrescreveu leitura da mesma janela horária/diária |
| `recon_verify` / `recon_partial` | 173 / 135 | Reconciliação com cobertura parcial (23/24h) em alguns dias |
| `sep_missing_files` | 88 | Faltam TXTs oficiais de separador (óleo/gás/água) em dias específicos |
| `missing_hours` | 54 | Horas isoladas ausentes por banco/dia |
| `pdf_rule_validation_failed` | 42 | Falha de validação de regra em PDF |

O dia **07/09** concentra o maior volume de alertas (464, quase o dobro do segundo colocado), o que sugere reprocessamento ou reimportação nesse dia específico — vale conferir o log de importação daquele dia se o objetivo for auditoria de causa raiz.

## 5. Artefatos desta atualização

- [RELATORIO_MENSAL_SETEMBRO_2026.html](./RELATORIO_MENSAL_SETEMBRO_2026.html) — relatório mensal oficial (3 grupos), gerado agora com dados até 28/09/2026.
- `data/outputs/MPFM_SET_2026.xlsx` — workbook mensal, já estava atualizado pelo próprio app (11:25 de hoje); verificado e não precisou ser regravado.
- Este documento (`ATUALIZACAO_RELATORIO_MENSAL_SETEMBRO_2026-09-29.md`).

Nenhuma escrita foi feita na base de produção; toda a análise usou conexões somente leitura.
