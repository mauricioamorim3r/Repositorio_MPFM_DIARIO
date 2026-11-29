# Nordkraft Design System

Sistema de design corporativo para aplicações de **engenharia de medição de petróleo e gás natural** — apps web internos, dashboards operacionais, relatórios técnicos e apresentações.

> **Nota de escopo.** A estrutura visual deste sistema — grade, tipografia, escalas, componentes — é original. Ela não reproduz nem deriva do sistema de design proprietário de nenhuma empresa. O azul parte da bandeira norueguesa; a rampa de vermelho foi retunada para o vermelho do logo enviado (#ff0f46), de modo que exista um único acento no sistema. "Nordkraft" é apenas o codinome interno do sistema; a assinatura visual é o logo enviado pelo cliente.

> **Logo.** `assets/logo.png` foi fornecido pelo usuário e é usado como está — sem redesenho, recolorização ou reconstrução. O arquivo tem 220×115 px, resolução baixa demais para impressão e para slide em tela cheia. **Peça o SVG ou um PNG de pelo menos 1200 px de largura** antes de publicar qualquer material. As regras de uso (altura mínima, área de respiro, o que não fazer) estão no card `guidelines/brand-mark.html` e devem ser reconciliadas contra o manual de marca oficial.

## Fontes deste sistema

Nenhum código-fonte, arquivo Figma ou material de marca foi anexado ao projeto. Tudo aqui foi derivado do briefing em conversa: setor de energia, uso corporativo, paleta norueguesa com azul e vermelho em peso equilibrado, tom institucional confiante, densidade média, temas claro e escuro. Se existir um manual de marca, um repositório ou um Figma, anexe — o sistema deve ser reconciliado contra eles antes de virar padrão.

---

## Fundamentos visuais

**Estrutura.** Grade modular, tudo alinhado à esquerda. Seções separadas por régua de 2px (`.nk-rule-strong`, token `--nk-rule-strong` — azul profundo no tema claro, azul claro no escuro), linhas de conteúdo por régua cinza de 1px (`.nk-rule`). A régua faz o trabalho que a sombra faria em outros sistemas.

**Assinatura.** O logo fornecido substitui o bloco vermelho de reserva em toda a interface (`Navbar logoSrc`), na capa e no encerramento do deck e no cabeçalho do documento. O lockup é vermelho sobre transparente e mantém legibilidade sobre o fundo claro e sobre o azul escuro, então não muda de versão. Nos slides internos a marca não se repete no rodapé — abaixo da altura mínima ela deixa de ser legível.

**Cor.** Azul (`--nk-navy-*`) carrega a estrutura: cabeçalhos, réguas, ações de confirmação, primeira série de gráfico. Vermelho (`--nk-red-*`) carrega a ênfase: ação principal da tela, item de navegação ativo, borda de acento do card que lidera a vista, segunda série de gráfico. O degrau 500 é o vermelho do logo e serve só a ênfase sem texto — preenchimento com rótulo branco começa no 600, texto vermelho em tamanho de corpo no 700. Os dois têm peso equivalente na leitura da página, mas nunca competem no mesmo elemento. Neutros são frios, afinados para sentar sob o azul. Um único lugar admite vermelho como campo inteiro: a divisória de seção do deck.

**Tipografia.** Instrument Sans nos títulos (`--nk-font-display`, tracking negativo), IBM Plex Sans no corpo (`--nk-font-body`, 15px/1.65), IBM Plex Mono em **toda grandeza medida** (`--nk-font-mono`, figuras tabulares). Um número de engenharia nunca aparece na face de texto. Rótulos e cabeçalhos de tabela em caixa alta, 12px, tracking 0.08em.

**Superfícies e profundidade.** Cards são branco sobre a página cinza-clara, borda de 1px e sombra `sm` tingida de azul. Elevação é um recurso escasso: `md` para menus, `lg` para popovers, `overlay` só para modais. Nada flutua sem motivo.

**Cantos.** 4px é o padrão (`--nk-radius-md`). Tabelas, réguas e blocos de marca ficam em 0. `pill` apenas no toggle.

**Imagens.** Fotografia de operação em cor natural, sem filtro nem tratamento. Sem ilustração vetorial decorativa. Diagramas de processo em traço azul sobre fundo claro. `assets/` contém apenas o logo enviado; nenhuma fotografia foi fornecida.

**Movimento.** Curto e funcional: 90 / 140 / 200 / 320ms em `cubic-bezier(.2,0,0,1)`. Hover e pressed trocam de cor, nunca de tamanho. Barras de progresso e séries animam a largura. `prefers-reduced-motion` zera todas as durações.

**Estados.** Hover clareia um passo da rampa, pressed escurece um passo, foco é anel de 2px na cor da borda de foco com offset de 2px (`:focus-visible`), desabilitado cai para 45% de opacidade. Nunca o azul padrão do navegador.

**Tema escuro.** `data-theme="dark"` no `<html>`. Fundo azul quase preto, superfícies em azul profundo, papéis invertidos: no escuro o azul claro vira a ação primária e o vermelho clareia para manter contraste. Pensado para sala de controle e painel que fica ligado o dia inteiro.

---

## Fundamentos de conteúdo

- **Português do Brasil como padrão; inglês para nomes de sistema e unidades.** Rótulos de interface e documentos em português. Tags de instrumento, siglas técnicas (GVF, BSW, MPFM, En) e unidades ficam como são.
- **Frase capital, não título capital.** "Aprovar reconciliação", não "Aprovar Reconciliação". Caixa alta só em rótulos e cabeçalhos de tabela.
- **Botão nomeia a ação, não confirma genericamente.** "Aprovar reconciliação" em vez de "OK"; "Solicitar teste de poço" em vez de "Enviar".
- **Terceira pessoa, voz institucional.** "O volume alocado será congelado." Não "você vai congelar".
- **Números com vírgula decimal e espaço fino como separador de milhar** — `1 284,60`. Unidade no cabeçalho da coluna, não em cada célula.
- **Mensagem de erro diz o que aconteceu e qual é o limite.** "Fração de água acima do limite declarado para o MPFM-31", não "valor inválido".
- **Sem emoji.** Em nenhum contexto — interface, documento ou slide.
- **Estado vazio explica a condição, não se desculpa.** "Os memoriais aparecem aqui depois que a reconciliação do período é aprovada."

---

## Iconografia

Nenhum conjunto de ícones foi fornecido. O sistema adota **Lucide** (https://lucide.dev) — traço de 2px, cantos retos, escala de 16/20/24px — pela afinidade com a geometria do sistema. Carregue por CDN:

```html
<script src="https://unpkg.com/lucide@latest"></script>
<script>lucide.createIcons();</script>
```

Regras: ícone sempre acompanha rótulo, exceto em `IconButton` (que exige `label` para leitor de tela). Ícone herda `currentColor`. Nunca emoji, nunca caractere unicode como ícone, nunca SVG desenhado à mão para substituir um glifo do conjunto. **Substituição sinalizada:** Lucide é escolha nossa, não da empresa — se existir um conjunto oficial, ele prevalece.

---

## Adições intencionais

Nenhuma fonte definia um inventário de componentes, então o conjunto abaixo foi autorado do zero, dimensionado pelo que aplicações de medição precisam: tabela densa com colunas numéricas, indicador com unidade, gráfico sem dependência externa e rótulos de estado operacional.

---

## Exportar para outros aplicativos

`export/` contém o sistema empacotado sem build step: `styles.css` (tokens inlinados), `nordkraft-bundle.jsx` (os 18 componentes em `window.Nordkraft`) e um `index.html` de teste. Instruções de uso em `export/README.md`. Gere um novo pacote sempre que o sistema mudar — não há sincronização automática com este projeto.

## Índice

| Caminho | O que é |
| --- | --- |
| `styles.css` | Entrada única de CSS — só `@import` |
| `tokens/` | `fonts`, `colors`, `typography`, `spacing`, `elevation`, `motion`, `base` |
| `guidelines/` | 18 cards de fundamento (cor, tipo, espaço, marca) |
| `components/core/` | Button, IconButton, Badge, Card |
| `components/forms/` | Field, Input, Select, Checkbox, Switch |
| `components/data/` | Table, KpiCard, ProgressBar, Chart |
| `components/feedback/` | Alert, Dialog |
| `components/navigation/` | Navbar, Tabs, Sidebar |
| `ui_kits/medicao/` | Aplicação de medição e alocação, três telas clicáveis |
| `ds-local.js` | Carregador de pré-visualização local (usa o bundle compilado quando existe) |
| `slides/` | Seis modelos de slide 1280×720 |
| `documents/relatorio.html` | Memorial de cálculo, pronto para impressão |
| `assets/logo.png` | Logo fornecido pelo cliente |
| `export/` | Pacote portátil — CSS + componentes + exemplo, para usar como referência em outros aplicativos |
| `SKILL.md` | Empacotamento para uso como Agent Skill |

### Componentes

`Button` · `IconButton` · `Badge` · `Card` · `Field` · `Input` · `Select` · `Checkbox` · `Switch` · `Table` · `KpiCard` · `ProgressBar` · `Chart` · `Alert` · `Dialog` · `Navbar` · `Tabs` · `Sidebar`

Cada um tem `<Nome>.d.ts` com o contrato de props e `<Nome>.prompt.md` com uso e variantes.
