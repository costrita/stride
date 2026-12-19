// Technical report. Build: make report  (Typst compiler from PyPI, root = repository).
// Tables read their numbers from results/metrics.json; figures are graphs/*.pdf.

#let m = json("/results/metrics.json")
#let G = m.groups
#let keys = ("S09", "S35", "S16j", "S16r")
#let sens = m.sensitivity_contact_speed

#let fx(x, d) = {
  let s = str(calc.round(x, digits: d))
  if d == 0 { return s.split(".").at(0) }
  if not s.contains(".") { s += "." }
  s + "0" * (d - s.split(".").at(1).len())
}
#let neg(x, d) = if x < 0 { [−#fx(-x, d)] } else { fx(x, d) }
#let ms(v, d, k: 1) = [#neg(v.mean * k, d) ± #fx(v.sd * k, d)]

#set document(title: "Stride: running-gait biomechanics from motion capture", author: "Alex Costrita", date: none)
#set page(
  paper: "a4",
  margin: (x: 2.3cm, top: 2.5cm, bottom: 2.4cm),
  numbering: "1",
  header: context {
    if counter(page).get().first() > 1 {
      set text(size: 8.5pt, fill: luma(90))
      [_Stride: running-gait biomechanics_ #h(1fr) A. Costrita]
    }
  },
)
#set text(font: "New Computer Modern", size: 10.5pt, lang: "en")
#set par(justify: true, leading: 0.62em, spacing: 1.1em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => block(above: 1.6em, below: 0.9em, text(size: 12.5pt, it))
#show heading.where(level: 2): it => block(above: 1.3em, below: 0.7em, text(size: 11pt, it))
#set math.equation(numbering: "(1)")
#show figure.caption: set text(size: 9pt)
#set figure(gap: 0.8em)
#show figure: set block(above: 1.4em, below: 1.4em)
#set table(stroke: none, inset: (x: 6pt, y: 3.5pt))
#show table: set par(justify: false)
#show table: set text(size: 9.5pt)
#show figure.caption: it => align(left, it)
#show table.cell.where(y: 0): set text(weight: "bold")
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt)

#let s35 = G.S35
#let s09 = G.S09

// ---------------------------------------------------------------- title
#align(center)[
  #v(1.2em)
  #text(size: 19pt, weight: "bold")[Stride]
  #v(0.2em)
  #text(size: 12.5pt)[Running-gait biomechanics from motion capture, and a chronophotograph for the web]
  #v(1em)
  #text(size: 11.5pt)[Alex Costrita]
  #v(0.1em)
  #text(size: 9.5pt, fill: luma(70))[December 2026 · code and data: `stride`]
  #v(1.4em)
]

#pad(x: 1.6cm)[
  #set text(size: 9.5pt)
  *Abstract.* Overground running trials of three subjects from the CMU Graphics Lab Motion Capture
  Database (22 passes through a 3 × 8 m capture volume, 120 Hz) were reconstructed with an ASF/AMC
  parser and forward kinematics, projected onto the sagittal plane, and analysed for foot contacts,
  spatiotemporal metrics, joint angles and symmetry. Foot strike and toe-off were detected from the
  speed of the planted foot alone, with no force plate. The two main subjects ran at
  #fx(s09.speed_m_s.mean, 2) and #fx(s35.speed_m_s.mean, 2) m/s with a cadence of
  #fx(s09.cadence_spm.mean, 0) and #fx(s35.cadence_spm.mean, 0) steps/min, stride lengths of
  #fx(s09.stride_length_m.mean, 2) and #fx(s35.stride_length_m.mean, 2) m, and a pelvis vertical
  oscillation of #fx(s09.vertical_oscillation_m.mean * 100, 1) and
  #fx(s35.vertical_oscillation_m.mean * 100, 1) cm. Compared with 860 recreational runners
  adjusted to the same speed, they take longer, fewer steps and bounce more. Knee and hip
  angles match the classic running pattern (peak stance knee flexion
  #fx(s09.angles_deg.knee_peak_stance.mean, 0)–#fx(s35.angles_deg.knee_peak_stance.mean, 0)°), with a
  deep swing flexion of #fx(s35.angles_deg.knee_peak_swing.mean, 0)–#fx(s09.angles_deg.knee_peak_swing.mean, 0)°.
  Step-time and step-length asymmetries are within ±2 %, no larger than the stride-to-stride
  variability. Ground contact times (#fx(s09.contact_time_s.mean * 1000, 0)–#fx(s35.contact_time_s.mean * 1000, 0) ms)
  are the least certain result: they change by ±30 ms across reasonable detection thresholds. One
  stride is exported as a 26 KB JSON file that drives a scroll-driven chronophotograph on the web,
  with an optional camera mode that estimates pose in the visitor's browser.
]

= Introduction

In the 1880s Étienne-Jules Marey photographed runners dressed in black with white stripes along
their limbs, on a single plate exposed many times a second. The result, a chronophotograph, shows
the whole movement at once as a trail of stick figures #cite(<marey1894>). Modern gait laboratories
measure the same thing with infrared cameras and reflective markers, and summarise it in a few
numbers: cadence, stride length, contact and flight times, vertical oscillation, and joint angles
over the gait cycle #cite(<novacheck1998>).

This project does that analysis end to end on open data. It reads raw motion capture, rebuilds
the skeleton, finds every foot strike, measures the gait, compares it with published values for
recreational runners, and exports one stride for a web animation in Marey's style. The questions
are practical ones: how well can kinematics alone, with no force plate, recover the timing of a
running stride? And how does a lab runner from a public database compare with large reference
samples?

= Data

*Source and terms.* The CMU Graphics Lab Motion Capture Database #cite(<cmu>) was recorded with
twelve Vicon MX-40 cameras at 120 Hz in a working volume of about 3 × 8 m, with 41 markers per
subject. Each trial is distributed as an ASF skeleton and AMC joint angles fitted by Vicon
BodyBuilder. The database terms read: "This data is free for use in research projects. You may
include this data in commercially-sold products, but you may not resell this data directly, even in
converted form." The FAQ adds that the data "may be copied, modified, or redistributed without
permission", and CMU asks for an acknowledgment (end of this report). The raw files are therefore
not committed: `make data` downloads them and checks their SHA-256. Only the derived sagittal
coordinates of one stride are committed, inside the demo.

*Trials.* All the clean, straight running trials of three subjects were used
(@tab:trials). Each is a single pass of 1.1–1.6 s through the volume, enough for at most two
strides, so the strides of each group are pooled across its trials. Trial 09_10 is excluded
(its path curves: 2.2 m of displacement for 5.4 m travelled), and 16_55–56 because the speed changes
within the pass. Subject 16 ran at two speeds and is analysed as two groups. CMU notes that the
same person may appear under several subject numbers. Height, mass, footwear and running level of
the subjects are not documented.

#figure(
  table(
    columns: 6,
    align: (left, left, right, right, right, right),
    rule,
    [Group], [Trials], [Speed (m/s)], [Steps], [Strides], [Contacts],
    thin,
    ..keys.map(k => (
      G.at(k).label,
      G.at(k).trials.map(t => G.at(k).subject + "_" + t).join(", "),
      ms(G.at(k).speed_m_s, 2),
      str(G.at(k).n_steps), str(G.at(k).n_strides), str(G.at(k).n_contacts),
    )).flatten(),
    rule,
  ),
  caption: [Trials analysed. Speed: mean ± SD over trials of the pelvis's average horizontal speed.
  Steps, strides and complete contacts are the events fully inside a trial.],
) <tab:trials>

*Units.* ASF/AMC lengths are in inches multiplied by the `:units length` value of the ASF header
(0.45 for every CMU skeleton). Bone lengths and root translations are converted to metres with
$
  k = 1 / 0.45 times 2.54 / 100 = 0.056444 "m per file unit",
$
derived from each header rather than hard-coded. With this factor the skeletons have plausible
proportions (thigh plus shank 0.84–0.87 m, floor to head joint 1.56–1.58 m), the feet reach the floor
(y = 0 within 1–3 cm) and the runners move at 2.7–4.1 m/s. The tests check all three.

= Methods

== Skeleton, sagittal plane and filtering

Forward kinematics follows the ASF convention: for each bone, $L = C R C^(-1)$, where $C$ is the
bone's fixed axis rotation and $R = R_z R_y R_x$ its rotation in the AMC file (Euler order XYZ). The global
rotation is $G = G_"parent" L$ and the bone's distal joint is at
$p = p_"parent" + ell G hat(d)$, with $ell$ the length and $hat(d)$ the rest direction. As a check,
the knee angle computed from joint positions agrees with the AMC tibia rotation, the tibia's only
degree of freedom, to within 3°.

Each run is straight, so its heading $hat(e)$ is the unit vector of the pelvis's horizontal displacement over the trial.
Joint centres are projected onto the plane spanned by $hat(e)$ and the vertical. The pelvis drifts
sideways by 1–5 cm over a pass. Positions are low-pass filtered with a 4th-order zero-lag
Butterworth filter at 12 Hz before differentiation.

== Joint angles

Angles are measured in the sagittal plane and are zero in the ASF reference pose (standing,
legs straight). Hip flexion is the angle of the thigh (hip→knee) relative to the pelvis's down axis,
taken from the ASF root orientation. Knee flexion is the angle between thigh and shank (knee→ankle).
Ankle dorsiflexion is the angle between foot (ankle→ball) and shank, minus its value in the reference pose. Each cycle, from one foot strike to the next strike of the
same foot, is resampled to 0–100 % and the curves are averaged over cycles, both sides pooled.

== Foot contacts

The CMU skeleton has no heel point. It has the ankle joint centre and the ball of the foot (the
end of the foot bone). During stance the foot is planted: the ankle or the ball touches down
first, and at push-off the heel rises while the ball stays put. For each foot, the *contact speed*
is the sagittal speed of whichever of the two landmarks is slower. A landmark only counts while it is within 5 cm of its own lowest height in the trial. The foot is in contact while the contact speed is below
$v_c = 1$ m/s, about 0.3 times the running speed. Contacts shorter than 80 ms are discarded and gaps shorter than
25 ms bridged. Strike and toe-off are the threshold crossings, interpolated between frames. This
adapts the foot-velocity idea of #cite(<oconnor2007>, form: "prose") to running, where the
swinging foot moves at 2–7 m/s. Without a force plate the threshold cannot be calibrated, so every
metric is recomputed for $v_c$ = 0.6–1.4 m/s (@sec:sens).

== Metrics

A step runs from a foot strike to the next strike of the other foot; a stride is two steps.
Cadence = 60 / step time. Step length is the forward distance between the balls of the two planted
feet; speed = stride length / stride time; contact time = toe-off − strike; flight time = next
strike − toe-off; duty factor = contact time / stride time, which is also the toe-off instant as a
fraction of the cycle. Vertical oscillation is the pelvis's maximum minus minimum height within each step.
The pelvis is not the centre of mass, but it is the usual proxy in kinematic gait analysis and
in running watches. Symmetry uses the index $"SI" = 100 (L - R) / ((L + R) / 2)$
#cite(<robinson1987>). For angles the left–right difference is given in degrees.

*References.* @malisoux2023 measured 860 recreational runners on an instrumented treadmill at
their preferred speed (9.9 ± 1.5 km/h). Their linear regressions on speed are used to shift their
means to each group's speed. The SDs are theirs. Note that their "flight time" is stride time
minus contact time, i.e. swing time, so it is not compared here.

= Results

== Spatiotemporal metrics

#figure(
  table(
    columns: 5,
    align: (left, right, right, right, right),
    rule,
    [], ..keys.map(k => G.at(k).label.replace("Subject ", "S")),
    thin,
    [Speed (m/s)], ..keys.map(k => ms(G.at(k).speed_m_s, 2)),
    [Cadence (steps/min)], ..keys.map(k => ms(G.at(k).cadence_spm, 1)),
    [Step length (m)], ..keys.map(k => ms(G.at(k).step_length_m, 2)),
    [Stride length (m)], ..keys.map(k => ms(G.at(k).stride_length_m, 2)),
    [Contact time (ms)], ..keys.map(k => ms(G.at(k).contact_time_s, 0, k: 1000)),
    [Flight time (ms)], ..keys.map(k => ms(G.at(k).flight_time_s, 0, k: 1000)),
    [Duty factor (%)], ..keys.map(k => ms(G.at(k).duty_factor, 1, k: 100)),
    [Vertical oscillation (cm)], ..keys.map(k => ms(G.at(k).vertical_oscillation_m, 1, k: 100)),
    rule,
  ),
  caption: [Spatiotemporal metrics, mean ± SD over steps, strides or contacts pooled across the
  trials of each group ($v_c$ = 1 m/s). Subject 16 has only 4–6 steps per speed.],
) <tab:spatio>

#let refrow(lab, q, d, k: 1) = (
  lab,
  ..("S09", "S35").map(g => (fx(G.at(g).at(q).mean * k, d), [#fx(G.at(g).reference.at(q).mean * k, d) ± #fx(G.at(g).reference.at(q).sd * k, d)])).flatten(),
)
#figure(
  table(
    columns: 5,
    align: (left, right, right, right, right),
    rule,
    table.header([], [S09], [reference], [S35], [reference]),
    thin,
    ..refrow([Cadence (steps/min)], "cadence_spm", 0),
    ..refrow([Step length (m)], "step_length_m", 2),
    ..refrow([Contact time (ms)], "contact_time_s", 0, k: 1000),
    ..refrow([Duty factor (%)], "duty_factor", 0, k: 100),
    ..refrow([Vertical oscillation (cm)], "vertical_oscillation_m", 1, k: 100),
    rule,
  ),
  caption: [The two main subjects against recreational runners (#cite(<malisoux2023>, form: "prose"),
  mean ± SD, means adjusted to each subject's speed). Their vertical oscillation is that of the
  centre of mass, from force data; ours is the pelvis's.],
) <tab:ref>

Both main subjects run with a *low cadence and long steps* for their speed: about one SD below the
speed-adjusted reference for cadence and half an SD above it for step length
(@tab:ref, @fig:speed). Heiderscheit et al. found a preferred cadence of 172.6 ± 8.8 steps/min in 45
recreational runners at a slower 2.9 ± 0.5 m/s #cite(<heiderscheit2011>). Our 159–162 steps/min at
3.4–3.5 m/s is at the low end. Subject 16's two speeds show how a runner speeds up: from 2.7 to
4.1 m/s (+49 %) cadence rose by 14 % and stride length by 29 %. Cavanagh and Kram report that between
3.15 and 4.12 m/s stride frequency rises only 4 % while stride length rises 28 % #cite(<cavanagh1989>).
Most of the speed comes from stride length in both cases. Our jog starts below their range,
which may explain the larger rise in cadence.

#figure(image("/graphs/speed_relations.pdf", width: 92%), caption: [
  Cadence and step length against speed, one marker per trial, with the recreational reference
  (dashed: mean, band: ±1 SD) shifted along its speed slope.
]) <fig:speed>

Vertical oscillation is 8–9 cm against a reference of 7.7 ± 1.2 cm. The pelvis moves a little more
than the centre of mass, but a low cadence with long, airborne steps also predicts more bounce
#cite(<heiderscheit2011>). Contact times of 210–218 ms and duty factors of 28–30 % are shorter than
the reference (240–250 ms, 35 %). Toe-off at 28–30 % of the cycle is earlier than the 39 % that
Novacheck reports for running #cite(<novacheck1998>). Part of this difference is the method
(@sec:sens). @fig:gait shows the contact timeline of every trial and @fig:vo the pelvis's path.

#figure(image("/graphs/gait_diagram.pdf", width: 100%), caption: [
  Gait diagram of the 20 passes of subjects 09 and 35: when each foot is on the ground. Bars that
  touch the start or end of a pass are contacts already in progress, which are not counted.
]) <fig:gait>

#figure(image("/graphs/vertical_oscillation.pdf", width: 100%), caption: [
  Left: pelvis height in the demo trial, shaded while a foot is on the ground. The pelvis is lowest
  at mid-stance and highest in flight. Right: vertical oscillation per step for every group,
  with the centre-of-mass reference band.
]) <fig:vo>

== Joint angles

#figure(image("/graphs/joint_angles.pdf", width: 100%), caption: [
  Sagittal joint angles over the gait cycle, mean (lines) ± SD (bands, subjects 09 and 35) over
  cycles. Vertical lines: mean toe-off of each group.
]) <fig:angles>

#let arow(lab, q) = (lab, ..keys.map(k => ms(G.at(k).angles_deg.at(q), 1)))
#figure(
  table(
    columns: 5,
    align: (left, right, right, right, right),
    rule,
    [Angle (°)], ..keys.map(k => G.at(k).label.replace("Subject ", "S")),
    thin,
    ..arow([Knee at foot strike], "knee_at_strike"),
    ..arow([Knee, peak in stance], "knee_peak_stance"),
    ..arow([Knee at toe-off], "knee_at_toe_off"),
    ..arow([Knee, peak in swing], "knee_peak_swing"),
    ..arow([Hip at foot strike], "hip_at_strike"),
    ..arow([Hip, peak flexion], "hip_peak_flexion"),
    ..arow([Hip, peak extension], "hip_peak_extension"),
    ..arow([Ankle at foot strike], "ankle_at_strike"),
    ..arow([Ankle, peak dorsiflexion], "ankle_peak_dorsiflexion"),
    ..arow([Ankle, peak plantarflexion], "ankle_peak_plantarflexion"),
    rule,
  ),
  caption: [Key angles per cycle, mean ± SD. Cycles: S09 #(s09.n_cycles.l + s09.n_cycles.r),
  S35 #(s35.n_cycles.l + s35.n_cycles.r), S16 jog 4, S16 run 2.],
) <tab:angles>

The curves have the classic running shape (@fig:angles). The knee flexes in early stance to absorb
the landing, extends in propulsion and flexes deeply in swing. The hip extends through stance, peaks
in extension just after toe-off and flexes in swing, then extends again before landing. The ankle
dorsiflexes in stance and plantarflexes at push-off. The peak stance knee flexion,
#fx(s09.angles_deg.knee_peak_stance.mean, 0)–#fx(s35.angles_deg.knee_peak_stance.mean, 0)° for the main subjects, is close to the
"approximately 45°" of Novacheck's runners. Peak swing flexion,
#fx(s35.angles_deg.knee_peak_swing.mean, 0)–#fx(s09.angles_deg.knee_peak_swing.mean, 0)°, is above his running average of 90° and
near his sprinting value of 105° #cite(<novacheck1998>). This fits the long flight phase. Subject 09
almost straightens the knee at toe-off (#fx(s09.angles_deg.knee_at_toe_off.mean, 0)° against 25° in
Novacheck's runners) and reaches #neg(s09.angles_deg.hip_peak_extension.mean, 0)° of hip extension: a
long push-off. Subject 35 keeps the knee at #fx(s35.angles_deg.knee_at_toe_off.mean, 0)°. The ankle is within a few degrees
of neutral at foot strike, in all groups. With the ball and ankle landing within a frame of each other, this suggests midfoot rather than
heel landings, but foot-strike pattern cannot be classified reliably without a heel marker.

== Variability and symmetry

#figure(image("/graphs/variability.pdf", width: 100%), caption: [
  Stride-to-stride variability: every stride (stride time, stride length) and every contact, with mean ± SD
  and coefficient of variation.
]) <fig:var>

#let sym(g, q, d: 1) = {
  let s = G.at(g).symmetry.at(q, default: none)
  if s == none { [–] } else if "si_pct" in s { [#neg(s.si_pct, d) %] } else { [#neg(s.diff_deg, d)°] }
}
#figure(
  table(
    columns: 5,
    align: (left, right, right, right, right),
    rule,
    [Left − right], ..keys.map(k => G.at(k).label.replace("Subject ", "S")),
    thin,
    [Step time (SI)], ..keys.map(k => sym(k, "step_time_s")),
    [Step length (SI)], ..keys.map(k => sym(k, "step_length_m")),
    [Contact time (SI)], ..keys.map(k => sym(k, "contact_time_s")),
    [Vertical oscillation (SI)], ..keys.map(k => sym(k, "vertical_oscillation_m")),
    [Knee peak, stance], ..keys.map(k => sym(k, "knee_peak_stance_deg")),
    [Knee peak, swing], ..keys.map(k => sym(k, "knee_peak_swing_deg")),
    [Hip peak flexion], ..keys.map(k => sym(k, "hip_peak_flexion_deg")),
    [Ankle peak plantarflexion], ..keys.map(k => sym(k, "ankle_peak_plantarflexion_deg")),
    rule,
  ),
  caption: [Symmetry. SI: symmetry index in % (positive: left larger); angles: left − right in degrees.
  A "left step" ends with the left foot strike.],
) <tab:sym>

The runners are consistent: stride time and stride length vary by 2–3 % (coefficient of variation)
within each main group, contact time by 5–9 % (@fig:var). The left–right differences in step time and step
length are 2 % or less for the main subjects (@tab:sym), about the size of the stride-to-stride
variability. With 10–28 events per group, no asymmetry can be told apart from noise. The
largest values (contact time 4–10 %, and the 8.7° ankle difference for subject 35) rest on a few
contacts on one side and would need longer recordings to confirm.

== Sensitivity to the contact threshold <sec:sens>

#figure(image("/graphs/sensitivity.pdf", width: 100%), caption: [
  Mean contact time, duty factor and cadence against the contact-speed threshold $v_c$.
  The grey line marks the value used (1 m/s).
]) <fig:sens>

Cadence does not depend on the threshold: it changes by less than 1 step/min between
$v_c$ = 0.6 and 1.4 m/s, because every strike moves by about the same amount (@fig:sens). Contact time does depend on it.
For subject 35 it goes from #fx(sens.at("0.6").S35.contact_time_s * 1000, 0) to #fx(sens.at("1.4").S35.contact_time_s * 1000, 0) ms,
and the duty factor from #fx(sens.at("0.6").S35.duty_factor * 100, 0) to #fx(sens.at("1.4").S35.duty_factor * 100, 0) %.
The curves flatten above 1 m/s, which is why that value was chosen. Even at 1.4 m/s the contacts remain shorter than the force-plate reference.
A force plate detects the first and last newtons of load, when the foot is still or already moving
quickly. A kinematic threshold detects strike a little late and toe-off a little early. The
contact-time difference from the reference is therefore partly method and partly the runners. We
cannot separate the two without force data.

= Web export and demo

The first left stride of trial #m.demo_trial is exported (`export/run.json`, 26 KB). Of all subject 35 strides, it has the smallest
mismatch between its first and last pose (31 mm). The file holds the whole trial at 60 fps
and the stride made periodic: positions are relative to a pelvis moving at the stride's mean speed,
and the closure error is removed with a linear ramp. Events, angles and the 23 measured steps of the
subject are included. A dependency-free TypeScript module (`export/stride-run.ts`) loads it and
interpolates poses. Node tests check it against Python reference values.

The demo page draws the runner on a black canvas as the visitor scrolls. Each frame shows the current pose and
13 earlier exposures, 70 ms apart and fading with age, like Marey's plates. The analysis layer then
appears: knee and hip angle arcs on the near leg, a tick on the ground line at every foot strike,
and counters for cadence, stride length and vertical bounce, each updated at every strike from
the measured step sequence. With `prefers-reduced-motion` the page shows a still chronophotograph
with the same annotations. In headless Chromium the page renders at 60 fps (mean frame interval 16.7–16.9 ms) at
1440 px and 390 px widths and makes no network request: the run is bundled into the 37 KB script.

The optional camera mode loads only when asked. It runs MediaPipe Pose Landmarker (lite), the BlazePose GHUM 3D model #cite(<bazarevsky2020>),
under the Apache 2.0 licence, entirely in the browser. It computes knee flexion from the 2D landmarks and cadence from
the alternating heights of the two ankles. All its files (5.8 MB model, 13.8 MB WebAssembly) are served from the
site itself. The library as distributed sends usage statistics to a Google endpoint after the model loads. This
was patched out and is also blocked by the page's Content-Security-Policy (`connect-src 'self'`). With a fake camera
streaming a Muybridge sequence, the pipeline detects the figure in over 99 % of frames and makes no
request outside the site.

= Limitations

- *Short trials in a small volume.* Each pass holds at most two strides, so strides come from
  different passes, possibly after slightly different run-ups. Strides within a pass are not
  independent, and the SDs describe pass-to-pass as well as stride-to-stride variation.
- *No force data.* Contact and flight times depend on a kinematic threshold (@sec:sens).
- *Reconstructed skeletons.* The joint centres are Vicon BodyBuilder fits to markers, not the
  markers themselves. The skeleton has no heel point.
- *Unknown subjects.* No height, mass, footwear or training level, so comparisons with reference
  samples can only be adjusted for speed.
- *Planar analysis.* Sagittal projection ignores the small frontal and transverse motions.
  Vertical oscillation is that of the pelvis, not the centre of mass.

= Conclusion

Kinematics alone recover the rhythm of running well. Cadence, step and stride length, speed and
vertical oscillation are robust and consistent from stride to stride. The joint angles reproduce
the textbook running pattern. The timing within the stride, contact versus flight, is the weak
point without a force plate. The two CMU runners run with low cadence, long steps and a pronounced
bounce, near the edge of the recreational range but within it. They are symmetric to within
their own variability. One clean stride is enough to drive a faithful, data-true chronophotograph
on the web.

#v(0.8em)
*Acknowledgment.* The data used in this project was obtained from mocap.cs.cmu.edu. The database
was created with funding from NSF EIA-0196217.

#bibliography("refs.bib", style: "apa", title: "References")
