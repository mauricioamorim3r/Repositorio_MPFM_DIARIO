# Execução do plano de estabilização — MPFM Manager

Data: 14/09/2026. Origem: `ANALISE_TECNICA_APLICACAO_2026-09-13.md`.

## Resultado

O núcleo foi estabilizado sem reescrever a aplicação nem alterar automaticamente a base histórica de produção. As correções cobrem os defeitos reproduzidos de perda de retry, exclusão ampla, backup em WAL, rastreabilidade, validação temporal, alinhamento horário, indisponibilidade do Painel Operador, bloqueio do event loop e preview em iframe.

A base histórica contém decisões ambíguas — duplicatas oficiais e referências órfãs — e por isso não recebeu saneamento automático. Foi criado um processo de snapshot migrado que preserva a origem, mede antes/depois e não escolhe qual valor histórico é verdadeiro.

## Correções entregues

| Achado | Estado | Implementação |
|---|---|---|
| A01 retry após falha | Corrigido | Arquivos validados só entram na deduplicação depois do status `published`; falha restaura o estado mensal e permanece reprocessável. |
| A02 substituição destrutiva | Corrigido no fluxo atual | A purga antecipada foi removida. A troca ocorre na transação de escrita e usa ponto/TAG/instrumento na chave, preservando outros pontos da janela. |
| A03 backup WAL | Corrigido | O ZIP usa `sqlite3.backup()`, `quick_check` e manifesto. A restauração extrai e valida em staging antes de substituir a base, mantendo backup de segurança. |
| A04 evidência RAW | Corrigido para novas cargas | Originais são arquivados por hash; `measurements_raw` é preenchida; métricas CURATED guardam arquivo e `source_file_raw_id`. O vínculo SEP `source_record_id` permanece separado. |
| A05 integridade | Proteção nova + histórico pendente | Novas conexões ativam `PRAGMA foreign_keys=ON`. O histórico deve ser tratado em snapshot após decisão fundamentada. |
| A06 horas SEP/MPFM | Corrigido | A hora SEP 24 é normalizada para o intervalo MPFM 0 e a série SEP só é usada com alinhamento cadastrado. |
| A07 PDF incompleto | Corrigido | Banco deve pertencer ao domínio aceito; TAG deve conter métrica numérica finita; período diário usa timestamps reais e deve totalizar 24 horas. |
| A08 upload bloqueante | Mitigado | Upload passa a gravar em blocos e o processamento síncrono roda fora do event loop. Uma fila durável continua como evolução estrutural. |
| A09 concorrência/retomada | Mitigado | Há lock único de ingestão, estado JSON atômico e execuções antigas são marcadas como interrompidas no início. |
| A10 referência/PVT | Corrigido na API | O cálculo rejeita PVT de outro banco/TAG ou fora da vigência e exige alinhamento SEP aplicável. |
| A12 painel sem planilhas | Corrigido | Ausência de NFSM vira `source_not_configured`; o restante do dashboard continua respondendo. |
| A13 iframe | Corrigido | Política mudou para `SAMEORIGIN` e CSP `frame-ancestors 'self'`. |
| A14 pacote/testes | Corrigido | Template mensal foi criado; atalhos validam o runtime essencial e só instalam `requirements-core.txt` se faltar dependência. Bibliotecas de IA permanecem opcionais. |
| A11 autenticação para uso individual | Ajustado ao modelo informado | Inicialização local usa loopback e não pede outro login. O modo rede segue com autenticação habilitada. |
| A15 vigência do cadastro | Implementado | `valid_from`/`valid_to` limitam a visão por data; validação de arquivos, cards, reconciliação, XML, IA, Painel Operador e Excel mensal agora leem a visão por vigência. Salvar o cadastro reconstrói a visão e as dimensões. |

Também foram adicionadas gravação atômica dos arquivos de estado, rastreamento de publicação por execução/mês e validação prévia do backup recebido.

## Migração e saneamento histórico

O utilitário `scripts/stage_database_upgrade.py` cria um snapshot WAL-safe, aplica schema/migrações somente na cópia, executa `quick_check`, conta órfãos e duplicatas oficiais e produz JSON comparativo. Exemplo:

```powershell
python -m scripts.stage_database_upgrade `
  --source data\mpfm_local.db `
  --staged-db data\staging\mpfm_local_migrated.db `
  --report docs\migration_report.json
```

O comando recusa usar o mesmo caminho para origem e destino e recusa sobrescrever um snapshot existente. Ele não remove duplicatas, não recria vínculos sem prova e não promove a cópia. Isso preserva o requisito do relatório: diferenças históricas precisam ser explicadas por ponto, período, métrica e fonte antes da promoção.

O utilitário foi executado contra uma base controlada: origem preservada, migração concluída, `quick_check=ok`, zero alteração de contagens e relatório antes/depois gerado.

### Recarga de agosto e setembro de 2026

A análise local mostrou que a base original ainda continha dados desses meses, apesar da limpeza operacional informada pelo time. Agosto tinha 356.044 linhas CURATED e setembro 104.910. Não foram encontrados grupos duplicados oficiais nesses dois meses. Agosto cobria os 31 dias em todos os bancos; setembro tinha MPFM até 09/09 e SEP até 10/09.

Foi preparada uma cópia isolada em `data/staging_reload_2026_08_09`. Na cópia, agosto e setembro tiveram suas medições CURATED/RAW removidas e os arquivos de importação marcados para retry; a base original não foi modificada. Foram preservados histórico de execuções e arquivos, alinhamentos SEP, cards, campanhas e meses fora do intervalo. `quick_check=ok`; continuam 20.052 violações de chave estrangeira históricas, fora do escopo dessa limpeza.

Relatórios: `docs/auditoria_20260914/recent_months_readonly.json` e `docs/auditoria_20260914/staging_reload_2026_08_09.json`. A instância de staging passou no smoke de leitura da API e não pede credenciais em acesso local.

Para abrir a homologação, numa janela PowerShell na pasta do projeto:

```powershell
$env:MPFM_HOST='127.0.0.1'
$env:MPFM_PORT='8877'
$env:MPFM_AUTH_ENABLED='false'
$env:MPFM_DATA_DIR='C:\MPFM\app_mpfm_end-main\data\staging_reload_2026_08_09'
$env:MPFM_DB_PATH='C:\MPFM\app_mpfm_end-main\data\staging_reload_2026_08_09\mpfm_local.db'
$env:MPFM_DAILY_BACKUP='false'
python server.py
```

Use a opção de upload de arquivos nessa instância para reimportar agosto/setembro. Os meses anteriores permanecem intactos. Confira os avisos e as contagens antes de promover a base.

### Validação da amostra real recebida em 14/09/2026

A pasta `C:\Users\mauri\OneDrive\Desktop\24` contém 8.610 arquivos. O filtro de nomes usado pela aplicação encontrou 343 candidatos: 135 PDFs MPFM e 208 TXT; os demais são documentos auxiliares, arquivos de configuração ou pacotes ZIP. Os candidatos cobrem fevereiro, março, abril, maio e setembro. Não há PDF MPFM Daily/Hourly de setembro nessa amostra.

O scanner SEP selecionou 12 TXT completos para 01–04/09 (óleo, gás e água por dia), sem erro de classificação. A primeira carga na cópia de homologação revelou que um conteúdo SEP já registrado era ignorado mesmo quando suas medições derivadas tinham sido removidas na recarga do mês. Os arquivos ficaram no histórico, mas não repovoaram as medições. O fluxo foi corrigido para reconstruir detalhes e métricas a partir da fonte oficial com hash idêntico. Na repetição, a execução 980 extraiu 24 horas em cada dia, validou os 12 arquivos, não gerou avisos e manteve `quick_check=ok`.

A pasta também contém uma amostra de 01/03/2026: um fechamento diário B10, 24 PDFs horários B10 e TXT SEP completos. Os TXT estão em `SEP_TESTE_CV`, então o preview exige selecionar essa pasta; aparecem cinco candidatos para as três fases, incluindo cópias adicionais rastreadas pela resolução de fonte. A execução 981 gravou os PDFs e TXT na homologação e produziu o Excel mensal. Terminou com aviso: os PDFs trazem também as TAGs `PE8` e `PE9`, ausentes do cadastro temporal de B10. A aplicação registrou `unknown_tag` e o pós-check apontou essas TAGs em 25 PDFs. Os arquivos foram lidos, mas essa amostra não deve ser tratada como carga limpa até a equipe confirmar se essas TAGs pertencem ao ponto ou são elementos do layout de teste.

#### Inspeção adicional das pastas `19\PE-02`, `19\PW-104`, `19\Riser P2` e `19\Riser P4`

Após a equipe indicar as quatro pastas, os PDFs foram inspecionados também pelo período impresso no documento, porque parte dos nomes usa “Copy” e parte registra no nome o fim do intervalo. Foram encontrados 183 PDFs no total nessas pastas, dos quais 161 são relatórios MPFM Daily/Hourly com período interno legível: 108 em PE-02, 26 em PW-104 e 27 em Riser P2. Riser P4 contém PVT/comissionamento, sem relatório MPFM Daily/Hourly.

A cobertura MPFM é: B10/PE-02, 01/03 com diário e 24 horas completas; 04/03 com horas 15–23 e diário; 05/03 com horas 00–19. PW-104/B15 contém diário de 18/04 e as 24 horas desse dia. Riser P2/B08 contém diário de 24/05, as 24 horas desse dia e as horas 00–01 de 25/05. As horas extras parciais não formam dias completos. Nenhum desses PDFs é de setembro de 2026, e as janelas MPFM não coincidem com os TXT SEP selecionados para 01–04/09.

Foi confirmado no parser que a data e a hora são lidas do intervalo impresso no PDF (`dt_from`/`dt_to`), não inferidas do sufixo do nome. Os nomes com carimbo indicam o fim do intervalo (por exemplo, `...010000` contém 00:00–01:00). As variantes “Copy” B10 correspondem a duplicatas byte a byte dos arquivos datados; a auditoria identificou 54 grupos de hash idêntico. A deduplicação da carga evita reprocessar essas cópias. Isso afasta risco de deslocamento de hora causado pelo nome, mas a organização da pasta mantém redundância desnecessária.

Essa amostra adicional é adequada para ampliar testes técnicos de layouts e intervalos de três grupos (B10, B15 e B08), junto com o teste TXT SEP de setembro já feito. Ela ainda não basta para homologar o fluxo operacional de setembro nem a consistência SEP↔MPFM, cartões, reconciliação e Excel na mesma data. Para isso, ainda são necessários relatórios MPFM Daily/24 Hourly atuais e TXT SEP correspondentes à mesma data, além da confirmação das TAGs B10 `PE8`/`PE9` e do alinhamento vigente.

Na visão ativa dessa data, há uma TAG B10, uma linha diária, 24 horárias e uma linha de reconciliação. O Excel `MPFM_MAR_2026.xlsx` contém 1 linha diária, 24 horárias e 1 de reconciliação para B10. O HC diário coincide com o banco (5.438,767 t), a soma horária é 5.438,766 t e a diferença registrada é -0,001 t. Não há cartão diário cadastrado nem alinhamento SEP↔B10 ativo em 01/03; por isso o SEP não aparece incorporado à reconciliação. A amostra valida parsing, persistência, janela horária e Excel, mas não fecha o teste integrado de cartões, alinhamento e reconciliação operacional.

Conclusão: o material permite continuar a homologação técnica controlada: TXT SEP de setembro e B10 de março foram importados na staging; as amostras de B15 (abril) e B08 (maio) foram inspecionadas quanto a conteúdo, datas e cobertura, mas ainda não foram importadas. Isso não aprova a recarga operacional de setembro nem a consistência completa entre telas, cartões, reconciliação e Excel. Para essa validação, faltam PDFs Daily e 24 Hourly do mês atual para os bancos em operação, preferencialmente no mesmo dia dos três TXT SEP e com alinhamento cadastral vigente. A base de produção não foi usada nas importações; os resultados ficam na cópia `data/staging_reload_2026_08_09`.

Evidências: `docs/auditoria_20260914/user_folder_import_readiness.json`, `docs/auditoria_20260914/user_folder_19_pdf_audit.json`, `docs/auditoria_20260914/user_folder_sep_homologation.json`, `docs/auditoria_20260914/user_folder_b10_march_homologation.json` e `docs/auditoria_20260914/user_folder_output_consistency.json`.

## Validação executada

- `python -m compileall`: passou.
- Suíte completa final: **28 passed**.
- Após o último ajuste de migração legada: quatro regressões focadas passaram, incluindo schema antigo, vigência e staging.
- Smoke da API em servidor e banco temporários: **SMOKE TEST PASSED**.
- Smoke somente de leitura da cópia de agosto/setembro: **STAGING READ-ONLY SMOKE PASSED**.
- O smoke agora inclui health, autenticação, persistência, medições, SEP, reconciliação, XML042, exportações, dashboard do operador sem fonte NFSM e cabeçalho de preview na mesma origem.
- Regressões específicas cobrem publicação/retry, atualização parcial, vínculo RAW sem colisão SEP, PDF inválido, 24 horas SEP/MPFM e backup com transação confirmada no WAL.
- A regressão nova `test_monthly_sep_same_content_rebuild.py` passou; ela cobre reconstrução de métricas quando a origem SEP oficial já existe com o mesmo conteúdo.
- A tentativa de executar a suíte toda após essa mudança executou 15 testes, mas 14 casos não chegaram à fase de teste porque o Windows negou a limpeza da pasta temporária do pytest (`PermissionError`). A suíte anterior de 28 testes passou antes dessa regressão; o teste direcionado e as importações reais na homologação passaram após a correção.
- Permanecem quatro avisos de depreciação do FastAPI sobre `on_event`; não causaram falha e devem ser tratados na futura migração para lifespan.

## Pendências que não podem ser resolvidas apenas pelo código

1. Homologar PDFs Daily/Hourly reais de todos os layouts, pontos e bancos ativos, com valores conferidos na evidência.
2. Homologar TXT de óleo, gás e água, incluindo viradas de dia/mês e convenção operacional da hora 24.
3. Decidir, com evidência, qual revisão é oficial nos 93 grupos duplicados históricos e como tratar cada família de órfãos.
4. Comparar uma mesma revisão entre UI, Excel, cards, reconciliação e XML antes de recalcular qualquer histórico.
5. Se futuramente houver acesso de outros computadores, configurar credenciais e TLS no modo rede.
6. Medir latência e memória com lotes representativos; a fila durável é recomendada se houver carga simultânea ou necessidade de retomada automática.
7. A vigência aceita um intervalo contínuo por TAG; pontos com períodos descontínuos podem exigir múltiplos intervalos numa evolução posterior.

Esses itens precisam de amostras reais, decisões da equipe de medição ou infraestrutura corporativa. O código evita inventar vínculos e valores para encerrá-los artificialmente.
