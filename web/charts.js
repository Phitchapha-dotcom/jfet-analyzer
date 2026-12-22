/* Lab 06 - SVG engineering graphs (transfer curve x bias line, DC drain load line) */
(function () {
  'use strict';

  const W = 560;
  const H = 360;
  const M = { left: 64, right: 22, top: 26, bottom: 54 };
  const PW = W - M.left - M.right;
  const PH = H - M.top - M.bottom;

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[ch]));
  }

  function fmtNumber(value) {
    if (value === null || value === undefined || !Number.isFinite(value)) return '—';
    const rounded = Math.abs(value) < 5e-4 ? 0 : Number(value.toFixed(3));
    return String(rounded);
  }

  function pretty(value) {
    return String(value).replace(/-/g, '−');
  }

  function niceStep(range, target) {
    if (!(range > 0)) return 1;
    const raw = range / target;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    let nice;
    if (norm <= 1) nice = 1;
    else if (norm <= 2) nice = 2;
    else if (norm <= 2.5) nice = 2.5;
    else if (norm <= 5) nice = 5;
    else nice = 10;
    return nice * mag;
  }

  function makeTicks(min, max, target) {
    const step = niceStep(max - min, target);
    const start = Math.ceil((min - step * 1e-9) / step) * step;
    const ticks = [];
    for (let value = start; value <= max + step * 1e-9 && ticks.length < 40; value += step) {
      const rounded = Math.abs(value) < step * 1e-9 ? 0 : Number(value.toFixed(10));
      ticks.push(rounded);
    }
    return ticks;
  }

  function scales(xmin, xmax, ymin, ymax) {
    const xr = (xmax - xmin) || 1;
    const yr = (ymax - ymin) || 1;
    return {
      sx: (v) => M.left + ((v - xmin) / xr) * PW,
      sy: (v) => M.top + PH - ((v - ymin) / yr) * PH,
    };
  }

  function frameSvg(graph, clipId, ariaLabel) {
    let out = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(ariaLabel)}">`;
    out += `<defs><clipPath id="${clipId}"><rect x="${M.left}" y="${M.top}" width="${PW}" height="${PH}"/></clipPath></defs>`;
    out += `<rect class="plot-bg" x="${M.left}" y="${M.top}" width="${PW}" height="${PH}"/>`;
    return out;
  }

  function axesSvg(graph, sx, sy, xTicks, yTicks) {
    let out = '<g class="axes-layer">';
    // grid
    for (const t of xTicks) {
      const x = sx(t).toFixed(1);
      out += `<line class="grid-line" x1="${x}" y1="${M.top}" x2="${x}" y2="${M.top + PH}"/>`;
    }
    for (const t of yTicks) {
      const y = sy(t).toFixed(1);
      out += `<line class="grid-line" x1="${M.left}" y1="${y}" x2="${M.left + PW}" y2="${y}"/>`;
    }
    // axes
    out += `<line class="axis-line" x1="${M.left}" y1="${M.top}" x2="${M.left}" y2="${M.top + PH}"/>`;
    out += `<line class="axis-line" x1="${M.left}" y1="${M.top + PH}" x2="${M.left + PW}" y2="${M.top + PH}"/>`;
    // x ticks & labels
    for (const t of xTicks) {
      const x = sx(t).toFixed(1);
      out += `<line class="tick-mark" x1="${x}" y1="${M.top + PH}" x2="${x}" y2="${M.top + PH + 5}"/>`;
      out += `<text class="tick-label" x="${x}" y="${M.top + PH + 19}" text-anchor="middle">${esc(pretty(fmtNumber(t)))}</text>`;
    }
    // y ticks & labels
    for (const t of yTicks) {
      const y = sy(t).toFixed(1);
      out += `<line class="tick-mark" x1="${M.left - 5}" y1="${y}" x2="${M.left}" y2="${y}"/>`;
      out += `<text class="tick-label" x="${M.left - 10}" y="${(Number(y) + 4).toFixed(1)}" text-anchor="end">${esc(pretty(fmtNumber(t)))}</text>`;
    }
    // axis titles
    out += `<text class="axis-label" x="${(M.left + PW / 2).toFixed(1)}" y="${H - 10}" text-anchor="middle">${esc(graph.x_label)}</text>`;
    const cy = (M.top + PH / 2).toFixed(1);
    out += `<text class="axis-label" transform="rotate(-90 19 ${cy})" x="19" y="${cy}" text-anchor="middle">${esc(graph.y_label)}</text>`;
    out += '</g>';
    return out;
  }

  function polyline(points, className, sx, sy) {
    if (!Array.isArray(points) || points.length < 2) return '';
    const pts = points.map(([x, y]) => `${sx(x).toFixed(1)},${sy(y).toFixed(1)}`).join(' ');
    return `<polyline class="${className}" points="${pts}"/>`;
  }

  function qMarker(q, label, sx, sy) {
    const cx = sx(q[0]);
    const cy = sy(q[1]);
    const bottom = M.top + PH;
    let out = '';
    out += `<line class="q-cross" x1="${cx.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${cx.toFixed(1)}" y2="${bottom}"/>`;
    out += `<line class="q-cross" x1="${M.left}" y1="${cy.toFixed(1)}" x2="${cx.toFixed(1)}" y2="${cy.toFixed(1)}"/>`;
    out += `<circle class="q-dot-outer" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="6.2"/>`;
    out += `<circle class="q-dot-inner" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="2.2"/>`;
    const anchor = (M.left + PW - cx) > 178 ? 'start' : 'end';
    const lx = cx + (anchor === 'start' ? 11 : -11);
    let ly = cy - 12;
    if (ly < M.top + 18) ly = cy + 23;
    if (ly > bottom - 6) ly = bottom - 8;
    out += `<text class="q-label" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${anchor}" paint-order="stroke" stroke="#ffffff" stroke-width="3.2" stroke-linejoin="round">${esc(label)}</text>`;
    return out;
  }

  function noQNote() {
    const cx = M.left + PW / 2;
    const cy = M.top + PH / 2;
    return `<text class="empty-note" x="${cx}" y="${cy}" text-anchor="middle">No valid Q-point in the displayed range</text>`;
  }

  function regionLabelsTransfer(graph, sx) {
    let out = '';
    const [xmin, xmax] = graph.x_domain;
    if (graph.invalid_region) {
      const a = Math.max(graph.invalid_region.x_from, xmin);
      const b = Math.min(graph.invalid_region.x_to, xmax);
      if (b > a) {
        const x0 = sx(a);
        const x1 = sx(b);
        const w = x1 - x0;
        out += `<rect class="invalid-shade" x="${x0.toFixed(1)}" y="${M.top}" width="${w.toFixed(1)}" height="${PH}"/>`;
        if (w > 46) {
          out += `<text class="invalid-label" x="${(x0 + w / 2).toFixed(1)}" y="${M.top + 16}" text-anchor="middle">VGS &gt; 0</text>`;
          if (w > 96) {
            out += `<text class="invalid-label" x="${(x0 + w / 2).toFixed(1)}" y="${M.top + 29}" text-anchor="middle">outside JFET model</text>`;
          }
        }
      }
    }
    if (graph.cutoff_region) {
      const a = Math.max(graph.cutoff_region.x_from, xmin);
      const b = Math.min(graph.cutoff_region.x_to, xmax);
      if (b > a) {
        const x0 = sx(a);
        const x1 = sx(b);
        const w = x1 - x0;
        out += `<rect class="cutoff-shade" x="${x0.toFixed(1)}" y="${M.top}" width="${w.toFixed(1)}" height="${PH}"/>`;
        if (w > 64) {
          const label = String(graph.cutoff_region.label || 'Cutoff').replace('<=', '≤');
          out += `<text class="region-label" x="${(x0 + w / 2).toFixed(1)}" y="${M.top + 16}" text-anchor="middle">${esc(label)}</text>`;
        }
      }
    }
    return out;
  }

  function thresholdSvg(graph, sx, device) {
    if (device !== 'emosfet') return '';
    const [xmin, xmax] = graph.x_domain;
    const vt = graph.threshold_v;
    if (!Number.isFinite(vt) || vt < xmin || vt > xmax) return '';
    const x = sx(vt);
    let out = `<line class="threshold-line" x1="${x.toFixed(1)}" y1="${M.top}" x2="${x.toFixed(1)}" y2="${M.top + PH}"/>`;
    const anchor = (x > M.left + PW * 0.82) ? 'end' : 'start';
    const tx = x + (anchor === 'end' ? -6 : 6);
    out += `<text class="threshold-label" x="${tx.toFixed(1)}" y="${M.top + 16}" text-anchor="${anchor}">VT = ${esc(pretty(fmtNumber(vt)))} V</text>`;
    return out;
  }

  function renderTransfer(result) {
    const container = document.getElementById('transfer-chart');
    if (!container) return;
    if (!result) {
      container.innerHTML = '<div class="chart-placeholder">Awaiting valid inputs</div>';
      return;
    }
    const graph = result.graphs.transfer;
    const [xmin, xmax] = graph.x_domain;
    const [ymin, ymax] = graph.y_domain;
    const { sx, sy } = scales(xmin, xmax, ymin, ymax);
    const xTicks = makeTicks(xmin, xmax, 6);
    const yTicks = makeTicks(ymin, ymax, 5);
    const aria = `${result.device_label}, ${result.bias_label}: transfer characteristic and bias line with Q-point. Status: ${result.status_label}.`;

    let out = frameSvg(graph, 'clip-transfer', aria);
    // shading & labels behind the data
    out += '<g clip-path="url(#clip-transfer)">';
    out += regionLabelsTransfer(graph, sx);
    out += thresholdSvg(graph, sx, result.device);
    out += '</g>';

    // grid + axes
    out += axesSvg(graph, sx, sy, xTicks, yTicks);
    // data
    out += '<g clip-path="url(#clip-transfer)">';
    out += polyline(graph.curve, 'curve-line', sx, sy);
    out += polyline(graph.bias_line, 'bias-line', sx, sy);
    out += '</g>';

    // Q marker or note
    if (graph.q_point && graph.q_point.length === 2) {
      const label = `Q (${pretty(fmtNumber(graph.q_point[0]))} V, ${pretty(fmtNumber(graph.q_point[1]))} mA)`;
      out += qMarker(graph.q_point, label, sx, sy);
    } else {
      out += noQNote();
    }
    out += '</svg>';
    container.innerHTML = out;
  }

  function renderLoad(result) {
    const container = document.getElementById('load-chart');
    if (!container) return;
    if (!result) {
      container.innerHTML = '<div class="chart-placeholder">Awaiting valid inputs</div>';
      return;
    }
    const graph = result.graphs.load;
    const [xmin, xmax] = graph.x_domain;
    const [ymin, ymax] = graph.y_domain;
    const { sx, sy } = scales(xmin, xmax, ymin, ymax);
    const xTicks = makeTicks(xmin, xmax, 6);
    const yTicks = makeTicks(ymin, ymax, 5);
    const aria = `${result.device_label}, ${result.bias_label}: DC drain load line and Q-point. Status: ${result.status_label}.`;

    let out = frameSvg(graph, 'clip-load', aria);
    out += axesSvg(graph, sx, sy, xTicks, yTicks);
    out += '<g clip-path="url(#clip-load)">';
    out += polyline(graph.load_line, 'load-line', sx, sy);
    out += '</g>';

    if (graph.q_point && graph.q_point.length === 2) {
      const label = `Q (${pretty(fmtNumber(graph.q_point[0]))} V, ${pretty(fmtNumber(graph.q_point[1]))} mA)`;
      out += qMarker(graph.q_point, label, sx, sy);
    } else {
      out += noQNote();
    }
    out += '</svg>';
    container.innerHTML = out;
  }

  function renderLegends(result) {
    const transferLegend = document.getElementById('transfer-legend');
    const loadLegend = document.getElementById('load-legend');
    if (!transferLegend || !loadLegend) return;
    if (!result) {
      const empty = '<span class="legend-item">Awaiting valid inputs</span>';
      transferLegend.innerHTML = empty;
      loadLegend.innerHTML = empty;
      return;
    }
    const g = result.graphs.transfer;
    const items = [
      `<span class="legend-item"><span class="legend-swatch"></span>${esc(g.curve_label)}</span>`,
      `<span class="legend-item"><span class="legend-swatch bias"></span>${esc(g.bias_label)}</span>`,
    ];
    if (g.q_point) {
      items.push('<span class="legend-item"><span class="legend-swatch q"></span>Q-point</span>');
    }
    if (g.cutoff_region) {
      items.push('<span class="legend-item"><span class="legend-swatch shade"></span>Cutoff region</span>');
    }
    if (g.invalid_region) {
      items.push('<span class="legend-item"><span class="legend-swatch invalid"></span>Outside JFET model (VGS &gt; 0)</span>');
    }
    transferLegend.innerHTML = items.join('');

    const lg = result.graphs.load;
    const loadItems = [
      `<span class="legend-item"><span class="legend-swatch load"></span>${esc(lg.load_label)}</span>`,
    ];
    if (lg.q_point) {
      loadItems.push('<span class="legend-item"><span class="legend-swatch q"></span>Q-point</span>');
    }
    loadLegend.innerHTML = loadItems.join('');
  }

  function render(result) {
    renderTransfer(result);
    renderLoad(result);
    renderLegends(result);
  }

  window.FetCharts = { render };
})();
