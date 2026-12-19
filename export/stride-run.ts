// Plain TypeScript loader and helpers for the exported run (export/run.json). No dependencies.
// Used by the web demo (web/src) and tested in Node (stride-run.test.ts). Node >= 23.6 runs it as is.
//
// Coordinates: metres, x forward, y up from the floor. Times: seconds.

export type Side = 'l' | 'r';

export interface RunSpec {
  format: string;
  source: { database: string; trial: string; description: string; acknowledgment: string };
  joints: string[];
  bones: [number, number][];
  far_side: Side;
  trial: {
    fps: number;
    n: number;
    frames_mm: number[];
    contacts: { side: Side; t_on: number | null; t_off: number | null; x: number }[];
  };
  loop: {
    N: number;
    period_s: number;
    stride_length_m: number;
    speed_m_s: number;
    frames_mm: number[];
    events: { side: Side; on: number; off: number }[];
    angles_deg: Record<Side, { hip: number[]; knee: number[]; ankle: number[] }>;
    pelvis_y_mm: number[];
    pelvis_tilt_deg: number[];
    closure_mm: { max_abs: number };
  };
  metrics: {
    group: string;
    label: string;
    speed_m_s: number;
    cadence_spm: number;
    cadence_sd: number;
    stride_length_m: number;
    step_length_m: number;
    contact_time_s: number;
    flight_time_s: number;
    duty_factor: number;
    vertical_oscillation_m: number;
    knee_peak_swing_deg: number;
    knee_peak_stance_deg: number;
    n_steps: number;
    steps: { time_s: number[]; length_m: number[]; vo_m: number[]; side: Side[] };
  };
}

export interface Strike {
  t: number; // s
  side: Side;
  x: number; // m, forward position of the planted foot (ball)
}

export interface Run {
  spec: RunSpec;
  joints: string[];
  index: Record<string, number>;
  bones: [number, number][];
  J: number;
  farSide: Side;
  N: number; // frames in the loop
  T: number; // loop period (one stride), s
  L: number; // stride length, m
  v: number; // speed, m/s
  loop: Float32Array; // N * J * 2, pelvis-relative x, absolute y
  trial: Float32Array; // n * J * 2
  trialFps: number;
  trialN: number;
}

export function loadRun(spec: RunSpec): Run {
  if (spec.format !== 'stride-run/1') throw new Error(`unknown run format ${spec.format}`);
  const J = spec.joints.length;
  const { N } = spec.loop;
  if (spec.loop.frames_mm.length !== N * J * 2) throw new Error('loop frames have the wrong length');
  if (spec.trial.frames_mm.length !== spec.trial.n * J * 2) throw new Error('trial frames have the wrong length');
  const index: Record<string, number> = {};
  spec.joints.forEach((j, i) => (index[j] = i));
  const toM = (a: number[]) => Float32Array.from(a, (v) => v / 1000);
  return {
    spec,
    joints: spec.joints,
    index,
    bones: spec.bones,
    J,
    farSide: spec.far_side,
    N,
    T: spec.loop.period_s,
    L: spec.loop.stride_length_m,
    v: spec.loop.stride_length_m / spec.loop.period_s,
    loop: toM(spec.loop.frames_mm),
    trial: toM(spec.trial.frames_mm),
    trialFps: spec.trial.fps,
    trialN: spec.trial.n,
  };
}

/** Position in the loop for time t: frame index i0, next frame i1 and blend f in [0, 1). */
function loopSlot(run: Run, t: number): [number, number, number] {
  const u = (t / run.T) * run.N;
  const k = Math.floor(u);
  const i0 = ((k % run.N) + run.N) % run.N;
  return [i0, (i0 + 1) % run.N, u - k];
}

/** Phase in the stride, 0 at the left foot strike, in [0, 1). */
export function loopPhase(run: Run, t: number): number {
  const p = (t / run.T) % 1;
  return p < 0 ? p + 1 : p;
}

/** Pose at time t (s): J joints as [x0, y0, x1, y1, ...], the pelvis moving forward at run.v. */
export function loopPose(run: Run, t: number, out = new Float32Array(run.J * 2)): Float32Array {
  const [i0, i1, f] = loopSlot(run, t);
  const a = i0 * run.J * 2;
  const b = i1 * run.J * 2;
  const dx = run.v * t;
  for (let j = 0; j < run.J * 2; j += 2) {
    out[j] = run.loop[a + j] + (run.loop[b + j] - run.loop[a + j]) * f + dx;
    out[j + 1] = run.loop[a + j + 1] + (run.loop[b + j + 1] - run.loop[a + j + 1]) * f;
  }
  return out;
}

/** A per-frame loop series (angles, pelvis height...) interpolated at time t. */
export function loopSeries(run: Run, series: number[], t: number): number {
  const [i0, i1, f] = loopSlot(run, t);
  return series[i0] + (series[i1] - series[i0]) * f;
}

/** Which feet are on the ground at a loop phase. */
export function contactState(run: Run, phase: number): Record<Side, boolean> {
  const s = { l: false, r: false };
  for (const e of run.spec.loop.events) {
    const on = e.off >= e.on ? phase >= e.on && phase < e.off : phase >= e.on || phase < e.off;
    if (on) s[e.side] = true;
  }
  return s;
}

/** Foot strikes with 0 <= t <= tEnd, in time order, with the planted foot's forward position. */
export function strikesUntil(run: Run, tEnd: number, out: Strike[] = []): Strike[] {
  out.length = 0;
  const ev = run.spec.loop.events;
  const ball = { l: run.index['lball'], r: run.index['rball'] };
  const pose = new Float32Array(run.J * 2);
  for (let c = 0; c * run.T <= tEnd; c++) {
    for (const e of ev) {
      const t = (c + e.on) * run.T;
      if (t > tEnd) continue;
      // forward position of the ball at mid-contact (the foot is planted then)
      const mid = (c + (e.on + (e.off >= e.on ? e.off : e.off + 1)) / 2) * run.T;
      loopPose(run, mid, pose);
      out.push({ t, side: e.side, x: pose[2 * ball[e.side]] });
    }
  }
  return out.sort((a, b) => a.t - b.t);
}

/** Angle (degrees) of a segment from straight down, + toward forward. */
export function segmentAngle(dx: number, dy: number): number {
  return (Math.atan2(dx, -dy) * 180) / Math.PI;
}

function wrap180(a: number): number {
  return ((((a + 180) % 360) + 360) % 360) - 180;
}

/** Knee flexion (degrees) from a pose: thigh angle minus shank angle, 0 = straight leg. */
export function kneeFlexion(run: Run, pose: Float32Array, side: Side): number {
  const h = 2 * run.index[side + 'hip'];
  const k = 2 * run.index[side + 'knee'];
  const a = 2 * run.index[side + 'ankle'];
  const th = segmentAngle(pose[k] - pose[h], pose[k + 1] - pose[h + 1]);
  const sh = segmentAngle(pose[a] - pose[k], pose[a + 1] - pose[k + 1]);
  return wrap180(th - sh);
}

/** Hip flexion (degrees): thigh relative to the pelvis's down axis (tilt in degrees, + forward). */
export function hipFlexion(run: Run, pose: Float32Array, side: Side, pelvisTiltDeg: number): number {
  const h = 2 * run.index[side + 'hip'];
  const k = 2 * run.index[side + 'knee'];
  return wrap180(segmentAngle(pose[k] - pose[h], pose[k + 1] - pose[h + 1]) - pelvisTiltDeg);
}

/** Angle ABC (degrees) between BA and BC, for 2D points; 180 = straight. */
export function angleAt(ax: number, ay: number, bx: number, by: number, cx: number, cy: number): number {
  const ux = ax - bx, uy = ay - by, vx = cx - bx, vy = cy - by;
  const c = (ux * vx + uy * vy) / (Math.hypot(ux, uy) * Math.hypot(vx, vy) || 1);
  return (Math.acos(Math.max(-1, Math.min(1, c))) * 180) / Math.PI;
}

/** Cadence (steps per minute) from step times (s). */
export function cadence(stepTimes: number[]): number {
  if (!stepTimes.length) return NaN;
  return 60 / (stepTimes.reduce((a, b) => a + b, 0) / stepTimes.length);
}

/** Symmetry index (Robinson et al. 1987), percent: 100 (L - R) / ((L + R) / 2). */
export function symmetryIndex(left: number, right: number): number {
  return (100 * (left - right)) / (0.5 * (left + right));
}

/**
 * Live cadence from a noisy per-frame signal that changes sign once per step, such as the height
 * difference between the left and right ankle (camera mode). Zero crossings with hysteresis count
 * steps; cadence is the step rate over a sliding window.
 */
export class StepCounter {
  private times: number[] = [];
  private state = 0; // -1 below, +1 above, 0 unknown
  private smooth = NaN;
  readonly window: number;
  readonly hysteresis: number;
  readonly alpha: number;
  steps = 0;

  constructor(opts: { window?: number; hysteresis?: number; alpha?: number } = {}) {
    this.window = opts.window ?? 6; // s
    this.hysteresis = opts.hysteresis ?? 0.02; // in the signal's units
    this.alpha = opts.alpha ?? 0.5; // exponential smoothing of the signal
  }

  /** Add one sample (time in s); returns the current cadence in steps/min, or NaN if not enough steps yet. */
  push(t: number, value: number): number {
    this.smooth = Number.isNaN(this.smooth) ? value : this.smooth + this.alpha * (value - this.smooth);
    const s = this.smooth > this.hysteresis ? 1 : this.smooth < -this.hysteresis ? -1 : this.state;
    if (this.state !== 0 && s !== this.state) {
      this.times.push(t);
      this.steps++;
    }
    this.state = s;
    while (this.times.length && this.times[0] < t - this.window) this.times.shift();
    return this.cadence();
  }

  cadence(): number {
    const n = this.times.length;
    if (n < 3) return NaN;
    const span = this.times[n - 1] - this.times[0];
    return span > 0 ? (60 * (n - 1)) / span : NaN;
  }

  reset(): void {
    this.times = [];
    this.state = 0;
    this.smooth = NaN;
    this.steps = 0;
  }
}
