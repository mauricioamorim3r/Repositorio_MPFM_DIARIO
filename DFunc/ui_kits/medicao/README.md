# UI kit — Medição e alocação

Aplicação interna de engenharia de medição de petróleo e gás. Três telas clicáveis montadas apenas com os componentes do sistema:

- **Painel operacional** — KPIs, série medido × alocado, disponibilidade e tabela de pontos.
- **Ponto de medição** — detalhe em três abas: resumo, balanço de incertezas e configuração.
- **Reconciliação** — fatores de ajuste por campo, histórico de doze meses e aprovação em modal.

Tudo vive em `index.html`: o shell (Navbar + Sidebar), o alternador de tema claro/escuro e as três telas. Os dados são fictícios e servem só para dar escala realista às tabelas e gráficos.
