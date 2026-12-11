// Frontend: all computation happens in the Python backend; this file calls the API and draws the results.
{
const $ = id => document.getElementById(id);
const KEYS = ['aco', 'iwd'];
const COLOR = {aco: '#e2620a', iwd: '#1683c9'};
const EMOJI = {aco: '🐜', iwd: '💧'};
const NAME = {aco: 'Ant Colony', iwd: 'Water Drops'};

async function api(path, method = 'GET', body) {
  const r = await fetch(path, {method, headers: {'Content-Type': 'application/json'}, body: body && JSON.stringify(body)});
  if (r.status === 204) return null;
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `${r.status} ${r.statusText}`);
  return j;
}
const sleep = ms => new Promise(f => setTimeout(f, ms));
// the status badge only appears when the backend cannot be reached
function status(msg, ok) { const c = $('conn'); c.textContent = msg; c.className = 'conn ' + (ok ? 'ok' : 'err'); c.hidden = ok; }
function fail(e) { setRun(false); status('Backend error: ' + e.message + '. Is the server running? Start it with: python backend/app.py', false); }

// ---- state ----
let cfg, sim = null, params = {aco: {}, iwd: {}}, hist, latest, iteration = 0;
let running = false, busy = false, simT = 0, last = 0, chartsDirty = true, prev, logged = 0;
const maxIt = () => Math.min(cfg?.max_iterations || 2000, Math.max(1, +$('maxIt').value || 200));
const every = () => Math.max(1, +$('every').value || 10);
const fmt = v => v != null && isFinite(v) ? Math.round(v).toLocaleString('en-IN') : '–';
const gap = v => sim?.optimum && isFinite(v) ? ((v - sim.optimum) / sim.optimum * 100).toFixed(2) + '%' : '–';

// ---- parameters (built from the backend's definitions) ----
function buildParams() {
  for (const k of KEYS) {
    const el = $(k === 'aco' ? 'pA' : 'pD');
    el.innerHTML = Object.entries(cfg.algorithms[k]).map(([p, s]) => {
      params[k][p] = s.default;
      return `<label class="p"><span>${s.label}</span><input type="range" data-a="${k}" data-p="${p}" min="${s.min}" max="${s.max}" step="${s.step}" value="${s.default}"><output>${s.default}</output></label>`;
    }).join('');
    el.addEventListener('change', reset);
    el.addEventListener('input', e => { const t = e.target; params[t.dataset.a][t.dataset.p] = +t.value; t.nextElementSibling.textContent = t.value; });
  }
  $('ds').innerHTML = cfg.datasets.map(d => `<option value="${d.id}">${d.name}</option>`).join('');
}

// ---- simulation lifecycle ----
const LOG_HINT = '<p class="mute">Press Run. Every few iterations, this log explains one real decision from each algorithm\'s best tour: which city it went to next, the other options, and the numbers behind the choice.</p>';
async function reset() {
  setRun(false);
  while (busy) await sleep(20);
  if (sim) api(`/api/simulations/${sim.id}`, 'DELETE').catch(() => {});
  try {
    sim = await api('/api/simulations', 'POST', {dataset: $('ds').value, seed: +$('seed').value || 1, params});
    status('', true);
  } catch (e) { sim = null; return fail(e); }
  hist = {aco: [], iwd: []}; latest = {}; iteration = 0; prev = {aco: Infinity, iwd: Infinity}; logged = 0;
  $('kO').textContent = sim.optimum ? fmt(sim.optimum) : 'unknown';
  $('log').innerHTML = LOG_HINT;
  chartsDirty = true; render();
}
async function step(n) {
  if (!sim || busy) return;
  busy = true;
  try {
    const r = await api(`/api/simulations/${sim.id}/step`, 'POST', {n, explain_every: every(), max_iterations: maxIt()});
    for (const k of KEYS) { hist[k].push(...r[k].history); latest[k] = r[k]; }
    iteration = r.iteration;
    r.explanations.forEach(explain);
    if (r.finished) setRun(false);
    chartsDirty = true;
  } catch (e) { fail(e); } finally { busy = false; }
}
let loopId = 0;
async function loop() {
  const me = ++loopId;  // a newer loop (Pause then Run quickly) makes this one stop
  while (running && me === loopId) {
    const t = performance.now(), speed = +$('speed').value, n = Math.max(1, Math.round(speed / 8));
    await step(n);
    await sleep(Math.max(0, n / speed * 1000 - (performance.now() - t)));
  }
}
function setRun(v) { running = v; $('run').textContent = v ? 'Pause' : 'Run'; }

// ---- maps ----
function fit(cv) { const r = devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight; if (cv.width !== Math.round(w * r)) { cv.width = Math.round(w * r); cv.height = Math.round(h * r); } const c = cv.getContext('2d'); c.setTransform(r, 0, 0, r, 0, 0); return [c, w, h]; }
function project(w, h) {
  const P = sim.cities, xs = P.map(p => p[0]), ys = P.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), pad = 34;
  const s = Math.min((w - 2 * pad) / (x1 - x0 || 1), (h - 2 * pad - 20) / (y1 - y0 || 1));
  const ox = (w - (x1 - x0) * s) / 2, oy = (h - (y1 - y0) * s) / 2 + 10;
  return P.map(([x, y]) => [ox + (x - x0) * s, oy + (y - y0) * s]);
}
function drawMap(cv, k, walk) {
  const [c, w, h] = fit(cv);
  c.fillStyle = '#fbfdff'; c.fillRect(0, 0, w, h);
  if (!sim) return;
  const Q = project(w, h), S = latest[k], n = Q.length, color = COLOR[k];
  if (S) {
    c.strokeStyle = color; c.lineCap = 'round';
    for (const [i, j, s0] of S.edges.slice().reverse()) { const s = s0 * s0; c.globalAlpha = .06 + s * .6; c.lineWidth = .6 + s * 2.4; c.beginPath(); c.moveTo(...Q[i]); c.lineTo(...Q[j]); c.stroke(); }
    c.globalAlpha = 1; c.save(); c.shadowColor = color; c.shadowBlur = 6; c.strokeStyle = '#10223a'; c.lineWidth = 2.4;
    c.beginPath(); S.best_tour.forEach((q, i) => i ? c.lineTo(...Q[q]) : c.moveTo(...Q[q])); c.closePath(); c.stroke(); c.restore();
  }
  c.fillStyle = '#fff'; c.strokeStyle = '#10223a'; c.lineWidth = 1.5;
  for (const [x, y] of Q) { c.beginPath(); c.arc(x, y, 3.5, 0, 7); c.fill(); c.stroke(); }
  if (!S || !walk) return;
  c.font = '20px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
  S.agents.forEach((t, a) => {
    const f = (simT * 6 + a * n / S.agents.length) % n, i = Math.floor(f), u = f - i, p = Q[t[i]], q = Q[t[(i + 1) % n]];
    c.fillText(EMOJI[k], p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u);
  });
}

// ---- charts ----
const col = (sel, p = 'color') => getComputedStyle(document.querySelector(sel))[p];
function chart(cv, series, ref) {
  const [c, w, h] = fit(cv), L = 56, R = 12, T = 10, B = 28; c.clearRect(0, 0, w, h);
  const ink = col('p.mute'), line = col('th', 'borderBottomColor'); c.font = '12px Inter,sans-serif';
  if (!series[0].d.length) { c.fillStyle = ink; c.fillText('Press Run to start', L, h / 2); return; }
  const all = series.flatMap(s => s.d); if (ref) all.push(ref);
  let y0 = Math.min(...all), y1 = Math.max(...all); const pad = (y1 - y0) * .06 || 1; y0 -= pad; y1 += pad;
  const N = Math.max(...series.map(s => s.d.length), 2), X = i => L + i / (N - 1) * (w - L - R), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (h - T - B);
  c.strokeStyle = line; c.fillStyle = ink; c.lineWidth = 1;
  for (let k = 0; k <= 4; k++) { const v = y0 + (y1 - y0) * k / 4, y = Y(v); c.beginPath(); c.moveTo(L, y); c.lineTo(w - R, y); c.stroke(); c.textAlign = 'right'; c.fillText(Math.round(v), L - 6, y + 4); }
  c.textAlign = 'center'; for (let k = 0; k <= 4; k++) { const i = Math.round((N - 1) * k / 4); c.fillText(i + 1, X(i), h - 8); }
  if (ref) { c.setLineDash([5, 4]); c.strokeStyle = ink; c.beginPath(); c.moveTo(L, Y(ref)); c.lineTo(w - R, Y(ref)); c.stroke(); c.setLineDash([]); }
  for (const s of series) { c.strokeStyle = s.c; c.globalAlpha = s.a || 1; c.lineWidth = s.w || 2; c.beginPath(); s.d.forEach((v, i) => i ? c.lineTo(X(i), Y(v)) : c.moveTo(X(i), Y(v))); c.stroke(); }
  c.globalAlpha = 1;
}
function renderCharts() {
  const H = hist || {aco: [], iwd: []}, ac = col('h3.ant'), dc = col('h3.drop'), get = (k, i) => H[k].map(h => h[i]);
  chart($('g1'), [{d: get('aco', 1), c: ac, a: .3, w: 1}, {d: get('iwd', 1), c: dc, a: .3, w: 1}, {d: get('aco', 0), c: ac, w: 2.5}, {d: get('iwd', 0), c: dc, w: 2.5}], sim?.optimum);
  chart($('g2'), [{d: get('aco', 2), c: ac, w: 2.5}, {d: get('iwd', 2), c: dc, w: 2.5}], null);
  const A = latest?.aco, W = latest?.iwd, last = k => H[k][H[k].length - 1] || [];
  const rows = [['Best tour length', A?.best_length, W?.best_length, fmt, 1], ['Gap above optimum', A?.best_length, W?.best_length, gap, 1],
    ['Best found at iteration', A?.found_at, W?.found_at, v => v || '–', 1], ['Best tour this iteration', last('aco')[1], last('iwd')[1], fmt, 1],
    ['Population average', last('aco')[2], last('iwd')[2], fmt, 0], ['Time per iteration', A?.ms_per_iteration, W?.ms_per_iteration, v => v != null ? v.toFixed(1) + ' ms' : '–', 1]];
  $('live').innerHTML = rows.map(([l, a, d, f, low]) => `<tr><td>${l}</td><td class="${low && iteration && a < d ? 'win' : ''}">${f(a)}</td><td class="${low && iteration && d < a ? 'win' : ''}">${f(d)}</td></tr>`).join('');
  chartsDirty = false;
}
function render() {
  const walk = iteration > 0 && iteration < maxIt();
  drawMap($('cA'), 'aco', walk); drawMap($('cD'), 'iwd', walk);
  for (const k of KEYS) {
    const b = latest?.[k]?.best_length;
    $(k === 'aco' ? 'tA' : 'tD').textContent = `iteration ${iteration} · best ${fmt(b)}`;
    $(k === 'aco' ? 'kA' : 'kD').textContent = fmt(b);
  }
  $('kI').textContent = iteration;
}

// ---- explanation log ----
function explain(e) {
  const f = x => x.toLocaleString('en-IN', {maximumSignificantDigits: 4});
  const part = k => {
    const x = e[k], best = hist[k][e.iteration - 1][0], soil = k === 'iwd', p = prev[k];
    const progress = best < p ? `Best tour improved to <b>${fmt(best)}</b>${isFinite(p) ? ` (${fmt(p - best)} shorter than at the last explanation)` : ''}${sim.optimum ? `, ${gap(best)} above the optimum` : ''}.`
      : `Best tour stayed at <b>${fmt(best)}</b> since iteration ${hist[k].findIndex(h => h[0] === best) + 1}, so the search found nothing shorter in this block.`;
    prev[k] = best;
    const why = x.rank === 1
      ? (soil ? `This edge has the least soil of the ${x.options} unvisited cities. Earlier drops washed soil away from it, so it now has the highest probability.`
              : `It was the most attractive option: the combination of pheromone strength (weight α = ${params.aco.alpha}) and closeness (1/d, weight β = ${params.aco.beta}) was the highest of ${x.options} unvisited cities.`)
      : (soil ? `It was only option #${x.rank} of ${x.options}. Drops choose by probability, so a path with a little more soil can still be taken, which keeps IWD exploring.`
              : `It was only option #${x.rank} of ${x.options}. Ants choose by probability rather than always taking the top option, which is how ACO keeps exploring.`);
    const how = soil ? `How the soil changes: each drop that crossed an edge removed soil, more when it moved fast, and the best drop's whole path then lost extra soil (ρ_IWD = ${params.iwd.rho_iwd}). Less soil makes the path more likely next time. Soil can fall below zero, as in the original paper; the algorithm then shifts all values by the smallest one, so only the differences matter.`
      : `How the trail changes: every edge lost ${Math.round(params.aco.rho * 100)}% of its pheromone to evaporation, then each ant added Q/L, so edges on short tours gained the most.`;
    return `<div class="${soil ? 'd' : 'a'}"><b class="${soil ? 'drop' : 'ant'}">${EMOJI[k]} ${NAME[k]}</b><p>${progress}</p>
      <p>From city <b>${x.from + 1}</b>, the best ${soil ? 'drop' : 'ant'} went to city <b>${x.to + 1}</b> (${x.distance} units away, chance ${(x.probability * 100).toFixed(1)}%). ${why}</p>
      <div class="scroll"><table><thead><tr><th>Next city</th><th>${soil ? 'Soil' : 'Pheromone τ'}</th><th>Distance</th><th>Probability</th></tr></thead><tbody>
      ${x.candidates.map(c => `<tr class="${c.chosen ? 'pick' : ''}"><td>${c.city + 1}${c.chosen ? ' ✓ chosen' : ''}</td><td>${f(c.trail)}</td><td>${c.distance}</td><td>${(c.probability * 100).toFixed(1)}%</td></tr>`).join('')}
      </tbody></table></div><p class="mute">${how}</p></div>`;
  };
  if (!logged) $('log').innerHTML = '';
  $('log').insertAdjacentHTML('afterbegin', `<div class="ent"><h4>Iteration ${e.iteration}</h4>${part('aco')}${part('iwd')}</div>`);
  logged++;
  while ($('log').children.length > 30) $('log').lastElementChild.remove();
}

// ---- batch ----
async function batch() {
  const btn = $('bGo'); btn.disabled = true; setRun(false); $('bP').style.width = '0';
  try {
    const {id} = await api('/api/batches', 'POST', {dataset: $('ds').value, runs: +$('bRuns').value || 10, iterations: +$('bIt').value || 100, params});
    let st;
    do { await sleep(300); st = await api(`/api/batches/${id}`); $('bP').style.width = st.progress * 100 + '%'; } while (!st.done);
    if (st.error) throw new Error(st.error);
    showBatch(st);
  } catch (e) { fail(e); } finally { btn.disabled = false; }
}
function showBatch(st) {
  const a = st.result.aco, d = st.result.iwd, opt = st.optimum, top = Math.max(a.worst, d.worst), floor = Math.min(a.best, d.best, opt || Infinity) * .97;
  const g = v => opt ? ((v - opt) / opt * 100).toFixed(2) + '%' : '–';
  const bar = (lab, v, c) => `<div class="b"><span>${lab}</span><div style="width:${Math.max(2, (v - floor) / (top - floor) * 100)}%;background:${c}"></div><b>${fmt(v)}</b></div>`;
  const win = a.mean < d.mean ? ['Ant Colony', 'ant', d.mean / a.mean] : ['Water Drops', 'drop', a.mean / d.mean];
  const rows = [['Best of all runs', a.best, d.best, fmt], ['Mean best tour', a.mean, d.mean, fmt], ['Worst run', a.worst, d.worst, fmt], ['Standard deviation', a.std, d.std, v => v.toFixed(1)],
    ['Mean gap above optimum', a.mean, d.mean, g], ['Mean iteration of best', a.mean_found_at, d.mean_found_at, v => v.toFixed(1)], ['Mean time per iteration', a.mean_ms_per_iteration, d.mean_ms_per_iteration, v => v.toFixed(1) + ' ms']];
  $('bOut').innerHTML = `<p class="verdict"><span class="${win[1]}">${win[0]}</span> found tours ${((win[2] - 1) * 100).toFixed(1)}% shorter on average over ${st.runs} runs of ${st.iterations} iterations.</p>
  <div class="two"><div class="card"><h3>Mean, best and worst tour length</h3><div class="rows">
  ${['mean', 'best', 'worst'].map(k => `<div class="row"><h4>${k[0].toUpperCase() + k.slice(1)}</h4>${bar('Ant Colony', a[k], 'var(--ant)')}${bar('Water Drops', d[k], 'var(--drop)')}</div>`).join('')}
  </div>${opt ? `<p class="mute" style="font-size:14px">Known optimum: ${fmt(opt)}.</p>` : ''}</div>
  <div class="card"><h3>Summary statistics</h3><div class="scroll"><table><thead><tr><th>Measure</th><th class="ant">Ant Colony</th><th class="drop">Water Drops</th></tr></thead><tbody>
  ${rows.map(([l, x, y, f]) => `<tr><td>${l}</td><td>${f(x)}</td><td>${f(y)}</td></tr>`).join('')}</tbody></table></div></div></div>
  <div class="card" style="margin-top:16px"><h3>Every run</h3><div class="scroll"><table><thead><tr><th>Run</th>${a.runs.map((_, i) => `<th>${i + 1}</th>`).join('')}</tr></thead><tbody>
  <tr><td class="ant">Ant Colony</td>${a.runs.map(v => `<td>${fmt(v)}</td>`).join('')}</tr><tr><td class="drop">Water Drops</td>${d.runs.map(v => `<td>${fmt(v)}</td>`).join('')}</tr></tbody></table></div></div>
  <p class="mute" style="margin-top:16px">Why the gap: ACO uses distance directly in every decision through (1/d)^β, so its ants quickly focus on short edges. Their population average stays close to the best tour, which means strong exploitation. IWD learns about distance only indirectly, through how fast a drop crosses an edge and how much soil it removes. Its soil signal is weak, so drops keep choosing almost at random and the population average stays far above the best tour: lots of exploration, little exploitation.</p>`;
}

// ---- animation loop and events ----
function frame(now) {
  const dt = Math.min(.1, (now - (last || now)) / 1000); last = now;
  if (running) simT += dt;
  render();
  if (chartsDirty) renderCharts();
  requestAnimationFrame(frame);
}
$('run').onclick = async () => { if (running) return setRun(false); if (iteration >= maxIt()) await reset(); setRun(true); loop(); };
$('step').onclick = () => { setRun(false); step(1); };
$('reset').onclick = reset; $('ds').onchange = reset; $('seed').onchange = reset;
$('speed').oninput = e => $('speedV').textContent = e.target.value + ' it/s';
$('bGo').onclick = batch;
const ro = new ResizeObserver(() => { chartsDirty = true; }); ro.observe($('g1'));
(async () => {
  try { cfg = await api('/api/config'); } catch (e) { return fail(e); }
  buildParams(); await reset(); requestAnimationFrame(frame);
})();
}
