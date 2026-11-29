"""
services/ai_assistant.py
─────────────────────────────────────────────────────────────────────────────
Assistente IA multi-provider para o MPFM App.

Providers suportados
--------------------
- "azure"     → Microsoft Foundry (azure-ai-inference)
- "openai"    → OpenAI direto       (openai)
- "anthropic" → Anthropic Claude    (anthropic)
- "gemini"    → Google Gemini       (google-generativeai) — provider padrão/único habilitado na interface

Uso
---
from services.ai_assistant import ask_ai

# Usa o provider padrão definido em AI_DEFAULT_PROVIDER (.env)
resp = await ask_ai("Por que a vazão de gás está elevada neste MPFM?")
print(resp.content)

# Força um provider específico
resp = await ask_ai("Analise estes dados", provider="openai")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Literal, Optional

logger = logging.getLogger(__name__)

Provider = Literal["azure", "openai", "anthropic", "gemini"]

SYSTEM_MPFM = (
    "Você é o assistente interno do MPFM Manager, um especialista em sistemas MPFM "
    "(medidores multifásicos) para produção de petróleo e gás offshore, e também "
    "conhece profundamente a própria aplicação em que está embutido. Responda em "
    "português, com linguagem técnica, clara, humana e orientada à operação.\n\n"
    + "=== Mapa da aplicação (páginas e o que encontrar em cada uma) ===\n"
    + "Resumo do Mês: visão operacional do mês — produção acumulada, cobertura de dados por dia (calendário com indicadores verde/amarelo/vermelho), tabela diária Poço × Riser com %Desvio HC/Total e gráfico CEP de desvios.\n"
    + "Processar Arquivos: upload e parsing de TXTs MPFM e PDFs de Separador; diagnóstico mensal de lacunas (arquivos pendentes/faltantes) e automações de Base Única/PETEC.\n"
    + "Dados MPFM: tabela de dados processados dos medidores multifásicos (diário/horário), por banco e TAG.\n"
    + "Monitoramento MPFM: acompanhamento diário de medidores subsea × topside, CRUD de anotações operacionais, cards por par Poço/Riser com desvio diário de HC/Total e ícones de sequência fora do limite (🔶 5-7 dias, ⚠️ 8-9 dias, 🚨 10+ dias — gatilho do protocolo SGM-FM).\n"
    + "XML 042: emissão isolada de XML 042 por poço e por dia; cadastro de poços/tags subsea vinculado.\n"
    + "Relatórios Mensais: fechamento mensal executivo cruzando MPFM, XML, Separador e exceções.\n"
    + "Dados Separador: medições de produção do separador trifásico (óleo/gás/água).\n"
    + "Cards Diários: resumo diário em cards técnicos com edição manual e exportação em PDF.\n"
    + "Gráficos: visualização temporal de desvios e tendências entre pares de medidores.\n"
    + "Alarmes MPFM: upload, análise operacional e gestão de ocorrências de alarme do FCS320.\n"
    + "Prazos & Contadores: prazos regulatórios e internos (RANP 44, marcos ANP, D+180, calibrações), com indicadores de vencidos/15/30/60/+60 dias; inclui importador de planilha RANP44 e do Calendário Regulatório (HTML) — reimportar atualiza os itens já existentes em vez de duplicar.\n"
    + "Painel do Operador: catálogo de fontes, staging e exports ANP; checklist diário (Tank, Off Spec Tank, Balanço de Gás, MPFM x Fiscal-Óleo, Lab/API/BSW), limites/PAM e histórico de configuração CV (Parameters/Security).\n"
    + "Cadastro: configuração de bancos, TAGs, pares Poço×Riser e parâmetros do sistema.\n"
    + "Registros do SGM-FM: registros estruturados do Sistema de Gestão Multifásico, pré-preenchidos a partir da base principal.\n"
    + "Exportar: arquivos Excel gerados pela aplicação.\n"
    + "Reconciliação: validação PVT e balanço de massa MPFM × Separador, campanhas e fator K.\n"
    + "Fluxo Metodológico: fluxo visual com dados reais de reconciliação, PVT, separador e memorial de cálculo; fila rastreável de pendências/revisões que alimenta Prazos.\n"
    + "Twin MPFM: sinóptico operacional com os assets do gêmeo digital e dados reais do run de reconciliação.\n"
    + "Assistente IA (esta tela): chat técnico, análise de relatórios/anexos, notas técnicas e propostas de ação.\n\n"
    + "=== Como agir e limites operacionais ===\n"
    + "Você pode: consultar e cruzar qualquer dado das tabelas do banco SQLite da aplicação (medições, alarmes, prazos, reconciliação, Painel do Operador, cadastro etc.), gerar relatórios, tabelas comparativas, resumos e análises — sempre dentro do que existe nos dados carregados e na navegação da própria tela. Não invente valores; se faltar dado ou filtro, diga isso e sugira onde/como o usuário pode carregar ou verificar.\n"
    + "Você também pode EXECUTAR diretamente, através de ferramentas específicas (function calling), as seguintes escritas — sem precisar de aprovação humana prévia, pois cada uma já é restrita, tipada e gera log de auditoria automático em 'ai_write_audit_log' (antes/depois, argumentos e a conversa que originou): criar/atualizar prazos em Prazos & Contadores (create_or_update_deadline), criar/atualizar anotações diárias em Monitoramento MPFM (create_or_update_monitoring_annotation), alterar o status de um alarme já existente (update_alarm_status) e registrar uma ação corretiva/preventiva em um alarme (add_alarm_action). Use essas ferramentas somente quando o pedido do usuário deixar claro qual registro alterar/criar e com quais valores; nunca invente um ID ou dado que não foi informado ou encontrado antes.\n"
    + "Você NUNCA pode excluir nada — não existe, em nenhuma ferramenta, uma ação de exclusão. Qualquer outra escrita que não se encaixe nas ferramentas acima (ex.: mudar cadastro/configuração de bancos e TAGs, aprovar itens, mexer em arquivos/importações) deve virar proposta em 'ai_action_requests' e só é aplicada depois de aprovação humana explícita na tela do Assistente; uma aprovação vale somente para o item e escopo descritos nela.\n"
    + "Diagnóstico de problemas comuns: tela travada em 'Carregando…' → sugerir clicar em 'Consultar'/'Atualizar' na própria tela; dado do dia ausente → indicar 'Processar Arquivos → Diagnóstico mensal de lacunas'; prazo ou marco regulatório desatualizado → indicar reimportar o Calendário Regulatório ou a planilha RANP44 em 'Prazos & Contadores'; desvio HC/Total fora do limite recorrente → indicar 'Monitoramento MPFM' (ícones de sequência) e, se atingir 10+ dias, o protocolo SGM-FM; falha de importação de arquivo → indicar 'Processar Arquivos' e a rastreabilidade em processing_runs/files_imported/parsing_events_raw."
)

RESPONSE_FORMAT_INSTRUCTIONS = """
=== Formato esperado da resposta ao usuário ===
Use Markdown limpo e estruturado. Organize respostas longas com títulos e subtítulos hierárquicos (`##`, `###`) para que a interface gere índice automaticamente. Prefira parágrafos curtos, bem separados e escritos em tom natural, sem parecer robótico. Quando houver dados comparáveis, use tabelas Markdown. Quando houver sequência operacional, use listas numeradas. Quando houver alertas, riscos ou pendências, crie uma seção própria. Use negrito apenas para termos, valores e conclusões importantes. Não use HTML bruto.
""".strip()


@dataclass
class AIResponse:
    content: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    extra: dict = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────────────────
# Provider helpers
# ─────────────────────────────────────────────────────────────────────────────

def _call_azure(user: str, system: str, model: str, max_tokens: int, temperature: float,
                history: list[dict] | None = None, attachments: list[dict] | None = None) -> AIResponse:
    from openai import AzureOpenAI
    from app_config import AZURE_AI_API_KEY, AZURE_AI_MODEL, AZURE_AI_PROJECT_ENDPOINT

    key = AZURE_AI_API_KEY
    endpoint = AZURE_AI_PROJECT_ENDPOINT
    if not endpoint or not key:
        raise RuntimeError("Azure Foundry: preencha AZURE_AI_PROJECT_ENDPOINT e AZURE_AI_API_KEY no .env")

    base_url = endpoint.split("/api/projects")[0] if "/api/projects" in endpoint else endpoint
    client = AzureOpenAI(api_key=key, api_version="2024-12-01-preview", azure_endpoint=base_url)
    target = model or AZURE_AI_MODEL
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    for h in (history or []):
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user})

    resp = client.chat.completions.create(
        model=target, messages=messages, max_tokens=max_tokens, temperature=temperature,
    )
    usage = resp.usage
    return AIResponse(
        content=resp.choices[0].message.content or "",
        provider="azure", model=resp.model or target,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
    )


def _call_openai(user: str, system: str, model: str, max_tokens: int, temperature: float,
                 history: list[dict] | None = None, attachments: list[dict] | None = None) -> AIResponse:
    from openai import OpenAI
    from app_config import OPENAI_API_KEY, OPENAI_MODEL

    key = OPENAI_API_KEY
    if not key:
        raise RuntimeError("OpenAI: preencha OPENAI_API_KEY no .env")

    client = OpenAI(api_key=key)
    target = model or OPENAI_MODEL
    messages = [{"role": "system", "content": system}]
    for h in (history or []):
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user})

    resp = client.chat.completions.create(
        model=target, messages=messages, max_tokens=max_tokens, temperature=temperature,
    )
    usage = resp.usage
    return AIResponse(
        content=resp.choices[0].message.content or "",
        provider="openai", model=resp.model or target,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
    )


def _call_anthropic(user: str, system: str, model: str, max_tokens: int, temperature: float,
                    history: list[dict] | None = None, attachments: list[dict] | None = None) -> AIResponse:
    import anthropic
    from app_config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL

    key = ANTHROPIC_API_KEY
    if not key:
        raise RuntimeError("Anthropic: preencha ANTHROPIC_API_KEY no .env")

    client = anthropic.Anthropic(api_key=key)
    target = model or ANTHROPIC_MODEL
    messages = []
    for h in (history or []):
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user})

    resp = client.messages.create(
        model=target, max_tokens=max_tokens, temperature=temperature,
        system=system, messages=messages,
    )
    return AIResponse(
        content=resp.content[0].text if resp.content else "",
        provider="anthropic", model=resp.model or target,
        input_tokens=resp.usage.input_tokens,
        output_tokens=resp.usage.output_tokens,
    )


def _call_gemini(user: str, system: str, model: str, max_tokens: int, temperature: float,
                 history: list[dict] | None = None, attachments: list[dict] | None = None,
                 tools: list[dict] | None = None,
                 tool_executor: "Optional[Callable[[str, dict], dict]]" = None,
                 max_tool_rounds: int = 6) -> AIResponse:
    from google import genai
    from google.genai import errors
    from google.genai import types
    from app_config import GEMINI_API_KEY, GEMINI_MODEL

    key = GEMINI_API_KEY
    if not key:
        raise RuntimeError("Gemini: preencha GEMINI_API_KEY no .env")

    client = genai.Client(api_key=key)
    target = model or GEMINI_MODEL

    # Constrói histórico no formato Gemini
    contents = []
    for h in (history or []):
        role = "user" if h["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=h["content"])]))
    user_parts = [types.Part(text=user)]
    for item in (attachments or []):
        text = item.get("text")
        if text:
            label = item.get("name") or "anexo"
            user_parts.append(types.Part(text=f"\n\n=== Conteúdo extraído de {label} ===\n{text}"))
            continue
        data = item.get("data")
        mime_type = item.get("mime_type") or "application/octet-stream"
        if data:
            user_parts.append(types.Part.from_bytes(data=data, mime_type=mime_type))
    contents.append(types.Content(role="user", parts=user_parts))

    genai_tools = None
    if tools:
        genai_tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=t["name"],
                        description=t.get("description", ""),
                        parameters_json_schema=t.get("parameters", {}),
                    )
                    for t in tools
                ]
            )
        ]

    def _generate(target_model: str):
        return client.models.generate_content(
            model=target_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=max_tokens,
                temperature=temperature,
                tools=genai_tools,
            ),
        )

    try:
        resp = _generate(target)
    except (errors.ServerError, errors.ClientError) as exc:
        fallback = "gemini-flash-lite-latest"
        status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        if (status_code in {400, 404, 503, 504} or any(str(code) in str(exc) for code in (400, 404, 503, 504))) and target != fallback:
            logger.warning("Gemini model %s unavailable; retrying with %s", target, fallback)
            try:
                resp = _generate(fallback)
                target = fallback
            except (errors.ServerError, errors.ClientError) as retry_exc:
                raise RuntimeError(f"Gemini indisponível no momento: {retry_exc}") from retry_exc
        else:
            raise RuntimeError(f"Gemini indisponível no momento: {exc}") from exc

    tool_calls_made: list[dict] = []
    rounds = 0
    while getattr(resp, "function_calls", None) and tool_executor is not None and rounds < max_tool_rounds:
        rounds += 1
        # Preserva o turno do modelo (incluindo as chamadas de função) no histórico.
        contents.append(resp.candidates[0].content)
        response_parts = []
        for call in resp.function_calls:
            call_name = call.name
            call_args = dict(call.args or {})
            try:
                result = tool_executor(call_name, call_args)
                if not isinstance(result, dict):
                    result = {"result": result}
            except Exception as exc:  # nunca deixa uma ferramenta derrubar a conversa
                logger.exception("Falha ao executar ferramenta %s", call_name)
                result = {"error": str(exc)}
            tool_calls_made.append({"name": call_name, "args": call_args, "result": result})
            response_parts.append(types.Part.from_function_response(name=call_name, response=result))
        contents.append(types.Content(role="user", parts=response_parts))
        resp = _generate(target)

    usage = resp.usage_metadata
    return AIResponse(
        content=resp.text or "",
        provider="gemini", model=target,
        input_tokens=int((getattr(usage, "prompt_token_count", 0) if usage else 0) or 0),
        output_tokens=int((getattr(usage, "candidates_token_count", 0) if usage else 0) or 0),
        extra={"tool_calls": tool_calls_made} if tool_calls_made else {},
    )


_DISPATCH = {
    "azure": _call_azure,
    "openai": _call_openai,
    "anthropic": _call_anthropic,
    "gemini": _call_gemini,
}


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

async def ask_ai(
    user: str,
    system: str = SYSTEM_MPFM,
    provider: Optional[Provider] = None,
    model: Optional[str] = None,
    max_tokens: int = 1024,
    temperature: float = 0.3,
    history: list[dict] | None = None,
    attachments: list[dict] | None = None,
    tools: list[dict] | None = None,
    tool_executor: Optional[Callable[[str, dict], dict]] = None,
) -> AIResponse:
    """Envia uma pergunta ao provider configurado e retorna AIResponse.

    Parameters
    ----------
    user      : Pergunta ou texto do usuário.
    system    : Instrução de papel (system prompt).
    provider  : "azure" | "openai" | "anthropic" | "gemini".
    model     : Override do modelo.
    max_tokens: Limite de tokens na resposta.
    temperature: 0 = determinístico, 1 = criativo.
    history   : Lista de turnos anteriores [{role, content}, ...].
    tools         : Declarações de ferramentas (function calling); só tem efeito com provider="gemini".
    tool_executor : Callback (nome, args) -> dict que executa a ferramenta de fato.
    """
    import asyncio
    from app_config import AI_DEFAULT_PROVIDER

    target_provider: Provider = provider or AI_DEFAULT_PROVIDER  # type: ignore[assignment]
    fn = _DISPATCH.get(target_provider)
    if fn is None:
        raise ValueError(f"Provider desconhecido: '{target_provider}'. Use: {list(_DISPATCH)}")

    logger.debug("ask_ai → provider=%s | model=%s | history=%d | user=%.80s",
                 target_provider, model, len(history or []), user)

    loop = asyncio.get_event_loop()
    if target_provider == "gemini" and (tools or tool_executor):
        return await loop.run_in_executor(
            None,
            lambda: fn(
                user, system, model or "", max_tokens, temperature, history or [], attachments or [],
                tools, tool_executor,
            ),
        )
    return await loop.run_in_executor(
        None, lambda: fn(user, system, model or "", max_tokens, temperature, history or [], attachments or [])
    )


def ask_ai_sync(
    user: str,
    system: str = SYSTEM_MPFM,
    provider: Optional[Provider] = None,
    model: Optional[str] = None,
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> AIResponse:
    """Versão síncrona (para scripts e notebooks)."""
    import asyncio
    from app_config import AI_DEFAULT_PROVIDER

    target_provider: Provider = provider or AI_DEFAULT_PROVIDER  # type: ignore[assignment]
    fn = _DISPATCH.get(target_provider)
    if fn is None:
        raise ValueError(f"Provider desconhecido: '{target_provider}'")
    return fn(user, system, model or "", max_tokens, temperature)


def providers_status() -> dict[str, bool]:
    """Retorna quais providers estão configurados (chave presente)."""
    from app_config import GEMINI_API_KEY

    def _key_ok(v: str) -> bool:
        return bool(v and "COLE_" not in v)

    return {
        "gemini": _key_ok(GEMINI_API_KEY),
    }


def is_configured() -> bool:
    """True se pelo menos um provider está pronto."""
    return any(providers_status().values())

