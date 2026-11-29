'use strict';

// Condições de contorno diárias por ponto de medição: relatório, exportação e
// coleta automática do PI Vision para uma janela de datas.
const BC_MAX_ROWS_ON_SCREEN = 400;
const BC_POLL_MS = 3000;
let bcPollTimer = null;
let bcActiveJobId = '';
let bcRequestSequence = 0;

function bcEl(id) { return document.getElementById(id); }

function bcIso(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function bcGetDay(id) {
  const input = bcEl(id);
  return input ? parseBrDateToIso(input.dataset.isoValue || input.value || '') : '';
}

function bcSetDay(id, iso) {
  const input = bcEl(id);
  if (!input) return;
  input.dataset.isoValue = iso;
  if (input.type === 'date') input.value = iso;
  refreshDateInputDisplay(document);
}

function bcSetStatus(text) {
  const host = bcEl('bcStatus');
  if (host) host.textContent = text;
}

async function bcErrorMessage(response) {
  const text = await response.text().catch(() => '');
  try {
    const parsed = JSON.parse(text);
    if (parsed?.detail) return typeof parsed.detail === 'string' ? parsed.detail : JSON.stringify(parsed.detail);
  } catch (_) { /* resposta não JSON */ }
  return text || `HTTP ${response.status}`;
}

function bcWindowOrWarn() {
  const dateFrom = bcGetDay('bcDateFrom');
  const dateTo = bcGetDay('bcDateTo');
  if (!dateFrom || !dateTo) {
    bcSetStatus('Informe a data inicial e a final no formato dd/mm/aaaa.');
    return null;
  }
  if (dateTo < dateFrom) {
    bcSetStatus('A data final não pode ser anterior à data inicial.');
    return null;
  }
  return { dateFrom, dateTo };
}

function bcApplyPreset(preset) {
  const today = new Date();
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1);
  let from = yesterday;
  let to = yesterday;
  if (preset === '7' || preset === '30') {
    from = new Date(yesterday.getFullYear(), yesterday.getMonth(), yesterday.getDate() - (Number(preset) - 1));
  } else if (preset === 'month') {
    from = new Date(today.getFullYear(), today.getMonth(), 1);
    to = today.getDate() === 1 ? today : yesterday;
  } else if (preset === 'prevmonth') {
    from = new Date(today.getFullYear(), today.getMonth() - 1, 1);
    to = new Date(today.getFullYear(), today.getMonth(), 0);
  }
  bcSetDay('bcDateFrom', bcIso(from));
  bcSetDay('bcDateTo', bcIso(to));
}

function bcQuery(extra = {}) {
  const span = bcWindowOrWarn();
  if (!span) return null;
  const params = new URLSearchParams({
    date_from: span.dateFrom,
    date_to: span.dateTo,
    tag: bcEl('bcPoint')?.value || '',
    ...extra,
  });
  return params;
}

function bcNumber(value, digits = 2) {
  if (value == null || value === '') return '—';
  return Number(value).toLocaleString('pt-BR', { maximumFractionDigits: digits });
}

function bcStatusBadge(status) {
  const css = status === 'CONFORME' ? 'ok' : status === 'FORA DA FAIXA' ? 'err' : 'warn';
  return `<span class="badge ${css}">${escapeHtml(status)}</span>`;
}

function bcRenderSummary(report) {
  const host = bcEl('bcSummary');
  if (!host) return;
  host.innerHTML = (report.summary || []).map(item => `
    <div class="monitoring-summary-card">
      <div class="monitoring-summary-card__label">${escapeHtml(item.label)}</div>
      <div class="monitoring-summary-card__value">${escapeHtml(item.days_out_of_range)} fora da faixa</div>
      <div class="monitoring-summary-card__meta">${escapeHtml(item.days_with_data)}/${escapeHtml(item.days)} dias com dado · ${escapeHtml(item.days_pi_collected)} com PI · P ${bcNumber(item.pressure_min, 1)}–${bcNumber(item.pressure_max, 1)} barg · T ${bcNumber(item.temperature_min, 1)}–${bcNumber(item.temperature_max, 1)} °C</div>
    </div>
  `).join('');
}

function bcRenderRows(report) {
  const body = bcEl('bcRows');
  if (!body) return;
  const rows = report.rows || [];
  if (!rows.length) {
    body.innerHTML = '<tr><td colspan="14" class="muted">Sem linhas para a janela.</td></tr>';
    return;
  }
  const shown = rows.slice(0, BC_MAX_ROWS_ON_SCREEN);
  body.innerHTML = shown.map(row => `
    <tr>
      <td class="mono">${fmtDate(row.day)}</td>
      <td>${tagChip(row.label)}</td>
      <td class="pi-envelope-value">${escapeHtml(row.hours_data)}/${escapeHtml(row.hours_producing)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pressure_min, 1)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pressure_avg, 1)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pressure_max, 1)}</td>
      <td class="pi-envelope-value">${bcNumber(row.temperature_avg, 1)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pi?.GVF, 2)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pi?.WLR, 3)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pi?.['Velocity Mix'], 1)}</td>
      <td class="pi-envelope-value">${bcNumber(row.pi?.['dP Inlet'], 1)}</td>
      <td class="pi-envelope-value">${bcNumber(row.flow_total_max_th, 1)}</td>
      <td>${row.pi_collected ? 'Sim' : 'Não'}</td>
      <td>${bcStatusBadge(row.status)}</td>
    </tr>
  `).join('');
  if (rows.length > shown.length) {
    body.insertAdjacentHTML('beforeend', `<tr><td colspan="14" class="muted">Exibindo ${shown.length} de ${rows.length} linhas; a exportação contém todas.</td></tr>`);
  }
}

async function bcLoadReport() {
  const params = bcQuery();
  if (!params) return;
  const sequence = ++bcRequestSequence;
  bcSetStatus('Gerando relatório...');
  try {
    const response = await fetch(`${API}/ops/boundary-conditions?${params}`);
    if (!response.ok) throw new Error(await bcErrorMessage(response));
    const report = await response.json();
    if (sequence !== bcRequestSequence) return;
    bcRenderSummary(report);
    bcRenderRows(report);
    const outside = (report.rows || []).filter(r => r.status === 'FORA DA FAIXA').length;
    bcSetStatus(`Relatório de ${fmtDate(report.date_from)} a ${fmtDate(report.date_to)}: ${report.rows.length} linha(s), ${outside} fora da faixa.`);
  } catch (error) {
    if (sequence === bcRequestSequence) bcSetStatus(`Falha ao gerar o relatório: ${error.message || error}`);
  }
}

function bcDownload(format) {
  const params = bcQuery({ format });
  if (!params) return;
  const link = document.createElement('a');
  link.href = `${API}/ops/boundary-conditions/export?${params}`;
  link.download = '';
  document.body.appendChild(link);
  link.click();
  link.remove();
  bcSetStatus(`Exportação ${format.toUpperCase()} solicitada.`);
}

const BC_DAY_STATUS = {
  pending: 'aguardando', running: 'coletando...', ok: 'coletado', partial: 'parcial',
  skipped: 'já coletado', error: 'falha', cancelled: 'cancelado',
};

function bcRenderJob(job) {
  const list = bcEl('bcJobDays');
  if (!list) return;
  list.innerHTML = (job?.days || []).map(item => `
    <li class="bc-job-day bc-job-day--${escapeHtml(item.status)}">
      <span class="mono">${fmtDate(item.day)}</span>
      <strong>${escapeHtml(BC_DAY_STATUS[item.status] || item.status)}</strong>
      ${item.message ? `<span class="muted">${escapeHtml(item.message)}</span>` : ''}
    </li>
  `).join('');
}

function bcSetBusy(busy) {
  ['btnBcCollect', 'btnBcRun', 'btnBcXlsx', 'btnBcCsv', 'bcDateFrom', 'bcDateTo', 'bcPoint', 'bcForce'].forEach(id => {
    const el = bcEl(id);
    if (el) el.disabled = busy;
  });
  const cancel = bcEl('btnBcCancel');
  if (cancel) cancel.disabled = !busy;
}

function bcStopPolling() {
  if (bcPollTimer) window.clearTimeout(bcPollTimer);
  bcPollTimer = null;
}

async function bcPollJob() {
  bcStopPolling();
  if (!bcActiveJobId) return;
  try {
    const response = await fetch(`${API}/ops/boundary-conditions/collect/${encodeURIComponent(bcActiveJobId)}`);
    if (!response.ok) throw new Error(await bcErrorMessage(response));
    const job = await response.json();
    bcRenderJob(job);
    if (job.status === 'running') {
      bcSetBusy(true);
      bcSetStatus(`Coletando PI Vision ${fmtDate(job.date_from)} a ${fmtDate(job.date_to)}: ${job.done}/${job.total} dia(s). Não inicie outra coleta.`);
      bcPollTimer = window.setTimeout(bcPollJob, BC_POLL_MS);
      return;
    }
    bcSetBusy(false);
    bcActiveJobId = '';
    const count = status => (job.days || []).filter(d => d.status === status).length;
    bcSetStatus(
      `Coleta ${job.status === 'cancelled' ? 'cancelada' : 'concluída'}: ${count('ok')} coletado(s), ${count('partial')} parcial(is), ` +
      `${count('skipped')} já coletado(s), ${count('error')} com falha${job.error ? `; erro: ${job.error}` : ''}. Atualizando relatório...`
    );
    await bcLoadReport();
  } catch (error) {
    bcSetBusy(false);
    bcActiveJobId = '';
    bcSetStatus(`Falha ao acompanhar a coleta: ${error.message || error}`);
  }
}

async function bcStartCollection() {
  const span = bcWindowOrWarn();
  if (!span) return;
  bcSetBusy(true);
  bcSetStatus(`Iniciando a coleta do PI Vision de ${fmtDate(span.dateFrom)} a ${fmtDate(span.dateTo)}...`);
  try {
    const response = await fetch(`${API}/ops/boundary-conditions/collect`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        date_from: span.dateFrom,
        date_to: span.dateTo,
        force: !!bcEl('bcForce')?.checked,
      }),
    });
    if (!response.ok) throw new Error(await bcErrorMessage(response));
    const job = await response.json();
    bcActiveJobId = job.id;
    bcRenderJob(job);
    bcPollTimer = window.setTimeout(bcPollJob, 1000);
  } catch (error) {
    bcSetBusy(false);
    bcSetStatus(`Não foi possível iniciar a coleta: ${error.message || error}`);
  }
}

async function bcCancelCollection() {
  if (!bcActiveJobId) return;
  const cancel = bcEl('btnBcCancel');
  if (cancel) cancel.disabled = true;
  try {
    const response = await fetch(`${API}/ops/boundary-conditions/collect/${encodeURIComponent(bcActiveJobId)}/cancel`, { method: 'POST' });
    if (!response.ok) throw new Error(await bcErrorMessage(response));
    bcSetStatus('Cancelamento solicitado: o dia em coleta termina e os demais não serão coletados.');
  } catch (error) {
    bcSetStatus(`Falha ao cancelar: ${error.message || error}`);
  }
}

async function bcInit() {
  bcEl('btnBcRun').onclick = bcLoadReport;
  bcEl('btnBcXlsx').onclick = () => bcDownload('xlsx');
  bcEl('btnBcCsv').onclick = () => bcDownload('csv');
  bcEl('btnBcCollect').onclick = bcStartCollection;
  bcEl('btnBcCancel').onclick = bcCancelCollection;
  document.querySelectorAll('[data-bc-preset]').forEach(button => {
    button.onclick = () => bcApplyPreset(button.dataset.bcPreset);
  });

  try {
    const meta = await j(`${API}/ops/boundary-conditions/points`);
    const select = bcEl('bcPoint');
    select.innerHTML = '<option value="">Todos os pontos</option>' +
      (meta.points || []).map(p => `<option value="${escapeHtml(p.tag)}">${escapeHtml(p.label)}</option>`).join('');
  } catch (error) {
    bcSetStatus(`Falha ao carregar os pontos de medição: ${error.message || error}`);
  }
  if (!bcGetDay('bcDateFrom') || !bcGetDay('bcDateTo')) bcApplyPreset('7');

  // Retoma o acompanhamento se uma coleta já estiver em andamento (ex.: página recarregada).
  try {
    const latestResponse = await fetch(`${API}/ops/boundary-conditions/collect`);
    const latest = latestResponse.ok ? await latestResponse.json() : {};
    if (latest.job?.status === 'running') {
      bcActiveJobId = latest.job.id;
      bcSetDay('bcDateFrom', latest.job.date_from);
      bcSetDay('bcDateTo', latest.job.date_to);
      bcSetBusy(true);
      bcPollJob();
    }
  } catch (_) { /* sem coleta anterior */ }
}

bcInit();
