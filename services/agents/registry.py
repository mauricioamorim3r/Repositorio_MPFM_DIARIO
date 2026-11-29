"""
services/agents/registry.py
─────────────────────────────────────────────────────────────────────────────
Registro estático de metadados de todos os agentes implementados. Fonte
única de verdade para a interface "Agentes IA" (GET /api/agents/registry) —
o texto de missão/pergunta reflete o que cada módulo realmente faz (não a
descrição aspiracional do guia original em docs/agents/).

Cada entrada:
- code: código do agente (ou "DASHREFRESH" para a rotina de suporte)
- name: nome curto
- layer: camada (A-F ou "Suporte")
- level: nível de autonomia (N1/N2/N3)
- question: pergunta que o agente responde
- mission: o que o agente realmente faz nesta implementação
- inputs: tabelas/arquivos/pastas que o agente lê
- module: caminho do arquivo Python
- config: lista de variáveis de ambiente que afetam este agente (nome +
  descrição + default); o valor efetivo atual é resolvido em runtime pela
  rota, não armazenado aqui.
"""

from __future__ import annotations

import os

AGENT_REGISTRY = [
    {
        "code": "A1", "name": "Vigia de Pastas e Arquivos", "layer": "A", "level": "N1",
        "question": "Chegou tudo que eu esperava hoje?",
        "mission": "Confere, por banco (B03/B05/B08/B10/B13/B15) e tipo (daily/hourly), se pelo menos 1 arquivo foi registrado em source_files_raw para o dia de referência (padrão: ontem).",
        "inputs": ["source_files_raw"],
        "module": "services/agents/a1_vigia_arquivos.py",
        "config": [],
    },
    {
        "code": "A2", "name": "Completude Horária/Diária", "layer": "A", "level": "N1",
        "question": "O dia fechou 24h x 6 bancos?",
        "mission": "Confirma que cada banco tem 24 horas distintas em measurements_curated (row_kind='hourly') para o dia de referência; aponta horas específicas faltando.",
        "inputs": ["measurements_curated"],
        "module": "services/agents/a2_completude.py",
        "config": [],
    },
    {
        "code": "A3", "name": "Qualidade de Parsing", "layer": "A", "level": "N1/N2",
        "question": "O parser extraiu certo nos últimos dias?",
        "mission": "Filtra validation_issues por tipos que indicam falha de extração (pdf_rule_validation_failed, txt_rule_validation_failed, duplicate_hourly) na janela recente (7 dias); expõe a versão atual do parser (PARSER_VERSION) para contexto.",
        "inputs": ["validation_issues", "mpfm_engine.PARSER_VERSION"],
        "module": "services/agents/a3_qualidade_parsing.py",
        "config": [],
    },
    {
        "code": "B1", "name": "Envelope de Medição", "layer": "B", "level": "N1",
        "question": "Algum poço/instrumento saiu da faixa calibrada?",
        "mission": "Vigia o status já calculado no bloco 'limitMonitors' do snapshot do Painel do Operador (dashboard-data.json) — não recalcula o envelope. Sinaliza quando o snapshot está desatualizado (>30 dias).",
        "inputs": ["Painel_Operador/dashboard-anp-radar/src/data/dashboard-data.json (limitMonitors)"],
        "module": "services/agents/b1_envelope_medicao.py",
        "config": [],
    },
    {
        "code": "B2", "name": "Critérios, CV e Incerteza", "layer": "B", "level": "N1",
        "question": "Mudou algum parâmetro do CV sem explicação?",
        "mission": "Compara snapshots consecutivos de painel_operador_cv_config_snapshots por (flow_computer, tag, parameter_name) para detectar mudança de valor; sinaliza quando o snapshot está parado (>30 dias).",
        "inputs": ["painel_operador_cv_config_snapshots"],
        "module": "services/agents/b2_cv_criterios.py",
        "config": [],
    },
    {
        "code": "B3", "name": "Calibração de Instrumentos", "layer": "B", "level": "N1",
        "question": "Algum instrumento está com calibração vencendo?",
        "mission": "Vigia o status já calculado no bloco 'calibrationControl' (overdue/expiry_soon) do mesmo snapshot do Painel do Operador usado por B1.",
        "inputs": ["Painel_Operador/dashboard-anp-radar/src/data/dashboard-data.json (calibrationControl)"],
        "module": "services/agents/b3_calibracao.py",
        "config": [],
    },
    {
        "code": "C1", "name": "XML 042 / Cadastro ANP", "layer": "C", "level": "N2",
        "question": "Todo poço elegível tem XML 042 tipo M do mês gerado?",
        "mission": "Reaproveita list_xml042_candidates (mesmo motor de /api/xml042/candidates) para achar poços produzindo sem cadastro ANP ('sem cadastro'); cria proposta de pendência (ai_action_requests) por poço, nunca cadastra sozinho.",
        "inputs": ["well_catalog_042", "measurements_curated", "xml042_documents"],
        "module": "services/agents/c1_xml042.py",
        "config": [],
    },
    {
        "code": "C2", "name": "Cartas e Ofícios ANP", "layer": "C", "level": "N1",
        "question": "Chegou alguma carta/ofício novo da ANP que ainda não foi triado?",
        "mission": "Lista arquivos/pastas em '02 Ofícios Recebidos MPFM' (OneDrive/SharePoint sincronizado), sinaliza itens recentes (30 dias) e itens cujo nome sugere alto risco regulatório (auto de infração, notificação, multa). Não lê conteúdo de PDF; não usa IA.",
        "inputs": ["Pasta OneDrive: 02 MULTIPHASE MANAGEMENT SYSTEM/1. Documentos ANP"],
        "module": "services/agents/c2_cartas_anp.py",
        "config": [
            {"name": "MPFM_CARTAS_ANP_RECEBIDOS_DIR", "desc": "Pasta de ofícios recebidos", "default": "(caminho OneDrive confirmado nesta sessão)"},
            {"name": "MPFM_CARTAS_ANP_ENVIADAS_DIR", "desc": "Pasta de cartas enviadas", "default": "(caminho OneDrive confirmado nesta sessão)"},
        ],
    },
    {
        "code": "C3", "name": "SGM-FM (Rotina/Logbook)", "layer": "C", "level": "N1",
        "question": "A rotina/logbook diária foi preenchida?",
        "mission": "Verifica se sgmfm_rotina_diaria e sgmfm_logbook têm registro para os últimos 7 dias. Usa severidade 'info' (não alarma) porque os dados sugerem baixa adoção da funcionalidade, não necessariamente um gap real.",
        "inputs": ["sgmfm_rotina_diaria", "sgmfm_logbook"],
        "module": "services/agents/c3_sgmfm.py",
        "config": [],
    },
    {
        "code": "C4", "name": "Relatórios Periódicos", "layer": "C", "level": "N2",
        "question": "O relatório mensal do mês fechado saiu completo e no prazo?",
        "mission": "Confere se o workbook MPFM_<MES>_<ANO>.xlsx do mês fechado anterior existe e tem cobertura MPFM completa (reaproveita build_monthly_report_payload); se completo, propõe revisão (ai_action_requests). Escopo: só relatório mensal, não semestral.",
        "inputs": ["data/outputs/MPFM_<mês>.xlsx", "services.monthly_reports"],
        "module": "services/agents/c4_relatorios_periodicos.py",
        "config": [],
    },
    {
        "code": "C5", "name": "Prazos e Cronograma Regulatório", "layer": "C", "level": "N1",
        "question": "O que vence essa semana e quem é o responsável?",
        "mission": "Lê deadline_items (mesma tabela de /api/deadlines), calcula status/dias restantes localmente, prioriza atrasados+urgentes (≤7 dias) por risco.",
        "inputs": ["deadline_items"],
        "module": "services/agents/c5_prazos.py",
        "config": [],
    },
    {
        "code": "D1", "name": "Reconciliação MPFM×Separador", "layer": "D", "level": "N1",
        "question": "O MPFM bate com o teste de poço?",
        "mission": "Para os 3 grupos oficiais (PE-04×RiserP5, PE-02×RiserP2, PW-104DA×RiserP4), verifica se há execução de reconciliação (recon_runs) e alinhamento SEP↔MPFM ativo (sep_alignments) na janela recente. Não calcula desvio — isso já existe em POST /api/recon/calcular.",
        "inputs": ["recon_runs", "sep_alignments"],
        "module": "services/agents/d1_reconciliacao.py",
        "config": [],
    },
    {
        "code": "D2", "name": "Balanço de Tanque e Gás", "layer": "D", "level": "N1",
        "question": "O balanço de massa fecha?",
        "mission": "Vigia o status já calculado (não recalcula delta_percent) em painel_operador_tank_balance, gas_balance e offspec_tank; sinaliza quando os dados estão parados (>30 dias).",
        "inputs": ["painel_operador_tank_balance", "painel_operador_gas_balance", "painel_operador_offspec_tank"],
        "module": "services/agents/d2_balanco_tanque_gas.py",
        "config": [],
    },
    {
        "code": "D3", "name": "Amostragem e Qualidade", "layer": "D", "level": "N1",
        "question": "As amostras foram coletadas e o status bate?",
        "mission": "Vigia o status já calculado em painel_operador_quality_lab_samples e a recência da última amostra. Não valida contra programação (não existe tabela de programação nesta base).",
        "inputs": ["painel_operador_quality_lab_samples"],
        "module": "services/agents/d3_amostragem_qualidade.py",
        "config": [],
    },
    {
        "code": "E1", "name": "Fila de Alarmes FCS/CV", "layer": "E", "level": "N1",
        "question": "Que alarme está aberto há mais tempo?",
        "mission": "Conta e prioriza alarmes abertos em alarm_records por severidade; gera 1 achado consolidado (nunca 1 por alarme) com os 10 críticos mais antigos no payload. Determinístico — não usa IA (diferente do endpoint reativo /api/ai/agent/alarms).",
        "inputs": ["alarm_records"],
        "module": "services/agents/e1_alarmes.py",
        "config": [],
    },
    {
        "code": "E2", "name": "Checklist Diário", "layer": "E", "level": "N1",
        "question": "O checklist do turno foi importado recentemente?",
        "mission": "Confere a data da última importação em painel_operador_daily_checklist_runs; sinaliza se está parada há mais de 14 dias.",
        "inputs": ["painel_operador_daily_checklist_runs"],
        "module": "services/agents/e2_checklist_diario.py",
        "config": [],
    },
    {
        "code": "F1", "name": "Auditor de Conformidade", "layer": "F", "level": "N1",
        "question": "Existe algum gap de regulação/ANP hoje?",
        "mission": "Consolida os achados abertos de A1, A2, B1, B3, C1, C2, C4, C5 (grupo regulatório) em um único achado de auditoria, ordenado por severidade. Nunca resolve um gap sozinho.",
        "inputs": ["methodology_flow_items (achados de outros agentes)"],
        "module": "services/agents/f1_auditor.py",
        "config": [],
    },
    {
        "code": "F2", "name": "Backup e Recuperação", "layer": "F", "level": "N3",
        "question": "Está seguro executar essa operação destrutiva?",
        "mission": "Confirma que existe um backup diário recente (data/backups/mpfm_daily_*.db, <30h); nunca dispara backup/restore sozinho — isso continua nas rotas /api/admin/backup-*/recovery/* já existentes.",
        "inputs": ["data/backups/mpfm_daily_*.db"],
        "module": "services/agents/f2_backup_recuperacao.py",
        "config": [],
    },
    {
        "code": "F3", "name": "Exportação e Distribuição", "layer": "F", "level": "N2",
        "question": "Os relatórios já estão prontos para quem precisa?",
        "mission": "Escopo reduzido: confirma que o lote XML 042 do mês corrente (xml042_lote_<mês>.zip) foi gerado. Não há mecanismo de distribuição (e-mail/upload) implementado.",
        "inputs": ["data/outputs/xml042_lote_<mês>.zip"],
        "module": "services/agents/f3_exportacao_distribuicao.py",
        "config": [],
    },
    {
        "code": "F0", "name": "Orquestrador / Digest Diário", "layer": "F", "level": "N1/N3",
        "question": "Qual o resumo do dia e o que precisa de mim agora?",
        "mission": "Roda por último no ciclo; consolida achados abertos de todos os 18 agentes A-E em um digest único, identifica achados abertos há 14+ dias como candidatos a escalar. Não dispara os outros agentes (isso é papel do agendador) nem resolve nada sozinho.",
        "inputs": ["methodology_flow_items (achados de todos os agentes)"],
        "module": "services/agents/f0_orquestrador.py",
        "config": [],
    },
    {
        "code": "DASHREFRESH", "name": "Regeneração do Snapshot (suporte)", "layer": "Suporte", "level": "N3",
        "question": "O snapshot que B1/B3 vigiam está atualizado?",
        "mission": "Roda build_dashboard_data.py como subprocesso com timeout de segurança; valida o JSON gerado e reverte automaticamente se corrompido. Agenda própria (padrão 24h), independente do ciclo principal — pode demorar minutos por depender de pasta OneDrive.",
        "inputs": ["Painel_Operador/dashboard-anp-radar/scripts/build_dashboard_data.py"],
        "module": "services/agents/dashboard_snapshot_refresh.py",
        "config": [
            {"name": "MPFM_DASHBOARD_REFRESH_ENABLED", "desc": "Liga/desliga esta rotina", "default": "false"},
            {"name": "MPFM_DASHBOARD_REFRESH_INTERVAL_HOURS", "desc": "Intervalo entre tentativas", "default": "24"},
            {"name": "MPFM_DASHBOARD_REFRESH_TIMEOUT_SECONDS", "desc": "Timeout de segurança do subprocesso", "default": "600"},
        ],
    },
]

GLOBAL_CONFIG = [
    {"name": "MPFM_AGENTS_ENABLED", "desc": "Liga/desliga o ciclo completo de agentes (A1..F0)", "default": "false"},
    {"name": "MPFM_AGENTS_INTERVAL_MINUTES", "desc": "Intervalo entre ciclos completos", "default": "60"},
]


def get_registry() -> list[dict]:
    """Retorna o registro com os valores efetivos atuais das variáveis de
    ambiente resolvidos em runtime (não armazenados estaticamente)."""
    out = []
    for entry in AGENT_REGISTRY:
        item = dict(entry)
        item["config"] = [
            {**cfg, "current": os.getenv(cfg["name"], "")}
            for cfg in entry["config"]
        ]
        out.append(item)
    return out


def get_global_config() -> list[dict]:
    return [{**cfg, "current": os.getenv(cfg["name"], "")} for cfg in GLOBAL_CONFIG]
