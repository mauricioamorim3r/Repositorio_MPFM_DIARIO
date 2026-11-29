# Memorial Técnico: Arquitetura de Agentes para Geração de Prompts Ricos e Persistentes

> Fonte: extraído e reformatado a partir do documento `Memorial Técnico_ Arquitetura de Agentes para Geração de Prompts Ricos e Persistentes.docx`. Serve como guia de estilo/engenharia de prompt para os agentes que usam LLM no projeto MPFM (ex.: **C2 — Cartas e Ofícios ANP** e **F0 — Orquestrador/Digest**).

## 1. Introdução e Visão Estratégica da Engenharia de Contexto

A fronteira tecnológica atual marca o declínio da "IA Generativa" puramente passiva e a ascensão da **IA Agêntica**. Sob a perspectiva de um Arquiteto de IA, essa transição exige que abandonemos a visão de prompts como meras "instruções de chat" para tratá-los como uma **Arquitetura de Sistema**.

Conforme definido pela IBM, um agente de IA distingue-se de assistentes convencionais por sua capacidade de autonomia, tomada de decisão e orquestração de ferramentas externas. Neste paradigma, o "Prompt Mestre" atua como a âncora cognitiva do agente. A robustez desse sistema reside na capacidade do agente em decompor instruções complexas em etapas executáveis, operando com uma "capacidade cognitiva" que sabe quando consultar bases de dados ou acionar APIs. A clareza e a estrutura lógica injetadas no prompt inicial são, portanto, os diferenciais competitivos que garantem que a execução do agente seja previsível, rastreável e de alta fidelidade ao contexto organizacional.

## 2. A Anatomia do Prompt de Alta Fidelidade: O Framework PACREF

Para eliminar a ambiguidade e garantir outputs de nível executivo, implementamos o framework **PACREF**. Esta espinha dorsal arquitetural força a especificação de elementos que, em prompts comuns, permanecem vagos, resultando em alucinações de tom ou formato.

| Elemento | Definição Arquitetural | Implementação Técnica (Exemplo) |
|---|---|---|
| **P**ersona | Atribui autoridade, vocabulário e "stance" (postura) ao agente. | "Atue como Senior Financial Auditor com viés pragmático e cético." |
| **A**ção | O comando central, decomposto em uma sequência lógica. | "Execute a triagem de faturas, valide contra o contrato e gere o sumário." |
| **C**ontexto | Background e restrições que delimitam o escopo de atuação. | "Dados confidenciais de Q4, limitados à unidade de negócios de manufatura." |
| **R**eferências | Documentos de apoio ou padrões de "Gold Standard". | "Consulte templates/relatorio_padrao.docx para benchmarking." |
| **E**strutura | Organização do prompt para processamento inequívoco. | **Uso mandatório de Tags XML** (`<contexto>`, `<restricoes>`) para prompts complexos. |
| **F**ormato | Arquitetura da saída para ser machine-readable ou pronta para uso. | "Output em Markdown com tabelas integradas; exportar para .xlsx via skill." |

**Arquitetura de Valor:** a definição rigorosa da "Persona" impede a flutuação tonal (*hallucinations of tone*), enquanto o "Formato" garante que o output seja diretamente integrável a softwares corporativos (como Excel ou Word), reduzindo o custo operacional de formatação manual.

## 3. Calibragem Estilística e as 5 Dimensões da Escrita Profissional

O controle de estilo é o filtro que separa um rascunho robótico de um documento pronto para assinatura. Para evitar o tom genérico das LLMs ("AI-isms"), arquitetamos o agente com modificadores de precisão baseados em cinco dimensões.

### As 5 Dimensões de Escrita e Modificadores de Performance

1. **Personalidade:** Didático, Executivo, Crítico, Empático.
2. **Tom:** Direto, Inspirador, Calmo, Provocativo.
3. **Linguagem:** Técnica (jargão especializado), Profissional, Coloquial, Jornalística.
4. **Estilo:** Narrativo, Expositivo, Persuasivo, Instrucional.
5. **Propósito:** Informar, Convencer, Engajar, Instruir.

**Modificadores de Postura e Profundidade:**
- **Profundidade:** "Step-by-step" (granular) vs. "Panoramic" (visão executiva).
- **Postura (Stance):** "Skeptical" (validação de riscos) vs. "Pragmatic" (foco em solução rápida).

**O "Style Core" Mandatório:** para persistência de estilo, o agente deve carregar obrigatoriamente três arquivos de configuração:
- `about-me.md`: identidade e objetivos do usuário.
- `my-company.md`: glossário interno, público-alvo e cultura corporativa.
- `anti-ai-style.md`: instruções negativas (ex.: "Proibido iniciar com 'Certamente!', 'Ótima pergunta!' ou usar excesso de bullet points").

## 4. Raciocínio Dinâmico e Autonomia via Framework ReAct

O motor cognitivo do agente é o framework **ReAct (Reasoning + Acting)**. Ao contrário do pensamento linear e estático, o ReAct permite que o agente interaja com o ambiente, obtenha observações e ajuste sua rota em tempo real.

O ciclo opera no loop: **Thought (Raciocínio) -> Action (Execução de Ferramenta) -> Observation (Análise do Resultado)**.

Um exemplo clássico de performance é a consulta de dados externos (como o "PIB do México"): o agente pensa na necessidade da informação, decide usar um buscador, observa os dados reais e só então constrói o raciocínio final.

**Diferencial do Arquiteto:** o ReAct garante **Rastreabilidade e Auditoria**. Cada decisão do agente pode ser inspecionada, permitindo intervenções "Human-in-the-loop" antes da conclusão de tarefas multi-etapas complexas — princípio diretamente alinhado à regra de governança N1/N2/N3 do guia de agentes MPFM.

## 5. O Cérebro Externo: Arquitetura RAG e Persistência de Memória

A arquitetura **RAG (Retrieval-Augmented Generation)** é a solução técnica para eliminar o "knowledge cutoff" e alucinações factuais. Utilizamos a colaboração funcional entre **Ana (Retriever/Indexer)** e **Léo (Generator/Narrator)**.

### Parâmetros Técnicos de Indexação
- **Chunk_size:** define a granulação da informação recuperada (parágrafos vs. documentos).
- **Chunk_overlap:** sobreposição estratégica (*overlap*) para garantir que o contexto semântico não seja fragmentado na divisão dos blocos.

### Tipos Avançados de RAG para Alta Performance
- **CRAG (Corrective):** inclui um avaliador que valida a relevância dos documentos antes da geração.
- **GraphRAG:** mapeia entidades e relações (nós e arestas), ideal para investigar conexões complexas que não estão no mesmo texto.
- **HyDE (Hypothetical Document Embedding):** cria uma resposta hipotética para servir de "isca" semântica e localizar documentos reais mais precisos.
- **RAG-Fusion (RRF):** utiliza *Reciprocal Rank Fusion* para combinar múltiplas buscas (vetoriais e lexicais) e priorizar o contexto mais robusto.
- **Adaptive RAG:** implementa um roteador que decide a complexidade da busca (*Single-step* vs. *Multi-step*) com base na pergunta.

## 6. Governança, Métricas de Avaliação e Auditoria

A confiança no agente depende de métricas objetivas. Implementamos o modelo de **"LLM como Juiz"**, utilizando um agente validador para auditar o pipeline de respostas com base em 7 métricas críticas:

1. **Fidelidade:** o output reflete estritamente os documentos de origem?
2. **Relevância da Resposta:** a solução atende diretamente à dor do usuário?
3. **Recuperação de Contexto (Recall):** o sistema capturou toda a informação necessária?
4. **Precisão do Contexto:** a informação recuperada é útil ou é ruído?
5. **Relevância do Contexto:** equilíbrio entre amplitude e especificidade dos dados.
6. **Similaridade Semântica:** alinhamento de significado com a verdade básica (*Ground Truth*).
7. **Correção das Respostas:** veracidade factual do texto gerado.

**Postura de Governança:** o output do agente é um ponto de partida analítico, **não a assinatura final**. O agente deve ser configurado com o comando: *"Verificar antes de concluir"* — este princípio é o mesmo que fundamenta os níveis de autonomia N1/N2/N3 do guia MPFM (nenhum agente autônomo aprova/envia dado regulatório sozinho).

## 7. Implementação Prática: Skills, Workflows e Estrutura de Pastas

Para transformar o memorial em produtividade, o agente deve operar sobre uma hierarquia de pastas local:

- `about-me/`: configurações de estilo e persona (`anti-ai-style.md`, etc.).
- `claude-output/`: repositório de arquivos gerados (.docx, .pptx, .xlsx).
- `templates/`: modelos de documentos "Gold Standard".
- `skills/`: workflows reutilizáveis em formato `.md` ou `.txt`.

### Fluxo de Criação de Meta-Skills

Um Arquiteto não descreve a Skill; ele a extrai. O processo mandatório é:
**Executar a tarefa iterativamente até o sucesso -> Pedir ao agente para converter a conversa em uma Skill -> Salvar na pasta `/skills`.**

### Instruções Globais e Governança de Tokens

1. **AskUserQuestion:** mandatório antes de qualquer tarefa longa para evitar desperdício de tokens e garantir alinhamento.
2. **Audit Pre-Task:** "Leia a pasta about-me/ e aplique meu estilo antes de qualquer execução."

**Conclusão:** a maestria na arquitetura de agentes e engenharia de prompts transforma a IA de uma interface de chat em um **Sistema Operacional de Produtividade**. Ao integrar raciocínio dinâmico (ReAct), memória externa (RAG) e governança rigorosa, elevamos o trabalho intelectual ao nível de precisão industrial.

---

## Aplicação direta ao projeto MPFM

Ao escrever os prompts dos agentes **C2** (Cartas/Ofícios ANP) e **F0** (Orquestrador/Digest), use este checklist PACREF:

- [ ] **Persona** definida (ex.: "Analista regulatório sênior, cético, que nunca afirma o que não pode evidenciar").
- [ ] **Ação** decomposta em passos (ex.: 1. classificar carta → 2. extrair prazo → 3. vincular a `deadline_items` → 4. sinalizar responsável).
- [ ] **Contexto** explícito sobre o escopo de dados que o agente pode acessar (tabelas/rotas permitidas).
- [ ] **Referências** apontando para os templates/dados reais do MPFM (ex.: schema de `painel_operador_cartas_anp`).
- [ ] **Estrutura** com tags XML delimitando instruções, exemplo: `<solicitacoes>`, `<restricoes>`, `<template>` (mesmo padrão já usado no notebook `04 - Agentes para Leitura de PDFs.ipynb`).
- [ ] **Formato** de saída machine-readable (YAML/JSON) para alimentar as tabelas `agent_findings` sem parsing frágil.
