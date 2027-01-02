'use strict';
// Small SVG chart kit without dependencies: line, columns, horizontal bars, heatmap.
// Colours are CSS variables, so switching the theme needs no redraw.
const NS = 'http://www.w3.org/2000/svg';
const setAttrs = (n, a) => { for (const [k, v] of Object.entries(a || {})) if (v != null && v !== false) k.startsWith('on') ? n.addEventListener(k.slice(2), v) : n.setAttribute(k, v === true ? '' : v); return n; };
const el = (tag, a, ...kids) => { const n = setAttrs(document.createElement(tag), a); n.append(...kids.flat().filter((k) => k != null)); return n; };
const sv = (tag, a, ...kids) => { const n = setAttrs(document.createElementNS(NS, tag), a); n.append(...kids.flat().filter((k) => k != null)); return n; };
const byId = (id) => document.getElementById(id);

const NB = '\u00a0';
const nf = (v, d = 0) => v.toLocaleString('ru-RU', { minimumFractionDigits: d, maximumFractionDigits: d }).replace('-', '−');
const fmt = {
  int: (v) => nf(v), dec: (d) => (v) => nf(v, d),
  pct: (d = 1) => (v) => nf(v * 100, d) + NB + '%',
  usd: (d = 2) => (v) => '$' + nf(v, d),
  short: (v) => { const a = Math.abs(v); return a >= 1e6 ? nf(v / 1e6, a >= 1e8 ? 0 : a >= 1e7 ? 1 : 2) + NB + 'млн' : a >= 1e4 ? nf(v / 1e3) + NB + 'тыс.' : nf(v); },
  rub: (v) => fmt.short(v) + NB + '₽',
  axis: (v) => { const a = Math.abs(v); return v === 0 ? '0' : a >= 1e6 ? nf(v / 1e6, v % 1e6 ? 1 : 0) + NB + 'млн' : a >= 1e3 ? nf(v / 1e3) + NB + 'тыс.' : nf(v); },
};
const MONTHS = ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
const monthName = (m) => MONTHS[+m.slice(5) - 1] + ' ' + m.slice(0, 4);

// ---- tooltip -------------------------------------------------------------
const tip = {
  show(x, y, title, rows) {
    const n = byId('tip'); n.replaceChildren(el('div', { class: 't' }, title), ...rows.map(([label, value, color]) => el('div', { class: 'r' }, color ? el('i', { style: `background:${color}` }) : null, el('span', {}, label), el('b', {}, value))));
    n.classList.add('on'); const r = n.getBoundingClientRect();
    n.style.left = Math.max(8, Math.min(x + 14, innerWidth - r.width - 8)) + 'px';
    n.style.top = (y - r.height - 12 < 8 ? y + 18 : y - r.height - 12) + 'px';
  },
  hide() { byId('tip').classList.remove('on'); },
};

// Marks share one behaviour: pointer, touch, and arrow keys all call focus(i).
function interactive(svg, count, focus, blur, pick) {
  let current = -1;
  const go = (i, x, y) => { current = i; focus(i, x, y); };
  const leave = () => { current = -1; blur(); tip.hide(); };
  svg.setAttribute('tabindex', '0');
  svg.addEventListener('pointermove', (e) => { const i = pick(e); i == null ? leave() : go(i, e.clientX, e.clientY); });
  svg.addEventListener('pointerdown', (e) => { const i = pick(e); if (i != null) go(i, e.clientX, e.clientY); });
  svg.addEventListener('pointerleave', leave); svg.addEventListener('blur', leave);
  svg.addEventListener('keydown', (e) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (e.key === 'Escape') return leave();
    if (step) { e.preventDefault(); go(current < 0 ? (step > 0 ? 0 : count - 1) : Math.max(0, Math.min(count - 1, current + step))); }
  });
}
const at = (svg, x, y) => { const r = svg.getBoundingClientRect(); return [r.left + x, r.top + y]; };
const markPick = (e) => { const m = e.target.closest('[data-i]'); return m ? +m.dataset.i : null; };
const highlight = (svg, i) => { svg.classList.add('dim'); svg.querySelectorAll('.mark').forEach((m) => m.classList.toggle('on', +m.dataset.i === i)); };
const unhighlight = (svg) => svg.classList.remove('dim');

function ticks(max, n = 4) {
  if (!(max > 0)) return [0, 1];
  const raw = max / n, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((s) => s >= raw * 0.999);
  const out = []; for (let v = 0; v < max + step * 0.999; v += step) out.push(+v.toPrecision(12)); return out;
}
const measure = (() => { const c = document.createElement('canvas').getContext('2d'); return (t, bold) => { c.font = (bold ? '600 ' : '') + '12px system-ui, "Segoe UI", sans-serif'; return c.measureText(t).width; }; })();
const fit = (text, w) => { if (measure(text) <= w) return text; let t = text; while (t.length > 2 && measure(t + '…') > w) t = t.slice(0, -1); return t.trimEnd() + '…'; };
const topRound = (x, y, w, h, r) => { r = Math.min(r, w / 2, h); return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`; };
const sideRound = (x, y, w, h, r, left) => { r = Math.min(r, h / 2, w); return left ? `M${x + w},${y}H${x + r}Q${x},${y} ${x},${y + r}V${y + h - r}Q${x},${y + h} ${x + r},${y + h}H${x + w}Z` : `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`; };

function frame(w, h, label, yTicks, yFmt, y, left, right) {
  const svg = sv('svg', { viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': label });
  yTicks.forEach((t) => svg.append(sv('line', { x1: left, x2: w - right, y1: y(t), y2: y(t), stroke: t === 0 ? 'var(--axis)' : 'var(--grid)' }), sv('text', { x: left - 8, y: y(t) + 4, 'text-anchor': 'end' }, yFmt(t))));
  return svg;
}
function xLabels(svg, labels, xAt, y, w, short, only) {
  if (only) { labels.forEach((l, i) => { if (only.includes(l)) svg.append(sv('text', { x: xAt(i), y, 'text-anchor': i === labels.length - 1 ? 'end' : 'middle' }, short(l))); }); return; }
  const widest = Math.max(...labels.map((l) => measure(short(l)))) + 14, every = Math.max(1, Math.ceil(widest / Math.max(1, (xAt(labels.length - 1) - xAt(0)) / Math.max(1, labels.length - 1))));
  labels.forEach((l, i) => { if (i % every === 0) svg.append(sv('text', { x: Math.min(xAt(i), w - measure(short(l)) / 2), y, 'text-anchor': 'middle' }, short(l))); });
}

// series: [{ name, color, values, dash }]   refs: [{ value, label }]
function lineChart(box, w, { label, labels, series, y: yFmt, axis = yFmt, height = 270, refs = [], max, xShort = String, xLong = xShort, xTicks, names = false, tickCount = 4 }) {
  const top = 12, bottom = 26, all = series.flatMap((s) => s.values).filter((v) => v != null).concat(refs.map((r) => r.value));
  const t = ticks(max ?? Math.max(...all), tickCount), peak = t[t.length - 1], left = Math.ceil(Math.max(...t.map((v) => measure(axis(v))))) + 10;
  const right = names && w > 480 ? Math.ceil(Math.max(...series.map((s) => measure(s.name, true)))) + 14 : 10;
  const x = (i) => left + (labels.length === 1 ? 0.5 : i / (labels.length - 1)) * (w - left - right), y = (v) => top + (1 - v / peak) * (height - top - bottom);
  const svg = frame(w, height, label, t, axis, y, left, right);
  refs.forEach((r) => svg.append(sv('line', { x1: left, x2: w - right, y1: y(r.value), y2: y(r.value), stroke: 'var(--ink-2)', 'stroke-width': 1.5, 'stroke-dasharray': '4 4' }), r.label ? sv('text', { x: w - right, y: y(r.value) - 6, 'text-anchor': 'end' }, r.label) : null));
  xLabels(svg, labels, x, height - 6, w, xShort, xTicks);
  const cross = sv('line', { y1: top, y2: height - bottom, stroke: 'var(--axis)', visibility: 'hidden' }); svg.append(cross);
  const ends = [];
  const dots = series.map((s) => {
    let d = '', pen = false; s.values.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`; pen = true; });
    svg.append(sv('path', { d, fill: 'none', stroke: s.color, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'stroke-dasharray': s.dash ? '5 5' : null }));
    const last = s.values.reduce((a, v, i) => (v == null ? a : i), 0); ends.push({ name: s.name, y: y(s.values[last]) + 4 });
    return sv('circle', { r: 4.5, fill: s.color, stroke: 'var(--surface)', 'stroke-width': 2, visibility: 'hidden' });
  });
  if (names && w > 480) { ends.sort((a, b) => a.y - b.y).forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + 15); svg.append(sv('text', { x: w - right + 8, y: e.y, class: 'v b' }, e.name)); }); }
  svg.append(...dots);
  interactive(svg, labels.length, (i, px, py) => {
    setAttrs(cross, { x1: x(i), x2: x(i), visibility: 'visible' });
    const rows = []; let high = height;
    series.forEach((s, k) => { const v = s.values[i]; if (v == null) return dots[k].setAttribute('visibility', 'hidden'); high = Math.min(high, y(v)); setAttrs(dots[k], { cx: x(i), cy: y(v), visibility: 'visible' }); rows.push([s.name, yFmt(v), s.color]); });
    const [ax, ay] = at(svg, x(i), high); tip.show(px ?? ax, py ?? ay, xLong(labels[i]), rows);
  }, () => { cross.setAttribute('visibility', 'hidden'); dots.forEach((d) => d.setAttribute('visibility', 'hidden')); },
  (e) => { const r = svg.getBoundingClientRect(), p = ((e.clientX - r.left - left) / (w - left - right)) * (labels.length - 1); return Math.max(0, Math.min(labels.length - 1, Math.round(p))); });
  box.append(svg);
}

function columnChart(box, w, { label, labels, series, y: yFmt, axis = yFmt, height = 270, stacked = false, xShort = String, xLong = xShort, extra, total, values = false, tickCount = 4 }) {
  const top = values ? 20 : 12, bottom = 26, sums = labels.map((_, i) => (stacked ? series.reduce((a, s) => a + s.values[i], 0) : Math.max(...series.map((s) => s.values[i]))));
  const t = ticks(Math.max(...sums), tickCount), peak = t[t.length - 1], left = Math.ceil(Math.max(...t.map((v) => measure(axis(v))))) + 10, right = 4;
  const band = (w - left - right) / labels.length, x = (i) => left + band * (i + 0.5), y = (v) => top + (1 - v / peak) * (height - top - bottom);
  const svg = frame(w, height, label, t, axis, y, left, right), groups = stacked ? 1 : series.length, bar = Math.max(2, Math.min(24, (band * 0.76 - 2 * (groups - 1)) / groups));
  xLabels(svg, labels, x, height - 6, w, xShort);
  labels.forEach((l, i) => {
    const g = sv('g', { class: 'mark', 'data-i': i }, sv('rect', { x: left + band * i, y: top, width: band, height: height - top - bottom, fill: 'transparent' })); let base = height - bottom;
    series.forEach((s, k) => {
      const h = Math.max(0, height - bottom - y(s.values[i])); if (h <= 0) return;
      if (stacked) { const last = k === series.length - 1, gap = last ? 0 : 2; g.append(sv('path', { d: topRound(x(i) - bar / 2, base - h, bar, Math.max(1, h - (k ? 2 : 0)), last ? 4 : 0), fill: s.color })); base -= h; }
      else g.append(sv('path', { d: topRound(x(i) - (groups * bar + (groups - 1) * 2) / 2 + k * (bar + 2), base - h, bar, h, 4), fill: s.color }));
    });
    if (values && band > measure(yFmt(sums[i])) + 2) g.append(sv('text', { x: x(i), y: y(sums[i]) - 6, 'text-anchor': 'middle', class: 'v' }, yFmt(sums[i])));
    svg.append(g);
  });
  interactive(svg, labels.length, (i, px, py) => { highlight(svg, i); const [ax, ay] = at(svg, x(i), y(sums[i])); tip.show(px ?? ax, py ?? ay, xLong(labels[i]), [...series.map((s) => [s.name, yFmt(s.values[i]), series.length > 1 ? s.color : null]), ...(total ? [[total, yFmt(sums[i])]] : []), ...(extra ? extra(i) : [])]); }, () => unhighlight(svg), markPick);
  box.append(svg);
}

// rows: [{ label, values, text, lo, hi, target, tip }]   signed bars start from a zero line in the middle
function barChart(box, w, { label, rows, colors = ['var(--c1)'], format, refs = [], signed = false, max, bar = 18, names = [] }) {
  const n = rows[0].values.length, thick = n > 1 ? 13 : bar, rowH = n * thick + (n - 1) * 2 + (n > 1 ? 18 : 14), top = refs.length ? 22 : 4;
  const left = Math.min(w * 0.42, Math.ceil(Math.max(...rows.map((r) => measure(r.label)))) + 14), text = (r, k) => (r.text ? r.text[k] : format(r.values[k]));
  const right = signed ? 8 : Math.ceil(Math.max(...rows.flatMap((r) => r.values.map((_, k) => measure(text(r, k), true))))) + 14, h = top + rows.length * rowH + 4;
  const peak = max ?? Math.max(...rows.flatMap((r) => [...r.values.map(Math.abs), r.hi ?? 0, r.target ?? 0]), ...refs.map((r) => r.value)), room = w - left - right;
  const x = (v) => (signed ? left + room / 2 + (v / peak) * (room / 2 - 44) : left + (v / peak) * room);
  const svg = sv('svg', { viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': label });
  svg.append(sv('line', { x1: x(0), x2: x(0), y1: top, y2: h - 4, stroke: 'var(--axis)' }));
  rows.forEach((r, i) => {
    const y0 = top + i * rowH + (n > 1 ? 9 : 7), mid = y0 + (n * thick + (n - 1) * 2) / 2, g = sv('g', { class: 'mark', 'data-i': i }, sv('rect', { x: 0, y: top + i * rowH, width: w, height: rowH, fill: 'transparent' }));
    g.append(sv('text', { x: 0, y: mid + 4, class: 'v' }, fit(r.label, left - 12)));
    r.values.forEach((v, k) => {
      const a = x(Math.min(0, v)), b = x(Math.max(0, v)), yy = y0 + k * (thick + 2);
      g.append(sv('path', { d: sideRound(a, yy, Math.max(1, b - a), thick, 4, v < 0), fill: signed ? (v > 0 ? colors[1] : colors[0]) : colors[k] }));
      const end = Math.max(b, r.hi != null ? x(r.hi) : 0, r.target != null ? x(r.target) : 0);
      g.append(sv('text', { x: v < 0 ? a - 6 : end + 7, y: yy + thick / 2 + 4, 'text-anchor': v < 0 ? 'end' : 'start', class: 'v b' }, text(r, k)));
    });
    if (r.lo != null) g.append(sv('path', { d: `M${x(r.lo)},${mid}H${x(r.hi)}M${x(r.lo)},${mid - 5}v10M${x(r.hi)},${mid - 5}v10`, stroke: 'var(--surface)', 'stroke-width': 4, fill: 'none' }), sv('path', { d: `M${x(r.lo)},${mid}H${x(r.hi)}M${x(r.lo)},${mid - 5}v10M${x(r.hi)},${mid - 5}v10`, stroke: 'var(--ink)', 'stroke-width': 1.5, fill: 'none' }));
    if (r.target != null) g.append(sv('rect', { x: x(r.target) - 2.5, y: y0 - 5, width: 5, height: thick + 10, fill: 'var(--surface)' }), sv('rect', { x: x(r.target) - 1.5, y: y0 - 4, width: 3, height: thick + 8, fill: 'var(--ink)' }));
    svg.append(g);
  });
  refs.forEach((r) => svg.append(sv('line', { x1: x(r.value), x2: x(r.value), y1: top - 4, y2: h - 4, stroke: 'var(--ink-2)', 'stroke-width': 1.5, 'stroke-dasharray': '4 4' }), sv('text', { x: x(r.value), y: 12, 'text-anchor': 'middle' }, r.label)));
  interactive(svg, rows.length, (i, px, py) => { highlight(svg, i); const [ax, ay] = at(svg, x(Math.max(0, rows[i].values[0])), top + i * rowH); tip.show(px ?? ax, py ?? ay, rows[i].label, rows[i].tip || rows[i].values.map((v, k) => [names[k] || '', text(rows[i], k), n > 1 ? colors[k] : null])); }, () => unhighlight(svg), markPick);
  box.append(svg);
}

// cells[r][c]: { value, text, sub, tip }  |  null when there is no data
function heatmap(box, w, { label, rows, cols, cells, max, scale, cellH = 34, colTitle }) {
  const left = Math.min(w * 0.36, Math.ceil(Math.max(...rows.map((r) => measure(r)))) + 14), top = colTitle ? 40 : 22, cw = (w - left) / cols.length, h = top + rows.length * cellH, flat = cells.flat();
  const peak = max ?? Math.max(...flat.map((c) => c?.value ?? 0)), bin = (v) => Math.max(0, Math.min(6, Math.floor((v / peak) * 7)));
  const svg = sv('svg', { viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': label });
  if (colTitle) svg.append(sv('text', { x: left + (w - left) / 2, y: 12, 'text-anchor': 'middle' }, colTitle));
  cols.forEach((c, j) => svg.append(sv('text', { x: left + cw * (j + 0.5), y: top - 8, 'text-anchor': 'middle' }, fit(c, cw - 4))));
  rows.forEach((r, i) => {
    svg.append(sv('text', { x: 0, y: top + cellH * (i + 0.5) + 4, class: 'v' }, fit(r, left - 12)));
    cols.forEach((_, j) => {
      const c = cells[i][j], x = left + cw * j + 1, y = top + cellH * i + 1, k = c ? bin(c.value) : 0, g = sv('g', { class: 'mark', 'data-i': i * cols.length + j });
      g.append(sv('rect', { x, y, width: cw - 2, height: cellH - 2, rx: 4, fill: c ? `var(--q${k})` : 'var(--hover)' }));
      if (c?.sub) g.append(sv('text', { x: x + cw / 2 - 1, y: y + cellH / 2 - 5, 'text-anchor': 'middle', class: 'b', style: `fill:var(--t${k})` }, c.text), sv('text', { x: x + cw / 2 - 1, y: y + cellH / 2 + 12, 'text-anchor': 'middle', style: `fill:var(--t${k})` }, fit(c.sub, cw - 8)));
      else g.append(sv('text', { x: x + cw / 2 - 1, y: y + cellH / 2 + 3, 'text-anchor': 'middle', style: c ? `fill:var(--t${k})` : null }, c ? c.text : '–'));
      svg.append(g);
    });
  });
  interactive(svg, flat.length, (i, px, py) => { const r = Math.floor(i / cols.length), k = i % cols.length, c = flat[i]; highlight(svg, i); const [ax, ay] = at(svg, left + cw * (k + 0.5), top + cellH * r); tip.show(px ?? ax, py ?? ay, `${rows[r]}, ${cols[k]}`, c ? c.tip : [['Нет данных', '']]); }, () => unhighlight(svg), markPick);
  box.append(svg);
  if (scale) box.append(el('div', { class: 'scale', 'aria-hidden': 'true' }, scale(0), el('div', {}, [0, 1, 2, 3, 4, 5, 6].map((i) => el('i', { style: `background:var(--q${i})` }))), scale(peak)));
}

// ---- cards ----------------------------------------------------------------
const cards = new Map();
function card(id, spec) {
  const node = byId(id); let state = cards.get(id);
  if (!state) {
    state = { table: false, width: 0 }; cards.set(id, state);
    state.title = el('h3'); state.sub = el('p', { class: 'sub' }); state.legend = el('div', { class: 'legend' }); state.plot = el('div', { class: 'plot' }); state.note = el('p', { class: 'note' });
    state.button = el('button', { class: 'toggle', type: 'button', onclick: () => { state.table = !state.table; paint(state); } });
    node.append(el('div', { class: 'card-head' }, el('div', {}, state.title, state.sub), state.button), state.legend, state.plot, state.note);
    new ResizeObserver(([e]) => { const w = Math.floor(e.contentRect.width); if (w && w !== state.width) { state.width = w; if (!state.table) paint(state); } }).observe(state.plot);
  }
  state.spec = spec; paint(state);
}
function paint(state) {
  const { title, sub, legend = [], note, draw, table } = state.spec; tip.hide();
  state.title.textContent = title; state.sub.textContent = sub || ''; state.note.textContent = note || ''; state.note.hidden = !note;
  state.legend.replaceChildren(...legend.map(([name, color, kind]) => el('span', {}, el('i', { class: kind || null, style: kind === 'line' || kind === 'line dash' ? `border-color:${color}` : `background:${color}` }), name))); state.legend.hidden = !legend.length || state.table;
  state.button.hidden = !table; state.button.textContent = state.table ? 'График' : 'Таблица'; state.button.setAttribute('aria-label', `${title}: показать ${state.table ? 'график' : 'таблицу'}`);
  state.width = Math.floor(state.plot.clientWidth) || state.width; state.plot.replaceChildren();
  if (state.table) { const t = table(); state.plot.append(el('div', { class: 'table', tabindex: '0' }, el('table', {}, el('thead', {}, el('tr', {}, t.head.map((h) => el('th', { scope: 'col' }, h)))), el('tbody', {}, t.rows.map((r) => el('tr', {}, r.map((c) => el('td', {}, c == null ? '–' : c)))))))); }
  else if (state.width) draw(state.plot, state.width);
}
// items: [{ label, value, now, before, points, goodUp, hint }]
function kpis(items, since) {
  byId('kpis').replaceChildren(...items.map((k) => {
    const d = el('div', { class: 'delta' });
    if (k.before != null) {
      const diff = k.points ? (k.now - k.before) * 100 : (k.now / k.before - 1) * 100, tone = Math.abs(diff) < 0.05 || k.goodUp == null ? '' : (diff > 0) === k.goodUp ? 'up' : 'down';
      d.append(el('i', { class: tone }, `${diff > 0 ? '▲' : diff < 0 ? '▼' : ''} ${nf(Math.abs(diff), k.digits ?? 1)}${NB}${k.points ? 'п.п.' : '%'}`), ` к ${since}`);
    } else d.textContent = k.hint || '';
    return el('div', { class: 'kpi' }, el('div', { class: 'label' }, k.label), el('div', { class: 'value' }, k.value), d);
  }));
}

// ---- page -----------------------------------------------------------------
function startPage(render) {
  const root = document.documentElement, dark = () => (root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark', button = byId('theme');
  const name = () => { button.textContent = dark() ? 'Светлая тема' : 'Тёмная тема'; };
  try { const saved = localStorage.getItem('theme'); if (saved) root.dataset.theme = saved; } catch { /* storage may be blocked */ }
  button.addEventListener('click', () => { root.dataset.theme = dark() ? 'light' : 'dark'; try { localStorage.setItem('theme', root.dataset.theme); } catch { /* storage may be blocked */ } name(); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', name); name();
  // On GitHub Pages the links to the code and to the portfolio follow from the address.
  if (location.hostname.endsWith('.github.io')) {
    const repo = location.pathname.split('/')[1];
    setAttrs(byId('code'), { href: `https://github.com/${location.hostname.split('.')[0]}/${repo}` }).hidden = false;
    setAttrs(byId('home'), { href: '/DA_Portfolio/ru.html' }).hidden = false;
  }
  document.querySelectorAll('.filters select').forEach((s) => s.addEventListener('change', render));
  render();
}
