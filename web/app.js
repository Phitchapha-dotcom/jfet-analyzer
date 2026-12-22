/* Lab 06 - FET Bias & Q-Point Analyzer front-end controller */
(function () {
  'use strict';

  const $ = (selector) => document.querySelector(selector);

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[ch]));
  }

  function fmt(value, digits) {
    const d = digits === undefined ? 3 : digits;
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
    const n = Number(value);
    const rounded = Math.abs(n) < 0.5 * Math.pow(10, -d) ? 0 : Number(n.toFixed(d));
    return rounded.toFixed(d);
  }

  function fmtTrim(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return '?';
    const r = Math.abs(n) < 5e-4 ? 0 : Number(n.toFixed(3));
    return String(r);
  }

  function prettyEq(value) {
    return String(value)
      .replace(/\^2/g, '²')
      .replace(/\*/g, '·')
      .replace(/<=/g, '≤')
      .replace(/>=/g, '≥')
      .replace(/\s-\s/g, ' − ');
  }

  const DEVICE_TABS = [
    { id: 'jfet', label: 'JFET', sub: 'Shockley' },
    { id: 'dmosfet', label: 'd-MOSFET', sub: 'Shockley' },
    { id: 'emosfet', label: 'e-MOSFET', sub: 'Square-law' },
  ];

  const BIAS_TABS = [
    { id: 'fixed', label: 'Fixed', sub: 'VGS = VG' },
    { id: 'self', label: 'Self-Bias', sub: 'VGS = −ID·RS' },
    { id: 'divider', label: 'Divider', sub: 'VG & RS' },
    { id: 'feedback', label: 'Feedback', sub: 'Drain → Gate' },
  ];

  const BIAS_SHORT = {
    fixed: 'Fixed',
    self: 'Self-Bias',
    divider: 'Divider',
    feedback: 'Feedback',
  };

  const PARAM_META = {
    vdd: { symbol: 'VDD', name: 'Supply voltage', unit: 'V', step: 0.5, help: 'DC supply rail; enters VDD and the drain load line.' },
    rd: { symbol: 'RD', name: 'Drain resistor', unit: 'kΩ', step: 0.1, help: 'VD = VDD − ID·RD; sets the load-line slope.' },
    rs: { symbol: 'RS', name: 'Source resistor', unit: 'kΩ', step: 0.1, help: 'VS = ID·RS; sets the slope of the bias line (VGS = VG − ID·RS).' },
    rg: { symbol: 'RG', name: 'Gate resistor', unit: 'kΩ', step: 50, help: 'Ideal DC: IG ≈ 0 → no voltage drop; RG does NOT change the Q-point.' },
    r1: { symbol: 'R1', name: 'Divider resistor (upper)', unit: 'kΩ', step: 10, help: 'VG = VDD·R2/(R1 + R2).' },
    r2: { symbol: 'R2', name: 'Divider resistor (lower)', unit: 'kΩ', step: 10, help: 'VG = VDD·R2/(R1 + R2).' },
    vg: { symbol: 'VG', name: 'Gate bias voltage', unit: 'V', step: 0.1, help: 'Fixed bias: VGS = VG (referenced to ground).' },
    idss: { symbol: 'IDSS', name: 'Saturation current', unit: 'mA', step: 0.5, help: 'Shockley: ID = IDSS(1 − VGS/VP)².' },
    vp: { symbol: 'VP', name: 'Pinch-off voltage', unit: 'V', step: 0.2, help: 'VP = VGS(off) < 0 V; cutoff when VGS ≤ VP.' },
    vt: { symbol: 'VT', name: 'Threshold voltage', unit: 'V', step: 0.1, help: 'Conduction starts when VGS > VT.' },
    k: { symbol: 'K', name: 'Conduction parameter', unit: 'mA/V²', step: 0.1, help: 'ID = K(VGS − VT)².' },
  };

  const MODEL_LIMITS = {
    jfet: 'Model limit: VP ≤ VGS ≤ 0 V only. VGS > 0 V forward-biases the gate and is rejected; VGS ≤ VP is Cutoff.',
    dmosfet: 'Model limit: VGS ≥ VP, including VGS = 0 and positive VGS (enhancement mode). VGS ≤ VP is Cutoff.',
    emosfet: 'Model limit: square-law conducts only for VGS > VT; VGS ≤ VT is Cutoff. Saturation check: VDS ≥ VGS − VT.',
  };

  const SCOPE_NOTES = {
    jfet: 'N-channel JFET: Shockley model only for VP ≤ VGS ≤ 0 V. VGS > 0 V is rejected as outside the model; VDS < VGS − VP is flagged WARNING and not confirmed as a valid Q-point. Cutoff (VGS ≤ VP) is reported as ID = 0 mA.',
    dmosfet: 'N-channel d-MOSFET: Shockley model for VGS ≥ VP, including VGS = 0 and positive VGS (enhancement mode). VGS ≤ VP is Cutoff; VDS < VGS − VP is flagged WARNING rather than confirmed.',
    emosfet: 'N-channel e-MOSFET: threshold square-law only for VGS > VT; VGS ≤ VT is Cutoff. VDS < VGS − VT is flagged WARNING (the triode region is not modelled). No Shockley equation is used for e-MOSFET.',
  };

  const state = {
    cases: [],
    devices: {},
    biases: {},
    caseMap: new Map(),
    caseByCombo: new Map(),
    device: 'jfet',
    bias: 'self',
    presetId: null,
    params: {},
    fieldErrors: new Set(),
    result: null,
    requestSeq: 0,
    timer: null,
  };

  function relevantKeys(device, bias) {
    const circuit = ['vdd', 'rd'];
    if (bias === 'fixed') circuit.push('rg', 'vg');
    else if (bias === 'self') circuit.push('rs', 'rg');
    else if (bias === 'divider') circuit.push('rs', 'r1', 'r2');
    else if (bias === 'feedback') circuit.push('rg');
    const deviceKeys = device === 'emosfet' ? ['vt', 'k'] : ['idss', 'vp'];
    return { circuit, device: deviceKeys };
  }

  function firstSupportedBias(device) {
    const order = ['fixed', 'self', 'divider', 'feedback'];
    return order.find((bias) => state.caseByCombo.has(`${device}|${bias}`)) || null;
  }

  function comboCase(device, bias) {
    return state.caseByCombo.get(`${device}|${bias}`) || null;
  }

  // ------------------------------------------------------------------
  // Rendering controls
  // ------------------------------------------------------------------

  function renderCaseGrid() {
    const grid = $('#case-grid');
    if (!grid) return;
    grid.innerHTML = state.cases.map((c) => {
      const name = `${c.device_short} · ${BIAS_SHORT[c.bias] || c.bias_label}`;
      const sub = c.device === 'emosfet'
        ? `VT ${fmtTrim(c.params.vt)} V · K ${fmtTrim(c.params.k)}`
        : `IDSS ${fmtTrim(c.params.idss)} mA · VP ${fmtTrim(c.params.vp)} V`;
      const active = c.id === state.presetId;
      return `<button type="button" class="case-chip${active ? ' active' : ''}" data-case="${esc(c.id)}" data-device="${esc(c.device)}" aria-pressed="${active}" title="${esc(`${c.id} — ${c.title}. ${c.description}`)}">
        <span class="case-id">${esc(c.id)}</span>
        <span class="case-name">${esc(name)}</span>
        <span class="case-sub">${esc(sub)}</span>
      </button>`;
    }).join('');
  }

  function renderDeviceTabs() {
    const container = $('#device-tabs');
    if (!container) return;
    container.innerHTML = DEVICE_TABS.map((tab) => {
      const active = state.device === tab.id;
      return `<button type="button" class="seg-btn${active ? ' active' : ''}" data-device="${tab.id}" aria-pressed="${active}">
        <span>${esc(tab.label)}</span><small>${esc(tab.sub)}</small>
      </button>`;
    }).join('');
  }

  function renderBiasTabs() {
    const container = $('#bias-tabs');
    if (!container) return;
    const deviceShort = state.devices[state.device] ? state.devices[state.device].short : state.device;
    container.innerHTML = BIAS_TABS.map((tab) => {
      const supported = state.caseByCombo.has(`${state.device}|${tab.id}`);
      const active = state.bias === tab.id;
      const title = supported ? `${tab.label} for ${deviceShort}` : `${tab.label} is not one of the required Lab 06 combinations for ${deviceShort}`;
      return `<button type="button" class="seg-btn${active ? ' active' : ''}" data-bias="${tab.id}" aria-pressed="${active}" ${supported ? '' : 'disabled'} title="${esc(title)}">
        <span>${esc(tab.label)}</span><small>${esc(tab.sub)}</small>
      </button>`;
    }).join('');
  }

  function renderModelNote() {
    const note = $('#model-note');
    if (!note) return;
    const dev = state.devices[state.device];
    const bias = state.biases[state.bias];
    if (!dev || !bias) {
      note.textContent = '';
      return;
    }
    note.innerHTML = `<strong>${esc(dev.label)}</strong> — ${esc(dev.model)}.<br><code>${esc(prettyEq(dev.equation))}</code><br>${esc(MODEL_LIMITS[state.device] || '')}<br><strong>Bias:</strong> <code>${esc(prettyEq(bias.equation))}</code>`;
  }

  function paramRowHtml(key) {
    const meta = PARAM_META[key];
    if (!meta) return '';
    const value = state.params[key];
    const valueText = (value === null || value === undefined || !Number.isFinite(Number(value))) ? '' : String(Number(value));
    const emph = key === 'rg' ? ' emphasis' : '';
    return `<div class="param-row">
      <div class="param-label">
        <div class="param-symbol-line">
          <label class="param-symbol" for="param-${key}">${esc(meta.symbol)}</label>
          <span class="param-name">${esc(meta.name)}</span>
        </div>
        <div class="param-help${emph}" id="help-${key}">${esc(meta.help)}</div>
      </div>
      <div class="input-wrap" id="wrap-${key}">
        <input id="param-${key}" data-key="${key}" type="number" inputmode="decimal" step="${meta.step}" value="${esc(valueText)}" aria-describedby="help-${key}">
        <span class="unit">${esc(meta.unit)}</span>
      </div>
    </div>`;
  }

  function staticRsRowHtml() {
    const label = state.bias === 'fixed' ? 'Fixed bias' : 'Drain feedback';
    return `<div class="param-row static-row">
      <div class="param-label">
        <div class="param-symbol-line">
          <span class="param-symbol">RS</span>
          <span class="param-name">Source resistor</span>
        </div>
        <div class="param-help">${label}: source is grounded, so RS = 0 kΩ (VS = 0 V).</div>
      </div>
      <div class="static-pill">0 kΩ</div>
    </div>`;
  }

  function renderParams() {
    const container = $('#params-fields');
    if (!container) return;
    const keys = relevantKeys(state.device, state.bias);
    const rows = [];
    rows.push('<div class="param-group-title">Circuit parameters</div>');
    for (const key of keys.circuit) {
      rows.push(paramRowHtml(key));
      if (key === 'rd' && (state.bias === 'fixed' || state.bias === 'feedback')) {
        rows.push(staticRsRowHtml());
      }
    }
    rows.push('<div class="param-group-title">Device parameters</div>');
    for (const key of keys.device) rows.push(paramRowHtml(key));
    container.innerHTML = rows.join('');
    const resetBtn = $('#reset-btn');
    if (resetBtn) resetBtn.textContent = state.presetId ? `Reset ${state.presetId}` : 'Reset preset';
  }

  function renderControls() {
    renderCaseGrid();
    renderDeviceTabs();
    renderBiasTabs();
    renderModelNote();
    renderParams();
  }

  // ------------------------------------------------------------------
  // Result / steps
  // ------------------------------------------------------------------

  function hideErrorBanner() {
    const banner = $('#error-banner');
    if (!banner) return;
    banner.hidden = true;
    banner.textContent = '';
  }

  function renderMetrics(q) {
    const container = $('#q-metrics');
    if (!container) return;
    const items = [
      { symbol: 'ID', label: 'IDQ', value: q ? fmt(q.idq_ma) : '—', unit: 'mA', caption: 'Drain current at Q' },
      { symbol: 'VGS', label: 'VGSQ', value: q ? fmt(q.vgsq_v) : '—', unit: 'V', caption: 'Gate-source voltage' },
      { symbol: 'VDS', label: 'VDSQ', value: q ? fmt(q.vdsq_v) : '—', unit: 'V', caption: 'Drain-source voltage' },
    ];
    container.innerHTML = items.map((item) => `<div class="metric">
      <div class="metric-label"><span>${esc(item.label)}</span><span class="symbol">${esc(item.symbol)}</span></div>
      <div class="metric-value">${esc(item.value)}<span class="unit">${esc(item.unit)}</span></div>
      <div class="metric-caption">${esc(item.caption)}</div>
    </div>`).join('');
  }

  function renderNodes(result) {
    const container = $('#node-strip');
    if (!container) return;
    const q = result ? result.qpoint : null;
    const sym = result && result.device === 'emosfet' ? 'VT' : 'VP';
    if (!q) {
      const placeholder = [
        ['VG', '—'], ['VS', '—'], ['VD', '—'], ['Region check', '—'],
      ].map(([k, v]) => `<div class="node-tile"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div></div>`).join('');
      container.innerHTML = placeholder;
      return;
    }
    let regionCls = '';
    let regionValue = 'Cutoff state · not conducting';
    if (q.region_ok === true || q.region_ok === false) {
      regionCls = q.region_ok ? ' ok' : ' fail';
      const relation = q.region_ok ? '≥' : '<';
      const mark = q.region_ok ? '✓' : '✗';
      regionValue = `${fmt(q.vdsq_v)} V ${relation} ${fmt(q.vds_required_v)} V ${mark}`;
    }
    const tiles = [
      { k: 'VG (to ground)', v: `${fmt(q.vg_v)} V` },
      { k: 'VS = ID·RS', v: `${fmt(q.vs_v)} V` },
      { k: 'VD = VDD − ID·RD', v: `${fmt(q.vd_v)} V` },
      { k: `VDS vs VGS − ${sym}`, v: regionValue, cls: regionCls },
    ];
    container.innerHTML = tiles.map((tile) => `<div class="node-tile${tile.cls || ''}">
      <div class="k">${esc(tile.k)}</div><div class="v">${esc(tile.v)}</div>
    </div>`).join('');
  }

  function renderResult(result) {
    hideErrorBanner();
    const head = $('#result-head');
    const explanation = $('#explanation');
    const q = result.qpoint;
    const statusClass = String(result.status || '').toLowerCase();
    head.innerHTML = `<div class="result-head-main">
      <div class="result-identity">
        <span class="status-badge ${esc(statusClass)}">${esc(result.status_label)}</span>
        <span class="device-tag">${esc(result.case_id)}</span>
        <span class="bias-tag">${esc(result.device_label)} · ${esc(result.bias_label)}</span>
      </div>
      <p class="result-message${result.status === 'WARNING' ? ' warning-text' : ''}">${esc(result.message)}</p>
    </div>
    <div class="result-timestamp">Live result · mA / V / kΩ</div>`;
    renderMetrics(q);
    renderNodes(result);
    if (explanation) {
      const ref = result.units && result.units.reference ? result.units.reference : '';
      explanation.textContent = `${ref} Numeric values, graph markers and status are all generated from the same input set.`;
    }
    renderSteps(result);
  }

  function renderSteps(result) {
    const container = $('#steps');
    const scope = $('#scope-note');
    if (!container) return;
    if (!result) {
      container.innerHTML = `<div class="step"><div class="step-label">Waiting</div><div class="step-text">Enter valid parameters to see the equation substitution and operating-region check.</div></div>`;
      if (scope) scope.innerHTML = '';
      return;
    }
    const steps = result.equations && Array.isArray(result.equations.steps) ? result.equations.steps : [];
    const warn = result.status === 'WARNING' || result.status === 'MODEL_LIMIT';
    container.innerHTML = steps.map((step, index) => `<div class="step${warn && index === steps.length - 1 ? ' warn' : ''}">
      <div class="step-label">${esc(step.label)}</div>
      <div class="step-text">${esc(step.text)}</div>
    </div>`).join('');
    if (scope) {
      scope.innerHTML = `<strong>Model scope:</strong> ${esc(SCOPE_NOTES[state.device] || '')}`;
    }
  }

  function showErrorState(message) {
    state.result = null;
    const banner = $('#error-banner');
    if (banner) {
      banner.hidden = false;
      banner.textContent = message;
    }
    const head = $('#result-head');
    if (head) {
      head.innerHTML = '<div class="placeholder">No Q-point is displayed for the current input. Correct the input or start the analysis server.</div>';
    }
    renderMetrics(null);
    renderNodes(null);
    const explanation = $('#explanation');
    if (explanation) explanation.textContent = '';
    if (window.FetCharts) window.FetCharts.render(null);
    if (window.FetSchematic) window.FetSchematic.render(state, null);
    renderSteps(null);
    setBusy(false);
  }

  function setBusy(busy) {
    const targets = document.querySelectorAll('#result-card, .graphs-grid, .lower-grid');
    targets.forEach((el) => el.classList.toggle('is-busy', !!busy));
    const calcBtn = $('#calculate-btn');
    if (calcBtn) {
      calcBtn.classList.toggle('is-busy', !!busy);
      calcBtn.setAttribute('aria-busy', busy ? 'true' : 'false');
    }
  }

  // ------------------------------------------------------------------
  // API calls
  // ------------------------------------------------------------------

  function cancelPendingRequest() {
    clearTimeout(state.timer);
    state.timer = null;
    state.requestSeq += 1;
    setBusy(false);
  }

  function buildPayload() {
    const keys = relevantKeys(state.device, state.bias);
    const params = {};
    for (const key of keys.circuit.concat(keys.device)) {
      const value = Number(state.params[key]);
      if (!Number.isFinite(value)) {
        const meta = PARAM_META[key];
        throw new Error(`Enter a valid number for ${meta.symbol} (${meta.unit}).`);
      }
      params[key] = value;
    }
    return { device: state.device, bias: state.bias, params };
  }

  async function analyze() {
    if (state.fieldErrors.size > 0) return;
    let payload;
    try {
      payload = buildPayload();
    } catch (err) {
      showErrorState(err.message);
      return;
    }
    const seq = ++state.requestSeq;
    setBusy(true);
    try {
      const response = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      let data = null;
      try { data = await response.json(); } catch (_) { data = null; }
      if (seq !== state.requestSeq) return;
      if (!response.ok || !data || !data.ok) {
        const message = data && data.error ? data.error : `Analysis failed (HTTP ${response.status})`;
        showErrorState(message);
        return;
      }
      state.result = data;
      renderResult(data);
      if (window.FetCharts) window.FetCharts.render(data);
      if (window.FetSchematic) window.FetSchematic.render(state, data);
    } catch (err) {
      if (seq !== state.requestSeq) return;
      showErrorState('Could not reach the analysis server. Start it with "python -m src.webapp" and open the printed URL.');
    } finally {
      if (seq === state.requestSeq) setBusy(false);
    }
  }

  function loadPreset(caseObj) {
    cancelPendingRequest();
    hideErrorBanner();
    state.device = caseObj.device;
    state.bias = caseObj.bias;
    state.presetId = caseObj.id;
    state.params = Object.assign({}, caseObj.params);
    state.fieldErrors.clear();
    renderControls();
    analyze();
  }

  function selectDevice(device) {
    let bias = state.bias;
    if (!state.caseByCombo.has(`${device}|${bias}`)) bias = firstSupportedBias(device);
    const c = comboCase(device, bias);
    if (c) loadPreset(c);
  }

  function selectBias(bias) {
    if (!state.caseByCombo.has(`${state.device}|${bias}`)) return;
    const c = comboCase(state.device, bias);
    if (c) loadPreset(c);
  }

  function handleFieldInput(input) {
    const key = input.dataset.key;
    const meta = PARAM_META[key];
    if (!meta) return;
    const wrap = input.closest('.input-wrap');
    const raw = input.value.trim();
    const value = Number(raw);
    const invalid = raw === '' || !Number.isFinite(value);
    if (invalid) {
      if (wrap) wrap.classList.add('invalid');
      state.fieldErrors.add(key);
      cancelPendingRequest();
      showErrorState(`Enter a valid number for ${meta.symbol} (${meta.unit}).`);
      return;
    }
    state.fieldErrors.delete(key);
    if (wrap) wrap.classList.remove('invalid');
    state.params[key] = value;
    if (state.fieldErrors.size > 0) {
      cancelPendingRequest();
      const first = Array.from(state.fieldErrors)[0];
      const m = PARAM_META[first];
      showErrorState(`Enter a valid number for ${m.symbol} (${m.unit}).`);
      return;
    }
    cancelPendingRequest();
    setBusy(true);
    state.timer = setTimeout(() => { analyze(); }, 90);
  }

  function bindEvents() {
    const caseGrid = $('#case-grid');
    if (caseGrid) {
      caseGrid.addEventListener('click', (event) => {
        const btn = event.target.closest('button[data-case]');
        if (!btn) return;
        const c = state.caseMap.get(btn.dataset.case);
        if (c) loadPreset(c);
      });
    }
    const deviceTabs = $('#device-tabs');
    if (deviceTabs) {
      deviceTabs.addEventListener('click', (event) => {
        const btn = event.target.closest('button[data-device]');
        if (!btn || btn.disabled) return;
        if (btn.dataset.device === state.device) return;
        selectDevice(btn.dataset.device);
      });
    }
    const biasTabs = $('#bias-tabs');
    if (biasTabs) {
      biasTabs.addEventListener('click', (event) => {
        const btn = event.target.closest('button[data-bias]');
        if (!btn || btn.disabled) return;
        if (btn.dataset.bias === state.bias) return;
        selectBias(btn.dataset.bias);
      });
    }
    const resetBtn = $('#reset-btn');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        const c = comboCase(state.device, state.bias);
        if (c) loadPreset(c);
      });
    }
    const form = $('#params-form');
    if (form) {
      form.addEventListener('input', (event) => {
        const input = event.target.closest('input[data-key]');
        if (input) handleFieldInput(input);
      });
      form.addEventListener('submit', (event) => {
        event.preventDefault();
        if (state.fieldErrors.size > 0) {
          const first = Array.from(state.fieldErrors)[0];
          const meta = PARAM_META[first];
          showErrorState(`Enter a valid number for ${meta.symbol} (${meta.unit}).`);
          const input = document.querySelector(`input[data-key="${first}"]`);
          if (input) input.focus();
          return;
        }
        cancelPendingRequest();
        analyze();
      });
    }
  }

  async function init() {
    bindEvents();
    try {
      const response = await fetch('/api/cases');
      let data = null;
      try { data = await response.json(); } catch (_) { data = null; }
      if (!response.ok || !data || !data.ok) {
        throw new Error(data && data.error ? data.error : `HTTP ${response.status}`);
      }
      state.cases = data.cases || [];
      state.devices = data.devices || {};
      state.biases = data.biases || {};
      state.caseMap = new Map(state.cases.map((c) => [c.id, c]));
      state.caseByCombo = new Map(state.cases.map((c) => [`${c.device}|${c.bias}`, c]));
      const initial = state.caseMap.get('EE02') || state.cases[0];
      if (!initial) throw new Error('No EE01–EE09 cases returned by server');
      loadPreset(initial);
    } catch (err) {
      showErrorState(`Could not load cases from the analysis server. Start it with "python -m src.webapp" and open the printed URL. (${err.message})`);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
