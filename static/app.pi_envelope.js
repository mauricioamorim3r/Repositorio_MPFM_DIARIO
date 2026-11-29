'use strict';

const PI_ENVELOPE_COLUMNS = [
  'Oil Rate m3/h', 'Oil Rate t/h', 'Gas Rate m3/h', 'Gas Rate t/h', 'Water Rate m3/h', 'Water Rate t/h',
  'WLR', 'WVF', 'GVF', 'GOR', 'Temperature', 'Pressure', 'Density Mixture', 'Density Gamma',
  'dP Inlet', 'dP Outlet', 'Velocity Mix', 'Velocity Liquid', 'Velocity Gas',
  'Water Conductivity', 'Water Conductivity Input',
  'Stream Status', 'PVT Error code', 'Subsea meter Status', 'Meter Status 1', 'Meter Status 2',
  'Process Data Warn.', 'Flow Calculation Warn.', 'PVT Warning',
  'Continuous Phase Oil', 'Continuous Phase Water', 'Calculation Mode Multiphase',
  'Calculation Mode Wet Gas', 'Calculation Mode Auto Switch', 'Live PVT',
  'Water Conductivity Input Mode', 'Water Density Input Mode',
];

let piEnvelopeRequestSequence = 0;

function piEnvelopeEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);
}

function piEnvelopeValue(value) {
  if (value == null || value === '') return '—';
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value.toLocaleString('pt-BR', { maximumFractionDigits: 4 });
  }
  return piEnvelopeEscape(value);
}

function piEnvelopeQualityClass(quality) {
  const normalized = String(quality || 'Unknown').toLowerCase();
  return ['good', 'uncertain', 'bad', 'error', 'unknown'].includes(normalized)
    ? normalized
    : 'unknown';
}

function piEnvelopeQualityBadge(quality) {
  const text = String(quality || 'Unknown');
  return `<span class="badge pi-envelope-quality pi-envelope-quality--${piEnvelopeQualityClass(text)}">${piEnvelopeEscape(text)}</span>`;
}

function piEnvelopeDailyHead(targetId, columns = PI_ENVELOPE_COLUMNS) {
  const head = document.getElementById(targetId);
  if (!head) return;
  head.innerHTML = `<tr><th>Dia</th><th>Medidor</th><th>Qualidade</th>${columns.map(name => `<th>${piEnvelopeEscape(name)}</th>`).join('')}</tr>`;
}

function piEnvelopeDailyRows(rows, columns = PI_ENVELOPE_COLUMNS) {
  if (!rows?.length) {
    return `<tr><td colspan="${columns.length + 3}" class="muted">Sem leituras PI para o recorte selecionado.</td></tr>`;
  }
  return rows.map(row => `
    <tr>
      <td class="mono">${fmtDate(row.day)}</td>
      <td>${tagChip(row.tag)}</td>
      <td>${piEnvelopeQualityBadge(row.quality)}</td>
      ${columns.map(name => {
        const cell = row.values?.[name];
        const title = cell ? `${name} · ${cell.quality || 'Unknown'}${cell.channel ? ` · ${cell.channel}` : ''}` : name;
        return `<td class="pi-envelope-value" title="${piEnvelopeEscape(title)}">${piEnvelopeValue(cell?.display_value)}</td>`;
      }).join('')}
    </tr>
  `).join('');
}

function piEnvelopeFillSelect(id, items, allLabel) {
  const select = document.getElementById(id);
  if (!select) return;
  const current = select.value;
  select.innerHTML = `<option value="">${piEnvelopeEscape(allLabel)}</option>` +
    (items || []).map(item => `<option value="${piEnvelopeEscape(item)}">${piEnvelopeEscape(item)}</option>`).join('');
  if (current && (items || []).includes(current)) select.value = current;
}

function renderPiEnvelopeSummaryCards(payload) {
  const host = document.getElementById('piEnvelopeSummary');
  if (!host) return;
  const qualities = payload.quality_counts || {};
  const cards = [
    ['Leituras', payload.total_readings || 0, 'variáveis persistidas'],
    ['Dias × medidor', payload.total_daily_rows || 0, 'linhas diárias'],
    ['Medidores', (payload.tags || []).length, 'MPFMs disponíveis'],
    ['Good', qualities.Good || 0, 'leituras com qualidade boa'],
    ['Bad / Error', Number(qualities.Bad || 0) + Number(qualities.Error || 0), 'requerem avaliação'],
  ];
  host.innerHTML = cards.map(([label, value, meta]) => `
    <div class="monitoring-summary-card">
      <div class="monitoring-summary-card__label">${piEnvelopeEscape(label)}</div>
      <div class="monitoring-summary-card__value pi-envelope-summary-card__value">${piEnvelopeEscape(value)}</div>
      <div class="monitoring-summary-card__meta">${piEnvelopeEscape(meta)}</div>
    </div>
  `).join('');
}

function renderPiEnvelopeDetailRows(readings) {
  const body = document.getElementById('piEnvelopeDetailRows');
  if (!body) return;
  body.innerHTML = (readings || []).map(row => `
    <tr>
      <td class="mono">${fmtDate(row.day)}</td>
      <td>${tagChip(row.tag)}</td>
      <td>${piEnvelopeEscape(row.variable)}</td>
      <td class="num">${piEnvelopeValue(row.display_value)}</td>
      <td>${piEnvelopeQualityBadge(row.quality)}</td>
      <td>${piEnvelopeEscape(row.channel || '—')}</td>
      <td>${piEnvelopeEscape(row.group || '—')}</td>
      <td><span class="pi-envelope-file" title="${piEnvelopeEscape(row.source_file)}">${piEnvelopeEscape(row.source_file || '—')}</span></td>
    </tr>
  `).join('') || '<tr><td colspan="8" class="muted">Sem leituras detalhadas.</td></tr>';
}

async function loadPiEnvelope(silent = false) {
  const requestSequence = ++piEnvelopeRequestSequence;
  if (!silent) setLoading('page-envelope', true);
  const status = document.getElementById('piEnvelopeStatus');
  try {
    const params = new URLSearchParams({
      month: document.getElementById('globalMonth')?.value || '',
      tag: document.getElementById('piEnvelopeTag')?.value || '',
      quality: document.getElementById('piEnvelopeQuality')?.value || '',
    });
    const payload = await j(`${API}/ops/pi-envelope?${params}`);
    if (requestSequence !== piEnvelopeRequestSequence) return;
    piEnvelopeFillSelect('piEnvelopeTag', payload.tags || [], 'Todos');
    renderPiEnvelopeSummaryCards(payload);
    const columns = payload.variables?.length ? payload.variables : PI_ENVELOPE_COLUMNS;
    piEnvelopeDailyHead('piEnvelopeDailyHead', columns);
    document.getElementById('piEnvelopeDailyRows').innerHTML = piEnvelopeDailyRows(payload.daily_rows || [], columns);
    renderPiEnvelopeDetailRows(payload.readings || []);
    if (status) {
      const range = payload.date_range?.from
        ? `${fmtDate(payload.date_range.from)} a ${fmtDate(payload.date_range.to)}`
        : 'sem período';
      status.textContent = `${payload.total_readings || 0} leitura(s) · ${range}.`;
    }
  } catch (error) {
    if (requestSequence === piEnvelopeRequestSequence && status) {
      status.textContent = `Falha ao carregar envelope PI: ${error.message || error}`;
    }
  } finally {
    if (requestSequence === piEnvelopeRequestSequence && !silent) {
      setLoading('page-envelope', false);
    }
  }
}

document.getElementById('btnLoadPiEnvelope').onclick = () => loadPiEnvelope();
