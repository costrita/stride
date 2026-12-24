# Stride

Running looks simple until you measure it. Each foot is on the ground for about a fifth of a
second, the body flies for another sixth, and the pelvis rises and falls by the height of a hand
at every step. This project measures that from real motion capture. It reads raw recordings of
people running, rebuilds their skeletons and finds every foot strike, then measures cadence,
stride, contact and flight times, vertical oscillation, joint angles and left–right symmetry.
The numbers are compared with published values for recreational runners.

![chronophotography](graphs/chronophotography.png)
One stride of CMU subject 35, a pose every 100 ms, drawn in the manner of Étienne-Jules Marey's
chronophotographs. Motion data: CMU Graphics Lab Motion Capture Database
([mocap.cs.cmu.edu](http://mocap.cs.cmu.edu)), trial 35_17.

The same data drives a web animation, the prototype of a figure for costrita.com. A white skeleton
runs across a black page as you scroll, leaving a stroboscopic trail. Then the analysis appears:
angle arcs, foot strikes on the ground line, and live counters. An optional camera mode
estimates your own pose in the browser and never uploads anything.

The science behind it: [Gait analysis](https://en.wikipedia.org/wiki/Gait_analysis),
[Chronophotography](https://en.wikipedia.org/wiki/Chronophotography),
[Novacheck 1998, *The biomechanics of running*](https://doi.org/10.1016/S0966-6362(97)00038-6),
[Forward kinematics](https://en.wikipedia.org/wiki/Forward_kinematics),
[BlazePose](https://arxiv.org/abs/2006.10204).
The problem: [below](#the-problem).
The solution: [`stride/`](stride/) (parser, kinematics, gait events, metrics, figures, export) and [`web/`](web/) (the demo).
The graphs associated with the solution: [`graphs/`](graphs/).
Language-neutral SVGs of the same figures, for translation: `make plots-svg` writes [`graphs/svg/`](graphs/svg/), text kept as `<text>` keyed in `data-i18n`, keys and English text in [`graphs/svg/texts.json`](graphs/svg/texts.json).
The report: [`docs/report.pdf`](docs/report.pdf) ([Markdown version](docs/report.md)).

## The problem

1. Read the CMU motion-capture files (ASF skeleton + AMC joint angles), convert their length
   units correctly and compute every joint position in metres.
2. Find the foot strikes and toe-offs with no force plate, from the motion of the feet alone.
3. Measure the running gait: cadence, step and stride length, speed, ground contact and flight
   time, duty factor, vertical oscillation of the pelvis, hip, knee and ankle angles over the gait
   cycle, stride-to-stride variability and left–right symmetry.
4. Compare the runners with each other and with typical values for recreational running.
5. Export one stride for the browser and build the site animation: a scroll-driven
   chronophotograph with an analysis layer, a still version for `prefers-reduced-motion`, and an
   optional on-device camera mode. It must work offline and make no request outside the site.

## The solution

| Step | Code |
|---|---|
| Download the trials, check SHA-256 | [`stride/fetch.py`](stride/fetch.py) |
| ASF/AMC parser, forward kinematics, units | [`stride/asf.py`](stride/asf.py) |
| Sagittal projection, 12 Hz zero-lag filter, resampling, joint angles | [`stride/kinematics.py`](stride/kinematics.py) |
| Foot contacts, steps, strides, gait cycles, symmetry index | [`stride/gait.py`](stride/gait.py) |
| Analysis of every group, literature comparison, threshold sensitivity | [`stride/analyse.py`](stride/analyse.py) |
| Figures | [`stride/plots.py`](stride/plots.py) |
| Browser export (JSON) and plain-TypeScript loader | [`stride/export.py`](stride/export.py), [`export/`](export/) |
| Web demo (Bun, no framework) and camera mode | [`web/`](web/) |
| Report (Typst source, compiled to PDF) | [`docs/report.typ`](docs/report.typ), [`stride/report.py`](stride/report.py) |
| Tests: FK, units, limb lengths, angles, events on a synthetic run, TS vs Python | [`tests/`](tests/), [`export/stride-run.test.ts`](export/stride-run.test.ts) |

**Units.** CMU writes lengths and root translations in inches times the `:units length 0.45` of
the ASF header, so metres = file units × (1 / 0.45) × 2.54 / 100 = 0.056444
([CMU FAQ](http://mocap.cs.cmu.edu/faqs.php)). The factor is derived from each header.

**Foot contacts without a force plate.** The CMU skeleton has an ankle and a ball of the foot, but
no heel. A foot is on the ground while the slower of its two landmarks moves slower than 1 m/s, near
the floor. Strike and toe-off are the threshold crossings, interpolated between frames. Every metric
is recomputed for thresholds of 0.6–1.4 m/s: cadence does not move, contact time does (see below).

**Trials.** All clean straight runs of three subjects: 09 (10 passes, 3.5 m/s), 35 (10 passes,
3.4 m/s) and 16 (2 passes at 2.7 m/s, 2 at 4.1 m/s). Each pass through the 3 × 8 m capture
volume lasts 1.1–1.6 s and holds at most two strides, so strides are pooled over a subject's passes.

## Graphs

| | |
|---|---|
| ![joint angles](graphs/joint_angles.png) | ![gait diagram](graphs/gait_diagram.png) |
| **Joint angles over the gait cycle**, mean ± SD over cycles. Knee flexes about 45° to absorb the landing and 105–111° in swing; toe-off (vertical lines) at 27–31 % of the cycle. | **Gait diagram** of the 20 passes of subjects 09 and 35: when each foot is on the ground, with flight phases between. |
| ![vertical oscillation](graphs/vertical_oscillation.png) | ![variability](graphs/variability.png) |
| **Vertical oscillation.** The pelvis is lowest at mid-stance and highest in flight: 8–9 cm per step, against 7.7 ± 1.2 cm for the centre of mass of recreational runners. | **Stride-to-stride variability.** Stride time and length vary by 2–3 %, contact time by 5–9 %. |
| ![speed relations](graphs/speed_relations.png) | ![sensitivity](graphs/sensitivity.png) |
| **Cadence and step length against speed**, per pass, with the recreational reference. Both main subjects take fewer, longer steps than typical. | **Sensitivity to the contact threshold.** Cadence is unaffected, contact time and duty factor are not. |

## Results and conclusion

Full numbers in [`results/metrics.json`](results/metrics.json). Mean ± SD over steps, strides or
contacts. The reference is 860 recreational runners
([Malisoux et al. 2023](https://doi.org/10.1177/23259671231204629)), with means shifted to the same
speed along their regression slopes.

| | Subject 09 | Subject 35 | Recreational reference (at S35's speed) |
|---|---|---|---|
| Speed | 3.52 ± 0.06 m/s | 3.37 ± 0.14 m/s | |
| Cadence | 159.0 ± 3.4 steps/min | 162.1 ± 5.8 steps/min | 171 ± 9 |
| Step length | 1.33 ± 0.03 m | 1.26 ± 0.04 m | 1.19 ± 0.14 |
| Stride length | 2.67 ± 0.06 m | 2.51 ± 0.08 m | |
| Ground contact | 210 ± 10 ms | 218 ± 19 ms | 250 ± 35 |
| Flight | 168 ± 10 ms | 149 ± 13 ms | |
| Duty factor | 28.1 ± 1.4 % | 30.0 ± 1.6 % | 35 ± 4 |
| Vertical oscillation (pelvis) | 8.4 ± 1.0 cm | 9.1 ± 0.9 cm | 7.7 ± 1.2 (centre of mass) |
| Knee flexion, peak in stance / swing | 44° / 111° | 50° / 105° | about 45° / 90° (Novacheck 1998) |
| Symmetry index, step time / step length | 0.8 % / −0.6 % | 1.7 % / −1.1 % | |

* **The rhythm is robust.** Cadence, step and stride length, speed and vertical oscillation are
  consistent from stride to stride (stride time CV 2–3 %). Cadence changes by less than 1
  step/min across every contact threshold tried.
* **These runners take few, long steps and bounce.** Their cadence is 159–162 steps/min, about one
  SD below recreational runners at the same speed. [Heiderscheit et al. 2011](https://doi.org/10.1249/MSS.0b013e3181ebedf4)
  found a preferred 172.6 ± 8.8 steps/min at a slower 2.9 m/s. Step length is half an SD above the
  reference, and vertical oscillation 8–9 cm. Subject 16 shows how speed is gained: from
  2.7 to 4.1 m/s, cadence rose 14 % and stride length 29 %. [Cavanagh & Kram 1989](https://doi.org/10.1249/00005768-198908000-00020)
  report +4 % and +28 % between 3.15 and 4.12 m/s.
* **The joint angles are textbook.** Knee flexion peaks at 44–50° in stance, close to Novacheck's
  45°. Swing flexion of 105–111° is nearer his sprinting value (105°) than his running average (90°),
  consistent with the long flight phase. Subject 09 pushes off with a nearly straight knee (12°) and
  29° of hip extension.
* **The runners are symmetric within their own variability.** Left–right differences in step time
  and length are ≤ 2 %. The larger contact-time differences rest on a handful of contacts.
* **Contact time is the weak point without a force plate.** 210–218 ms at the chosen threshold, but
  155–234 ms across thresholds of 0.6–1.4 m/s, and shorter than the force-plate reference even at the top of
  that range. A kinematic threshold catches strike a little late and toe-off a little early, so part of
  the gap is method and part is the runners. Data like these cannot separate the two.

In short, motion capture alone measures how a person runs very well: the rhythm, the geometry,
the joint angles, the symmetry. It is less reliable for exactly when the foot leaves the ground.
The full method, results and limitations are in the report:
[**docs/report.pdf**](docs/report.pdf) (source: [docs/report.typ](docs/report.typ)).

## The web demo

[`web/index.html`](web/index.html) is a standalone page, plain TypeScript bundled with `bun build`
into about 41 KB of script with the run included, so nothing is fetched. Serve it with `make serve` and open
<http://127.0.0.1:4340>.

* **Chronophotography, driven by scroll.** One periodic stride of trial 35_17 (pelvis-relative, closure error 31 mm
  removed with a ramp), 13 exposures 70 ms apart, fading with age. The camera tracks the runner. Scroll position is smoothed
  with a 0.16 s time constant, so motion eases rather than jumps.
* **Analysis layer**, revealed by scrolling (or hovering on desktop): knee and hip angle arcs on the near leg,
  a tick at every foot strike, and counters for cadence, stride length and vertical bounce. The counters step through
  the subject's 23 measured steps, one per foot strike, with small traces underneath.
* **`prefers-reduced-motion`**: a still chronophotograph of two strides with the same annotations and the mean values.
* **Performance**: 60 fps in headless Chromium at 1440 px and at 390 px (mean frame interval 16.7 ms). The animation loop
  sleeps when the page is not scrolling.
* **Camera mode** (button "Try it with your camera"), loaded only when pressed: [MediaPipe Pose Landmarker
  (lite)](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker), Apache-2.0, vendored in
  [`web/vendor/mediapipe/`](web/vendor/mediapipe/) (21 MB on disk including the 1.4 MB licence notices; about 8 MB over the wire with Brotli). It shows live
  knee flexion and cadence (steps counted from the alternating heights of the ankles). "Runs on your device. Nothing is uploaded."
  The library sends usage statistics to Google by default. That call is patched out (documented in
  [the vendor README](web/vendor/mediapipe/README.md)) and also blocked by the page's Content-Security-Policy (`connect-src 'self'`).

## How to run

Requires [uv](https://docs.astral.sh/uv/) (Python 3.12, pinned dependencies in `uv.lock`), Node ≥ 23.6
for the TypeScript tests, and [Bun](https://bun.sh) to bundle the demo. The PDF report is compiled by the Typst
compiler from the pinned `typst` Python package, so no system install is needed.

```sh
uv sync              # create the environment
make all             # data -> analyse -> plots -> export -> web -> report -> tests
```

or step by step: `make data`, `make analyse`, `make plots`, `make export`, `make web`, `make report`,
`make test`. The whole pipeline takes about a minute on a desktop CPU, plus the 3.4 MB download. It has
no random step, and a run from a clean clone reproduces the committed results.

## Data and terms

Motion data: **CMU Graphics Lab Motion Capture Database**, <http://mocap.cs.cmu.edu>. The database
was created with funding from NSF EIA-0196217. Its terms (home page and FAQ, checked December 2026):

> This data is free for use in research projects. You may include this data in commercially-sold
> products, but you may not resell this data directly, even in converted form.

> The motion capture data may be copied, modified, or redistributed without permission.

CMU asks that publications include: "The data used in this project was obtained from mocap.cs.cmu.edu.
The database was created with funding from NSF EIA-0196217." The raw ASF/AMC files are not committed.
`make data` downloads the 27 files used and checks their SHA-256 ([`stride/config.py`](stride/config.py)).
Only derived data are committed: sagittal joint coordinates of one trial and one stride
([`export/run.json`](export/run.json), also bundled in [`web/dist/main.js`](web/dist/main.js), with sample
poses in [`export/test_vectors.json`](export/test_vectors.json)), and joint angles, gait metrics and figures
of all the trials ([`results/`](results/), [`graphs/`](graphs/)). They stay under CMU's terms, not the MIT license.

## Project structure

```
stride/         parser, forward kinematics, sagittal kinematics, gait events and metrics, plots, export, report
tests/          pytest: FK and units, limb lengths, joint angles, events on a synthetic run, CMU sanity checks
results/        metrics.json (all numbers, per group and per trial) and curves.npz (data behind the figures)
graphs/         figures, PNG and PDF
export/         run.json (demo run), plain-TypeScript loader and helpers, Node test, test vectors
web/            index.html, src/ (main.ts, webcam.ts), dist/ (bundle), vendor/mediapipe/ (model and WASM, Apache-2.0)
docs/           report.typ (Typst source), report.pdf, report.md, refs.bib
data/           downloaded CMU files (git-ignored)
```

## License

MIT, see [LICENSE](LICENSE). The vendored MediaPipe files in `web/vendor/mediapipe/` are under the Apache
License 2.0 (their `LICENSE` and `NOTICE` are included). The CMU data, and the data
derived from them, are under CMU's terms above. The Inter subset in `fonts/` is under the SIL Open Font
License 1.1 ([`fonts/OFL.txt`](fonts/OFL.txt)).
