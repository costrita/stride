---
title: "Stride: running-gait biomechanics from motion capture, and a chronophotograph for the web"
author: Alex Costrita
date: December 2026
---

The typeset version, with the same content, is [`report.pdf`](report.pdf) (source
[`report.typ`](report.typ), references [`refs.bib`](refs.bib)). The numbers below come from
[`../results/metrics.json`](../results/metrics.json); figures are in [`../graphs/`](../graphs/).

# Abstract

Overground running trials of three subjects from the CMU Graphics Lab Motion Capture Database
(22 passes through a 3 × 8 m capture volume, 120 Hz) were reconstructed with an ASF/AMC parser and
forward kinematics, projected onto the sagittal plane, and analysed for foot contacts,
spatiotemporal metrics, joint angles and symmetry. Foot strike and toe-off were detected from the
speed of the planted foot alone, with no force plate. The two main subjects ran at 3.52 and
3.37 m/s with a cadence of 159 and 162 steps/min, stride lengths of 2.67 and 2.51 m, and a pelvis
vertical oscillation of 8.4 and 9.1 cm. Compared with 860 recreational runners adjusted to the
same speed, they take longer, fewer steps and bounce more. Knee and hip angles match the classic
running pattern (peak stance knee flexion 44–50°), with a deep swing flexion of 105–111°.
Step-time and step-length asymmetries are within ±2 %, no larger than the stride-to-stride
variability. Ground contact times (210–218 ms) are the least certain result: they change by about
±30 ms across reasonable detection thresholds. One stride is exported as a 26 KB JSON file that
drives a scroll-driven chronophotograph on the web, with an optional camera mode that estimates
pose in the visitor's browser.

# 1. Introduction

In the 1880s Étienne-Jules Marey photographed runners dressed in black with white stripes along
their limbs, on a single plate exposed many times a second. The result, a chronophotograph, shows
the whole movement at once as a trail of stick figures (Marey 1894). Modern gait laboratories
measure the same thing with infrared cameras and reflective markers, and summarise it in a few
numbers: cadence, stride length, contact and flight times, vertical oscillation, and joint angles
over the gait cycle (Novacheck 1998).

This project does that analysis end to end on open data. It reads raw motion capture, rebuilds the
skeleton, finds every foot strike, measures the gait, compares it with published values for
recreational runners, and exports one stride for a web animation in Marey's style. The questions
are practical ones: how well can kinematics alone, with no force plate, recover the timing of a
running stride? And how does a lab runner from a public database compare with large reference
samples?

# 2. Data

**Source and terms.** The CMU database was recorded with twelve Vicon MX-40 cameras at 120 Hz in a
working volume of about 3 × 8 m, with 41 markers per subject. Each trial is distributed as an ASF
skeleton and AMC joint angles fitted by Vicon BodyBuilder. The terms read: "This data is free for use
in research projects. You may include this data in commercially-sold products, but you may not
resell this data directly, even in converted form." The FAQ adds that the data "may be copied,
modified, or redistributed without permission". CMU asks for an acknowledgment (end of this
report). The raw files are not committed: `make data` downloads them and checks their SHA-256.

**Trials.** All the clean, straight running trials of three subjects were used. Each is a single
pass of 1.1–1.6 s, enough for at most two strides, so the strides of each group are pooled across
its trials. Trial 09_10 is excluded (its path curves) and 16_55–56 because the speed changes
within the pass. Subject 16 ran at two speeds and is analysed as two groups. The same person may
appear under several CMU subject numbers. Height, mass, footwear and running level are not
documented.

| Group | Trials | Speed (m/s) | Steps | Strides | Contacts |
|---|---|---|---|---|---|
| Subject 09, run | 09_01–09, 09_11 | 3.52 ± 0.06 | 20 | 10 | 22 |
| Subject 35, run/jog | 35_17–26 | 3.37 ± 0.14 | 23 | 13 | 28 |
| Subject 16, jog | 16_35, 16_36 | 2.72 ± 0.07 | 6 | 4 | 6 |
| Subject 16, run | 16_45, 16_46 | 4.06 ± 0.12 | 4 | 2 | 6 |

**Units.** ASF/AMC lengths are in inches multiplied by the `:units length` value of the ASF header
(0.45 for every CMU skeleton), so k = (1 / 0.45) × 2.54 / 100 = 0.056444 m per file unit, derived
from each header. With it the skeletons have plausible proportions (thigh plus shank 0.84–0.87 m,
floor to head joint 1.56–1.58 m), the feet reach the floor and the runners move at 2.7–4.1 m/s.

# 3. Methods

**Skeleton and plane.** Forward kinematics follows the ASF convention: for each bone L = C R C⁻¹,
where C is the bone's fixed axis rotation and R = Rz Ry Rx its AMC rotation. The global rotation is
G = G_parent L and the bone's end is at p = p_parent + ℓ G d. The knee angle computed from joint
positions agrees with the AMC tibia rotation to within 3°. Each run's heading is the pelvis's
horizontal displacement direction. Joint centres are projected onto the sagittal plane, then
low-pass filtered (4th-order zero-lag Butterworth, 12 Hz).

**Joint angles** are sagittal and zero in the ASF reference pose. Hip flexion is the thigh relative
to the pelvis's down axis. Knee flexion is the thigh–shank angle. Ankle dorsiflexion is the
foot–shank angle minus its reference value. Cycles run from foot strike to foot strike of the same
foot, normalised to 0–100 % and averaged over cycles, both sides pooled.

**Foot contacts.** The skeleton has an ankle joint and a ball of the foot but no heel. A foot's
contact speed is the sagittal speed of the slower of the two landmarks, each counted only within
5 cm of its own lowest height. The foot is in contact while this speed is below 1 m/s. Contacts
under 80 ms are dropped and gaps under 25 ms bridged. Events are threshold crossings, interpolated
between frames (an adaptation of O'Connor et al. 2007). Every metric is recomputed for thresholds
of 0.6–1.4 m/s.

**Metrics.** Cadence = 60 / step time. Step length is the distance between the balls of successive
planted feet, and speed = stride length / stride time. Contact time runs from strike to toe-off,
flight time from toe-off to the next strike, and duty factor = contact / stride time. Vertical
oscillation is the pelvis's max − min height per step. The symmetry index is
SI = 100 (L − R) / ((L + R) / 2) (Robinson et al. 1987). The reference sample is 860
recreational runners (Malisoux et al. 2023), with means shifted to each group's speed along their
regression slopes.

# 4. Results

## 4.1 Spatiotemporal metrics

| | S09 run | S35 run/jog | S16 jog | S16 run |
|---|---|---|---|---|
| Speed (m/s) | 3.52 ± 0.06 | 3.37 ± 0.14 | 2.72 ± 0.07 | 4.06 ± 0.12 |
| Cadence (steps/min) | 159.0 ± 3.4 | 162.1 ± 5.8 | 150.4 ± 5.0 | 171.6 ± 4.2 |
| Step length (m) | 1.33 ± 0.03 | 1.26 ± 0.04 | 1.08 ± 0.06 | 1.40 ± 0.01 |
| Stride length (m) | 2.67 ± 0.06 | 2.51 ± 0.08 | 2.18 ± 0.10 | 2.81 ± 0.00 |
| Contact time (ms) | 210 ± 10 | 218 ± 19 | 247 ± 15 | 181 ± 11 |
| Flight time (ms) | 168 ± 10 | 149 ± 13 | 152 ± 23 | 170 ± 7 |
| Duty factor (%) | 28.1 ± 1.4 | 30.0 ± 1.6 | 30.6 ± 1.9 | 27.3 ± 0.5 |
| Vertical oscillation (cm) | 8.4 ± 1.0 | 9.1 ± 0.9 | 9.3 ± 0.9 | 7.1 ± 0.7 |

Against recreational runners at the same speed (Malisoux et al. 2023, mean ± SD):

| | S09 | reference | S35 | reference |
|---|---|---|---|---|
| Cadence (steps/min) | 159 | 172 ± 9 | 162 | 171 ± 9 |
| Step length (m) | 1.33 | 1.23 ± 0.14 | 1.26 | 1.19 ± 0.14 |
| Contact time (ms) | 210 | 241 ± 35 | 218 | 250 ± 35 |
| Duty factor (%) | 28 | 35 ± 4 | 30 | 35 ± 4 |
| Vertical oscillation (cm) | 8.4 | 7.7 ± 1.2 (CoM) | 9.1 | 7.7 ± 1.2 (CoM) |

Both main subjects run with a **low cadence and long steps** for their speed: about one SD below
the reference for cadence and half an SD above it for step length (`graphs/speed_relations.png`).
Heiderscheit et al. (2011) found a preferred cadence of 172.6 ± 8.8 steps/min in 45 recreational
runners at a slower 2.9 ± 0.5 m/s. Subject 16, from 2.7 to 4.1 m/s (+49 %), raised cadence by 14 %
and stride length by 29 %. Cavanagh and Kram (1989) report +4 % and +28 % between 3.15 and
4.12 m/s. Most of the speed comes from stride length in both. Vertical oscillation (8–9 cm against
7.7 ± 1.2 cm) is larger. The pelvis moves a little more than the centre of mass, and a low cadence
predicts more bounce. Contact times and duty factors are shorter than the reference, and toe-off
at 28–30 % of the cycle is earlier than Novacheck's 39 % for running. Part of this is the method
(§4.4).

## 4.2 Joint angles

| Angle (°) | S09 | S35 | S16 jog | S16 run |
|---|---|---|---|---|
| Knee at foot strike | 23.5 ± 2.4 | 31.8 ± 2.8 | 25.4 ± 3.8 | 33.6 ± 6.7 |
| Knee, peak in stance | 43.5 ± 1.5 | 50.1 ± 3.7 | 45.7 ± 2.7 | 53.5 ± 1.8 |
| Knee at toe-off | 12.0 ± 2.9 | 28.1 ± 3.1 | 25.4 ± 1.9 | 26.2 ± 5.1 |
| Knee, peak in swing | 111.4 ± 4.1 | 105.3 ± 7.5 | 97.2 ± 8.8 | 106.7 ± 1.1 |
| Hip at foot strike | 28.0 ± 1.3 | 31.3 ± 4.2 | 30.1 ± 3.7 | 42.3 ± 3.6 |
| Hip, peak flexion | 46.1 ± 3.4 | 44.1 ± 2.1 | 40.1 ± 4.9 | 47.5 ± 3.9 |
| Hip, peak extension | −29.2 ± 2.7 | −17.6 ± 2.1 | −14.4 ± 3.1 | −24.2 ± 3.5 |
| Ankle at foot strike | −3.6 ± 2.9 | 1.5 ± 2.6 | −5.5 ± 1.7 | −6.6 ± 2.0 |
| Ankle, peak dorsiflexion | 17.4 ± 1.5 | 25.3 ± 1.6 | 20.9 ± 4.2 | 18.4 ± 0.0 |
| Ankle, peak plantarflexion | −37.2 ± 2.2 | −30.4 ± 5.3 | −28.8 ± 4.5 | −31.8 ± 6.0 |

The curves (`graphs/joint_angles.png`) have the classic running shape. The knee flexes to absorb
the landing, extends in propulsion and flexes deeply in swing. The hip extends through stance and
flexes in swing. The ankle dorsiflexes in stance and plantarflexes at push-off. Peak stance knee
flexion (44–50°) is close to Novacheck's "approximately 45°". Peak swing flexion (105–111°) is above
his running average of 90° and near his sprinting value of 105°, which fits the long flight phase.
Subject 09 almost straightens the knee at toe-off (12° against Novacheck's 25°), with 29° of hip
extension. The ankle is near neutral at foot strike, which with ball and ankle landing within a
frame suggests midfoot landings. Without a heel marker this cannot be confirmed.

## 4.3 Variability and symmetry

Stride time and stride length vary by 2–3 % (CV) within each main group, contact time by 5–9 %
(`graphs/variability.png`). Step-time and step-length symmetry indices are 0.8 % and −0.6 % (S09),
1.7 % and −1.1 % (S35). That is about the size of the stride-to-stride variability, so no asymmetry
can be told apart from noise with 10–28 events per group. Contact-time SIs of −4 to −5 % (main
subjects), and an 8.7° ankle plantarflexion difference for S35, rest on a few contacts on one side.

## 4.4 Sensitivity to the contact threshold

| Threshold (m/s) | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 |
|---|---|---|---|---|---|
| S09 contact time (ms) | 158 | 189 | 210 | 223 | 231 |
| S35 contact time (ms) | 155 | 195 | 218 | 228 | 234 |
| S35 duty factor (%) | 21 | 27 | 30 | 31 | 31 |
| S35 cadence (steps/min) | 162.2 | 162.2 | 162.1 | 162.1 | 162.2 |

Cadence does not depend on the threshold, but contact time does. The curves flatten above 1 m/s,
the value used. Even at 1.4 m/s contacts stay shorter than the force-plate reference. A force
plate sees the first and last newtons of load, while a kinematic threshold sees strike a little
late and toe-off a little early. The difference is part method, part runner, and these data cannot
separate the two.

# 5. Web export and demo

The first left stride of trial 35_17 is exported (`export/run.json`, 26 KB). Of all subject 35
strides it closes best (31 mm). The file holds the whole trial at 60 fps and the stride made
periodic: positions are relative to a pelvis moving at the stride's mean speed, with the closure
error ramped out. Events, angles and the subject's 23 measured steps are included. A
dependency-free TypeScript module loads it, and Node tests check it against Python.

The demo page draws the runner on a black canvas as the visitor scrolls: the current pose plus 13
exposures 70 ms apart, fading with age. Then come knee and hip angle arcs, a tick on the ground line
at each foot strike, and counters for cadence, stride length and vertical bounce, which step through
the measured steps. With `prefers-reduced-motion` it shows a still chronophotograph. In headless
Chromium it renders at 60 fps at 1440 px and 390 px and makes no network request.

The optional camera mode runs MediaPipe Pose Landmarker (lite; BlazePose GHUM 3D, Bazarevsky et
al. 2020; Apache 2.0) entirely in the browser. It shows knee flexion from 2D landmarks and cadence
from the alternating ankle heights. All files are served from the site. The library's default
usage logging to a Google endpoint is patched out and also blocked by the page's
Content-Security-Policy. With a fake camera streaming a Muybridge sequence, it detects the figure in
over 99 % of frames and makes no outside request.

# 6. Limitations

- Short trials in a small volume: at most two strides per pass, pooled across passes; strides within a pass are not independent.
- No force data: contact and flight times depend on a kinematic threshold.
- Reconstructed skeletons: joint centres are BodyBuilder fits, with no heel point.
- Unknown subjects: no height, mass, footwear or level, so comparisons are adjusted for speed only.
- Planar analysis; vertical oscillation of the pelvis, not the centre of mass.

# 7. Conclusion

Kinematics alone recover the rhythm of running well. Cadence, step and stride length, speed and
vertical oscillation are robust and consistent from stride to stride, and the joint angles
reproduce the textbook pattern. The timing within the stride, contact versus flight, is the weak
point without a force plate. The two CMU runners run with low cadence, long steps and a pronounced
bounce, near the edge of the recreational range but within it, and they are symmetric to within
their own variability. One clean stride is enough to drive a faithful, data-true chronophotograph
on the web.

**Acknowledgment.** The data used in this project was obtained from mocap.cs.cmu.edu. The database
was created with funding from NSF EIA-0196217.

# References

- Bazarevsky, V., et al. (2020). BlazePose: On-device real-time body pose tracking. CVPR Workshop on Computer Vision for AR/VR. arXiv:2006.10204.
- Cavanagh, P. R., & Kram, R. (1989). Stride length in distance running: velocity, body dimensions, and added mass effects. *Medicine & Science in Sports & Exercise*, 21(4), 467–479.
- CMU Graphics Lab Motion Capture Database. http://mocap.cs.cmu.edu
- Heiderscheit, B. C., Chumanov, E. S., Michalski, M. P., Wille, C. M., & Ryan, M. B. (2011). Effects of step rate manipulation on joint mechanics during running. *Medicine & Science in Sports & Exercise*, 43(2), 296–302.
- Malisoux, L., Napier, C., Gette, P., Delattre, N., & Theisen, D. (2023). Reference values and determinants of spatiotemporal and kinetic variables in recreational runners. *Orthopaedic Journal of Sports Medicine*, 11(10), 23259671231204629.
- Marey, É.-J. (1894). *Le mouvement*. Paris: G. Masson.
- Novacheck, T. F. (1998). The biomechanics of running. *Gait & Posture*, 7(1), 77–95.
- O'Connor, C. M., Thorpe, S. K., O'Malley, M. J., & Vaughan, C. L. (2007). Automatic detection of gait events using kinematic data. *Gait & Posture*, 25(3), 469–474.
- Robinson, R. O., Herzog, W., & Nigg, B. M. (1987). Use of force platform variables to quantify the effects of chiropractic manipulation on gait symmetry. *Journal of Manipulative and Physiological Therapeutics*, 10(4), 172–176.
- Winter, D. A. (2009). *Biomechanics and Motor Control of Human Movement* (4th ed.). Wiley.
