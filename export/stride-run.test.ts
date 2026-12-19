// Node test: the TypeScript loader and helpers agree with the Python export (node --test).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  StepCounter, angleAt, cadence, contactState, hipFlexion, kneeFlexion, loadRun, loopPhase, loopPose,
  loopSeries, strikesUntil, symmetryIndex,
} from './stride-run.ts';
import type { RunSpec } from './stride-run.ts';

const dir = new URL('.', import.meta.url);
const spec: RunSpec = JSON.parse(readFileSync(new URL('run.json', dir), 'utf8'));
const vec = JSON.parse(readFileSync(new URL('test_vectors.json', dir), 'utf8'));
const run = loadRun(spec);

test('loader decodes the run', () => {
  assert.equal(run.J, spec.joints.length);
  assert.equal(run.loop.length, run.N * run.J * 2);
  assert.ok(run.T > 0.5 && run.T < 1.0, 'one running stride lasts 0.5-1 s');
  assert.ok(run.v > 2.5 && run.v < 5, 'running speed in m/s');
  const pelvis = run.index['pelvis'];
  assert.ok(Math.abs(run.loop[2 * pelvis]) < 0.01, 'loop x is relative to the pelvis');
  assert.ok(run.loop[2 * pelvis + 1] > 0.8 && run.loop[2 * pelvis + 1] < 1.2, 'pelvis about 1 m above the floor');
  assert.throws(() => loadRun({ ...spec, format: 'other' }));
});

test('loopPose matches the Python reference', () => {
  for (const p of vec.poses) {
    const pose = loopPose(run, p.t);
    p.xy.forEach(([x, y]: [number, number], j: number) => {
      assert.ok(Math.abs(pose[2 * j] - x) < 1e-5, `x of joint ${j} at t=${p.t}`);
      assert.ok(Math.abs(pose[2 * j + 1] - y) < 1e-5, `y of joint ${j} at t=${p.t}`);
    });
  }
});

test('the loop is periodic: one period later the runner is one stride ahead', () => {
  const a = loopPose(run, 0.123);
  const b = loopPose(run, 0.123 + run.T);
  for (let j = 0; j < run.J; j++) {
    assert.ok(Math.abs(b[2 * j] - a[2 * j] - run.L) < 1e-4);
    assert.ok(Math.abs(b[2 * j + 1] - a[2 * j + 1]) < 1e-6);
  }
  assert.ok(Math.abs(loopPhase(run, 2.5 * run.T) - 0.5) < 1e-9);
  assert.ok(Math.abs(loopPhase(run, -0.25 * run.T) - 0.75) < 1e-9);
});

test('knee and hip angles from points match the exported angles', () => {
  for (const k of vec.knee_from_points) {
    const pose = loopPose(run, (k.frame / run.N) * run.T);
    assert.ok(Math.abs(kneeFlexion(run, pose, k.side) - k.deg) < 0.6, `knee ${k.side} frame ${k.frame}`);
  }
  for (let i = 0; i < run.N; i += 7) {
    const t = (i / run.N) * run.T;
    const pose = loopPose(run, t);
    const tilt = loopSeries(run, spec.loop.pelvis_tilt_deg, t);
    assert.ok(Math.abs(hipFlexion(run, pose, 'l', tilt) - spec.loop.angles_deg.l.hip[i]) < 0.6);
  }
});

test('contacts and strikes follow the exported events', () => {
  const l = spec.loop.events.find((e) => e.side === 'l')!;
  assert.equal(l.on, 0);
  assert.equal(contactState(run, 0.01).l, true);
  assert.equal(contactState(run, (l.off + 0.48) / 2).l, false);
  const flight = (l.off + spec.loop.events.find((e) => e.side === 'r')!.on) / 2;
  const st = contactState(run, flight);
  assert.ok(!st.l && !st.r, 'flight phase: both feet in the air');
  const s = strikesUntil(run, 3 * run.T - 1e-9);
  assert.equal(s.length, 6);
  assert.deepEqual(s.map((k) => k.side), ['l', 'r', 'l', 'r', 'l', 'r']);
  const strideFromFeet = s[2].x - s[0].x;
  assert.ok(Math.abs(strideFromFeet - run.L) < 0.05, 'foot positions are one stride apart');
});

test('metric helpers', () => {
  assert.ok(Math.abs(cadence(spec.metrics.steps.time_s) - vec.cadence_spm) < 1e-6);
  assert.ok(Math.abs(cadence(spec.metrics.steps.time_s) - spec.metrics.cadence_spm) < 1.5);
  for (const s of vec.symmetry_index) assert.ok(Math.abs(symmetryIndex(s.l, s.r) - s.si) < 1e-5);
  assert.equal(symmetryIndex(1, 1), 0);
  assert.ok(Math.abs(angleAt(0, 1, 0, 0, 1, 0) - 90) < 1e-9);
  assert.ok(Math.abs(angleAt(0, 1, 0, 0, 0, -1) - 180) < 1e-9);
  assert.ok(Number.isNaN(cadence([])));
});

test('StepCounter recovers the cadence of a noisy alternating signal', () => {
  const sc = new StepCounter({ window: 6 });
  const stepsPerMin = 168;
  const fStride = stepsPerMin / 120; // two steps per stride oscillation
  let seed = 1;
  const noise = () => ((seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5) * 0.02;
  let c = NaN;
  for (let i = 0; i < 30 * 10; i++) {
    const t = i / 30; // 30 fps camera
    c = sc.push(t, 0.1 * Math.sin(2 * Math.PI * fStride * t) + noise());
  }
  assert.ok(Math.abs(c - stepsPerMin) < 3, `cadence ${c}`);
  assert.ok(Math.abs(sc.steps - 28) <= 1, `steps ${sc.steps}`); // 10 s at 168 steps/min
  sc.reset();
  assert.ok(Number.isNaN(sc.cadence()));
});
