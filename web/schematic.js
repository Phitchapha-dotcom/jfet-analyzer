/* Lab 06 - Schematic renderer (device-aware, bias-aware SVG circuit) */
(function () {
  'use strict';

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[ch]));
  }

  function txt(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return '?';
    const rounded = Math.abs(n) < 5e-4 ? 0 : Number(n.toFixed(3));
    return String(rounded);
  }

  function wire(x1, y1, x2, y2, cls) {
    return `<line class="${cls || 'sch-wire'}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
  }

  function dot(cx, cy, r) {
    return `<circle class="sch-node" cx="${cx}" cy="${cy}" r="${r || 3.2}"/>`;
  }

  function resistor(x, y, w, h) {
    return `<rect class="sch-comp" x="${x}" y="${y}" width="${w}" height="${h}" rx="2.5"/>`;
  }

  function text(x, y, content, cls, anchor) {
    return `<text class="${cls || 'sch-label'}" x="${x}" y="${y}" text-anchor="${anchor || 'start'}">${esc(content)}</text>`;
  }

  function renderSchematic(state, result) {
    const container = document.getElementById('schematic');
    if (!container) return;
    const device = state.device;
    const bias = state.bias;
    const p = state.params || {};
    const rs = Number(p.rs);
    const vg = Number(p.vg);
    const vdd = Number(p.vdd);
    const r1 = Number(p.r1);
    const r2 = Number(p.r2);
    const dividerVg = r1 + r2 > 0 ? (vdd * r2) / (r1 + r2) : NaN;
    const parts = [];

    // ---- top rail / drain resistor / VDD supply ----
    if (bias === 'feedback') {
      parts.push(wire(120, 44, 350, 44));
      parts.push(wire(400, 44, 520, 44));
      parts.push(dot(250, 44));
    } else {
      parts.push(wire(250, 44, 350, 44));
      parts.push(wire(400, 44, 520, 44));
    }
    parts.push(wire(250, 44, 250, 140));
    parts.push(resistor(350, 36, 50, 16));
    parts.push(text(375, 71, `RD = ${txt(p.rd)} kΩ`, 'sch-label', 'middle'));

    // VDD DC supply (long plate = positive terminal)
    parts.push(wire(520, 44, 520, 100));
    parts.push(`<line class="sch-symbol" x1="502" y1="100" x2="538" y2="100"/>`);
    parts.push(`<line class="sch-symbol" x1="511" y1="108" x2="529" y2="108"/>`);
    parts.push(wire(520, 108, 520, 315));
    parts.push(text(543, 105, '+', 'sch-plus'));
    parts.push(text(543, 121, '−', 'sch-minus'));
    parts.push(text(536, 60, 'VDD', 'sch-label'));
    parts.push(text(536, 75, `${txt(p.vdd)} V`, 'sch-voltage'));

    // ---- gate network ----
    if (bias === 'fixed') {
      parts.push(wire(205, 170, 185, 170));
      parts.push(resistor(145, 162, 40, 16));
      parts.push(wire(120, 170, 145, 170));
      parts.push(text(165, 148, `RG = ${txt(p.rg)} kΩ`, 'sch-label', 'middle'));
      parts.push(wire(120, 170, 120, 250));
      const positiveUp = !Number.isFinite(vg) || vg >= 0;
      const long = [104, 136];
      const short = [111, 129];
      const topX = positiveUp ? long : short;
      const botX = positiveUp ? short : long;
      parts.push(`<line class="sch-symbol" x1="${topX[0]}" y1="250" x2="${topX[1]}" y2="250"/>`);
      parts.push(`<line class="sch-symbol" x1="${botX[0]}" y1="258" x2="${botX[1]}" y2="258"/>`);
      parts.push(wire(120, 258, 120, 315));
      const plusY = positiveUp ? 254 : 262;
      const minusY = positiveUp ? 262 : 254;
      parts.push(text(144, plusY, '+', 'sch-plus'));
      parts.push(text(144, minusY, '−', 'sch-minus'));
      parts.push(text(96, 246, 'VG', 'sch-label', 'end'));
      parts.push(text(96, 262, `${txt(p.vg)} V`, 'sch-voltage', 'end'));
    } else if (bias === 'self') {
      parts.push(wire(205, 170, 120, 170));
      parts.push(wire(120, 170, 120, 214));
      parts.push(resistor(112, 214, 16, 38));
      parts.push(wire(120, 252, 120, 315));
      parts.push(text(138, 232, `RG = ${txt(p.rg)} kΩ`, 'sch-label'));
      parts.push(text(138, 192, 'VG = 0 V (via RG)', 'sch-sub'));
    } else if (bias === 'divider') {
      parts.push(wire(120, 22, 520, 22));
      parts.push(wire(520, 22, 520, 44));
      parts.push(dot(520, 44));
      parts.push(resistor(112, 78, 16, 40));
      parts.push(wire(120, 78, 120, 22));
      parts.push(wire(120, 118, 120, 170));
      parts.push(text(104, 94, `R1 = ${txt(p.r1)} kΩ`, 'sch-label', 'end'));
      parts.push(resistor(112, 212, 16, 40));
      parts.push(wire(120, 170, 120, 212));
      parts.push(wire(120, 252, 120, 315));
      parts.push(text(104, 232, `R2 = ${txt(p.r2)} kΩ`, 'sch-label', 'end'));
      parts.push(dot(120, 170));
      parts.push(wire(120, 170, 205, 170));
      parts.push(text(138, 190, `VG = ${txt(dividerVg)} V`, 'sch-sub'));
    } else if (bias === 'feedback') {
      parts.push(wire(205, 170, 120, 170));
      parts.push(wire(120, 170, 120, 120));
      parts.push(resistor(112, 82, 16, 38));
      parts.push(wire(120, 82, 120, 44));
      parts.push(text(104, 101, `RG = ${txt(p.rg)} kΩ`, 'sch-label', 'end'));
      parts.push(text(138, 154, 'IG ≈ 0 → VG = VD', 'sch-sub'));
    }

    // ---- source network ----
    if (Number.isFinite(rs) && rs > 0) {
      parts.push(wire(250, 200, 250, 246));
      parts.push(resistor(242, 246, 16, 38));
      parts.push(wire(250, 284, 250, 315));
      parts.push(text(266, 262, `RS = ${txt(rs)} kΩ`, 'sch-label'));
    } else {
      parts.push(wire(250, 200, 250, 315));
      if (bias === 'fixed' || bias === 'feedback' || bias === 'divider') {
        parts.push(text(266, 292, 'RS = 0 (source grounded)', 'sch-sub'));
      }
    }

    // ---- FET symbol ----
    if (device === 'jfet') {
      parts.push(`<line class="sch-symbol" x1="250" y1="140" x2="250" y2="200"/>`);
      parts.push(`<line class="sch-symbol" x1="205" y1="170" x2="250" y2="170"/>`);
      parts.push(`<polygon class="sch-symbol fill" points="247,170 235,164 235,176"/>`);
    } else {
      // insulated gate bar + channel bar
      parts.push(`<line class="sch-symbol" x1="232" y1="146" x2="232" y2="194"/>`);
      parts.push(`<line class="sch-symbol" x1="205" y1="170" x2="232" y2="170"/>`);
      if (device === 'dmosfet') {
        parts.push(`<line class="sch-symbol" x1="250" y1="140" x2="250" y2="200"/>`);
      } else {
        parts.push(`<path class="sch-symbol" d="M250 140 V154 M250 162 V178 M250 186 V200"/>`);
      }
      // body/substrate arrow pointing to channel (N-channel), tied to source
      parts.push(`<line class="sch-symbol" x1="276" y1="170" x2="254" y2="170"/>`);
      parts.push(`<polygon class="sch-symbol fill" points="254,170 265,164 265,176"/>`);
      parts.push(`<line class="sch-symbol" x1="276" y1="170" x2="276" y2="230"/>`);
      parts.push(`<line class="sch-symbol" x1="250" y1="230" x2="276" y2="230"/>`);
      parts.push(dot(250, 230, 3.0));
    }
    parts.push(text(260, 132, 'D', 'sch-terminal'));
    parts.push(text(197, 160, 'G', 'sch-terminal', 'end'));
    parts.push(text(260, 214, 'S', 'sch-terminal'));

    // ---- ground rail + symbol ----
    parts.push(wire(120, 315, 520, 315));
    parts.push(`<line class="sch-ground" x1="330" y1="315" x2="330" y2="323"/>`);
    parts.push(`<line class="sch-ground" x1="316" y1="323" x2="344" y2="323"/>`);
    parts.push(`<line class="sch-ground" x1="321" y1="328" x2="339" y2="328"/>`);
    parts.push(`<line class="sch-ground" x1="326" y1="333" x2="334" y2="333"/>`);

    const deviceLabel = state.devices && state.devices[device] ? state.devices[device].label : device;
    const biasLabel = state.biases && state.biases[bias] ? state.biases[bias].label : bias;
    const aria = `${deviceLabel} ${biasLabel} circuit schematic.`;
    container.innerHTML = `<svg viewBox="0 0 600 360" role="img" aria-label="${esc(aria)}">${parts.join('')}</svg>`;

    const sub = document.getElementById('schematic-sub');
    if (sub) sub.textContent = `${deviceLabel} · ${biasLabel}`;
  }

  window.FetSchematic = { render: renderSchematic };
})();
