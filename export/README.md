# Browser export

Everything the web demo needs from the analysis, with no dependencies.

| File | What it is |
|---|---|
| `run.json` | Trial 35_17 in the sagittal plane (26 KB), written by `python -m stride.export` |
| `stride-run.ts` | Plain TypeScript loader and helpers: `loadRun`, `loopPose`, `loopSeries`, `contactState`, `strikesUntil`, `kneeFlexion`, `hipFlexion`, `angleAt`, `cadence`, `symmetryIndex`, `StepCounter` |
| `stride-run.test.ts` | Node test: the TypeScript output matches the Python reference values |
| `test_vectors.json` | Python reference values (poses at given times, angles, cadence) |

## run.json (`format: "stride-run/1"`)

Positions are integer millimetres, x forward, y up from the floor; times in seconds.

* `joints` (20 names) and `bones` (index pairs) describe the stick figure; `far_side` is the side away
  from the viewer (drawn dimmer).
* `trial`: the whole pass at 60 fps (`frames_mm`, n × joints × 2, x from the pelvis start) and its
  foot contacts (`t_on`/`t_off` are `null` when the contact started before or ended after the pass).
* `loop`: the first left stride made periodic. `frames_mm` are relative to a pelvis moving at
  `speed_m_s`, so `pose(t) = frame(t) + (speed · t, 0)` and one `period_s` later the runner is one
  `stride_length_m` ahead. `events` give foot strike and toe-off as fractions of the stride;
  `angles_deg`, `pelvis_y_mm` and `pelvis_tilt_deg` are per-frame series. The closure error (31 mm) was
  removed with a linear ramp.
* `metrics`: the group's means (subject 35), the speed-adjusted reference values for recreational
  runners (Malisoux et al. 2023), and the 23 measured steps (`steps.time_s`, `length_m`, `vo_m`, `side`).

## Use

```ts
import spec from './run.json';
import { loadRun, loopPose } from './stride-run.ts';

const run = loadRun(spec);
const pose = loopPose(run, t); // Float32Array [x0, y0, x1, y1, ...] in metres at time t
for (const [a, b] of run.bones) drawLine(pose[2 * a], pose[2 * a + 1], pose[2 * b], pose[2 * b + 1]);
```

## Test

```sh
node --test export/stride-run.test.ts   # Node >= 23.6 runs TypeScript directly
```
