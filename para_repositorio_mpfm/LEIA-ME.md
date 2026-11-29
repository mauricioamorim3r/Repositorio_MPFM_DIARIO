# Pacote pronto para o repositório do MPFM Manager

Este diretório foi montado a partir de `agentes_SGM/` e já reflete a estrutura sugerida em `docs/agents/` dentro do repositório do **MPFM Manager**. Copie o conteúdo de `docs/` para dentro do repositório real, mantendo o caminho.

## O que copiar

```
docs/
  agents/
    agentes_mpfm_end_to_end.md   # guia-fonte (autoridade única, 20 agentes)
    registro_agentes.csv         # 1 linha por agente — vira backlog de implementação
    roadmap.csv                  # as 3 fases sugeridas
    cobertura_regulatoria.csv    # as 3 perguntas regulatórias centrais e quem responde
    prompts/
      pacref_framework.md        # guia de estilo p/ escrever prompts de agentes com LLM
      f0_orquestrador_prompt.md  # prompt-base do agente F0 (Orquestrador/Digest)
```

## Como usar depois de copiar

1. **Backlog:** importe `registro_agentes.csv` para criar 1 issue por agente (colunas já trazem Código, Missão, Gatilho, Dados de entrada, Saída, Base já existente, Autonomia e Fase).
2. **Prompts de LLM:** ao implementar os agentes **C2** (Cartas ANP) e **F0** (Orquestrador), comece a partir de `prompts/f0_orquestrador_prompt.md` e siga o checklist PACREF em `prompts/pacref_framework.md`. Os demais 18 agentes são determinísticos (SQL/regras) e não precisam de prompt.
3. **Fonte da verdade:** trate `agentes_mpfm_end_to_end.md` como documento vivo — atualize-o (e não crie um novo) conforme os agentes forem implementados/ajustados.

## O que NÃO foi trazido (e por quê)

| Arquivo original | Motivo de não incluir |
|---|---|
| Notebooks `03` e `04` (.ipynb) | Material de curso genérico (CrewAI/Instagram, leitura de artigos científicos), sem relação com o domínio MPFM. |
| PDFs acadêmicos (RAG, Python para Agentes) | Bibliografia de apoio/estudo, não são artefatos do produto. |
| `CrewAI - Prompt.txt` | Especificação de exercício de debate multiagente, sem relação com o MPFM. |
| `instrucoes-de-uso-agentes-chatgpt-gestao-da-qualidade.pdf` | ⚠️ Produto licenciado via Eduzz com dados pessoais (nome/CPF) no rodapé — não deve ir para nenhum repositório. |
| `guia_agentes_ia_mpfm_end_to_end.html` | Gerado a partir do `.md` — evite versionar os dois; gere sob demanda se precisar da versão navegável. |
| Os `.docx` originais | O conteúdo essencial já foi extraído e reformatado em Markdown (`prompts/`); os `.docx` brutos não agregam valor versionado em git. |
