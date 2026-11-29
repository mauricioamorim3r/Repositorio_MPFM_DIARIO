'use strict';
/* app.agentes.js — página "Agentes IA": visão geral em grade + perfil detalhado por agente. */

const agentesState = {
  agents: [],
  globalConfig: [],
  schedulerEnabled: false,
  selectedCode: null,
  findingsStatus: 'aberto',
  actionsStatus: 'pending',
};

function agEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
}

function agFmtDate(value) {
  if (!value) return '—';
  try {
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return agEscape(value);
    return d.toLocaleString('pt-BR');
  } catch { return agEscape(value); }
}

function agSeverityBadgeClass(sev) {
  if (sev === 'error') return 'err';
  if (sev === 'warn') return 'warn';
  return 'ok';
}

function agLayerLabel(layer) {
  const map = {
    A: 'Ingestão', B: 'Medição/Envelope', C: 'Regulatório', D: 'Reconciliação/Balanço',
    E: 'Operação', F: 'Governança', 'Suporte': 'Suporte',
  };
  return map[layer] || layer;
}

async function loadAgentesPage() {
  const gridEl = document.getElementById('agentesGrid');
  const summaryEl = document.getElementById('agentesGridSummary');
  const schedEl = document.getElementById('agentesSchedulerStatus');
  if (gridEl) gridEl.innerHTML = '<div class="agentes-empty">Carregando agentes…</div>';

  try {
    const [overview, registry] = await Promise.all([
      j('/api/agents/overview'),
      j('/api/agents/registry'),
    ]);
    agentesState.agents = overview.agents || [];
    agentesState.schedulerEnabled = !!overview.scheduler_enabled;
    agentesState.globalConfig = registry.global_config || [];

    if (schedEl) {
      const cfgLine = agentesState.globalConfig.map((c) => `${agEscape(c.name)}=${agEscape(c.current || c.default)}`).join(' · ');
      schedEl.innerHTML = agentesState.schedulerEnabled
        ? `🟢 Ligado — ${cfgLine}`
        : `⚪ Desligado — ${cfgLine || 'MPFM_AGENTS_ENABLED não definido'}`;
    }

    renderAgentesGrid();

    const totalOpen = agentesState.agents.reduce((acc, a) => acc + (a.open_findings || 0), 0);
    if (summaryEl) summaryEl.textContent = `${agentesState.agents.length} agentes · ${totalOpen} achado(s) aberto(s)`;

    if (agentesState.selectedCode) {
      const still = agentesState.agents.find((a) => a.code === agentesState.selectedCode);
      if (still) selectAgentesAgent(agentesState.selectedCode, false);
    }
  } catch (err) {
    if (gridEl) gridEl.innerHTML = `<div class="agentes-empty">Erro ao carregar agentes: ${agEscape(err.message)}</div>`;
  }
}

function renderAgentesGrid() {
  const gridEl = document.getElementById('agentesGrid');
  if (!gridEl) return;
  if (!agentesState.agents.length) {
    gridEl.innerHTML = '<div class="agentes-empty">Nenhum agente registrado.</div>';
    return;
  }

  // Agrupa por camada, preservando a ordem em que já vêm do registro (A..F, Suporte).
  const groups = [];
  const groupIndex = new Map();
  agentesState.agents.forEach((a) => {
    if (!groupIndex.has(a.layer)) {
      groupIndex.set(a.layer, groups.length);
      groups.push({ layer: a.layer, agents: [] });
    }
    groups[groupIndex.get(a.layer)].agents.push(a);
  });

  gridEl.innerHTML = groups.map((g) => `
    <div class="agentes-layer-group">
      <div class="agentes-layer-head">
        <span class="agentes-layer-title">${agEscape(agLayerLabel(g.layer))} (${agEscape(g.layer)})</span>
        <span class="agentes-layer-actions">
          <button class="btn secondary sm" type="button" data-layer-pause="${agEscape(g.layer)}">⏸ Pausar camada</button>
          <button class="btn secondary sm" type="button" data-layer-resume="${agEscape(g.layer)}">▶ Retomar camada</button>
        </span>
      </div>
      <div class="agentes-grid">
        ${g.agents.map(renderAgentesCardHtml).join('')}
      </div>
    </div>
  `).join('');

  gridEl.querySelectorAll('.agentes-card').forEach((card) => {
    card.onclick = (ev) => {
      if (ev.target.closest('[data-pause-toggle]')) return;
      selectAgentesAgent(card.dataset.code, true);
    };
  });
  gridEl.querySelectorAll('[data-pause-toggle]').forEach((btn) => {
    btn.onclick = (ev) => {
      ev.stopPropagation();
      const code = btn.dataset.pauseToggle;
      const enable = btn.dataset.action === 'resume';
      toggleAgentesPause(code, enable);
    };
  });
  gridEl.querySelectorAll('[data-layer-pause]').forEach((btn) => {
    btn.onclick = () => bulkToggleAgentes({ layer: btn.dataset.layerPause }, false);
  });
  gridEl.querySelectorAll('[data-layer-resume]').forEach((btn) => {
    btn.onclick = () => bulkToggleAgentes({ layer: btn.dataset.layerResume }, true);
  });
}

function renderAgentesCardHtml(a) {
  const sev = a.severity_breakdown || {};
  const sevBadges = ['error', 'warn', 'info']
    .filter((k) => (sev[k] || 0) > 0)
    .map((k) => `<span class="badge ${agSeverityBadgeClass(k)}">${sev[k]} ${k}</span>`)
    .join(' ');
  let runBadge;
  if (a.last_skipped) runBadge = '<span class="badge">pulado (pausado)</span>';
  else if (a.last_run) runBadge = a.last_ok ? `<span class="badge ok" title="${agEscape(agFmtDate(a.last_run))}">ok</span>` : `<span class="badge err" title="${agEscape(a.last_error || '')}">falhou</span>`;
  else runBadge = '<span class="badge">nunca rodou</span>';
  const pendingBadge = a.pending_proposals ? `<span class="badge adjusted">${a.pending_proposals} proposta(s)</span>` : '';
  const selected = a.code === agentesState.selectedCode ? ' selected' : '';
  const paused = a.enabled === false;
  const pauseBtn = paused
    ? `<button class="agentes-pause-btn resume" type="button" data-pause-toggle="${agEscape(a.code)}" data-action="resume" title="Retomar ${agEscape(a.code)} no ciclo automático">▶</button>`
    : `<button class="agentes-pause-btn" type="button" data-pause-toggle="${agEscape(a.code)}" data-action="pause" title="Pausar ${agEscape(a.code)} no ciclo automático">⏸</button>`;
  return `
    <div class="agentes-card${selected}${paused ? ' paused' : ''}" data-code="${agEscape(a.code)}">
      <div class="agentes-card__head">
        <span class="agentes-card__code">${agEscape(a.code)}</span>
        <span class="agentes-card__headright">${runBadge}${pauseBtn}</span>
      </div>
      <div class="agentes-card__name">${agEscape(a.name)}${paused ? ' <span class="badge warn">pausado</span>' : ''}</div>
      <div class="agentes-card__meta">
        <span class="badge">${agEscape(a.level)}</span>
      </div>
      <div class="agentes-card__stats">
        <div><b>${a.open_findings || 0}</b> aberto(s)</div>
        <div>${sevBadges}</div>
      </div>
      ${pendingBadge}
    </div>`;
}

async function toggleAgentesPause(code, enable) {
  try {
    await j(`/api/agents/${encodeURIComponent(code)}/${enable ? 'resume' : 'pause'}`, { method: 'POST' });
    invalidateApiCache();
    await loadAgentesPage();
  } catch (err) {
    alert(`Falha ao ${enable ? 'retomar' : 'pausar'} ${code}: ${err.message}`);
  }
}

async function bulkToggleAgentes(opts, enable) {
  const label = opts.layer ? `a camada ${opts.layer}` : (opts.codes ? `${opts.codes.length} agente(s)` : 'TODOS os agentes');
  if (!confirm(`${enable ? 'Retomar' : 'Pausar'} ${label}?`)) return;
  try {
    await j(`/api/agents/bulk-${enable ? 'resume' : 'pause'}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(opts),
    });
    invalidateApiCache();
    await loadAgentesPage();
  } catch (err) {
    alert(`Falha ao ${enable ? 'retomar' : 'pausar'} em lote: ${err.message}`);
  }
}

function selectAgentesAgent(code, scrollIntoView) {
  agentesState.selectedCode = code;
  renderAgentesGrid();
  const detailCard = document.getElementById('agentesDetailCard');
  const agent = agentesState.agents.find((a) => a.code === code);
  if (!agent || !detailCard) return;
  detailCard.style.display = '';
  document.getElementById('agentesDetailTitle').textContent = `${agent.code} — ${agent.name}`;
  document.getElementById('agentesDetailSubtitle').textContent = agent.question || '';

  renderAgentesTabVisao(agent);
  renderAgentesTabConfig(agent);
  loadAgentesFindings(agent.code);
  loadAgentesActions(agent.code);

  document.getElementById('btnAgentesRunNow').onclick = () => runAgentesAgentNow(agent.code);
  const pauseBtn = document.getElementById('btnAgentesPauseToggle');
  if (pauseBtn) {
    const paused = agent.enabled === false;
    pauseBtn.textContent = paused ? '▶ Retomar' : '⏸ Pausar';
    pauseBtn.onclick = () => toggleAgentesPause(agent.code, paused);
  }

  if (scrollIntoView) detailCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function renderAgentesTabVisao(agent) {
  const el = document.getElementById('agentesTab-visao');
  if (!el) return;
  const inputs = (agent.inputs || []).map((i) => `<li>${agEscape(i)}</li>`).join('');
  el.innerHTML = `
    <dl class="agentes-kv">
      <dt>Camada</dt><dd>${agEscape(agLayerLabel(agent.layer))} (${agEscape(agent.layer)})</dd>
      <dt>Nível de autonomia</dt><dd>${agEscape(agent.level)}</dd>
      <dt>Pergunta que responde</dt><dd>${agEscape(agent.question)}</dd>
      <dt>Missão (o que faz de fato)</dt><dd>${agEscape(agent.mission)}</dd>
      <dt>Arquivo</dt><dd><code>${agEscape(agent.module)}</code></dd>
      <dt>Última execução</dt><dd>${agFmtDate(agent.last_run)} ${agent.last_run ? (agent.last_ok ? '✅' : `❌ ${agEscape(agent.last_error || '')}`) : ''}</dd>
    </dl>
    <div class="muted fs12">Dados de entrada:</div>
    <ul class="agentes-inputs-list">${inputs || '<li>—</li>'}</ul>
  `;
}

function renderAgentesTabConfig(agent) {
  const el = document.getElementById('agentesTab-config');
  if (!el) return;
  const rows = (agent.config || []).map((c) => `
    <div class="agentes-config-row">
      <div><code>${agEscape(c.name)}</code><div class="muted fs11">${agEscape(c.desc)}</div></div>
      <div>atual: <code>${agEscape(c.current || '(vazio, usando padrão)')}</code><div class="muted fs11">padrão: ${agEscape(c.default)}</div></div>
    </div>`).join('');
  el.innerHTML = rows
    ? rows
    : '<div class="agentes-empty">Este agente não tem variável de ambiente própria — usa apenas a configuração global do ciclo (topo da página).</div>';
}

async function loadAgentesFindings(code) {
  const el = document.getElementById('agentesTab-achados');
  if (!el) return;
  el.innerHTML = `
    <div class="row row--8 mb14">
      <select class="input" id="agentesFindingsStatusSel" style="max-width:180px">
        <option value="aberto">Abertos</option>
        <option value="resolvido">Resolvidos</option>
        <option value="all">Todos</option>
      </select>
    </div>
    <div class="tablewrap"><table class="table"><thead><tr><th>Severidade</th><th>Título</th><th>Resumo</th><th>Atualizado</th></tr></thead><tbody id="agentesFindingsRows"><tr><td colspan="4">Carregando…</td></tr></tbody></table></div>
  `;
  const sel = document.getElementById('agentesFindingsStatusSel');
  sel.value = agentesState.findingsStatus;
  sel.onchange = () => { agentesState.findingsStatus = sel.value; renderAgentesFindingsRows(code); };
  await renderAgentesFindingsRows(code);
}

async function renderAgentesFindingsRows(code) {
  const rowsEl = document.getElementById('agentesFindingsRows');
  if (!rowsEl) return;
  rowsEl.innerHTML = '<tr><td colspan="4">Carregando…</td></tr>';
  try {
    const data = await j(`/api/agents/findings?agent_code=${encodeURIComponent(code)}&status=${encodeURIComponent(agentesState.findingsStatus)}&limit=100`, { cache: 'no-store' });
    const items = data.items || [];
    if (!items.length) {
      rowsEl.innerHTML = '<tr><td colspan="4">Nenhum achado nesta condição.</td></tr>';
      return;
    }
    rowsEl.innerHTML = items.map((it) => {
      const sev = (it.payload || {}).severity || 'info';
      return `<tr>
        <td><span class="badge ${agSeverityBadgeClass(sev)}">${agEscape(sev)}</span></td>
        <td>${agEscape(it.title)}</td>
        <td class="muted fs12">${agEscape(it.summary)}</td>
        <td>${agFmtDate(it.updated_at)}</td>
      </tr>`;
    }).join('');
  } catch (err) {
    rowsEl.innerHTML = `<tr><td colspan="4">Erro: ${agEscape(err.message)}</td></tr>`;
  }
}

async function loadAgentesActions(code) {
  const el = document.getElementById('agentesTab-acoes');
  if (!el) return;
  el.innerHTML = `
    <div class="row row--8 mb14">
      <select class="input" id="agentesActionsStatusSel" style="max-width:180px">
        <option value="pending">Pendentes</option>
        <option value="approved">Aprovadas</option>
        <option value="archived">Arquivadas</option>
        <option value="all">Todas</option>
      </select>
    </div>
    <div class="tablewrap"><table class="table"><thead><tr><th>Título</th><th>Resumo</th><th>Status</th><th>Criada</th><th>Ações</th></tr></thead><tbody id="agentesActionsRows"><tr><td colspan="5">Carregando…</td></tr></tbody></table></div>
    <div class="muted fs11 mt6">Propostas N2: o agente sugere, mas nunca aprova sozinho. Aprovar registra a proposta na trilha metodológica.</div>
  `;
  const sel = document.getElementById('agentesActionsStatusSel');
  sel.value = agentesState.actionsStatus;
  sel.onchange = () => { agentesState.actionsStatus = sel.value; renderAgentesActionsRows(code); };
  await renderAgentesActionsRows(code);
}

async function renderAgentesActionsRows(code) {
  const rowsEl = document.getElementById('agentesActionsRows');
  if (!rowsEl) return;
  rowsEl.innerHTML = '<tr><td colspan="5">Carregando…</td></tr>';
  try {
    const data = await j(`/api/agents/actions?agent_code=${encodeURIComponent(code)}&status=${encodeURIComponent(agentesState.actionsStatus)}&limit=100`, { cache: 'no-store' });
    const items = data.items || [];
    if (!items.length) {
      rowsEl.innerHTML = '<tr><td colspan="5">Nenhuma proposta nesta condição.</td></tr>';
      return;
    }
    rowsEl.innerHTML = items.map((it) => {
      const actions = it.status === 'pending'
        ? `<button class="btn sm" data-approve="${it.id}">Aprovar</button> <button class="btn secondary sm" data-archive="${it.id}">Arquivar</button>`
        : '—';
      return `<tr>
        <td>${agEscape(it.title)}</td>
        <td class="muted fs12">${agEscape(it.summary)}</td>
        <td><span class="badge">${agEscape(it.status)}</span></td>
        <td>${agFmtDate(it.created_at)}</td>
        <td>${actions}</td>
      </tr>`;
    }).join('');
    rowsEl.querySelectorAll('[data-approve]').forEach((btn) => {
      btn.onclick = async () => {
        btn.disabled = true;
        try {
          await j(`/api/ai/actions/${btn.dataset.approve}/approve`, { method: 'POST' });
          invalidateApiCache();
          await renderAgentesActionsRows(code);
          await loadAgentesPage();
        } catch (err) { alert(`Falha ao aprovar: ${err.message}`); btn.disabled = false; }
      };
    });
    rowsEl.querySelectorAll('[data-archive]').forEach((btn) => {
      btn.onclick = async () => {
        btn.disabled = true;
        try {
          await j(`/api/ai/actions/${btn.dataset.archive}/archive`, { method: 'POST' });
          invalidateApiCache();
          await renderAgentesActionsRows(code);
        } catch (err) { alert(`Falha ao arquivar: ${err.message}`); btn.disabled = false; }
      };
    });
  } catch (err) {
    rowsEl.innerHTML = `<tr><td colspan="5">Erro: ${agEscape(err.message)}</td></tr>`;
  }
}

async function runAgentesAgentNow(code) {
  const btn = document.getElementById('btnAgentesRunNow');
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Rodando…'; }
  try {
    await j(`/api/agents/${encodeURIComponent(code)}/run-now`, { method: 'POST' });
    invalidateApiCache();
    await loadAgentesPage();
    if (agentesState.selectedCode === code) selectAgentesAgent(code, false);
  } catch (err) {
    alert(`Falha ao executar ${code}: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '▶ Rodar agora'; }
  }
}

document.addEventListener('click', (ev) => {
  const tabBtn = ev.target.closest('.agentes-tab');
  if (tabBtn) {
    document.querySelectorAll('.agentes-tab').forEach((b) => b.classList.toggle('active', b === tabBtn));
    document.querySelectorAll('.agentes-tabpane').forEach((p) => p.classList.toggle('active', p.id === `agentesTab-${tabBtn.dataset.tab}`));
  }
});

// Script é carregado sob demanda (após o DOM já existir) — não depende de
// DOMContentLoaded, que já teria disparado antes deste arquivo ser injetado.
(function wireAgentesStaticButtons() {
  const refreshBtn = document.getElementById('btnAgentesRefresh');
  if (refreshBtn) refreshBtn.onclick = () => { invalidateApiCache(); loadAgentesPage(); };
  const closeBtn = document.getElementById('btnAgentesCloseDetail');
  if (closeBtn) closeBtn.onclick = () => {
    agentesState.selectedCode = null;
    document.getElementById('agentesDetailCard').style.display = 'none';
    renderAgentesGrid();
  };
  const pauseAllBtn = document.getElementById('btnAgentesPauseAll');
  if (pauseAllBtn) pauseAllBtn.onclick = () => bulkToggleAgentes({}, false);
  const resumeAllBtn = document.getElementById('btnAgentesResumeAll');
  if (resumeAllBtn) resumeAllBtn.onclick = () => bulkToggleAgentes({}, true);
})();
