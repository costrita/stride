"""Export the demo run for the browser (python -m stride.export).

Writes export/run.json and export/test_vectors.json:

* `trial`: the whole CMU trial in the sagittal plane, resampled to 60 fps, joint positions in
  integer millimetres (x forward from the pelvis start, y up from the floor), with its foot
  contacts.
* `loop`: one left-to-left stride of the same trial made periodic, for an endless animation.
  Positions are relative to a pelvis moving at the constant stride speed; the small mismatch
  between the first and last pose (closure error, listed in `loop.closure_mm`) is removed with a
  linear ramp, so pose(t + T) = pose(t) + (stride length, 0).
* `metrics`: the trial's and the group's measured values, and the per-step sequence of the
  group (used by the demo's counters).
"""

from __future__ import annotations

import json

import numpy as np

from . import config as C
from .analyse import demo_cycle_trial, load_group, pool
from .kinematics import BONES, JOINTS, Sagittal, joint_angles, resample

JOINT_ORDER = list(JOINTS)


def mm(a) -> list[int]:
    return [int(v) for v in np.rint(np.asarray(a) * 1000).ravel()]


def r(x, d=4):
    return float(round(float(x), d))


def build():
    key, skel, motion, sag, contacts, tm = demo_cycle_trial()
    metrics = json.loads((C.RESULTS_DIR / "metrics.json").read_text())
    g = metrics["groups"][key]
    far = "r" if np.mean(sag.lateral["lhip"] - sag.lateral["rhip"]) > 0 else "l"

    # whole trial at 60 fps
    P = np.stack([sag.xy[j] for j in JOINT_ORDER], axis=1)  # (n, J, 2)
    P60 = resample(P, sag.fps, C.WEB_FPS)
    trial = {
        "fps": C.WEB_FPS,
        "n": len(P60),
        "frames_mm": mm(P60),
        "contacts": [{"side": k.side, "t_on": None if np.isnan(k.t_on) else r(k.t_on),
                      "t_off": None if np.isnan(k.t_off) else r(k.t_off), "x": r(k.x)} for k in contacts],
    }

    # periodic loop: first complete left stride
    ls = [k for k in contacts if k.side == "l" and np.isfinite(k.t_on)]
    t1, t2 = ls[0].t_on, ls[1].t_on
    T = t2 - t1
    N = int(round(T * C.WEB_FPS))
    tq = t1 + np.arange(N + 1) * T / N
    t = sag.t
    Q = np.stack([np.stack([np.interp(tq, t, sag.xy[j][:, c]) for c in (0, 1)], -1) for j in JOINT_ORDER], axis=1)
    pel_x = np.interp(tq, t, sag.xy["pelvis"][:, 0])
    L = pel_x[-1] - pel_x[0]
    v = L / T
    base = pel_x[0] + v * (tq - t1)
    Q[:, :, 0] -= base[:, None]
    closure = Q[-1] - Q[0]
    s = (np.arange(N + 1) / N)[:, None, None]
    Q -= closure[None] * s
    Q = Q[:N]
    events = []
    for k in contacts:
        if np.isfinite(k.t_on) and t1 <= k.t_on < t2 and k.complete:
            events.append({"side": k.side, "on": r((k.t_on - t1) / T), "off": r((k.t_off - t1) / T)})
    # angles along the loop, from the corrected positions
    tl = tq[:N]
    down = np.stack([np.interp(tl, t, sag.pelvis_down[:, c]) for c in (0, 1)], -1)
    loop_sag = Sagittal(C.WEB_FPS, {j: Q[:, i] for i, j in enumerate(JOINT_ORDER)}, down, {}, sag.ankle_ref)
    ang = {}
    for side in "lr":
        a = joint_angles(loop_sag, side)
        ang[side] = {j: [r(x, 1) for x in a[j]] for j in ("hip", "knee", "ankle")}
    loop = {
        "N": N,
        "period_s": r(T),
        "stride_length_m": r(L),
        "speed_m_s": r(v),
        "frames_mm": mm(Q),
        "events": events,
        "angles_deg": ang,
        "pelvis_y_mm": mm(Q[:, JOINT_ORDER.index("pelvis"), 1]),
        # angle of the pelvis's down axis from vertical, + forward (degrees); the hip angle is measured from it
        "pelvis_tilt_deg": [r(x, 2) for x in np.degrees(np.arctan2(down[:, 0], -down[:, 1]))],
        "closure_mm": {"max_abs": int(np.rint(np.abs(closure).max() * 1000))},
    }

    p = pool(load_group(key))
    out = {
        "format": "stride-run/1",
        "source": {
            "database": "CMU Graphics Lab Motion Capture Database, http://mocap.cs.cmu.edu",
            "trial": "_".join(C.DEMO_TRIAL),
            "description": C.GROUPS[key]["label"],
            "acknowledgment": metrics["data"]["acknowledgment"],
        },
        "units": "positions in integer millimetres; x forward, y up from the floor; times in seconds",
        "joints": JOINT_ORDER,
        "bones": [[JOINT_ORDER.index(a), JOINT_ORDER.index(b)] for a, b in BONES],
        "far_side": far,
        "trial": trial,
        "loop": loop,
        "metrics": {
            "group": key,
            "label": g["label"],
            "speed_m_s": r(g["speed_m_s"]["mean"], 3),
            "cadence_spm": r(g["cadence_spm"]["mean"], 1),
            "cadence_sd": r(g["cadence_spm"]["sd"], 1),
            "stride_length_m": r(g["stride_length_m"]["mean"], 3),
            "step_length_m": r(g["step_length_m"]["mean"], 3),
            "contact_time_s": r(g["contact_time_s"]["mean"], 3),
            "flight_time_s": r(g["flight_time_s"]["mean"], 3),
            "duty_factor": r(g["duty_factor"]["mean"], 3),
            "vertical_oscillation_m": r(g["vertical_oscillation_m"]["mean"], 4),
            "knee_peak_swing_deg": r(g["angles_deg"]["knee_peak_swing"]["mean"], 1),
            "knee_peak_stance_deg": r(g["angles_deg"]["knee_peak_stance"]["mean"], 1),
            "n_steps": g["n_steps"],
            # recreational runners (Malisoux et al. 2023, n = 860), means adjusted to this speed with their regression slopes
            "reference": {k: {"mean": r(v["mean"], 4), "sd": r(v["sd"], 4)} for k, v in g["reference"].items()},
            "reference_source": "Malisoux et al. 2023, 860 recreational runners, instrumented treadmill; means adjusted to this speed",
            "steps": {
                "time_s": [r(x) for x in p["step_time"]],
                "length_m": [r(x, 3) for x in p["step_length"]],
                "vo_m": [r(x) for x in p["vo"]],
                "side": p["step_side"],
            },
        },
    }
    return out, Q, T, L


def test_vectors(run, Q, T, L) -> dict:
    """Reference values for the TypeScript loader and helpers."""
    N = run["loop"]["N"]
    T, L = run["loop"]["period_s"], run["loop"]["stride_length_m"]  # the rounded values the browser reads
    rng = np.random.default_rng(7)
    times = [0.0, T / N * 0.5, T * 0.37, T * 1.25, T * 3.6] + list(rng.uniform(0, 5 * T, 5))
    Qmm = np.array(run["loop"]["frames_mm"], float).reshape(N, -1, 2) / 1000
    poses = []
    for tt in times:
        u = (tt / T) * N
        k = int(np.floor(u))
        f = u - k
        i0 = k % N
        i1 = (i0 + 1) % N
        a = Qmm[i0] + (Qmm[i1] - Qmm[i0]) * f  # pelvis-relative, so wrapping needs no shift
        a[:, 0] += L * tt / T  # the pelvis moves at the constant stride speed
        poses.append({"t": r(tt, 6), "xy": [[r(x, 6), r(y, 6)] for x, y in a]})
    st = run["metrics"]["steps"]["time_s"]
    return {
        "poses": poses,
        "cadence_spm": r(60 / np.mean(st), 6),
        "symmetry_index": [{"l": 0.21, "r": 0.2, "si": r(100 * 0.01 / 0.205, 6)}],
        "knee_from_points": [{"frame": i, "side": s, "deg": run["loop"]["angles_deg"][s]["knee"][i]} for i in (0, N // 3, 2 * N // 3) for s in "lr"],
    }


def main():
    run, Q, T, L = build()
    C.EXPORT_DIR.mkdir(exist_ok=True)
    txt = json.dumps(run, separators=(",", ":"))
    (C.EXPORT_DIR / "run.json").write_text(txt + "\n")
    (C.EXPORT_DIR / "test_vectors.json").write_text(json.dumps(test_vectors(run, Q, T, L), indent=1) + "\n")
    lp = run["loop"]
    print(f"wrote export/run.json ({len(txt) / 1024:.0f} KB): trial {run['trial']['n']} frames, loop {lp['N']} frames, "
          f"T = {lp['period_s']} s, stride {lp['stride_length_m']} m, closure {lp['closure_mm']['max_abs']} mm")


if __name__ == "__main__":
    main()
