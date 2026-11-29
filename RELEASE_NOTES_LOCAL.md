# MPFM Manager - pacote local para homologacao operacional

Gerado em: 2026-09-14T07:59:57

## Como iniciar

1. Extraia a pasta em um disco local da maquina de homologacao.
2. Instale Python 3.11+ se ainda nao estiver instalado.
3. Execute `iniciar_simples.bat`; ele instala as dependencias essenciais se faltarem.
4. Acesse `http://127.0.0.1:8765`; o modo local nao solicita login adicional.
5. Use Upload/Importacao para carregar os PDFs e TXTs a partir das pastas dessa maquina.

## Dados e arquivos incluidos

- Banco: snapshot SQLite de `C:\MPFM\app_mpfm_end-main\data\staging_package_20260914\mpfm_local.db`.
- Agosto e setembro de 2026 estao preparados para reimportacao; os demais meses foram preservados.
- arquivos raiz: 23 arquivo(s)
- repositories: 15 arquivo(s)
- routes: 19 arquivo(s)
- scripts: 84 arquivo(s)
- services: 48 arquivo(s)
- static: 100 arquivo(s)
- templates: 5 arquivo(s)
- docs: 133 arquivo(s)
- design-system: 716 arquivo(s)
- data minima: 11 arquivo(s)
- Painel_Operador/dashboard-anp-radar: 45 arquivo(s)
- twin runtime: 8 arquivo(s)

## Excluido de proposito

- Ambientes virtuais, caches Python, logs temporarios e screenshots.
- `data/backups`, bancos duplicados `*-lt-*`, `data/outputs` e pacotes antigos.
- Builds portateis anteriores em `dist`.
- Massa bruta pesada do Painel Operador, mantendo apenas o modulo `dashboard-anp-radar` sem `node_modules`, `MODELOS`, builds e zips.
- Prototipos internos pesados do Twin, mantendo apenas `twin/index.html` e `twin/assets/a02` usados pela aplicacao.
- PDFs/TXTs da pasta de origem e arquivos temporarios de upload.
- `.env` e demais arquivos locais/sensiveis.