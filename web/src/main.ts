// Stride demo: scroll-driven chronophotography of a real CMU running stride, with an analysis layer.
// Plain TypeScript, bundled with `bun build`. No framework, no network requests (the run is bundled).

import specJson from '../../export/run.json';
import {
  type RunSpec, type Side, type Strike,
  contactState, hipFlexion, kneeFlexion, loadRun, loopPhase, loopPose, loopSeries, strikesUntil,
} from '../../export/stride-run.ts';

const spec = specJson as unknown as RunSpec;
const run = loadRun(spec);
const M = spec.metrics;
const steps = M.steps;
const NEAR: Side = run.farSide === 'l' ? 'r' : 'l';
const J = (name: string) => 2 * run.index[name];

// ------------------------------------------------------------------ tuning
const DURATION = 3.9; // s of running over the whole scroll section (about 5 strides, 21 steps)
const GHOST_DT = 0.07; // s between exposures
const GHOSTS = 13; // exposures in the trail (about 0.9 s, a little more than one stride)
const EASE_TAU = 0.16; // s, time constant of the scroll smoothing
const RUNNER_HEIGHT = 1.78; // m, used for framing

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};

const reduceQuery = matchMedia('(prefers-reduced-motion: reduce)');
let reduced = reduceQuery.matches;

// ------------------------------------------------------------------ canvas setup
const wrap = $<HTMLDivElement>('stage-wrap');
const canvas = $<HTMLCanvasElement>('stage-canvas');
const ctx = canvas.getContext('2d', { alpha: false })!;
const section = $<HTMLElement>('run');
const counters = $<HTMLDivElement>('counters');
const captions = Array.from(document.querySelectorAll<HTMLElement>('.caption'));
let W = 0, H = 0, DPR = 1;

const traces = {
  cadence: $<HTMLCanvasElement>('t-cadence'),
  stride: $<HTMLCanvasElement>('t-stride'),
  bounce: $<HTMLCanvasElement>('t-bounce'),
};

function sizeCanvas(c: HTMLCanvasElement): [number, number] {
  const r = c.getBoundingClientRect();
  const w = Math.max(1, Math.round(r.width * DPR)), h = Math.max(1, Math.round(r.height * DPR));
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  return [r.width, r.height];
}

function resize() {
  DPR = Math.min(window.devicePixelRatio || 1, 2);
  [W, H] = sizeCanvas(canvas);
  for (const c of Object.values(traces)) sizeCanvas(c);
  needsDraw = true;
  kick();
}

// ------------------------------------------------------------------ framing
interface View { scale: number; camX: number; groundY: number }

function frame(t: number): View {
  const narrow = W < 720;
  const scale = Math.min((H * (narrow ? 0.58 : 0.6)) / RUNNER_HEIGHT, W / (narrow ? 2.4 : 3.0));
  const groundY = H * 0.9;
  // the camera tracks the runner, who drifts from 32 % to 70 % of the width over the section
  const p = clamp(t / DURATION);
  const anchor = 0.32 + 0.38 * (p * p * (3 - 2 * p));
  const pelvisX = run.v * t;
  return { scale, camX: pelvisX - (anchor * W) / scale, groundY };
}

function frameStatic(t0: number, t1: number): View {
  // fit the whole still into the canvas
  const span = run.v * (t1 - t0) + 1.6;
  const scale = Math.min((H * 0.72) / RUNNER_HEIGHT, (W * 0.92) / span);
  const groundY = H * 0.9;
  const mid = run.v * (t0 + t1) / 2 + 0.15;
  return { scale, camX: mid - W / 2 / scale, groundY };
}

const sx = (v: View, x: number) => (x - v.camX) * v.scale;
const sy = (v: View, y: number) => v.groundY - y * v.scale;

// ------------------------------------------------------------------ drawing
const pose = new Float32Array(run.J * 2);
const farBone = run.bones.map(([a, b]) => run.joints[a].startsWith(run.farSide) || run.joints[b].startsWith(run.farSide));

function drawFigure(v: View, p: Float32Array, alpha: number, width: number) {
  ctx.lineWidth = width;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  for (const pass of [true, false]) { // far limbs first, dimmer
    ctx.strokeStyle = `rgba(255,255,255,${(pass ? 0.42 : 1) * alpha})`;
    ctx.beginPath();
    run.bones.forEach(([a, b], i) => {
      if (farBone[i] !== pass) return;
      ctx.moveTo(sx(v, p[2 * a]), sy(v, p[2 * a + 1]));
      ctx.lineTo(sx(v, p[2 * b]), sy(v, p[2 * b + 1]));
    });
    ctx.stroke();
  }
  // head: a small circle around the head joint
  const hx = p[J('head')], hy = p[J('head') + 1];
  ctx.strokeStyle = `rgba(255,255,255,${alpha})`;
  ctx.beginPath();
  ctx.arc(sx(v, hx), sy(v, hy - 0.01), 0.058 * v.scale, 0, Math.PI * 2);
  ctx.stroke();
}

function drawGround(v: View, a: number) {
  ctx.strokeStyle = `rgba(255,255,255,${0.22 + 0.2 * a})`;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(0, Math.round(v.groundY) + 0.5);
  ctx.lineTo(W, Math.round(v.groundY) + 0.5);
  ctx.stroke();
}

const strikes: Strike[] = [];

function drawStrikes(v: View, t: number, a: number) {
  if (a <= 0.001) return;
  strikesUntil(run, t, strikes);
  const y = Math.round(v.groundY) + 0.5;
  ctx.font = `500 10px ui-sans-serif, system-ui, sans-serif`;
  ctx.textAlign = 'center';
  for (const s of strikes) {
    const x = sx(v, s.x);
    if (x < -40 || x > W + 40) continue;
    const grow = smooth(0, 0.09, t - s.t); // the tick draws itself just after the strike
    const half = 9 * grow;
    ctx.strokeStyle = `rgba(255,255,255,${a})`;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(x - half, y + 3);
    ctx.lineTo(x + half, y + 3);
    ctx.stroke();
    ctx.fillStyle = `rgba(255,255,255,${0.55 * a * grow})`;
    ctx.fillText(s.side === 'l' ? 'L' : 'R', x, y + 20);
  }
}

function arc(cx: number, cy: number, r: number, a0: number, a1: number) {
  // angles measured from straight down, + forward (screen: x right, y down)
  const toCanvas = (a: number) => Math.PI / 2 - a; // down = +pi/2 in canvas space, forward = 0
  const s = toCanvas(a0), e = toCanvas(a1);
  ctx.beginPath();
  ctx.arc(cx, cy, r, s, e, e < s); // canvas angles grow clockwise: take the short way
  ctx.stroke();
}

function drawAngles(v: View, p: Float32Array, t: number, a: number) {
  if (a <= 0.001) return;
  const side = NEAR;
  const hip = J(side + 'hip'), knee = J(side + 'knee'), ankle = J(side + 'ankle');
  const hx = sx(v, p[hip]), hy = sy(v, p[hip + 1]);
  const kx = sx(v, p[knee]), ky = sy(v, p[knee + 1]);
  const ax = sx(v, p[ankle]), ay = sy(v, p[ankle + 1]);
  const thigh = Math.atan2(kx - hx, ky - hy); // from straight down, + forward
  const shank = Math.atan2(ax - kx, ay - ky);
  const tilt = loopSeries(run, spec.loop.pelvis_tilt_deg, t);
  const kneeDeg = kneeFlexion(run, p, side);
  const hipDeg = hipFlexion(run, p, side, tilt);
  const r = Math.max(20, 0.19 * v.scale);
  ctx.lineWidth = 1;
  ctx.strokeStyle = `rgba(255,255,255,${0.45 * a})`;
  ctx.setLineDash([2, 3]);
  // thigh line continued past the knee, and the pelvis axis below the hip
  ctx.beginPath();
  ctx.moveTo(kx, ky);
  ctx.lineTo(kx + Math.sin(thigh) * r * 1.5, ky + Math.cos(thigh) * r * 1.5);
  const pel = (tilt * Math.PI) / 180;
  ctx.moveTo(hx, hy);
  ctx.lineTo(hx + Math.sin(pel) * r * 1.9, hy + Math.cos(pel) * r * 1.9);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.strokeStyle = `rgba(255,255,255,${0.95 * a})`;
  ctx.lineWidth = 1.25;
  arc(kx, ky, r, thigh, shank);
  arc(hx, hy, r * 1.35, pel, thigh);
  // labels in a column right of the figure, joined to their arcs by hairlines
  let maxX = -Infinity;
  for (let j = 0; j < run.J; j++) maxX = Math.max(maxX, sx(v, p[2 * j]));
  const colX = Math.min(W - 70, maxX + (W < 720 ? 22 : 40));
  const fmt = (d: number) => `${d < -0.5 ? '\u2212' : ''}${Math.abs(Math.round(d))}\u00b0`;
  const mid = (a0: number, a1: number) => (a0 + a1) / 2;
  const leaders: [number, number, number, string][] = [
    [hx + Math.sin(mid(pel, thigh)) * r * 1.35, hy + Math.cos(mid(pel, thigh)) * r * 1.35, hy, `hip ${fmt(hipDeg)}`],
    [kx + Math.sin(mid(thigh, shank)) * r, ky + Math.cos(mid(thigh, shank)) * r, ky + 10, `knee ${fmt(kneeDeg)}`],
  ];
  const fs = W < 720 ? 11 : 12;
  ctx.font = `400 ${fs}px ui-sans-serif, system-ui, sans-serif`;
  ctx.textAlign = 'left';
  ctx.lineWidth = 1;
  for (const [x0, y0, yl, label] of leaders) {
    ctx.strokeStyle = `rgba(255,255,255,${0.35 * a})`;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(colX - 6, yl);
    ctx.stroke();
    ctx.fillStyle = `rgba(255,255,255,${a})`;
    ctx.fillText(label, colX, yl + fs * 0.35);
  }
  // feet on the ground: a short bright bar under each planted foot
  const st = contactState(run, loopPhase(run, t));
  for (const s of ['l', 'r'] as Side[]) {
    if (!st[s]) continue;
    const bx = sx(v, (p[J(s + 'ankle')] + p[J(s + 'ball')]) / 2);
    ctx.strokeStyle = `rgba(255,255,255,${a})`;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(bx, Math.round(v.groundY) + 0.5, 4, 0, Math.PI * 2);
    ctx.stroke();
  }
}

// ------------------------------------------------------------------ counters
interface Counter { el: HTMLElement; shown: number; target: number; digits: number }
const C: Record<'cadence' | 'stride' | 'bounce', Counter> = {
  cadence: { el: $('v-cadence'), shown: NaN, target: NaN, digits: 0 },
  stride: { el: $('v-stride'), shown: NaN, target: NaN, digits: 2 },
  bounce: { el: $('v-bounce'), shown: NaN, target: NaN, digits: 1 },
};
const nSteps = steps.time_s.length;
const stepCadence = steps.time_s.map((s) => 60 / s);
const strideLen = steps.length_m.map((l, i) => l + steps.length_m[(i - 1 + nSteps) % nSteps]);

function setCounter(c: Counter, target: number, dt: number, instant: boolean) {
  c.target = target;
  if (Number.isNaN(target)) { c.shown = NaN; if (c.el.textContent !== '–') c.el.textContent = '–'; return; }
  c.shown = Number.isNaN(c.shown) || instant ? target : c.shown + (target - c.shown) * (1 - Math.exp(-dt / 0.2));
  const txt = c.shown.toFixed(c.digits);
  if (c.el.textContent !== txt) c.el.textContent = txt;
}

function sparkline(c: HTMLCanvasElement, values: number[], lo: number, hi: number, alpha: number, highlightLast = true) {
  const g = c.getContext('2d')!;
  const w = c.width / DPR, h = c.height / DPR;
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  g.clearRect(0, 0, w, h);
  g.strokeStyle = 'rgba(255,255,255,0.14)';
  g.lineWidth = 1;
  g.beginPath(); g.moveTo(0, h - 0.5); g.lineTo(w, h - 0.5); g.stroke();
  if (values.length < 1) return;
  const n = Math.max(values.length, 12);
  const step = w / (n - 1);
  const y = (val: number) => h - 3 - ((val - lo) / (hi - lo)) * (h - 8);
  g.strokeStyle = `rgba(255,255,255,${0.85 * alpha})`;
  g.lineWidth = 1.25;
  g.beginPath();
  values.forEach((val, i) => (i ? g.lineTo(i * step, y(val)) : g.moveTo(i * step, y(val))));
  g.stroke();
  if (highlightLast) {
    const i = values.length - 1;
    g.fillStyle = `rgba(255,255,255,${alpha})`;
    g.beginPath(); g.arc(i * step, y(values[i]), 2.2, 0, Math.PI * 2); g.fill();
  }
}

function bounceTrace(c: HTMLCanvasElement, t: number, alpha: number, span = 1.6) {
  const g = c.getContext('2d')!;
  const w = c.width / DPR, h = c.height / DPR;
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  g.clearRect(0, 0, w, h);
  const ys = spec.loop.pelvis_y_mm;
  const lo = Math.min(...ys) - 4, hi = Math.max(...ys) + 4;
  g.strokeStyle = 'rgba(255,255,255,0.14)';
  g.lineWidth = 1;
  g.beginPath(); g.moveTo(0, h - 0.5); g.lineTo(w, h - 0.5); g.stroke();
  g.strokeStyle = `rgba(255,255,255,${0.85 * alpha})`;
  g.lineWidth = 1.25;
  g.beginPath();
  const n = 64;
  for (let i = 0; i <= n; i++) {
    const tt = t - span + (span * i) / n;
    if (tt < 0) continue;
    const yy = h - 3 - ((loopSeries(run, ys, tt) - lo) / (hi - lo)) * (h - 8);
    const xx = (w * i) / n;
    if (i === 0 || t - span + (span * (i - 1)) / n < 0) g.moveTo(xx, yy); else g.lineTo(xx, yy);
  }
  g.stroke();
  const yNow = h - 3 - ((loopSeries(run, ys, t) - lo) / (hi - lo)) * (h - 8);
  g.fillStyle = `rgba(255,255,255,${alpha})`;
  g.beginPath(); g.arc(w, yNow, 2.2, 0, Math.PI * 2); g.fill();
}

function updateCounters(t: number, dt: number, alpha: number, instant = false) {
  strikesUntil(run, t, strikes);
  const k = strikes.length; // steps so far; the k-th strike shows the k-th measured step
  if (k === 0) {
    setCounter(C.cadence, NaN, dt, true);
    setCounter(C.stride, NaN, dt, true);
    setCounter(C.bounce, NaN, dt, true);
  } else {
    const i = (k - 1) % nSteps;
    setCounter(C.cadence, stepCadence[i], dt, instant);
    setCounter(C.stride, k >= 2 ? strideLen[i] : NaN, dt, instant);
    setCounter(C.bounce, steps.vo_m[i] * 100, dt, instant);
  }
  const hist = (arr: number[]) => Array.from({ length: Math.min(k, 24) }, (_, j) => arr[(k - Math.min(k, 24) + j) % nSteps]);
  sparkline(traces.cadence, hist(stepCadence), 140, 180, alpha);
  sparkline(traces.stride, k >= 2 ? hist(strideLen).slice(1) : [], 2.2, 2.8, alpha);
  bounceTrace(traces.bounce, t, alpha);
}

// ------------------------------------------------------------------ scroll-driven loop
let tTarget = 0, tShown = 0, analysis = 0, analysisTarget = 0, hover = false;
let needsDraw = true, running = false, last = 0, lastStep = -1;

function progress(): number {
  const r = section.getBoundingClientRect();
  const total = r.height - window.innerHeight;
  return total > 0 ? clamp(-r.top / total) : 0;
}

function drawFrame(t: number, a: number) {
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, W, H);
  const v = frame(t);
  drawGround(v, a);
  drawStrikes(v, t, a);
  for (let k = GHOSTS; k >= 1; k--) { // oldest first
    const tk = t - k * GHOST_DT;
    if (tk < 0) continue;
    const age = k / (GHOSTS + 1);
    loopPose(run, tk, pose);
    drawFigure(v, pose, 0.62 * Math.pow(1 - age, 1.7) * (1 - 0.35 * a), 1);
  }
  loopPose(run, t, pose);
  drawFigure(v, pose, 1, 1.7);
  drawAngles(v, pose, t, a);
}

function tick(now: number) {
  const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
  last = now;
  const p = progress();
  tTarget = p * DURATION;
  const k = 1 - Math.exp(-dt / EASE_TAU);
  tShown += (tTarget - tShown) * k;
  if (Math.abs(tTarget - tShown) < 1e-4) tShown = tTarget;
  analysisTarget = Math.max(smooth(0.2, 0.3, p), hover ? 1 : 0);
  analysis += (analysisTarget - analysis) * (1 - Math.exp(-dt / 0.25));
  if (Math.abs(analysisTarget - analysis) < 1e-3) analysis = analysisTarget;
  const counterAlpha = smooth(0.42, 0.52, p);
  counters.style.opacity = String(counterAlpha);
  const step = p < 0.27 ? 0 : p < 0.5 ? 1 : 2;
  if (step !== lastStep) {
    captions.forEach((c, i) => c.classList.toggle('on', i === step));
    lastStep = step;
  }
  drawFrame(tShown, analysis);
  updateCounters(tShown, dt, 1);
  const settled = tShown === tTarget && analysis === analysisTarget;
  if (settled && !needsDraw) { running = false; last = 0; return; }
  needsDraw = false;
  requestAnimationFrame(tick);
}

function kick() {
  if (reduced) { drawStatic(); return; }
  if (!running) { running = true; requestAnimationFrame(tick); }
}

// ------------------------------------------------------------------ reduced motion: a still
function drawStatic() {
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, W, H);
  const t0 = 0.0, t1 = 2 * run.T; // two strides
  const v = frameStatic(t0, t1);
  drawGround(v, 1);
  drawStrikes(v, t1, 1);
  const dtS = W < 720 ? 0.12 : 0.1;
  const n = Math.floor((t1 - t0) / dtS);
  for (let i = 0; i < n; i++) {
    loopPose(run, t0 + i * dtS, pose);
    drawFigure(v, pose, 0.25 + 0.5 * (i / n), 1);
  }
  loopPose(run, t1, pose);
  drawFigure(v, pose, 1, 1.7);
  drawAngles(v, pose, t1, 1);
  captions.forEach((c) => c.classList.add('on'));
  // counters: the measured means, traces: every measured step
  C.cadence.el.textContent = M.cadence_spm.toFixed(0);
  C.stride.el.textContent = M.stride_length_m.toFixed(2);
  C.bounce.el.textContent = (M.vertical_oscillation_m * 100).toFixed(1);
  sparkline(traces.cadence, stepCadence, 140, 180, 1, false);
  sparkline(traces.stride, strideLen.slice(1), 2.2, 2.8, 1, false);
  bounceTrace(traces.bounce, 3 * run.T, 1, 2 * run.T);
}

function applyMode() {
  reduced = reduceQuery.matches;
  document.documentElement.classList.toggle('static', reduced);
  resize();
}

// ------------------------------------------------------------------ numbers section
function fillNumbers() {
  const ref = (M as any).reference as Record<string, { mean: number; sd: number }>;
  const pm = (k: string, f: (x: number) => string) => (ref?.[k] ? `${f(ref[k].mean)} ± ${f(ref[k].sd)}` : '');
  const rows: [string, string, string, string][] = [
    ['Speed', `${M.speed_m_s.toFixed(2)} m/s`, '', `${(M.speed_m_s * 3.6).toFixed(1)} km/h, an easy-to-steady pace`],
    ['Cadence', `${M.cadence_spm.toFixed(0)} steps/min`, pm('cadence_spm', (x) => x.toFixed(0)), 'Low end of the typical range at this speed'],
    ['Step length', `${M.step_length_m.toFixed(2)} m`, pm('step_length_m', (x) => x.toFixed(2)), 'Long steps make up for the low cadence'],
    ['Ground contact', `${Math.round(M.contact_time_s * 1000)} ms`, pm('contact_time_s', (x) => String(Math.round(x * 1000))), 'From foot kinematics; sensitive to the threshold'],
    ['Duty factor', `${Math.round(M.duty_factor * 100)} %`, pm('duty_factor', (x) => String(Math.round(x * 100))), 'Share of the stride on the ground'],
    ['Vertical bounce', `${(M.vertical_oscillation_m * 100).toFixed(1)} cm`, pm('vertical_oscillation_m', (x) => (x * 100).toFixed(1)), 'Pelvis, not centre of mass'],
    ['Peak knee flexion, swing', `${Math.round(M.knee_peak_swing_deg)}°`, '≈ 90°', 'Novacheck 1998, running'],
  ];
  const tb = document.querySelector('#numbers-table tbody')!;
  tb.innerHTML = rows.map(([a, b, c, d]) => `<tr><td>${a}</td><td class="v">${b}</td><td class="r">${c}</td><td class="c">${d}</td></tr>`).join('');
  $('numbers-intro').textContent = `${M.label}: ${M.n_steps} steps pooled over ten passes through a 3 × 8 m capture volume. ` +
    `“Typical” is the mean ± SD of 860 recreational runners (Malisoux et al. 2023), adjusted to this speed.`;
  $('trial-id').textContent = spec.source.trial;
  $('n-cadence').textContent = `mean ${M.cadence_spm.toFixed(0)} ± ${M.cadence_sd.toFixed(0)}`;
  $('n-stride').textContent = `mean ${M.stride_length_m.toFixed(2)} m`;
  $('n-bounce').textContent = `pelvis, mean ${(M.vertical_oscillation_m * 100).toFixed(1)} cm per step`;
}

// ------------------------------------------------------------------ camera (lazy)
function setupCamera() {
  const btn = $<HTMLButtonElement>('cam-button');
  const panel = $<HTMLDivElement>('cam-panel');
  const status = $<HTMLDivElement>('cam-status');
  let stop: (() => void) | null = null;
  btn.addEventListener('click', async () => {
    if (stop) { stop(); stop = null; btn.textContent = 'Try it with your camera'; status.textContent = 'Camera off.'; return; }
    btn.disabled = true;
    panel.classList.add('open');
    try {
      const mod = await import('./webcam.ts');
      (window as any).__strideCam = mod.stats; // read by the automated camera check
      stop = await mod.startCamera({
        canvas: $<HTMLCanvasElement>('cam-canvas'),
        cadence: $('cam-cadence'),
        knee: $('cam-knee'),
        status: (s: string) => (status.textContent = s),
      });
      btn.textContent = 'Stop the camera';
    } catch (e) {
      status.textContent = `The camera could not start: ${(e as Error).message}`;
    } finally {
      btn.disabled = false;
    }
  });
}

// ------------------------------------------------------------------ boot
function boot() {
  fillNumbers();
  applyMode();
  reduceQuery.addEventListener('change', applyMode);
  window.addEventListener('scroll', () => { if (!reduced) kick(); }, { passive: true });
  new ResizeObserver(() => resize()).observe(wrap);
  window.addEventListener('resize', resize);
  if (matchMedia('(hover: hover)').matches) {
    wrap.addEventListener('pointerenter', () => { hover = true; kick(); });
    wrap.addEventListener('pointerleave', () => { hover = false; kick(); });
  }
  const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && e.target.classList.add('in')), { threshold: 0.12 });
  document.querySelectorAll('.reveal').forEach((el) => io.observe(el));
  setupCamera();
}

boot();
